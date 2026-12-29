# User & channel research — T10 (2026-12-13)

Purpose: find real people with the problem and legitimate channels to reach them, before building more.
All sources checked 2026-12-13. Threads were read directly (not just search snippets).

## Evidence of the problem in the wild
| Source | Who / when | What they needed | How they did it | Signal |
|---|---|---|---|---|
| [ultralytics#26269](https://github.com/ultralytics/ultralytics/issues/26269) | user, Sep 2026 | `.pt` vs exported ONNX gave different detections on the same image | wrote a 37-line script: count detections, match boxes by IoU, measure box shift (≤12.1 px) and confidence shift (≤0.169) | **exact detdiff no-GT use case, solved by hand** |
| [ultralytics#22457](https://github.com/ultralytics/ultralytics/issues/22457) | user, Oct 2025 | YOLO11 vs YOLOv8: same metrics, looser boxes on large objects | eyeballed screenshots | maintainer asked for **side-by-side predictions at identical thresholds** + AP **by size bucket**. detdiff 0.1 covers the first (per-object diff at one operating point) but **not** the second: its size buckets are recall/FP *counts* at the operating point, not COCO AP_S/M/L. Partial fit; AP by size is a candidate feature (E1) |
| [ultralytics discussion #16914](https://github.com/orgs/ultralytics/discussions/16914) | user, Oct 2024 | same weights, different predictions after library upgrade broke their pipeline | compared images by eye; later bisected versions | regression detection across library versions (a CI gate would have caught it) |
| [ultralytics#5037](https://github.com/ultralytics/ultralytics/issues/5037) | user, Sep 2023 | "How to compare two model accuracy?" (100 vs 200 epochs) | aggregate metrics only; closed as stale | basic need; answer was aggregate-only |
| Papers: incremental learning drops "person"/"chair" 10–20% while mAP drop is small ([Shmelkov et al. ICCV 2017](https://openaccess.thecvf.com/content_ICCV_2017/papers/Shmelkov_Incremental_Learning_of_ICCV_2017_paper.pdf)); negative samples raise one class and drop another by 40% ([arXiv 2407.00018](https://arxiv.org/pdf/2407.00018)) | research | per-class regressions hidden by mAP | per-class AP tables | confirms the phenomenon, not tool demand |

### What this changes
1. **The largest user pool is Ultralytics YOLO users**, and their natural output is `save_txt` (YOLO txt) or
   `yolo val save_json=True` (COCO JSON). v0.1 supports the JSON route → a short, *tested* walkthrough for
   `save_json` is the cheapest adoption win (T6 docs-only, allowed under the freeze as docs). A YOLO txt importer
   (T5) is the strongest v0.2 candidate.
2. **Behaviour diff without GT (export/upgrade checks) is a real, separate use case** (#26269, #16914). Messaging
   should lead with two scenarios: "what did INT8/ONNX export change?" and "what did retraining break?".
3. Users currently compare **by eye or ad-hoc scripts**; maintainers ask for same-threshold side-by-side output.
   detdiff's report is exactly that artefact → it can be linked as a helpful answer *only where it genuinely
   answers an open question*, disclosed as the author's tool (never spam closed/stale threads).

### Still unproven (be honest)
- Willingness to install a new tool vs. writing a 40-line script. Measure post-launch: PyPI downloads, issues,
  stars per visitor.
- No Reddit/HN user-voice threads found in this round (search engines returned mirrors/papers).

## Channels (rules as found; re-check right before posting)
| Channel | Fit | Rules / constraints | Plan |
|---|---|---|---|
| GitHub topics + PyPI keywords | passive search | none | set topics at repo creation: computer-vision, object-detection, model-evaluation, regression-testing, coco, yolo, onnx, quantization, mlops |
| Show HN ([official rules](https://news.ycombinator.com/showhn.html)) | dev audience, needs "try it now" | must be something people can try; no landing pages; no vote solicitation; reposts only for significant changes; reportedly HN asks that Show HN text not be LLM-written (unverified) | **owner posts in their own words** after PyPI release; draft below is notes only |
| r/computervision | core audience | official rules not retrievable from here (only mirrors); mirrors show showcase posts are common; r/opensource now bars AI-related promotion ([report](https://runtimewire.com/article/r-opensource-bars-ai-projects-and-requires-a-year-of-maintenance-for-promotion)) | check sidebar first; one disclosed post; skip r/opensource |
| Ultralytics GitHub Discussions "Show and tell" / relevant open issues | largest user pool | answer only open, on-topic questions; disclose authorship | after T6 walkthrough exists |
| Awesome lists (awesome-mlops etc.) | long-tail discovery | typically require established, used tools | **wait** until there are real users/stars; otherwise it is spam |
| dev.to / blog tutorial "Find what your INT8 export broke" | search traffic | allowed | write after release, with real reproducible example |

No account for any channel is available to the agent; all posting is an owner action or waits for authorization.

## Correction log
- 2026-12-13 (Amendment A2 §4): the #22457 row previously said detdiff outputs "AP by size bucket". Wrong: v0.1
  reports recall and FP changes per size bucket at the chosen IoU/score operating point; it does not compute
  COCO AP_S/AP_M/AP_L. Implication downgraded from "direct fit" to "partial fit".

## Evidence from our own end-to-end runs (2026-12-13, Amendment A2 C1/C2)
| Source | Finding | Consequence |
|---|---|---|
| C2: Ultralytics 8.4.236 `save_json` on a custom (YOLO-format) copy of COCO | `category_id` = class index + 1; COCO GT uses 1..90 → silently wrong mAP (6.2% vs 38.6%) | U3 (misalignment warning); strengthens YOLO txt importer case (E1) |
| C2: `.pt` vs `.onnx` validation | 194 objects differ purely from rect vs letterbox preprocessing; export itself identical | case study page; matches ultralytics#26269 pattern |
| C1: torchvision 800 vs 320 px | per-class ranking dominated by classes with 4–7 GT | U2 (rank by support) |

## E1 evidence review (2026-12-15) → D13
| Source | What happened | Bearing |
|---|---|---|
| [ultralytics#19456](https://github.com/ultralytics/ultralytics/issues/19456), [#18251](https://github.com/ultralytics/ultralytics/issues/18251) | own YOLO→COCO conversion, category ids off by one, all AP = 0 | YOLO txt input |
| [ultralytics#24637](https://github.com/ultralytics/ultralytics/issues/24637) | needs own labels as COCO JSON to run COCOeval; numbers then differ from `val` | YOLO txt input |
| [ultralytics#3342](https://github.com/ultralytics/ultralytics/issues/3342), [#5296](https://github.com/ultralytics/ultralytics/issues/5296), [#24859](https://github.com/ultralytics/ultralytics/issues/24859) | "which images/boxes were FP or FN?" | per-object report |
| [ultralytics#18428](https://github.com/ultralytics/ultralytics/issues/18428) | per-image precision/recall; merged in 8.4.40 | upstream now covers part of it (one model) |
| [ultralytics#23987](https://github.com/ultralytics/ultralytics/issues/23987) | INT8 export much worse; diagnosed from aggregate curves | export-diff use case |
| Searches: Action / mAP gate in CI; prediction exporters | no on-topic request found | deferred |

## R1 first pass (2026-12-16): export/quantization drops and comparison requests
Method: title-only GitHub issue search in ultralytics, fiftyone, supervision, mmdetection, onnxruntime, TIDE; the threads below
were read (first ~9 comments). A small qualitative sample, not a demand estimate; most threads are old and closed.
| Source | What happened | Bearing |
|---|---|---|
| [ultralytics#6478](https://github.com/ultralytics/ultralytics/issues/6478) (2023) | ONNX → TFLite INT8 on SKU-110K: AP50 0.93 → 0.629; user suspects dense objects suffer more, gets general advice | "which objects did INT8 lose?" is the question detdiff answers; also see #23987 above |
| [ultralytics#15965](https://github.com/ultralytics/ultralytics/issues/15965) (2024) | ONNX → TFLite (no INT8): mAP50 0.891 → 0.055, closed without a diagnosis in the comments read | a collapse this large is a broken export; aggregate mAP already shows it, detdiff adds little |
| [mmdetection#4660](https://github.com/open-mmlab/mmdetection/issues/4660) (2021) | PyTorch → ONNX: mAP 40.3 → 39.7, "have you tested this?" | small unexplained drop, good fit for a per-object diff |
| [ultralytics#13791](https://github.com/ultralytics/ultralytics/issues/13791), [supervision#1376](https://github.com/roboflow/supervision/issues/1376) (2024) | want mAP small/medium/large (the first for rotated boxes) | some evidence for AP_S/M/L; the rotated-box part is out of scope |
| [fiftyone#3365](https://github.com/voxel51/fiftyone/issues/3365) (2023) | compare two annotation versions of one dataset | adjacent use case, single request, no action |
Conclusion: quantization is the first use case our README names, and we have no real INT8 example. Next: C3, an INT8 case study.
Not searched yet: discussions, issue bodies, FiftyOne/TIDE feature changes.

## R1 second pass (2026-12-22): INT8 exports that detect nothing
Method: issue search incl. bodies in ultralytics and onnxruntime; threads below read (first ~8 comments). Small sample.
| Source | What happened | Bearing |
|---|---|---|
| [ultralytics#21628](https://github.com/ultralytics/ultralytics/issues/21628) (2025) | full-integer TFLite finds nothing; the user notes output scale 2.648 vs 0.0039 for a working model, cause not named in the comments read | same symptom and nearly the same scale as our `int8_all` (2.60), see the C3 case study |
| [ultralytics#3443](https://github.com/ultralytics/ultralytics/issues/3443) (2023, 35 comments) | official yolov8n full-integer TFLite gives "no detections" | recurring problem, an indexable answer is useful |
| [onnxruntime#17410](https://github.com/microsoft/onnxruntime/issues/17410) (2023) | `quantize_static` on YOLOv8 "doesn't infer" when quantized as a whole | same symptom; the user worked with the Vitis AI fork of the ONNX Runtime quantizer, so not exactly the C3 tool |
| [ultralytics#27751](https://github.com/ultralytics/ultralytics/issues/27751) (2026-12) | user built a paired FP32/INT8 analysis (duplicates per image, 500 COCO images, bootstrap CIs) that led to a merged fix | a paired per-image FP32/INT8 analysis was useful to a maintainer; duplicates are a typed FP in detdiff |
Conclusion: supports C3 as a searchable answer. We do not post in these threads.

## R1 third pass (2026-12-29): discussions and competitor changes
Method: keyword search in GitHub Discussions of ultralytics, fiftyone and supervision; TIDE's newest issues; threads below read. Small sample.
| Source | What happened | Bearing |
|---|---|---|
| [tide#49](https://github.com/dbolya/tide/issues/49), [#51](https://github.com/dbolya/tide/issues/51), [#52](https://github.com/dbolya/tide/issues/52) (2023, open) | TIDE's COCO loader reads `segmentation`, so ground truth with boxes only fails; users patch the package | detdiff accepts it (checked with 0.3.1: no `segmentation`, `area` or `iscrowd`); not stated in our README → U5 |
| [tide#55](https://github.com/dbolya/tide/issues/55) (2024, open) | YOLO user's AP is not calculated; no cause given in the thread | same audience, cause unknown |
| [ultralytics discussion #23042](https://github.com/orgs/ultralytics/discussions/23042) (2025-12) | same weights, different boxes and scores in `val` and `predict`; a reply traces it to `rect=True` padding | matches our ONNX case study (preprocessing, not weights); supports `rect=False` in our commands |
| Searches: "compare models" (fiftyone, supervision), "int8 accuracy drop" (ultralytics) | no on-topic discussion found | no new demand evidence |

Competitors: TIDE has had no push since 2023-03-31. FiftyOne is active (1.22.1, 2026-09-29); its GitHub release pages only link to external
notes, which were not read, so changes to its model comparison are not checked.
