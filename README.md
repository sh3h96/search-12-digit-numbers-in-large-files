# Smart Search for 12-Digit Numbers in Large Files

A high-performance Python desktop application for searching huge TXT files
that contain millions of numeric records (typically 12-digit numbers, one per
line). It supports a custom wildcard syntax and falls back to fuzzy
similarity search when no exact match exists.

## Features

- **Modern GUI** built with [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter).
- **Load any TXT file** with one number per line — millions of rows supported.
- **Wildcard pattern search** using the token `SEC` to represent any 3 unknown digits.
  - Example: `2015549SEC743` matches every number of the form `2015549???743`.
- **Two-stage search**:
  1. **Exact stage** — finds every number that satisfies `startswith(prefix)` and `endswith(suffix)` with the correct total length.
  2. **Similarity stage** — only runs when stage 1 returns nothing. Returns the **top 10** closest numbers ranked by a similarity score (0%–100%).
- **Multi-pattern search** — paste many patterns (one per line) and search them all in a single click.
- **Export to CSV** — save the current result table to a CSV file.
- **Copy selected** — copy one or many selected numbers to the clipboard (also via double-click).
- **Dark / Light mode** toggle.
- **Threaded** loading and searching — the UI never freezes, even on huge files.

## How the search works

When the user types `2015549SEC743`:

| Component | Value |
|-----------|-------|
| Prefix    | `2015549` |
| Suffix    | `743` |
| Wildcard  | 3 unknown digits |
| Expected total length | 13 |

### Stage 1 — Exact match (very fast)

The engine keeps a **sorted copy** of every number in memory, so any prefix
range can be located in `O(log n)` using `bisect`. The candidate range is then
filtered by total length and suffix. Search time stays well under 1 ms even
for millions of rows.

### Stage 2 — Similarity fallback

If stage 1 returns no results, the engine scans only the numbers whose length
matches the pattern (kept in a length-bucketed dictionary built at load time).
Each candidate is scored by counting matching characters in the known
positions (the prefix and suffix regions). The top 10 results are selected
with `heapq.nlargest`, which is `O(n log 10)`.

## Project structure

```
project/
├── main.py              # Application entry point
├── ui.py                # CustomTkinter UI
├── search_engine.py     # In-memory index + two-stage search
├── models.py            # SearchPattern / SearchResult / SearchReport
├── requirements.txt
└── data/                # Place your TXT files here (optional)
```

## Installation

Requires **Python 3.12** (3.10+ should also work).

```bash
git clone https://github.com/sh3h96/search-12-digit-numbers-in-large-files.git
cd search-12-digit-numbers-in-large-files
python -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the app

```bash
python main.py
```

1. Click **Load File** and pick a `.txt` file (one number per line).
2. Type one or more patterns in the text area, e.g.:
   ```
   2015549SEC743
   2015521SEC274
   2015588SEC321
   ```
3. Click **Search**. Exact matches are highlighted in green; similar matches
   are highlighted in amber with their similarity percentage.
4. Use **Export CSV** or **Copy Selected** as needed.
5. Switch theme any time with **Toggle Theme**.

## Pattern syntax

| Token | Meaning |
|-------|---------|
| `SEC` | Exactly 3 unknown digits at this position |
| Anything else | Treated as a literal digit that must match |

A pattern can contain multiple `SEC` tokens, e.g. `2015SEC123SEC456`. Patterns
without `SEC` are treated as literal exact-number lookups.

## Performance benchmarks

Measured on a synthetic dataset of 200,000 random 12-digit numbers:

| Operation | Time |
|-----------|------|
| Load file & build indexes | ~0.3 s |
| Exact pattern search       | ~0.07 ms |
| Similarity fallback (top 10) | ~180 ms |

For 1,000,000 numbers, exact search remains under 1 ms thanks to the
`O(log n)` prefix lookup; the similarity fallback scales roughly linearly
(~1 s) and only runs when no exact match exists.

## Tech stack

- Python 3.12
- CustomTkinter (modern Tk-based GUI)
- Standard library: `bisect`, `heapq`, `difflib`, `threading`, `csv`
- Pandas (declared in `requirements.txt` for future analytics extensions)

## License

This project is provided as-is for educational and personal use.
