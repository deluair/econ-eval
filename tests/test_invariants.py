"""Mathematical, statistical, grader, adapter, and data-integrity invariant tests."""
from __future__ import annotations

import itertools
import json
import math
import sqlite3
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import yaml

from econ_eval import stats
from econ_eval.__main__ import _parse_shard
from econ_eval.adapters.muse import MuseAdapter
from econ_eval.adapters.openrouter import OpenRouterAdapter
from econ_eval.adapters.opus import OpusAdapter
from econ_eval.agent_loop import _exec_tool
from econ_eval.graders import artifact, code_exec, exact, judge, numeric
from econ_eval.models import Completion, Grade, Task
from econ_eval.report import build_report
from econ_eval.runner import SCHEMA
from scripts.regrade_judge import _resolve_done_prefix

ROOT = Path(__file__).resolve().parent.parent


def _mk(grader: dict, track: str = "quantitative", prompt: str = "q") -> Task:
    return Task(id="inv-task", track=track, prompt=prompt, grader=grader, source="unit test")


# ------------------------------------------------------------------ graders

def test_numeric_negative_reference_rejects_wrong_sign_and_large_errors():
    """Regression: dividing by signed ref instead of |ref| made all wrong answers pass."""
    t = _mk({"type": "numeric", "reference": -10337.003, "tolerance_pct": 0.5})
    assert numeric.grade(t, "ANSWER: 10337.003").passed is False
    assert numeric.grade(t, "ANSWER: 999999").passed is False
    assert numeric.grade(t, "ANSWER: -12000").passed is False
    assert numeric.grade(t, "ANSWER: -10337.0").passed is True
    # Unicode minus and signed currency formats
    assert numeric.grade(t, "ANSWER: \u221210,337.003").passed is True
    assert numeric.grade(t, "ANSWER: -$10,337.003").passed is True
    g = numeric.grade(t, "ANSWER: -10337.0")
    assert "rel=-" not in g.detail


def test_artifact_numeric_negative_reference_rejects_wrong_answer(tmp_path):
    (tmp_path / "out.txt").write_text("ANSWER: +12.4128\n", encoding="utf-8")
    t = _mk(
        {"type": "artifact", "mode": "numeric-on-file", "file": "out.txt",
         "reference": -12.4128, "tolerance_pct": 0.5},
        track="agent",
    )
    g_bad = artifact.grade(t, "FINAL", tmp_path)
    assert g_bad.passed is False and "rel=-" not in g_bad.detail

    (tmp_path / "out.txt").write_text("ANSWER: \u221212.41\n", encoding="utf-8")
    g_ok = artifact.grade(t, "FINAL", tmp_path)
    assert g_ok.passed is True and "rel=-" not in g_ok.detail


def test_numeric_zero_ref_leading_decimal_and_answer_line_priority():
    t0 = _mk({"type": "numeric", "reference": 0.0, "tolerance_pct": 0.5})
    assert numeric.grade(t0, "ANSWER: 0.004").passed is True
    assert numeric.grade(t0, "ANSWER: -0.004").passed is True
    assert numeric.grade(t0, "ANSWER: 0.01").passed is False

    assert numeric.extract_number("ANSWER: -.5") == -0.5
    assert numeric.extract_number("ANSWER: .8376") == 0.8376
    # Trailing prose mentioning "answer" and a year must not override explicit ANSWER:
    text = "ANSWER: 65.36\nNote: this answer is based on 2022 BACI data."
    assert numeric.extract_number(text) == 65.36
    assert numeric.extract_number("Values are 1, 2") == 2.0

    t_bad_tol = _mk({"type": "numeric", "reference": 10, "tolerance_pct": -1.0})
    with pytest.raises(ValueError):
        numeric.grade(t_bad_tol, "ANSWER: 10")


def test_artifact_and_agent_cleanup_temp_scripts(tmp_path):
    t = _mk(
        {"type": "artifact", "mode": "assertions-on-file", "assertions": "assert 1 + 1 == 2"},
        track="agent",
    )
    assert artifact.grade(t, "FINAL", tmp_path).passed is True
    assert list(tmp_path.glob("*.py")) == []

    obs, sub = _exec_tool(None, tmp_path, "run_python", {"code": "print(123)"})
    assert sub is None and "123" in obs
    assert list(tmp_path.glob("*.py")) == []


