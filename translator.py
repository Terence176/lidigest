"""Batch Chinese title translator for lithium-battery papers.

Uses DeepSeek API (preferred, fast & ultra-accurate for electrochemistry terms),
falling back to Gemini Free API or local Ollama if configured.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

import database as db
from summarizers.deepseek_api import DEFAULT_DEEPSEEK_BASE_URL, call_deepseek_chat
from summarizers.gemini_api import call_gemini_generate


def _build_translation_prompt(papers: list[dict[str, Any]]) -> str:
    lines = [
        "你是锂电池与电化学领域的资深翻译专家。请将下面每篇英文顶刊论文标题准确翻译为专业、通顺的中文学术标题。",
        "要求：",
        "1. 保留专业缩写（如 NCM811, LFP, SEI, CEI, LLZO, Li-metal 等）；",
        "2. 严格按 `[ID: 数字] 中文标题` 格式逐行输出，不要输出多余解释。",
        "",
    ]
    for p in papers:
        lines.append(f"[ID: {p['id']}] {p['title']}")
    return "\n".join(lines)


def _parse_translated_lines(raw_text: str) -> dict[int, str]:
    result: dict[int, str] = {}
    for line in (raw_text or "").splitlines():
        m = re.match(r"^\s*\[?\s*ID\s*[:：]\s*(\d+)\s*\]?\s*(.+?)\s*$", line, flags=re.IGNORECASE)
        if m:
            pid = int(m.group(1))
            zh = m.group(2).strip(" -—:：*`\"'「」《》")
            if zh:
                result[pid] = zh
    return result


async def _call_translation_model(prompt: str, settings: dict[str, str]) -> tuple[str, str]:
    """Return (raw_response_text, backend_name)."""
    ds_key = (settings.get("deepseek_api_key") or "").strip()
    if ds_key:
        text = await call_deepseek_chat(
            prompt,
            api_key=ds_key,
            model=settings.get("deepseek_api_model", "deepseek-flash") or "deepseek-flash",
            base_url=settings.get("deepseek_base_url", DEFAULT_DEEPSEEK_BASE_URL),
        )
        return text, "DeepSeek API"

    gm_key = (settings.get("gemini_api_key") or "").strip()
    if gm_key:
        text = await call_gemini_generate(
            prompt,
            api_key=gm_key,
            model=settings.get("gemini_api_model", "gemini-2.5-flash") or "gemini-2.5-flash",
        )
        return text, "Gemini API"

    if settings.get("summarizer_provider") == "ollama_local":
        base_url = (settings.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")
        model = (settings.get("ollama_model") or "qwen2.5:7b").strip()
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False},
            )
            resp.raise_for_status()
            return (resp.json().get("response") or "").strip(), f"Ollama ({model})"

    raise RuntimeError(
        "尚未配置 DeepSeek 或 Gemini API Key（因公共免费翻译接口在代理环境下易 429 限流，填入 DeepSeek API Key 后即可一键毫秒级批量精准翻译标题；或在粘贴网页端 Gemini 总结时也会自动提取中文标题）。"
    )


async def translate_untranslated_titles(
    paper_ids: list[int] | None = None,
    limit: int = 40,
) -> dict[str, Any]:
    """Batch-translate paper titles into Chinese and save to SQLite."""
    settings = db.get_settings()
    if paper_ids:
        papers = [
            p for p in db.get_papers_by_ids(paper_ids) if not (p.get("title_zh") or "").strip()
        ]
    else:
        papers = db.list_untranslated_papers(limit=limit)

    if not papers:
        return {"translated": 0, "message": "当前所有论文标题都已完成中文翻译。"}

    total_translated = 0
    backend_used = ""
    chunk_size = 20

    for i in range(0, len(papers), chunk_size):
        chunk = papers[i : i + chunk_size]
        prompt = _build_translation_prompt(chunk)
        raw, backend_used = await _call_translation_model(prompt, settings)
        parsed = _parse_translated_lines(raw)
        if parsed:
            db.bulk_update_title_zh([(zh, pid) for pid, zh in parsed.items()])
            total_translated += len(parsed)

    return {
        "translated": total_translated,
        "backend": backend_used,
        "message": f"已通过 {backend_used} 精准翻译 {total_translated} 篇论文标题！",
    }
