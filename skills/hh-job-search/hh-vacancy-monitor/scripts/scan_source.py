#!/usr/bin/env python3
"""Scan HH search result pages for a given base URL, save compact records."""
import json, subprocess, sys, os

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
HERE = os.path.dirname(os.path.abspath(__file__))
JS_PATH = os.path.join(HERE, "extract_cards.js")
PAGINATION_JS = """(() => {
  const nums = [...document.querySelectorAll('a[data-qa="pager-page"], a[data-qa*="pager"]')]
    .map(a => parseInt((a.innerText||'').trim(), 10)).filter(n => !isNaN(n));
  const maxPage = nums.length ? Math.max(...nums) : 0;
  const hasNext = !!document.querySelector('a[data-qa="pager-next"]');
  const empty = /ничего не найдено|Ничего не нашлось|не найдено/i.test(document.body.innerText.slice(0,3000));
  return JSON.stringify({maxPage, hasNext, empty, count: [...document.querySelectorAll('div[id]')].filter(d=>/^\\d+$/.test(d.id)).length});
})()"""


def agb(*args, timeout=120):
    env = dict(os.environ)
    env["HOME"] = HOME
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def parse_json(txt):
    txt = txt.strip()
    try:
        v = json.loads(txt)
    except Exception:
        # try last JSON line
        v = None
        for line in reversed(txt.splitlines()):
            line = line.strip()
            if line.startswith("{") or line.startswith("["):
                try:
                    v = json.loads(line)
                    break
                except Exception:
                    continue
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except Exception:
            pass
    return v


def main():
    base = sys.argv[1]
    out_path = sys.argv[2]
    start = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    end = int(sys.argv[4]) if len(sys.argv) > 4 else 5
    js = open(JS_PATH, encoding="utf-8").read()
    records = []
    stop_reason = "page5_reached"
    pages_scanned = 0
    for page in range(start, end + 1):
        url = base + f"&page={page - 1}"
        rc, out, err = agb("goto", url)
        if rc != 0:
            stop_reason = f"nav_fail_p{page}"
            print(f"NAV_FAIL page={page} rc={rc} err={err[-300:]}", file=sys.stderr)
            break
        agb("wait", "3500")
        agb("wait", 'a[data-qa="serp-item__title"]')
        rc, mout, merr = agb("eval", PAGINATION_JS)
        meta = parse_json(mout) if rc == 0 else {}
        if not isinstance(meta, dict):
            meta = {}
        if meta.get("empty"):
            stop_reason = f"empty_results_p{page}"
            pages_scanned = page
            break
        rc, cout, cerr = agb("eval", js)
        if rc != 0:
            stop_reason = f"eval_fail_p{page}"
            print(f"EVAL_FAIL page={page} rc={rc} err={cerr[-300:]}", file=sys.stderr)
            break
        cards = parse_json(cout)
        if not isinstance(cards, list):
            stop_reason = f"parse_fail_p{page}"
            print(f"PARSE_FAIL page={page} out={str(cout)[:300]!r}", file=sys.stderr)
            break
        pages_scanned = page
        print(f"PAGE {page}: {len(cards)} cards meta={meta}", file=sys.stderr)
        for c in cards:
            records.append({
                "id": str(c.get("id")),
                "title": c.get("title"),
                "company": c.get("company"),
                "salary": c.get("salary"),
                "snippet": (c.get("cardTxt") or "")[:400],
                "url": f"https://hh.ru/vacancy/{c.get('id')}",
                "page": page,
            })
        if len(cards) == 0:
            stop_reason = f"empty_page_p{page}"
            break
        if not meta.get("hasNext") and meta.get("maxPage", 0) <= page:
            stop_reason = f"no_next_page_after_p{page}"
            break
    seen = {}
    for r in records:
        if r["id"] not in seen:
            seen[r["id"]] = r
    payload = {"pages_scanned": pages_scanned, "pagination_stop_reason": stop_reason,
               "collected": len(seen), "records": list(seen.values())}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(json.dumps({"pages_scanned": pages_scanned, "pagination_stop_reason": stop_reason,
                      "collected": len(seen), "out": out_path}, ensure_ascii=False))


if __name__ == "__main__":
    main()
