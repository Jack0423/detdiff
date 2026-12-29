# Cross-model reviews (Codex)

Each entry: scope · commit · findings (severity, evidence) · resolution · tests · decision.

## R1 — 2026-12-13 — Collaboration smoke test: AGENTS.md / CLAUDE.md
- Commit: first commit ("Add project directive, shared agent rules and Claude rules"). Tool: codex-plugin-cc `task`, read-only, ~34 s.
- P1 3-round cap could stall a release → Accepted: documented that after round 3 the feature/release is paused (directive §24), not bypassed.
- P2 STATE.md/TASKS.md missing → Accepted: created.
- P2 resume loop conflicted with Codex read-only role → Accepted: loop applies to Claude sessions only.
- P2 commit vs. state-update ordering → Accepted: state docs go in the same final commit.
- P2 age-only lock staleness → Accepted: lock stores PID; runs hard-limited to 2h; stale only if >3h and PID dead. `docs/AUTOMATION.md` to be written with the scheduler.
- Decision: collaboration channel verified working (submit → result → feedback handled).

## R2 — 2026-12-13 — Market research + MVP spec (commit ea3d959)
- P2 a cited YOLOv5 issue did not contain the quoted mAP numbers → Accepted: citation reworded (it is a user report link only).
- P2 defer image embedding; add exporter walkthroughs → Accepted (D3; walkthroughs in v0.2).
- P1 matching tie-breaks undocumented → Accepted: normative rules in ARCHITECTURE.md.
- P1 FP diff must be one-to-one → Accepted. P2 FP typing order / crowd exclusion → Accepted.
- P1 crowd semantics (intersection / det area, many dets) → Accepted. P1 AP: max-dets cap + COCOeval parity tests → Accepted.
- P2 no-GT class_changed needs cross-class residual pairing → Accepted; manifest → documented limitation.
- P1 CI contract (absolute drops, strict >, exit 2 for unavailable) → Accepted.

## R3 — 2026-12-13 — Core algorithms (commit 99e00e7)
Codex ran the parity check in memory (sandbox blocked temp files for some tests).
| # | Sev | Finding | Verdict / fix | Regression test |
|---|---|---|---|---|
| 1 | P1 | AP ignored COCO area-range ignore rules (huge boxes, GT `area`) | Fixed: `Box.ignore`, unmatched out-of-range dets ignored | `test_huge_unmatched_detection_is_ignored_like_cocoeval`, `test_ap_parity_with_area_field_and_huge_boxes` |
| 2 | P1 | Greedy FP pairing not maximum → fake new/removed FPs | Fixed: greedy + augmenting paths (max cardinality) | `test_fp_pairing_maximizes_pairs` |
| 3 | P1 | Drop exactly at limit failed by float error | Fixed: tolerance (tightened to 1e-12 in R4) | `test_gate_exactly_at_limit_passes_despite_float_error` |
| 4 | P1 | Class gate silently skipped with no evaluable classes | Fixed: exit 2 | `test_class_gate_without_evaluable_classes_is_an_error` |
| 5 | P1 | Missing `score` defaulted to 1.0; `iscrowd:"0"` truthy | Fixed: score required, iscrowd ∈ {0,1} | `test_more_invalid_gt`, `test_nan_width_and_missing_score` |
| 6 | P2 | FP typing: duplicate before class confusion | Rejected: duplicate-first was R2's recommendation and matches TIDE-style intent; spec name aligned to `class_confusion` | — |
| 7 | P2 | `--iou 1` clamped below 1 at operating point | Fixed: clamp only for AP | `test_operating_point_iou_one_is_exact` |
| 8 | P2 | Python API duplicate uids double-count | Fixed: GT identity = dataset position | `test_duplicate_uids_from_python_api_do_not_double_count` |
| 9 | P2 | NaN width / overflow bbox / NUL filename crash | Fixed: validated → exit 2 / no href | `test_nan_width_and_missing_score`, `test_more_invalid_gt`, `test_image_href_rejects_nul` |
| 10 | P2 | `--embed-images` missing | Rejected for v0.1: deferred in D3; spec updated | — |
Tests after fixes: 48 passed, coverage 97%.

