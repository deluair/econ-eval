"""Judge grader: rubric scoring and blind, order-swapped pairwise."""
from __future__ import annotations

import json
import re

from econ_eval.models import Grade, Task

_RUBRIC_PROMPT = """You are a strict, neutral grader. Score the ANSWER against each rubric point.
Return ONLY a JSON object mapping each point's index (as a string) to 0 or 1.

RUBRIC:
{rubric}

QUESTION:
{question}

ANSWER:
{answer}
"""

_PAIRWISE_PROMPT = """You are a strict, neutral judge. Two answers (A and B) respond to the same task.
Pick the better one. Return ONLY one token: A, B, or TIE.

TASK:
{question}

ANSWER A:
{a}

ANSWER B:
{b}
"""

_EXACT_VERDICT = re.compile(r"^[\s*_`'\"]*(A|B|TIE)[\s*_`'\".,!]*$", re.IGNORECASE)
_ANSWER_VERDICT = re.compile(
    r"\b(?:answer|verdict|winner|choice)[*_`]*\s*(?:[:=]\s*|\s+)[*_`'\"]*(A|B|TIE)\b",
    re.IGNORECASE,
)
_TIE_WORD = re.compile(r"\b(tie|tied|equal|draw|neither)\b", re.IGNORECASE)


def _parse_json(text: str) -> dict | None:
    """Extract the last valid JSON object from judge output without greedy brace matching."""
    decoder = json.JSONDecoder()
    objs: list[dict] = []
    idx = 0
    n = len(text)
    while idx < n:
        pos = text.find("{", idx)
        if pos == -1:
            break
        try:
            obj, end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            idx = pos + 1
            continue
        if isinstance(obj, dict):
            objs.append(obj)
        idx = max(end, pos + 1)
    if not objs:
        return None
    # Prefer the last dict containing integer-like keys (rubric indices).
    for obj in reversed(objs):
        if any(str(k).strip().isdigit() for k in obj):
            return obj
    return objs[-1]


def _score_bit(raw: object) -> int:
    if isinstance(raw, bool):
        return 1 if raw else 0
    if isinstance(raw, (int, float)):
        return 1 if raw == 1 else 0
    if isinstance(raw, str):
        s = raw.strip().lower()
        if s in ("1", "1.0", "true", "yes"):
            return 1
    return 0


def rubric_score(judge, task: Task, text: str) -> Grade:
    points = task.grader["rubric"]
    rubric = "\n".join(f"{i}: {p}" for i, p in enumerate(points))
    prompt = _RUBRIC_PROMPT.format(rubric=rubric, question=task.prompt, answer=text)
    out = judge.run(prompt).text
    scores = _parse_json(out)
    if scores is None:
        return Grade(0.0, False, f"0/{len(points)} rubric points (judge_parse_error)")
    norm = {str(k).strip(): v for k, v in scores.items()}
    if points and not any(str(i) in norm for i in range(len(points))):
        return Grade(0.0, False, f"0/{len(points)} rubric points (missing_rubric_keys)")
    hits = sum(
        1
        for i in range(len(points))
        if _score_bit(norm.get(str(i), 0)) == 1
    )
    frac = hits / len(points) if points else 0.0
    return Grade(frac, frac >= 0.5, f"{hits}/{len(points)} rubric points")


def _parse_verdict(raw: str) -> float:
    """Parse A / B / TIE without letting words like 'Answer B' or 'Both' mis-match."""
    cleaned = raw.strip()
    if not cleaned:
        return 0.5
    # Check whole output, then last non-empty line, then first non-empty line for exact token.
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    for candidate in (cleaned, lines[-1], lines[0]):
        m = _EXACT_VERDICT.match(candidate)
        if m:
            tok = m.group(1).upper()
            return 1.0 if tok == "A" else (0.0 if tok == "B" else 0.5)
    # Explicit labeled verdicts ("Verdict: A", "Answer: **B**") take precedence over prose words.
    m_ans = list(_ANSWER_VERDICT.finditer(cleaned))
    if m_ans:
        tok = m_ans[-1].group(1).upper()
        return 1.0 if tok == "A" else (0.0 if tok == "B" else 0.5)
    if _TIE_WORD.search(cleaned):
        return 0.5
    return 0.5


def _verdict(judge, question: str, a: str, b: str) -> float:
    out = judge.run(_PAIRWISE_PROMPT.format(question=question, a=a, b=b)).text
    return _parse_verdict(out)


def pairwise(judge, task: Task, text_a: str, text_b: str) -> float:
    """Score for A vs B in [0,1], averaged over A/B-swapped runs to cancel position bias."""
    v1 = _verdict(judge, task.prompt, text_a, text_b)            # A in slot A
    v2 = _verdict(judge, task.prompt, text_b, text_a)            # A in slot B -> invert
    return (v1 + (1.0 - v2)) / 2.0
