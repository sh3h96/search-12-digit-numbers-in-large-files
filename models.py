"""Data models for the search application."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

WILDCARD_TOKEN = "SEC"
WILDCARD_LENGTH = 3  # SEC = 3 unknown digits

@dataclass
class SearchPattern:
    """A parsed user search pattern.

    Example:
        raw      = "2015549SEC743"
        prefix   = "2015549"
        suffix   = "743"
        wildcard_length = 3
        expected_length = 13   (7 + 3 + 3)
    """

    raw: str
    prefix: str
    suffix: str
    wildcard_length: int
    expected_length: int

    @classmethod
    def parse(cls, raw_pattern: str) -> "SearchPattern":
        text = raw_pattern.strip().upper()
        if not text:
            raise ValueError("Empty pattern")

        # Pattern with no wildcard -> treat as a literal number
        if WILDCARD_TOKEN not in text:
            return cls(
                raw=raw_pattern,
                prefix=text,
                suffix="",
                wildcard_length=0,
                expected_length=len(text),
            )

        parts = text.split(WILDCARD_TOKEN)
        wildcard_count = len(parts) - 1
        prefix = parts[0]
        suffix = parts[-1]
        wildcard_length = wildcard_count * WILDCARD_LENGTH
        expected_length = sum(len(p) for p in parts) + wildcard_length

        return cls(
            raw=raw_pattern,
            prefix=prefix,
            suffix=suffix,
            wildcard_length=wildcard_length,
            expected_length=expected_length,
        )

@dataclass
class SearchResult:
    """A single result returned to the UI."""

    pattern: str
    number: str
    similarity: float  # 0.0 .. 1.0  (1.0 = exact)
    is_exact: bool

    @property
    def similarity_pct(self) -> str:
        return f"{self.similarity * 100:.2f}%"

    @property
    def kind(self) -> str:
        return "Exact" if self.is_exact else "Similar"

@dataclass
class SearchReport:
    """Aggregated results for one or more patterns."""

    results: List[SearchResult]
    elapsed_ms: float
