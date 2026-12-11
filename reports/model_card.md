# ResQ-Fraud Validator-Facing Model Card

**Version**: 0.1.0  
**Scope**: Real-data fraud detection prototype combining a calibrated classical front (PyTorch Autoencoder + GBDT + Isotonic Calibration) with an audit-gated, residual-wired projected quantum kernel branch on the uncertain band.

## 1. Intended Use & Scope
- **Primary Use**: Second-opinion risk scoring on transactions falling inside the classical model's uncertain band ($\tau_{\text{lo}} \le p_c \le \tau_{\text{hi}}$), plus automated Advantage Audit validation (`A1`–`A6`) on every retrain.
- **Out-of-Scope**: Real-time authorisation never blocks on the quantum branch; `QPU` is never in the synchronous live path.

## 2. Datasets & Provenance (Measured)
- **ULB Credit Card Fraud** (`organic_public_data`): `284,807` transactions, `492` frauds (`0.172%`), time-ordered `70/15/15` split with `3600s` purge gap (`384 / 64 / 22` frauds).
- **IEEE-CIS Fraud Detection** (`organic_public_data`): `590,540` transactions, `20,663` frauds (`3.50%`), `431` features (`31` explicit categoricals), time-ordered `70/15/15` split with `3600s` purge gap (`14,538 / 3,047 / 3,069` frauds).
- **Zero Synthetic Transactions**: No simulated or generated transactions enter any reported metric or live replay queue.

## 3. Model-Risk Governance Mapping
| Governance Expectation | Implemented Control |
|---|---|
| **Independent Validation** | Automated Advantage Audit `A1`–`A6` ([verdict.py](file:///Users/uditsinghi/RES-Q/src/resqfraud/audit/verdict.py)), including `A5` positive control, executed on every retrain. |
| **Explainability** | Per-transaction SHAP attributions ([gbdt.py](file:///Users/uditsinghi/RES-Q/src/resqfraud/classical/gbdt.py)), residual interaction topology (`edges.json` via SHAP + Friedman $H^2$), and diagnostics `D1`–`D8`. |
| **Human Oversight** | Streamlit review queue comparing fused vs classical ranking, live audit-state banner, and analyst override. |
| **Fallbacks** | `PASS` (quantum $q$), `PARTIAL` (CPU RFF surrogate $q_{\text{surr}}$), `FAIL` ($q = 0$, classical-only). |

## 4. Measured Audit Outcomes
- **ULB**: `A5` Positive Control **PASSED** (`0.9439` vs `0.6507`, margin `+0.2931`); Audit Verdict: `FAIL` (`A1`, `A2`, `A3`) — honest null on PCA-whitened features; `A4` surrogate `spearman = 0.9445`.
- **IEEE-CIS**: `A5` Positive Control **PASSED** (`0.9209` vs `0.8326`, margin `+0.0883`); Audit Verdict: `FAIL` (`A1`, `A2`, `A3`); `A4` surrogate `prauc_quantum = 0.7702` vs `prauc_surrogate = 0.7625` (`spearman = 0.9316`).