def test_code_exec_prefers_python_fence_over_longer_output_fence():
    """Reproduces the Muse Spark failure mode where verification output was the longest fence."""
    t = _mk({"type": "code_exec", "assertions": "assert f(3) == 9"}, track="coding")
    reply = (
        "```python\ndef f(x):\n    return x * x\n```\n"
        "Verification output:\n"
        "```\n" + ("PASS test case ok\n" * 20) + "```"
    )
    assert code_exec.grade(t, reply).passed is True


class _FixedJudge:
    def __init__(self, text: str) -> None:
        self._text = text

    def run(self, prompt: str) -> Completion:
        return Completion(self._text, 0, 0, 0.0, "fake-judge")


def test_judge_parse_json_multi_brace_and_malformed():
    t = _mk({"type": "judge", "rubric": ["p0", "p1", "p2"]}, track="reasoning")
    noisy = 'Routine {block: "none"} preface {"0": true, "1": "1", "2": null}'
    g = judge.rubric_score(_FixedJudge(noisy), t, "ans")
    assert abs(g.score - 2 / 3) < 1e-12 and g.passed is True

    g_err = judge.rubric_score(_FixedJudge("not valid json {broken"), t, "ans")
    assert g_err.score == 0.0 and g_err.passed is False
    assert "judge_parse_error" in g_err.detail


def test_judge_pairwise_verdict_avoids_startswith_false_matches():
    assert judge._parse_verdict("Answer B is much sharper.") == 0.0
    assert judge._parse_verdict("Both answers are equal.") == 0.5
    assert judge._parse_verdict("As an impartial referee, TIE.") == 0.5
    assert judge._parse_verdict("**A**") == 1.0
    assert judge._parse_verdict("Verdict: B") == 0.0


def test_exact_rejects_empty_reference_and_models_validate():
    t = _mk({"type": "exact", "reference": "   "})
    with pytest.raises(ValueError):
        exact.grade(t, "anything")
    with pytest.raises(ValueError):
        Grade(score=1.1, passed=True)
    with pytest.raises(ValueError):
        Grade(score=float("nan"), passed=False)
    with pytest.raises(ValueError):
        Task(id="t", track="quantitative", prompt="q", grader={"type": "numeric"}, source="x", samples=0)
    with pytest.raises(ValueError):
        Task(id="t", track="quantitative", prompt="q", grader={"type": "numeric"}, source="   ")


# --------------------------------------------------------------- statistics

def test_ieee754_order_invariant_tie_in_paired_tests():
    """Regression for live Leaderboard B bug on review-agent-brief (diff = 1.11e-16)."""
    a = [[0.8, 0.8, 0.6, 0.8, 0.8]]
    b = [[0.8, 0.8, 0.8, 0.6, 0.8]]
    assert stats.paired_counts(a, b) == (0, 0, 1)
    assert stats.paired_winrate(a, b) == (0.5, 1)
    assert stats.sign_test(a, b) == 1.0
    assert stats.wilcoxon_signed_rank(a, b) == 1.0
    # Compensated point estimate in bootstrap_ci is also order-invariant
    assert stats.bootstrap_ci(a, iters=10, seed=0)[0] == stats.bootstrap_ci(b, iters=10, seed=0)[0]


def test_paired_tests_reject_mismatched_lengths():
    """Prevents silent numpy broadcasting of (1,) against (10,)."""
    a = [[1.0]]
    b = [[0.0]] * 10
    for fn in (stats.paired_counts, stats.paired_winrate, stats.sign_test,
               stats.wilcoxon_signed_rank, stats.paired_diff_ci):
        with pytest.raises(ValueError):
            fn(a, b)


def test_sign_test_exact_binomial_threshold():
    # 5-0 sweep: 2 / 2^5 = 0.0625 >= 0.05; 6-0 sweep: 2 / 2^6 = 0.03125 < 0.05
    assert abs(stats.sign_test([[1.0]] * 5, [[0.0]] * 5) - 0.0625) < 1e-12
    assert abs(stats.sign_test([[1.0]] * 6, [[0.0]] * 6) - 0.03125) < 1e-12


