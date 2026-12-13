# Testing

Run everything: `make check` (ruff lint + format check, mypy, pytest with coverage ≥85%).

| Suite | What it proves |
|---|---|
| `tests/test_matching.py` | Hand-computed IoU, greedy order, crowd handling, inclusive threshold, max-dets, hand-computed AP; **exact parity with pycocotools COCOeval** on 4 random datasets with crowd GT and score ties (skipped if pycocotools absent) |
| `tests/test_diff_cli.py` | GT transitions, conf vs AP, one-to-one FP pairing, FP typing, unknown categories, empty inputs, no-GT diff, strict gate boundary, invalid inputs, CLI exit codes, demo end-to-end, HTML escaping, image path confinement |

## Verified environments (actually run)
| Date | Env | Result |
|---|---|---|
| 2026-12-13 | macOS 14 (arm64), Python 3.11.4, dev venv | 55 passed, coverage 97% |
| 2026-12-13 | macOS 14 (arm64), Python 3.9.6, clean venv from built wheel | 31 passed, 4 skipped (no pycocotools); `visiondiff demo` OK |

| 2026-12-13 | macOS 14 arm64, clean venvs: Python 3.9.6 + 3.11.4 × (wheel, sdist) | install OK; README commands verbatim; exit codes demo=0, gate fail=1, pass=0, bad input=2, no-GT=0; `python -m visiondiff` OK |

## Release artifact audit (T9, 2026-12-13)
`python -m build` + `twine check`: PASSED for wheel and sdist. Wheel contains only `visiondiff/*.py` + metadata/LICENSE;
sdist adds README, pyproject, tests. grep for private paths/emails in both artifacts: 0 hits.
Known gap: README images use repo-relative paths, which PyPI cannot render → switch to absolute GitHub URLs once
the repository exists (B1).

## Performance (T7, 2026-12-13)
Synthetic COCO-val-sized data (script logic: 5,000 images 640×480, 80 classes, 35,000 GT, ~500k detections per model:
~6 true detections + 94 low-score clutter per image). MacBook (Apple M1, arm64), Python 3.11.4, single process.
| Version | Wall time | Peak RSS | Output sizes |
|---|---|---|---|
| before AP indexing fix | 46.6 s | 847 MB | HTML 26 MB, JSON 42 MB |
| after (only non-empty image/class pairs) | 30.4 s | 803 MB | same; results byte-identical in `overall` and `classes` |
Profile: remaining time is mostly 10-threshold AP rematching ×2 models and JSON parsing. Acceptable for v0.1;
revisit (e.g. reuse IoU matrices across thresholds) only if users report it.

Linux/Windows: covered by `.github/workflows/ci.yml` matrix but **not yet run** (no GitHub remote yet).
