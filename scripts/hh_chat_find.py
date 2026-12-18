#!/usr/bin/env python3
"""Find / message HH chats by company name, and inspect the composer UI.

Usage:
  hh_chat_find.py find <substring>          -> chat ids whose display matches
  hh_chat_find.py composer <chat_id>        -> dump composer selectors
  hh_chat_find.py send <chat_id> <textfile> -> type text and press Send

Runs under the chats lease shared with the scheduled preflight.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hh_chats_preflight as P  # noqa: E402

JS_COMPOSER = """(() => {
  const cands = [...document.querySelectorAll('[contenteditable="true"],textarea')]
    .map((e,i) => ({i, tag: e.tagName, qa: e.getAttribute('data-qa'), ph: e.getAttribute('placeholder'),
                    vis: e.offsetParent !== null, cls: (e.className||'').slice(0,60)}));
  const btns = [...document.querySelectorAll('button,[role="button"]')]
    .map(b => ({qa: b.getAttribute('data-qa'), al: b.getAttribute('aria-label'), t: (b.innerText||'').trim().slice(0,20)}))
    .filter(b => b.qa || b.al || b.t);
  return JSON.stringify({url: location.href, cands, btns: btns.slice(0, 40),
                         title: document.title.slice(0,80)});
})()"""


def acquire() -> str:
    token = ""
    for attempt in range(4):
        lease = P.run([sys.executable, str(P.LEASE_HELPER), "acquire", "chats",
                       "--ttl", "900", "--max-commands", "40"])
        token = (lease.stdout or "").strip().splitlines()[-1].strip() if (lease.stdout or "").strip() else ""
        if lease.returncode == 0 and token:
            return token
        if attempt < 3:
            time.sleep(20)
    print("DEFERRED_BROWSER_BUSY")
    print(json.dumps({"wakeAgent": False}))
    sys.exit(75)


def release(token: str) -> None:
    P.run([sys.executable, str(P.LEASE_HELPER), "release", token], timeout=60)


def find(sub: str) -> None:
    now = datetime.now(timezone.utc)
    cut = (now - timedelta(days=45)).isoformat(timespec="milliseconds")
    chats = P.browser(P.js_chats(cut))
    items = chats.get("items", [])
    ids = [c["id"] for c in items]
    print(f"chats_in_window={len(ids)}")
    data = P.browser(P.js_threads(ids)) if ids else {}
    hits = []
    for cid, d in data.items():
        title, company = P.chat_title(d.get("display"), "")
        blob = f"{title} {company}".lower()
        if sub.lower() in blob:
            hits.append({"id": cid, "vacancy": title, "company": company,
                         "left": d.get("left"), "msgs": len(d.get("messages", []))})
    print(json.dumps(hits, ensure_ascii=False, indent=1))


def composer(chat_id: str) -> None:
    P.run(P.AB + ["open", f"https://hh.ru/chat/{chat_id}"], timeout=150)
    time.sleep(5)
    print(P.eval_raw(JS_COMPOSER, timeout=150))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    token = acquire()
    try:
        wd = P.run([str(P.WATCHDOG)], timeout=300)
        print(f"watchdog rc={wd.returncode}")
        if wd.returncode != 0:
            print((wd.stdout or "")[-300:])
            print("HH_AUTH_FAILED")
            sys.exit(3)
        if cmd == "find":
            find(sys.argv[2] if len(sys.argv) > 2 else "")
        elif cmd == "composer":
            composer(sys.argv[2])
        else:
            print(__doc__)
            sys.exit(2)
    finally:
        release(token)
