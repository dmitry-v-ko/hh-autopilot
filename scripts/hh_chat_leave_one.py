#!/usr/bin/env python3
"""Leave ONE HH chat through the real UI (menu -> Leave the chat -> confirm).

Usage: hh_chat_leave_one.py <chat_id> [vacancy] [company]

Runs under the same chats lease as the scheduled preflight, so it can never
collide with discovery/apply runs. Records the chat in state["left"] so the
scheduled job does not report it again.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hh_chats_preflight as P  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: hh_chat_leave_one.py <chat_id> [vacancy] [company]")
        return 2
    chat_id = str(sys.argv[1]).strip()
    vacancy = sys.argv[2] if len(sys.argv) > 2 else ""
    company = sys.argv[3] if len(sys.argv) > 3 else ""

    lease = None
    token = ""
    for attempt in range(4):
        lease = P.run(
            [sys.executable, str(P.LEASE_HELPER), "acquire", "chats",
             "--ttl", "900", "--max-commands", "30"]
        )
        token = (lease.stdout or "").strip().splitlines()[-1].strip() if (lease.stdout or "").strip() else ""
        if lease.returncode == 0 and token:
            break
        if attempt < 3:
            time.sleep(20)
    if not token:
        print("DEFERRED_BROWSER_BUSY")
        print(json.dumps({"wakeAgent": False}))
        return 75

    try:
        wd = P.run([str(P.WATCHDOG)], timeout=300)
        print(f"watchdog rc={wd.returncode}")
        if wd.returncode != 0:
            print((wd.stdout or "")[-400:])
            print("HH_CHAT_LEAVE_AUTH_FAILED")
            return 3

        ok, detail = P.ui_leave(chat_id)
        print(f"HH_CHAT_LEAVE chat={chat_id} ok={ok} detail={detail}")
        if not ok:
            return 4

        state = P.load_state()
        state["left"][chat_id] = {
            "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reason": os.getenv("HH_LEAVE_REASON", "user_request"),
            "vacancy": vacancy,
            "company": company,
            "last_message": "closed by explicit user request",
            "by": "user_request",
        }
        P.save_state(state)
        print(f"HH_CHAT_LEAVE_STATE_SAVED left={len(state['left'])}")
        return 0
    finally:
        P.run([sys.executable, str(P.LEASE_HELPER), "release", token], timeout=60)


if __name__ == "__main__":
    sys.exit(main())
