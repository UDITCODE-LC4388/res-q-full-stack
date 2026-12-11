"""Configuration loader and typed config helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_config(path: str | Path = "configs/default.yaml") -> dict[str, Any]:
    """Load YAML configuration file."""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_audit_thresholds(path: str | Path = "configs/audit_thresholds.yaml") -> dict[str, Any]:
    """Load Advantage Audit thresholds YAML."""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
