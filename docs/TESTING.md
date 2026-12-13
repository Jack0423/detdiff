# Testing

Run everything: `make check` (ruff lint + format check, mypy, pytest with coverage ≥85%).

| Suite | What it proves |
|---|---|
| `tests/test_matching.py` | Hand-computed IoU, greedy order, crowd handling, inclusive threshold, max-dets, hand-computed AP; **exact parity with pycocotools COCOeval** on 4 random datasets with crowd GT and score ties (skipped if pycocotools absent) |
| `tests/test_diff_cli.py` | GT transitions, conf vs AP, one-to-one FP pairing, FP typing, unknown categories, empty inputs, no-GT diff, strict gate boundary, invalid inputs, CLI exit codes, demo end-to-end, HTML escaping, image path confinement |

## Verified environments (actually run)
| Date | Env | Result |
|---|---|---|
| 2026-12-13 | macOS 14 (arm64), Python 3.11.4, dev venv | 35 passed, coverage 97% |
| 2026-12-13 | macOS 14 (arm64), Python 3.9.6, clean venv from built wheel | 31 passed, 4 skipped (no pycocotools); `visiondiff demo` OK |

Linux/Windows: covered by `.github/workflows/ci.yml` matrix but **not yet run** (no GitHub remote yet).
