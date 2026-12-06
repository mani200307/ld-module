.PHONY: data test setup ingest pipeline event drift-demo app portal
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

app:
	PYTHONPATH=src:. $(PYTHON) -m streamlit run app/streamlit_app.py --server.address=127.0.0.1 --server.port=8501

portal:
	PYTHONPATH=src:. $(PYTHON) -m streamlit run portal_app.py --server.address=127.0.0.1 --server.port=8502
