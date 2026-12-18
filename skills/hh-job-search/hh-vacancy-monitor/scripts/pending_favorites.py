#!/usr/bin/env python3
"""Durable FIFO queue for HH vacancies qualified for Favorites."""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from datetime import datetime, timezone


DEFAULT_STORE = Path(
    "/data/.hermes/profiles/orchestrator/state/hh_pending_favorites.json"
)
DEFAULT_LEDGER = Path(
    "/data/.hermes/profiles/orchestrator/application-log.json"
)


def parse_args(argv: list[str]) -> tuple[Path, str, list[str]]:
    args = argv[1:]
    store = DEFAULT_STORE
    if len(args) >= 2 and args[0] == "--store":
        store = Path(args[1])
        args = args[2:]
    if not args:
        raise SystemExit(
            "usage: pending_favorites.py [--store PATH] "
            "list|ids|count|add-file FILE|remove ID...|prune-ledger [LEDGER]"
        )
    return store, args[0], args[1:]


def load_unlocked(store: Path) -> list[dict]:
    if not store.exists() or store.stat().st_size == 0:
        return []
    data = json.loads(store.read_text(encoding="utf-8"))
    rows = data.get("items", []) if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise SystemExit(f"invalid pending queue: {store}")
    return rows


def normalize(raw: dict) -> dict:
    vacancy_id = str(raw.get("id") or raw.get("vacancy_id") or "").strip()
    if not vacancy_id.isdigit():
        raise SystemExit(f"invalid vacancy id: {vacancy_id!r}")
    score = int(raw.get("score", 0))
    if not 0 <= score <= 5:
        raise SystemExit(f"invalid score for {vacancy_id}: {score}")
    title = " ".join(str(raw.get("title") or "").split())
    if not title:
        raise SystemExit(f"missing title for {vacancy_id}")
    return {
        "id": vacancy_id,
        "title": title,
        "score": score,
        "profile": str(raw.get("profile") or raw.get("matched_profile") or "none"),
        "url": str(raw.get("url") or f"https://hh.ru/vacancy/{vacancy_id}"),
        "source": str(raw.get("source") or ""),
        "queued_at": str(
            raw.get("queued_at")
            or datetime.now(timezone.utc).isoformat()
        ),
    }


def write_unlocked(store: Path, rows: list[dict]) -> None:
    store.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {"version": 1, "items": rows}, ensure_ascii=False, indent=2
    ) + "\n"
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=store.parent, prefix=store.name + ".", delete=False
    ) as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
        tmp = Path(handle.name)
    os.replace(tmp, store)


def update(store: Path, operation) -> tuple[list[dict], int]:
    lock_path = store.with_name(store.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        rows = load_unlocked(store)
        rows, changed = operation(rows)
        if changed:
            write_unlocked(store, rows)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return rows, changed


def read(store: Path) -> list[dict]:
    lock_path = store.with_name(store.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_SH)
        rows = load_unlocked(store)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return rows


def ledger_terminal_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("applications", []) if isinstance(data, dict) else data
    terminal = {"submitted", "already_applied", "already_applied_on_hh"}
    return {
        str(row.get("vacancy_id"))
        for row in rows
        if str(row.get("status") or "") in terminal
        or bool(row.get("submission_confirmed"))
    }


def main(argv: list[str]) -> int:
    store, command, args = parse_args(argv)

    if command in {"list", "ids", "count"}:
        rows = read(store)
        if command == "list":
            print(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
        elif command == "ids":
            print("\n".join(row["id"] for row in rows))
        else:
            print(len(rows))
        return 0

    if command == "add-file" and len(args) == 1:
        data = json.loads(Path(args[0]).read_text(encoding="utf-8"))
        if isinstance(data, dict) and "items" in data:
            incoming = data["items"]
        elif isinstance(data, list):
            incoming = data
        elif isinstance(data, dict):
            if data.get("status") == "no_qualifying" and not data.get("records"):
                # empty checkpoint: a completed scan that produced no qualifying
                # vacancy. Nothing to queue; report and leave the queue untouched.
                print(json.dumps({"added": 0, "pending": len(read(store)),
                                  "note": "empty checkpoint ignored"}))
                return 0
            # checkpoint outbox holds exactly one fully scored record
            incoming = [data]
        else:
            incoming = None
        if not isinstance(incoming, list):
            raise SystemExit("add-file expects a JSON list, {items:[...]} or one record")
        normalized = [normalize(row) for row in incoming]

        def add(rows: list[dict]) -> tuple[list[dict], int]:
            known = {row["id"] for row in rows}
            additions = [row for row in normalized if row["id"] not in known]
            return rows + additions, len(additions)

        rows, changed = update(store, add)
        print(json.dumps({"added": changed, "pending": len(rows)}))
        return 0

    if command == "remove" and args:
        remove_ids = set(args)
        if any(not value.isdigit() for value in remove_ids):
            raise SystemExit("remove expects numeric vacancy IDs")

        def remove(rows: list[dict]) -> tuple[list[dict], int]:
            kept = [row for row in rows if row["id"] not in remove_ids]
            return kept, len(rows) - len(kept)

        rows, changed = update(store, remove)
        print(json.dumps({"removed": changed, "pending": len(rows)}))
        return 0

    if command == "prune-ledger" and len(args) <= 1:
        terminal_ids = ledger_terminal_ids(Path(args[0]) if args else DEFAULT_LEDGER)

        def prune(rows: list[dict]) -> tuple[list[dict], int]:
            kept = [row for row in rows if row["id"] not in terminal_ids]
            return kept, len(rows) - len(kept)

        rows, changed = update(store, prune)
        print(json.dumps({"pruned": changed, "pending": len(rows)}))
        return 0

    raise SystemExit(f"invalid command or arguments: {command} {' '.join(args)}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
