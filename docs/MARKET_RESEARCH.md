# Market research — round 1 (time-boxed, 2026-12-13)

Scope: is a lightweight "diff two CV model versions + gate CI" tool needed and differentiated?
All sources checked 2026-12-13 via web search. Star counts deliberately not used as demand evidence.

## Evidence that the problem is real
| Claim | Source |
|---|---|
| Quantization affects detector classes unevenly; some class groups are much more sensitive → aggregate mAP hides per-class regressions | arXiv 2407.03442 (DETR quantization) https://arxiv.org/html/2407.03442v1 |
| Static INT8 TensorRT YOLO engines lose ~3–7% mAP50-95 on clean data | arXiv 2508.19600 https://arxiv.org/abs/2508.19600v1 |
| Box regression is especially fragile under full quantization | Reg-PTQ, CVPR 2024 https://openaccess.thecvf.com/content/CVPR2024/papers/Ding_Reg-PTQ_Regression-specialized_Post-training_Quantization_for_Fully_Quantized_Object_Detector_CVPR_2024_paper.pdf |
| Users report INT8 export accuracy problems; threads discuss aggregate numbers only, no per-image diagnosis path | https://github.com/ultralytics/yolov5/issues/10084 ; Ultralytics INT8 calibration post https://www.ultralytics.com/blog/yolo-tensorrt-int8-entropy-calibration |
| INT8 outputs differ across CPU instruction sets in CI (ORT VNNI) → regression checks need tolerances | https://github.com/onnx/models/pull/521 |
| A vendor publishes guidance on "CV regression testing" (demand signal for the workflow) | https://roboflow.com/blog/computer-vision-regression-testing |
| Direct two-model comparison is an active 2026 research topic (CVPR-W 2026); authors note FP-side comparison is "left as future work" | DnD, arXiv 2606.07503 https://arxiv.org/abs/2606.07503 , code https://github.com/JohannesTheo/differences-in-detection |

## Alternatives and gaps
| Tool | What it does | Gap for our use case |
|---|---|---|
| FiftyOne (+ community Model Comparison plugin) | Per-sample TP/FP/FN per eval key; plugin groups GT by hit/miss for two models | Heavy install (DB + app), interactive-first, plugin is community-maintained; no CI gate / exit code; not a single shareable file. https://docs.voxel51.com/user_guide/evaluation/detections.html , https://docs.voxel51.com/plugins/plugins_ecosystem/model_comparison.html |
| TIDE (`tidecv`) | Error-type breakdown for one model | Single model; no diff, no gate. https://github.com/dbolya/tide |
| DnD | GT-side set differences for two models, confusion matrix | Research code; recall side only; no FP diff, no report/CI. |
| Deepchecks vision | Check suites incl. mAP report | Broad framework; no documented per-image two-version regression workflow found. https://docs.deepchecks.com/dev/vision/auto_tutorials/quickstarts/plot_detection_tutorial.html |
| Roboflow model comparison block | Visual overlay of two models on one image | Platform-bound, visual only. |
| Ultralytics `val` / pycocotools | Aggregate metrics | Aggregate only; AGPL (Ultralytics) for direct integration. |

## Conclusion (decision D1 in DECISIONS.md)
Keep the original direction, positioned narrowly: **a zero-dependency CLI that diffs two prediction files on
the same dataset, explains which images/objects/classes regressed (both recall side and false-positive side),
writes one offline HTML + JSON, and exits non-zero when user thresholds are crossed.** Complements FiftyOne/TIDE
rather than replacing them. Weakest evidence: no direct user-voice threads (Reddit/HN) found in this round —
treat as a hypothesis to validate after release via issues/downloads (see GROWTH.md).
