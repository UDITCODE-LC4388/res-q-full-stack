.PHONY: setup test lint train audit eval report serve dashboard all clean

PYTHON := .venv/bin/python
PYTEST := .venv/bin/pytest
CLI := .venv/bin/resqfraud

setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -e ".[dev]"

test:
	$(PYTEST) -v

lint:
	.venv/bin/ruff check src tests app

train:
	$(CLI) train --config configs/default.yaml

audit:
	$(CLI) audit --config configs/default.yaml

eval:
	$(CLI) eval --config configs/default.yaml --arms A-F --seeds 10

report:
	$(CLI) report --config configs/default.yaml

serve:
	.venv/bin/uvicorn resqfraud.serve.api:app --host 0.0.0.0 --port 8000

dashboard:
	.venv/bin/streamlit run app/dashboard.py

all: test train audit eval report

clean:
	rm -rf runs/* artifacts/* reports/*.html reports/*.parquet .pytest_cache
