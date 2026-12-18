#!/usr/bin/env python3
"""Backpressure gate for the HH Favorites queue.

Discovery exists to feed Favorites; the apply cron drains them at a bounded
rate (one vacancy per slot, and a captcha-gated vacancy needs two attempts
before it parks). While the queue is longer than the apply cron can drain, new
Favorites only bury the ones already waiting, so discovery must stop producing
until the backlog falls back below the low mark.

The backlog is read from the inventory that hh_reconcile_favorites.py writes on
every apply slot, so this decision needs no browser and no lease.

Exit codes: 0 = discovery may run, 3 = discovery must pause, 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = "/data/.hermes/profiles/orchestrator"
STATE = os.path.join(ROOT, "state")
INVENTORY = os.path.join(STATE, "hh_favorites_inventory.json")
GATE_STATE = os.path.join(STATE, "hh_discovery_gate.json")

# Categories that the apply cron still has to work through.
QUEUED = ("actionable", "actionable_retry")
HIGH_WATER = 18
LOW_WATER = 10
STALE_HOURS = 8.0


def read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_json(path: str, payload: dict) -> None:
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="discovery", choices=["discovery", "apply"])
    parser.add_argument("--high-water", type=int, default=HIGH_WATER)
    parser.add_argument("--low-water", type=int, default=LOW_WATER)
    parser.add_argument("--stale-hours", type=float, default=STALE_HOURS)
    args = parser.parse_args()

    inventory = read_json(INVENTORY)
    items = inventory.get("items") if isinstance(inventory.get("items"), list) else None
    counts: dict[str, int] = {}
    for item in items or []:
        key = str(item.get("category") or "unknown")
        counts[key] = counts.get(key, 0) + 1
    backlog = sum(counts.get(key, 0) for key in QUEUED)

    age_hours = None
    stamp = inventory.get("updated_at")
    if stamp:
        try:
            seen = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            if seen.tzinfo is None:
                seen = seen.replace(tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - seen).total_seconds() / 3600.0
        except ValueError:
            age_hours = None

    gate = read_json(GATE_STATE)
    paused = bool(gate.get("paused"))
    detail = " ".join(f"{key}={value}" for key, value in sorted(counts.items()))

    verdict = "go"
    reason = "GATE_OK"
    if items is None:
        verdict, reason = "pause", "GATE_STALE inventory_missing"
    elif age_hours is None or age_hours > args.stale_hours:
        verdict, reason = "pause", f"GATE_STALE inventory_age_h={age_hours and round(age_hours, 1)}"
    elif paused and backlog > args.low_water:
        verdict, reason = "pause", f"GATE_HOLD backlog={backlog}>low={args.low_water}"
    elif not paused and backlog >= args.high_water:
        verdict, reason = "pause", f"GATE_TRIP backlog={backlog}>=high={args.high_water}"
    elif paused:
        reason = f"GATE_RESUME backlog={backlog}<=low={args.low_water}"

    now_paused = verdict == "pause"
    if now_paused != paused or reason.startswith(("GATE_TRIP", "GATE_RESUME", "GATE_STALE")):
        write_json(
            GATE_STATE,
            {
                "paused": now_paused,
                "reason": reason,
                "backlog": backlog,
                "counts": counts,
                "updated_at": now_iso(),
            },
        )

    if args.mode == "apply":
        print(f"HH_QUEUE_BACKLOG backlog={backlog} {detail}".strip())
        return 0

    print(f"HH_BACKLOG_GATE {reason} backlog={backlog} {detail}".strip())
    # Discovery never pauses for backlog (owner rule 2026-11-24). The verdict is
    # printed for observability only; search always scans and queues. The apply
    # path is the one that must drain, and the stale_favorite_expired sweep plus
    # reconcile bound the tail. Returning 3 here starves the queue and hides an
    # apply slot that is not consuming.
    if now_paused:
        print(f"HH_DISCOVERY_GATE_OBSERVED {reason} (not blocking)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
