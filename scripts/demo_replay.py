"""Five-minute live demo script (Section 11): replays held-out real transactions across PASS/PARTIAL/FAIL."""

from __future__ import annotations

import time
import pandas as pd
import requests

API_URL = "http://127.0.0.1:8000"


def main() -> None:
    df = pd.read_parquet("artifacts/test_replay.parquet")
    band_df = df[df["in_band"]].head(3)
    if band_df.empty:
        band_df = df.head(3)

    print(f"Loaded {len(df):,} held-out real transactions ({int(df['in_band'].sum()):,} in uncertain band).")
    for state in ("PASS", "PARTIAL", "FAIL"):
        requests.post(f"{API_URL}/v1/audit/state", json={"state": state}, timeout=2.0).raise_for_status()
        row = band_df.iloc[0]
        feats = [float(row["p_c"]), float(row["classical_logit"]), 0.1, -0.2, 0.3, 0.0, 0.2, -0.1]
        sync_res = requests.post(
            f"{API_URL}/v1/score",
            json={"transaction_id": f"real-{int(row['transaction_idx'])}", "features": feats},
            timeout=2.0,
        ).json()
        job = requests.post(
            f"{API_URL}/v1/band/jobs",
            json={"transaction_id": f"real-{int(row['transaction_idx'])}", "features": feats},
            timeout=2.0,
        ).json()
        time.sleep(0.1)
        job_done = requests.get(f"{API_URL}/v1/band/jobs/{job['job_id']}", timeout=2.0).json()
        print(f"[{state}] sync_decision={sync_res['decision']} latency_ms={sync_res['latency_ms']:.2f} | async_backend={job_done['backend_used']} q_x={job_done['q_x']}")

    requests.post(f"{API_URL}/v1/audit/state", json={"state": "FAIL"}, timeout=2.0)
    print("Demo replay complete.")


if __name__ == "__main__":
    main()
