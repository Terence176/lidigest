"""Base interfaces for pluggable paper summarizers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SummaryResult:
    """Unified output returned by any summarizer backend."""

    mode: str  # "handoff" (copy/open web UI) | "direct" (automated summary returned) | "unconfigured"
    provider_id: str
    summary_text: str = ""
    prompt_text: str = ""
    target_url: str = ""
    message: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def build_paper_content(paper: dict[str, Any]) -> str:
    """Prefer extracted PDF full-text excerpt if available, otherwise fall back to abstract."""
    full_text = (paper.get("full_text_excerpt") or "").strip()
    abstract = (paper.get("abstract") or "").strip()
    if full_text:
        return f"[已导入本地 PDF 正文节选]\n{full_text}"
    if abstract:
        return abstract
    return "（当前源未返回摘要，请结合标题、DOI 链接或拖入本地 PDF 后阅读）"


def render_single_prompt(paper: dict[str, Any], template: str) -> str:
    safe_map = {
        "id": paper.get("id", ""),
        "title": paper.get("title", ""),
        "journal": paper.get("journal", ""),
        "published_date": paper.get("published_date", ""),
        "authors": paper.get("authors", "") or "未知",
        "url": paper.get("url") or (f"https://doi.org/{paper.get('doi')}" if paper.get("doi") else ""),
        "doi": paper.get("doi", ""),
        "content": build_paper_content(paper),
    }
    try:
        return template.format(**safe_map)
    except Exception:
        return (
            f"请用中文总结以下锂电池论文：\n"
            f"标题：{safe_map['title']}\n期刊：{safe_map['journal']}\n"
            f"链接：{safe_map['url']}\n内容：\n{safe_map['content']}"
        )


def render_batch_prompt(papers: list[dict[str, Any]], template: str) -> str:
    blocks: list[str] = []
    for paper in papers:
        content = build_paper_content(paper)
        if len(content) > 2500:
            content = content[:2500] + "...(节选)"
        topic_line = (
            f"命中专题：{paper.get('matched_topics')}\n"
            if paper.get("matched_topics")
            else ""
        )
        blocks.append(
            f"[PAPER_ID: {paper['id']}]\n"
            f"标题：{paper.get('title', '')}\n"
            f"作者：{paper.get('authors', '') or '未知'}\n"
            f"期刊：{paper.get('journal', '')} | 发表：{paper.get('published_date', '')} | 入库(北京时间)：{paper.get('fetched_date_bj', '')}\n"
            f"DOI：{paper.get('doi', '') or '无'}\n"
            f"原文链接：{paper.get('url', '')}\n"
            f"{topic_line}"
            f"参考摘要/内容：{content}\n"
        )
    papers_block = "\n---\n".join(blocks)
    try:
        return template.format(count=len(papers), papers_block=papers_block)
    except Exception:
        return f"请逐篇用中文总结以下 {len(papers)} 篇锂电池论文，并保留 [PAPER_ID: x] 标记：\n\n{papers_block}"


class BaseSummarizer(ABC):
    """Abstract base class for all paper summarization backends."""

    provider_id: str = "base"
    display_name: str = "Base Summarizer"
    description: str = ""
    is_free: bool = True

    @abstractmethod
    async def summarize_paper(
        self, paper: dict[str, Any], settings: dict[str, str]
    ) -> SummaryResult:
        """Summarize or prepare a single paper for summarization."""

    @abstractmethod
    async def summarize_batch(
        self, papers: list[dict[str, Any]], settings: dict[str, str]
    ) -> SummaryResult:
        """Summarize or prepare a batch of papers for summarization."""
