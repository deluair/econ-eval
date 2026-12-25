"""Build a markdown leaderboard + quality-vs-cost plot from scores.sqlite."""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

from econ_eval import stats
from econ_eval.config import PRICES, SUBSCRIPTION_MODELS

TRACKS = ["quantitative", "reasoning", "coding", "writing", "finance", "review", "agent"]


def _load(db_path: Path, tracks: list[str] | None = None, models: list[str] | None = None):
    con = sqlite3.connect(db_path)
    sql = "SELECT task_id, track, model, score, passed, tokens_in, tokens_out FROM scores"
    where, params = [], []
    if tracks:
        placeholders = ",".join("?" * len(tracks))
        where.append(f"track IN ({placeholders})")
        params += list(tracks)
    if models:
        # model ids as stored in the DB; needed once contestants have run different
        # task sets (the 2026-09-15 five ran 50 tasks, the 2026-08-01 fleet 20)
        placeholders = ",".join("?" * len(models))
        where.append(f"model IN ({placeholders})")
        params += list(models)
    if where:
        sql += " WHERE " + " AND ".join(where)
    try:
        rows = con.execute(sql, tuple(params)).fetchall()
    finally:
        con.close()
    # scores[model][track][task_id] -> list of scores
    scores: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    cost = defaultdict(float)
    correct = defaultdict(int)
    for task_id, track, model, score, passed, ti, to in rows:
        scores[model][track][task_id].append(score)
        p = PRICES.get(model, {"in": 0, "out": 0})
        cost[model] += (ti or 0) / 1e6 * p["in"] + (to or 0) / 1e6 * p["out"]
        correct[model] += int(passed or 0)
    return scores, cost, correct


def _by_task(model_scores: dict) -> list[list[float]]:
    return [model_scores[tid] for tid in sorted(model_scores)]


def _paired_task_lists(scores: dict, model_a: str, model_b: str) -> tuple[list[list[float]], list[list[float]]]:
    a_tasks, b_tasks = [], []
    all_tracks = list(TRACKS) + sorted(
        (set(scores[model_a]) | set(scores[model_b])) - set(TRACKS)
    )
    for tr in all_tracks:
        common_ids = sorted(set(scores[model_a].get(tr, {})) & set(scores[model_b].get(tr, {})))
        for tid in common_ids:
            a_tasks.append(scores[model_a][tr][tid])
            b_tasks.append(scores[model_b][tr][tid])
    return a_tasks, b_tasks