def test_wilcoxon_signed_rank_exact_closed_form_ties_and_large_n():
    for n in range(1, 7):
        p = stats.wilcoxon_signed_rank([[float(i + 1)] for i in range(n)], [[0.0]] * n)
        expected = min(1.0, 2.0 / (2 ** n))
        assert abs(p - expected) < 1e-12

    # Ties: verify DP matches brute-force permutation over all 2^n sign flips
    diffs = [0.2, 0.2, -0.2, 0.4, 0.4, 0.6]
    a = [[d] for d in diffs]
    b = [[0.0] for _ in diffs]
    p_dp = stats.wilcoxon_signed_rank(a, b)
    # Ranks of [0.2, 0.2, 0.2, 0.4, 0.4, 0.6] are [2, 2, 2, 4.5, 4.5, 6]
    ranks = [2.0, 2.0, 2.0, 4.5, 4.5, 6.0]
    w_pos_obs = sum(r for d, r in zip(diffs, ranks) if d > 0)
    w_neg_obs = sum(r for d, r in zip(diffs, ranks) if d < 0)
    w_min = min(w_pos_obs, w_neg_obs)
    count = sum(
        1
        for signs in itertools.product((-1, 1), repeat=len(ranks))
        if sum(r for s, r in zip(signs, ranks) if s > 0) <= w_min + 1e-12
    )
    p_brute = min(1.0, 2.0 * count / (2 ** len(ranks)))
    assert abs(p_dp - p_brute) < 1e-12

    # Positive scaling invariance
    a_scaled = [[10.0 * d] for d in diffs]
    assert abs(stats.wilcoxon_signed_rank(a_scaled, b) - p_dp) < 1e-12

    # Large n (>50) normal approximation
    a_big = [[1.0]] * 60
    b_big = [[0.5]] * 60
    assert stats.wilcoxon_signed_rank(a_big, b_big) < 1e-6


def test_paired_diff_ci_tighter_under_shared_task_difficulty():
    # Tasks vary wildly in difficulty [0.0..1.0], but A consistently beats B by +0.05
    b = [[i / 19.0] * 3 for i in range(20)]
    a = [[min(1.0, i / 19.0 + 0.05)] * 3 for i in range(20)]
    delta, d_lo, d_hi = stats.paired_diff_ci(a, b, iters=2000, seed=0)
    assert d_lo <= delta <= d_hi
    assert d_lo > 0.0  # paired CI cleanly detects +0.05 shift
    _, a_lo, a_hi = stats.bootstrap_ci(a, iters=2000, seed=0)
    _, _b_lo, b_hi = stats.bootstrap_ci(b, iters=2000, seed=0)
    # Marginal CIs overlap heavily despite the consistent paired lift
    assert a_lo < b_hi
    assert (d_hi - d_lo) < (a_hi - a_lo)


def test_holm_bonferroni_and_benjamini_hochberg_textbook():
    raw = [0.01, 0.04, 0.03, 0.005]
    holm = stats.holm_bonferroni(raw)
    bh = stats.benjamini_hochberg(raw)
    assert holm == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert bh == pytest.approx([0.02, 0.04, 0.04, 0.02])
    for r, h, q in zip(raw, holm, bh):
        assert 0.0 <= r <= q <= h <= 1.0
    with pytest.raises(ValueError):
        stats.holm_bonferroni([0.05, 1.2])
    with pytest.raises(ValueError):
        stats.benjamini_hochberg([-0.01])


def test_cohens_kappa_and_task_discrimination():
    assert stats.cohens_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == pytest.approx(1.0)
    # Exact chance agreement (50/50 independent): p_o = 0.5, p_e = 0.5 -> kappa = 0
    assert stats.cohens_kappa([1, 1, 0, 0], [1, 0, 1, 0]) == pytest.approx(0.0)
    assert stats.cohens_kappa([1, 0, 1, 0], [0, 1, 0, 1]) == pytest.approx(-1.0)

    disc = stats.task_discrimination({
        "t_easy": {"m1": [1.0, 1.0], "m2": [1.0, 1.0]},
        "t_hard": {"m1": [1.0, 1.0], "m2": [0.2, 0.2]},
    })
    assert [r["task_id"] for r in disc] == ["t_hard", "t_easy"]
    assert disc[0]["spread"] == pytest.approx(0.8) and disc[0]["saturated"] == 0
    assert disc[1]["spread"] == pytest.approx(0.0) and disc[1]["saturated"] == 1


