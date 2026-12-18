#!/usr/bin/env python3
"""Watch HH chats for invitations to continue the dialogue.

An invitation is anything that moves the conversation off the chat page or asks
for a live step: a messenger contact (t.me / wa.me / @handle), a phone number,
a call-booking link (calendly, cal.com, meet, zoom, teams), an interview invite
in words, or a form to fill. Such a chat is signalled to the owner at once with
the exact quote and every link, never silently throttled.

Reads only: chat list from the chatik API. No thread opening, no writes to hh.

Exit contract (cron): prints {"wakeAgent": false} and returns 0 when there is
nothing new; when there is, prints the report and {"wakeAgent": true}.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
sys.path.insert(0, str(ROOT / "scripts"))
import hh_chats_preflight as P  # noqa: E402

STATE_PATH = ROOT / "state" / "hh_invites_state.json"
REPORT_PATH = ROOT / "state" / "hh_invites_report.txt"

INVITE_WORDS = (
    "приглаша", "приглашен", "пригласим", "созвон", "созвонит", "созвоним",
    "собеседован", "интервью", "продолж", "перейти в", "перейдем", "перейдём",
    "напишите в", "написать в", "телеграм", "telegram", "телеграмм",
    "whatsapp", "ватсап", "вотсап", "whats app",
    "слот", "забронир", "выбрать время", "выберите время", "когда удобно",
    "звонок", "звоните", "номер телефон", "видеозвонок", "конференц",
)
INVITE_HOSTS = (
    "t.me", "telegram.me", "wa.me", "api.whatsapp.com", "calendly.com",
    "cal.com", "meet.google.com", "zoom.us", "teams.microsoft.com",
    "forms.gle", "docs.google.com/forms", "surveymonkey", "typeform",
    "hh.ru/form", "poll.", "anketa",
)
ACK_WORDS = (
    "резюме на рассмотрении", "рассмотрим ваше резюме", "ваше резюме получено",
    "спасибо за интерес", "к сожалению", "не готовы", "отказ",
)
PHONE_RE = re.compile(r"(?<![\d+]\s)(?:\+7|\b8|\+\d{1,3})[\s\-()]?\d{3}[\s\-()]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b")
URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.I)


def _norm(text: str) -> str:
    return (text or "").lower().replace("ё", "е")


def invite_signals(text: str) -> dict:
    low = _norm(text)
    if any(a in low for a in ACK_WORDS):
        return {"invite": False}
    links = [u.rstrip(".,;)") for u in URL_RE.findall(text or "")]
    hosts = [u for u in links if any(h in u.lower() for h in INVITE_HOSTS)]
    words = [w for w in INVITE_WORDS if w in low]
    phones = PHONE_RE.findall(text or "")
    handles = [m.group(0) for m in P.TELEGRAM_HANDLE.finditer(text or "")]
    strong = bool(hosts or phones or handles)
    return {
        "invite": bool(strong or words),
        "strong": strong,
        "links": hosts or links,
        "phones": phones,
        "handles": handles,
        "words": words[:5],
    }


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"seen": {}, "alerts": []}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)


SILENT_EMPTY = "--silent-empty" in sys.argv


def quiet(msg: str = "") -> None:
    """In --silent-empty mode an empty run must print nothing at all."""
    if msg and not SILENT_EMPTY:
        print(msg)


def main() -> int:
    now = datetime.now(timezone.utc)
    cut = (now - timedelta(days=P.WINDOW_DAYS)).isoformat().replace("+00:00", "Z")
    lease = P.run([sys.executable, str(P.LEASE_HELPER), "acquire", "chats",
                   "--ttl", "600", "--max-commands", "12"])
    tok = (lease.stdout or "").strip().splitlines()
    tok = tok[-1].strip() if tok else ""
    if lease.returncode != 0 or not tok:
        print("DEFERRED_BROWSER_BUSY (занят другим прогоном)", file=sys.stderr)
        quiet(json.dumps({"wakeAgent": False}))
        return 0
    try:
        wd = P.run([str(P.WATCHDOG)], timeout=300)
        if wd.returncode != 0:
            print("AUTH_FAILED watchdog rc=%s %s" % (wd.returncode, (wd.stdout or "")[-200:]), file=sys.stderr)
            quiet("HH_INVITES AUTH_FAILED: сессия hh не жива, сторож приглашений слепой")
            quiet(json.dumps({"wakeAgent": False}))
            return 0
        P.run([*P.AB, "open", "https://hh.ru/chats"], timeout=150)
        data = P.browser(P.js_chats(cut), timeout=240) or {}
        items = data.get("items") or []
        state = load_state()
        seen = state.setdefault("seen", {})
        fresh = []
        for it in items:
            last = it.get("last") or {}
            cid = str(it.get("id"))
            if not last.get("t") or last.get("p") == last.get("me"):
                continue
            msg_id = str(last.get("id") or last.get("t"))
            if seen.get(cid) == msg_id:
                continue
            sig = invite_signals(last.get("txt") or "")
            seen[cid] = msg_id
            if not sig["invite"]:
                continue
            vac, company = P.chat_title(it.get("unk"), "")
            fresh.append({
                "chat": cid,
                "at": last.get("t"),
                "vacancy": vac,
                "company": company,
                "text": (last.get("txt") or "").strip(),
                "links": sig["links"],
                "phones": sig["phones"],
                "handles": sig["handles"],
                "words": sig["words"],
                "strong": sig["strong"],
                "url": f"https://hh.ru/chat/{cid}",
            })
        save_state(state)
        if fresh and len(fresh) <= 8:
            ids = [int(r["chat"]) for r in fresh]
            threads = P.browser(P.js_threads(ids), timeout=300) or {}
            for r in fresh:
                info = threads.get(r["chat"]) or threads.get(int(r["chat"])) or {}
                if not isinstance(info, dict):
                    continue
                vac, company = P.chat_title(info.get("display"), r["vacancy"] or "")
                r["vacancy"], r["company"] = vac, company
                msgs = info.get("messages") or []
                emp = [m for m in msgs if m.get("p") and m.get("p") != info.get("me")]
                if emp:
                    last = emp[-1]
                    r["at"] = last.get("t") or r["at"]
                    r["text"] = (last.get("txt") or r["text"] or "").strip()
                    r["type"] = last.get("type")
        if not fresh:
            quiet("HH_INVITES none scanned=%s" % len(items))
            quiet(json.dumps({"wakeAgent": False}))
            return 0
        lines = [f"HH_INVITES ALERT count={len(fresh)} at={now.isoformat(timespec='seconds')}"]
        for r in fresh:
            lines.append(f"chat={r['chat']} vacancy={r['vacancy'] or '—'} company={r['company'] or '—'} at={r['at']}")
            lines.append(f"  чат: {r['url']}")
            if r["links"]:
                lines.append("  ссылки: " + " ; ".join(r["links"]))
            if r["handles"]:
                lines.append("  контакт: " + " ".join(r["handles"]))
            if r["phones"]:
                lines.append("  телефон: " + " ".join(r["phones"]))
            quote = " ".join(r["text"].split())
            lines.append(f"  цитата: {quote[:600]}")
            lines.append("  что от кандидата: продолжить диалог по этой ссылке/контакту (решение за ним)")
        report = "\n".join(lines)
        REPORT_PATH.write_text(report + "\n", encoding="utf-8")
        # Единая очередь «это ждёт кандидата»: приглашение не должно жить только
        # в отчёте и в Matrix — его забирает needs_you.py и уходит в приложение.
        needs_dir = ROOT / "state" / "needs_you"
        needs_dir.mkdir(parents=True, exist_ok=True)
        with (needs_dir / "invites.jsonl").open("a", encoding="utf-8") as fh:
            for r in fresh:
                fh.write(json.dumps({
                    "chat": str(r["chat"]),
                    "vacancy": r.get("vacancy") or "",
                    "company": r.get("company") or "",
                    "at": r.get("at") or "",
                    "text": " ".join((r.get("text") or "").split())[:600],
                    "links": r.get("links") or [],
                    "handles": r.get("handles") or [],
                    "phones": r.get("phones") or [],
                    "url": r.get("url") or f"https://hh.ru/chat/{r['chat']}",
                }, ensure_ascii=False) + "\n")
        print(report)
        quiet(json.dumps({"wakeAgent": True}))
        return 0
    finally:
        P.run([sys.executable, str(P.LEASE_HELPER), "release", tok], timeout=60)


if __name__ == "__main__":
    raise SystemExit(main())
