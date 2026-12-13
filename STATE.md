# STATE (minimal resume state — keep short)

- **Version**: detdiff 0.1.0 released on GitHub (tag `v0.1.0`) and PyPI (https://pypi.org/project/detdiff/), renamed from VisionDiff (D8). Feature scope
  frozen (Amendment A1). `make check` green (79 tests). Repo: https://github.com/Jack0423/detdiff (public).
- **CI**: GitHub Actions green on ubuntu/macOS/windows × py3.9–3.13. Live demo: https://jack0423.github.io/detdiff/
- **Release reviews**: T8-1..3 and REL-1/REL-2 (Codex): no open P0/P1.
- **Blocked on owner**: B3 launch posts written by the owner (Show HN / Reddit rules).
- **Releases**: docs/RELEASE_CHECKLIST.md "Release procedure"; agent tags, owner approves the `pypi` deployment.
- **Process now public**: major changes go branch → PR → Codex review → green CI → merge.
- **Automation**: `visiondiff-autopilot` daily 10:03 (task id keeps the old name); shares `.agent/lock`.
- **Stars**: 0 at public launch (2026-12-13).
- **Next action**: G6 weekly metrics (incl. PyPI downloads), G7 triage issues. No new features without user evidence (first: YOLO txt, D6).

## Run log (one line per run)
- 2026-12-13 interactive bootstrap session: MVP built and reviewed.
- 2026-12-13 autopilot: T1 release workflow, T2 size buckets, T3 `--markdown` summary; 65 tests.
- 2026-12-13 interactive: Amendment A1; T7–T10, T6a; T8 review ×3 → no P0/P1; 74 tests.
- 2026-12-13 interactive: repo created; CI found Windows cp1252 crash (fixed); rename to detdiff; REL-1/2 reviews; public; v0.1.0 GitHub release.
- 2026-12-13 interactive: PYPI_PUBLISH on; owner approved; detdiff 0.1.0 on PyPI; clean install py3.9/3.11 + demo OK; release assets = PyPI hashes; README PyPI install/badges.
