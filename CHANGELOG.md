# Changelog

## [0.1.0] — unreleased
- `visiondiff compare`: baseline vs candidate COCO results, with or without ground truth.
- COCO-compatible matching; AP@50 and mAP@50:95 matching pycocotools exactly.
- Per-object diff (gained/lost), FP diff (new/removed/persisting) with FP types, per-class and per-image ranking.
- CI gates with exit codes 0/1/2; JSON output; self-contained offline HTML report.
- `visiondiff demo` with a synthetic, CC0 dataset.
