"""Lithium Paper Radar — Local Web App for Global Lithium Battery Paper Tracking & Automated Gemini Reading."""

from __future__ import annotations

import asyncio
import base64
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import database as db
from pdf_utils import extract_pdf_text
from pipeline import (
    background_scheduler_loop,
    pipeline_lock,
    pipeline_state,
    recompute_all_topics,
    run_auto_summarize,
    run_full_daily_pipeline,
    run_sync_sources,
)
from summarizers import (
    extract_chinese_title_from_summary,
    get_summarizer,
    list_providers,
    parse_batch_gemini_response,
    test_deepseek_connection,
    test_gemini_connection,
)
from translator import translate_untranslated_titles

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    scheduler_task = asyncio.create_task(background_scheduler_loop())
    try:
        yield
    finally:
        scheduler_task.cancel()


app = FastAPI(title="LiDigest", version="1.2.0", lifespan=lifespan)


@app.middleware("http")
async def optional_basic_auth(request: Request, call_next):
    """Enable HTTP Basic Auth when LIDIGEST_PASSWORD env var is set (cloud deployment)."""
    expected_pass = os.environ.get("LIDIGEST_PASSWORD", "").strip()
    if not expected_pass:
        return await call_next(request)

    expected_user = os.environ.get("LIDIGEST_USERNAME", "admin").strip() or "admin"
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
            user, passwd = decoded.split(":", 1)
            if secrets.compare_digest(user, expected_user) and secrets.compare_digest(
                passwd, expected_pass
            ):
                return await call_next(request)
        except Exception:
            pass

    return Response(
        content="请输入 LiDigest 访问账号和密码",
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="LiDigest"'},
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class SourceCreate(BaseModel):
    name: str
    source_type: str = "rss"  # rss | openalex | openalex_global | crossref
    url: str = ""
    issn: str = ""
    category: str = "自定义"
    require_keyword_match: bool = True
    enabled: bool = True
    notes: str = ""


class SourceUpdate(BaseModel):
    name: str | None = None
    source_type: str | None = None
    url: str | None = None
    issn: str | None = None
    category: str | None = None
    require_keyword_match: bool | None = None
    enabled: bool | None = None
    notes: str | None = None


class PaperUpdate(BaseModel):
    summary: str | None = None
    summary_provider: str | None = None
    is_starred: bool | None = None
    is_read: bool | None = None
    abstract: str | None = None


class BatchSummarizeRequest(BaseModel):
    paper_ids: list[int]
    provider_id: str | None = None


class BatchImportRequest(BaseModel):
    raw_text: str
    provider_id: str = "web_gemini_handoff"


class TranslateTitlesRequest(BaseModel):
    paper_ids: list[int] | None = None
    limit: int = 40


class SettingsUpdate(BaseModel):
    values: dict[str, Any]


class TestGeminiRequest(BaseModel):
    api_key: str
    model: str = "gemini-2.5-flash"


class TestDeepSeekRequest(BaseModel):
    api_key: str
    model: str = "deepseek-flash"
    base_url: str = "https://api.deepseek.com"


class TopicCreate(BaseModel):
    name: str
    keywords: str
    color: str = "#3b82f6"
    enabled: bool = True


class TopicUpdate(BaseModel):
    name: str | None = None
    keywords: str | None = None
    color: str | None = None
    enabled: bool | None = None


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "pipeline": pipeline_state}


@app.get("/api/providers")
def api_list_providers() -> list[dict[str, object]]:
    return list_providers()


@app.get("/api/settings")
def api_get_settings() -> dict[str, str]:
    return db.get_settings()


@app.put("/api/settings")
def api_update_settings(body: SettingsUpdate) -> dict[str, str]:
    return db.update_settings(body.values)


