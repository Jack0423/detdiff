# Tasks (highest priority first; "done when" is the acceptance test)

## Blocked on owner (one-time account steps)
- [ ] **B2 PyPI** — owner adds the pending trusted publisher on pypi.org and sets repo variable `PYPI_PUBLISH=true`
  (exact values: docs/RELEASE_CHECKLIST.md). Then: run Release for tag v0.1.0, approve, verify, switch README to
  `pip install detdiff`. Done when: `pip install detdiff==0.1.0` works in a clean venv.
- [ ] **B3 Launch posts in the owner's own words** — Show HN / Reddit forbid or restrict AI-written and
  self-promotional posts; drafts of facts only in docs/GROWTH.md. The agent does not post there.

## Ready — market validation (v0.1.0 public; feature scope still FROZEN until user evidence)
1. [ ] **G6 Weekly metrics** — record stars, views, clones, referrers, issues in docs/GROWTH.md (scheduled run).
2. [ ] **G7 Respond to real users** — triage issues/discussions within a day; feature requests are evidence for v0.2.

## Deferred to v0.2 (only with user evidence; do NOT start before v0.1.0 is public)
- T5 YOLO txt importer (strongest candidate per T10) · T4 GitHub Action wrapper · T6b torchvision / ONNX Runtime walkthroughs

## Done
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
