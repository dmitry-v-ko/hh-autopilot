#!/usr/bin/env python3
"""Fetch full vacancy descriptions for a list of IDs into a JSON file."""
import json, subprocess, sys, os, re

PROFILE = "/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
HOME = "/data/.hermes/profiles/orchestrator/home"
JS = r"""(() => {
  const pick = (sels) => { for (const s of sels) { const e = document.querySelector(s); if (e && e.innerText.trim()) return e.innerText.trim(); } return ''; };
  const title = pick(['[data-qa="vacancy-title"]','h1']);
  const comp = pick(['[data-qa="vacancy-company-name"]','[data-qa="bloko-header-2"] a','a[data-qa="vacancy-company-name"]']);
  const sal = pick(['[data-qa="vacancy-salary"]','[data-qa="vacancy-salary-compensation-type-net"]']);
  const meta = [...document.querySelectorAll('[data-qa="vacancy-view-employment-mode"],[data-qa="vacancy-view-location"],[data-qa="vacancy-view-address"]')].map(e=>e.innerText.trim()).filter(Boolean).join(' | ');
  const body = pick(['[data-qa="vacancy-description"]','div.vacancy-description','[class*="vacancy-description"]']);
  const keys = [...document.querySelectorAll('[data-qa="vacancy-key-skills"] li,[data-qa*="skills"] li')].map(e=>e.innerText.trim()).filter(Boolean).slice(0,30);
  const archived = /вакансия в архиве|Вакансия в архиве/i.test(document.body.innerText.slice(0,2000));
  const applied = /Отклик отправлен|Резюме доставлено|Вы откликнулись/i.test(document.body.innerText.slice(0,3000));
  return JSON.stringify({title, company: comp, salary: sal, meta, body: body.slice(0,7000), keys, archived, applied});
})()"""


def agb(*args, timeout=120):
    env = dict(os.environ)
    env["HOME"] = HOME
    cmd = ["agent-browser", "--profile", PROFILE] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def parse(txt):
    txt = txt.strip()
    for cand in [txt] + [l.strip() for l in reversed(txt.splitlines()) if l.strip().startswith(("{", '"'))]:
        try:
            v = json.loads(cand)
        except Exception:
            continue
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except Exception:
                continue
        if isinstance(v, dict):
            return v
    return None


def main():
    ids = sys.argv[1].split(",")
    out = sys.argv[2]
    results = {}
    for vid in ids:
        vid = vid.strip()
        url = f"https://hh.ru/vacancy/{vid}"
        rc, o, e = agb("goto", url)
        if rc != 0:
            results[vid] = {"error": f"nav rc={rc}"}
            continue
        agb("wait", "2500")
        agb("wait", '[data-qa="vacancy-title"]')
        rc, o, e = agb("eval", JS)
        d = parse(o)
        if not d or not d.get("title"):
            rc, o, e = agb("eval", JS)
            d = parse(o)
        results[vid] = d if d else {"error": "parse_fail", "raw": o[-300:]}
        print(vid, "OK" if d and d.get("title") else "FAIL", (d or {}).get("title", "")[:60], file=sys.stderr)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print(json.dumps({"fetched": len(results), "ok": sum(1 for v in results.values() if v.get("title")), "out": out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