def build_report(db_path: Path, out_md: Path, out_png: Path,
                 tracks: list[str] | None = None, only_models: list[str] | None = None) -> None:
    scores, cost, correct = _load(db_path, tracks, only_models)
    models = sorted(scores.keys())
    lines = ["# econ-eval results", ""]
    if tracks:
        lines += [f"Tracks included: {', '.join(tracks)}.", ""]
    if only_models:
        lines += [f"Models included: {', '.join(only_models)}.", ""]

    if not models:
        lines += ["No matching score rows found.", ""]
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text("\n".join(lines), encoding="utf-8")
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.text(0.5, 0.5, "No matching score rows", ha="center", va="center")
        ax.axis("off")
        out_png.parent.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(out_png, dpi=120)
        plt.close(fig)
        return

    # Overall per-model score with CI, best first
    lines += ["## Overall", "",
              "| model | score | 95% CI | total cost (USD) | cost/correct (USD) |",
              "|---|---|---|---|---|"]
    overall_means: dict[str, float] = {}
    overall_ci: dict[str, tuple[float, float]] = {}
    for m in models:
        all_tasks = [t for tr in scores[m].values() for t in tr.values()]
        pt, lo, hi = stats.bootstrap_ci(all_tasks, iters=5000, seed=0)
        overall_means[m] = pt
        overall_ci[m] = (lo, hi)
    ranked = sorted(models, key=lambda m: overall_means[m], reverse=True)
    for m in ranked:
        lo, hi = overall_ci[m]
        if m in SUBSCRIPTION_MODELS:
            cost_s, cpc_s = "subscription", "n/a"
        else:
            cpc = cost[m] / correct[m] if correct[m] else float("nan")
            cost_s = f"{cost[m]:.2f}"
            cpc_s = f"{cpc:.4f}" if correct[m] else "n/a"
        lines.append(f"| {m} | {overall_means[m]:.3f} | [{lo:.3f}, {hi:.3f}] "
                     f"| {cost_s} | {cpc_s} |")
    lines.append("")

    # Per-track, best first (covering all tracks present in loaded scores)
    present_tracks = list(TRACKS) + sorted(
        {tr for m in models for tr in scores[m]} - set(TRACKS)
    )
    for track in present_tracks:
        present = [m for m in models if track in scores[m]]
        if not present:
            continue
        rows = []
        for m in present:
            pt, lo, hi = stats.bootstrap_ci(_by_task(scores[m][track]), iters=5000, seed=0)
            rows.append((pt, lo, hi, m))
        rows.sort(reverse=True)
        lines += [f"## {track}", "", "| model | score | 95% CI |", "|---|---|---|"]
        for pt, lo, hi, m in rows:
            lines.append(f"| {m} | {pt:.3f} | [{lo:.3f}, {hi:.3f}] |")
        lines.append("")

    # Head-to-head (needs exactly two models)
    if len(models) == 2:
        a, b = models
        a_tasks, b_tasks = _paired_task_lists(scores, a, b)
        wins, losses, ties = stats.paired_counts(a_tasks, b_tasks)
        rate, n = stats.paired_winrate(a_tasks, b_tasks)
        p = stats.sign_test(a_tasks, b_tasks)
        p_w = stats.wilcoxon_signed_rank(a_tasks, b_tasks)
        sig = "significant" if p < 0.05 else "NOT significant"
        leader = a if rate > 0.5 else (b if rate < 0.5 else "tie")
        delta_line = ""
        if n > 0:
            d_pt, d_lo, d_hi = stats.paired_diff_ci(a_tasks, b_tasks, iters=5000, seed=0)
            delta_line = f"- paired mean diff ({a} - {b}): {d_pt:+.3f} (95% CI [{d_lo:+.3f}, {d_hi:+.3f}])"
        lines += ["## Head-to-head", "",
                  f"- tasks compared: {n} (W/L/T: {wins}/{losses}/{ties})",
                  f"- {a} win-rate vs {b}: {rate:.2f}"]
        if delta_line:
            lines.append(delta_line)
        lines += [f"- sign-test p-value: {p:.4f} ({sig} at alpha=0.05)",
                  f"- Wilcoxon signed-rank p-value: {p_w:.4f}",
                  "- verdict: " + (
                      f"{leader} wins" if (p < 0.05 and leader != "tie")
                      else "no significant difference"),
                  ""]
    elif len(models) > 2:
        # Anchor: Opus 4.8 when it is in the set (the 2026-08-01 design); otherwise the
        # top-ranked model, so a filtered run (2026-09-15, subscription models)
        # still gets paired hypothesis tests against its leader.
        anchor = "claude-opus-4-8" if "claude-opus-4-8" in models else ranked[0]
        short = "opus" if anchor == "claude-opus-4-8" else anchor
        paired_entries = []
        for m in ranked:
            if m == anchor:
                continue
            a_tasks, b_tasks = _paired_task_lists(scores, m, anchor)
            if not a_tasks:
                continue
            wins, losses, ties = stats.paired_counts(a_tasks, b_tasks)
            rate, n = stats.paired_winrate(a_tasks, b_tasks)
            p_sign = stats.sign_test(a_tasks, b_tasks)
            p_wilc = stats.wilcoxon_signed_rank(a_tasks, b_tasks)
            d_pt, d_lo, d_hi = stats.paired_diff_ci(a_tasks, b_tasks, iters=5000, seed=0)
            paired_entries.append((m, d_pt, d_lo, d_hi, wins, losses, ties, rate, n, p_sign, p_wilc))
        holm_sign = stats.holm_bonferroni([e[9] for e in paired_entries])
        lines += [
            f"## Paired vs {short}",
            "",
            f"| model | delta (95% CI) | W/L/T | win-rate vs {short} | tasks | sign-test p | Holm p | Wilcoxon p | verdict |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for (m, d_pt, d_lo, d_hi, wins, losses, ties, rate, n, p_sign, p_wilc), h_p in zip(
            paired_entries, holm_sign
        ):
            if p_sign >= 0.05:
                verdict = "no significant difference"
            else:
                direction = f"beats {short}" if rate > 0.5 else f"loses to {short}"
                verdict = f"{direction} (Holm)" if h_p < 0.05 else f"{direction} (unadj.)"
            lines.append(
                f"| {m} | {d_pt:+.3f} [{d_lo:+.3f}, {d_hi:+.3f}] | {wins}/{losses}/{ties} "
                f"| {rate:.2f} | {n} | {p_sign:.4f} | {h_p:.4f} | {p_wilc:.4f} | {verdict} |"
            )
        lines.append("")

    # Task discrimination diagnostics across models
    if len(models) >= 2:
        by_task_all: dict[str, dict[str, list[float]]] = defaultdict(dict)
        for m in models:
            for tr_map in scores[m].values():
                for tid, xs in tr_map.items():
                    by_task_all[tid][m] = xs
        disc = stats.task_discrimination(by_task_all)
        n_total = len(disc)
        n_sat = sum(int(r["saturated"]) for r in disc)
        lines += [
            "## Task discrimination",
            "",
            (
                f"Discriminating tasks: {n_total - n_sat}/{n_total}; "
                f"ceiling-saturated (spread = 0): {n_sat}/{n_total}."
            ),
            "",
        ]

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")

    # Quality vs cost-per-correct scatter (log x), or ranked score dot plot if all subscription
    priced = [
        (m, cost[m] / correct[m])
        for m in models
        if m not in SUBSCRIPTION_MODELS and correct[m] > 0 and cost[m] > 0
    ]
    fig, ax = plt.subplots(figsize=(8, 5))
    if priced:
        for m, cpc in priced:
            ax.scatter(cpc, overall_means[m], s=80)
            ax.annotate(m.split("/")[-1], (cpc, overall_means[m]), xytext=(5, 5),
                        textcoords="offset points", fontsize=8)
        ax.set_xscale("log")
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.set_xlabel("cost per correct answer (USD, log scale)")
        ax.set_ylabel("mean score")
        ax.set_title("econ-eval: quality vs cost")
        ax.grid(True, alpha=0.3)
    else:
        ys = list(range(len(ranked)))
        pts = [overall_means[m] for m in ranked]
        lo_err = [max(0.0, overall_means[m] - overall_ci[m][0]) for m in ranked]
        hi_err = [max(0.0, overall_ci[m][1] - overall_means[m]) for m in ranked]
        ax.errorbar(pts, ys, xerr=[lo_err, hi_err], fmt="o", capsize=3)
        ax.set_yticks(ys)
        ax.set_yticklabels([m.split("/")[-1] for m in ranked], fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel("mean score (95% bootstrap CI)")
        ax.set_title("econ-eval: score comparison (subscription-only)")
        ax.grid(True, axis="x", alpha=0.3)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_png, dpi=120)
    plt.close(fig)
