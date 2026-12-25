"""Code-execution grader: run model code + task assertions in a subprocess."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from econ_eval.models import Grade, Task

_INFO_TAG = re.compile(r"^[A-Za-z0-9_+-]*$")
_PYTHON_INFO_META = re.compile(
    r"^(python3?|py)(?:[\s:]+(?:(?:title|filename|file)=)?[A-Za-z0-9_./\"'-]+)+$",
    re.IGNORECASE,
)
_PYTHON_TAGS = {"python", "python3", "py"}


def _extract_code(text: str) -> str:
    """Extract Python code from fenced markdown blocks, preferring python-tagged fences."""
    if "```" in text:
        parts = text.split("```")
        py_blocks: list[str] = []
        all_blocks: list[str] = []
        for i in range(1, len(parts), 2):
            raw = parts[i]
            tag = ""
            body = raw
            if "\n" in raw:
                first, rest = raw.split("\n", 1)
                first_s = first.strip()
                if _INFO_TAG.fullmatch(first_s):
                    tag = first_s.lower()
                    body = rest
                else:
                    meta = _PYTHON_INFO_META.fullmatch(first_s)
                    if meta:
                        tag = meta.group(1).lower()
                        body = rest
            all_blocks.append(body)
            if tag in _PYTHON_TAGS:
                py_blocks.append(body)
        candidates = py_blocks or all_blocks
        if candidates:
            return max(candidates, key=len)
    return text


def grade(task: Task, text: str) -> Grade:
    code = _extract_code(text)
    assertions = task.grader.get("assertions", "")
    raw_timeout = task.grader.get("timeout_s", 20)
    if isinstance(raw_timeout, bool) or not isinstance(raw_timeout, int) or raw_timeout < 1:
        raise ValueError(f"timeout_s must be an int >= 1, got {raw_timeout!r}")
    timeout_s = raw_timeout
    script = code + "\n\n# --- task assertions ---\n" + assertions + "\n"
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "candidate.py"
        p.write_text(script, encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, str(p)],
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                cwd=d,
            )
        except subprocess.TimeoutExpired:
            return Grade(0.0, False, "timeout")
    passed = proc.returncode == 0
    detail = "ok" if passed else (proc.stderr.strip().splitlines() or ["error"])[-1]
    return Grade(1.0 if passed else 0.0, passed, detail[:200])
