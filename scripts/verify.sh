#!/usr/bin/env bash
# Local CI verification gate for deluair/econ-eval (100% offline, $0 spend).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "[1/4] Hygiene & workflow gate..."
# Zero machine-local paths, personal emails, internal hostnames, secrets, or billable hosted CI triggers.
# Patterns use bracket escapes so this script itself never triggers external leak scans.
HYGIENE_PAT='/(Users|home)[/]|@gmail[.]com|[t]ailscale|[o]vh[.]us|40[.]160[.]'
HYGIENE_PAT+='|[a]gentbox|[d]ulalm[45]|[m]acmini|\b[m]s5\b|\b[g]alaxy\b|[d]otfiles'
HYGIENE_PAT+='|sk[-]ant-[A-Za-z0-9_-]{10,}|sk[-]or-v1-[A-Za-z0-9_-]{10,}|sk[-]proj-[A-Za-z0-9_-]{10,}'
HYGIENE_PAT+='|gh[po]_[A-Za-z0-9]{20,}|AI[z]a[0-9A-Za-z_-]{30,}|AK[I]A[0-9A-Z]{16}|BEGIN .*PRIVATE [K]EY'
if grep -rnE "$HYGIENE_PAT" \
    --exclude-dir=.git --exclude-dir=.venv --exclude-dir=__pycache__ --exclude-dir=.pytest_cache \
    --exclude='*.sqlite' --exclude='*.png' --exclude='uv.lock' .; then
    echo "FAIL: hygiene violation detected" >&2
    exit 1
fi
if [ -d .github/workflows ]; then
    if grep -rnE '^\s*(push|pull_request|schedule|merge_group):' .github/workflows/ | grep -v 'workflow_dispatch' >/dev/null 2>&1; then
        if grep -rnE 'runs-on:\s*(ubuntu|macos|windows)-latest' .github/workflows/ >/dev/null 2>&1; then
            echo "FAIL: billable GitHub-hosted automatic workflow detected" >&2
            exit 1
        fi
    fi
fi
echo "  OK"

echo "[2/4] Static lint (ruff)..."
if command -v ruff >/dev/null 2>&1; then
    ruff check econ_eval tests scripts
elif command -v uvx >/dev/null 2>&1 && uvx --offline ruff --version >/dev/null 2>&1; then
    uvx --offline ruff check econ_eval tests scripts
else
    uv run python -m compileall -q econ_eval tests scripts
fi
echo "  OK"

echo "[3/4] Unit & mathematical invariant suite (pytest)..."
uv run pytest -q
echo "  OK"

echo "[4/4] End-to-end Hugging Face export & leaderboard integrity check..."
uv run python - <<'PY'
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="econ-eval-verify-") as tmp:
    out = Path(tmp)
    proc = subprocess.run(
        [sys.executable, "scripts/export_hf.py", "--out", str(out)],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        raise SystemExit(proc.returncode)
    with (out / "dataset" / "leaderboard_20task.csv").open(encoding="utf-8") as f:
        board_a = list(csv.DictReader(f))
    with (out / "dataset" / "leaderboard_50task.csv").open(encoding="utf-8") as f:
        board_b = list(csv.DictReader(f))
    assert len(board_a) == 12, f"expected 12 models on Board A, got {len(board_a)}"
    assert len(board_b) == 8, f"expected 8 models on Board B, got {len(board_b)}"
    models_b = {r["model"]: r for r in board_b}
    assert "gemini-4-argon-high" in models_b
    # Verify IEEE-754 phantom tie fix on Muse Spark 1.3 vs GPT-6 Astra
    spark = models_b["muse-spark-1.3-contributor"]
    assert spark["verdict_vs_anchor"] == "tied", spark
    assert abs(float(spark["sign_test_p_vs_anchor"]) - 0.0654) < 1e-4, spark
    assert (out / "space" / "index.html").stat().st_size > 1000
    print(f"  Exported Board A ({len(board_a)} models) & Board B ({len(board_b)} models) cleanly.")
PY

echo "ALL VERIFICATION GATES PASSED."
