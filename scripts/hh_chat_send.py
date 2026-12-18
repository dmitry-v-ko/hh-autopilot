#!/usr/bin/env python3
"""Send one plain-text message into one HH chat through the real UI.

Usage: hh_chat_send.py <chat_id> <textfile>

- runs under the chats lease (same as the scheduled preflight)
- types with real keystrokes into textarea[data-qa=text-input]
- submits with Enter (HH sends on Enter), then verifies the last message.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hh_chats_preflight as P  # noqa: E402

SEL = "textarea[data-qa=text-input]"
JS_LAST = """(() => {
  const t = document.querySelector('%SEL%');
  return JSON.stringify({vlen: t ? t.value.length : -1, preview: t ? t.value.slice(0, 60) : ''});
})()""".replace("%SEL%", SEL)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    chat_id = str(sys.argv[1]).strip()
    text = Path(sys.argv[2]).read_text(encoding="utf-8").strip()
    if len(text) < 15:
        # пустой или обрубок: в чат работодателю уходит пузырь без текста
        print(f"REFUSED_EMPTY_TEXT len={len(text)}")
        return 5
    token = ""
    for attempt in range(4):
        lease = P.run([sys.executable, str(P.LEASE_HELPER), "acquire", "chats",
                       "--ttl", "900", "--max-commands", "40"])
        token = (lease.stdout or "").strip().splitlines()[-1].strip() if (lease.stdout or "").strip() else ""
        if lease.returncode == 0 and token:
            break
        if attempt < 3:
            time.sleep(20)
    if not token:
        print("DEFERRED_BROWSER_BUSY")
        print(json.dumps({"wakeAgent": False}))
        return 75
    try:
        wd = P.run([str(P.WATCHDOG)], timeout=300)
        print(f"watchdog rc={wd.returncode}")
        if wd.returncode != 0:
            print((wd.stdout or "")[-300:])
            print("HH_AUTH_FAILED")
            return 3

        P.run(P.AB + ["open", f"https://hh.ru/chat/{chat_id}"], timeout=150)
        time.sleep(5)
        P.run(P.AB + ["fill", SEL, text], timeout=150)
        time.sleep(1.5)
        print(f"composer_before={P.eval_raw(JS_LAST, timeout=120)[:120]}")
        P.run(P.AB + ["press", "Enter"], timeout=120)
        time.sleep(6)
        state = P.browser(JS_LAST)
        thread = P.browser(P.js_threads([chat_id]))
        msgs = (thread.get(chat_id) or {}).get("messages") or []
        last = (msgs[-1] or {}).get("txt", "") if msgs else ""
        ok = state.get("vlen") == 0 and (
            any(str((m or {}).get("txt", "")).strip().startswith(text[:40]) for m in msgs[-3:])
            # анкета: после ответа hh сам пишет «Спасибо за ответы! Мы передали их работодателю.»
            or last.strip().startswith("Спасибо за ответы")
        )
        print(f"composer_after={state}")
        print(f"last_msg={last[:120]!r}")
        print(f"HH_CHAT_SEND chat={chat_id} ok={ok}")
        return 0 if ok else 4
    finally:
        P.run([sys.executable, str(P.LEASE_HELPER), "release", token], timeout=60)


if __name__ == "__main__":
    sys.exit(main())