## R4 — 2026-12-13 — Re-review of R3 fixes (round 2, commit 4a4a8cd)
Verified fixed: R3 #1, #3, #4, #5, #7, #8, #9. Codex accepted both rejections (#6, #10). #2 only partly: new issue below.
| Sev | Finding | Fix | Test |
|---|---|---|---|
| P1 | Recursive augmenting path → `RecursionError` on long chains (1,010 boxes) | Iterative DFS | `test_long_augmenting_path_does_not_recurse`, brute-force `test_pairing_is_maximum_on_random_graphs` |
| P1 | COCO "ignore huge unmatched det" rule leaked into the operating point → FP not counted, CI passed | Rule applies only to AP (`coco_clamp`) | `test_operating_point_counts_huge_unmatched_box_as_fp` |
| P2 | Tolerance 1e-9 let a real excess pass (limit 0.0999999995) | Tolerance 1e-12 | `test_tolerance_does_not_hide_real_excess` |
Tests: 52 passed, coverage 97%.

## R5 — 2026-12-13 — Final review, round 3 of 3 (commit bceccdc)
R4 fixes verified. Three new P1 edge cases, all fixed with regression tests (55 passed):
| Finding | Fix | Test |
|---|---|---|
| GT with area > 1e10 dropped from the operating point → CI false pass | COCO area-ignore only for AP | `test_huge_gt_still_counts_at_operating_point` |
| `--iou 1` missed identical decimal boxes (IoU 0.999999999999998) | 1e-12 tolerance at operating point | `test_iou_one_identical_decimal_boxes_match` |
| Windows cross-drive `relpath` ValueError crashed report | fall back to `file://` URI | `test_image_href_falls_back_to_file_uri` |
Round cap reached (directive §24): these fixes are **not yet Codex-verified**. Per D5 the v0.1.0 release stays
blocked until the pre-release review (T8) verifies them.

## T8-1 — 2026-12-13 — Pre-release review, new batch round 1 (commit 0f35a16)
Scope: R5 fixes, T1 release workflow, T2 size buckets, T3 Markdown, T7 AP indexing. R5 fixes verified; AP indexing
verified against COCOeval on 20 cases (incl. GT images without annotations, ids absent from GT).
| Sev | Finding | Fix | Test |
|---|---|---|---|
| P1 | `--iou 1`: identical tiny boxes at large coordinates got IoU < 1 (missed regression, fake new FP) | exact IoU 1 for identical positive-area boxes; FP/no-GT pairing uses the same 1e-12 tolerance | `test_iou_one_tiny_box_at_large_coordinates`, `test_identical_fps_pair_at_iou_one` |
| P1 | Release could publish without full CI on the tagged commit | `release.yml` calls `ci.yml` (`workflow_call`) and `build` needs it | `test_release_uses_trusted_publishing_without_tokens` |
| P1 | Mutable action refs / unpinned tools in OIDC-adjacent jobs | all third-party actions pinned to full SHAs; release tools pinned to exact versions; tag + environment protection documented as owner settings | `test_third_party_actions_pinned_to_full_sha` |
| P1 | Release checklist not complete (stale artifacts, screenshots, absolute image URLs, cross-platform CI, PyPI) | artifacts rebuilt + reinstalled, screenshots regenerated; remaining items need B1/B2 → tracked (T12, T11) | — |
| P2 | Markdown: bare `www.`/`https://` became autolinks | zero-width-space entity breaks autolinks | `test_markdown_breaks_autolinks` |
| P2 | Negative GT `area` counted as small | rejected at load (exit 2) | `test_negative_gt_area_rejected` |
Partially accepted: dependency **hash** locking not done (exact versions only); build isolation still fetches
setuptools ≥77 from PyPI. Decision D7. Tests: 71 passed.

