# STATE (minimal resume state — keep short)

- **Version**: 0.1.0 (unreleased). Branch `main`; all work committed. `make check` green (65 tests, 97% cov).
- **Verified**: macOS arm64 Python 3.11 (dev) + 3.9 (clean wheel install). Linux/Windows not yet run.
- **Remote**: none yet → blocked on B1 (see TASKS.md). Nothing published anywhere; no posts made.
- **Reviews**: R1–R5 done (round cap reached). R5 fixes + T1/T2/T3 (unreviewed) go to pre-release review T8 (D5).
- **Automation**: scheduled task `visiondiff-autopilot` (daily 10:03) ran unattended end-to-end on 2026-12-13.
- **Stars**: n/a (not public).
- **Next action**: T4 (GitHub Action, uses `--markdown`). Check whether B1 is resolved first (`git remote -v`, `gh`).

## Run log (one line per unattended run)
- 2026-12-13 interactive bootstrap session: MVP built and reviewed.
- 2026-12-13 autopilot: T1 release workflow, T2 size buckets, T3 `--markdown` summary; `make check` green (65 tests); B1/B2 still blocked (no remote, no `gh`); next: T4.
