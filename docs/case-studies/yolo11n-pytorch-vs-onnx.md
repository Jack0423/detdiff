# Case study: YOLO11n PyTorch vs ONNX export — "different results" that were not the export

**Question:** after exporting an Ultralytics YOLO model to ONNX, validation numbers and individual predictions
change. Did the export break something? This comes up repeatedly (e.g.
[ultralytics#26269](https://github.com/ultralytics/ultralytics/issues/26269), where a user wrote their own script to diff
`.pt` and ONNX detections).

## Setup
- Model: official `yolo11n.pt` (Ultralytics assets release v8.4.0, sha256 `0ebbc80d…44ee1`), exported with
  `yolo export model=yolo11n.pt format=onnx` (FP32). ultralytics 8.4.236, onnxruntime 1.32.0, torch 2.11.0, CPU.
- Data: the same 500 COCO val2017 images as the [torchvision case study](torchvision-mobilenet-800-vs-320.md),
  converted to YOLO labels; ground truth is the COCO annotation subset (CC BY 4.0).
- Predictions from `yolo val ... save_json=True conf=0.001`, category ids remapped to COCO ids
  ([why](../guides/ultralytics.md#pitfall-1-category-ids-silently-differ-from-your-coco-json)); detdiff 0.1.0 at IoU ≥ 0.5,
  score ≥ 0.25. detdiff's mAP equals pycocotools on these files.

## Results
| Comparison | mAP@50:95 | AP@50 | Objects lost / gained | New / removed FP | Images with any change |
|---|---:|---:|---:|---:|---:|
| `.pt` (val defaults: batch 16, rect) → `.onnx` | 38.6% → 38.8% | 53.9% → 54.2% | 92 / 102 | 222 / 218 | 282 of 500 (198 with a regression) |
| `.pt` (`batch=1 rect=False`) → `.onnx` | 38.8% → 38.8% | 54.2% → 54.2% | **0 / 0** | **0 / 0** | **0 of 500** |

Without ground truth (`detdiff compare --baseline … --candidate …`), the second pair is 2,858 operating-point
detections stable, 0 disappeared, 0 appeared, 0 changed class. 2,480 of them are bit-identical; the other 378 differ
only by float rounding (≤ 0.002 px in box coordinates, < 0.0001 in score). Below the operating threshold the two
runs differ by one detection out of ~82,600.

## What it means
- At the operating point, the FP32 ONNX export makes the same decisions as the PyTorch model on these images.
- The first row's differences — ~200 objects flipping, on 282 of 500 images — come entirely from preprocessing:
  Ultralytics validates `.pt` with rectangular batches but forces exported models to a 640×640 letterbox.
- The aggregate number hides both facts: +0.2 pp mAP looks like "the same" in row 1 although 194 objects changed,
  and it cannot tell you that row 2 changes no decision at all. The per-object diff answers both in one command.
- Practical rule: compare exports with identical preprocessing first; only then attribute differences to the export.
  For FP16/INT8 exports the same check applies, but differences are expected and are what detdiff ranks
  ([INT8 case study](yolo11n-fp32-vs-int8.md)).

## Limits
Evidence from one local run (outputs not committed; reproduce with the guide). One small model, one CPU runtime, 500 images. INT8 is covered [separately](yolo11n-fp32-vs-int8.md); TensorRT was not tested. Ultralytics' weights and exports
are not redistributed by this project (AGPL-3.0 tool used externally); reproduce with the commands in the
[Ultralytics guide](../guides/ultralytics.md).
