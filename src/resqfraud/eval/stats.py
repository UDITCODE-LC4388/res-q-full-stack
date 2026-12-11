"""Paired bootstrap 95% CI and Wilcoxon signed-rank with Holm correction."""

from __future__ import annotations

import numpy as np
from scipy.stats import wilcoxon


def paired_bootstrap_ci(
    vals_a: np.ndarray,
    vals_b: np.ndarray,
    n_resamples: int = 1000,
    alpha: float = 0.05,
    seed: int = 0,
) -> dict[str, float]:
    """Paired bootstrap 95% interval on (vals_a - vals_b), e.g., Arm F minus Arm C."""
    diffs = np.asarray(vals_a, dtype=np.float64) - np.asarray(vals_b, dtype=np.float64)
    n = len(diffs)
    rng = np.random.default_rng(seed)
    boot_means = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        boot_means[i] = np.mean(diffs[idx])

    lo = float(np.percentile(boot_means, 100.0 * (alpha / 2.0)))
    hi = float(np.percentile(boot_means, 100.0 * (1.0 - alpha / 2.0)))
    return {
        "mean_diff": float(np.mean(diffs)),
        "ci_low": lo,
        "ci_high": hi,
        "excludes_zero": bool(lo > 0.0 or hi < 0.0),
    }


def wilcoxon_holm_comparison(
    target_vals: np.ndarray,
    baseline_dict: dict[str, np.ndarray],
) -> dict[str, dict[str, float]]:
    """Pairwise Wilcoxon signed-rank tests (target vs baselines) with Holm-Bonferroni correction."""
    raw_p: list[tuple[str, float, float]] = []
    for name, b_vals in baseline_dict.items():
        diffs = np.asarray(target_vals, dtype=np.float64) - np.asarray(b_vals, dtype=np.float64)
        if np.allclose(diffs, 0.0):
            stat, p = 0.0, 1.0
        else:
            res = wilcoxon(diffs, zero_method="wilcox", alternative="two-sided")
            stat, p = float(res.statistic), float(res.pvalue)
        raw_p.append((name, stat, p))

    # Holm-Bonferroni step-down
    raw_p.sort(key=lambda x: x[2])
    m = len(raw_p)
    out: dict[str, dict[str, float]] = {}
    prev_adj = 0.0
    for rank, (name, stat, p) in enumerate(raw_p):
        adj = min(1.0, max(prev_adj, p * (m - rank)))
        prev_adj = adj
        out[name] = {
            "statistic": stat,
            "p_raw": p,
            "p_holm": adj,
            "significant_05": bool(adj < 0.05),
        }
    return out
