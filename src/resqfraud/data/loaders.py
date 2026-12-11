"""Real dataset loaders (ULB & IEEE-CIS), SHA-256 verification, and dataset cards."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass
class DatasetBundle:
    """Loaded dataset ready for time-ordered splitting."""

    name: str
    df: pd.DataFrame
    feature_cols: list[str]
    categorical_cols: list[str]
    time_col: str
    label_col: str
    sha256: str


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_ulb(raw_dir: str | Path = "data/raw") -> DatasetBundle:
    """Load the real ULB Credit Card Fraud dataset (creditcard.csv).

    284,807 transactions over 2 days; 492 frauds (0.172%).
    """
    csv_path = Path(raw_dir) / "creditcard.csv"
    if not csv_path.exists():
        raise FileNotFoundError(
            f"ULB dataset not found at {csv_path}. "
            "Place creditcard.csv in data/raw/ or download via Kaggle."
        )
    df = pd.read_csv(csv_path)
    # Engineer cyclical hour and log-amount without touching future rows
    df["LogAmount"] = np.log1p(df["Amount"].clip(lower=0.0))
    df["Hour"] = (df["Time"] / 3600.0) % 24.0
    feature_cols = [c for c in df.columns if c not in ("Class", "Time")]
    return DatasetBundle(
        name="ulb",
        df=df,
        feature_cols=feature_cols,
        categorical_cols=[],
        time_col="Time",
        label_col="Class",
        sha256=sha256_file(csv_path),
    )


def load_ieee_cis(raw_dir: str | Path = "data/raw") -> DatasetBundle:
    """Load the real IEEE-CIS Fraud Detection dataset (train_transaction + train_identity).

    590,540 transactions (~3.5% fraud) with explicit categorical encoding.
    """
    raw_path = Path(raw_dir)
    tx_path = raw_path / "train_transaction.csv"
    id_path = raw_path / "train_identity.csv"
    if not tx_path.exists():
        raise FileNotFoundError(
            f"IEEE-CIS train_transaction.csv not found at {tx_path}. "
            "Join the Kaggle IEEE-CIS competition and place files in data/raw/."
        )
    tx = pd.read_csv(tx_path, low_memory=False)
    if id_path.exists():
        ident = pd.read_csv(id_path, low_memory=False)
        df = tx.merge(ident, on="TransactionID", how="left")
    else:
        df = tx

    # Explicit categorical columns (handles pandas 2.x object and pandas 3.x StringDtype)
    cat_cols = [
        c for c in df.columns
        if c not in ("isFraud", "TransactionID", "TransactionDT")
        and not pd.api.types.is_numeric_dtype(df[c])
    ]
    for c in cat_cols:
        df[c] = df[c].astype("category").cat.codes.astype(np.float32)

    # Fill numeric NaNs with -999 sentinel (tree-friendly, no global mean leakage)
    num_cols = [c for c in df.columns if c not in ("isFraud", "TransactionID", "TransactionDT")]
    df[num_cols] = df[num_cols].fillna(-999.0).astype(np.float32)

    digest = sha256_file(tx_path)
    return DatasetBundle(
        name="ieee_cis",
        df=df,
        feature_cols=num_cols,
        categorical_cols=cat_cols,
        time_col="TransactionDT",
        label_col="isFraud",
        sha256=digest,
    )


def write_dataset_card(bundle: DatasetBundle, split_info: dict, out_path: str | Path) -> None:
    """Write machine-readable dataset card with provenance, hashes, and fraud counts."""
    card = {
        "dataset": bundle.name,
        "provenance": "organic_public_data",
        "sha256": bundle.sha256,
        "n_rows": len(bundle.df),
        "n_features": len(bundle.feature_cols),
        "n_categorical": len(bundle.categorical_cols),
        "n_frauds_total": int(bundle.df[bundle.label_col].sum()),
        "fraud_rate": float(bundle.df[bundle.label_col].mean()),
        "split": split_info,
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(card, f, indent=2)
