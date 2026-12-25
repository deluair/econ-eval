"""Statistics: hierarchical bootstrap CIs, paired hypothesis tests, multiplicity control.

Pure numpy + standard library; no scipy dependency. Deterministic given a seed.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from math import comb, erfc, fsum, isfinite, sqrt

import numpy as np

TIE_TOL = 1e-12


def _validate_tol(tol: float, name: str = "tie_tol") -> float:
    if isinstance(tol, bool) or not isfinite(tol) or tol < 0.0:
        raise ValueError(f"{name} must be finite and >= 0, got {tol!r}")
    return float(tol)


def _validate_tasks(scores_by_task: Sequence[Sequence[float]], name: str = "scores_by_task") -> list[np.ndarray]:
    if len(scores_by_task) == 0:
        raise ValueError(f"{name} must be non-empty")
    out: list[np.ndarray] = []
    for i, t in enumerate(scores_by_task):
        arr = np.asarray(t, dtype=float)
        if arr.ndim != 1:
            raise ValueError(f"{name}[{i}] must be a 1D sequence of samples, got {arr.ndim}D")
        if arr.size == 0:
            raise ValueError(f"{name}[{i}] must have at least one sample")
        if not np.all(np.isfinite(arr)):
            raise ValueError(f"{name}[{i}] contains non-finite values")
        out.append(arr)
    return out


def _task_means(scores_by_task: Sequence[Sequence[float]]) -> np.ndarray:
    """Order-invariant compensated per-task means via math.fsum."""
    per_task = _validate_tasks(scores_by_task)
    return np.array([fsum(float(x) for x in t) / len(t) for t in per_task], dtype=float)


def _paired_diffs(
    a_by_task: Sequence[Sequence[float]],
    b_by_task: Sequence[Sequence[float]],
) -> np.ndarray:
    if len(a_by_task) != len(b_by_task):
        raise ValueError(
            f"paired inputs must have equal task counts ({len(a_by_task)} != {len(b_by_task)})"
        )
    if len(a_by_task) == 0:
        return np.empty(0, dtype=float)
    a = _task_means(a_by_task)
    b = _task_means(b_by_task)
    return a - b


def bootstrap_ci(
    scores_by_task: Sequence[Sequence[float]],
    iters: int = 10000,
    seed: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Mean over tasks of per-task means, with a hierarchical percentile bootstrap CI.

    Resamples tasks with replacement; within each resampled task, resamples
    its samples with replacement. Preserves exact draw ordering for reproducibility.
    """
    if isinstance(iters, bool) or not isinstance(iters, int) or iters < 1:
        raise ValueError(f"iters must be an int >= 1, got {iters!r}")
    if isinstance(alpha, bool) or not isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must lie in (0, 1), got {alpha!r}")
    per_task = _validate_tasks(scores_by_task)
    rng = np.random.default_rng(seed)
    n = len(per_task)
    point = float(fsum(fsum(float(x) for x in t) / len(t) for t in per_task) / n)
    # Zero-variance degenerate case: exact degenerate interval prevents IEEE-754
    # mismatch between compensated point mean and np.mean bootstrap draws.
    first_val = float(per_task[0][0])
    if all(bool(np.all(t == first_val)) for t in per_task):
        return point, point, point
    boot = np.empty(iters)
    for b in range(iters):
        task_idx = rng.integers(0, n, n)
        vals = []
        for ti in task_idx:
            t = per_task[ti]
            vals.append(t[rng.integers(0, len(t), len(t))].mean())
        boot[b] = np.mean(vals)
    lo = float(np.percentile(boot, 100 * alpha / 2))
    hi = float(np.percentile(boot, 100 * (1 - alpha / 2)))
    return point, lo, hi


