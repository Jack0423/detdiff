# Automation (single scheduler: Claude Code desktop scheduled task)

## Mechanism
- **Disabled since 2026-12-29 (D14).** The setup below describes how it worked.
- One local scheduled task in the Claude desktop app, id `visiondiff-autopilot`, daily at 10:00 local time.
- It runs only while the app is open and the computer is awake; a missed run executes at next launch
  (runs >7 days late are skipped). **This is not a fully unattended server** — if the machine is off, nothing runs.
- Codex is never scheduled separately; Claude calls it for reviews inside a run (no duplicate schedulers).

## Each run (bounded)
1. `python3 scripts/agent_lock.py acquire` — exit 3 means another run is active → stop immediately.
2. Follow AGENTS.md resume procedure; do at most 3 tasks from TASKS.md or ~2h, whichever comes first.
3. `make check` must be green before every commit. Releases follow docs/RELEASE_CHECKLIST.md "Release procedure":
   the agent may tag after a reviewed, green release PR; PyPI publishing always waits for the owner's deployment approval.
4. Update STATE.md (incl. a one-line run entry) and commit; `python3 scripts/agent_lock.py release`.
5. If usage limits are hit: commit what is green, write the blocker to STATE.md, release lock, stop. No retries.
6. If nothing valuable is unblocked: record "idle" in STATE.md and stop without creating changes.

## Coordination with interactive sessions
Interactive (owner-started) sessions take the same lock before editing. A scheduled run that finds the lock held
stops immediately, so the two never edit concurrently.

## Audit
- `.agent/runs.log` (local, gitignored): lock acquire/refuse/release with timestamps.
- Run history: the desktop app's task Runs pane; git log of STATE.md.

## Stop conditions
Owner pauses or deletes the task; goal reached (directive §22 → maintenance mode, lower frequency).

## Verification log
- 2026-12-13: task created (daily 10:03 local). Manual "run now" dispatched a session → **trigger verified**.
  The run stopped at `needs_input` before acquiring the lock: the task runs in the app's default permission mode
  and waits for approval of its first shell command. **Owner action needed once**: open the task in the desktop
  app (Scheduled → "VisionDiff 自動續作（每日）"), approve the tool prompts in that run (approvals are stored on the
  task) or set its permission mode. Until then, runs will not progress unattended.
- 2026-12-13 15:58–16:02: first unattended run completed end-to-end (lock acquire/release logged; T1–T3 committed,
  65 tests green). Permission prompts were resolved in the app before this run.
