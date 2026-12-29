# Tasks (highest priority first; "done when" is the acceptance test)

## Optional owner actions (never a dependency, Amendment A2)
- B3 Show HN / Reddit posts in the owner's own words — welcome but not required; growth must not depend on it.

## Ready — maintenance only since 2026-12-29 (D14)
1. [ ] **R031b Finish 0.3.1** — Release run 52474922944 needs its macOS/py3.9 job (no runner so far), then the owner's PyPI approval. Done when: clean `pip install detdiff==0.3.1` + demo verified, GitHub
   release with SHA256SUMS from the publishing run's `dist` artifact.

## Paused (D14) — only if the owner resumes the project
2. [ ] **G12 Visibility experiment** — four checks show almost no visitors and no search referrer. Pick one indexable step within our own repo
   and Pages (e.g. case studies as Pages HTML with a sitemap), challenge it with Codex first. Done when: live, with a measure and a check date.
3. [ ] **R1 Competitor & user-problem research** — three passes done; left: FiftyOne's external release notes (model comparison changes).
4. [ ] **G6 Weekly metrics** (stars, forks, views, referrers, clones, PyPI downloads, feedback) + **G7 triage**. Next: 2027-01-05.

## Done
- [x] R031 0.3.1 release PR #7: Codex REL031 ×2 (covers U4), no P0/P1; tagged v0.3.1 (2026-12-29)
- [x] U5 README states that COCO ground truth needs only boxes, tested; evidence: TIDE issues #49, #51, #52 (2026-12-29)
- [x] U4 the "no .txt matches" error names a model that detected nothing (INT8), exit code unchanged; Codex review batched into R031 (2026-12-22)
- [x] C3 INT8 case study: YOLO11n FP32 vs INT8, whole-graph export finds nothing, 54 distinct scores; PR #5, 3 Codex rounds (2026-12-22)
- [x] U1 first-run UX + listing: bare-command help, demo page links to the repo, CI example, Python classifiers (PR #4); repo homepage and topics set (2026-12-16)
- [x] R030 0.3.0 released: PyPI install verified, GitHub release with SHA256SUMS from the publishing run (2026-12-16)
- [x] DG1 guide guards reviewed on the external-docs track (asserts → ValueError), no open P0/P1 (2026-12-15)
- [x] E1 evidence review → D13: YOLO txt input built (PR #3, 3 Codex rounds, 0.3.0); Action and exporters deferred (2026-12-15)
- [x] R020 0.2.0 released (REL020c, A3): PyPI + GitHub release, 2026-12-14.
- [x] U2 class ranking by support + U3 category-id alignment check (PR #1, 3 Codex rounds, merged) (2026-12-13)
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
