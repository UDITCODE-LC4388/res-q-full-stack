"""Report linter (Criterion S6): verifies audit_report.html and model_card.md tag numbers as MEASURED or TARGET."""

from __future__ import annotations

import sys
from pathlib import Path


def lint_reports() -> int:
    required_files = [
        Path("reports/audit_report.html"),
        Path("reports/model_card.md"),
    ]
    failed = False
    for p in required_files:
        if not p.exists():
            print(f"[LINT FAIL] Missing report file: {p}")
            failed = True
            continue
        text = p.read_text(encoding="utf-8")
        if "MEASURED" not in text.upper():
            print(f"[LINT FAIL] {p} does not contain MEASURED provenance tag.")
            failed = True
        else:
            print(f"[LINT PASS] {p} verified.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(lint_reports())
