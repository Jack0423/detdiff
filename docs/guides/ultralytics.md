# Using detdiff with Ultralytics YOLO models

> **Verified** on 2026-12-13 with ultralytics 8.4.236, the official `yolo11n.pt` (release v8.4.0, sha256
> `0ebbc80d…44ee1`), onnx 1.23.2, onnxruntime 1.32.0, torch 2.11.0, CPU (macOS arm64), on 500 COCO val2017 images.
> Every command below was run as shown (local run; Ultralytics outputs are not committed). Ultralytics (AGPL-3.0) is used only as an external tool; detdiff never
> imports it. Tip: `yolo settings sync=False` turns off Ultralytics' usage analytics.
>
> **Review status (2026-12-14):** the remapping recipe was reviewed in 6 Codex rounds and its snippet is executed
> verbatim in CI (`tests/test_guides.py`). Two later guards — duplicate GT category names and colliding image keys —
> stop with an error instead of producing wrong ids; their independent review is still pending.

**Which option?** Trained on a normal YOLO dataset (`images/` + `labels/*.txt`): use **Option B**, it needs no id
fix-up. Ground truth only exists as COCO JSON: Option A. No ground truth: Option C.

## Option A: your dataset has COCO JSON annotations

1. Validate both models and save COCO-format predictions:
   ```bash
   yolo val model=yolo11n.pt   data=your_data.yaml save_json=True conf=0.001 batch=1 rect=False name=baseline
   yolo val model=yolo11n.onnx data=your_data.yaml save_json=True conf=0.001 batch=1 rect=False name=candidate
   ```
   Each run writes `runs/detect/<name>/predictions.json`. Keep `conf` low so AP is meaningful; detdiff applies its
   own operating threshold (`--conf`, default 0.25). **Use the same `batch`/`rect` for both** — see "Pitfall 2".
   By default Ultralytics does not overwrite a run: if `runs/detect/candidate` already exists, a re-run goes to a
   new, numbered directory and the old `predictions.json` stays where the next steps read it. Start from an empty `runs/detect` (or use
   the "Results saved to" directory each run prints) so you never compare stale predictions.
2. **Run the id fix-up on every predictions file before comparing** ("Pitfall 1"; writes `baseline_fixed.json` /
   `candidate_fixed.json`): image ids are mapped by file name and category ids by class name. Only the decoding
   differs: official COCO ids if the run's **resolved** validation path contains `coco` and ends with
   `/val2017.txt` or `/test-dev2017.txt`, `class index + 1` otherwise.
3. Compare:
   ```bash
   detdiff compare --gt instances_val.json \
     --baseline baseline_fixed.json --candidate candidate_fixed.json \
     --images path/to/val/images --report report.html --max-class-recall-drop 0.05
   ```

## Pitfall 1: category ids silently differ from your COCO JSON
On a custom dataset (anything Ultralytics does not recognise as COCO itself), `predictions.json` uses
`category_id = class index + 1` (1…N, in the order of `names:` in your data YAML) and `image_id = int(file stem)`
when the stem is numeric. COCO-style annotation files often use other ids (COCO's own are 1…90 with gaps).
**Most ids still exist in both files, so nothing fails loudly — the numbers are just wrong.** In our run, unfixed ids
gave mAP 6.2% instead of 38.6%, and detdiff 0.1 only warned about 9 unknown ids. **detdiff ≥ 0.2 flags this**: on these
predictions (`batch=1 rect=False`, detdiff defaults IoU 0.5 / score 0.25) only 49% of 2,042 class-agnostic matches
carry the GT box's id, 95% would if the ids were 1-based class indices, so it warns and points here.

**Decide category ids by rule, not by the warning.** In ultralytics 8.4.236 (`models/yolo/detect/val.py`) the validator writes
COCO's 91-style ids only when the **resolved** validation path (the `val:` entry joined with the YAML's `path:`, e.g.
`/datasets/coco/val2017.txt` for the official `coco.yaml`) contains `coco` **and** ends with `/val2017.txt` or
`/test-dev2017.txt`. For every other dataset it writes `class index + 1`. So:
- resolved path contains `coco` and ends with `/val2017.txt` or `/test-dev2017.txt` → ids are COCO's official
  91-style ids (set `COCO_IDS = True` below): the snippet converts them back to class names, so they also stay right
  if your GT file numbers its categories differently. The same COCO images validated from any other path (e.g. an
  `images/val2017` directory) do **not** qualify;
- anything else → ids are `index + 1` → remap **every** predictions file from that run, by class **name**, using the
  class list the model was trained with (`names:` in the data YAML, which must match the checkpoint's class order)
  and the GT category names.
detdiff's misalignment warning is a safety net, not the decision rule (it needs enough overlapping detections and can
miss partial shifts).

