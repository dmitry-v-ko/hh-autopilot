#!/usr/bin/env python3
"""Кто ждёт ответа: вопросы из переписки, на которые мы ещё не ответили.

Почему так: ask_queue.jsonl писался как журнал увиденного, без статуса. Из-за
этого нельзя было отличить «вопрос задан» от «вопрос без ответа» — и тринадцать
дней висел вопрос, который никто не видел. Здесь статус вычисляется, а не
хранится руками: переписка считается закрытой, если в chat_answers.jsonl есть
отправка по этому же чату ПОСЛЕ последнего вопроса.

Печатает одну строку на переписку. Пусто = отвечать нечего (тогда крон молчит).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASKS = ROOT / "state" / "forms" / "ask_queue.jsonl"
SENT = ROOT / "state" / "forms" / "chat_answers.jsonl"
CHATS_STATE = ROOT / "state" / "hh_chats_state.json"
NEGOTIATIONS = "https://hh.ru/applicant/negotiations"


def rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def stamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    # Даты без зоны ("2026-11-23") считаем UTC, иначе сравнение падает на naive/aware.
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def closed_at() -> dict[str, datetime]:
    """Когда переписка перестала ждать ответа, по данным процесса переписок.

    chat_answers.jsonl ведёт только hh_chat_answer.py, поэтому ответы, отправленные
    кроном переписок или руками в UI, в нём не видны — и закрытые вопросы висели в
    отчёте неделями. hh_chats_state.json пишет hh_chats_preflight.py: `reported` —
    время нашего сообщения в чате, `handled` — случай разобран, `left` — чат закрыт.
    """
    if not CHATS_STATE.exists():
        return {}
    try:
        state = json.loads(CHATS_STATE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    out: dict[str, datetime] = {}

    def bump(chat: str, when: str | None) -> None:
        t = stamp(when)
        if t and (chat not in out or t > out[chat]):
            out[chat] = t

    for chat, value in (state.get("reported") or {}).items():
        bump(str(chat), value if isinstance(value, str) else (value or {}).get("ts"))
    for chat, value in (state.get("handled") or {}).items():
        if isinstance(value, dict):
            bump(str(chat), value.get("ts") or value.get("at"))
    for chat, value in (state.get("left") or {}).items():
        bump(str(chat), value.get("date") if isinstance(value, dict) else str(value))
    return out


def unique_questions(items: list[dict]) -> list[dict]:
    """Один и тот же вопрос, пересланный дважды, — это один вопрос."""
    out, seen = [], set()
    for i in items:
        text = " ".join(str(i.get("question") or i.get("text") or "").split()).lower()
        if text in seen:
            continue
        seen.add(text)
        out.append(i)
    return out


def open_threads() -> list[dict]:
    asks = rows(ASKS)
    sent = rows(SENT)
    by_chat: dict[str, list[dict]] = {}
    for a in asks:
        chat = str(a.get("chat") or a.get("chat_id") or "")
        if chat:
            by_chat.setdefault(chat, []).append(a)

    out = []
    now = datetime.now(timezone.utc)
    closed = closed_at()
    for chat, items in by_chat.items():
        last_q = max((stamp(i.get("at") or i.get("ts")) for i in items), default=None)
        if last_q is None:
            continue
        answered = any(
            str(s.get("chat_id")) == chat and (stamp(s.get("at")) or last_q) >= last_q
            for s in sent
        )
        # Переписка отвечена или закрыта после последнего вопроса — ждать нечего.
        if answered or (chat in closed and closed[chat] >= last_q):
            continue
        items = unique_questions(items)
        items.sort(key=lambda i: str(i.get("at") or i.get("ts") or ""))
        age_days = (now - last_q).days
        out.append({
            "chat": chat,
            "role": (items[-1].get("vacancy") or items[-1].get("role") or "без названия").strip(),
            "count": len(items),
            "age_days": age_days,
            "first": (items[0].get("question") or items[0].get("text") or "").strip().replace("\n", " "),
            "last": (items[-1].get("question") or items[-1].get("text") or "").strip().replace("\n", " "),
        })
    out.sort(key=lambda r: -r["age_days"])
    return out


def verify_live(threads: list[dict]) -> list[dict]:
    """Спросить сами переписки, а не журнал: вопрос ждёт ответа, только если последнее слово не наше.

    Журнал ask_queue.jsonl фиксирует вопрос в момент, когда его увидели, и не знает
    про ответы, отправленные руками в интерфейсе: ABC Media получила ответ 29.11, а
    строка от 25.11 висела в отчёте как «ждёт ответа» две недели.
    """
    if not threads:
        return threads
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import hh_chats_preflight as preflight
        data = preflight.browser(preflight.js_threads([t["chat"] for t in threads]), timeout=300)
    except Exception as exc:  # браузер занят или упал — показываем журнал как есть
        print(f"HH_ASKS_LIVE_FAILED {exc}", file=sys.stderr)
        return threads
    live = []
    for t in threads:
        info = data.get(t["chat"]) or {}
        msgs = info.get("messages") or []
        if info.get("ok") is False or not msgs:
            live.append(t)
            continue
        if msgs[-1].get("p") == info.get("me"):
            continue
        t["last"] = " ".join(str(msgs[-1].get("txt") or "").split())[:400] or t["last"]
        live.append(t)
    return live


def main() -> int:
    threads = open_threads()
    if "--live" in sys.argv[1:]:
        threads = verify_live(threads)
    if not threads:
        return 0
    total = sum(t["count"] for t in threads)
    print(f"Ждут ответа: {len(threads)} переписк(и), {total} вопрос(ов).")
    for t in threads:
        when = "сегодня" if t["age_days"] == 0 else f"{t['age_days']} дн. назад"
        print(f"— {t['role']}: {t['count']} вопр., последний {when}. {t['last'][:160]}")
    print(f"Открыть: {NEGOTIATIONS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
