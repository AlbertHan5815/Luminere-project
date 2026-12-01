"""Exact paired Wilcoxon signed-rank, bootstrap CI, and rank-biserial (stdlib only)."""

from __future__ import annotations

import math
import random
from typing import Iterable, Sequence


def _ranks(values: Sequence[float]) -> list[float]:
    indexed = sorted(enumerate(values), key=lambda iv: iv[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j < len(indexed) and indexed[j][1] == indexed[i][1]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg
        i = j
    return ranks


def median(values: Sequence[float]) -> float:
    if not values:
        raise ValueError("empty")
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def wilcoxon_signed_rank(x: Sequence[float], y: Sequence[float]) -> dict:
    """Two-sided exact Wilcoxon signed-rank on paired y - x (zeros dropped).

    Exact p-value enumerates all 2^n sign assignments of the fixed ranks (n pairs
    after dropping zeros). Feasible for n <= 20. Average ranks are used for ties
    in |d|; the enumeration still treats each pair's sign as independent.
    """
    if len(x) != len(y):
        raise ValueError("length mismatch")
    diffs = [float(b) - float(a) for a, b in zip(x, y) if float(b) != float(a)]
    n = len(diffs)
    if n == 0:
        return {
            "n_pairs": len(x),
            "n_used": 0,
            "w_plus": 0.0,
            "w_minus": 0.0,
            "p_two_sided": 1.0,
            "rank_biserial": 0.0,
            "median_diff": 0.0,
        }
    abs_d = [abs(d) for d in diffs]
    ranks = _ranks(abs_d)
    w_plus = sum(r for d, r in zip(diffs, ranks) if d > 0)
    w_minus = sum(r for d, r in zip(diffs, ranks) if d < 0)
    expected = n * (n + 1) / 4.0
    observed = abs(w_plus - expected)
    total = 1 << n
    extreme = 0
    # Bit i set => pair i contributes +rank (positive sign).
    for mask in range(total):
        wp = 0.0
        for i, r in enumerate(ranks):
            if mask & (1 << i):
                wp += r
        if abs(wp - expected) >= observed - 1e-12:
            extreme += 1
    p = extreme / total
    denom = n * (n + 1) / 2.0
    r_rb = (w_plus - w_minus) / denom if denom else 0.0
    return {
        "n_pairs": len(x),
        "n_used": n,
        "w_plus": round(w_plus, 4),
        "w_minus": round(w_minus, 4),
        "p_two_sided": round(p, 6),
        "rank_biserial": round(r_rb, 4),
        "median_diff": round(median([float(b) - float(a) for a, b in zip(x, y)]), 6),
    }


def bootstrap_median_diff_ci(
    x: Sequence[float],
    y: Sequence[float],
    draws: int = 10000,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict:
    rng = random.Random(seed)
    n = len(x)
    diffs = [float(b) - float(a) for a, b in zip(x, y)]
    samples: list[float] = []
    for _ in range(draws):
        idx = [rng.randrange(n) for _ in range(n)]
        samples.append(median([diffs[i] for i in idx]))
    samples.sort()
    lo_i = int(math.floor((alpha / 2) * draws))
    hi_i = int(math.ceil((1 - alpha / 2) * draws)) - 1
    lo_i = max(0, min(draws - 1, lo_i))
    hi_i = max(0, min(draws - 1, hi_i))
    return {
        "median_diff": round(median(diffs), 6),
        "ci95_low": round(samples[lo_i], 6),
        "ci95_high": round(samples[hi_i], 6),
        "draws": draws,
        "seed": seed,
    }


def holm(pvalues: dict[str, float], alpha: float = 0.05) -> dict[str, dict]:
    """Holm step-down adjustment. A hypothesis is rejected only if it and every
    smaller p-value meet their step thresholds. Later hypotheses stay unrejected
    once one step fails.
    """
    ordered = sorted(pvalues.items(), key=lambda item: (item[1], item[0]))
    m = len(ordered)
    out: dict[str, dict] = {}
    still = True
    for index, (name, p) in enumerate(ordered):
        threshold = alpha / (m - index)
        reject = bool(still and p <= threshold + 1e-15)
        if not reject:
            still = False
        out[name] = {
            "p": p,
            "threshold": threshold,
            "rank": index + 1,
            "rejected": reject,
        }
    return out


def paired_report(x: Sequence[float], y: Sequence[float], cfg: dict) -> dict:
    wx = wilcoxon_signed_rank(x, y)
    ci = bootstrap_median_diff_ci(
        x, y, draws=int(cfg.get("bootstrap_draws", 10000)), seed=int(cfg.get("bootstrap_seed", 0))
    )
    return {
        "mean_x": round(mean(x), 6),
        "mean_y": round(mean(y), 6),
        "median_x": round(median(x), 6),
        "median_y": round(median(y), 6),
        **wx,
        **{f"bootstrap_{k}": v for k, v in ci.items() if k != "median_diff"},
        "bootstrap_median_diff": ci["median_diff"],
    }
