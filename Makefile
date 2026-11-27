PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: test eval demo
test:
	$(PYTHON) -m unittest discover -s tests -v
eval:
	$(PYTHON) -m repeatless eval
demo:
	$(PYTHON) -m repeatless demo

.PHONY: serve
serve:
	$(PYTHON) -m uvicorn repeatless.api:create_app --factory --host 127.0.0.1 --port 8000
