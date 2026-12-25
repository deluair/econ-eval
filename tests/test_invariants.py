"""Mathematical, statistical, grader, adapter, and data-integrity invariant tests."""
from __future__ import annotations

import itertools
import json
import math
import re
import sqlite3
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
import yaml

from econ_eval import primary_atlas, runner, stats
from econ_eval.__main__ import _parse_shard
from econ_eval.__main__ import main as cli_main
from econ_eval.adapters.agy import AgyAdapter
from econ_eval.adapters.agy import _parse as agy_parse
from econ_eval.adapters.codex import CodexAdapter
from econ_eval.adapters.muse import MuseAdapter
from econ_eval.adapters.muse import _session_usage as muse_session_usage
from econ_eval.adapters.openrouter import OpenRouterAdapter
from econ_eval.adapters.opus import OpusAdapter
from econ_eval.adapters.opus import _parse as opus_parse
from econ_eval.agent_loop import MAX_RUN_TIMEOUT_S, _exec_tool, run_agent
from econ_eval.graders import artifact, code_exec, exact, judge, numeric
from econ_eval.models import Completion, Grade, Task
from econ_eval.report import build_report
from econ_eval.runner import SCHEMA
from scripts import export_hf
from scripts.regrade_judge import _resolve_done_prefix
from scripts.speed import _parse_bars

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


# ---------------------------- Wave 6A adversarial & property invariants

def test_bootstrap_constant_ieee754_and_report_errorbar_nonnegative(tmp_path):
    """Regression: fsum vs np.mean on constant 7-sample arrays broke lo <= pt <= hi
    and crashed matplotlib Axes.errorbar with negative xerr on subscription plots."""
    for val in (0.1, 0.3, 0.7):
        pt, lo, hi = stats.bootstrap_ci([[val] * 7], iters=200, seed=0)
        assert lo == pt == hi
        d_pt, d_lo, d_hi = stats.paired_diff_ci([[val] * 7], [[val] * 7], iters=200, seed=0)
        assert d_lo == d_pt == d_hi == 0.0

    db = tmp_path / "const.sqlite"
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    for model, val in (("gpt-6-astra", 0.7), ("gemini-4-argon-high", 0.1)):
        for idx in range(7):
            con.execute(
                "INSERT INTO scores VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("t1", "quantitative", model, idx, val, int(val >= 0.5), 10, 10, 1.0, "ok"),
            )
    con.commit()
    con.close()
    md, png = tmp_path / "r.md", tmp_path / "p.png"
    build_report(db, md, png)
    assert png.exists() and png.stat().st_size > 0


