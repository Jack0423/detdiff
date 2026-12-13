# Using VisionDiff with Ultralytics YOLO models

> **Status: untested here.** VisionDiff's CI does not install Ultralytics (it is AGPL-3.0 and pulls in PyTorch), so
> the Ultralytics commands below come from its documentation and issue tracker, not from our test runs.
> VisionDiff itself only reads the JSON files and never imports Ultralytics.
> Corrections welcome via issues.

## Option A: your dataset already has COCO JSON annotations (recommended today)

1. Run validation with both models and ask Ultralytics to save COCO-format predictions:
   ```bash
   yolo val model=baseline.pt data=your_data.yaml save_json=True conf=0.001 name=baseline
   yolo val model=candidate.onnx data=your_data.yaml save_json=True conf=0.001 name=candidate
   ```
   Each run writes a `predictions.json` (COCO results format) in its run directory. A low `conf` keeps enough
   detections for AP to be meaningful; VisionDiff applies its own operating threshold (`--conf`, default 0.25).
2. Compare:
   ```bash
   visiondiff compare --gt instances_val.json \
     --baseline runs/detect/baseline/predictions.json \
     --candidate runs/detect/candidate/predictions.json \
     --images path/to/val/images --report report.html --max-class-recall-drop 0.05
   ```

**Check the ids first.** VisionDiff requires every `image_id` and `category_id` in the predictions to match the
ground-truth file. How Ultralytics derives these ids depends on the dataset and version (for COCO it maps its
80 class indices to COCO's 91 category ids; for custom datasets image ids are typically derived from file names).
If VisionDiff reports `image_id ... is not in the ground truth`, the ids don't line up — remap them with a few
lines of Python before comparing.

## Option B: YOLO txt labels only (no COCO JSON)

Not supported in v0.1. A YOLO txt importer (`labels/*.txt` with `class cx cy w h [conf]`) is the top item for
v0.2. If you need it, open an issue (or 👍 an existing one) so we know it matters to you.

## Option C: no ground truth (export / upgrade checks)

To see what an ONNX/TensorRT export or a library upgrade changed, export predictions from both and omit `--gt`.
VisionDiff then reports detections that are stable, disappeared, appeared or changed class, plus score shifts —
behaviour differences, not accuracy.
