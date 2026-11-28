PYTHON ?= python3

.PHONY: test eval demo
test:
	$(PYTHON) -m unittest discover -s tests -v
eval:
	$(PYTHON) -m repeatless eval
demo:
	$(PYTHON) -m repeatless demo
