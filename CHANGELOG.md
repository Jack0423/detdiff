# Changelog

## [0.3.1] — 2026-12-29
- `detdiff` without a command prints the full help with a pointer to `detdiff demo` (still exit code 2).
- Added Python 3.9–3.13 classifiers; CI now also tests 3.11 and 3.12.
- YOLO txt input: the error for a directory without prediction files now also names a model that detected nothing (as
  we saw with a broken INT8 export) as a possible cause. The exit code is still 2.
- README: GitHub Actions example that keeps the summary and the HTML report when a gate fails; COCO ground truth needs only
  boxes (`segmentation`, `area` and `iscrowd` were already optional).

## [0.3.0] — 2026-12-15
- **YOLO txt input**: `--gt`, `--baseline` and `--candidate` can be directories of YOLO detection txt files (labels
  `class cx cy w h`; predictions with a trailing confidence, e.g. Ultralytics `save_txt=True save_conf=True`). No COCO
  JSON conversion and no category-id remapping. Needs `--images` (JPEG/PNG; pixel sizes are read from the file headers,
  still without dependencies). `--names` takes a text file with one class name per line.
- Ambiguous txt input is an error (exit 2): missing confidences, polygons/rotated boxes, coordinates outside 0–1, files
  without a matching image, duplicate image stems, unsupported image formats. Images without a txt file, exact duplicate
  rows and a high lowest score are reported as warnings.
- COCO JSON input, its results and the JSON output format are unchanged.

## [0.2.0] — 2026-12-14
- **Category-id sanity check** (ground-truth mode): per model, detections at the operating point are matched
  one-to-one, class-agnostically, to GT boxes; if few carry the GT box's category id, or reading the ids as 0-/1-based
  class indices clearly explains the disagreement, detdiff warns (a symptom: misaligned ids or heavy class confusion)
  and, for index-like ids, suggests the remap. Found while verifying the Ultralytics guide, where misaligned ids
  silently gave mAP 6.2% instead of 38.6%.
- Terminal and Markdown "largest per-class recall drops" rank only classes with ≥ 10 GT objects (`--min-class-gt`,
  `0` removes the minimum; the five largest drops are shown either way), show GT counts, and name up to three of the dropped low-support classes plus the count of the rest. Found in the torchvision case study.
- JSON contract: new top-level `diagnostics.category_agreement` (ground-truth mode only; rates are `null` when not
  computable). All existing keys, class rows, metrics and gate results are unchanged; `warnings` may contain the new
  message. Strict parsers that reject unknown keys need updating.
- Docs: real-model case study (torchvision Faster R-CNN MobileNetV3 800 px vs 320 px, 500 COCO val2017 images),
  with a reproducible script, committed predictions and a CI test that re-checks the quoted accuracy numbers.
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
