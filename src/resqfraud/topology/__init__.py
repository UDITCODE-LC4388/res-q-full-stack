"""Residual interaction topology discovery (SHAP interactions + Friedman H^2)."""

from resqfraud.topology.edge_select import (
    discover_residual_edges,
    jaccard_edge_stability,
    load_edges_json,
    save_edges_json,
)

__all__ = [
    "discover_residual_edges",
    "jaccard_edge_stability",
    "load_edges_json",
    "save_edges_json",
]
