"""Advantage Audit verdict state machine (PASS / PARTIAL / FAIL) and JSON output."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AuditVerdict:
    """Machine-readable verdict from Advantage Audit A1-A6."""

    state: str  # PASS | PARTIAL | FAIL
    audit_invalid: bool
    failing_tests: list[str]
    summary: str
    a1: dict[str, Any]
    a2: dict[str, Any]
    a3: dict[str, Any]
    a4: dict[str, Any]
    a5: dict[str, Any]
    a6: dict[str, Any]


def compute_verdict(
    a1: dict[str, Any],
    a2: dict[str, Any],
    a3: dict[str, Any],
    a4: dict[str, Any],
    a5: dict[str, Any],
    a6: dict[str, Any],
) -> AuditVerdict:
    """Evaluate A1-A6 into PASS, PARTIAL, or FAIL."""
    failing: list[str] = []
    if not a1.get("passed", False):
        failing.append("A1_concentration")
    if not a2.get("passed", False):
        failing.append("A2_geometric_difference")
    if not a3.get("passed", False):
        failing.append("A3_kernel_target_alignment")
    if not a5.get("passed", False):
        failing.append("A5_positive_control")

    audit_invalid = not a5.get("passed", False)
    a4_exclusive = a4.get("passed_exclusivity", False)
    a6_stable = a6.get("stable", True)

    if audit_invalid or len(failing) > 0:
        state = "FAIL"
        summary = (
            f"FAIL ({', '.join(failing)})"
            + (" [AUDIT INVALID: A5 failed]" if audit_invalid else "")
        )
    elif (not a4_exclusive) or (not a6_stable):
        state = "PARTIAL"
        reasons = []
        if not a4_exclusive:
            reasons.append("A4_surrogate_reproduces")
        if not a6_stable:
            reasons.append("A6_noise_unstable")
        failing.extend(reasons)
        summary = f"PARTIAL ({', '.join(reasons)}): deploying CPU surrogate q_surr(x)."
    else:
        state = "PASS"
        summary = "PASS: all Advantage Audit gates A1-A6 cleared; quantum branch licensed."

    # Strip non-serializable surrogate object from a4 copy
    a4_clean = {k: v for k, v in a4.items() if k != "surrogate_model"}
    return AuditVerdict(
        state=state,
        audit_invalid=audit_invalid,
        failing_tests=failing,
        summary=summary,
        a1=a1,
        a2=a2,
        a3=a3,
        a4=a4_clean,
        a5=a5,
        a6=a6,
    )


def save_audit_json(verdict: AuditVerdict, out_path: str | Path) -> None:
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(asdict(verdict), f, indent=2)
