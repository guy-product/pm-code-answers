"""The citation check: a line stays only if a citation holds up against the pinned code."""

import re
from pathlib import Path

MAX_SPAN = 80        # longest cited range, in lines
SLACK = 2            # lines either side where the quote may sit
MIN_QUOTE = 6        # shortest quote, in characters, after whitespace is collapsed
SNIPPET_MAX = 40     # lines kept for the page


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def safe_path(root: Path, raw: str) -> Path | None:
    rel = raw.strip().replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    if not rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        return None
    path = (root / rel).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    return path if path.is_file() else None


def check_citation(root: Path, cite: dict) -> tuple[dict | None, str]:
    """Return (checked citation with snippet, "") or (None, reason)."""
    path = safe_path(root, str(cite.get("path", "")))
    if path is None:
        return None, "file not in the code"
    try:
        start, end = int(cite.get("start_line", 0)), int(cite.get("end_line", 0))
    except (TypeError, ValueError):
        return None, "bad line numbers"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not (1 <= start <= end <= len(lines)) or end - start + 1 > MAX_SPAN:
        return None, "lines out of range"
    quote = norm(str(cite.get("quote", "")))
    if len(quote) < MIN_QUOTE:
        return None, "quote too short"
    lo, hi = max(1, start - SLACK), min(len(lines), end + SLACK)
    if quote not in norm("\n".join(lines[lo - 1:hi])):
        return None, "quote not at those lines"
    rel = path.relative_to(root.resolve()).as_posix()
    snippet_end = min(end, start + SNIPPET_MAX - 1)
    return {
        "path": rel,
        "start_line": start,
        "end_line": end,
        "quote": quote,
        "snippet": "\n".join(lines[start - 1:snippet_end]),
    }, ""


MAX_FILE = 1_000_000  # bytes; larger files are skipped by the search recount
SAMPLE_HITS = 5
MIN_TERM = 3          # shorter search terms match everything and prove nothing


def text_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name == ".pm-code-answers-complete":
            continue
        if path.stat().st_size > MAX_FILE:
            continue
        data = path.read_bytes()
        if b"\0" in data[:8000]:
            continue
        yield path, data.decode("utf-8", errors="replace")


def recount_searches(searched: list, root: Path) -> tuple[list[dict], int]:
    """Run every search Claude says it ran, ourselves: literal text, case ignored."""
    terms = []
    for item in searched or []:
        # "vonage / nexmo" is two searches; as one literal it would never match
        for term in re.split(r"\s*(?:/|\||,|\bor\b)\s*", str(item.get("term", ""))):
            term = term.strip()
            if len(term) >= MIN_TERM and term.lower() not in {t["term"].lower() for t in terms}:
                terms.append({"term": term, "matches": 0, "files": 0, "hits": []})
    files = 0
    for path, text in text_files(root):
        files += 1
        low = text.lower()
        for t in terms:
            needle = t["term"].lower()
            if needle not in low:
                continue
            t["files"] += 1
            for n, line in enumerate(text.splitlines(), 1):
                if needle in line.lower():
                    t["matches"] += 1
                    if len(t["hits"]) < SAMPLE_HITS:
                        t["hits"].append({"path": path.relative_to(root).as_posix(),
                                          "line": n, "text": line.strip()[:200]})
    return terms, files


def check_answer(raw: dict, root: Path) -> dict:
    """Keep each answer line that has at least one citation that holds up.

    A "no" rests on cited code (a rule that blocks it) or on searches that found
    nothing (a missing feature). Each search is re-run here. A "no" with neither
    becomes "not_in_code".
    """
    kept, dropped = [], []
    for line in raw.get("lines") or []:
        text = norm(str(line.get("text", "")))
        if not text:
            continue
        good, reasons = [], []
        for cite in line.get("citations") or []:
            checked, why = check_citation(root, cite)
            if checked:
                good.append(checked)
            else:
                reasons.append(f"{cite.get('path')}:{cite.get('start_line')}: {why}")
        if good:
            kept.append({"text": text, "citations": good})
        else:
            dropped.append({"text": text, "reasons": reasons or ["no citation"]})
    verdict = raw.get("verdict", "not_in_code")
    searched, files = recount_searches(raw.get("searched"), root)
    if verdict == "no":
        if not searched and not kept:
            verdict = "not_in_code"
    elif not kept:
        verdict = "not_in_code"
    return {"verdict": verdict, "lines": kept, "dropped": dropped,
            "searched": searched, "files_searched": files}
