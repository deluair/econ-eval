"""Numeric-tolerance grader (objective)."""
from __future__ import annotations

import math
import re

from econ_eval.models import Grade, Task

_NUM = re.compile(r"[-+]?(?:\d+(?:,\d+)*(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?")
_ANSWER_LABEL = re.compile(r"\banswer[*_`]*\s*[:=]\s*(.*)$", re.IGNORECASE)
_CURRENCY_PREFIX = (
    r"(?:[$€£¥৳₹]|(?:USD|BDT|EUR|GBP|JPY|INR|CNY|RMB|CHF|AUD|CAD|SGD|Tk\.?)\s+)"
)
_SIGNED_CURRENCY = re.compile(rf"([+-])\s*{_CURRENCY_PREFIX}\s*(?=[\d.])", re.IGNORECASE)
_UNICODE_MINUS = re.compile(rf"[\u2212\u2013\ufe63\uff0d]\s*(?=[\d.]|{_CURRENCY_PREFIX})", re.IGNORECASE)


def _normalize_numeric_text(text: str) -> str:
    """Normalize Unicode minus/en-dash signs and signed currency prefixes."""
    normalized = _UNICODE_MINUS.sub("-", text)
    return _SIGNED_CURRENCY.sub(r"\1", normalized)


def _to_float(s: str) -> float | None:
    try:
        val = float(s.replace(",", ""))
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def extract_number(text: str) -> float | None:
    """Extract the final answer number, preferring explicit ANSWER: lines."""
    clean = _normalize_numeric_text(text)
    lines = clean.splitlines()
    # First pass: explicit "ANSWER:" / "ANSWER =" label (parse the RHS only).
    for line in reversed(lines):
        label = _ANSWER_LABEL.search(line)
        if label:
            m = _NUM.findall(label.group(1))
            if m:
                val = _to_float(m[-1])
                if val is not None:
                    return val
                # Explicit ANSWER: line carried a non-finite overflow token (e.g. 1e999):
                # do not fall back to unrelated earlier numbers in the completion.
                return None
    # Second pass: fallback line mentioning "answer" without explicit delimiter.
    for line in reversed(lines):
        if "answer" in line.lower():
            m = _NUM.findall(line)
            if m:
                val = _to_float(m[-1])
                if val is not None:
                    return val
    m = _NUM.findall(clean)
    return _to_float(m[-1]) if m else None


def relative_error(got: float, ref: float) -> float:
    """Non-negative relative error |got - ref| / |ref| (or |got| when ref == 0)."""
    if not math.isfinite(ref):
        raise ValueError(f"reference must be finite, got {ref!r}")
    if not math.isfinite(got):
        return math.inf
    return abs(got - ref) / abs(ref) if ref != 0 else abs(got)


def grade(task: Task, text: str) -> Grade:
    raw_ref = task.grader["reference"]
    if isinstance(raw_ref, bool) or not math.isfinite(float(raw_ref)):
        raise ValueError(f"reference must be finite numeric, got {raw_ref!r}")
    ref = float(raw_ref)
    raw_tol = task.grader.get("tolerance_pct", 0.5)
    if isinstance(raw_tol, bool) or not math.isfinite(float(raw_tol)) or float(raw_tol) < 0:
        raise ValueError(f"tolerance_pct must be finite and non-negative, got {raw_tol!r}")
    tol_pct = float(raw_tol)
    tol = tol_pct / 100.0
    got = extract_number(text)
    if got is None:
        return Grade(0.0, False, "no number found")
    rel = relative_error(got, ref)
    passed = rel <= tol
    return Grade(1.0 if passed else 0.0, passed, f"got={got} ref={ref} rel={rel:.4f}")
