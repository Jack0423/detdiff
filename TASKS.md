# Tasks (highest priority first; "done when" is the acceptance test)

## Blocked on owner (one-time account steps)
- [ ] **B1 GitHub repo** — needs `gh` CLI installed + `gh auth login`, or the owner creates an empty public repo
  and adds the remote. Done when: `git remote -v` shows it and `main` is pushed; CI green on 3 OSes.
- [ ] **B2 PyPI** — owner creates a PyPI account and configures Trusted Publishing for the repo
  (no tokens in repo). Done when: `pip install visiondiff` works from PyPI.

## Ready — v0.1.0 release prep (scope FROZEN, Amendment A1)
1. [ ] **T6a Ultralytics `save_json` walkthrough (docs only)** — research shows Ultralytics users are the largest
   pool. Done when: docs/guides/ultralytics.md; any snippet not executed here is explicitly marked untested
   (no Ultralytics/AGPL dependency added; nothing vendored).
2. [ ] **T8 Pre-release Codex review** — covers R5 fixes (D5), T1 release workflow, T2 size buckets, T3 Markdown
   escaping, T7 AP indexing change. Done when: no open P0/P1 recorded in docs/REVIEWS.md.
3. [ ] **T12 README image URLs** — after B1: absolute GitHub URLs so PyPI renders images.
4. [ ] **T11 Tag v0.1.0** — after B1 (+B2 for PyPI), T8 and T12. Done when: RELEASE_CHECKLIST all ticked.

## Deferred to v0.2 (only with user evidence; do NOT start before v0.1.0 is public)
- T5 YOLO txt importer (strongest candidate per T10) · T4 GitHub Action wrapper · T6b torchvision / ONNX Runtime walkthroughs

## Done
- [x] T10 user & channel research → docs/USER_RESEARCH.md, launch notes in docs/GROWTH.md (2026-12-13)
- [x] T9 local pre-release verification (no container runtime available → Linux/Windows only via CI after B1) (2026-12-13)
- [x] T7 performance: 5k images / 1M dets in 30 s, 0.8 GB (AP indexing fix, identical results) (2026-12-13)
- [x] T3 `--markdown` summary (escaped user text, size buckets, gates); tests incl. injection cases. Review in T8 (2026-12-13)
- [x] T2 size buckets: recall/FP diff by COCO size, overall + per class, JSON + HTML panel; hand-checked test. Not Codex-reviewed yet → include in T8 (2026-12-13)
- [x] T1 release workflow (`release.yml`, tag/version check, wheel test, trusted publishing); structural tests; actionlint in CI — actionlint itself unverified until B1 (2026-12-13)
- [x] MVP core, tests (pycocotools parity), HTML report, demo, CI workflow, docs (2026-12-13)
- [x] Codex reviews R1–R3 handled (docs/REVIEWS.md)
