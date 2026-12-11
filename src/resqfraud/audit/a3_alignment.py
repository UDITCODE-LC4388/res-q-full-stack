"""A3 Held-out Kernel-Target Alignment (quantum vs best classical kernel)."""

from __future__ import annotations

import numpy as np

from resqfraud.quantum.kernels import kernel_target_alignment


def run_a3_alignment(
    K_Q_val: np.ndarray,
    K_C_val: np.ndarray,
    y_val: np.ndarray,
    thresholds: dict,
    seed_diffs: list[float] | None = None,
) -> dict:
    """Compare held-out class-balanced KTA of quantum vs best classical kernel."""
    kta_q = kernel_target_alignment(K_Q_val, y_val, class_balanced=True)
    kta_c = kernel_target_alignment(K_C_val, y_val, class_balanced=True)
    lift = kta_q - kta_c

    if seed_diffs is not None and len(seed_diffs) >= 2:
        mean_lift = float(np.mean(seed_diffs))
        std_lift = float(np.std(seed_diffs, ddof=1))
    else:
        mean_lift = float(lift)
        std_lift = 0.0

    exceeds_var = mean_lift > std_lift if thresholds.get("require_exceeds_seed_std", True) else True
    passed = (
        mean_lift >= thresholds.get("min_kta_lift_over_classical", 0.01)
        and exceeds_var
    )
    return {
        "passed": bool(passed),
        "kta_quantum": float(kta_q),
        "kta_classical": float(kta_c),
        "lift": float(mean_lift),
        "seed_std": float(std_lift),
    }
