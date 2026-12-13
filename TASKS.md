# Tasks (highest priority first; "done when" is the acceptance test)

## Blocked on owner (one-time account steps)
- [ ] **B1 GitHub repo** — needs `gh` CLI installed + `gh auth login`, or the owner creates an empty public repo
  and adds the remote. Done when: `git remote -v` shows it and `main` is pushed; CI green on 3 OSes.
- [ ] **B2 PyPI** — owner creates a PyPI account and configures Trusted Publishing for the repo
  (no tokens in repo). Done when: `pip install visiondiff` works from PyPI.

## Ready — v0.1.0 release prep (scope FROZEN, Amendment A1)
1. [ ] **T9 Local pre-release verification** — clean-venv installs (wheel + sdist) on Python 3.9 and 3.11, every README
   command run verbatim, wheel/sdist content audit (no secrets/private paths), exit codes checked from a shell,
   Linux run if a local container runtime exists. Done when: results recorded in docs/TESTING.md.
2. [ ] **T7 Performance check** — COCO-val-sized synthetic data (5k images, ~500k dets); document runtime/memory.
   Done when: numbers + environment in docs/TESTING.md (a release blocker only if unusably slow).
3. [ ] **T10 User & channel research** — who has this problem, where they talk, which channels allow an author post.
   Done when: docs/USER_RESEARCH.md with sources + launch drafts in docs/GROWTH.md (drafts only, nothing posted).
4. [ ] **T8 Pre-release Codex review** — covers R5 fixes (D5), T1 release workflow, T2 size buckets, T3 Markdown
   escaping, T9 findings. Done when: no open P0/P1 recorded in docs/REVIEWS.md.
5. [ ] **T11 Tag v0.1.0** — after B1 (+B2 for PyPI) and T8. Done when: RELEASE_CHECKLIST all ticked.

## Deferred to v0.2 (only with user evidence; do NOT start before v0.1.0 is public)
- T4 GitHub Action wrapper · T5 YOLO txt importer · T6 exporter walkthroughs (T6 may be done as docs-only if research shows it is the main adoption barrier)

## Done
- [x] T3 `--markdown` summary (escaped user text, size buckets, gates); tests incl. injection cases. Review in T8 (2026-12-13)
- [x] T2 size buckets: recall/FP diff by COCO size, overall + per class, JSON + HTML panel; hand-checked test. Not Codex-reviewed yet → include in T8 (2026-12-13)
- [x] T1 release workflow (`release.yml`, tag/version check, wheel test, trusted publishing); structural tests; actionlint in CI — actionlint itself unverified until B1 (2026-12-13)
- [x] MVP core, tests (pycocotools parity), HTML report, demo, CI workflow, docs (2026-12-13)
- [x] Codex reviews R1–R3 handled (docs/REVIEWS.md)