@app.post("/api/test-gemini")
async def api_test_gemini(body: TestGeminiRequest) -> dict[str, Any]:
    try:
        reply = await test_gemini_connection(body.api_key, body.model)
        return {"ok": True, "reply": reply, "message": f"连接成功！模型回复：{reply}"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/test-deepseek")
async def api_test_deepseek(body: TestDeepSeekRequest) -> dict[str, Any]:
    try:
        reply = await test_deepseek_connection(body.api_key, body.model, body.base_url)
        return {"ok": True, "reply": reply, "message": f"连接成功！模型回复：{reply}"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/sources")
def api_list_sources() -> list[dict[str, Any]]:
    return db.list_sources()


@app.post("/api/sources")
def api_add_source(body: SourceCreate) -> dict[str, Any]:
    if body.source_type == "rss" and not body.url.strip():
        raise HTTPException(status_code=400, detail="RSS 订阅源必须填写 RSS 链接 URL")
    if body.source_type in ("openalex", "crossref") and not body.issn.strip():
        raise HTTPException(status_code=400, detail="期刊 API 源必须填写期刊 ISSN（例如 2058-7546）")
    return db.add_source(body.model_dump())


@app.patch("/api/sources/{source_id}")
def api_update_source(source_id: int, body: SourceUpdate) -> dict[str, Any]:
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    updated = db.update_source(source_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="订阅源不存在")
    return updated


@app.delete("/api/sources/{source_id}")
def api_delete_source(source_id: int) -> dict[str, bool]:
    ok = db.delete_source(source_id)
    if not ok:
        raise HTTPException(status_code=404, detail="订阅源不存在")
    return {"deleted": True}


@app.get("/api/topics")
def api_list_topics() -> list[dict[str, Any]]:
    return db.list_topics()


@app.post("/api/topics")
def api_add_topic(body: TopicCreate) -> dict[str, Any]:
    if not body.name.strip() or not body.keywords.strip():
        raise HTTPException(status_code=400, detail="专题名称和关键词不能为空")
    try:
        topic = db.add_topic(body.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"添加失败（可能专题重名）：{exc}") from exc
    recompute_all_topics()
    return topic


@app.patch("/api/topics/{topic_id}")
def api_update_topic(topic_id: int, body: TopicUpdate) -> dict[str, Any]:
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    updated = db.update_topic(topic_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="专题不存在")
    recompute_all_topics()
    return updated


@app.delete("/api/topics/{topic_id}")
def api_delete_topic(topic_id: int) -> dict[str, bool]:
    ok = db.delete_topic(topic_id)
    if not ok:
        raise HTTPException(status_code=404, detail="专题不存在")
    recompute_all_topics()
    return {"deleted": True}


@app.post("/api/topics/recompute")
def api_recompute_topics() -> dict[str, Any]:
    return recompute_all_topics()


@app.get("/api/papers")
def api_list_papers(
    search: str = Query(default=""),
    journal: str = Query(default=""),
    filter_mode: str = Query(default="all"),
    date_range: str = Query(default="today"),
    topic: str = Query(default=""),
    sort_by: str = Query(default="relevance"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    return db.list_papers(
        search=search,
        journal=journal,
        filter_mode=filter_mode,
        date_range=date_range,
        topic=topic,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )


@app.get("/api/papers/{paper_id}")
def api_get_paper(paper_id: int) -> dict[str, Any]:
    paper = db.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="论文不存在")
    return paper


@app.patch("/api/papers/{paper_id}")
def api_update_paper(paper_id: int, body: PaperUpdate) -> dict[str, Any]:
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    if "summary" in payload and payload["summary"].strip():
        payload["summarized_at"] = db.utc_now_iso()
        if not payload.get("summary_provider"):
            payload["summary_provider"] = db.get_settings().get(
                "summarizer_provider", "deepseek_api"
            )
        zh_title = extract_chinese_title_from_summary(payload["summary"])
        if zh_title:
            payload["title_zh"] = zh_title
    updated = db.update_paper(paper_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="论文不存在")
    return updated


@app.delete("/api/papers/{paper_id}")
def api_delete_paper(paper_id: int) -> dict[str, bool]:
    ok = db.delete_paper(paper_id)
    if not ok:
        raise HTTPException(status_code=404, detail="论文不存在")
    return {"deleted": True}


@app.post("/api/papers/{paper_id}/summarize")
async def api_summarize_paper(
    paper_id: int,
    provider_id: str | None = Query(default=None),
) -> dict[str, Any]:
    paper = db.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="论文不存在")

    settings = db.get_settings()
    chosen_provider = provider_id or settings.get("summarizer_provider", "gemini_free_api")
    summarizer = get_summarizer(chosen_provider)
    try:
        result = await summarizer.summarize_paper(paper, settings)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if result.mode == "direct" and result.summary_text:
        db.update_paper(
            paper_id,
            {
                "summary": result.summary_text,
                "summary_provider": result.provider_id,
                "summarized_at": db.utc_now_iso(),
            },
        )

    return {
        "paper_id": paper_id,
        "mode": result.mode,
        "provider_id": result.provider_id,
        "summary_text": result.summary_text,
        "prompt_text": result.prompt_text,
        "target_url": result.target_url,
        "message": result.message,
    }


@app.post("/api/papers/batch-summarize")
async def api_batch_summarize(body: BatchSummarizeRequest) -> dict[str, Any]:
    papers = db.get_papers_by_ids(body.paper_ids)
    if not papers:
        raise HTTPException(status_code=400, detail="请至少选择一篇论文")

    settings = db.get_settings()
    chosen_provider = body.provider_id or settings.get("summarizer_provider", "gemini_free_api")
    summarizer = get_summarizer(chosen_provider)
    try:
        result = await summarizer.summarize_batch(papers, settings)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved_count = 0
    if result.mode == "direct" and result.summary_text:
        parsed = parse_batch_gemini_response(result.summary_text)
        for pid, text in parsed.items():
            if db.get_paper(pid):
                db.update_paper(
                    pid,
                    {
                        "summary": text,
                        "summary_provider": result.provider_id,
                        "summarized_at": db.utc_now_iso(),
                    },
                )
                saved_count += 1

    return {
        "count": len(papers),
        "saved_count": saved_count,
        "mode": result.mode,
        "provider_id": result.provider_id,
        "summary_text": result.summary_text,
        "prompt_text": result.prompt_text,
        "target_url": result.target_url,
        "message": result.message,
    }


@app.post("/api/papers/batch-import-summary")
def api_batch_import_summary(body: BatchImportRequest) -> dict[str, Any]:
    parsed = parse_batch_gemini_response(body.raw_text)
    if not parsed:
        raise HTTPException(
            status_code=400,
            detail="未识别到 [PAPER_ID: 数字] 标记，请确认粘贴的是按批量提示词生成的 Gemini 回复。",
        )

    updated_ids: list[int] = []
    for pid, summary_text in parsed.items():
        if db.get_paper(pid):
            updates: dict[str, Any] = {
                "summary": summary_text,
                "summary_provider": body.provider_id,
                "summarized_at": db.utc_now_iso(),
            }
            zh_title = extract_chinese_title_from_summary(summary_text)
            if zh_title:
                updates["title_zh"] = zh_title
            db.update_paper(pid, updates)
            updated_ids.append(pid)

    return {
        "matched_count": len(parsed),
        "updated_ids": updated_ids,
        "message": f"已成功自动拆分并保存 {len(updated_ids)} 篇论文的 Gemini 总结。",
    }


@app.post("/api/papers/translate-titles")
async def api_translate_titles(body: TranslateTitlesRequest) -> dict[str, Any]:
    try:
        return await translate_untranslated_titles(
            paper_ids=body.paper_ids,
            limit=body.limit,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/papers/{paper_id}/upload-pdf")
async def api_upload_pdf_for_paper(
    paper_id: int, file: UploadFile = File(...)
) -> dict[str, Any]:
    paper = db.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="论文不存在")
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")

    data = await file.read()
    try:
        text, pages = extract_pdf_text(data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"PDF 解析失败: {exc}") from exc

    if not text:
        raise HTTPException(status_code=400, detail="未能从该 PDF 中提取出可读文字（可能是扫描版图片 PDF）")

    db.update_paper(paper_id, {"full_text_excerpt": text})
    return {
        "paper_id": paper_id,
        "pages": pages,
        "chars": len(text),
        "message": f"已解析 {pages} 页 PDF 正文（{len(text)} 字符），现在点击“用 Gemini 阅读”将自动带上全文内容。",
    }


@app.post("/api/papers/upload-standalone-pdf")
async def api_upload_standalone_pdf(file: UploadFile = File(...)) -> dict[str, Any]:
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")
    data = await file.read()
    try:
        text, pages = extract_pdf_text(data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"PDF 解析失败: {exc}") from exc

    title = Path(file.filename or "本地导入论文.pdf").stem.replace("_", " ").strip()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    added = db.upsert_paper(
        {
            "journal": "本地 PDF 导入",
            "title": title,
            "published_date": today,
            "abstract": text[:600] + ("..." if len(text) > 600 else ""),
            "full_text_excerpt": text,
            "relevance_score": 10,
            "matched_keywords": "local-pdf",
        }
    )
    return {
        "added": added,
        "title": title,
        "pages": pages,
        "chars": len(text),
        "message": f"已导入本地 PDF《{title}》（{pages} 页），可以直接用 Gemini 精读。",
    }


@app.get("/api/sync/status")
def api_sync_status() -> dict[str, Any]:
    return {"state": pipeline_state, "logs": db.list_sync_logs(8)}


@app.post("/api/sync")
async def api_sync_all(source_id: int | None = Query(default=None)) -> dict[str, Any]:
    if pipeline_lock.locked():
        return {
            "status": "already_running",
            "state": pipeline_state,
            "message": "已有同步或总结任务正在运行中，请稍候。",
        }

    async with pipeline_lock:
        try:
            res = await run_sync_sources(source_id=source_id)
            pipeline_state["last_result"] = res["message"]
            return res
        finally:
            pipeline_state.update({"running": False, "phase": "idle", "current_item": ""})


@app.post("/api/auto-summarize")
async def api_auto_summarize_now(max_papers: int | None = Query(default=None)) -> dict[str, Any]:
    if pipeline_lock.locked():
        return {
            "status": "already_running",
            "state": pipeline_state,
            "message": "已有同步或总结任务正在运行中，请稍候。",
        }

    async with pipeline_lock:
        try:
            res = await run_auto_summarize(max_papers=max_papers)
            pipeline_state["last_result"] = res["message"]
            return res
        finally:
            pipeline_state.update({"running": False, "phase": "idle", "current_item": ""})


@app.post("/api/auto-run")
async def api_auto_run_daily() -> dict[str, Any]:
    """Trigger the full hands-free daily pipeline right now (Sync -> Auto-summarize)."""
    return await run_full_daily_pipeline(mark_today=True)


@app.get("/api/export/markdown")
def api_export_markdown(
    filter_mode: str = Query(default="all"),
    journal: str = Query(default=""),
    date_range: str = Query(default="today"),
    topic: str = Query(default=""),
) -> PlainTextResponse:
    data = db.list_papers(
        filter_mode=filter_mode,
        journal=journal,
        date_range=date_range,
        topic=topic,
        limit=200,
    )
    today = data["today_bj"]
    lines = [
        f"# LiDigest · 锂电顶刊日读（导出日期：{today}）",
        "",
        f"共导出 {len(data['items'])} 篇论文。",
        "",
    ]
    for idx, p in enumerate(data["items"], start=1):
        lines.append(f"## {idx}. {p['title']}")
        lines.append(f"- **期刊**：{p['journal']} | **日期**：{p['published_date'] or '未知'}")
        if p.get("authors"):
            lines.append(f"- **作者**：{p['authors']}")
        if p.get("url"):
            lines.append(f"- **链接**：{p['url']}")
        if p.get("oa_pdf_url"):
            lines.append(f"- **免费 OA PDF**：{p['oa_pdf_url']}")
        if p.get("summary"):
            lines.append("")
            lines.append("### Gemini 科研总结")
            lines.append(p["summary"])
        elif p.get("abstract"):
            lines.append("")
            lines.append("### 摘要")
            lines.append(p["abstract"])
        lines.append("")
        lines.append("---")
        lines.append("")

    return PlainTextResponse(
        "\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="lithium-papers-{today}.md"'},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8765, reload=False)
