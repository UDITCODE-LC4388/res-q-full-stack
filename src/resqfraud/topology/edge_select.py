"""Residual-wired topology discovery via SHAP tree interactions & Friedman H^2."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor


def _friedman_h2_matrix(
    model: GradientBoostingRegressor,
    Z: np.ndarray,
    max_samples: int = 200,
) -> np.ndarray:
    """Estimate pairwise interaction strength matrix via empirical 2D vs 1D variance."""
    k = Z.shape[1]
    H = np.zeros((k, k), dtype=np.float64)
    if len(Z) > max_samples:
        Z_sub = Z[:max_samples]
    else:
        Z_sub = Z

    grid_pts = np.linspace(0.0, np.pi, 7)
    # 1D partial dependence centering
    pd_1d = {}
    for i in range(k):
        vals = []
        Z_tmp = Z_sub.copy()
        for g in grid_pts:
            Z_tmp[:, i] = g
            vals.append(np.mean(model.predict(Z_tmp)))
        pd_1d[i] = np.array(vals) - np.mean(vals)

    for i in range(k):
        for j in range(i + 1, k):
            # Evaluate 2D grid and subtract additive 1D terms
            diff_sq = []
            Z_tmp = Z_sub.copy()
            for gi_idx, gi in enumerate(grid_pts):
                for gj_idx, gj in enumerate(grid_pts):
                    Z_tmp[:, i] = gi
                    Z_tmp[:, j] = gj
                    f_ij = np.mean(model.predict(Z_tmp))
                    diff_sq.append((f_ij - pd_1d[i][gi_idx] - pd_1d[j][gj_idx]) ** 2)
            denom = float(np.var(model.predict(Z_sub)) + 1e-12)
            score = float(np.mean(diff_sq) / denom)
            H[i, j] = H[j, i] = score
    return H


def discover_residual_edges(
    Z: np.ndarray,
    residual: np.ndarray,
    n_edges: int | None = None,
    use_shap: bool = True,
    use_friedman_h2: bool = True,
    seed: int = 0,
) -> tuple[list[tuple[int, int]], np.ndarray]:
    """Fit g(z) on residual (y - p_c) and return top |E| edges (k <= |E| <= 2k) + score matrix."""
    k = Z.shape[1]
    if n_edges is None:
        n_edges = min(2 * k, max(k, int(1.5 * k)))
    n_edges = max(k, min(2 * k, n_edges))
    max_possible = k * (k - 1) // 2
    n_edges = min(n_edges, max_possible)

    g = GradientBoostingRegressor(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.8,
        random_state=seed,
    )
    g.fit(Z, residual)

    score_mat = np.zeros((k, k), dtype=np.float64)

    if use_shap:
        import shap

        explainer = shap.TreeExplainer(g)
        Z_sub = Z[: min(len(Z), 256)]
        inter = explainer.shap_interaction_values(Z_sub)
        shap_mat = np.mean(np.abs(inter), axis=0)
        np.fill_diagonal(shap_mat, 0.0)
        if np.max(shap_mat) > 0:
            shap_mat = shap_mat / np.max(shap_mat)
        score_mat += shap_mat

    if use_friedman_h2:
        h2_mat = _friedman_h2_matrix(g, Z)
        np.fill_diagonal(h2_mat, 0.0)
        if np.max(h2_mat) > 0:
            h2_mat = h2_mat / np.max(h2_mat)
        score_mat += h2_mat

    pairs = []
    for i in range(k):
        for j in range(i + 1, k):
            pairs.append((float(score_mat[i, j]), (i, j)))
    pairs.sort(key=lambda x: x[0], reverse=True)
    edges = [p[1] for p in pairs[:n_edges]]
    return edges, score_mat


def jaccard_edge_stability(edge_lists: Sequence[Sequence[tuple[int, int]]]) -> float:
    """Compute mean pairwise Jaccard similarity across seed edge sets."""
    if len(edge_lists) < 2:
        return 1.0
    sets = [set((min(u, v), max(u, v)) for u, v in el) for el in edge_lists]
    sims = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            union = len(sets[i] | sets[j])
            sims.append(len(sets[i] & sets[j]) / union if union > 0 else 1.0)
    return float(np.mean(sims))


def save_edges_json(edges: Sequence[tuple[int, int]], out_path: str | Path, meta: dict | None = None) -> None:
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    payload = {"edges": [[int(u), int(v)] for u, v in edges], "meta": meta or {}}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def load_edges_json(path: str | Path) -> list[tuple[int, int]]:
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    return [(int(u), int(v)) for u, v in payload["edges"]]
