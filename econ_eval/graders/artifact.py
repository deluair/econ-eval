"""Artifact grader for `agent`-track tasks: grade files left in the workdir.

Two modes, selected by ``grader.mode``:

- ``numeric-on-file``: read ``grader.file`` (relative to the workdir),
  find the last number matching ``grader.pattern`` (a regex with an
  optional capture group; defaults to the numeric grader's number
  pattern), and compare against ``grader.reference`` within
  ``grader.tolerance_pct`` percent — the same non-negative relative-error
  rule as the numeric grader.
- ``assertions-on-file``: run ``grader.assertions`` (a Python snippet)
  with the workdir as cwd, code_exec style; exit 0 passes.

The workdir is passed explicitly by the runner (``grade(task, text,
workdir)``); ``text`` is ignored except in the failure detail.
"""
from __future__ import annotations

import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from econ_eval.graders import numeric as numeric_mod
from econ_eval.models import Grade, Task


def _resolve(workdir, rel: str) -> Path:
    if workdir is None:
        raise ValueError("artifact grader needs a workdir")
    p = (Path(workdir) / rel).resolve()
    base = Path(workdir).resolve()
    if p != base and base not in p.parents:
        raise ValueError(f"path escapes workdir: {rel!r}")
    return p


def _grade_numeric(task: Task, workdir) -> Grade:
    g = task.grader
    rel = g.get("file")
    if not rel:
        return Grade(0.0, False, "artifact grader needs `file:`")
    raw_ref = g["reference"]
    if isinstance(raw_ref, bool) or not math.isfinite(float(raw_ref)):
        raise ValueError(f"reference must be finite numeric, got {raw_ref!r}")
    ref = float(raw_ref)
    raw_tol = g.get("tolerance_pct", 0.5)
    if isinstance(raw_tol, bool) or not math.isfinite(float(raw_tol)) or float(raw_tol) < 0:
        raise ValueError(f"tolerance_pct must be finite and non-negative, got {raw_tol!r}")
    tol_pct = float(raw_tol)
    tol = tol_pct / 100.0
    try:
        content = _resolve(workdir, rel).read_text(encoding="utf-8")
    except (ValueError, OSError) as e:
        return Grade(0.0, False, f"cannot read {rel}: {e}"[:200])
    pattern = g.get("pattern")
    if pattern:
        try:
            matches = re.findall(pattern, content)
        except re.error as e:
            return Grade(0.0, False, f"bad pattern: {e}"[:200])
        if not matches:
            return Grade(0.0, False, f"pattern found no match in {rel}")
        raw = matches[-1] if isinstance(matches[-1], str) else matches[-1][0]
        got = numeric_mod._to_float(numeric_mod._normalize_numeric_text(raw))
        if got is None:
            return Grade(0.0, False, f"match {raw!r} is not a number")
    else:
        got = numeric_mod.extract_number(content)
        if got is None:
            return Grade(0.0, False, f"no number found in {rel}")
    rel_err = numeric_mod.relative_error(got, ref)
    passed = rel_err <= tol
    return Grade(1.0 if passed else 0.0, passed, f"got={got} ref={ref} rel={rel_err:.4f}")


def _grade_assertions(task: Task, workdir) -> Grade:
    g = task.grader
    assertions = g.get("assertions", "")
    if not assertions.strip():
        return Grade(0.0, False, "artifact grader needs `assertions:`")
    if workdir is None:
        return Grade(0.0, False, "artifact grader needs a workdir")
    raw_timeout = g.get("timeout_s", 20)
    if isinstance(raw_timeout, bool) or not isinstance(raw_timeout, int) or raw_timeout < 1:
        raise ValueError(f"timeout_s must be an int >= 1, got {raw_timeout!r}")
    timeout_s = raw_timeout
    with tempfile.NamedTemporaryFile(
        "w", suffix=".py", dir=workdir, delete=False, encoding="utf-8"
    ) as f:
        f.write(assertions + "\n")
        target = Path(f.name)
    try:
        proc = subprocess.run(
            [sys.executable, str(target)],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            cwd=workdir,
        )
    except subprocess.TimeoutExpired:
        return Grade(0.0, False, "timeout")
    finally:
        target.unlink(missing_ok=True)
    passed = proc.returncode == 0
    detail = "ok" if passed else (proc.stderr.strip().splitlines() or ["error"])[-1]
    return Grade(1.0 if passed else 0.0, passed, detail[:200])


def grade(task: Task, text: str, workdir=None) -> Grade:
    mode = task.grader.get("mode", "numeric-on-file")
    if mode == "numeric-on-file":
        return _grade_numeric(task, workdir)
    if mode == "assertions-on-file":
        return _grade_assertions(task, workdir)
    return Grade(0.0, False, f"unknown artifact mode {mode!r}")
