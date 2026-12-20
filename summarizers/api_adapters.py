"""Optional pluggable adapters for local Ollama or OpenAI-compatible free APIs."""

from __future__ import annotations

from typing import Any

import httpx

from summarizers.base import (
    BaseSummarizer,
    SummaryResult,
    render_batch_prompt,
    render_single_prompt,
)


class OllamaLocalSummarizer(BaseSummarizer):
    """100% free offline summarizer using local Ollama."""

    provider_id = "ollama_local"
    display_name = "本地 Ollama 开源模型（完全免费离线）"
    description = "调用本机运行的 Ollama（如 qwen2.5:7b），永久免费、无网络限制。"
    is_free = True

    async def _call_ollama(self, prompt: str, settings: dict[str, str]) -> str:
        base_url = (settings.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/")
        model = (settings.get("ollama_model") or "qwen2.5:7b").strip()
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False},
            )
            resp.raise_for_status()
            return (resp.json().get("response") or "").strip()

    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_single_prompt(paper, settings.get("gemini_prompt_template", ""))
        try:
            text = await self._call_ollama(prompt, settings)
            return SummaryResult(
                mode="direct",
                provider_id=self.provider_id,
                summary_text=text,
                prompt_text=prompt,
                message="本地 Ollama 总结完成。",
            )
        except Exception as exc:
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message=f"本地 Ollama 调用失败（{exc}），已回退为网页端 Gemini 提示词。",
            )

    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_batch_prompt(papers, settings.get("batch_prompt_template", ""))
        try:
            text = await self._call_ollama(prompt, settings)
            return SummaryResult(
                mode="direct",
                provider_id=self.provider_id,
                summary_text=text,
                prompt_text=prompt,
                message="本地 Ollama 批量总结完成。",
            )
        except Exception as exc:
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message=f"本地 Ollama 调用失败（{exc}），已回退为网页端 Gemini 批量提示词。",
            )


class OpenAICompatibleSummarizer(BaseSummarizer):
    """Pluggable adapter for any OpenAI-compatible API (including Gemini API / Groq / SiliconFlow)."""

    provider_id = "openai_compatible"
    display_name = "OpenAI 兼容 API（预留，可接免费额度）"
    description = "在设置中填入 Base URL、API Key 和模型名后即可全自动总结。"
    is_free = True

    async def _call_api(self, prompt: str, settings: dict[str, str]) -> str:
        base_url = (settings.get("api_base_url") or "").rstrip("/")
        api_key = (settings.get("api_key") or "").strip()
        model = (settings.get("api_model") or "").strip()
        if not (base_url and api_key and model):
            raise ValueError("尚未在设置中配置 API Base URL / API Key / Model")

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_single_prompt(paper, settings.get("gemini_prompt_template", ""))
        try:
            text = await self._call_api(prompt, settings)
            return SummaryResult(
                mode="direct",
                provider_id=self.provider_id,
                summary_text=text,
                prompt_text=prompt,
                message="API 自动总结完成。",
            )
        except Exception as exc:
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message=f"API 未就绪或调用失败（{exc}），已生成网页端 Gemini 提示词。",
            )

    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_batch_prompt(papers, settings.get("batch_prompt_template", ""))
        try:
            text = await self._call_api(prompt, settings)
            return SummaryResult(
                mode="direct",
                provider_id=self.provider_id,
                summary_text=text,
                prompt_text=prompt,
                message="API 批量总结完成。",
            )
        except Exception as exc:
            return SummaryResult(
                mode="handoff",
                provider_id=self.provider_id,
                prompt_text=prompt,
                target_url=settings.get("gemini_web_url", "https://gemini.google.com/app"),
                message=f"API 未就绪或调用失败（{exc}），已生成网页端 Gemini 批量提示词。",
            )
