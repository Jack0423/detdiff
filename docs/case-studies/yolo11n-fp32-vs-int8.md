# Case study: YOLO11n FP32 vs INT8 — what quantization changed, object by object

**Question:** an INT8 export costs about one point of mAP. Which objects did it lose, and is the loss where people usually
expect it (small objects)? And what does a *broken* INT8 export look like?

## Setup
- Model: official `yolo11n.pt` (Ultralytics assets release v8.4.0, sha256 `0ebbc80d…44ee1`), exported to FP32 ONNX with
  ultralytics 8.4.236, then quantized with ONNX Runtime 1.32.0 `quantize_static`: QDQ, unsigned 8-bit activations,
  signed 8-bit per-channel weights, MinMax calibration on 200 COCO val2017 images that are **not** evaluation images.
- Two INT8 variants: `int8_all` quantizes every operator ONNX Runtime supports. `int8_head` uses the same settings but keeps the
  box/score decoding after the last convolutions (24 nodes) in float.
- Data: the 500 COCO val2017 images of the [torchvision case study](torchvision-mobilenet-800-vs-320.md) with box-only labels
  (3,778 objects, crowd regions dropped; annotations © COCO Consortium, CC BY 4.0).
- All models were *evaluated* in the same runtime with the same preprocessing (`batch=1 rect=False`, 640×640 letterbox), so
  preprocessing cannot explain a difference ([why that matters](yolo11n-pytorch-vs-onnx.md)). The calibration images went
  through a close approximation of it (Pillow instead of OpenCV resizing).
- detdiff 0.3.0, YOLO txt input, IoU ≥ 0.5, score ≥ 0.25; mAP uses all saved detections (score ≥ 0.001). Intervals are 95%
  percentile intervals of a paired bootstrap over images (200 resamples for mAP, 2,000 for recall, fixed seeds).

