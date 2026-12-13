# CLAUDE.md — Claude Code specific rules

@AGENTS.md

- Talk to the project owner in Traditional Chinese; write code, docs and UI in English.
- You are the single scheduler: only Claude-side automation starts work sessions (see `docs/AUTOMATION.md`).
  Acquire `.agent/lock` before an unattended run; release it at the end; stale after 3h.
- Call Codex through the plugin's `codex-companion.mjs` (`task` for read-only review prompts). Do not pass `--write`
  unless Codex is working in a separate worktree.
- Keep `STATE.md` short: current version, last commit, in-flight work, blockers, the next concrete action.
- Before ending a session: tests green on `main`, `STATE.md` updated, work committed.
