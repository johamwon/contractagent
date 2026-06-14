"""
合同文本切块。按页拆分后做滑动窗口，保留页码。
"""
from __future__ import annotations

import re

from backend.config import settings

_PAGE_RE = re.compile(r"=====\s*第\s*(\d+)\s*页\s*=====")


def _split_pages(full_text: str) -> list[tuple[int, str]]:
    """返回 [(page_no, body), ...]。无分页标记时整体记为第 1 页。"""
    matches = list(_PAGE_RE.finditer(full_text))
    if not matches:
        return [(1, full_text)]
    pages: list[tuple[int, str]] = []
    for i, m in enumerate(matches):
        page_no = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
        body = full_text[start:end].strip()
        if body:
            pages.append((page_no, body))
    return pages


def chunk_text(full_text: str, size: int | None = None,
               overlap: int | None = None) -> list[dict]:
    """返回 [{chunk_index, text, page}]。"""
    size = size or settings.chunk_size
    overlap = overlap or settings.chunk_overlap
    chunks: list[dict] = []
    idx = 0
    for page_no, body in _split_pages(full_text):
        pos = 0
        n = len(body)
        while pos < n:
            piece = body[pos: pos + size]
            if piece.strip():
                chunks.append({"chunk_index": idx, "text": piece.strip(), "page": page_no})
                idx += 1
            if pos + size >= n:
                break
            pos += size - overlap
    return chunks
