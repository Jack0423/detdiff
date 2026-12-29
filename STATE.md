# STATE (minimal resume state — keep short)

**MAINTENANCE ONLY since 2026-12-29 (D14): schedule disabled; no new features, research or growth work unless the owner asks.**

- **Version**: 0.3.1 merged and tagged (PR #7, v0.3.1), **not published**: the Release run's macOS/py3.9 job got no runner twice (GitHub capacity, no test failure), so build and
  publish were skipped; attempt 3 queued 2026-12-29 16:15. PyPI still has 0.3.0. Phase: A2 growth + A3
  review tracks. `make check` green (234 tests). Repo: https://github.com/Jack0423/detdiff.
- **CI**: GitHub Actions green on ubuntu/macOS/windows, py3.9–3.13 (3.11/3.12 on ubuntu only, since 2026-12-16). Live demo: https://jack0423.github.io/detdiff/
- **Reviews**: T8, REL-1/2 (0.1.0); A2-1 (case-study challenge); PR1 ×3 (no P0/P1, merged); REL020 ×3 → paused; REL020b ×3 → paused (D11); REL020c ×2 (package scope, A3) → no P0/P1; REL030 ×3 (0.3.0, both tracks) → no P0/P1; U1 ×2 (PR #4) → no P0/P1; C3 ×3 (PR #5) → no P0/P1; REL031 ×2 (0.3.1, incl. U4) → no P0/P1.
- **Owner**: once its CI passes, approve the `pypi` deployment of the v0.3.1 Release run: https://github.com/Jack0423/detdiff/actions/runs/52474922944. Optional B3 (own-words launch posts) is never a dependency (A2). PyPI approvals only.
- **Releases**: docs/RELEASE_CHECKLIST.md "Release procedure"; agent tags, owner approves the `pypi` deployment.
- **Process now public**: major changes go branch → PR → Codex review → green CI → merge.
- **Automation**: `visiondiff-autopilot` is disabled (D14; last schedule: Tuesdays 11:03).
- **Stars**: 0 (2026-12-29). Views 18 (4 uniq) in 14 days, one since 12-17; pypistats 346 downloads/month (mirrors/CI included).
- **Next action**: only R031b: if the macOS job was cancelled again, `gh run rerun 52474922944 --failed` (never drop the job from the
  gate); after the owner's approval: install check, GitHub release from the publishing run. Nothing else is planned.
- **Local note**: the global Ultralytics settings file has a stale `runs_dir` (old project path); set `YOLO_CONFIG_DIR` to a
  scratch directory before running `yolo`. `.cache/ultra/bin/yolo` has a stale interpreter path: run `.cache/ultra/bin/python .cache/ultra/bin/yolo`.
  C3 evidence is in `.cache/int8/` (gitignored). macOS CI runners are often short (2026-12-22, 2026-12-29: 10+ min queued): cancel superseded runs, re-run if cancelled.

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
- 2026-12-29 autopilot: 0.3.1 reviewed (REL031 ×2), merged (PR #7) and tagged; Release run blocked by missing macOS runners; U5 box-only COCO GT documented; R1 third pass; metrics; 234 tests.
- 2026-12-29 interactive: maintenance only (D14), schedule disabled, remaining tasks paused.
