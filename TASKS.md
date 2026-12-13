# Tasks (highest priority first; "done when" is the acceptance test)

## Optional owner actions (never a dependency, Amendment A2)
- B3 Show HN / Reddit posts in the owner's own words — welcome but not required; growth must not depend on it.

## Ready — Amendment A2 priorities (highest first)
0. [ ] **U2 Class ranking by support** (evidence: C1 — terminal/Markdown "largest per-class recall drops" was topped by
   classes with 4–7 GT). Rank only classes with enough GT (default ≥ 10, flag to change), show GT count in terminal,
   note how many small classes were skipped; JSON/HTML/gates unchanged. Branch + PR + Codex review; ship in 0.1.1.
0. [ ] **U3 Detect misaligned category ids** (evidence: C2 — Ultralytics custom-dataset ids 1..80 vs COCO 1..90 gave
   mAP 6.2% instead of 38.6% with only a weak warning). Loud warning when, at the operating point, detections that
   overlap a GT box mostly overlap a *different* category; say "ids look shifted/misaligned" and link the guide.
   Same PR as U2 if small; Codex review; ship in 0.1.1.
2. [ ] **E1 Evidence review: YOLO txt importer / exporters / GitHub Action** — count concrete demand (competitor
   issues, discussions) and friction measured in C1/C2; Codex challenges; decide build/skip per item (DECISIONS).
4. [ ] **U1 First-run UX + listing** — README/PyPI metadata vs actual features, keywords, project URLs, demo.
5. [ ] **G6 Weekly metrics** (stars, forks, views, referrers, clones, PyPI downloads, feedback) + **G7 triage**.
6. [ ] **R1 Competitor & user-problem research** — FiftyOne, TIDE, Ultralytics, supervision, MMDetection issues.

## Done
- [x] C2 Ultralytics guide verified end to end (yolo11n .pt/.onnx, 500 COCO images); found id pitfall + rect preprocessing effect; case study yolo11n-pytorch-vs-onnx (2026-12-13)
- [x] C1 real-model case study: docs/case-studies/torchvision-mobilenet-800-vs-320.md, fixture + 5 CI tests, AP = pycocotools (2026-12-13)
- [x] B2 PyPI: detdiff 0.1.0 published via trusted publishing (owner-approved); clean installs py3.9/3.11 verified (2026-12-13)
- [x] B1 GitHub repo Jack0423/detdiff public; CI green on ubuntu/macOS/windows; Pages demo; rulesets (2026-12-13)
- [x] T12 absolute README image URLs; T11 v0.1.0 GitHub release (PyPI pending B2) (2026-12-13)
- [x] Release-gate Codex review REL-1/REL-2: rename to detdiff (PyPI collision), no P0/P1 (2026-12-13)
- [x] T8 pre-release Codex review: 3 rounds (T8-1..3), no open P0/P1 in code (2026-12-13)
- [x] T6a Ultralytics guide (docs only, marked untested) (2026-12-13)
- [x] T10 user & channel research → docs/USER_RESEARCH.md, launch notes in docs/GROWTH.md (2026-12-13)
- [x] T9 local pre-release verification (no container runtime available → Linux/Windows only via CI after B1) (2026-12-13)
- [x] T7 performance: 5k images / 1M dets in 30 s, 0.8 GB (AP indexing fix, identical results) (2026-12-13)
- [x] T3 `--markdown` summary (escaped user text, size buckets, gates); tests incl. injection cases. Review in T8 (2026-12-13)
- [x] T2 size buckets: recall/FP diff by COCO size, overall + per class, JSON + HTML panel; hand-checked test. Not Codex-reviewed yet → include in T8 (2026-12-13)
- [x] T1 release workflow (`release.yml`, tag/version check, wheel test, trusted publishing); structural tests; actionlint in CI — actionlint itself unverified until B1 (2026-12-13)
- [x] MVP core, tests (pycocotools parity), HTML report, demo, CI workflow, docs (2026-12-13)
- [x] Codex reviews R1–R3 handled (docs/REVIEWS.md)
