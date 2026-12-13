# Tasks (highest priority first; "done when" is the acceptance test)

## Blocked on owner (one-time account steps)
- [ ] **B1 GitHub repo** — needs `gh` CLI installed + `gh auth login`, or the owner creates an empty public repo
  and adds the remote. Done when: `git remote -v` shows it and `main` is pushed; CI green on 3 OSes.
- [ ] **B2 PyPI** — owner creates a PyPI account and configures Trusted Publishing for the repo
  (no tokens in repo). Done when: `pip install visiondiff` works from PyPI.

## Ready
1. [ ] **T4 GitHub Action** — composite action wrapping `visiondiff compare` + job summary. Done when: example workflow in docs runs on the demo.
2. [ ] **T5 YOLO txt importer** — read Ultralytics-style `labels/*.txt` (class cx cy w h [conf]) + image sizes, no Ultralytics dependency. Done when: round-trip tests.
3. [ ] **T6 Exporter walkthroughs** — docs: get COCO results JSON from torchvision, ONNX Runtime, Ultralytics (`save_json`). Done when: each snippet executed or explicitly marked untested.
4. [ ] **T7 Performance check** — time on COCO-val-sized synthetic data (5k images, 500k dets); document. Done when: numbers in docs/TESTING.md.
5. [ ] **T8 Pre-release Codex review + v0.1.0 tag** — after B1; must verify R5 fixes (D5) and review T1 release workflow, T2 size buckets, T3 Markdown escaping. Done when: RELEASE_CHECKLIST all ticked, no open P0/P1.

## Done
- [x] T3 `--markdown` summary (escaped user text, size buckets, gates); tests incl. injection cases. Review in T8 (2026-12-13)
- [x] T2 size buckets: recall/FP diff by COCO size, overall + per class, JSON + HTML panel; hand-checked test. Not Codex-reviewed yet → include in T8 (2026-12-13)
- [x] T1 release workflow (`release.yml`, tag/version check, wheel test, trusted publishing); structural tests; actionlint in CI — actionlint itself unverified until B1 (2026-12-13)
- [x] MVP core, tests (pycocotools parity), HTML report, demo, CI workflow, docs (2026-12-13)
- [x] Codex reviews R1–R3 handled (docs/REVIEWS.md)