## T8-2 — 2026-12-13 — Pre-release review, round 2 (commit 2085871)
Verified: `--iou 1` identical-box fix, negative area rejection, Markdown autolink breaking (GFM spec), CI-gated
SHA-pinned release (`actionlint` OK, `workflow_call` valid), artifacts match commit. **D7 accepted** as non-blocking.
New P1s introduced by T8-1 fixes, both fixed:
| Finding | Fix | Test |
|---|---|---|
| Exact-IoU shortcut leaked into AP → mAP differed from COCOeval (0.70 → 1.00) | shortcut only at operating point (`op_iou`); AP uses COCO float math | `test_ap_keeps_cocoeval_float_behaviour_for_identical_boxes` |
| 1e-12 tolerance let IoU-0 boxes pair at `--iou 1e-13` | operating point/pairing always require IoU > 0 | `test_operating_point_never_matches_disjoint_boxes`, `test_no_gt_pairing_requires_overlap` |
Tests: 74 passed; COCO-val-scale results unchanged.

## T8-3 — 2026-12-13 — Pre-release review, round 3 / final (commit 1ed5191)
Both T8-2 fixes verified (AP equals COCOeval on all 10 thresholds for the tiny-box case; no pairing of disjoint
boxes at `--iou 1e-13` or `0`). **Verdict: no release-blocking P0/P1 remaining in code.** Remaining release items
are owner-only (B1 GitHub, B2 PyPI, GitHub settings) and T12 (absolute README image URLs after B1).

## REL-1 — 2026-12-13 — Release-gate review, round 1 (2151cae; first CI run + release prep)
| # | Sev | Finding | Resolution |
|---|---|---|---|
| 1 | P1 | PyPI `visiondiff` owned by an unrelated project | Renamed to **detdiff** (D8) |
| 2 | P2 | Console fallback: double wrap, `int()` on None, over-replacement | Fixed; per-char replacement + tests |
| 3 | P2 | Release dispatch from a branch runs CI and fails version check | Whole workflow gated on `refs/tags/v` |
| 4 | P2 | Pages uploader used mutable `upload-artifact@v4`; unused configure-pages | v4.0.0 (SHA-pinned internals); removed |
| 5 | P2 | README claims unsourced; image linking/2,000 cap/CC0 undisclosed | Sourced table, limitations, CC0 note |
| 6 | P3 | Move scheduler details private | Declined: public AI-automation transparency is intended; no secrets/paths (scan clean) |

## REL-2 — 2026-12-13 — Release-gate review, round 2 (e4afe42)
All round-1 fixes verified. Remaining P2 (pycocotools source cell, PRODUCT install wording) fixed after review.
**Verdict: no release-blocking P0/P1.** CI green on ubuntu/macOS/windows (run 49105151271).
Also found by CI before review: CLI crash on Windows cp1252 consoles (fixed e9ef69a); ubuntu-latest lacks Python 3.9.

