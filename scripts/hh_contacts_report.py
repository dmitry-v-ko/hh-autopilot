"""Collect every contact and booking link employers sent in hh chats.

One source of truth for "where to write / where to book": scans the chats
API (window from --since), pulls each thread, and extracts telegram handles,
messengers links, phones, emails, forms and interview-slot links.
Output: state/hh_contacts.json (+ compact stdout summary).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
sys.path.insert(0, str(ROOT / "scripts"))
import hh_chats_preflight as hp  # noqa: E402

SINCE = "2026-08-01T00:00:00+00:00"
OUT = ROOT / "state" / "hh_contacts.json"
BATCH = 20
MSGS = 40

LEASE_ENV = dict(os.environ)
LEASE_ENV.update(
    {
        "HH_BROWSER_LEASE_STATE": "/tmp/hermes-hh-browser-lease-chats.json",
        "HH_BROWSER_LEASE_LOCK": "/tmp/hermes-hh-browser-lease-chats.lock",
    }
)

RE_URL = re.compile(r"https?://[^\s<>\"'()\[\]]+")
RE_TG = re.compile(r"(?<![\w./])(?:https?://)?(?:t\.me|telegram\.me)/(?:\+)?([A-Za-z0-9_+]{4,40})")
RE_AT = re.compile(r"(?<![\w./@])@([A-Za-z][A-Za-z0-9_]{4,32})\b")
RE_WA = re.compile(r"(?:wa\.me/|whatsapp\.com/send\?phone=|api\.whatsapp\.com/send\?phone=)(\+?\d{6,15})")
RE_PH = re.compile(r"(?:\+7|\b8)[\s\-(]*\d{3}[\s\-)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}\b")
RE_PHM = re.compile(r"\+7\s?\d{2}\s?\*{2,}\s?\d{2,4}")
RE_MAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,10}")

BOOKING = ("calendly.com", "cal.com/", "calendar.app.google", "calendar.google.com/calendar",
           "meet.google.com", "zoom.us/j", "telemost.yandex", "bitrix24", "tidycal", "zcal",
           "savvycal", "koalendar", "amocrm", "getcal", "doodle.com")
FORM = hp.FORM_HOSTS
SKIP = ("hh.ru", "hhcdn", "hh1.", "youtube.com", "youtu.be", "w3.org", "schema.org",
        "apple.com", "google.com/maps", "gstatic", "googleapis", "x5.ru/x5club")


def lease(cmd: str) -> str:
    p = hp.run([sys.executable, str(ROOT / "scripts" / "hh_browser_lease.py"), *cmd.split()],
               timeout=60)
    return (p.stdout or "").strip() or (p.stderr or "").strip()


def kind_of(url: str) -> str:
    low = url.lower()
    if any(b in low for b in BOOKING):
        return "booking"
    if any(h in low for h in FORM) or "/forms/" in low:
        return "form"
    if "t.me" in low or "telegram.me" in low or "wa.me" in low or "whatsapp" in low:
        return "messenger"
    return "link"


def main() -> int:
    tok_raw = lease("acquire chats --ttl 1500 --max-commands 400")
    token = ""
    for line in tok_raw.splitlines()[::-1]:
        line = line.strip()
        if line.startswith("{"):
            try:
                token = json.loads(line).get("token") or ""
            except Exception:
                token = ""
        if token:
            break
    if not token:
        token = tok_raw.split()[-1] if tok_raw else ""
    print("lease", bool(token))

    def release() -> None:
        if token:
            lease(f"release {token}")

    try:
        hp.THREAD_MESSAGES = MSGS
        wd = hp.run([str(ROOT / "scripts" / "hh-session-watchdog.sh")], timeout=300)
        if wd.returncode != 0:
            print("HH_AUTH_FAILED", (wd.stdout or "")[-300:])
            return 2
        hp.run(hp.AB + ["open", "https://hh.ru/chat"], timeout=180)
        chats = hp.browser(hp.js_chats(SINCE), timeout=240)
        items = (chats or {}).get("items") or []
        print("chats", len(items), "found", (chats or {}).get("found"))
        ids = [it["id"] for it in items]
        threads = {}
        for i in range(0, len(ids), BATCH):
            chunk = ids[i:i + BATCH]
            try:
                part = hp.browser(hp.js_threads(chunk), timeout=300)
            except Exception as e:  # noqa: BLE001
                print("batch_fail", i, str(e)[:120])
                continue
            if isinstance(part, dict):
                threads.update(part)
            time.sleep(1)
        print("threads", len(threads))
    finally:
        release()

    entries = []
    order = {cid: n for n, cid in enumerate(ids)}
    for cid, t in threads.items():
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        me = t.get("me")
        display = t.get("display") or {}
        title = ""
        if isinstance(display, dict):
            title = display.get("name") or display.get("title") or ""
            comp = (display.get("company") or {}).get("name") if isinstance(display.get("company"), dict) else ""
            if comp:
                title = f"{comp} — {title}".strip(" —")
        vac = t.get("vac") or {}
        vacancy = (vac.get("name") if isinstance(vac, dict) else "") or ""
        for m in t.get("messages") or []:
            if not m.get("p") or m.get("p") == me:
                continue
            txt = m.get("txt") or ""
            if not txt:
                continue
            seen = set()
            found = []

            def add(kind, value):
                key = (kind, value.lower())
                if key in seen:
                    return
                seen.add(key)
                found.append({"kind": kind, "value": value})

            for url in RE_URL.findall(txt):
                url = url.rstrip(".,;:!?»")
                low = url.lower()
                if any(s in low for s in SKIP):
                    continue
                add(kind_of(url), url)
            for h in RE_TG.findall(txt):
                add("messenger", "https://t.me/" + h.lstrip("@"))
            for h in RE_AT.findall(txt):
                add("messenger", "https://t.me/" + h)
            for h in RE_WA.findall(txt):
                add("messenger", "https://wa.me/" + h.lstrip("+"))
            for h in RE_PHM.findall(txt):
                add("phone", h.strip())
            for h in RE_PH.findall(txt):
                add("phone", h.strip())
            for h in RE_MAIL.findall(txt):
                add("email", h)
            if not found:
                continue
            snippet = re.sub(r"\s+", " ", txt).strip()
            entries.append({
                "chat": cid,
                "href": f"https://hh.ru/chat/{cid}",
                "company": title,
                "vacancy": vacancy,
                "at": m.get("t") or "",
                "items": found,
                "snippet": snippet[:400],
                "order": order.get(cid, 999),
            })

    entries.sort(key=lambda e: (e["order"], e["at"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                               "since": SINCE, "entries": entries}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    kinds = {}
    for e in entries:
        for it in e["items"]:
            kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    print("entries", len(entries), "chats", len({e['chat'] for e in entries}), kinds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