# -------------------------------------------- adapters, CLI, report, export

def test_opus_is_error_envelope_and_timeout_raise():
    err_env = json.dumps({"type": "result", "is_error": True, "result": "HTTP 429 credit wall"})
    fake = SimpleNamespace(returncode=0, stdout=err_env, stderr="")
    with (
        patch("econ_eval.adapters.opus.subprocess.run", return_value=fake),
        patch("econ_eval.adapters.opus.time.sleep"),
        pytest.raises(RuntimeError, match="api_error"),
    ):
        OpusAdapter().run("q")

    with (
        patch("econ_eval.adapters.opus.subprocess.run",
              side_effect=subprocess.TimeoutExpired("claude", 10)),
        patch("econ_eval.adapters.opus.time.sleep"),
        pytest.raises(RuntimeError, match="timed out"),
    ):
        OpusAdapter(timeout_s=10).run("q")


def test_openrouter_empty_choices_raises(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy")
    fake_resp = SimpleNamespace(
        status_code=200,
        text="{}",
        request=None,
        raise_for_status=lambda: None,
        json=lambda: {"choices": []},
    )
    with (
        patch("httpx.post", return_value=fake_resp),
        patch("econ_eval.adapters.openrouter.time.sleep"),
        pytest.raises(RuntimeError, match="no choices"),
    ):
        OpenRouterAdapter("luna", "openai/gpt-5.6-luna").run("hi")


def test_cli_shard_validation():
    assert _parse_shard("0/3") == (0, 3)
    assert _parse_shard("2/3") == (2, 3)
    for bad in ("3/3", "-1/3", "0/0", "bad", "1/2/3"):
        with pytest.raises(ValueError):
            _parse_shard(bad)


def test_muse_cli_env_read_at_instantiation(monkeypatch):
    monkeypatch.setenv("MUSE_CLI", "/custom/bin/muse-bin")
    assert MuseAdapter().cli == "/custom/bin/muse-bin"
    assert MuseAdapter(cli="explicit-muse").cli == "explicit-muse"


def test_regrade_done_prefix_tracks_active_judge(monkeypatch):
    monkeypatch.delenv("DONE_PREFIX", raising=False)
    assert _resolve_done_prefix("claude-opus-5") == "opus5-judge"
    assert _resolve_done_prefix("gpt-6-astra") == "astra-judge"
    assert _resolve_done_prefix("custom-model") == "custom-model-judge"
    with pytest.raises(ValueError, match="JUDGE=defer"):
        _resolve_done_prefix("deferred")
    monkeypatch.setenv("DONE_PREFIX", "custom-prefix")
    assert _resolve_done_prefix("claude-opus-5") == "custom-prefix"


def test_report_subscription_only_and_agent_track_consistency(tmp_path):
    db = tmp_path / "scores.sqlite"
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    rows = [
        ("t1", "quantitative", "gpt-6-astra", 0, 1.0, 1, 1000, 100, 1.0, "ok"),
        ("t1", "quantitative", "gemini-3.8-flash-high", 0, 0.8, 1, 1000, 100, 1.0, "ok"),
        ("t1", "quantitative", "gemini-4-argon-high", 0, 0.6, 1, 1000, 100, 1.0, "ok"),
        ("a1", "agent", "gpt-6-astra", 0, 1.0, 1, 1000, 100, 2.0, "ok"),
        ("a1", "agent", "gemini-3.8-flash-high", 0, 1.0, 1, 1000, 100, 2.0, "ok"),
        ("a1", "agent", "gemini-4-argon-high", 0, 0.0, 0, 1000, 100, 2.0, "fail"),
    ]
    con.executemany("INSERT INTO scores VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()

    md, png = tmp_path / "r.md", tmp_path / "p.png"
    build_report(db, md, png)
    text = md.read_text(encoding="utf-8")
    assert "## agent" in text
    assert "| subscription | n/a |" in text
    assert "Holm p" in text and "Wilcoxon p" in text
    assert "## Task discrimination" in text
    assert png.exists() and png.stat().st_size > 0


# ----------------------------------------- live benchmark & DB invariants

def test_all_numeric_and_artifact_references_match_formulas():
    """Independently re-derive every numeric reference from its primary inputs."""
    e23, wt = 57695013.137, 22960416672.717
    expected = {
        "quant-cotton-share": 8352882.433 / 9288364.183 * 100,
        "quant-hs6109-sum": 8352882.433 + 935481.750,
        "quant-rca-6109": (9288364.183 / 65871533.413) / (52091992.664 / 24145991347.414),
        "quant-trade-balance": 65871533.413 - 84489226.854,
        "quant-unit-trap": 65871533.413 / 1e6,
        "quant-cagr-decade": ((57695013.137 / 32146279.163) ** (1 / 10) - 1) * 100,
        "quant-growth-year": (57695013.137 / 65871533.408 - 1) * 100,
        "quant-rmg-share-change": (
            49656452.203 / 57695013.137 - 26381097.079 / 32146279.163
        ) * 100,
        "quant-bilateral-india": (2007784.364 - 12344787.099) / 1000.0,
        "quant-rca-pick": max(
            (7413218.568 / e23) / (33707566.444 / wt),
            (6199887.454 / e23) / (23664155.856 / wt),
            (155601.933 / e23) / (196005.822 / wt),
            (256958.588 / e23) / (32456627.478 / wt),
        ),
        "quant-tariff-weighted": (
            25.0 * 149196.922 + 8.75 * 47192.055 + 20.7143 * 73816.86
        ) / (149196.922 + 47192.055 + 73816.86),
        "fin-srisk": 0.08 * 1200.0 - (1 - 0.08) * (1 - 0.40) * 150.0,
        "fin-eisenberg-noe": 45.0,
        "fin-cet1": 42.5 / 380.0 * 100,
        "fin-term-premium": 4.8230 - 3.9854,
        "fin-real-rate": (1.125 / 1.099 - 1) * 100,
        "reason-terms-of-trade": (1.05 / 1.08 - 1) * 100,
        "reason-real-depreciation": (1.10 * 1.03 / 1.095 - 1) * 100,
        "reason-remittance-fx": 500 * 121.0 - 500 * (1 - 0.015) * 122.5,
        "reason-hysa-interest": 10000 * (1.0425 ** (9 / 12) - 1),
        "reason-gravity-coef": (math.exp(0.42) - 1) * 100,
        "agent-messy-csv": 49656452.203 / 57695013.137 * 100,
        "agent-reconcile": (58500000.0 - 57695013.137) / 57695013.137 * 100,
    }
    for tid, computed in expected.items():
        data = yaml.safe_load((ROOT / "tasks" / f"{tid}.yaml").read_text(encoding="utf-8"))
        ref = float(data["grader"]["reference"])
        assert numeric.relative_error(computed, ref) < 1e-4, f"{tid}: {computed} vs {ref}"


def test_scores_sqlite_integrity_and_negative_ref_audit():
    db = ROOT / "results" / "scores.sqlite"
    assert db.exists()
    tasks = {
        p.stem: yaml.safe_load(p.read_text(encoding="utf-8"))
        for p in (ROOT / "tasks").glob("*.yaml")
    }
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT task_id, track, model, idx, score, passed, detail FROM scores"
        ).fetchall()
    finally:
        con.close()
    assert len(rows) > 0
    for tid, track, _model, _idx, score, passed, detail in rows:
        assert tid in tasks, f"unknown task in DB: {tid}"
        assert track == tasks[tid]["track"]
        assert math.isfinite(score) and 0.0 <= score <= 1.0
        g = tasks[tid]["grader"]
        if g["type"] == "numeric" and detail and "got=" in detail and "ref=" in detail:
            parts = dict(kv.split("=", 1) for kv in detail.split() if "=" in kv)
            got, ref = float(parts["got"]), float(parts["ref"])
            tol = float(g.get("tolerance_pct", 0.5)) / 100.0
            assert bool(passed) == (numeric.relative_error(got, ref) <= tol)
