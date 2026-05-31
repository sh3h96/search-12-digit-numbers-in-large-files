"""High-performance search engine for huge TXT number files.

Design notes
------------
- The file is loaded **once** into memory.
- A **sorted** copy of the numbers is kept so that any prefix lookup
  becomes an O(log n) range query via :mod:`bisect`.
- Numbers are also bucketed by length so that similarity search only
  scans candidates that have the right length.
- Exact pattern search is therefore O(log n + k) where k is the size
  of the matching prefix range.
- Similarity fallback is O(n) but fast: it uses a cheap structural
  comparison (matching characters in the known prefix / suffix
  positions) rather than full Levenshtein distance.
"""
from __future__ import annotations

import bisect
import heapq
import os
import time
from difflib import SequenceMatcher
from typing import Callable, Dict, List, Optional, Tuple

from models import SearchPattern, SearchResult, SearchReport

ProgressCallback = Optional[Callable[[float, int], None]]

class SearchEngine:
    """In-memory index over a TXT file of numbers."""

    def __init__(self) -> None:
        self.numbers: List[str] = []
        self.sorted_numbers: List[str] = []
        self.length_groups: Dict[int, List[str]] = {}
        self.file_path: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Loading
    # ------------------------------------------------------------------ #
    def load_file(self, path: str, progress_cb: ProgressCallback = None) -> int:
        """Load a TXT file (one number per line) and build all indexes."""
        if not os.path.isfile(path):
            raise FileNotFoundError(path)

        size = os.path.getsize(path) or 1
        numbers: List[str] = []
        bytes_read = 0
        # Throttle progress so we do not flood the UI thread.
        next_report = 0

        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                bytes_read += len(line)
                num = line.strip()
                if num:
                    numbers.append(num)
                if progress_cb and len(numbers) >= next_report:
                    progress_cb(min(bytes_read / size, 1.0), len(numbers))
                    next_report = len(numbers) + 100_000

        self.numbers = numbers
        self.file_path = path

        # Sorted copy -> fast prefix range queries
        self.sorted_numbers = sorted(numbers)

        # Bucket by length -> fast similarity scan
        groups: Dict[int, List[str]] = {}
        for n in numbers:
            groups.setdefault(len(n), []).append(n)
        self.length_groups = groups

        if progress_cb:
            progress_cb(1.0, len(numbers))

        return len(numbers)

    # ------------------------------------------------------------------ #
    # Exact / pattern search
    # ------------------------------------------------------------------ #
    def _prefix_range(self, prefix: str) -> Tuple[int, int]:
        """Slice indices into ``sorted_numbers`` that start with ``prefix``."""
        if not prefix:
            return 0, len(self.sorted_numbers)
        lo = bisect.bisect_left(self.sorted_numbers, prefix)
        # Compute the exclusive upper bound by incrementing the last char.
        hi_key = prefix[:-1] + chr(ord(prefix[-1]) + 1)
        hi = bisect.bisect_left(self.sorted_numbers, hi_key)
        return lo, hi

    def search_exact(self, pattern: SearchPattern) -> List[str]:
        """Return every number matching the pattern's known parts."""
        lo, hi = self._prefix_range(pattern.prefix)
        candidates = self.sorted_numbers[lo:hi]

        if pattern.expected_length:
            candidates = [c for c in candidates if len(c) == pattern.expected_length]

        if pattern.suffix:
            suf = pattern.suffix
            candidates = [c for c in candidates if c.endswith(suf)]

        return candidates

    # ------------------------------------------------------------------ #
    # Similarity fallback
    # ------------------------------------------------------------------ #
    @staticmethod
    def _structural_similarity(pattern: SearchPattern, number: str) -> float:
        """Cheap scoring tuned for the prefix/suffix/wildcard structure.

        - Same length is required for the fast path.
        - Otherwise we fall back to ``difflib`` and damp the result.
        """
        if pattern.expected_length and len(number) != pattern.expected_length:
            target = pattern.prefix + ("0" * pattern.wildcard_length) + pattern.suffix
            return SequenceMatcher(None, target, number).ratio() * 0.7

        prefix = pattern.prefix
        suffix = pattern.suffix
        total = len(prefix) + len(suffix)
        if total == 0:
            return 1.0

        matches = 0
        # prefix region
        for i, ch in enumerate(prefix):
            if number[i] == ch:
                matches += 1
        # suffix region
        if suffix:
            offset = len(number) - len(suffix)
            for i, ch in enumerate(suffix):
                if number[offset + i] == ch:
                    matches += 1
        return matches / total

    def search_similar(
        self, pattern: SearchPattern, top_n: int = 10
    ) -> List[Tuple[str, float]]:
        """Return the ``top_n`` closest numbers to ``pattern``."""
        # Prefer candidates with the right length; otherwise scan everything.
        candidates = self.length_groups.get(pattern.expected_length) or self.numbers

        scored = ((n, self._structural_similarity(pattern, n)) for n in candidates)
        return heapq.nlargest(top_n, scored, key=lambda x: x[1])

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def search(self, raw_pattern: str, top_n: int = 10) -> List[SearchResult]:
        """Run two-stage search for a single pattern."""
        pattern = SearchPattern.parse(raw_pattern)

        exact = self.search_exact(pattern)
        if exact:
            return [
                SearchResult(
                    pattern=raw_pattern,
                    number=n,
                    similarity=1.0,
                    is_exact=True,
                )
                for n in exact
            ]

        similar = self.search_similar(pattern, top_n=top_n)
        return [
            SearchResult(
                pattern=raw_pattern,
                number=n,
                similarity=score,
                is_exact=False,
            )
            for n, score in similar
        ]

    def search_many(self, raw_patterns: List[str], top_n: int = 10) -> SearchReport:
        """Run search for many patterns at once."""
        start = time.perf_counter()
        all_results: List[SearchResult] = []
        for raw in raw_patterns:
            raw = raw.strip()
            if not raw:
                continue
            try:
                all_results.extend(self.search(raw, top_n=top_n))
            except ValueError:
                continue
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return SearchReport(results=all_results, elapsed_ms=elapsed_ms)

    # Convenience -------------------------------------------------------- #
    @property
    def count(self) -> int:
        return len(self.numbers)

    def is_loaded(self) -> bool:
        return bool(self.numbers)