## A2-1 — 2026-12-13 — Codex challenge: C1 case-study design and growth measurement (product review)
| # | Sev | Challenge | Resolution |
|---|---|---|---|
| 1 | P1 | C1 is not "new" (torchvision already publishes 32.8 vs 22.8 mAP); value is *which* objects and the latency trade | Framed as a deployment swap; p50/p95 batch-1 CPU latency with fixed threads |
| 2 | P2 | Stronger follow-up: same `yolo11n` as `.pt` vs FP32 ONNX (cf. ultralytics#26269) | Adopted as C2 (also verifies the Ultralytics guide); INT8 deferred |
| 3 | P1 | Fixture licensing: credit COCO, CC BY 4.0, describe filtering; no image pixels distributed | Adopted (gt.json `info`, case-study doc); report screenshots of COCO images not published |
| 4 | P1 | First-by-id sampling, no uncertainty | Seeded random 500 images, frozen manifest; per-class support; paired bootstrap CIs; threshold sensitivity |
| 5 | P2 | Growth metrics limits (14-day traffic, PyPI mirrors); drop 200-visitor rule | Adopted in GROWTH.md |
| 6 | P2 | Search Console / page analytics to measure indexing | Not adopted: needs owner Google account or third-party tracking; use GitHub referrers instead |

## PR1 — 2026-12-13 — Category-id alignment check + support-aware class ranking (new feature batch, 3 rounds)
| Round | Findings | Resolution |
|---|---|---|
| 1 | P1 index-reading hint could misdiagnose real class confusion; P2 thresholds/one-to-one/crowd/duplicates, cost bound, hidden rare drops, JSON contract, tests | Index readings only for index-like ids; symptom wording; one-to-one class-agnostic matching; halving rule; no tie hints; counters + cap; named low-support drops; CHANGELOG contract; adversarial tests |
| 2 | P1 hint with no improvement (100% → 100%); P1 `--iou 0` disjoint pairs counted; P2 Markdown hint, 0-based guide note | `best > agree`; IoU > 0 as at the operating point; fixed |
| 3 (final) | **No P0/P1.** P2 diagnostic cap per image vs metrics per (image, class); P2 sparse GT ids incl. 0 | Fixed after round 3 with tests (not re-reviewed by Codex; P2 only). Round-1 P1 regression test caught one intermediate mistake |
Real-data check: unfixed Ultralytics ids → 49% agreement, 95% as 1-based indices → warning; remapped ids → no warning.

## REL020 — 2026-12-13 — Release-gate review for 0.2.0 (3 rounds) → release paused (D10)
| Round | P0/P1 | Resolution |
|---|---|---|
| 1 | P1 guide recipe could corrupt already-correct COCO ids (re-remap; IndexError on 90) | conditional, name-based remap tested verbatim; plus P2 absolute README links, precise ONNX claim, narrowed CI-coverage claim |
| 2 | P1 guide relied on the heuristic warning; P1 example downloader used annotation file names as paths | rule from Ultralytics source; `[0-9]{12}.jpg` guard (tested); P2 image counts, tests for every quoted accuracy number |
| 3 (final) | P1 quick steps still conditional on the warning; "val path" must be the resolved path | **Release paused (D10)**; docs fixed afterwards, unreviewed |

## REL020b — 2026-12-14 — New release-review batch for the 0.2.0 guide fix (3 rounds) → release stays paused (D11)
| Round | P0/P1 | Resolution |
|---|---|---|
| 1 | P1 quick steps said "official COCO" instead of the resolved-path rule; P1 numeric file stems ≠ GT image ids (silent, mAP 100% → 0%); P2 CHANGELOG low-support wording | image ids always mapped by file name; resolved-path wording; CHANGELOG fixed; `tests/test_guides.py` runs the guide snippet verbatim |
| 2 | P1 stale `predictions.json` after Ultralytics auto-increments run dirs; P1 COCO-id runs vs GT with other category ids; P2 string YAML keys | stale-run note; COCO ids decoded via `COCO91` table → class name → GT id (Codex confirmed table = `coco80_to_coco91_class()`); key normalisation; real-COCO-category tests |
| 3 (final) | P1 duplicate GT category names silently overwritten; P1 no-GT mode: `001.jpg` and `1.jpg` both become image id 1 | **Release stays paused (D11)**; afterwards: assert on duplicate names (tested), uniqueness note in Option C, P2 wording — unreviewed |

## REL020c — 2026-12-14 — 0.2.0 package-scoped release review (Amendment A3), new batch
- Scope: src/, pyproject.toml, tests/, .github/workflows/, Makefile, README.md (PyPI description), CHANGELOG.md,
  LICENSE, built wheel/sdist. Guides/case studies/examples on the separate external-docs track (A3 §3 risks: none noticed).
- Round 1 (0811963): no P0/P1. P2: README "keeps large objects" overstated (82.9% → 76.6%) → "keeps most large-object
  recall … at --conf 0.5"; P2: CI-trigger wording vs ci.yml → fixed; P3: comparison header 0.1 → 0.2; P3:
  "--min-class-gt 0 ranks all" implied unlimited output (top 5 shown) → reworded. Codex verified unchanged legacy JSON
  metrics and gate outcomes, sdist test skips, wheel metadata.
- Round 2 (0285bb2): fixes confirmed, no regression; one P3 wording ("top 5 shown") applied. Release-blocking P0/P1: none.

## E1 / REL030 — 2026-12-15 — YOLO txt input (PR #3): design challenge + feature and 0.3.0 release review (3 rounds)
Design challenge before coding: conditional go, see D13. Package and external-docs tracks reported separately (A3).
| Round | Findings | Resolution |
|---|---|---|
| 1 (6 package findings, 2 docs) | P1 README quick start could compare stale runs; P1 hidden images silently skipped; P2 remap advice on YOLO input, header length checks, scan bounds, class index parsed as float; docs P1 guide guards used `assert` (gone under `python -O`) | README warning; hidden files included; advice suppressed; exact parsing; `ValueError` guards, tested with `optimize=2` (closes DG1) |
| 2 | P1 genuine `._x` files skipped; P1 symlinked directories silently not traversed; P2 PNG EXIF after image data, truncated SOF | AppleDouble magic bytes; explicit walk with cycle, broken-link and permission errors; scan to `IEND` |
| 3 (final) | **No P0/P1 on either track.** P2 broken extensionless directory link skipped | Fixed after round 3 with a test (not re-reviewed) |
Acceptance run (local): Ultralytics 8.4.236 yolo11n, 500 COCO images, real `save_txt` vs `save_json`: identical status for all
3,778 objects and identical FP counts; AP differs by < 1e-5 (6-digit rounding). Image sizes equal Pillow's for all 500 files.

## U1 — 2026-12-16 — First-run UX and listing (PR #4), package track, 2 rounds
| Round | Findings | Resolution |
|---|---|---|
| 1 (a3e56df) | No P0/P1. P2 stale CI summary after an input error; P2 demo wording said one class regressed (two did); P2 demo page title overwritten at runtime; P3 CHANGELOG wording, unlabelled shell | All fixed; the README example writes to `RUNNER_TEMP` and uploads the HTML report |
| 2 (a95ed46) | No P0/P1/P2. P3 upload action not asserted; P3 README excerpt omitted the second class | Both applied afterwards with a formatting fix (not re-reviewed) |
Not covered: the README workflow ran locally (steps 2 and 3) and passed actionlint, but not as a live GitHub run.

## C3 — 2026-12-22 — INT8 case study (PR #5), external-docs track plus README and tests on the package track, 3 rounds
| Round | Findings | Resolution |
|---|---|---|
| 1 (65ce4d2) | Package: no P0/P1; P2 README size claim too broad, P2 test could not detect wrong weights. Docs: P1 bootstrap mAP wrong for tied scores of a repeated image; P1 images over HTTP and checkpoint loaded unverified; P2 incomplete reproduction, calibration letterbox, wording | Tied runs repeated as a whole, tested against really duplicated images (interval −1.81..−0.44 → −1.84..−0.46, equal to Codex's own computation); TLS + SHA-256 manifest for all 700 images, checkpoint hash check; wording narrowed |
| 2 (770a778) | Docs: **P0** the new checkpoint command could overwrite or delete a user's file; P2/P3 metric and research wording, empty intervals | Download only into a newly created directory, nothing deleted; fixed |
| 3 (bdd0fd8, final) | **No open P0/P1 on either track** | — |
Codex recomputed all published numbers from the local evidence. The full pipeline was run twice locally with equal results; quantization
and validation are not run in CI. Kept P3: size buckets in `analyze.py` use boxes rounded to 2 decimals.

## REL031 — 2026-12-29 — 0.3.1 pre-release review (PR #7), package track, 2 rounds; first review of U4 (PR #6)
| Round | Findings | Resolution |
|---|---|---|
| 1 (4028ec4) | No P0/P1. P2 README did not say that a directory without any matching txt file is an error; P3 INT8 export wording too general, baseline side of the new message untested, builder's user name in the local sdist's tar headers | First three fixed; sdist kept as is, published files are built in CI. README also states that COCO ground truth needs only boxes, with a test |
| 2 (bc3c6bd) | **No P0/P1/P2.** P3 the CLI test no longer checked the hint text | Applied afterwards (test only, not re-reviewed) |
Codex inspected the built wheel and sdist but did not run the test suite; tests ran locally and in CI. Locally, wheel and sdist were installed
in clean venvs (Python 3.11): demo, README compare command (exit 1 on a failed gate) and the three empty-directory cases behaved as documented.
