# detdiff — product definition

**Tagline:** Git diff for computer vision models.
**User:** ML/CV engineers who retrain, fine-tune, quantize (FP16/INT8), convert (ONNX/TensorRT) or swap a detector
and must know *what got worse* before shipping — locally or in CI.
**Job to be done:** "Aggregate mAP went up/stayed flat. Show me exactly which images, objects and classes regressed,
and fail my pipeline if it is too much."

## Positioning
- Works on **prediction files**, not models → framework-agnostic, never executes model files.
- **Zero runtime dependencies** (pure Python ≥3.9) → installs in seconds (from the GitHub tag; `pip install detdiff` once on PyPI), CI-friendly.
- One **self-contained offline HTML** report + machine-readable **JSON**, plus **CI exit codes**.
- Complements FiftyOne / TIDE (see docs/MARKET_RESEARCH.md).

## MVP (v0.1.0) scope and acceptance criteria
Task: 2D object detection (axis-aligned boxes).

Inputs
- Ground truth: COCO annotation JSON (optional — see "No-GT mode").
- Baseline & candidate predictions: COCO results JSON (`[{image_id, category_id, bbox:[x,y,w,h], score}]`; `score` required).
- Invalid input → clear error message and exit code 2 (bad JSON, missing keys, negative/NaN boxes, unknown image ids).

Matching rules (documented in docs/ARCHITECTURE.md, hand-checkable tests)
- Predictions with `score < --conf` (default 0.25) are dropped (operating point).
- Per image and class: predictions sorted by score desc (stable), each greedily matched to the unmatched non-crowd GT
  with highest IoU ≥ `--iou` (default 0.5). `iscrowd=1` GT are never FN; a prediction matching only crowd is ignored.
- Unmatched prediction = FP. Unmatched GT = FN.

Diff outputs (with GT)
- Per GT object: `fixed` (FN→TP), `regressed` (TP→FN), `both_hit`, `both_miss`; IoU change for `both_hit`.
- Per FP: FPs of both models paired one-to-one per (image, class) at IoU ≥ thr (maximum matching); unpaired candidate FP = `new_fp`, unpaired baseline FP = `removed_fp`.
- FP type: `duplicate` → `class_confusion` → `localization` → `background` (rules in docs/ARCHITECTURE.md).
- Metrics overall and per class for both models + delta: precision, recall, F1 at operating point; AP50 and
  AP50:95 (COCO 101-point, all scores, independent of `--conf`).
- Per-image: lost TP, gained TP, new FP, removed FP, net = (gained TP + removed FP) − (lost TP + new FP);
  images ranked by regression severity (lost TP + new FP).
- Confidence is never used alone to claim accuracy change.

No-GT mode (`--gt` omitted)
- Labelled "behaviour differences", never "accuracy". Baseline↔candidate detections matched per class by IoU:
  `stable`, `disappeared`, `appeared`, `class_changed` (same box, different class), plus score shift statistics.

Policy / CI
- Flags: `--max-recall-drop`, `--max-precision-drop`, `--max-ap-drop`, `--max-class-recall-drop`,
  `--max-regressed-images`. Exit 0 = pass, 1 = gate failed, 2 = usage/input error.

Report
- Single HTML file, works offline, no network requests; all user text escaped; data embedded as JSON.
- Optional `--images DIR` to draw boxes over images (referenced relatively; inline embedding deferred, see D3).
- `detdiff demo` creates a synthetic, freely licensed demo dataset and report in < 1 minute.

Out of scope for v0.1: segmentation/keypoints, running models, multi-model (>2) comparison, YOLO txt import
(planned v0.2), web server.
