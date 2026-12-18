#!/usr/bin/env python3
"""Release a browser lease left behind by a finished run.

Why this exists: the preflight that finds work extends its lease and exits,
leaving it for the agent run. When that agent never starts (wake suppressed,
model error, killed run) the lease outlives the slot and the next scheduled
slots are lost to "browser busy" while nothing is actually using the browser.
On 05.12 this silently ate six apply slots in a row; discovery is the same
shape of loss one layer up — a skipped search means no new favorites, no
applications and, days later, no questionnaires.

Rule: a lease is orphaned only when no execution of that lease's own job is
currently running. A live agent run keeps its row in status 'running', so it is
never reaped under itself.

Usage:  python3 hh_lease_reaper.py            # exits 0 always, prints a verdict
Verdicts: REAPER_FREE lease=... | REAPER_KEEP lease=... owner=... | REAPER_REAPED lease=... owner=... age=...s
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

PROFILE = Path(__file__).resolve().parents[1]
EXEC_DB = PROFILE / "cron" / "executions.db"
MIN_AGE = 120  # younger than this is a run that is starting, not a leftover

# (lease file, owner, cron job that must not be running)
LEASES = (
    (Path("/tmp/hermes-hh-browser-lease.json"), "apply", "3be8b015c70f"),
    (Path("/tmp/hermes-hh-browser-lease-discovery.json"), "discovery", "43bfe8e490b0"),
)


def load_lease(path: Path) -> dict | None:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if float(state.get("expires_at", 0)) <= time.time():
        return None
    return state


def running_runs(job_id: str) -> int:
    if not EXEC_DB.exists():
        return 0
    try:
        con = sqlite3.connect(f"file:{EXEC_DB}?mode=ro", uri=True, timeout=5)
        try:
            row = con.execute(
                "select count(*) from executions where job_id=? and status='running'",
                (job_id,),
            ).fetchone()
            return int(row[0] or 0)
        finally:
            con.close()
    except sqlite3.Error as exc:  # never block the pipeline on bookkeeping
        print(f"REAPER_DB_ERROR {exc}", file=sys.stderr)
        return 1  # be conservative: do not reap when we cannot tell


def reap(path: Path, owner: str, job_id: str) -> None:
    tag = path.name.replace("hermes-hh-browser-lease", "lease").replace(".json", "") or "lease"
    state = load_lease(path)
    if not state:
        print(f"REAPER_FREE lease={tag}")
        return
    actual = state.get("owner", "?")
    if actual != owner:
        print(f"REAPER_KEEP lease={tag} owner={actual}")
        return
    age = int(time.time() - float(state.get("acquired_at", time.time())))
    if age < MIN_AGE:
        print(f"REAPER_KEEP lease={tag} owner={owner} age={age}s young")
        return
    if running_runs(job_id) > 0:
        print(f"REAPER_KEEP lease={tag} owner={owner} age={age}s run_active")
        return
    env = dict(os.environ, HH_BROWSER_LEASE_STATE=str(path))
    proc = subprocess.run(
        [sys.executable, str(PROFILE / "scripts" / "hh_browser_lease.py"), "release-active"],
        capture_output=True, text=True, env=env, timeout=30,
    )
    if proc.returncode != 0:
        print(f"REAPER_RELEASE_FAILED lease={tag} {proc.stdout.strip()} {proc.stderr.strip()}",
              file=sys.stderr)
        return
    print(f"REAPER_REAPED lease={tag} owner={owner} age={age}s")


def main() -> int:
    for path, owner, job_id in LEASES:
        reap(path, owner, job_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