def paired_diff_ci(
    a_by_task: Sequence[Sequence[float]],
    b_by_task: Sequence[Sequence[float]],
    iters: int = 10000,
    seed: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Hierarchical paired bootstrap CI on mean(A - B) across matched tasks.

    Resamples paired tasks jointly with replacement, preserving cross-task
    difficulty covariance, then resamples each model's replicates within task.
    """
    if isinstance(iters, bool) or not isinstance(iters, int) or iters < 1:
        raise ValueError(f"iters must be an int >= 1, got {iters!r}")
    if isinstance(alpha, bool) or not isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must lie in (0, 1), got {alpha!r}")
    if len(a_by_task) != len(b_by_task):
        raise ValueError(
            f"paired inputs must have equal task counts ({len(a_by_task)} != {len(b_by_task)})"
        )
    pa = _validate_tasks(a_by_task, "a_by_task")
    pb = _validate_tasks(b_by_task, "b_by_task")
    n = len(pa)
    task_diffs = [
        fsum(float(x) for x in ta) / len(ta) - fsum(float(x) for x in tb) / len(tb)
        for ta, tb in zip(pa, pb)
    ]
    point = float(fsum(task_diffs) / n)
    # Zero-variance degenerate case: each task is constant within both models
    # and all per-task differences agree within TIE_TOL, preventing IEEE-754
    # uncompensated-mean drift from violating lo <= point <= hi.
    if (
        all(bool(np.all(t == t[0])) for t in pa)
        and all(bool(np.all(t == t[0])) for t in pb)
        and (max(task_diffs) - min(task_diffs) <= TIE_TOL)
    ):
        return point, point, point
    rng = np.random.default_rng(seed)
    # Pre-draw task indices and vectorized within-task bootstrap means when rectangular,
    # falling back to jagged per-task resampling when sample counts vary by task.
    task_idx = rng.integers(0, n, size=(iters, n))
    same_a = len({len(t) for t in pa}) == 1
    same_b = len({len(t) for t in pb}) == 1
    if same_a and same_b:
        mat_a = np.vstack(pa)
        mat_b = np.vstack(pb)
        ka, kb = mat_a.shape[1], mat_b.shape[1]
        sa = rng.integers(0, ka, size=(iters, n, ka))
        sb = rng.integers(0, kb, size=(iters, n, kb))
        picked_a = mat_a[task_idx[:, :, None], sa].mean(axis=2)
        picked_b = mat_b[task_idx[:, :, None], sb].mean(axis=2)
        boot = (picked_a - picked_b).mean(axis=1)
    else:
        boot = np.empty(iters)
        for b in range(iters):
            acc = 0.0
            for ti in task_idx[b]:
                ta, tb = pa[ti], pb[ti]
                ma = ta[rng.integers(0, len(ta), len(ta))].mean()
                mb = tb[rng.integers(0, len(tb), len(tb))].mean()
                acc += float(ma - mb)
            boot[b] = acc / n
    lo = float(np.percentile(boot, 100 * alpha / 2))
    hi = float(np.percentile(boot, 100 * (1 - alpha / 2)))
    return point, lo, hi


def paired_counts(
    a_by_task: Sequence[Sequence[float]],
    b_by_task: Sequence[Sequence[float]],
    tie_tol: float = TIE_TOL,
) -> tuple[int, int, int]:
    """Return (wins, losses, ties) for A vs B on per-task means within tie_tol."""
    tol = _validate_tol(tie_tol, "tie_tol")
    diffs = _paired_diffs(a_by_task, b_by_task)
    wins = int(np.sum(diffs > tol))
    losses = int(np.sum(diffs < -tol))
    ties = int(diffs.size - wins - losses)
    return wins, losses, ties


def paired_winrate(
    a_by_task: Sequence[Sequence[float]],
    b_by_task: Sequence[Sequence[float]],
    tie_tol: float = TIE_TOL,
) -> tuple[float, int]:
    """Fraction of decided tasks where A's mean score exceeds B's (ties excluded)."""
    wins, losses, ties = paired_counts(a_by_task, b_by_task, tie_tol=tie_tol)
    decided = wins + losses
    rate = wins / decided if decided else 0.5
    return rate, wins + losses + ties


def latency_summary(xs: Sequence[float]) -> dict[str, float]:
    """n, mean, median, p95, min, max of per-sample latencies. Raises on empty, negative, or non-finite."""
    vals: list[float] = []
    for x in xs:
        if isinstance(x, bool):
            raise TypeError(f"latencies must be real numbers, got {x!r}")
        vals.append(float(x))
    a = np.asarray(vals, dtype=float)
    if a.size == 0:
        raise ValueError("no latencies")
    if not np.all(np.isfinite(a)):
        raise ValueError("latencies must be finite")
    if np.any(a < 0.0):
        raise ValueError("latencies must be non-negative")
    return {
        "n": int(a.size),
        "mean": float(fsum(float(x) for x in a) / a.size),
        "median": float(np.median(a)),
        "p95": float(np.percentile(a, 95)),
        "min": float(a.min()),
        "max": float(a.max()),
    }


def check_latency_bars(medians: dict[str, float], bars: dict[str, float]) -> list[str]:
    """Sorted model names whose median latency exceeds their bar (models without rows ignored)."""
    for name, bar in bars.items():
        if isinstance(bar, bool) or not isfinite(bar) or bar < 0.0:
            raise ValueError(f"latency bar for {name!r} must be finite and >= 0, got {bar!r}")
    for name, med in medians.items():
        if isinstance(med, bool) or not isfinite(med) or med < 0.0:
            raise ValueError(f"median latency for {name!r} must be finite and >= 0, got {med!r}")
    return sorted(n for n, b in bars.items() if n in medians and medians[n] > b)


def sign_test(
    a_by_task: Sequence[Sequence[float]],
    b_by_task: Sequence[Sequence[float]],
    tie_tol: float = TIE_TOL,
) -> float:
    """Two-sided exact binomial sign test p-value on per-task A>B vs A<B (ties dropped)."""
    pos, neg, _ = paired_counts(a_by_task, b_by_task, tie_tol=tie_tol)
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    # Two-sided: P(X <= k) + P(X >= n-k) under Binom(n, 0.5)
    tail = sum(comb(n, i) for i in range(k + 1)) / (2 ** n)
    return float(min(1.0, 2.0 * tail))


def wilcoxon_signed_rank(
    a_by_task: Sequence[Sequence[float]],
    b_by_task: Sequence[Sequence[float]],
    tie_tol: float = TIE_TOL,
) -> float:
    """Two-sided Wilcoxon signed-rank p-value on per-task mean differences.

    Zero differences (|d| <= tie_tol) are dropped (Wilcoxon 1945). Tied nonzero
    magnitudes receive average midranks. For n <= 50 nonzero tasks, computes the
    EXACT permutation p-value over all 2^n symmetric sign assignments via dynamic
    programming on doubled integer midranks (2 * r_i). Above n = 50, uses the
    tie- and continuity-corrected normal approximation.
    """
    tol = _validate_tol(tie_tol, "tie_tol")
    diffs = _paired_diffs(a_by_task, b_by_task)
    nz = [float(d) for d in diffs if abs(float(d)) > tol]
    n = len(nz)
    if n == 0:
        return 1.0
    abs_d = np.array([abs(d) for d in nz], dtype=float)
    order = np.argsort(abs_d)
    ranks2 = [0] * n  # 2 * midrank is always an integer
    tie_sizes: list[int] = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(abs_d[order[j + 1]] - abs_d[order[i]]) <= tol:
            j += 1
        # 1-based positions i+1..j+1 have average (i+j+2)/2, so doubled midrank = i+j+2
        r2 = i + j + 2
        for k in range(i, j + 1):
            ranks2[order[k]] = r2
        tie_sizes.append(j - i + 1)
        i = j + 1
    w_pos2 = sum(ranks2[k] for k in range(n) if nz[k] > 0)
    w_neg2 = sum(ranks2[k] for k in range(n) if nz[k] < 0)
    w_min2 = min(w_pos2, w_neg2)
    if n <= 50:
        dp: dict[int, int] = {0: 1}
        for r2 in ranks2:
            nxt = dict(dp)
            for s, cnt in dp.items():
                nxt[s + r2] = nxt.get(s + r2, 0) + cnt
            dp = nxt
        tail = sum(cnt for s, cnt in dp.items() if s <= w_min2) / (2 ** n)
        return float(min(1.0, 2.0 * tail))
    # Normal approximation with tie and continuity correction for large n.
    w_obs = w_pos2 / 2.0
    mean_w = n * (n + 1) / 4.0
    tie_corr = sum(t * (t * t - 1) for t in tie_sizes) / 48.0
    var_w = n * (n + 1) * (2 * n + 1) / 24.0 - tie_corr
    if var_w <= 0.0:
        return 1.0
    z = max(0.0, abs(w_obs - mean_w) - 0.5) / sqrt(var_w)
    return float(min(1.0, erfc(z / sqrt(2.0))))


def holm_bonferroni(p_values: Sequence[float]) -> list[float]:
    """Holm (1979) step-down FWER-adjusted p-values, preserving input order."""
    m = len(p_values)
    if m == 0:
        return []
    for p in p_values:
        if isinstance(p, bool) or not isfinite(p) or p < 0.0 or p > 1.0:
            raise ValueError(f"p-values must lie in [0, 1], got {p!r}")
    order = sorted(range(m), key=lambda i: p_values[i])
    adj = [0.0] * m
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, max(running_max, (m - rank) * float(p_values[idx])))
        adj[idx] = val
        running_max = val
    return adj


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Benjamini & Hochberg (1995) step-up FDR-adjusted q-values, preserving order."""
    m = len(p_values)
    if m == 0:
        return []
    for p in p_values:
        if isinstance(p, bool) or not isfinite(p) or p < 0.0 or p > 1.0:
            raise ValueError(f"p-values must lie in [0, 1], got {p!r}")
    order = sorted(range(m), key=lambda i: p_values[i])
    adj = [0.0] * m
    running_min = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        val = min(running_min, (m / (rank_rev + 1)) * float(p_values[idx]))
        adj[idx] = val
        running_min = val
    return adj


def cohens_kappa(rater_a: Sequence[object], rater_b: Sequence[object]) -> float:
    """Unweighted Cohen's kappa for two sequences of binary/categorical ratings."""
    if len(rater_a) != len(rater_b) or len(rater_a) == 0:
        raise ValueError("raters must be non-empty and equal length")
    for seq_name, seq in (("rater_a", rater_a), ("rater_b", rater_b)):
        for v in seq:
            if isinstance(v, float) and not isfinite(v):
                raise ValueError(f"{seq_name} contains non-finite value {v!r}")
    n = len(rater_a)
    counts_a = Counter(rater_a)
    counts_b = Counter(rater_b)
    labels = list(dict.fromkeys([*rater_a, *rater_b]))
    p_o = sum(1 for a, b in zip(rater_a, rater_b) if a == b) / n
    p_e = fsum((counts_a[lab] / n) * (counts_b[lab] / n) for lab in labels)
    if abs(1.0 - p_e) <= TIE_TOL:
        return 1.0 if abs(1.0 - p_o) <= TIE_TOL else 0.0
    return float((p_o - p_e) / (1.0 - p_e))


def task_discrimination(
    scores_by_task: dict[str, dict[str, Sequence[float]]],
    ceiling_tol: float = TIE_TOL,
) -> list[dict[str, float | str | int]]:
    """Item-level spread and ceiling-saturation diagnostics across models.

    Input maps task_id -> {model_id -> sample_scores}. Sorted by spread descending.
    """
    tol = _validate_tol(ceiling_tol, "ceiling_tol")
    rows: list[dict[str, float | str | int]] = []
    for task_id, by_model in sorted(scores_by_task.items()):
        if not by_model:
            continue
        means: dict[str, float] = {}
        for m, xs in by_model.items():
            if len(xs) == 0:
                continue
            arr = np.asarray(xs, dtype=float)
            if arr.ndim != 1:
                raise ValueError(f"{task_id}/{m} samples must be 1D, got {arr.ndim}D")
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"{task_id}/{m} contains non-finite values")
            means[m] = fsum(float(x) for x in arr) / arr.size
        if not means:
            continue
        vals = np.array(list(means.values()), dtype=float)
        worst_m = min(means, key=lambda m: (means[m], m))
        best = float(vals.max())
        worst = float(vals.min())
        spread = best - worst
        ceiling_rate = float(np.mean(vals >= 1.0 - tol))
        rows.append({
            "task_id": task_id,
            "n_models": len(means),
            "mean": float(fsum(float(x) for x in vals) / vals.size),
            "std": float(vals.std(ddof=0)),
            "min": worst,
            "max": best,
            "spread": spread,
            "worst_model": worst_m,
            "ceiling_rate": ceiling_rate,
            "saturated": int(spread <= tol),
        })
    rows.sort(key=lambda r: (-float(r["spread"]), str(r["task_id"])))
    return rows
