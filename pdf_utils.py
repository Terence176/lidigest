"""Local PDF text extraction utility for paywalled or downloaded papers."""

from __future__ import annotations

import io
import re

from pypdf import PdfReader


def extract_pdf_text(file_bytes: bytes, max_chars: int = 24000) -> tuple[str, int]:
    """Extract clean text from a PDF binary buffer.

    Returns (extracted_text, page_count).
    """
    reader = PdfReader(io.BytesIO(file_bytes))
    page_count = len(reader.pages)
    chunks: list[str] = []
    total_len = 0

    for idx, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if not text:
            continue
        header = f"\n--- [Page {idx + 1}] ---\n"
        piece = header + text
        if total_len + len(piece) > max_chars:
            remaining = max(0, max_chars - total_len)
            if remaining > 200:
                chunks.append(piece[:remaining] + "\n...[已截断，仅保留前段正文]...")
            break
        chunks.append(piece)
        total_len += len(piece)

    return "".join(chunks).strip(), page_count
