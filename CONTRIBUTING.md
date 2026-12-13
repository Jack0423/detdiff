# Contributing

```bash
python -m venv .venv && .venv/bin/pip install -e . pytest pytest-cov pycocotools pyyaml ruff mypy build
make check
```

- Keep the core dependency-free. Optional integrations go behind extras.
- Every change to matching or metrics needs a small hand-checkable test, and must keep pycocotools parity green.
- The report must stay offline and render user text only via `textContent`.
- Be explicit in docs about what was actually tested.
