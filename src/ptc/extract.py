"""Answer extraction — the #1 silent killer of this kind of study.

Per pre-registration, extractors are validated on 50 hand-checked items per
benchmark before any accuracy number is trusted (see tests/ and later
data/extractor_validation/).

Each benchmark family registers extractors:
  - `boxed`   : last \\boxed{...} (AIME/MATH-500), fallback "final answer" patterns
  - `letter`  : multiple-choice letter (GPQA, MMLU-Pro, BBH where applicable)
  - `short`   : short factual answer (SimpleQA, TriviaQA, NQ)
  - `exactish`: raw trimmed text (code tasks verify by execution instead)
"""
from __future__ import annotations

import re
from typing import Optional

_LETTER_RE = re.compile(
    r"(?:answer|correct answer|choice|option)\s*(?:is)?\s*[:\-]?\s*\(?([A-J])\)?(?![A-Za-z])",
    re.IGNORECASE,
)
_LETTER_PREFIX_RE = re.compile(r"^\(?([A-J])\)?[\.\):]?\s*$", re.IGNORECASE)


def last_boxed(text: str) -> Optional[str]:
    """Return contents of the LAST \\boxed{...} (handles nested braces)."""
    idx = text.rfind("\\boxed")
    if idx == -1:
        return None
    start = text.find("{", idx)
    if start == -1:
        return None
    depth, i = 0, start
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i].strip()
        i += 1
    return text[start + 1:].strip() or None


_FINAL_RES = [
    re.compile(r"final answer\s*(?:is)?\s*[\"'\s]*([\-\+]?[\d\.\/,]+)", re.IGNORECASE),
    re.compile(r"answer\s*(?:is|:)\s*[\"'\s]*([\-\+]?[\d\.\/,]+)", re.IGNORECASE),
]
_NUM_RE = re.compile(r"[\+\-]?\d[\d,]*(?:\.\d+)?")


def extract_boxed(text: str) -> Optional[str]:
    val = last_boxed(text)
    if val is not None and val != "":
        return normalize_number(val)
    tail = text.strip()[-800:]
    for rx in _FINAL_RES:
        m = rx.search(tail)
        if m:
            return normalize_number(m.group(1))
    # fallback: last number in the tail (AIME answers are integers 0-999)
    nums = _NUM_RE.findall(tail)
    if nums:
        return normalize_number(nums[-1])
    return None


def extract_letter(text: str) -> Optional[str]:
    m = None
    for rx in (_LETTER_RE,):
        m = rx.search(text)
        if m:
            break
    if m:
        return m.group(1).upper()
    for line in text.strip().splitlines()[::-1]:
        m = _LETTER_PREFIX_RE.match(line.strip())
        if m:
            return m.group(1).upper()
    return None


def extract_short(text: str) -> Optional[str]:
    """Short factual answer: heuristic first-strong-line; validated per benchmark."""
    text = text.strip()
    m = re.search(r"final answer(?: is|:)?\s*[:\-]?\s*(.+)", text, re.IGNORECASE)
    if m:
        return m.group(1).strip(" .\"'\n")
    for line in text.strip().splitlines()[::-1]:
        s = line.strip()
        if 0 < len(s) <= 120 and not s.startswith(("#", "-", "*")):
            return s.strip(" .\"'")
    return text[:120] if text else None


def extract_exactish(text: str) -> Optional[str]:
    return text.strip()


EXTRACTORS = {"boxed": extract_boxed, "letter": extract_letter,
             "short": extract_short, "exactish": extract_exactish}


def extract(text: str, family: str) -> Optional[str]:
    return EXTRACTORS[family](text)


def normalize_number(s: str) -> Optional[str]:
    s = s.strip().replace(",", "").replace("$", "")
    try:
        f = float(s)
        return str(int(f)) if f == int(f) else str(f)
    except ValueError:
        return s.strip()


def answers_equal(pred: Optional[str], gold: str) -> bool:
    """Exact-match after normalization (math); gold types vary by benchmark."""
    if pred is None:
        return False
    g = normalize_number(str(gold))
    p = normalize_number(pred)
    return p == g


def majority_vote(answers: list[Optional[str]]) -> Optional[str]:
    """Majority among non-None answers; ties broken by first-encounter order."""
    counts: dict[str, int] = {}
    for a in answers:
        if a is None:
            continue
        counts[a] = counts.get(a, 0) + 1
    if not counts:
        return None
    best = max(counts.items(), key=lambda kv: kv[1])
    return best[0]
