"""Google Gemini Official Free-Tier API Summarizer (via Google AI Studio).

Uses the official REST endpoint:
https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
with built-in rate-limit handling (429 backoff) for free-tier stability.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from summarizers.base import (
    BaseSummarizer,
    SummaryResult,
    render_batch_prompt,
    render_single_prompt,
)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


async def call_gemini_generate(
    prompt: str,
    api_key: str,
    model: str = "gemini-2.5-flash",
    max_retries: int = 3,
) -> str:
    """Call Google Gemini generateContent REST API with automatic 429 retry."""
    key = (api_key or "").strip()
    if not key:
        raise ValueError("尚未填写 Gemini API Key，请先在「设置」页填入从 Google AI Studio 免费领取的 Key。")

    chosen_model = (model or "gemini-2.5-flash").strip()
    url = f"{GEMINI_API_BASE}/models/{chosen_model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
        },
    }

    last_err: Exception | None = None
    async with httpx.AsyncClient(timeout=90.0) as client:
        for attempt in range(max_retries):
            try:
                resp = await client.post(url, params={"key": key}, json=payload)
                if resp.status_code == 429:
                    wait_sec = 10 * (attempt + 1)
                    await asyncio.sleep(wait_sec)
                    last_err = RuntimeError("触发 Gemini 免费版频率限制 (429)，已重试仍受限")
                    continue
                if resp.status_code == 400 or resp.status_code == 403:
                    detail = resp.text[:240]
                    raise RuntimeError(f"Gemini API Key 无效或无权限 ({resp.status_code}): {detail}")
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    raise RuntimeError(f"Gemini 未返回有效内容: {str(data)[:200]}")
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                if not text:
                    raise RuntimeError("Gemini 返回了空文本")
                return text
            except httpx.HTTPError as exc:
                last_err = exc
                if attempt < max_retries - 1:
                    await asyncio.sleep(3 * (attempt + 1))

    raise RuntimeError(f"调用 Gemini 免费 API 失败: {last_err}")


async def test_gemini_connection(api_key: str, model: str = "gemini-2.5-flash") -> str:
    """Quick connectivity test for the Settings page."""
    return await call_gemini_generate(
        "请用一句简短的中文回复：Gemini 免费 API 连接成功！",
        api_key=api_key,
        model=model,
        max_retries=1,
    )


class GeminiFreeAPISummarizer(BaseSummarizer):
    """Official Google AI Studio Free-Tier Gemini API summarizer (0 cost, zero CAPTCHA)."""

    provider_id = "gemini_free_api"
    display_name = "Google Gemini 免费官方 API（全自动首选 · 0元）"
    description = (
        "使用 Google AI Studio 免费领取的 Gemini API Key（无需绑卡、永不触发人机验证），"
        "支持每天无人值守自动阅读并总结最新锂电池论文，内置免费版限速防超频保护。"
    )
    is_free = True

    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_single_prompt(paper, settings.get("gemini_prompt_template", ""))
        api_key = settings.get("gemini_api_key", "")
        model = settings.get("gemini_api_model", "gemini-2.5-flash")
        if not api_key.strip():
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message="尚未填写 Gemini API Key，已临时生成网页端提示词；填入免费 Key 后即可全自动总结。",
            )

        text = await call_gemini_generate(prompt, api_key=api_key, model=model)
        return SummaryResult(
            mode="direct",
            provider_id=self.provider_id,
            summary_text=text,
            prompt_text=prompt,
            message=f"已通过 Gemini 免费 API ({model}) 自动完成总结。",
        )

    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_batch_prompt(papers, settings.get("batch_prompt_template", ""))
        api_key = settings.get("gemini_api_key", "")
        model = settings.get("gemini_api_model", "gemini-2.5-flash")
        if not api_key.strip():
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message="尚未填写 Gemini API Key，已临时生成批量提示词；填入免费 Key 后即可全自动批量总结。",
            )

        text = await call_gemini_generate(prompt, api_key=api_key, model=model)
        return SummaryResult(
            mode="direct",
            provider_id=self.provider_id,
            summary_text=text,
            prompt_text=prompt,
            message=f"已通过 Gemini 免费 API ({model}) 完成 {len(papers)} 篇批量总结。",
        )