## Result 1: quantizing the whole graph returns nothing
`int8_all` produced **zero detections on all 500 images**, without any error from the quantizer or the runtime. The last node of the export
concatenates box coordinates (roughly 0–640) and class scores (0–1) into one tensor, and one tensor gets one INT8 scale: here
one step is 2.60, so every score rounds to 0. Keeping the decoding in float fixes it at almost no cost in size.
The same symptom is reported publicly: in [ultralytics#21628](https://github.com/ultralytics/ultralytics/issues/21628) a fully
quantized TFLite model detects nothing and its output scale is 2.65, which is consistent with this cause (we did not test that model).
If your INT8 model finds nothing, check the output scale first.
detdiff stops with exit code 2 on such a run (no prediction file matches an image) instead of reporting numbers.

## Result 2: the working INT8 model
| | FP32 | INT8 (`int8_head`) | Change |
|---|---:|---:|---|
| mAP@50:95 | 38.1% | 36.9% | −1.3 pp (−1.8 to −0.5) |
| Recall | 52.1% | 51.5% | −0.7 pp (−1.4 to 0.0) |
| Precision | 68.9% | 67.6% | −1.3 pp |
| Model file | 10.7 MB | 3.3 MB | |

Behind the 0.7 points of recall: **100 objects lost and 75 gained**, 261 new and 216 removed false positives; 205 of 500 images
have at least one regression (a lost object or a new false positive); 81 of them lost an object.

| Box area | Objects | Lost / gained | Recall change (score ≥ 0.25) |
|---|---:|---:|---|
| small (< 32²) | 1,161 | 8 / 24 | **+1.4 pp** (+0.4 to +2.4) |
| medium | 1,427 | 54 / 31 | −1.6 pp (−3.0 to −0.3) |
| large (≥ 96²) | 1,190 | 38 / 20 | −1.5 pp (−2.8 to −0.3) |

In this run the net recall of small objects **rose**; medium and large ones account for the loss. That is not a free gain: 8 small
objects were still lost, and false positives of small size went from 174 to 205. The medium result also depends on the
threshold: at score ≥ 0.5 medium recall rises (28 lost, 37 gained). We do not know why, and this is no general rule about INT8.
It is the reason to measure your own model instead of assuming. (Sizes here are box areas, because YOLO labels have no segment
area; COCO's official size classes use the segment area.)

Classes: among those with at least 10 objects, the largest recall drops are refrigerator, horse, couch, remote and bed, but each is 1–3 lost objects out of 10–29. That is
too few to call any class broken; they are images to look at, not a conclusion.

## Result 3: INT8 scores come in steps, so the threshold matters more
At score ≥ 0.25 the FP32 model's 2,858 detections have 2,853 different saved scores. The INT8 model's 2,878 detections have only
**54**, and 196 of them are exactly 0.5. Moving the threshold across one of these values adds or removes a whole block of
detections at once. The picture also depends on the threshold:

| Score threshold | Recall change | Precision change | Lost / gained |
|---|---:|---:|---:|
| 0.10 | −0.6 pp | −1.5 pp | 93 / 70 |
| 0.25 | −0.7 pp | −1.3 pp | 100 / 75 |
| 0.50 | +0.2 pp | −2.0 pp | 82 / 90 |

Practical rule: choose the operating threshold again after quantization, and test just above and below frequent score values.
On such a value, `>` and `>=` give different results (detdiff keeps scores ≥ the threshold).

## Reproduce
From a checkout of this repository, in a separate Python 3.11 virtual environment (onnxruntime 1.32.0 needs Python ≥ 3.11).
Ultralytics ([AGPL-3.0 or enterprise license](https://www.ultralytics.com/license)) is used only as an external tool; detdiff
never imports it. A `.pt` file can execute code when it is loaded, so download the official checkpoint and check its hash first. `mkdir` stops the
chain if `work` already exists, so nothing of yours is overwritten; use another name in that case:
```bash
pip install -r examples/yolo_int8/requirements.txt
mkdir work && curl -fL -o work/yolo11n.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo11n.pt &&
  echo "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1  work/yolo11n.pt" | shasum -a 256 -c
```
Continue only if it prints `work/yolo11n.pt: OK`. The next step downloads 700 COCO images over HTTPS, checks each against a committed SHA-256, and
writes the labels and both INT8 models. It also prints the output scale of Result 1.
```bash
yolo export model=work/yolo11n.pt format=onnx
python examples/yolo_int8/prepare.py --model work/yolo11n.onnx --out work

yolo val model=work/yolo11n.onnx   data=work/dataset/data.yaml save_txt=True save_conf=True conf=0.001 batch=1 rect=False device=cpu name=fp32
yolo val model=work/int8_all.onnx  data=work/dataset/data.yaml save_txt=True save_conf=True conf=0.001 batch=1 rect=False device=cpu name=int8_all
yolo val model=work/int8_head.onnx data=work/dataset/data.yaml save_txt=True save_conf=True conf=0.001 batch=1 rect=False device=cpu name=int8_head
```
Start with an empty `runs/detect`: Ultralytics writes a repeated run to a new, numbered directory. A global `runs_dir` setting can
move the output; use the directory each run prints as "Results saved to".
```bash
detdiff compare --gt work/dataset/labels/val --images work/dataset/images/val --names work/dataset/names.txt \
  --baseline runs/detect/fp32/labels --candidate runs/detect/int8_head/labels --report report.html
```
Add `--conf 0.1` or `--conf 0.5` for the threshold table. With `--candidate runs/detect/int8_all/labels` the command exits with
code 2 (Result 1). The intervals and score counts come from:
```bash
python examples/yolo_int8/analyze.py --dataset work/dataset \
  --baseline runs/detect/fp32/labels --candidate runs/detect/int8_head/labels
```
A second run with a new export and new quantization (images already downloaded) gave identical results.

## Limits
One local run: one small model, one quantizer with one setting and one calibration sample, one CPU (Apple M1, macOS), 500
images. Other calibration images, methods (entropy, percentile, quantization-aware training) or runtimes (TensorRT, OpenVINO, TFLite) can
give different results. The intervals cover the choice of evaluation images, not the choice of calibration images. Outputs
and weights are not committed, so CI does not re-check these numbers.
