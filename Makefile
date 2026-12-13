PY ?= .venv/bin/python
.PHONY: check test lint type build demo
check: lint type test
lint:
	$(PY) -m ruff check src tests examples
	$(PY) -m ruff format --check src tests examples
type:
	$(PY) -m mypy
test:
	$(PY) -m pytest -q --cov --cov-fail-under=85
build:
	rm -rf dist && $(PY) -m build
demo:
	$(PY) -m detdiff demo --out out/demo
