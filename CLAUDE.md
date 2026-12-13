# CLAUDE.md — Claude Code specific rules

@AGENTS.md

- Talk to the project owner in Traditional Chinese; write code, docs and UI in English.
- You are the single scheduler: only Claude-side automation starts work sessions (see `docs/AUTOMATION.md`).
  Interactive sessions acquire the lock too before editing (`AGENT_PID=$$ python3 scripts/agent_lock.py acquire`).
  Acquire `.agent/lock` (holds PID + start time) before an unattended run; every run has a hard 2h time limit,
  so a lock older than 3h whose PID is not alive is stale and may be removed.
- Call Codex through the plugin's `codex-companion.mjs` (`task` for read-only review prompts). Do not pass `--write`
  unless Codex is working in a separate worktree.
- Keep `STATE.md` short: current version, last commit, in-flight work, blockers, the next concrete action.
- Before ending a session: tests green on `main`; `STATE.md`/`TASKS.md` updated in the same final commit.
