# VisionDiff

**Git diff for computer vision models.** Compare two versions of an object detector on the same images and see
exactly which **images, objects and classes got worse** — then fail CI when it is too much.

[![CI](https://github.com/Jack0423/visiondiff/actions/workflows/ci.yml/badge.svg)](https://github.com/Jack0423/visiondiff/actions/workflows/ci.yml)
**[Live demo report](https://jack0423.github.io/visiondiff/)** (synthetic data, opens in your browser)

![VisionDiff report: mAP improved while one class regressed](https://raw.githubusercontent.com/Jack0423/visiondiff/main/docs/assets/report-summary.jpg)

Retraining, fine-tuning, INT8/FP16 quantization, ONNX/TensorRT export or a new architecture can raise mAP while
quietly breaking one class or small objects. A single aggregate number will not show you that. VisionDiff will:

```text
metric        baseline  candidate   Δ (pp)
recall           90.1%      82.3%     -7.8
mAP@50:95        65.5%      67.9%     +2.4      ← looks like an upgrade…
AP@50            86.8%      78.4%     -8.4

largest per-class recall drops:
  diamond                        -21.8 pp  (lost 16, gained 4)   ← …but this class broke
regression gates:
  [FAIL] max_class_recall_drop: 0.218182 (diamond) (limit 0.05)
```
<sub>Output of the built-in demo (`visiondiff demo`). The demo data and both "models" are synthetic, generated
from a fixed seed to illustrate a quantization-style regression; no real model is involved.</sub>

Every regressed image is one click away, with baseline and candidate side by side:

![Per-image diff: lost objects and new false positives highlighted](https://raw.githubusercontent.com/Jack0423/visiondiff/main/docs/assets/report-images.jpg)

<sub>Screenshots of the real report produced by `visiondiff demo` (synthetic data).</sub>

## Why VisionDiff

- **Diff, not just metrics.** Every ground-truth object is classified as *gained* (FN→TP), *lost* (TP→FN), *both hit*
  or *both missed*; every false positive as *new*, *removed* or *persisting*, and typed (duplicate, class confusion,
  localization, background). Images are ranked by how much they regressed.
- **Where it broke.** Recall and FP changes are split by COCO object size (small < 32², medium < 96², large),
  overall and per class — e.g. "INT8 lost 20 small objects, none large".
- **CI-ready.** Thresholds such as `--max-class-recall-drop 0.05` return exit code `1` when crossed.
- **One file to share.** A self-contained, offline HTML report (no CDN, no server) plus a JSON file for scripts.
- **Zero dependencies, any framework.** Pure Python ≥ 3.9. Works on prediction files, so it never loads or runs
  model weights — PyTorch, ONNX Runtime, TensorRT, TFLite, Ultralytics or anything else that can write COCO JSON.
- **Trustworthy numbers.** AP@50 and mAP@50:95 match `pycocotools` COCOeval exactly in the test suite
  (random data with crowd regions and score ties).

## Quick start (under a minute)

```bash
pip install "visiondiff @ git+https://github.com/Jack0423/visiondiff@v0.1.0"   # PyPI release coming soon
visiondiff demo                 # writes ./visiondiff_demo/report.html
```

Compare your own models:

```bash
visiondiff compare \
  --gt annotations.json \
  --baseline preds_fp32.json \
  --candidate preds_int8.json \
  --images path/to/images \
  --report report.html --json result.json --markdown summary.md \
  --max-recall-drop 0.01 --max-class-recall-drop 0.05
```

`--markdown` writes a short GitHub-flavoured summary (metrics, size buckets, worst classes, most regressed
images, gates) for a PR comment or `$GITHUB_STEP_SUMMARY`; class and file names are escaped.

| Exit code | Meaning |
|---|---|
| 0 | ran successfully, all gates passed (or none configured) |
| 1 | a regression gate failed |
| 2 | usage or input error (bad JSON, unknown image id, gate that needs ground truth, …) |

### Input format

- `--gt`: standard [COCO detection annotations](https://cocodataset.org/#format-data) (`images`, `annotations`, `categories`).
- `--baseline` / `--candidate`: standard COCO **results** files, the format `pycocotools` `loadRes` accepts:
  `[{"image_id": 1, "category_id": 3, "bbox": [x, y, width, height], "score": 0.91}, ...]`.
  Image and category ids must match the ground truth.
- Export your predictions with a **low score floor** (e.g. 0.001) so AP is meaningful; the operating point for
  precision / recall / F1 and the diff is set separately with `--conf` (default 0.25).

Using Ultralytics YOLO? See [docs/guides/ultralytics.md](docs/guides/ultralytics.md) for `save_json` usage and id-matching tips.

### No ground truth?

Omit `--gt` and VisionDiff reports **behaviour differences** only — detections that are stable, disappeared,
appeared or changed class, plus score shifts. It never calls these accuracy changes.

## How matching works

COCO-style and deterministic, per image and class: detections sorted by score (stable), at most `--max-dets`
(100) kept, each matched greedily to the unmatched ground truth with the highest IoU ≥ `--iou` (0.5). Crowd
regions (`iscrowd=1`) are never counted as misses, and detections inside them are ignored. False positives of
the two models are paired one-to-one by IoU to decide which are new. Full rules:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## How it compares

| | VisionDiff | FiftyOne | TIDE | pycocotools |
|---|---|---|---|---|
| Two-model, per-object diff | ✅ | via community plugin | ❌ | ❌ |
| CI exit codes / thresholds | ✅ | ❌ (scriptable) | ❌ | ❌ |
| Shareable single-file report | ✅ | ❌ (app) | plots | ❌ |
| Install footprint | 0 deps | large | small | small |
| Interactive dataset exploration | basic | ✅ excellent | ❌ | ❌ |

VisionDiff is deliberately narrow. If you need to curate datasets or explore embeddings, use FiftyOne; use
VisionDiff to answer "what did this model change break?" in seconds and in CI.

## Limitations (v0.1)

- 2D axis-aligned boxes only (no masks, keypoints, rotated boxes).
- COCO JSON input only; YOLO txt and other importers are planned.
- No-GT mode lists only images where at least one model produced a detection.
- FP typing follows TIDE-like heuristics; it describes overlap, not the cause of an error.
- Size buckets are operating-point counts (recall, FPs), not COCO AP_S/M/L. GT objects use the annotation's `area`
  field (box area when absent), detections their box area; buckets are half-open so each object counts once.

## How this project is built

VisionDiff is developed and maintained with heavy AI assistance (Claude Code as primary developer, OpenAI Codex as
independent reviewer), under human ownership. Every change runs the full test suite and CI on Linux, macOS and
Windows; metric code is checked against pycocotools. Review notes are public in [docs/REVIEWS.md](docs/REVIEWS.md).
Bug reports from real use are the most valuable contribution.

## Contributing

Issues and PRs are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Security reports: [SECURITY.md](SECURITY.md).
License: [MIT](LICENSE).
