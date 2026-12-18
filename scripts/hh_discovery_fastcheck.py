#!/usr/bin/env python3
"""Skip a discovery model run only when its entire one-page HH result is known.

This runs under the discovery browser lease, before the cron agent wakes. Any
uncertainty falls through to the normal discovery flow.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

import yaml


ROOT = Path("/data/.hermes/profiles/orchestrator")
CONFIG = ROOT / "skills/hh-job-search/config.yaml"
PROFILE = ROOT / ".chrome-hh-discovery"
METRICS = ROOT / "state/hh_discovery_fastcheck.jsonl"
BROWSER = "/usr/local/bin/agent-browser"

EXTRACT = r'''JSON.stringify({
  host: location.hostname,
  ids: [...document.querySelectorAll('[data-qa="serp-item__title"]')]
    .map(a => (a.href.match(/\/vacancy\/(\d+)/) || [])[1])
    .filter(Boolean),
  next: [...document.querySelectorAll('[data-qa="pager-page"]')]
    .some(a => Number(new URL(a.href).searchParams.get('page')) > 0)
    || document.querySelectorAll('[data-qa="serp-item__title"]').length >=
       Number(new URL(location.href).searchParams.get('items_on_page') || 50)
})'''


def sources() -> list[tuple[str, str]]:
    search = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["search"]
    fixed = search["urls"]
    result = [(name, fixed[name]) for name in ("by_resume", "ai_keyword", "ii_keyword")]
    result.extend((item["name"], item["url"]) for item in search["by_resume_urls"])
    return result


def source_index(now: dt.datetime, count: int) -> int:
    # Two UTC search slots per day; keep the source sequence continuous overnight.
    day = int(now.timestamp() // 86400)
    slot = (now.hour - 7) // 6
    return (day * 2 + slot) % count


def known_ids() -> set[str]:
    rejected = ROOT / "state/hh_rejected_ids.txt"
    known = set(rejected.read_text().split()) if rejected.exists() else set()
    ledger = ROOT / "application-log.json"
    if ledger.exists():
        for item in json.loads(ledger.read_text(encoding="utf-8")).get("applications", []):
            terminal = str(item.get("status") or "") in {
                "submitted", "already_applied", "already_applied_on_hh"
            }
            if (terminal or item.get("submission_confirmed")) and item.get("vacancy_id"):
                known.add(str(item["vacancy_id"]))
    # Responses made outside this pipeline (another resume, manual apply) never
    # reach the ledger. Starring one of those fills a Favorite slot that the
    # apply run then has to spend on «Откликнуться другим резюме», so discovery
    # must not star it at all — see state/hh_applied_ids_live.json.
    live = ROOT / "state/hh_applied_ids_live.json"
    if live.exists():
        try:
            known.update(str(item) for item in
                         json.loads(live.read_text(encoding="utf-8")).get("ids", []))
        except (OSError, ValueError):
            pass
    return known


def pending_count() -> int:
    pending = ROOT / "state/hh_pending_favorites.json"
    if not pending.exists():
        return 0
    return len(json.loads(pending.read_text(encoding="utf-8")).get("items", []))


def browser_page(url: str) -> dict:
    command = [BROWSER, "--profile", str(PROFILE)]
    subprocess.run(command + ["open", url], check=True, capture_output=True, text=True, timeout=45)
    result = subprocess.run(command + ["eval", EXTRACT], check=True, capture_output=True, text=True, timeout=30)
    value = json.loads(result.stdout.strip())
    return json.loads(value) if isinstance(value, str) else value


def record(data: dict) -> None:
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    with METRICS.open("a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        handle.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    timestamp = now.isoformat()
    try:
        available = sources()
        index = source_index(now, len(available))
        name, url = available[index]
        metric = {"ts": timestamp, "source_index": index, "source": name}
        if pending_count():
            metric.update(status="pending_queue", skipped_agent=False)
            record(metric)
            print("DISCOVERY_FASTCHECK pending_queue")
            return 0
        page = browser_page(url)
        ids = set(page.get("ids") or [])
        if page.get("host") not in {"hh.ru", "www.hh.ru"} or not ids:
            raise ValueError("search page not verified")
        known = known_ids()
        unseen = ids - known
        no_next = page.get("next") is False
        skip = no_next and not unseen
        metric.update(status="all_known_one_page" if skip else "search_required",
                      page1_total=len(ids), page1_unseen=len(unseen),
                      page1_has_next=not no_next, skipped_agent=skip)
        record(metric)
        print("DISCOVERY_FASTCHECK " + json.dumps(metric, ensure_ascii=False, separators=(",", ":")))
        return 10 if skip else 0
    except Exception as exc:
        # A broken browser or missing state must never hide vacancies.
        record({"ts": timestamp, "status": "error", "error_type": type(exc).__name__, "skipped_agent": False})
        print("DISCOVERY_FASTCHECK_ERROR " + type(exc).__name__)
        return 0


if __name__ == "__main__":
    sys.exit(main())
