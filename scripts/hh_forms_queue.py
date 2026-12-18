"""Очередь анкет: что заполнять регулярно, а не когда вспомнили.

Одна строка — одна форма. Статусы:
  pending        ждёт прогона
  needs_answers  процесс дошёл до формы, но часть полей требует слов кандидата
  unconfirmed    форма не подтвердила приём (попытки ещё есть)
  blocked        страница/браузер не дали работать (повторим)
  done           отправлено и подтверждено

  python3 scripts/hh_forms_queue.py add --url U --role R [--source chats]
  python3 scripts/hh_forms_queue.py next
  python3 scripts/hh_forms_queue.py list
  python3 scripts/hh_forms_queue.py mark --url U --status done --note "..."
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

QUEUE = Path(os.environ.get("HH_FORMS_QUEUE")
             or "/data/.hermes/profiles/orchestrator/state/forms/queue.jsonl")
MAX_TRIES = 6
# Статусы, которые повтор не лечат: стену входа снимает только человек.
# `sent` добавлен 2026-12-14: интерактивный прогон помечает отправленную анкету
# этим словом, а add() не считал его финальным и через 8 минут заводил ту же
# анкету снова как pending tries=0 (FELFRI, forms.gle/AnkCS3nRifPabTp26).
FINAL = ("done", "sent", "login_required", "cancelled")


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rows() -> list[dict]:
    if not QUEUE.exists():
        return []
    out = []
    for line in QUEUE.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def _state() -> dict[str, dict]:
    state: dict[str, dict] = {}
    for row in _rows():
        url = row.get("url")
        if not url:
            continue
        if url in state:
            state[url] = {**state[url], **row}
        else:
            state[url] = row
    return state


def _append(row: dict) -> None:
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    with QUEUE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def add(url: str, role: str, source: str = "manual") -> dict:
    """Поставить анкету в очередь.

    `login_required` — такая же точка, как `done`: пока кандидат не вошёл в Google,
    повтор открывает ту же стену и тратит слот. Раньше add() оживлял такую строку
    в `pending` с tries=0, и стена проигрывалась заново каждые 12 часов
    (logs/hh-forms/answers/2026-11-27..29 — пять прогонов подряд `login_required`).
    Снять отметку после входа: `reopen --url U`.
    """
    state = _state()
    if url in state and state[url].get("status") in ("pending",) + FINAL:
        return state[url]
    row = {"url": url, "role": role, "source": source, "status": "pending",
           "tries": 0, "at": _ts()}
    _append(row)
    return row


def next_item() -> dict | None:
    items = [r for r in _state().values()
             if r.get("status") in ("pending", "blocked", "unconfirmed")
             and r.get("status") not in FINAL]
    items = [r for r in items if int(r.get("tries") or 0) < MAX_TRIES]
    items.sort(key=lambda r: (r.get("status") != "pending", r.get("at") or ""))
    return items[0] if items else None


def reopen(url: str, note: str = "стена входа снята человеком") -> dict | None:
    """Вернуть в работу анкету, остановленную стеной входа."""
    state = _state()
    row = dict(state.get(url) or {"url": url})
    row.update({"status": "pending", "note": note, "tries": 0, "at": _ts()})
    _append(row)
    return row


def mark(url: str, status: str, note: str = "", inc_tries: bool = True) -> dict | None:
    state = _state()
    row = dict(state.get(url) or {"url": url})
    row.update({"status": status, "note": note, "at": _ts()})
    if inc_tries:
        row["tries"] = int(row.get("tries") or 0) + 1
    _append(row)
    return row


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "list"
    if cmd == "add":
        url = argv[argv.index("--url") + 1]
        role = argv[argv.index("--role") + 1] if "--role" in argv else ""
        source = argv[argv.index("--source") + 1] if "--source" in argv else "manual"
        print(json.dumps(add(url, role, source), ensure_ascii=False))
        return 0
    if cmd == "next":
        item = next_item()
        print(json.dumps(item, ensure_ascii=False) if item else "HH_QUEUE empty")
        return 0
    if cmd == "mark":
        url = argv[argv.index("--url") + 1]
        status = argv[argv.index("--status") + 1]
        note = argv[argv.index("--note") + 1] if "--note" in argv else ""
        mark(url, status, note)
        print(f"HH_QUEUE {url[:60]} -> {status}")
        return 0
    if cmd == "reopen":
        url = argv[argv.index("--url") + 1]
        row = reopen(url)
        print(f"HH_QUEUE {url[:60]} -> pending (tries=0)")
        return 0 if row else 1
    for row in _state().values():
        print(f"{row.get('status'):<14} tries={row.get('tries')} {row.get('role')} {row.get('url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
