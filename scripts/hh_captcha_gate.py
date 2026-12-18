#!/usr/bin/env python3
"""Session-level captcha brake for the HH apply path.

Evidence (application-log.json, 2026-11-13..21): a captcha is not tied to a
particular vacancy (20 vacancies captcha'd and then submitted fine, up to 4
captchas in a row) and not to burst timing (11% captcha at <=35 min gaps vs
10% at >2 h). It is self-reinforcing: after 0 captchas the next attempt
captchas 5% of the time, after 1 captcha 48%, after 2 in a row 61%. So the
cheap move is not to retry immediately but to let the session cool down; each
attempt inside a hot window both wastes a slot and keeps the risk score up.

Exit codes:
  0  allowed  (stdout ALLOW [ROTATE_SESSION])
 20  paused   (stdout CAPTCHA_QUIET remaining=<minutes> streak=<n>)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
LEDGER = Path(os.environ.get("HH_CAPTCHA_LEDGER", ROOT / "application-log.json"))
STATE_DIR = Path(os.environ.get("HH_CAPTCHA_STATE_DIR", ROOT / "state"))
STATE = STATE_DIR / "hh_captcha_gate.json"

# minutes to stay quiet after a streak of captcha attempts
COOLDOWN = {1: 90, 2: 240}
COOLDOWN_HARD = 720  # 3+ consecutive captchas: rest of the day
ROTATE_AFTER_CAPTCHA_HOURS = 36  # rotate once when resuming a captcha window
ROTATE_MIN_INTERVAL_HOURS = 6


def parse_ts(value: str) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def is_captcha(row: dict) -> bool:
    blob = json.dumps(row, ensure_ascii=False).lower()
    return "captcha" in blob or "not a robot" in blob or "подтвердите, что вы не робот" in blob


def main() -> int:
    now = datetime.now(timezone.utc)
    try:
        rows = json.loads(LEDGER.read_text(encoding="utf-8")).get("applications", [])
    except (OSError, ValueError) as exc:  # unreadable ledger: never block on it
        print(f"ALLOW gate_unavailable={exc}")
        return 0

    attempts = [
        row
        for row in rows
        if row.get("status") in ("submitted", "retry", "blocked") and parse_ts(row.get("timestamp"))
    ]
    attempts.sort(key=lambda row: parse_ts(row["timestamp"]))

    streak = 0
    last_captcha = None
    last_submit = None
    for row in reversed(attempts):
        if row.get("status") == "submitted":
            last_submit = parse_ts(row["timestamp"])
            break
        if is_captcha(row):
            streak += 1
            if last_captcha is None:
                last_captcha = parse_ts(row["timestamp"])
        elif row.get("status") == "retry":
            # a retry that was not a captcha (lease, resume visibility) still
            # breaks the captcha chain: the session was not challenged.
            break

    if streak == 0 or last_captcha is None:
        print("ALLOW streak=0")
        return 0

    cooldown = COOLDOWN.get(streak, COOLDOWN_HARD)
    resume_at = last_captcha + timedelta(minutes=cooldown)
    if now < resume_at:
        remaining = int((resume_at - now).total_seconds() // 60) + 1
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(
            json.dumps(
                {
                    "updated_at": now.isoformat(),
                    "decision": "paused",
                    "streak": streak,
                    "last_captcha": last_captcha.isoformat(),
                    "resume_at": resume_at.isoformat(),
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"CAPTCHA_QUIET remaining={remaining} streak={streak} resume_at={resume_at.isoformat()}")
        return 20

    rotate = False
    if (now - last_captcha) < timedelta(hours=ROTATE_AFTER_CAPTCHA_HOURS):
        try:
            previous = json.loads(STATE.read_text(encoding="utf-8"))
            rotated_at = parse_ts(previous.get("rotated_at"))
        except (OSError, ValueError):
            rotated_at = None
        if rotated_at is None or (now - rotated_at) > timedelta(hours=ROTATE_MIN_INTERVAL_HOURS):
            rotate = True

    STATE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": now.isoformat(),
        "decision": "allow",
        "streak": streak,
        "last_captcha": last_captcha.isoformat(),
        "last_submit": last_submit.isoformat() if last_submit else None,
        "rotated_at": now.isoformat() if rotate else None,
    }
    STATE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ALLOW streak=%d ROTATE_SESSION" % streak if rotate else "ALLOW streak=%d" % streak)
    return 0


if __name__ == "__main__":
    sys.exit(main())
