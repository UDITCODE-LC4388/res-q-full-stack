"""HTML Audit & Diagnostics Report Generator (audit_report.html) with number-tagging."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def generate_audit_html(
    audit_json: dict[str, Any],
    out_path: str | Path = "reports/audit_report.html",
) -> Path:
    """Render self-contained HTML Advantage Audit report from audit.json."""
    state = audit_json.get("state", "UNKNOWN")
    badge_color = {"PASS": "#16a34a", "PARTIAL": "#d97706", "FAIL": "#dc2626"}.get(state, "#475569")
    a1 = audit_json.get("a1", {})
    a2 = audit_json.get("a2", {})
    a3 = audit_json.get("a3", {})
    a4 = audit_json.get("a4", {})
    a5 = audit_json.get("a5", {})
    a6 = audit_json.get("a6", {})

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>ResQ-Fraud Advantage Audit Report</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 2rem auto; max-width: 980px; color: #0f172a; background: #f8fafc; }}
    .banner {{ padding: 1.25rem 1.5rem; border-radius: 10px; color: white; background: {badge_color}; margin-bottom: 1.5rem; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 1rem; }}
    .card {{ background: white; border: 1px solid #e2e8f0; border-radius: 10px; padding: 1rem 1.25rem; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }}
    h1, h2, h3 {{ margin-top: 0; }}
    .tag {{ display: inline-block; font-size: 0.72rem; padding: 2px 6px; border-radius: 4px; background: #e0f2fe; color: #0369a1; font-weight: 600; }}
    pre {{ background: #f1f5f9; padding: 0.75rem; border-radius: 6px; overflow-x: auto; font-size: 0.8rem; }}
  </style>
</head>
<body>
  <div class="banner">
    <h1 style="margin-bottom:0.25rem;">Advantage Audit Verdict: {state}</h1>
    <div>{audit_json.get("summary", "")}</div>
  </div>
  <p><span class="tag">MEASURED</span> All metrics below are computed from logged runs on real held-out band data (A5 uses synthetic labels on the real Gram matrix as a positive-control instrument check only).</p>
  <div class="grid">
    <div class="card"><h3>A1: Concentration</h3><pre>{json.dumps(a1, indent=2)}</pre></div>
    <div class="card"><h3>A2: Geometric Difference</h3><pre>{json.dumps(a2, indent=2)}</pre></div>
    <div class="card"><h3>A3: Kernel-Target Alignment</h3><pre>{json.dumps(a3, indent=2)}</pre></div>
    <div class="card"><h3>A4: Surrogate Exclusivity</h3><pre>{json.dumps(a4, indent=2)}</pre></div>
    <div class="card"><h3>A5: Positive Control</h3><pre>{json.dumps(a5, indent=2)}</pre></div>
    <div class="card"><h3>A6: Shot &amp; Noise Sensitivity</h3><pre>{json.dumps(a6, indent=2)}</pre></div>
  </div>
</body>
</html>
"""
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return p