**Image ids: always map them by file name.** Ultralytics writes `image_id = int(file stem)` for numeric stems and the
stem string otherwise; it never reads your COCO JSON. Numeric stems that differ from the GT image ids (e.g. ids
`1, 2, …` for files `000123.jpg, …`) still look valid, and a swap is silent: in a two-image test, swapped ids took
mAP from 100% to 0% without a warning. The snippet below maps every image through its GT `file_name`, which is a
no-op when stems already equal the ids (official COCO).
```python
import json
from pathlib import Path

import yaml  # pip install pyyaml

COCO_IDS = False  # True only if the resolved val path contains "coco" and ends with /val2017.txt or /test-dev2017.txt
# Ultralytics' coco80_to_coco91_class(): official COCO id of each of the 80 class indices
COCO91 = [*range(1, 12), *range(13, 26), 27, 28, *range(31, 45), *range(46, 66), 67, 70, *range(72, 83), *range(84, 91)]

gt = json.load(open("instances_val.json"))
gt_cat = {c["name"]: c["id"] for c in gt["categories"]}
if len(gt_cat) != len(gt["categories"]):
    raise ValueError("duplicate GT category names: map ids by an explicit table instead")
gt_img = {}
for im in gt["images"]:  # Ultralytics' image_id: int(stem) if the stem is numeric, else the stem itself
    stem = Path(im["file_name"]).stem
    key = int(stem) if stem.isnumeric() else stem
    if key in gt_img:
        raise ValueError(f"two GT images share the key {key!r}")
    gt_img[key] = im["id"]
names = yaml.safe_load(open("your_data.yaml"))["names"]  # {0: "person", 1: "bicycle", ...} or a list
names = dict(enumerate(names)) if isinstance(names, list) else {int(k): str(v) for k, v in names.items()}
for src, dst in [("runs/detect/baseline/predictions.json", "baseline_fixed.json"),
                 ("runs/detect/candidate/predictions.json", "candidate_fixed.json")]:
    preds = json.load(open(src))
    for p in preds:
        p["image_id"] = gt_img[p["image_id"]]  # KeyError: an image not in the GT file
        # class index -> name -> GT id; Ultralytics writes class index + 1 for every non-COCO dataset
        index = COCO91.index(p["category_id"]) if COCO_IDS else p["category_id"] - 1
        p["category_id"] = gt_cat[names[index]]  # KeyError: a class name missing from the GT file
    json.dump(preds, open(dst, "w"))
```
Then compare `baseline_fixed.json` and `candidate_fixed.json`. Check: the misalignment warning is gone and detdiff's
mAP is close to what `yolo val` printed (ours, with the commands above: 38.8% vs 38.1% from Ultralytics' own evaluator, which differs slightly
from COCO's). If an exporter writes 0-based indices, use `names[p["category_id"]]`.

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

## Option B: YOLO txt labels (detdiff ≥ 0.3)
Compares the `labels/*.txt` you trained with against the txt predictions Ultralytics writes. Category ids are the class
indices on both sides, so Pitfall 1 does not apply. Pitfall 2 still does.
```bash
yolo val model=yolo11n.pt   data=your_data.yaml save_txt=True save_conf=True conf=0.001 batch=1 rect=False name=baseline
yolo val model=yolo11n.onnx data=your_data.yaml save_txt=True save_conf=True conf=0.001 batch=1 rect=False name=candidate
detdiff compare --gt dataset/labels/val --images dataset/images/val --names names.txt \
  --baseline runs/detect/baseline/labels --candidate runs/detect/candidate/labels --report report.html
```
- Layout: `labels/val` must mirror `images/val` (`x/a.jpg` ↔ `x/a.txt`), and file stems must be unique across the whole
  image directory, because Ultralytics writes predictions into one flat directory. JPEG and PNG images only.
- `names.txt` is optional: one class name per line, in the order of `names:` in your data YAML.
- **Export into a new directory.** Ultralytics *appends* to existing txt files, so a repeated run into the same directory
  mixes both runs. detdiff warns about exact duplicate rows but cannot detect a mix of two different models. Use the
  directory each run prints as "Results saved to"; a global `runs_dir` setting can move it.
- Use the same low `conf` for both. Both models must have the same class order as the labels.
- Detection models only: `save_txt` of segment, pose and OBB models has other columns and is rejected.
- Ultralytics writes no txt for an image without detections; detdiff reports how many are missing. If no prediction file
  matches any image, detdiff stops with exit code 2.

Verified on 2026-12-15 (ultralytics 8.4.236, yolo11n, CPU, the same 500 COCO images with box-only YOLO labels, 3,778
objects). For `.pt` with default batching vs `.onnx`, the txt route and the `save_json` route (ids remapped, same
box-only ground truth) gave the same status for every object (93 lost, 102 gained) and the same false-positive
counts. AP differed by less than 0.001 percentage points, because `save_txt` rounds to 6 digits. With
`batch=1 rect=False` on both sides, the diff is 0 lost / 0 gained, as in Pitfall 2. The totals differ slightly from that
table because YOLO txt has no crowd regions.

## Option C: no ground truth (export / upgrade checks)
Omit `--gt`: `detdiff compare --baseline a.json --candidate b.json`. detdiff reports detections that are stable,
disappeared, appeared or changed class, plus score shifts — behaviour differences, not accuracy. Category ids only
need to be consistent between the two files. Image ids must be unique, too: Ultralytics turns numeric file stems
into integers, so `001.jpg` and `1.jpg` both become `image_id` 1 and their detections get compared as one image.
Rename such files (or map ids by full file name) before validating.
