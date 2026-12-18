#!/usr/bin/env python3
"""Scan HH search result pages 1-N for the selected source, save compact records."""
import json, subprocess, sys, os

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
JS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extract_cards.js")
BASE = "https://hh.ru/search/vacancy?resume={{RESUME_ID}}4f4249&from=resumelist&search_field=name&search_field=company_name&search_field=description&work_format=REMOTE&enable_snippets=false&search_period=3&salary=199000&only_with_salary=true&salary_mode=MONTH"
OUT = "/data/.hermes/profiles/orchestrator/state/hh_discovery_scan_records.json"

def agb(*args, timeout=100):
    env = dict(os.environ)
    env["HOME"] = HOME
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr

def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    end = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    js = open(JS_PATH, encoding="utf-8").read()
    records = []
    for page in range(start, end+1):
        url = BASE if page == 0 else BASE + f"&page={page}"
        rc, out, err = agb("goto", url)
        if rc != 0 or "hh.ru" not in out:
            print(f"NAV_FAIL page={page} rc={rc}", file=sys.stderr)
            break
        rc, out, err = agb("eval", js)
        if rc != 0:
            print(f"EVAL_FAIL page={page} rc={rc} err={err[-200:]}", file=sys.stderr)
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
            print(f"PARSE_FAIL page={page} out={txt[:200]!r}", file=sys.stderr)
            break
        # check for empty page / no next
        for c in parsed:
            rec = {"id": c.get("id"), "title": c.get("title"), "company": c.get("company"),
                   "salary": c.get("salary"), "cardTxt": (c.get("cardTxt") or "")[:400],
                   "url": c.get("url"), "page": page}
            records.append(rec)
        print(f"PAGE {page}: {len(parsed)} cards", file=sys.stderr)
        # detect end of results
        if len(parsed) == 0:
            print(f"STOP page={page} empty", file=sys.stderr)
            break
    # merge with existing
    existing = []
    if os.path.exists(OUT):
        try:
            existing = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            existing = []
    seen = {r["id"] for r in existing if r.get("id")}
    for r in records:
        if r.get("id") and r["id"] not in seen:
            existing.append(r)
            seen.add(r["id"])
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=1)
    print(f"TOTAL records now: {len(existing)}", file=sys.stderr)

if __name__ == "__main__":
    main()