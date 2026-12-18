#!/usr/bin/env python3
"""Scan HH search result pages 1-N for ai_keyword source, save compact records."""
import json, subprocess, sys, os

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
JS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extract_cards.js")
BASE = "https://hh.ru/search/vacancy?text=AI+not+%D0%B4%D0%B8%D0%B7%D0%B0%D0%B9%D0%BD%D0%B5%D1%80+not+Scientist+not+%D0%BB%D0%B8%D1%87%D0%BD%D1%8B%D0%B9+not+qa+not+ml+not+%D1%81%D1%82%D0%B0%D0%B6%D0%B5%D1%80+not+junior+not+fullstack+not+backend&salary=199000&only_with_salary=true&ored_clusters=true&items_on_page=20&search_field=description&search_field=name&search_period=1&work_format=REMOTE&suggestId=88f79d2c-fe6f-44a0-a6cc-82d5e9a7451a&hhtmFrom=vacancy_search_list&hhtmFromLabel=vacancy_search_line&salary_mode=MONTH"
OUT = "/data/.hermes/profiles/orchestrator/state/hh_discovery_scan_records.json"
LINKS = "https://hh.ru/search/vacancy?text=AI+not+%D0%B4%D0%B8%D0%B7%D0%B0%D0%B9%D0%BD%D0%B5%D1%80+not+Scientist+not+%D0%BB%D0%B8%D1%87%D0%BD%D1%8B%D0%B9+not+qa+not+ml+not+%D1%81%D1%82%D0%B0%D0%B6%D0%B5%D1%80+not+junior+not+fullstack+not+backend&salary=199000&only_with_salary=true&ored_clusters=true&items_on_page=20&search_field=description&search_field=name&search_period=1&work_format=REMOTE&suggestId=88f79d2c-fe6f-44a0-a6cc-82d5e9a7451a&hhtmFrom=vacancy_search_list&hhtmFromLabel=vacancy_search_line&salary_mode=MONTH"

def agb(*args, timeout=120):
    env = dict(os.environ)
    env["HOME"] = HOME
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr

def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    js = open(JS_PATH, encoding="utf-8").read()
    records = []
    stop_reason = "end_of_scan"
    for page in range(start, end+1):
        url = BASE if page == 0 else BASE + f"&page={page}"
        rc, out, err = agb("open", url)
        if rc != 0 or "hh.ru" not in out:
            print(f"NAV_FAIL page={page} rc={rc} err={err[-300:]}", file=sys.stderr)
            stop_reason = f"nav_fail_page_{page}"
            break
        rc, out, err = agb("eval", js)
        if rc != 0:
            print(f"EVAL_FAIL page={page} rc={rc} err={err[-300:]}", file=sys.stderr)
            stop_reason = f"eval_fail_page_{page}"
            break
        txt = out.strip()
        try:
            parsed = json.loads(txt)
        except Exception:
            parsed = None
        if isinstance(parsed, str):
            try:
                parsed = json.loads(parsed)
            except Exception:
                parsed = None
        if not isinstance(parsed, list):
            print(f"PARSE_FAIL page={page} out={txt[:300]!r}", file=sys.stderr)
            stop_reason = f"parse_fail_page_{page}"
            break
        for c in parsed:
            rec = {"id": c.get("id"), "title": c.get("title"), "company": c.get("company"),
                   "salary": c.get("salary"), "cardTxt": (c.get("cardTxt") or "")[:400],
                   "url": c.get("url"), "page": page, "source": "ai_keyword"}
            records.append(rec)
        print(f"PAGE {page}: {len(parsed)} cards", file=sys.stderr)
        if len(parsed) == 0:
            stop_reason = f"empty_page_{page}"
            break
        # check next page presence
        rc, out, err = agb("eval", "Boolean(document.querySelector('a[data-qa=\\\"pager-next\\\"],a[data-qa=\\\"pager-next\\\"]'))")
        have_next = "true" in out.lower()
        if not have_next:
            stop_reason = f"no_next_after_page_{page}"
            break
    print(f"STOP_REASON: {stop_reason}", file=sys.stderr)
    existing = []
    if os.path.exists(OUT):
        try:
            existing = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            existing = []
    seen = {r["id"] for r in existing if r.get("id")}
    newly = 0
    for r in records:
        if r.get("id") and r["id"] not in seen:
            existing.append(r)
            seen.add(r["id"])
            newly += 1
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"_meta": {"source": "ai_keyword", "stop_reason": stop_reason, "pages_scanned": len({r['page'] for r in records})}, "records": existing}, f, ensure_ascii=False, indent=1)
    print(f"RESULT pages_scanned={len({r['page'] for r in records})} collected={len(records)} newly={newly} stop={stop_reason}")

if __name__ == "__main__":
    main()
