"""Registry for pluggable paper summarizer providers."""

from __future__ import annotations

from summarizers.api_adapters import OllamaLocalSummarizer, OpenAICompatibleSummarizer
from summarizers.base import BaseSummarizer
from summarizers.deepseek_api import DeepSeekAPISummarizer, test_deepseek_connection
from summarizers.gemini_api import GeminiFreeAPISummarizer, test_gemini_connection
from summarizers.web_gemini import (
    WebGeminiBrowserBridgeSlot,
    WebGeminiHandoffSummarizer,
    extract_chinese_title_from_summary,
    parse_batch_gemini_response,
)

PROVIDERS: dict[str, BaseSummarizer] = {
    "deepseek_api": DeepSeekAPISummarizer(),
    "gemini_free_api": GeminiFreeAPISummarizer(),
    "web_gemini_handoff": WebGeminiHandoffSummarizer(),
    "web_gemini_bridge_slot": WebGeminiBrowserBridgeSlot(),
    "ollama_local": OllamaLocalSummarizer(),
    "openai_compatible": OpenAICompatibleSummarizer(),
}


def get_summarizer(provider_id: str) -> BaseSummarizer:
    return PROVIDERS.get(provider_id, PROVIDERS["web_gemini_handoff"])


def list_providers() -> list[dict[str, object]]:
    return [
        {
            "id": p.provider_id,
            "name": p.display_name,
            "description": p.description,
            "is_free": p.is_free,
        }
        for p in PROVIDERS.values()
    ]


__all__ = [
    "PROVIDERS",
    "extract_chinese_title_from_summary",
    "get_summarizer",
    "list_providers",
    "parse_batch_gemini_response",
    "test_deepseek_connection",
    "test_gemini_connection",
]
