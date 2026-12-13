# Using detdiff with Ultralytics YOLO models

> **Verified** on 2026-12-13 with ultralytics 8.4.236, the official `yolo11n.pt` (release v8.4.0, sha256
> `0ebbc80d…44ee1`), onnx 1.23.2, onnxruntime 1.32.0, torch 2.11.0, CPU (macOS arm64), on 500 COCO val2017 images.
> Every command below was run as shown (local run; Ultralytics outputs are not committed). Ultralytics (AGPL-3.0) is used only as an external tool; detdiff never
> imports it. Tip: `yolo settings sync=False` turns off Ultralytics' usage analytics.

## Option A: your dataset has COCO JSON annotations (recommended)

1. Validate both models and save COCO-format predictions:
   ```bash
   yolo val model=yolo11n.pt   data=your_data.yaml save_json=True conf=0.001 batch=1 rect=False name=baseline
   yolo val model=yolo11n.onnx data=your_data.yaml save_json=True conf=0.001 batch=1 rect=False name=candidate
   ```
   Each run writes `runs/detect/<name>/predictions.json`. Keep `conf` low so AP is meaningful; detdiff applies its
   own operating threshold (`--conf`, default 0.25). **Use the same `batch`/`rect` for both** — see "Pitfall 2".
2. **Apply the id rule to every predictions file before comparing** ("Pitfall 1"): unless the run validated official
   COCO val2017/test-dev, remap each file by class name (writes `baseline_fixed.json` / `candidate_fixed.json`).
3. Compare:
   ```bash
   detdiff compare --gt instances_val.json \
     --baseline baseline_fixed.json --candidate candidate_fixed.json \
     --images path/to/val/images --report report.html --max-class-recall-drop 0.05
   ```
   For official COCO val2017 (no remap needed), pass the two `runs/detect/<name>/predictions.json` files directly.

## Pitfall 1: category ids silently differ from your COCO JSON
On a custom dataset (anything Ultralytics does not recognise as COCO itself), `predictions.json` uses
`category_id = class index + 1` (1…N, in the order of `names:` in your data YAML) and `image_id = int(file stem)`
when the stem is numeric. COCO-style annotation files often use other ids (COCO's own are 1…90 with gaps).
**Most ids still exist in both files, so nothing fails loudly — the numbers are just wrong.** In our run, unfixed ids
gave mAP 6.2% instead of 38.6%, and detdiff 0.1 only warned about 9 unknown ids. **detdiff ≥ 0.2 flags this**: on these
predictions (`batch=1 rect=False`, detdiff defaults IoU 0.5 / score 0.25) only 49% of 2,042 class-agnostic matches
carry the GT box's id, 95% would if the ids were 1-based class indices, so it warns and points here.

**Decide by rule, not by the warning.** In ultralytics 8.4.236 (`models/yolo/detect/val.py`) the validator writes
COCO's 91-style ids only when the **resolved** validation path (the `val:` entry joined with the YAML's `path:`, e.g.
`/datasets/coco/val2017.txt` for the official `coco.yaml`) contains `coco` **and** ends with `/val2017.txt` or
`/test-dev2017.txt`. For every other dataset it writes `class index + 1`. So:
- official COCO val2017/test-dev via a `*.txt` image list → ids are already COCO ids: **do not remap**;
- anything else → ids are `index + 1` → remap **every** predictions file from that run, by class **name**, using the
  class list the model was trained with (`names:` in the data YAML, which must match the checkpoint's class order)
  and the GT category names.
detdiff's misalignment warning is a safety net, not the decision rule (it needs enough overlapping detections and can
miss partial shifts).
```python
import json
import yaml  # pip install pyyaml

gt = json.load(open("instances_val.json"))
gt_id = {c["name"]: c["id"] for c in gt["categories"]}
names = yaml.safe_load(open("your_data.yaml"))["names"]  # {0: "person", 1: "bicycle", ...} or a list
names = dict(enumerate(names)) if isinstance(names, list) else names
for src, dst in [("runs/detect/baseline/predictions.json", "baseline_fixed.json"),
                 ("runs/detect/candidate/predictions.json", "candidate_fixed.json")]:
    preds = json.load(open(src))
    for p in preds:  # Ultralytics writes class index + 1 for custom datasets
        p["category_id"] = gt_id[names[p["category_id"] - 1]]
    json.dump(preds, open(dst, "w"))
```
Then compare `baseline_fixed.json` and `candidate_fixed.json`. Check: the misalignment warning is gone and detdiff's
mAP is close to what `yolo val` printed (ours, with the commands above: 38.8% vs 38.1% from Ultralytics' own evaluator, which differs slightly
from COCO's). If an exporter writes 0-based indices, use `names[p["category_id"]]`. Image ids: if your file stems are
not numeric, map `file_name` → GT image id the same way.

## Pitfall 2: ".pt and ONNX give different results" — check the preprocessing first
Validating `.pt` with defaults (batch 16, rectangular batches: `model.val` sets `rect=True`) and `.onnx` (the validator
forces exported formats to batch 1 and `rect=False`, i.e. 640×640 letterbox — ultralytics 8.4.236 source) on the same
500 images, after fixing ids:

| Comparison | mAP@50:95 | Objects lost / gained | Images changed |
|---|---|---|---|
| `.pt` default vs `.onnx` | 38.6% → 38.8% | 92 / 102 | 282 of 500 (198 with a regression) |
| `.pt` with `batch=1 rect=False` vs `.onnx` | 38.8% → 38.8% | **0 / 0** | **0 of 500** (all 2,858 operating-point detections stable without GT) |

The FP32 ONNX export changed no decision at the operating point (378 of the 2,858 detections differ only by float
rounding: ≤ 0.002 px, score < 0.0001); the differences came from letterbox/rect preprocessing. Aggregate mAP
hid this either way (+0.2 pp) — the per-object diff is what tells the two situations apart. Same story in
[ultralytics#26269](https://github.com/ultralytics/ultralytics/issues/26269). Details:
[case study](../case-studies/yolo11n-pytorch-vs-onnx.md).

## Option B: YOLO txt labels only (no COCO JSON)
Not supported yet. A YOLO txt importer (`labels/*.txt` with `class cx cy w h [conf]`) is being evaluated
(it would remove Pitfall 1 entirely). If you need it, open an issue or 👍 an existing one.

## Option C: no ground truth (export / upgrade checks)
Omit `--gt`: `detdiff compare --baseline a.json --candidate b.json`. detdiff reports detections that are stable,
disappeared, appeared or changed class, plus score shifts — behaviour differences, not accuracy. Category ids only
need to be consistent between the two files.
