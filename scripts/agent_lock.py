#!/usr/bin/env python3
"""Mutual-exclusion lock for unattended agent runs.

usage: agent_lock.py acquire|release|status
acquire exits 0 if the lock was taken, 3 if another live run holds it.
A lock is stale (and replaced) only if older than 3h AND its PID is gone; runs are limited to 2h.
Every action is appended to .agent/runs.log for auditing.
"""

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / ".agent" / "lock"
LOG = ROOT / ".agent" / "runs.log"
STALE_S = 3 * 3600


def log(msg: str) -> None:
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {msg}\n")


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    pid = int(os.environ.get("AGENT_PID", os.getppid()))
    if cmd == "acquire":
        if LOCK.exists():
            info = json.loads(LOCK.read_text() or "{}")
            age = time.time() - info.get("t", 0)
            if age < STALE_S or alive(int(info.get("pid", 0))):
                log(f"acquire REFUSED (held by pid {info.get('pid')}, age {int(age)}s)")
                print(f"locked by pid {info.get('pid')} for {int(age)}s")
                return 3
            log(f"stale lock removed (pid {info.get('pid')}, age {int(age)}s)")
        LOCK.parent.mkdir(exist_ok=True)
        LOCK.write_text(json.dumps({"pid": pid, "t": time.time()}))
        log(f"acquire OK pid {pid}")
        print("acquired")
        return 0
    if cmd == "release":
        LOCK.unlink(missing_ok=True)
        log(f"release pid {pid}")
        print("released")
        return 0
    print(LOCK.read_text() if LOCK.exists() else "unlocked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
