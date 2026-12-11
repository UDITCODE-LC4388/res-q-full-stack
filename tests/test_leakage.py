"""Automated leakage tests: run before any model code."""

from __future__ import annotations

import numpy as np
import pandas as pd

from resqfraud.data.splits import (
    compute_split_hash,
    fit_train_only_scaler,
    rolling_origin_folds,
    time_ordered_split,
)


def _make_ordered_df(n: int = 2000) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    times = np.linspace(0, 172800, n)  # 48 hours
    labels = np.zeros(n, dtype=int)
    labels[rng.choice(n, size=40, replace=False)] = 1
    return pd.DataFrame(
        {
            "Time": times,
            "Amount": rng.lognormal(mean=3.0, sigma=1.0, size=n),
            "V1": rng.normal(size=n),
            "Class": labels,
        }
    )


def test_no_row_overlap_and_monotone_time_with_purge_gap() -> None:
    df = _make_ordered_df(3000)
    purge = 3600.0
    split = time_ordered_split(df, time_col="Time", label_col="Class", purge_gap_s=purge)

    tr_set = set(split.train_idx.tolist())
    va_set = set(split.val_idx.tolist())
    te_set = set(split.test_idx.tolist())

    assert tr_set.isdisjoint(va_set)
    assert tr_set.isdisjoint(te_set)
    assert va_set.isdisjoint(te_set)

    t_tr_max = df.loc[split.train_idx, "Time"].max()
    t_va_min = df.loc[split.val_idx, "Time"].min()
    t_va_max = df.loc[split.val_idx, "Time"].max()
    t_te_min = df.loc[split.test_idx, "Time"].min()

    assert t_va_min >= t_tr_max + purge
    assert t_te_min >= t_va_max + purge


def test_rolling_origin_folds_respect_purge_gap() -> None:
    df = _make_ordered_df(1500)
    purge = 1800.0
    times = df["Time"].to_numpy()
    folds = list(rolling_origin_folds(times, n_blocks=5, purge_gap_s=purge))
    assert len(folds) >= 4
    for tr_idx, va_idx in folds:
        assert set(tr_idx.tolist()).isdisjoint(set(va_idx.tolist()))
        assert times[va_idx].min() >= times[tr_idx].max() + purge


def test_scaler_sees_train_only() -> None:
    rng = np.random.default_rng(0)
    X_tr = rng.normal(0.0, 1.0, size=(200, 4))
    X_va_a = rng.normal(100.0, 50.0, size=(50, 4))
    X_va_b = rng.normal(-500.0, 10.0, size=(50, 4))

    scaler_a, tr_a, _, _ = fit_train_only_scaler(X_tr, X_va_a)
    scaler_b, tr_b, _, _ = fit_train_only_scaler(X_tr, X_va_b)

    np.testing.assert_allclose(scaler_a.center_, scaler_b.center_)
    np.testing.assert_allclose(scaler_a.scale_, scaler_b.scale_)
    np.testing.assert_allclose(tr_a, tr_b)


def test_split_hash_deterministic() -> None:
    df = _make_ordered_df(1000)
    s1 = time_ordered_split(df, time_col="Time", label_col="Class")
    s2 = time_ordered_split(df, time_col="Time", label_col="Class")
    assert s1.split_hash == s2.split_hash
    assert s1.split_hash == compute_split_hash(s1.train_idx, s1.val_idx, s1.test_idx)
