"""Hardware Interface Protocol (Tier 0 Virtual Console & Tier 1 ESP32 USB Serial)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd

from resqfraud.eval.metrics import expected_cost, recall_at_k_per_10k

PROTOCOL_VERSION = "1.0"
ARMS = ("A", "B", "C", "D", "E", "F")


@dataclass
class ConsoleSession:
    """Single source of truth for both Tier 0 Virtual Console and Tier 1 ESP32."""

    dataset: str = "ieee_cis"
    arm_idx: int = 5  # Default Arm F
    k_per_10k: int = 25
    seq: int = 0
    row_cursor: int = 0
    playing: bool = False
    audit_verdict: Literal["PASS", "PARTIAL", "FAIL"] = "FAIL"
    _rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def arm(self) -> str:
        return ARMS[self.arm_idx % len(ARMS)]

    def load_frozen_replay(self, parquet_path: str = "artifacts/test_replay.parquet") -> None:
        df = pd.read_parquet(parquet_path)
        # Prioritize band items interleaved with non-band items for clear demo
        band_df = df[df["in_band"]].head(100)
        non_band = df[~df["in_band"]].head(40)
        combined = pd.concat([band_df, non_band], ignore_index=True)
        self._rows = combined.to_dict(orient="records")

    def compute_budget_metrics(self) -> dict[str, float]:
        """Recompute real Recall@K and Expected Cost from frozen scores at current k_per_10k."""
        if not self._rows:
            return {"recall_at_k": 0.0, "expected_cost_r50": 0.0, "n_alerts": 0}
        y = np.array([int(r["y_true"]) for r in self._rows], dtype=int)
        scores = np.array([float(r["fused_score"]) for r in self._rows], dtype=float)
        probs = np.array([float(r["p_c"]) for r in self._rows], dtype=float)
        n_alerts = max(1, int(round(len(y) * (self.k_per_10k / 10000.0))))
        sorted_p = np.sort(probs)[::-1]
        tau = float(sorted_p[min(n_alerts - 1, len(sorted_p) - 1)])
        return {
            "recall_at_k": recall_at_k_per_10k(y, scores, float(self.k_per_10k)),
            "expected_cost_r50": expected_cost(y, probs, tau, fn_fp_ratio=50.0),
            "n_alerts": n_alerts,
        }

    def current_verdict_msg(self) -> dict[str, Any]:
        return {
            "t": "verdict",
            "ds": "ieee" if self.dataset == "ieee_cis" else "ulb",
            "arm": self.arm,
            "verdict": self.audit_verdict,
        }

    def next_frame_msg(self) -> dict[str, Any]:
        """Emit exact protocol frame: {"t":"frame","seq":int,"ds":"ulb|ieee","row":int,"pc":float,"band":bool,"q":float|null,"dec":"ALERT|PASS","k":int}."""
        self.seq += 1
        if not self._rows:
            return {
                "t": "frame",
                "seq": self.seq,
                "ds": "ieee" if self.dataset == "ieee_cis" else "ulb",
                "row": 0,
                "pc": 0.0,
                "band": False,
                "q": None,
                "dec": "PASS",
                "k": self.k_per_10k,
                "label": "REPLAY",
            }
        row = self._rows[self.row_cursor % len(self._rows)]
        self.row_cursor += 1
        pc = float(row["p_c"])
        in_band = bool(row["in_band"])
        q_val = None
        if in_band and self.arm in ("D", "E", "F") and self.audit_verdict != "FAIL":
            q_val = round(float(row["fused_score"]) - float(row["classical_logit"]), 4)
        dec = "ALERT" if pc >= (1.0 - self.k_per_10k / 100.0) or float(row["fused_score"]) >= 2.0 else "PASS"
        return {
            "t": "frame",
            "seq": self.seq,
            "ds": "ieee" if self.dataset == "ieee_cis" else "ulb",
            "row": int(row["transaction_idx"]),
            "pc": round(pc, 4),
            "band": in_band,
            "q": q_val,
            "dec": dec,
            "k": int(self.k_per_10k),
            "label": "REPLAY",
            "y_true": int(row["y_true"]),
        }

    def handle_input(self, control: str, value: Any = None) -> dict[str, Any]:
        if control == "PLAY_PAUSE":
            self.playing = not self.playing
            return {"t": "ack", "control": control, "playing": self.playing}
        if control == "STEP":
            return self.next_frame_msg()
        if control == "ARM_NEXT":
            self.arm_idx = (self.arm_idx + 1) % len(ARMS)
            return self.current_verdict_msg()
        if control == "BUDGET_DELTA":
            delta = int(value or 0)
            self.k_per_10k = max(5, min(100, self.k_per_10k + delta))
            return {"t": "budget", "k": self.k_per_10k, **self.compute_budget_metrics()}
        return {"t": "error", "code": "UNKNOWN_CONTROL", "text": f"Unknown control: {control}"}
