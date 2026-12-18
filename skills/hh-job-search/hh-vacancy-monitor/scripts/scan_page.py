#!/usr/bin/env python3
"""Scan current HH search page via agent-browser eval; print compact cards JSON."""
import json, subprocess, sys

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
JS_PATH = "/data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/extract_cards.js"

def run(*args, timeout=100):
    env = {"HOME": HOME}
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr

def main():
    js = open(JS_PATH, encoding="utf-8").read()
    rc, out, err = run("eval", js)
    if rc != 0:
        print(f"EVAL_FAIL rc={rc} err={err[-300:]}", file=sys.stderr)
        sys.exit(rc)
    txt = out.strip()
    # stdout may be a JSON-encoded string; find the first '{'/'[' to '['
    payload = None
    # The CLI prints the value verbatim; sometimes wrapped in quotes when it's a string.
    try:
        parsed = json.loads(txt)
    except Exception:
        parsed = None
    if isinstance(parsed, list):
        payload = parsed
    elif isinstance(parsed, str):
        payload = json.loads(parsed)
    if payload is None:
        print(f"PARSE_FAIL rc={rc} out={txt[:500]!r}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(payload, ensure_ascii=False))

if __name__ == "__main__":
    main()