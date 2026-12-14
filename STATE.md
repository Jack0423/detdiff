# STATE (minimal resume state — keep short)

- **Version**: 0.2.0 on PyPI and GitHub (2026-12-14; category-id check, class ranking by support). Release review
  REL020c (package scope, A3/D12) no P0/P1; clean PyPI install verified py3.9/3.11; release assets = PyPI hashes.
  Phase: A2 growth + A3 review tracks. `make check` green (101 tests). Folder: ~/Documents/DetDiff. Repo: https://github.com/Jack0423/detdiff (public).
- **CI**: GitHub Actions green on ubuntu/macOS/windows × py3.9–3.13. Live demo: https://jack0423.github.io/detdiff/
- **Reviews**: T8, REL-1/2 (0.1.0); A2-1 (case-study challenge); PR1 ×3 (no P0/P1, merged); REL020 ×3 → paused; REL020b ×3 → paused (D11); REL020c ×2 (package scope, A3) → no P0/P1.
- **Owner**: nothing blocking. Optional B3 (own-words launch posts) is never a dependency (A2). PyPI approvals only.
- **Releases**: docs/RELEASE_CHECKLIST.md "Release procedure"; agent tags, owner approves the `pypi` deployment.
- **Process now public**: major changes go branch → PR → Codex review → green CI → merge.
- **Automation**: `visiondiff-autopilot` daily 10:03 (task id keeps the old name); shares `.agent/lock`.
- **Stars**: 0 (2026-12-14). Views/clones 0; pypistats 84 downloads (likely mirrors).
- **Next action**: E1 evidence review (YOLO txt / exporters / GitHub Action); U1; DG1 (guide guards, A3 track).

## Run log (one line per run)
- 2026-12-13 interactive bootstrap session: MVP built and reviewed.
- 2026-12-13 autopilot: T1 release workflow, T2 size buckets, T3 `--markdown` summary; 65 tests.
- 2026-12-13 interactive: Amendment A1; T7–T10, T6a; T8 review ×3 → no P0/P1; 74 tests.
- 2026-12-13 interactive: repo created; CI found Windows cp1252 crash (fixed); rename to detdiff; REL-1/2 reviews; public; v0.1.0 GitHub release.
- 2026-12-13 interactive: PYPI_PUBLISH on; owner approved; detdiff 0.1.0 on PyPI; clean install py3.9/3.11 + demo OK; release assets = PyPI hashes; README PyPI install/badges.
- 2026-12-13 interactive: Amendment A2 adopted; C1 torchvision case study (+CI fixture tests), C2 Ultralytics guide verified + ONNX case study; PR#1 (id check, class ranking) merged after 3 Codex rounds; 0.2.0 release paused after REL020 round 3 (D10); 94 tests.
- 2026-12-14 autopilot + interactive: REL020b ×3 (guide fixes, verbatim snippet tests); release still paused (D11); metrics; 101 tests.
- 2026-12-14 interactive: folder rename fixed (.venv, scheduled task); Amendment A3 adopted (D12); REL020c ×2 no P0/P1; owner approved; detdiff 0.2.0 on PyPI, install verified, GitHub release created.
