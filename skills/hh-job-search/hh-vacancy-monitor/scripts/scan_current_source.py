#!/usr/bin/env python3
"""Scan HH search result pages 1-5 for the current time-slot source. Writes compact records."""
import json, subprocess, sys, os

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
JS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extract_cards.js")
BASE = sys.argv[1]  # source URL passed as arg
OUT = "/data/.hermes/profiles/orchestrator/state/hh_discovery_scan_current.json"

def agb(*args, timeout=120):
    env = dict(os.environ)
    env["HOME"] = HOME
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr

def main():
    start = 1
    end = 5
    js = open(JS_PATH, encoding="utf-8").read()
    records = []
    stop_reason = None
    for page in range(start, end+1):
        url = BASE if page == 1 else BASE + f"&page={page}"
        rc, out, err = agb("goto", url)
        if rc != 0 or "hh.ru" not in out:
            stop_reason = f"nav_fail page={page} rc={rc} err={err[-150:]}"
            print(f"NAV_FAIL page={page} rc={rc} err={err[-200:]}", file=sys.stderr)
            break
        rc, out, err = agb("eval", js)
        if rc != 0:
            stop_reason = f"eval_fail page={page} rc={rc} err={err[-150:]}"
            print(f"EVAL_FAIL page={page} rc={rc} err={err[-200:]}", file=sys.stderr)
            break
        raw = out.strip()
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = None
        if isinstance(parsed, str):
            try:
                parsed = json.loads(parsed)
            except Exception:
                parsed = None
        if not isinstance(parsed, list):
            stop_reason = f"parse_fail page={page} out={raw[:200]!r}"
            print(f"PARSE_FAIL page={page} out={raw[:200]!r}", file=sys.stderr)
            break
        for c in parsed:
            rec = {"id": c.get("id"), "title": c.get("title"), "company": c.get("company"),
                   "salary": c.get("salary"), "cardTxt": (c.get("cardTxt") or "")[:400],
                   "url": url, "page": page}
            records.append(rec)
        print(f"PAGE {page}: {len(parsed)} cards", file=sys.stderr)
        if len(parsed) == 0:
            stop_reason = f"empty page={page}"
            print(f"STOP page={page} empty", file=sys.stderr)
            break
    else:
        stop_reason = "page5_reached"
    # merge with existing file
    existing = []
    if os.path.exists(OUT):
        try:
            data = json.load(open(OUT, encoding="utf-8"))
            if isinstance(data, list):
                existing = data
        except Exception:
            existing = []
    seen = {r["id"] for r in existing if r.get("id")}
    for r in records:
        if r.get("id") and r["id"] not in seen:
            existing.append(r)
            seen.add(r["id"])
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=1)
    print(f"TOTAL now: {len(existing)}; new this run: {sum(1 for r in records if r.get('id'))}", file=sys.stderr)
    print(json.dumps({"stop_reason": stop_reason, "records_this_run": records, "total": len(existing)}))

if __name__ == "__main__":
    main()