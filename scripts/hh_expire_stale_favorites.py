#!/usr/bin/env python3
"""Expire stale HH Favorites so the apply cron only works on fresh vacancies.

Selection is newest-first on purpose: a vacancy answers best in the first days,
so the run must spend its single slot on the freshest card. The cost of that
policy is starvation of everything behind the head, which is what used to pile
up. Instead of applying to old vacancies, they are expired: once the vacancy id
of a Favorite falls more than --span ids behind the newest Favorite, nobody is
going to answer it anyway, and it is written as a terminal `skipped` ledger row
so hh_reconcile_favorites.py removes it from native Favorites on the next slot.

HH vacancy ids grow with publication time. The span is deliberately wide: at the
observed 35k-70k ids/day it means the entry is 2-4 weeks old, so a fresh card can
never be expired by accident.

Runs off the inventory hh_reconcile_favorites.py just wrote, so it needs no
browser and no lease. Dry run unless --apply is given.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
INVENTORY = ROOT / "state" / "hh_favorites_inventory.json"
LEDGER = ROOT / "application-log.json"
AUDIT = ROOT / "skills" / "hh-job-search" / "hh-apply" / "scripts" / "audit_log.py"
QUEUED = {"actionable", "actionable_retry"}
MAX_INVENTORY_AGE_H = 3.0


def already_expired() -> set:
    """Ids already written as expired, so a rerun inside the inventory window does not duplicate rows."""
    try:
        rows = json.loads(LEDGER.read_text(encoding="utf-8"))["applications"]
    except (OSError, ValueError, KeyError):
        return set()
    return {
        str(row.get("vacancy_id"))
        for row in rows
        if row.get("reason") == "stale_favorite_expired"
    }


def load_inventory() -> dict:
    try:
        return json.loads(INVENTORY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--span", type=int, default=1_000_000)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    inventory = load_inventory()
    items = inventory.get("items")
    if not isinstance(items, list) or not items:
        print("HH_STALE_EXPIRE SKIPPED no_inventory")
        return 0

    stamp = str(inventory.get("updated_at") or "")
    try:
        seen = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=timezone.utc)
        age_h = (datetime.now(timezone.utc) - seen).total_seconds() / 3600.0
    except ValueError:
        age_h = None
    if age_h is None or age_h > MAX_INVENTORY_AGE_H:
        print(f"HH_STALE_EXPIRE SKIPPED inventory_age_h={age_h and round(age_h, 1)}")
        return 0

    queued = []
    for item in items:
        if str(item.get("category")) not in QUEUED:
            continue
        try:
            queued.append((int(item["id"]), item))
        except (KeyError, TypeError, ValueError):
            continue
    if not queued:
        print("HH_STALE_EXPIRE SKIPPED no_queued_items")
        return 0

    newest = max(vacancy_id for vacancy_id, _ in queued)
    cutoff = newest - args.span
    expired = already_expired()
    stale = [
        (vid, item)
        for vid, item in queued
        if vid < cutoff and str(vid) not in expired
    ]

    if not stale:
        print(f"HH_STALE_EXPIRE none newest={newest} cutoff={cutoff} queued={len(queued)}")
        return 0

    print(f"HH_STALE_EXPIRE {'applied' if args.apply else 'would_expire'} count={len(stale)} newest={newest} cutoff={cutoff} queued={len(queued)}")
    for vacancy_id, item in sorted(stale):
        title = str(item.get("title") or "")
        print(f"  {vacancy_id}\t{title[:80]}")
        if not args.apply:
            continue
        payload = {
            "vacancy_id": str(vacancy_id),
            "title": title,
            "vacancy_url": f"https://hh.ru/vacancy/{vacancy_id}",
            "status": "skipped",
            "submission_confirmed": False,
            "reason": "stale_favorite_expired",
        }
        result = subprocess.run(
            [sys.executable, str(AUDIT), "--json", json.dumps(payload, ensure_ascii=False)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"  AUDIT_FAILED {vacancy_id} {(result.stderr or result.stdout).strip()[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
