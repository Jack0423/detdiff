# STATE (minimal resume state — keep short)

- **Version**: 0.3.0 (YOLO txt input) on PyPI and GitHub; install verified, release assets = PyPI hashes. `main` also has
  unreleased first-run fixes (PR #4) and the U4 message (CHANGELOG "Unreleased"): ship them with the next user-visible change. Phase: A2 growth + A3
  review tracks. `make check` green (232 tests). Repo: https://github.com/Jack0423/detdiff.
- **CI**: GitHub Actions green on ubuntu/macOS/windows, py3.9–3.13 (3.11/3.12 on ubuntu only, since 2026-12-16). Live demo: https://jack0423.github.io/detdiff/
- **Reviews**: T8, REL-1/2 (0.1.0); A2-1 (case-study challenge); PR1 ×3 (no P0/P1, merged); REL020 ×3 → paused; REL020b ×3 → paused (D11); REL020c ×2 (package scope, A3) → no P0/P1; REL030 ×3 (0.3.0, both tracks) → no P0/P1; U1 ×2 (PR #4) → no P0/P1; C3 ×3 (PR #5) → no P0/P1.
- **Owner**: nothing pending. Optional B3 (own-words launch posts) is never a dependency (A2). PyPI approvals only.
- **Releases**: docs/RELEASE_CHECKLIST.md "Release procedure"; agent tags, owner approves the `pypi` deployment.
- **Process now public**: major changes go branch → PR → Codex review → green CI → merge.
- **Automation**: `visiondiff-autopilot` daily 10:03 (task id keeps the old name); shares `.agent/lock`.
- **Stars**: 0 (2026-12-22). Views 42 (12 uniq), none since 12-17; pypistats 314 downloads/month (mirrors/CI included).
- **Next action**: release 0.3.1 (TASKS.md R031: PR #4 + U4, Codex must review U4); rest of R1; weekly metrics due 2026-12-29.
- **Local note**: the global Ultralytics settings file has a stale `runs_dir` (old project path); set `YOLO_CONFIG_DIR` to a
  scratch directory before running `yolo`. `.cache/ultra/bin/yolo` has a stale interpreter path: run `.cache/ultra/bin/python .cache/ultra/bin/yolo`.
  C3 evidence is in `.cache/int8/` (gitignored). macOS CI runners were short on 2026-12-22 (jobs cancelled after 15 min unstarted): re-run.

## Run log (one line per run)
- 2026-12-13 interactive bootstrap session: MVP built and reviewed.
- 2026-12-13 autopilot: T1 release workflow, T2 size buckets, T3 `--markdown` summary; 65 tests.
- 2026-12-13 interactive: Amendment A1; T7–T10, T6a; T8 review ×3 → no P0/P1; 74 tests.
- 2026-12-13 interactive: repo created; CI found Windows cp1252 crash (fixed); rename to detdiff; REL-1/2 reviews; public; v0.1.0 GitHub release.
- 2026-12-13 interactive: PYPI_PUBLISH on; owner approved; detdiff 0.1.0 on PyPI; clean install py3.9/3.11 + demo OK; release assets = PyPI hashes; README PyPI install/badges.
- 2026-12-13 interactive: Amendment A2 adopted; C1 torchvision case study (+CI fixture tests), C2 Ultralytics guide verified + ONNX case study; PR#1 (id check, class ranking) merged after 3 Codex rounds; 0.2.0 release paused after REL020 round 3 (D10); 94 tests.
- 2026-12-14 autopilot + interactive: REL020b ×3 (guide fixes, verbatim snippet tests); release still paused (D11); metrics; 101 tests.
- 2026-12-14 interactive: folder rename fixed (.venv, scheduled task); Amendment A3 adopted (D12); REL020c ×2 no P0/P1; owner approved; detdiff 0.2.0 on PyPI, install verified, GitHub release created.
- 2026-12-15 autopilot: E1 evidence review (D13) → YOLO txt input, PR #3, REL030 ×3, verified on real Ultralytics output; DG1 closed; v0.3.0 tagged, waiting for PyPI approval; metrics; 224 tests.
- 2026-12-16 autopilot: 0.3.0 verified on PyPI + GitHub release (R030); U1 first-run/listing fixes, PR #4, 2 Codex rounds, merged; repo homepage + 3 topics; R1 first pass → C3; metrics; 228 tests.
- 2026-12-22 autopilot: C3 INT8 case study + example (PR #5, 3 Codex rounds); U4 no-detections message; R1 second pass; metrics; 232 tests.
