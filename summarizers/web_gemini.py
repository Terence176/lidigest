"""Web Gemini Summarization Framework.

Includes:
1. WebGeminiHandoffSummarizer (Ready out-of-the-box, 100% free, zero CAPTCHA risk):
   Generates structured prompts for single/batch papers, launches https://gemini.google.com/app,
   and parses pasted-back Gemini responses (including batch [PAPER_ID: x] blocks) directly into SQLite.
2. WebGeminiBrowserBridgeSlot (Reserved extension framework):
   Clean hook where you can later connect a user-logged-in browser extension / local CDP bridge
   to send prompts to your open Web Gemini tab and capture the response automatically.
"""

from __future__ import annotations

import re
from typing import Any

from summarizers.base import (
    BaseSummarizer,
    SummaryResult,
    render_batch_prompt,
    render_single_prompt,
)


def extract_chinese_title_from_summary(summary_text: str) -> str:
    """Extract optional '中文标题：...' line from Gemini/DeepSeek summary."""
    if not summary_text:
        return ""
    m = re.search(r"(?:中文标题)\s*\*?\*?\s*[:：]\s*\*?\*?\s*([^\n\r]+)", summary_text)
    if not m:
        return ""
    return m.group(1).strip(" *`「」《》")


def parse_batch_gemini_response(raw_text: str) -> dict[int, str]:
    """Parse Gemini's batch response formatted with [PAPER_ID: <id>] markers.

    Returns {paper_id: summary_markdown}.
    """
    if not raw_text or not raw_text.strip():
        return {}

    pattern = re.compile(r"\[?\s*PAPER_ID\s*[:：]\s*(\d+)\s*\]?", re.IGNORECASE)
    matches = list(pattern.finditer(raw_text))
    if not matches:
        return {}

    parsed: dict[int, str] = {}
    for idx, match in enumerate(matches):
        paper_id = int(match.group(1))
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw_text)
        body = raw_text[start:end].strip(" \n\r-*#")
        if body:
            parsed[paper_id] = body
    return parsed


class WebGeminiHandoffSummarizer(BaseSummarizer):
    """Default zero-cost Web Gemini workflow: prompt generation + one-click Gemini web handoff."""

    provider_id = "web_gemini_handoff"
    display_name = "网页端 Gemini（一键协同模式 · 推荐）"
    description = (
        "100% 免费且零风控：自动组装科研阅读提示词（含摘要或本地 PDF 正文），"
        "一键复制并打开 Gemini 网页版，阅读后一键粘贴回填到软件数据库（支持批量解析）。"
    )
    is_free = True

    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_single_prompt(paper, settings.get("gemini_prompt_template", ""))
        target_url = settings.get("gemini_web_url", "https://gemini.google.com/app")
        return SummaryResult(
            mode="handoff",
            provider_id=self.provider_id,
            prompt_text=prompt,
            target_url=target_url,
            message="已生成网页端 Gemini 阅读提示词：点击复制并打开 Gemini，完成后粘贴回填即可保存。",
        )

    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_batch_prompt(papers, settings.get("batch_prompt_template", ""))
        target_url = settings.get("gemini_web_url", "https://gemini.google.com/app")
        return SummaryResult(
            mode="handoff",
            provider_id=self.provider_id,
            prompt_text=prompt,
            target_url=target_url,
            message=f"已生成 {len(papers)} 篇论文的批量 Gemini 阅读提示词，完成后整段粘贴即可自动拆分入库。",
        )


class WebGeminiBrowserBridgeSlot(BaseSummarizer):
    """Reserved framework slot for future Web Gemini browser bridge / extension integration.

    How to extend later:
    - Implement `_dispatch_to_browser_bridge(prompt: str, settings: dict) -> str`
      to communicate with a local browser extension (e.g., WebSocket on localhost)
      or an already-logged-in Chrome tab via DevTools Protocol (CDP).
    - No UI or database changes needed: returning `SummaryResult(mode="direct", summary_text=...)`
      will automatically save the summary into SQLite and update the dashboard.
    """

    provider_id = "web_gemini_bridge_slot"
    display_name = "网页端 Gemini 自动桥接（预留扩展接口）"
    description = (
        "预留框架槽位：可在 summarizers/web_gemini.py 中接入浏览器插件或本地已登录浏览器桥接，"
        "实现向已打开的 Gemini 网页自动投喂并回传总结。"
    )
    is_free = True

    async def _dispatch_to_browser_bridge(
        self, prompt: str, settings: dict[str, str]
    ) -> str | None:
        """Override this method when wiring up a local Chrome extension / CDP bridge."""
        return None

    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_single_prompt(paper, settings.get("gemini_prompt_template", ""))
        target_url = settings.get("gemini_web_url", "https://gemini.google.com/app")
        response = await self._dispatch_to_browser_bridge(prompt, settings)
        if response:
            return SummaryResult(
                mode="direct",
                provider_id=self.provider_id,
                summary_text=response,
                prompt_text=prompt,
                target_url=target_url,
                message="已通过网页端 Gemini 桥接完成自动总结。",
            )
        return SummaryResult(
            mode="handoff",
            provider_id=self.provider_id,
            prompt_text=prompt,
            target_url=target_url,
            message=(
                "当前为预留的网页端 Gemini 桥接接口（尚未挂载本地浏览器插件/桥接服务），"
                "已自动降级为一键协同模式，可直接复制到 Gemini 网页版使用。"
            ),
        )

    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        prompt = render_batch_prompt(papers, settings.get("batch_prompt_template", ""))
        target_url = settings.get("gemini_web_url", "https://gemini.google.com/app")
        response = await self._dispatch_to_browser_bridge(prompt, settings)
        if response:
            return SummaryResult(
                mode="direct",
                provider_id=self.provider_id,
                summary_text=response,
                prompt_text=prompt,
                target_url=target_url,
                message="已通过网页端 Gemini 桥接完成批量总结。",
            )
        return SummaryResult(
            mode="handoff",
            provider_id=self.provider_id,
            prompt_text=prompt,
            target_url=target_url,
            message="桥接插件尚未挂载，已生成批量提示词供网页端 Gemini 使用。",
        )
