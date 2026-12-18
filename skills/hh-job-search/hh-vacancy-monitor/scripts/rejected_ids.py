#!/usr/bin/env python3
"""Deterministic rejected-vacancy ID store for HH discovery."""
from __future__ import annotations

import fcntl
import os
from pathlib import Path
import sys

DEFAULT_PATH = Path("/data/.hermes/profiles/orchestrator/state/hh_rejected_ids.txt")


def path() -> Path:
    return Path(os.environ.get("HH_REJECTED_IDS_FILE", str(DEFAULT_PATH)))


def ids(values: list[str]) -> list[str]:
    normalized = []
    for value in values:
        value = value.strip()
        if not value.isdigit():
            raise SystemExit(f"invalid vacancy id: {value!r}")
        if value not in normalized:
            normalized.append(value)
    return normalized


def read(store: Path) -> set[str]:
    if not store.exists():
        return set()
    return {line.strip() for line in store.read_text().splitlines() if line.strip()}


def add(store: Path, values: list[str]) -> None:
    store.parent.mkdir(parents=True, exist_ok=True)
    with store.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        handle.seek(0)
        existing = {line.strip() for line in handle if line.strip()}
        additions = [value for value in values if value not in existing]
        if additions:
            handle.seek(0, os.SEEK_END)
            handle.write("".join(f"{value}\n" for value in additions))
            handle.flush()
            os.fsync(handle.fileno())
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in {"add", "contains", "filter", "list"}:
        print("usage: rejected_ids.py add|contains|filter|list [vacancy_id ...]", file=sys.stderr)
        return 2
    command = argv[1]
    store = path()
    existing = read(store)
    if command == "list":
        print("\n".join(sorted(existing, key=int)))
        return 0
    values = ids(argv[2:])
    if command == "add":
        add(store, values)
        return 0
    if command == "contains":
        return 0 if values and all(value in existing for value in values) else 1
    print("\n".join(value for value in values if value not in existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