def test_stats_adversarial_inputs_rejected():
    """Reject 0D/2D task shapes, negative/NaN tolerances, NaN discrimination, and bad latencies."""
    with pytest.raises(ValueError):
        stats.bootstrap_ci([0.5, 0.8])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        stats.bootstrap_ci([[[0.5, 0.8]]])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        stats.bootstrap_ci([[0.5]], iters=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        stats.bootstrap_ci([[0.5]], alpha=float("nan"))

    a, b = [[1.0], [0.5]], [[0.5], [1.0]]
    for bad_tol in (-1e-6, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            stats.paired_counts(a, b, tie_tol=bad_tol)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            stats.sign_test(a, b, tie_tol=bad_tol)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            stats.wilcoxon_signed_rank(a, b, tie_tol=bad_tol)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        stats.task_discrimination({"t1": {"m1": [float("nan")]}})
    with pytest.raises(ValueError):
        stats.task_discrimination({"t1": {"m1": [1.0]}}, ceiling_tol=-0.1)
    with pytest.raises(ValueError):
        stats.latency_summary([-0.1, 1.0])
    with pytest.raises(ValueError):
        stats.check_latency_bars({"m": 1.0}, {"m": float("nan")})
    with pytest.raises(ValueError):
        stats.check_latency_bars({"m": 1.0}, {"m": -1.0})
    with pytest.raises(ValueError):
        stats.cohens_kappa([float("nan"), 1.0], [1.0, 1.0])
    # Uncomparable categorical labels still compute exact kappa without TypeError
    assert stats.cohens_kappa(["pass", None, "pass", None], ["pass", None, "pass", None]) == pytest.approx(1.0)


def test_stats_symmetry_and_permutation_invariance_properties():
    """Paired tests are swap-symmetric and task-permutation invariant; multiplicity is monotone."""
    a = [[0.8, 0.8, 0.6, 0.8, 0.8], [1.0, 0.5], [0.2, 0.4, 0.6], [0.9], [0.0, 0.0], [0.75, 0.75]]
    b = [[0.8, 0.8, 0.8, 0.6, 0.8], [0.5, 0.5], [0.5, 0.5, 0.5], [0.4], [0.2, 0.2], [0.25, 0.25]]

    w_ab, l_ab, t_ab = stats.paired_counts(a, b)
    w_ba, l_ba, t_ba = stats.paired_counts(b, a)
    assert (w_ab, l_ab, t_ab) == (l_ba, w_ba, t_ba)
    assert w_ab + l_ab + t_ab == len(a)
    assert stats.sign_test(a, b) == stats.sign_test(b, a)
    assert stats.wilcoxon_signed_rank(a, b) == stats.wilcoxon_signed_rank(b, a)

    perm = [3, 0, 5, 1, 4, 2]
    ap = [a[i] for i in perm]
    bp = [b[i] for i in perm]
    assert stats.paired_counts(ap, bp) == (w_ab, l_ab, t_ab)
    assert stats.sign_test(ap, bp) == stats.sign_test(a, b)
    assert stats.wilcoxon_signed_rank(ap, bp) == stats.wilcoxon_signed_rank(a, b)
    assert stats.paired_diff_ci(ap, bp, iters=10, seed=0)[0] == stats.paired_diff_ci(a, b, iters=10, seed=0)[0]

    raw = [0.04, 0.002, 0.15, 0.01, 0.04, 0.5]
    p_perm = [2, 5, 0, 3, 1, 4]
    for fn in (stats.holm_bonferroni, stats.benjamini_hochberg):
        adj = fn(raw)
        adj_p = fn([raw[i] for i in p_perm])
        assert adj_p == pytest.approx([adj[i] for i in p_perm])
        for i in range(len(raw)):
            for j in range(len(raw)):
                if raw[i] <= raw[j]:
                    assert adj[i] <= adj[j] + 1e-12


def test_numeric_and_artifact_signed_iso_currency_overflow_and_nonfinite_ref(tmp_path):
    """Signed ISO currencies retain sign; ANSWER overflow never leaks earlier numbers; NaN ref raises eagerly."""
    assert numeric.extract_number("ANSWER: -USD 10,337.003") == pytest.approx(-10337.003)
    assert numeric.extract_number("ANSWER: -BDT 168.75") == pytest.approx(-168.75)
    assert numeric.extract_number("ANSWER: \u2212Tk. 50.5") == pytest.approx(-50.5)
    assert numeric.extract_number("ANSWER: -\u20b91,200.50") == pytest.approx(-1200.5)
    # Overflow on explicit ANSWER line must not fall back to earlier year "2022"
    assert numeric.extract_number("In 2022 exports grew.\nANSWER: 1e999") is None

    t_nan = _mk({"type": "numeric", "reference": float("nan"), "tolerance_pct": 0.5})
    with pytest.raises(ValueError, match="finite"):
        numeric.grade(t_nan, "no digits here")

    t_art_inf = _mk(
        {"type": "artifact", "mode": "numeric-on-file", "file": "missing.txt",
         "reference": float("inf"), "tolerance_pct": 0.5},
        track="agent",
    )
    with pytest.raises(ValueError, match="finite"):
        artifact.grade(t_art_inf, "FINAL", tmp_path)


def test_code_exec_metadata_fence_and_judge_adversarial_verdicts(tmp_path):
    """Python fence metadata is stripped safely, bad timeouts raise, and labeled verdicts override prose."""
    t_code = _mk({"type": "code_exec", "assertions": "assert sq(4) == 16"}, track="coding")
    assert code_exec.grade(t_code, '```python title="sol.py"\ndef sq(x): return x*x\n```').passed is True
    assert code_exec.grade(t_code, "```python3:sol.py\ndef sq(x): return x*x\n```").passed is True
    # Valid code starting with variable `py = 1` inside an unlabeled fence must NOT be stripped
    t_var = _mk({"type": "code_exec", "assertions": "assert py == 1"}, track="coding")
    assert code_exec.grade(t_var, "```\npy = 1\n```").passed is True

    with pytest.raises(ValueError, match="timeout_s"):
        code_exec.grade(_mk({"type": "code_exec", "assertions": "pass", "timeout_s": 0}, track="coding"), "pass")
    with pytest.raises(ValueError, match="timeout_s"):
        artifact.grade(
            _mk({"type": "artifact", "mode": "assertions-on-file", "assertions": "pass", "timeout_s": 0},
                track="agent"),
            "FINAL",
            tmp_path,
        )

    assert judge._parse_verdict("Neither answer is perfect, but Answer B is clearly better.") == 0.0
    assert judge._parse_verdict("Although both are equal in length, Verdict: **A**") == 1.0
    assert judge._parse_verdict("Answer: B") == 0.0

    t_j = _mk({"type": "judge", "rubric": ["p0", "p1"]}, track="writing")
    g_missing = judge.rubric_score(_FixedJudge('{"error": "rate limit"}'), t_j, "ans")
    assert g_missing.score == 0.0 and "missing_rubric_keys" in g_missing.detail
    g_padded = judge.rubric_score(_FixedJudge('{" 0 ": 1, " 1 ": 0}'), t_j, "ans")
    assert g_padded.score == pytest.approx(0.5) and g_padded.passed is True


def test_agent_loop_adversarial_args_utf8_and_timeout_clamping(tmp_path):
    """Agent tools preserve Bangla UTF-8, reject bad JSON types without crashing, and clamp timeouts."""
    bangla = "বাংলাদেশ রপ্তানি আয় ২০২৬"
    obs_w, _ = _exec_tool(None, tmp_path, "write_file", {"path": "bn.txt", "content": bangla})
    assert "wrote" in obs_w
    obs_r, _ = _exec_tool(None, tmp_path, "read_file", {"path": "bn.txt"})
    assert obs_r == bangla

    for bad_call in (
        ("read_file", {"path": ["not-a-str"]}),
        ("write_file", {"path": 123, "content": "x"}),
        ("run_python", {"code": "print(1)", "timeout_s": None}),
        ("run_python", {"code": "print(1)", "timeout_s": -5}),
        ("run_python", {"code": "print(1)", "timeout_s": True}),
    ):
        obs, sub = _exec_tool(None, tmp_path, bad_call[0], bad_call[1])
        assert sub is None and obs.startswith("ERROR:")

    # Excessive timeout_s is clamped to MAX_RUN_TIMEOUT_S
    with patch("econ_eval.agent_loop.subprocess.run") as mock_run:
        mock_run.return_value = SimpleNamespace(returncode=0, stdout="ok\n", stderr="")
        obs, _ = _exec_tool(None, tmp_path, "run_python", {"code": "print(1)", "timeout_s": 999999})
        assert "exit=0" in obs
        assert mock_run.call_args.kwargs["timeout"] == MAX_RUN_TIMEOUT_S

    with pytest.raises(ValueError, match="max_steps"):
        run_agent(None, "prompt", tmp_path, max_steps=0)


def test_adapters_adversarial_json_envelopes_and_error_handling(tmp_path, monkeypatch):
    """Adapters survive routine-card prefaces, pretty JSON, null fields, malformed logs, and 401 fast-fail."""
    pretty_agy = (
        "ROUTINE CARD header\n"
        '{\n  "status": "SUCCESS",\n  "response": "ANSWER: 42",\n'
        '  "usage": {"input_tokens": null, "output_tokens": 7}\n}\n'
        "trailing hook note\n"
    )
    assert agy_parse(pretty_agy)["response"] == "ANSWER: 42"
    fake_agy = SimpleNamespace(returncode=0, stdout=pretty_agy, stderr="")
    with patch("econ_eval.adapters.agy.subprocess.run", return_value=fake_agy):
        comp = AgyAdapter().run("q")
    assert comp.text == "ANSWER: 42" and comp.tokens_in == 0 and comp.tokens_out == 7

    # Opus handles leading non-JSON card + null result error envelope without TypeError
    prefaced_opus = 'ROUTINE CARD\n{"type": "result", "result": "ok", "usage": {"input_tokens": null, "output_tokens": 3}}'
    assert opus_parse(prefaced_opus) == ("ok", {"input_tokens": None, "output_tokens": 3}, False)
    null_err = json.dumps({"type": "result", "is_error": True, "result": None})
    with (
        patch("econ_eval.adapters.opus.subprocess.run",
              return_value=SimpleNamespace(returncode=0, stdout=null_err, stderr="")),
        patch("econ_eval.adapters.opus.time.sleep"),
        pytest.raises(RuntimeError, match="api_error"),
    ):
        OpusAdapter().run("q")
    with pytest.raises(json.JSONDecodeError):
        opus_parse("null")

    # Codex coerces null token counts cleanly
    codex_out = (
        json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "ok"}}) + "\n"
        + json.dumps({"type": "turn.completed", "usage": {"input_tokens": None, "output_tokens": 5}}) + "\n"
    )
    with patch("econ_eval.adapters.codex.subprocess.run",
               return_value=SimpleNamespace(returncode=0, stdout=codex_out, stderr="")):
        c_codex = CodexAdapter().run("q")
    assert c_codex.tokens_in == 0 and c_codex.tokens_out == 5

    # Muse _session_usage skips truncated JSONL lines containing "model_completed"
    sid = "test-sid-123"
    sdir = tmp_path / "2026" / "12" / "25" / sid
    sdir.mkdir(parents=True)
    (sdir / "session.jsonl").write_text(
        '{"payload":{"event":{"kind":"model_completed" TRUNCATED\n'
        + json.dumps({"payload": {"event": {
            "kind": "model_completed",
            "model": "muse-spark-1.3-contributor",
            "usage": {"input_tokens": 11, "output_tokens": 4, "reasoning_tokens": 2},
        }}}) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("econ_eval.adapters.muse.SESSIONS", str(tmp_path))
    usage, model = muse_session_usage(sid)
    assert usage == {"input_tokens": 11, "output_tokens": 4, "reasoning_tokens": 2}
    assert model == "muse-spark-1.3-contributor"

    # OpenRouter fails fast on permanent 401 (no retries)
    monkeypatch.setenv("OPENROUTER_API_KEY", "bad-key")
    req = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    resp_401 = httpx.Response(401, request=req, text="unauthorized")
    with (
        patch("httpx.post", return_value=resp_401) as mock_post,
        patch("econ_eval.adapters.openrouter.time.sleep") as mock_sleep,
        pytest.raises(httpx.HTTPStatusError),
    ):
        OpenRouterAdapter("luna", "openai/gpt-5.6-luna").run("hi")
    assert mock_post.call_count == 1
    assert mock_sleep.call_count == 0


def test_cli_runner_speed_validation_and_readme_matches_export_hf(tmp_path):
    """CLI/runner/YAML/speed reject malformed inputs cleanly, and README tables match export_hf."""
    empty_yaml = tmp_path / "empty.yaml"
    empty_yaml.write_text("", encoding="utf-8")
    with pytest.raises(TypeError, match="mapping"):
        Task.from_yaml(empty_yaml)
    missing_yaml = tmp_path / "missing.yaml"
    missing_yaml.write_text("id: x\ntrack: quantitative\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required"):
        Task.from_yaml(missing_yaml)

    t = _mk({"type": "numeric", "reference": 1.0})
    with pytest.raises(ValueError, match="n must be"):
        runner.run([t], {}, None, n=0, transcripts_path=tmp_path / "t.jsonl", db_path=tmp_path / "s.sqlite")
    with pytest.raises(ValueError, match="unknown task id"):
        runner.run([t], {}, None, n=1, transcripts_path=tmp_path / "t.jsonl",
                   db_path=tmp_path / "s.sqlite", only_task="no-such-task")

    assert cli_main(["eval", "-n", "0"]) == 2
    assert cli_main(["eval", "--shard", "3/3"]) == 2
    with pytest.raises(ValueError, match="model=seconds"):
        _parse_bars("deepseek-flash")

    # Verify every score and 95% CI in README.md Leaderboard A & B matches export_hf.py
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    tasks = export_hf.load_tasks()
    srows = export_hf.score_rows(tasks)
    orig20 = {r["task_id"] for r in srows if r["task_set"] == "original-20"}
    fifty = {tk.id for tk in tasks if tk.track != "agent"}
    board_a, _ = export_hf.leaderboard(export_hf.RUN_A_MODELS, "claude-opus-4-8", orig20)
    board_b, _ = export_hf.leaderboard(export_hf.RUN_B_MODELS, "gpt-6-astra", fifty)

    sec_a = readme.split("## Leaderboard\n", 1)[1].split("## Leaderboard B:", 1)[0]
    sec_b = readme.split("## Leaderboard B:", 1)[1].split("## Which track", 1)[0]
    for sec, board in ((sec_a, board_a), (sec_b, board_b)):
        for row in board:
            pat = re.compile(
                rf"\|\s*{row['rank']}\s*\|\s*{re.escape(row['model'])}(?: \(V4\.1\))?\s*\|\s*"
                rf"{row['score']:.3f}\s*\|\s*\[{row['ci_low']:.3f}, {row['ci_high']:.3f}\]"
            )
            assert pat.search(sec), f"README mismatch for {row['model']}: {row}"


# ----------------------- Wave 19-FINAL-INST20 atlas & solver invariants

def test_paired_diff_ci_zero_variance_same_diff_bracketing_and_strict_types():
    """Regression: paired_diff_ci violated lo <= point <= hi on within-task constant
    series with equal per-task differences across distinct levels."""
    for pa, pb, expected in (
        ([[0.7] * 7, [0.9] * 7], [[0.6] * 7, [0.8] * 7], 0.1),
        ([[0.6] * 7, [0.8] * 7], [[0.7] * 7, [0.9] * 7], -0.1),
    ):
        pt, lo, hi = stats.paired_diff_ci(pa, pb, iters=500, seed=0)
        assert lo <= pt <= hi
        assert lo == pt == hi
        assert pt == pytest.approx(expected, abs=1e-12)

    with pytest.raises(ValueError, match="iters"):
        stats.bootstrap_ci([[0.5]], iters=10.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="iters"):
        stats.paired_diff_ci([[0.5]], [[0.5]], iters=10.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        stats.holm_bonferroni([True, 0.5])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        stats.benjamini_hochberg([False, 0.5])  # type: ignore[list-item]
    with pytest.raises(TypeError):
        stats.latency_summary([True, 1.0])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        Grade(score=True, passed=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        numeric.grade(_mk({"type": "numeric", "reference": True}), "ANSWER: 1")
    with pytest.raises(ValueError):
        code_exec.grade(_mk({"type": "code_exec", "assertions": "pass", "timeout_s": True}, track="coding"), "pass")


def test_numeric_global_iso_currencies_and_report_null_tokens(tmp_path):
    """Global CB ISO currencies keep sign; SQL NULL token counts never crash reports."""
    assert numeric.extract_number("ANSWER: -JPY 70.23") == pytest.approx(-70.23)
    assert numeric.extract_number("ANSWER: -INR 700.869") == pytest.approx(-700.869)
    assert numeric.extract_number("ANSWER: -CNY 3.50") == pytest.approx(-3.50)
    assert numeric.extract_number("ANSWER: -CHF 1.25") == pytest.approx(-1.25)
    assert numeric.extract_number("ANSWER: -EUR 15.13") == pytest.approx(-15.13)

    db = tmp_path / "null_tokens.sqlite"
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    con.execute(
        "INSERT INTO scores VALUES ('t1','quantitative','glm-5.2',0,1.0,1,NULL,NULL,1.0,'ok')"
    )
    con.commit()
    con.close()
    md, png = tmp_path / "r.md", tmp_path / "p.png"
    build_report(db, md, png)
    assert "glm-5.2" in md.read_text(encoding="utf-8")
    assert png.exists() and png.stat().st_size > 0


def test_primary_atlas_parts_11_15_schema_provenance_and_no_unconfirmed():
    """Every Part 11-15 atlas entry is VERIFIED with HTTPS primary provenance and zero unconfirmed leaks."""
    atlas = primary_atlas.PRIMARY_ATLAS_PARTS_11_15
    assert primary_atlas.ATLAS_COMMIT == "deluair/bd-open-data@115a61c"
    assert primary_atlas.ATLAS_CHECKED_DATE == "2026-12-25"
    parts_present = {b.part for b in atlas.values()}
    assert parts_present == {11, 12, 13, 14, 15}
    for sid, b in atlas.items():
        assert sid == b.series_id
        assert b.status == "VERIFIED"
        assert b.primary_url.startswith("https://")
        assert sid not in primary_atlas.UNCONFIRMED_EXCLUDED_SERIES
    # Guard against registering unconfirmed or non-HTTPS records
    with pytest.raises(ValueError, match="COULD_NOT_CONFIRM"):
        primary_atlas.PrimaryBenchmark(
            "bb_bgd_ext_debt_stock_jun2026", 13, "BB", "test", 1.0, "USD bn", "2026-06", "2026-12-25", "https://example.com"
        )
    with pytest.raises(ValueError, match="VERIFIED"):
        primary_atlas.PrimaryBenchmark(
            "x", 11, "Inst", "ind", 1.0, "%", "2026-12", "2026-12-25", "https://example.com", status="COULD_NOT_CONFIRM"
        )
    with pytest.raises(ValueError, match="finite"):
        primary_atlas.PrimaryBenchmark(
            "x", 11, "Inst", "ind", float("nan"), "%", "2026-12", "2026-12-25", "https://example.com"
        )


def test_primary_atlas_parts_11_14_macro_rates_and_ldc_identities():
    """Independently re-derive Parts 11-14 spreads, LDC deferral, and EU Art. 33 safeguard."""
    a = primary_atlas.PRIMARY_ATLAS_PARTS_11_15
    # Part 11 spreads
    assert primary_atlas.policy_rate_spread_bps(
        float(a["fed_fomc_target_rate_mid"].value), float(a["ecb_dfr"].value)
    ) == pytest.approx(137.5)
    assert primary_atlas.policy_rate_spread_bps(
        float(a["rbi_repo_rate"].value), 9.00
    ) == pytest.approx(-300.0)
    assert primary_atlas.policy_rate_spread_bps(
        float(a["boj_call_rate_target"].value), float(a["fed_fomc_target_rate_mid"].value)
    ) == pytest.approx(-262.5)
    assert primary_atlas.policy_rate_spread_bps(
        float(a["pboc_lpr_5y"].value), float(a["pboc_lpr_1y"].value)
    ) == pytest.approx(50.0)
    # Part 12 Hormuz crisis & semiconductors
    assert float(a["imf_portwatch_hormuz_dec_yoy"].value) == pytest.approx(-96.26)
    assert float(a["wsts_2026_forecast"].value) == pytest.approx(1803.24)
    # Part 13 US real wage spread (-0.70 pp) & Fed real policy rate vs Core PCE (+0.725 pp)
    assert float(a["bls_us_ahe_yoy"].value) - float(a["bls_us_cpi_headline_yoy"].value) == pytest.approx(-0.70)
    assert float(a["fed_fomc_target_rate_mid"].value) - float(a["bea_us_core_pce_yoy"].value) == pytest.approx(0.725)
    # Part 14 breaking LDC graduation deferral (A/RES/81/8) & EU Reg. (EU) 2026/1395 Art. 33 safeguard
    assert a["un_bgd_ldc_graduation_date"].value == "2029-11-24"
    assert a["eu_eba_expiry_bgd"].value == "2032-11-24"
    assert a["uk_dcts_roo_reform_date"].value == "2026-01-01"
    assert int(a["japan_bd_epa_duty_free_lines"].value) == 7379
    assert primary_atlas.eu_textile_safeguard_triggered(50.0, float(a["eu27_bgd_apparel_share_2026ytd"].value)) is True
    assert primary_atlas.eu_textile_safeguard_triggered(37.0, 19.02) is False
    assert primary_atlas.eu_textile_safeguard_triggered(50.0, 6.0) is False


def test_primary_atlas_part_15_demography_climate_and_ai_identities():
    """Independently re-derive Part 15 CFR, ND-GAIN, WRI, AI ratio, and domain-bound checks."""
    a = primary_atlas.PRIMARY_ATLAS_PARTS_11_15
    # DGHS Dec 23 Dengue CFR
    cfr_pct = float(a["dghs_bd_dengue_2026_deaths"].value) / float(a["dghs_bd_dengue_2026_cases"].value) * 100.0
    assert cfr_pct == pytest.approx(0.290062, abs=1e-5)
    # ND-GAIN score identity: (0.284277 - 0.543534 + 1) * 50 = 37.03715 -> 37.0372
    assert primary_atlas.ndgain_score(0.284277, 0.543534) == pytest.approx(
        float(a["ndgain_2026_bd_score"].value), abs=1e-4
    )
    # WorldRiskIndex geometric mean identity: sqrt(15.91 * 41.51) = 25.6987 -> 25.70
    assert primary_atlas.world_risk_index(15.91, 41.51) == pytest.approx(
        float(a["wri_2026_bd_score"].value), abs=5e-3
    )
    # Stanford AI Index 2026 US/China private AI ratio & Fisher real-rate helper
    assert 285.88 / 12.41 == pytest.approx(23.0363, abs=1e-3)
    assert primary_atlas.fisher_real_rate_pct(7.71, 7.97) == pytest.approx(-0.2408, abs=1e-3)
    # Edge-case domain guards
    with pytest.raises(ValueError, match="-100%"):
        primary_atlas.fisher_real_rate_pct(5.0, -100.0)
    with pytest.raises(ValueError, match="non-negative"):
        primary_atlas.world_risk_index(-1.0, 41.51)
    with pytest.raises(ValueError, match="\\[0, 1\\]"):
        primary_atlas.ndgain_score(1.5, 0.5)
