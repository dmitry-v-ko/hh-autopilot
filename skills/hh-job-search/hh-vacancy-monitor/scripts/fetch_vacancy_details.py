#!/usr/bin/env python3
"""
fetch_vacancy_details.py — Fetch and parse an individual HH.ru vacancy page via curl.

When the browser is dead (ERR_TUNNEL_CONNECTION_FAILED), curl still works from
the server. This script fetches a vacancy page, extracts the <title> tag for
the clean title, and parses the <template> tag JSON for structured fields.

Usage:
    python3 scripts/fetch_vacancy_details.py <vacancy_id>

Output (JSON to stdout):
    {
      "vid": "134187354",
      "title": "Senior Product Manager Growth (Web)",
      "work_formats": ["REMOTE"],
      "salary": "Not set",
      "company": "Instories",
      "experience": "6+ years",
      "already_applied": false,
      "test_required": true,
      "employment": "FULL"
    }

When salary is present: {"from": N, "to": N, "currency": "RUR"}
When not set: "Not set"

v1.0.0 — 2026-07-15
"""

import subprocess, re, html, json, sys

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

EXP_MAP = {
    "between1And3": "1-3 years",
    "between3And6": "3-6 years",
    "moreThan6": "6+ years",
}


def fetch_vacancy(vid):
    url = f"https://hh.ru/vacancy/{vid}"
    r = subprocess.run(
        [
            "curl", "-s", "-L", url,
            "-H", f"User-Agent: {UA}",
            "-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "-H", "Accept-Language: ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        ],
        capture_output=True, text=True, timeout=20,
    )
    if r.returncode != 0:
        return {"vid": vid, "error": f"curl exit {r.returncode}"}

    raw = r.stdout
    if not raw or len(raw) < 1000:
        return {"vid": vid, "error": "empty response"}

    # DDoS-Guard detection
    if "DDoS-Guard" in raw[:2000]:
        return {"vid": vid, "error": "DDoS-Guard"}

    result = {"vid": vid, "title": "", "work_formats": [], "salary": None,
              "company": "N/A", "experience": "", "already_applied": False,
              "test_required": False, "employment": ""}

    # Extract title from <title> tag (reliable — server-rendered)
    m = re.search(r'<title[^>]*>([^<]+)</title>', raw)
    if m:
        title = m.group(1).strip()
        title = re.sub(r'^Вакансия\s+', '', title)
        title = re.sub(r'\s+в компании\s+.*$', '', title)
        title = re.sub(r'\s*[—–-]\s*вакансия.*$', '', title)
        result["title"] = title

    # Parse <template> tag JSON for structured fields
    for tm in re.finditer(r'<template[^>]*>(.*?)</template>', raw, re.DOTALL):
        decoded = html.unescape(tm.group(1))
        try:
            data = json.loads(decoded)
        except json.JSONDecodeError:
            continue

        view = data.get("vacancyView", {})
        if not view:
            continue

        result["work_formats"] = view.get("workFormats", [])

        comp = view.get("compensation", {})
        if comp.get("noCompensation") is not None:
            result["salary"] = "Not set"
        else:
            result["salary"] = {
                "from": comp.get("from"),
                "to": comp.get("to"),
                "currency": comp.get("currency", "RUR"),
            }

        company = view.get("company", {})
        result["company"] = company.get("name", "N/A")

        exp = view.get("workExperience", "")
        result["experience"] = EXP_MAP.get(exp, exp)

        emp = view.get("employment", {})
        result["employment"] = emp.get("@type", "")

        # Already-applied check
        used = data.get("usedResumeIds", [])
        result["already_applied"] = len(used) > 0

        # Test requirement
        statuses = data.get("applicantVacancyResponseStatuses", {}).get(vid, {})
        result["test_required"] = (
            statuses.get("test", {}).get("required", False)
        )

        break  # First template with vacancyView is the target

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 fetch_vacancy_details.py <vacancy_id>", file=sys.stderr)
        sys.exit(1)
    vid = sys.argv[1].strip()
    info = fetch_vacancy(vid)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if info.get("error"):
        sys.exit(1)