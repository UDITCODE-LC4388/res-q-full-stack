"""Time-ordered data splitting with purge gaps, rolling-origin CV, and hash locking."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler


@dataclass(frozen=True)
class SplitResult:
    """Indices and metadata for a time-ordered train/val/test split."""

    train_idx: np.ndarray
    val_idx: np.ndarray
    test_idx: np.ndarray
    purge_gap_s: float
    split_hash: str
    n_train_fraud: int
    n_val_fraud: int
    n_test_fraud: int


def compute_split_hash(
    train_idx: np.ndarray,
    val_idx: np.ndarray,
    test_idx: np.ndarray,
) -> str:
    """Compute deterministic SHA-256 hash over split index arrays."""
    h = hashlib.sha256()
    for arr in (train_idx, val_idx, test_idx):
        h.update(arr.astype(np.int64).tobytes())
        h.update(b"|")
    return h.hexdigest()


def time_ordered_split(
    df: pd.DataFrame,
    time_col: str,
    label_col: str,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
    test_frac: float = 0.15,
    purge_gap_s: float = 3600.0,
) -> SplitResult:
    """Split a dataframe into time-ordered train/val/test folds with purge gaps.

    Rows are sorted by `time_col` (stable). Rows falling inside the purge gap
    immediately after `max(train_time)` and `max(val_time)` are dropped so no
    temporal leakage occurs across boundaries.
    """
    if not np.isclose(train_frac + val_frac + test_frac, 1.0, atol=1e-6):
        raise ValueError("train_frac + val_frac + test_frac must sum to 1.0")

    order = np.argsort(df[time_col].to_numpy(), kind="mergesort")
    times = df[time_col].to_numpy()[order]
    labels = df[label_col].to_numpy()[order]
    n = len(order)

    train_end = int(n * train_frac)
    t_train_max = times[train_end - 1]
    val_start = int(np.searchsorted(times, t_train_max + purge_gap_s, side="left"))
    val_start = max(val_start, train_end)

    val_target_end = min(n, val_start + int(n * val_frac))
    if val_target_end <= val_start:
        raise ValueError("Validation fold is empty after applying purge gap.")

    t_val_max = times[val_target_end - 1]
    test_start = int(np.searchsorted(times, t_val_max + purge_gap_s, side="left"))
    test_start = max(test_start, val_target_end)
    if test_start >= n:
        raise ValueError("Test fold is empty after applying purge gap.")

    train_idx = order[:train_end]
    val_idx = order[val_start:val_target_end]
    test_idx = order[test_start:]

    split_hash = compute_split_hash(train_idx, val_idx, test_idx)
    return SplitResult(
        train_idx=train_idx,
        val_idx=val_idx,
        test_idx=test_idx,
        purge_gap_s=purge_gap_s,
        split_hash=split_hash,
        n_train_fraud=int(labels[:train_end].sum()),
        n_val_fraud=int(labels[val_start:val_target_end].sum()),
        n_test_fraud=int(labels[test_start:].sum()),
    )


def rolling_origin_folds(
    times: np.ndarray,
    n_blocks: int = 5,
    purge_gap_s: float = 3600.0,
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield (train_idx, val_idx) expanding-window time-blocked CV folds.

    Expects `times` to correspond to rows 0..len(times)-1. Returns indices
    sorted by time with at least `purge_gap_s` separating train and val.
    """
    order = np.argsort(times, kind="mergesort")
    sorted_t = times[order]
    n = len(order)
    block_size = n // (n_blocks + 1)
    if block_size == 0:
        raise ValueError("Not enough rows for requested n_blocks.")

    for b in range(1, n_blocks + 1):
        tr_end = b * block_size
        t_max = sorted_t[tr_end - 1]
        va_start = int(np.searchsorted(sorted_t, t_max + purge_gap_s, side="left"))
        va_start = max(va_start, tr_end)
        va_end = (b + 1) * block_size if b < n_blocks else n
        if va_start < va_end:
            yield order[:tr_end], order[va_start:va_end]


def fit_train_only_scaler(
    X_train: np.ndarray,
    X_val: np.ndarray,
    X_test: np.ndarray | None = None,
) -> tuple[RobustScaler, np.ndarray, np.ndarray, np.ndarray | None]:
    """Fit RobustScaler strictly on X_train and transform val/test."""
    scaler = RobustScaler()
    X_tr_s = scaler.fit_transform(X_train)
    X_va_s = scaler.transform(X_val)
    X_te_s = scaler.transform(X_test) if X_test is not None else None
    return scaler, X_tr_s, X_va_s, X_te_s
