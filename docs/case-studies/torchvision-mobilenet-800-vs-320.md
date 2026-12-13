# Case study: what does a 3× faster, lower-resolution detector actually lose?

**Faster R-CNN MobileNetV3 at 800 px vs the 320 px low-latency variant, compared object by object with detdiff on
500 COCO val2017 images.** All numbers below come from one real run. The predictions are committed and `tests/test_case_study.py` re-checks
the quoted accuracy numbers (metrics, size and class tables, threshold sensitivity, AP parity with pycocotools) on
every CI run; latency comes from the recorded run metadata and the bootstrap intervals from `analyze.py`.

## The deployment question
You ship torchvision's `fasterrcnn_mobilenet_v3_large_fpn` and want lower latency. torchvision also offers
`fasterrcnn_mobilenet_v3_large_320_fpn`. Its model card already tells you the aggregate cost: **32.8 → 22.8 box mAP**
on COCO val2017. That number does not tell you *what* you lose: which objects, which sizes, which classes, and whether
the extra precision is worth it. That is the question detdiff answers.

The two variants differ in more than input size (different trained weights, resize limits and proposal settings), so
read this as a **model swap**, not a controlled resolution ablation.

## Setup
| | |
|---|---|
| Data | 500 images of COCO val2017, seeded random sample (`seed=0`, manifest frozen before inference); 3,778 non-crowd GT boxes |
| Baseline | `fasterrcnn_mobilenet_v3_large_fpn`, weights `COCO_V1` (sha256 `fb6a3cc7…`) |
| Candidate | `fasterrcnn_mobilenet_v3_large_320_fpn`, weights `COCO_V1` (sha256 `907ea3f9…`) |
| Inference | torch 2.11.0 / torchvision 0.26.0, CPU, Apple M1, 4 threads, batch 1, torchvision default post-processing |
| detdiff | 0.1.0, operating point IoU ≥ 0.5, score ≥ 0.5 |

## Latency
| | p50 | p95 |
|---|---:|---:|
| 800 px baseline | 0.340 s | 0.417 s |
| 320 px candidate | 0.111 s | 0.117 s |

Model forward only (including the model's internal resize), after 5 warm-up images. One machine; your hardware will differ.

## Result: the aggregate view
| Metric | 800 px | 320 px | Δ |
|---|---:|---:|---:|
| mAP@50:95 | 32.8% | 22.0% | −10.7 pp |
| AP@50 | 53.1% | 37.2% | −16.0 pp |
| Recall @ score 0.5 | 52.2% | 33.6% | −18.7 pp |
| Precision @ score 0.5 | 64.5% | 74.3% | **+9.8 pp** |

The subset mAP (32.8 / 22.0) matches the published full-val numbers (32.8 / 22.8) closely, and detdiff's AP equals
pycocotools on this data to 1e-12 (checked in the test). Precision going *up* looks like good news; it is not the
whole story.

## What the aggregate hides
**1. The loss is almost entirely small and medium objects.**

| Size (COCO area) | GT | Recall 800 → 320 | Objects lost | Gained |
|---|---:|---:|---:|---:|
| small (< 32²) | 1,524 | 23.6% → **3.9%** | 305 | 4 |
| medium | 1,429 | 65.0% → 40.4% | 378 | 26 |
| large (> 96²) | 825 | 82.9% → 76.6% | 78 | 26 |

The 320 px model finds almost no small objects at this operating point. If your objects are large (close-up
products, people near the camera), the swap costs little; if they are small (traffic, aerial, shelf items), it
removes most of them. COCO's own AP_S tells the same story (14.3% → 2.5%), but only detdiff names the 305 objects.

**2. It is 761 objects lost against 56 gained, not a uniform shift.** Recall moves in one direction: the candidate
almost never finds something the baseline missed. 314 of 500 images have at least one regression; detdiff ranks them
and the HTML report shows each lost box (report not published here because it embeds COCO images).

**3. Classes do not suffer equally** (classes with ≥ 30 GT objects in the sample):

| Class | GT | Recall 800 → 320 | Lost | AP 800 → 320 |
|---|---:|---:|---:|---:|
| car | 189 | 61% → 28% | 63 | 0.367 → 0.166 |
| cow | 71 | 79% → 44% | 25 | 0.532 → 0.234 |
| motorcycle | 65 | 69% → 37% | 22 | 0.338 → 0.217 |
| vase | 51 | 51% → 20% | 17 | 0.340 → 0.137 |
| zebra | 32 | 78% → 75% | 3 | 0.575 → 0.547 |
| elephant | 34 | 65% → 65% | 1 | 0.499 → 0.402 |

`person` loses the most objects in absolute terms (243 of 1,094). Large-animal classes barely move.

**4. The precision gain is fewer detections, not better ones.** 901 baseline false positives disappear, 252 new ones
appear. At score ≥ 0.7 the pattern holds (recall 44.7% → 28.1%, precision 78.4% → 84.7%), as at ≥ 0.25 (60.4% →
40.0%, 43.5% → 55.8%): the conclusion does not depend on the threshold choice.

## How sure are these numbers?
- Paired image-level bootstrap (resampling images, both models together), 95% intervals: recall Δ **−20.4 to
  −17.0 pp** (2,000 resamples); mAP@50:95 Δ **−12.6 to −9.4 pp** (200 resamples).
- Per-class numbers are noisy: 26 of 80 classes have fewer than 20 GT objects in this sample. A class like
  `toothbrush` (7 GT) shows a −71 pp recall drop that means little. Only classes with ≥ 30 GT are discussed above.
- This is COCO, not your data. The point is the method: run the same comparison on your own validation set.

## What we changed in detdiff because of this
detdiff 0.1.0's terminal and Markdown "largest per-class recall drops" list was topped by exactly those tiny classes
(`toothbrush`, `scissors` with 4 GT). Real data made the problem obvious; since detdiff 0.2.0 the summary ranks only classes with
≥ 10 GT objects (`--min-class-gt`), shows each class's GT count, and names the regressing low-support classes it left out of the ranking.

## Reproduce it
```bash
pip install detdiff
detdiff compare --gt gt.json --baseline baseline_800.json --candidate candidate_320.json --conf 0.5 \
  --report report.html --markdown summary.md
```
with the three files from [`tests/fixtures/coco_val2017_500/`](../../tests/fixtures/coco_val2017_500/) (gunzip them first).
To regenerate the predictions from scratch (downloads the COCO annotations, 500 images and the official weights; inference took ~4 min on an M1):
```bash
pip install -r examples/coco_torchvision/requirements.txt
python examples/coco_torchvision/run_case_study.py --coco-annotations instances_val2017.json --out out
python examples/coco_torchvision/analyze.py --data out --out analysis   # adds bootstrap + threshold sensitivity
```
CPU inference is not bit-identical across machines; expect tiny differences in the predictions, not in the picture.

Data credit: annotations © COCO Consortium, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); images are
not redistributed. Models: official torchvision weights.
