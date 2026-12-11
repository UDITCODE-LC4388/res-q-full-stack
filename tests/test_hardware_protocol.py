"""Tests for Hardware Interface Protocol conformance and budget-knob consistency."""

from __future__ import annotations

from resqfraud.serve.console_protocol import ConsoleSession


def test_protocol_frame_and_verdict_schema() -> None:
    sess = ConsoleSession(dataset="ieee_cis", audit_verdict="FAIL")
    sess._rows = [
        {"transaction_idx": 101, "p_c": 0.62, "in_band": True, "fused_score": 0.48, "classical_logit": 0.48, "y_true": 1},
        {"transaction_idx": 102, "p_c": 0.02, "in_band": False, "fused_score": -3.89, "classical_logit": -3.89, "y_true": 0},
    ]

    v = sess.current_verdict_msg()
    assert v["t"] == "verdict"
    assert v["verdict"] == "FAIL"
    assert v["arm"] == "F"

    f1 = sess.next_frame_msg()
    assert f1["t"] == "frame"
    assert f1["seq"] == 1
    assert f1["ds"] == "ieee"
    assert f1["band"] is True
    assert f1["q"] is None  # FAIL state forces q == None
    assert f1["label"] == "REPLAY"

    # Knob budget adjustment
    b = sess.handle_input("BUDGET_DELTA", 10)
    assert b["t"] == "budget"
    assert b["k"] == 35
    assert "recall_at_k" in b and "expected_cost_r50" in b

    # Arm cycling
    v2 = sess.handle_input("ARM_NEXT")
    assert v2["arm"] == "A"
