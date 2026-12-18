#!/usr/bin/env python3
"""Fetch full vacancy details via agent-browser for the survivors list."""
import json, subprocess, sys, os, time

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
JS = open("/data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/extract_vacancy_page.js", encoding="utf-8").read()
OUT = "/tmp/full_vac_fetch.json"

def agb(*args, timeout=90):
    env = dict(os.environ); env["HOME"] = HOME
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr

def main():
    ids = sys.argv[1].split(",")
    results = {}
    existing = {}
    if os.path.exists(OUT):
        try:
            raw_existing = json.load(open(OUT))
            for k, v in raw_existing.items():
                if isinstance(v, str):
                    try: v = json.loads(v)
                    except Exception: continue
                if isinstance(v, dict):
                    existing[k] = v
        except Exception: existing = {}
    for vid in ids:
        if vid in existing and existing[vid].get("description"):
            results[vid] = existing[vid]; continue
        rc, out, err = agb("goto", f"https://hh.ru/vacancy/{vid}")
        if rc != 0:
            results[vid] = {"id": vid, "error": f"nav rc={rc} err={err[-150:]}"}
            print(f"NAV_FAIL {vid} rc={rc} {err[-150:]}", file=sys.stderr); continue
        time.sleep(1.5)
        rc, out, err = agb("eval", JS)
        if rc != 0:
            results[vid] = {"id": vid, "error": f"eval rc={rc} err={err[-150:]}"}
            print(f"EVAL_FAIL {vid} rc={rc} {err[-150:]}", file=sys.stderr); continue
        raw = out.strip()
        try:
            parsed = json.loads(raw)
            # agent-browser can return a quoted JSON string
            if isinstance(parsed, str):
                parsed = json.loads(parsed)
        except Exception:
            parsed = {"id": vid, "error": f"parse_fail {raw[:150]!r}"}
        if not isinstance(parsed, dict):
            parsed = {"id": vid, "error": f"not_dict {raw[:150]!r}"}
        results[vid] = parsed
        # persist incrementally
        existing[vid] = parsed
        json.dump(existing, open(OUT, "w"), ensure_ascii=False, indent=1)
        d = (parsed.get("description") or "")[:120]
        print(f"OK {vid} | {parsed.get('title','')[:50]} | {parsed.get('salary','')} | {d}", file=sys.stderr)
    print(json.dumps(results, ensure_ascii=False))

if __name__ == "__main__":
    main()
