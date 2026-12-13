# Changelog

## [Unreleased]
- Docs: real-model case study (torchvision Faster R-CNN MobileNetV3 800 px vs 320 px, 500 COCO val2017 images),
  with a reproducible script, committed predictions and a CI test that re-checks every quoted number.
- Docs: Ultralytics guide verified end to end (id remapping, preprocessing pitfall) + YOLO11n PyTorch-vs-ONNX case study.
- Packaging: project URLs and keywords on PyPI.

## [0.1.0] — 2026-12-13
- `detdiff compare`: baseline vs candidate COCO results, with or without ground truth.
- COCO-compatible matching; AP@50 and mAP@50:95 matching pycocotools exactly.
- Per-object diff (gained/lost), FP diff (new/removed/persisting) with FP types, per-class and per-image ranking.
- Size buckets (small/medium/large, COCO area thresholds): recall and FP changes overall and per class, in JSON and HTML.
- `--markdown`: GitHub-flavoured summary for PR comments / CI job summaries (user text escaped).
- CI gates with exit codes 0/1/2; JSON output; self-contained offline HTML report.
- `detdiff demo` with a synthetic, CC0 dataset.
