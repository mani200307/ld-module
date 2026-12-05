.PHONY: data test setup ingest pipeline event drift-demo
PYTHON := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

data:
	python3 scripts/generate_data.py

test:
	$(PYTHON) -m pytest

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt

ingest:
	PYTHONPATH=src $(PYTHON) -m ldpipe.ingestion --mode batch

pipeline:
	PYTHONPATH=src $(PYTHON) scripts/run_pipeline.py

event:
	PYTHONPATH=src $(PYTHON) scripts/fire_sample_event.py

drift-demo:
	PYTHONPATH=src $(PYTHON) scripts/drift_demo.py
