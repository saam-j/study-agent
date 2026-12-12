"""Configurable sentence-aware chunking that preserves page and heading metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.extraction import Block

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])|\n{2,}")


def estimate_tokens(text: str) -> int:
    """Cheap token estimate (~4 chars/token); avoids a tokenizer dependency."""
    return max(1, (len(text) + 3) // 4)


@dataclass
class Chunk:
    index: int
    content: str
    page_number: int | None
    heading: str | None
    token_count: int


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]


def _hard_split(sentence: str, max_tokens: int) -> list[str]:
    """Split an over-long 'sentence' (e.g. no punctuation) on whitespace."""
    words, parts, cur = sentence.split(), [], []
    for w in words:
        cur.append(w)
        if estimate_tokens(" ".join(cur)) >= max_tokens:
            parts.append(" ".join(cur))
            cur = []
    if cur:
        parts.append(" ".join(cur))
    return parts


def chunk_blocks(blocks: list[Block], target_tokens: int = 650, overlap_tokens: int = 80) -> list[Chunk]:
    if target_tokens <= 0:
        raise ValueError("target_tokens must be positive")
    if not 0 <= overlap_tokens < target_tokens:
        raise ValueError("overlap_tokens must be >= 0 and smaller than target_tokens")

    chunks: list[Chunk] = []

    for block in blocks:
        units: list[str] = []
        for s in _sentences(block.text):
            units.extend(_hard_split(s, target_tokens) if estimate_tokens(s) > target_tokens else [s])

        cur: list[str] = []
        cur_tokens = 0
        fresh = 0  # sentences in `cur` that are new (not carried over as overlap)

        def emit() -> None:
            content = " ".join(cur).strip()
            if content:
                chunks.append(Chunk(len(chunks), content, block.page_number, block.heading, estimate_tokens(content)))

        for unit in units:
            t = estimate_tokens(unit)
            if cur and cur_tokens + t > target_tokens:
                emit()
                carry: list[str] = []
                carry_tokens = 0
                for prev in reversed(cur):
                    pt = estimate_tokens(prev)
                    if carry_tokens + pt > overlap_tokens:
                        break
                    carry.insert(0, prev)
                    carry_tokens += pt
                cur, cur_tokens, fresh = carry, carry_tokens, 0
            cur.append(unit)
            cur_tokens += t
            fresh += 1
        if cur and fresh:
            emit()
    return chunks
