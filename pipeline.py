"""Automated daily pipeline: Sync journals -> Auto-summarize unsummarized lithium battery papers."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import httpx

from config import beijing_now, beijing_today_str
import database as db
from fetchers import USER_AGENT, parse_keywords, score_relevance, sync_source
from summarizers import get_summarizer

pipeline_lock = asyncio.Lock()
pipeline_state: dict[str, Any] = {
    "running": False,
    "phase": "idle",  # idle | syncing | summarizing
    "current_item": "",
    "completed": 0,
    "total": 0,
    "last_result": "",
}


def recompute_all_topics() -> dict[str, Any]:
    """Re-score and re-tag all papers in local DB using current keywords and topic profiles."""
    settings = db.get_settings()
    topics = db.list_topics()
    include_kws = parse_keywords(settings.get("include_keywords", ""))
    exclude_kws = parse_keywords(settings.get("exclude_keywords", ""))
    papers = db.list_all_papers_raw()

    updates: list[tuple[int, str, str, int]] = []
    matched_topic_papers = 0
    for p in papers:
        score, matched_kws, matched_topics, _ = score_relevance(
            p.get("title", ""),
            p.get("abstract", ""),
            include_kws,
            exclude_kws,
            topics=topics,
        )
        if matched_topics:
            matched_topic_papers += 1
        updates.append((score, ", ".join(matched_kws), ", ".join(matched_topics), p["id"]))

    db.bulk_update_paper_scores(updates)
    return {
        "total": len(papers),
        "matched_topic_papers": matched_topic_papers,
        "message": f"已重新匹配全部 {len(papers)} 篇论文，其中 {matched_topic_papers} 篇命中你的专题关键词。",
    }


async def run_sync_sources(source_id: int | None = None) -> dict[str, Any]:
    """Fetch latest papers from enabled sources (or one specific source)."""
    settings = db.get_settings()
    topics = db.list_topics()
    all_sources = db.list_sources()
    if source_id is not None:
        sources = [s for s in all_sources if s["id"] == source_id]
    else:
        sources = [s for s in all_sources if s["enabled"]]

    log_id = db.create_sync_log()
    pipeline_state.update(
        {
            "running": True,
            "phase": "syncing",
            "current_item": "",
            "completed": 0,
            "total": len(sources),
        }
    )

    total_added = 0
    total_scanned = 0
    errors: list[str] = []

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, application/xml, text/xml, */*",
    }
    async with httpx.AsyncClient(timeout=25.0, headers=headers) as client:
        for idx, src in enumerate(sources, start=1):
            pipeline_state["current_item"] = src["name"]
            try:
                accepted, scanned, msg = await sync_source(client, src, settings, topics=topics)
                added_here = 0
                for paper in accepted:
                    if db.upsert_paper(paper):
                        added_here += 1
                total_added += added_here
                total_scanned += scanned
                db.update_source(
                    src["id"],
                    {
                        "last_synced_at": db.utc_now_iso(),
                        "last_status": f"{msg}，新增 {added_here} 篇",
                    },
                )
            except Exception as exc:
                errors.append(f"{src['name']}: {exc}")
                db.update_source(
                    src["id"],
                    {
                        "last_synced_at": db.utc_now_iso(),
                        "last_status": f"失败: {str(exc)[:120]}",
                    },
                )
            pipeline_state["completed"] = idx

    summary_msg = f"完成 {len(sources)} 个源：扫描 {total_scanned} 篇，新增 {total_added} 篇"
    if errors:
        summary_msg += f"（{len(errors)} 个源异常）"

    # Auto-translate newly added titles if DeepSeek / Gemini API Key is configured
    if total_added > 0 and (
        (settings.get("deepseek_api_key") or "").strip()
        or (settings.get("gemini_api_key") or "").strip()
    ):
        try:
            from translator import translate_untranslated_titles

            tr_res = await translate_untranslated_titles(limit=40)
            if tr_res.get("translated", 0) > 0:
                summary_msg += f"，自动翻译 {tr_res['translated']} 篇标题"
        except Exception:
            pass

    status = "ok" if not errors else ("partial" if total_scanned > 0 else "error")
    db.finish_sync_log(log_id, total_added, total_scanned, status, summary_msg)
    return {
        "status": status,
        "added": total_added,
        "scanned": total_scanned,
        "errors": errors,
        "message": summary_msg,
    }


async def run_auto_summarize(max_papers: int | None = None) -> dict[str, Any]:
    """Automatically summarize the newest unsummarized papers using the configured direct provider."""
    settings = db.get_settings()
    provider_id = settings.get("summarizer_provider", "gemini_free_api")
    summarizer = get_summarizer(provider_id)

    if provider_id in ("web_gemini_handoff", "web_gemini_bridge_slot"):
        return {
            "status": "skipped",
            "summarized": 0,
            "failed": 0,
            "message": "当前处于手动网页协同模式；若要全自动总结，请在设置中切换到「Google Gemini 免费官方 API」并填入免费 API Key。",
        }

    if provider_id == "deepseek_api" and not (settings.get("deepseek_api_key") or "").strip():
        return {
            "status": "skipped",
            "summarized": 0,
            "failed": 0,
            "message": "尚未填写 DeepSeek API Key，已跳过自动总结（请先在设置页填入 Key）。",
        }

    if provider_id == "gemini_free_api" and not (settings.get("gemini_api_key") or "").strip():
        return {
            "status": "skipped",
            "summarized": 0,
            "failed": 0,
            "message": "尚未填写 Gemini 免费 API Key，已跳过自动总结（请先在设置页填入 Key）。",
        }

    limit = max_papers or max(1, min(100, int(settings.get("auto_max_summarize_per_run", "15") or 15)))
    delay_sec = max(0.0, min(60.0, float(settings.get("auto_request_interval_sec", "5") or 5)))

    unsummarized = db.list_papers(
        filter_mode="unsummarized",
        date_range="today",
        sort_by="relevance",
        limit=limit,
    )["items"]
    if not unsummarized:
        unsummarized = db.list_papers(
            filter_mode="unsummarized",
            date_range="3d",
            sort_by="relevance",
            limit=limit,
        )["items"]
    if not unsummarized:
        return {
            "status": "ok",
            "summarized": 0,
            "failed": 0,
            "message": "所有论文都已完成总结，无需重复处理。",
        }

    pipeline_state.update(
        {
            "running": True,
            "phase": "summarizing",
            "current_item": "",
            "completed": 0,
            "total": len(unsummarized),
        }
    )

    done_count = 0
    fail_count = 0
    errors: list[str] = []

    for idx, paper in enumerate(unsummarized, start=1):
        pipeline_state["current_item"] = paper["title"][:60]
        try:
            res = await summarizer.summarize_paper(paper, settings)
            if res.mode == "direct" and res.summary_text:
                db.update_paper(
                    paper["id"],
                    {
                        "summary": res.summary_text,
                        "summary_provider": res.provider_id,
                        "summarized_at": db.utc_now_iso(),
                    },
                )
                done_count += 1
            else:
                fail_count += 1
                errors.append(res.message)
        except Exception as exc:
            fail_count += 1
            errors.append(f"#{paper['id']}: {exc}")
        pipeline_state["completed"] = idx
        if idx < len(unsummarized) and delay_sec > 0:
            await asyncio.sleep(delay_sec)

    msg = f"自动总结完成：成功 {done_count} 篇"
    if fail_count:
        msg += f"，失败 {fail_count} 篇"
    return {
        "status": "ok" if fail_count == 0 else "partial",
        "summarized": done_count,
        "failed": fail_count,
        "errors": errors[:5],
        "message": msg,
    }


async def run_full_daily_pipeline(mark_today: bool = True) -> dict[str, Any]:
    """Run the complete hands-free daily pipeline: Sync -> Auto-summarize."""
    if pipeline_lock.locked():
        return {
            "status": "already_running",
            "state": pipeline_state,
            "message": "后台全自动任务正在运行中，请稍候。",
        }

    async with pipeline_lock:
        try:
            sync_res = await run_sync_sources(source_id=None)
            sum_res = await run_auto_summarize()
            combined_msg = f"{sync_res['message']} ｜ {sum_res['message']}"
            if mark_today:
                today_str = beijing_today_str()
                db.update_settings({"auto_last_run_date": today_str})
            pipeline_state["last_result"] = combined_msg
            return {
                "status": "ok",
                "sync": sync_res,
                "summarize": sum_res,
                "message": combined_msg,
            }
        finally:
            pipeline_state.update(
                {
                    "running": False,
                    "phase": "idle",
                    "current_item": "",
                }
            )


async def background_scheduler_loop() -> None:
    """In-app daily scheduler: checks every 60 seconds whether today's auto run is due."""
    await asyncio.sleep(5)
    while True:
        try:
            settings = db.get_settings()
            if settings.get("auto_daily_enabled", "1") == "1":
                now = beijing_now()
                today = now.strftime("%Y-%m-%d")
                target_hm = (settings.get("auto_daily_time") or "08:00").strip()
                last_run = (settings.get("auto_last_run_date") or "").strip()
                current_hm = now.strftime("%H:%M")

                if last_run != today and current_hm >= target_hm and not pipeline_lock.locked():
                    await run_full_daily_pipeline(mark_today=True)
        except Exception:
            pass
        await asyncio.sleep(60)
