PY ?= .venv/bin/python
.PHONY: check test lint type build demo
check: lint type test
lint:
	$(PY) -m ruff check src tests
	$(PY) -m ruff format --check src tests
type:
	$(PY) -m mypy
test:
	$(PY) -m pytest -q --cov --cov-fail-under=85
build:
	rm -rf dist && $(PY) -m build
demo:
	$(PY) -m visiondiff demo --out out/demo
