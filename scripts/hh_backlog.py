"""Очередь улучшений: обёртка для анкет над общей очередью всех навыков.

Файл оставлен ради кронов и привычных команд, но своей копии очереди больше не имеет.
Всё читается и пишется в `state/selfimprove/backlog.jsonl` через `scripts/selfimprove/queue.py`;
у каждой записи есть `skill`, поэтому анкеты и любой следующий процесс живут в одном списке.

  python3 scripts/hh_backlog.py            # открытые, важные сверху
  python3 scripts/hh_backlog.py --all      # вся история
  python3 scripts/hh_backlog.py --close <id> --note "что сделано"
  python3 scripts/hh_backlog.py --drop <id> --note "почему не берём"
  python3 scripts/hh_backlog.py --add "текст" --area script --priority high
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
sys.path.insert(0, str(ROOT / "scripts/selfimprove"))

import queue as queue_mod  # noqa: E402

SKILL = "hh-forms"


def _rows() -> list[dict]:
    """Совместимость: раньше сюда заглядывали другие скрипты."""
    return queue_mod.rows(SKILL)


def show(all_: bool = False) -> int:
    rows = [r for r in queue_mod.rows(SKILL) if all_ or r.get("status") == "open"]
    if not all_:
        rows = queue_mod.open_items(SKILL)
    if not rows:
        print("HH_BACKLOG empty")
        return 0
    for r in rows:
        print(f"[{r.get('id')}] {r.get('status')} {r.get('priority')} {r.get('area')}: "
              f"{r.get('change')}" + (f" — {r.get('note')}" if r.get("note") else ""))
    return 0


def close(rid: str, status: str, note: str) -> int:
    if not queue_mod.close(rid, note, status=status):
        print(f"HH_BACKLOG no_such_id {rid}")
        return 2
    print(f"HH_BACKLOG {rid} -> {status}")
    return 0


def add(change: str, *, area: str = "other", priority: str = "medium", source: str = "intent",
        criterion: str = "", why: str = "", score: float | None = None) -> str | None:
    return queue_mod.add(change, skill=SKILL, area=area, priority=priority, source=source,
                         criterion=criterion, why=why, score=score)


def main(argv: list[str]) -> int:
    def _arg(name: str, default: str = "") -> str:
        return argv[argv.index(name) + 1] if name in argv else default

    if "--add" in argv:
        rid = add(argv[argv.index("--add") + 1], area=_arg("--area", "other"),
                  priority=_arg("--priority", "medium"), source=_arg("--source", "intent"),
                  criterion=_arg("--criterion"), why=_arg("--why"))
        print(f"HH_BACKLOG added {rid}" if rid else "HH_BACKLOG already_there")
        return 0
    if "--close" in argv or "--drop" in argv:
        key = "--close" if "--close" in argv else "--drop"
        return close(argv[argv.index(key) + 1],
                     "applied" if key == "--close" else "dropped", _arg("--note"))
    return show(all_="--all" in argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
