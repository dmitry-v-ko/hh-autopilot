#!/usr/bin/env python3
"""Аудит: все чаты за 30 дней, где последнее сообщение — от работодателя.

Никакой памяти о «уже доложено», никакого окна 14 дней: только факт,
кто написал последним. Нужен, чтобы поймать вопросы, которые отчёт
скрывает после первого показа.
"""
import json, sys, time
sys.path.insert(0, "/data/.hermes/profiles/orchestrator/scripts")
import hh_chats_preflight as P

WINDOW_DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 30

lease = P.run([sys.executable, str(P.LEASE_HELPER), "acquire", "chats",
               "--ttl", "900", "--max-commands", "40"])
tok = (lease.stdout or "").strip().splitlines()[-1].strip() if (lease.stdout or "").strip() else ""
if lease.returncode != 0 or not tok:
    print("DEFERRED_BROWSER_BUSY")
    sys.exit(75)

try:
    P.run(P.AB + ["open", "https://hh.ru/chat"], timeout=180)
    time.sleep(4)
    from datetime import datetime, timedelta, timezone
    cut = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).isoformat()
    raw = P.browser(P.js_chats(cut), timeout=240)
    data = raw if isinstance(raw, dict) else json.loads(raw)
    items = data.get("items") or []
    print(f"AUDIT window={WINDOW_DAYS}d found={data.get('found')} scanned={len(items)}")
    emp = []
    for it in items:
        lm = it.get("last") or {}
        if lm.get("p") and lm.get("me") and lm.get("p") == lm.get("me"):
            continue          # последним писали мы
        if lm.get("p") and not lm.get("me"):
            continue
        emp.append(it)
    print(f"EMPLOYER_LAST={len(emp)}")
    for it in emp:
        lm = it.get("last") or {}
        txt = (lm.get("txt") or "").replace("\n", " ")[:180]
        print(f"  chat={it['id']} unread={it.get('unread')} st={it.get('st')} t={str(lm.get('t'))[:19]} :: {txt}")
    json.dump({"window_days": WINDOW_DAYS, "employer_last": emp},
              open("/data/.hermes/profiles/orchestrator/state/hh_chats_audit.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
finally:
    P.run([sys.executable, str(P.LEASE_HELPER), "release", tok], timeout=60)
