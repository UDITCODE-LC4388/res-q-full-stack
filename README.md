# ResQ-Fraud

**Live Deployments:**
- **Main Software Cockpit:** [res-q-full-stack-u9yy.vercel.app](https://res-q-full-stack-u9yy.vercel.app/)
- **Backend Server (with WebSockets):** [res-q-full-stack-uhb2.onrender.com](https://res-q-full-stack-uhb2.onrender.com/)

Residual-wired quantum kernel fraud detection behind an automated **Advantage Audit (`A1`–`A6`)**, with production FastAPI scoring, asynchronous band queue, classical surrogate fallback, and interactive web and hardware consoles.

## Quickstart

```bash
make setup
make test
```

Place the real public datasets in `data/raw/` (never committed to git):
- **ULB Credit Card Fraud**: `data/raw/creditcard.csv`
- **IEEE-CIS Fraud Detection**: `data/raw/train_transaction.csv` and `data/raw/train_identity.csv`

Then run the full reproducible pipeline and launch the services:
```bash
make all
make serve      # FastAPI on :8000 (Swagger at /docs, Prometheus at /metrics)
make dashboard  # Streamlit UI on :8501
```
