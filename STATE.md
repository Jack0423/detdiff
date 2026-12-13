# STATE (minimal resume state — keep short)

- **Version**: 0.1.0 (unreleased), **feature scope frozen** (DIRECTIVE Amendment A1). Branch `main`; all committed.
  `make check` green (74 tests, ~98% cov).
- **Release readiness**: code-complete; T8 Codex pre-release review passed (no P0/P1 in code, docs/REVIEWS.md T8-3).
  Local verification done (docs/TESTING.md). Not yet run: Linux/Windows CI, PyPI publishing.
- **Blocked on owner**: B1 GitHub repo (+ `gh` login), B2 PyPI trusted publisher, GitHub settings in
  docs/RELEASE_CHECKLIST.md. Then T12 (absolute README image URLs) → T11 tag v0.1.0.
- **Market**: evidence + channels in docs/USER_RESEARCH.md; launch notes in docs/GROWTH.md. Nothing posted.
- **Automation**: `visiondiff-autopilot` daily 10:03; shares `.agent/lock` with interactive sessions.
- **Stars**: n/a (not public).
- **Next action**: if `git remote -v` shows a remote → push, CI, T12, T11. Otherwise **idle** (no new features until
  v0.1.0 is public and users ask; first candidate: YOLO txt importer, D6).

## Run log (one line per run)
- 2026-12-13 interactive bootstrap session: MVP built and reviewed.
- 2026-12-13 autopilot: T1 release workflow, T2 size buckets, T3 `--markdown` summary; `make check` green (65 tests); B1/B2 still blocked (no remote, no `gh`); next: T4.
- 2026-12-13 interactive: Amendment A1 adopted (freeze, review scope, shared lock); T9 local verification, T7 perf (47→30 s), T10 user research, T6a Ultralytics guide, T8 review ×3 → no P0/P1; 74 tests green. Next: owner B1/B2, else idle.
