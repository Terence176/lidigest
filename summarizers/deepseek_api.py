"""DeepSeek Official API Summarizer (OpenAI-compatible endpoint).

Endpoint: https://api.deepseek.com/chat/completions
Models: deepseek-chat (fast & cost-effective), deepseek-reasoner (deep reasoning).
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

DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com"


async def call_deepseek_chat(
    prompt: str,
    api_key: str,
    model: str = "deepseek-flash",
    base_url: str = DEFAULT_DEEPSEEK_BASE_URL,
    max_retries: int = 3,
) -> str:
    """Call DeepSeek chat/completions endpoint with retry on transient errors."""
    key = (api_key or "").strip()
    if not key:
        raise ValueError("尚未填写 DeepSeek API Key，请先在「设置」页填入你的 DeepSeek Key。")

    root = (base_url or DEFAULT_DEEPSEEK_BASE_URL).rstrip("/")
    url = root if root.endswith("/chat/completions") else f"{root}/chat/completions"
    chosen_model = (model or "deepseek-flash").strip()

    payload: dict[str, Any] = {
        "model": chosen_model,
        "messages": [
            {
                "role": "system",
                "content": "你是一位资深锂电池科研专家，擅长提炼电化学与电池材料论文的核心创新点、关键性能指标与工程价值。",
            },
            {"role": "user", "content": prompt},
        ],
        "stream": False,
    }
    if chosen_model != "deepseek-reasoner":
        payload["temperature"] = 0.3

    last_err: Exception | None = None
    async with httpx.AsyncClient(timeout=120.0) as client:
        for attempt in range(max_retries):
            try:
                resp = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                if resp.status_code == 429:
                    await asyncio.sleep(5 * (attempt + 1))
                    last_err = RuntimeError("DeepSeek API 频率受限 (429)")
                    continue
                if resp.status_code in (401, 402, 403):
                    raise RuntimeError(
                        f"DeepSeek API Key 无效或余额不足 ({resp.status_code}): {resp.text[:200]}"
                    )
                resp.raise_for_status()
                data = resp.json()
                text = (data["choices"][0]["message"].get("content") or "").strip()
                if not text:
                    raise RuntimeError("DeepSeek 返回了空文本")
                return text
            except httpx.HTTPError as exc:
                last_err = exc
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 * (attempt + 1))

    raise RuntimeError(f"调用 DeepSeek API 失败: {last_err}")


async def test_deepseek_connection(
    api_key: str,
    model: str = "deepseek-flash",
    base_url: str = DEFAULT_DEEPSEEK_BASE_URL,
) -> str:
    return await call_deepseek_chat(
        "请用一句简短的中文回复：DeepSeek API 连接成功！",
        api_key=api_key,
        model=model,
        base_url=base_url,
        max_retries=1,
    )


class DeepSeekAPISummarizer(BaseSummarizer):
    """Official DeepSeek API summarizer for hands-free daily paper reading."""

    provider_id = "deepseek_api"
    display_name = "DeepSeek API（高额度全自动 · 推荐）"
    description = (
        "直接调用 DeepSeek 官方 API（支持 deepseek-chat / deepseek-reasoner），"
        "中文科研总结质量极佳、无免费频次瓶颈，适合每天无人值守全自动批量总结。"
    )
    is_free = False

    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_single_prompt(paper, settings.get("gemini_prompt_template", ""))
        api_key = settings.get("deepseek_api_key", "")
        model = settings.get("deepseek_api_model", "deepseek-flash")
        base_url = settings.get("deepseek_base_url", DEFAULT_DEEPSEEK_BASE_URL)
        if not api_key.strip():
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message="尚未填写 DeepSeek API Key，请先在设置页填入 Key 后即可全自动总结。",
            )

        text = await call_deepseek_chat(prompt, api_key=api_key, model=model, base_url=base_url)
        return SummaryResult(
            mode="direct",
            provider_id=self.provider_id,
            summary_text=text,
            prompt_text=prompt,
            message=f"已通过 DeepSeek ({model}) 自动完成总结。",
        )

    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_batch_prompt(papers, settings.get("batch_prompt_template", ""))
        api_key = settings.get("deepseek_api_key", "")
        model = settings.get("deepseek_api_model", "deepseek-flash")
        base_url = settings.get("deepseek_base_url", DEFAULT_DEEPSEEK_BASE_URL)
        if not api_key.strip():
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message="尚未填写 DeepSeek API Key，请先在设置页填入 Key。",
            )

        text = await call_deepseek_chat(prompt, api_key=api_key, model=model, base_url=base_url)
        return SummaryResult(
            mode="direct",
            provider_id=self.provider_id,
            summary_text=text,
            prompt_text=prompt,
            message=f"已通过 DeepSeek ({model}) 完成 {len(papers)} 篇批量总结。",
        )
