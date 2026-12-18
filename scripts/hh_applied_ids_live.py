#!/usr/bin/env python3
"""Live «already answered» set for the whole HH account — one list, no card opens.

Why this exists: a Favorite can be starred while the account has *already*
answered that vacancy with another resume. The ledger knows only our own writes,
so before this script the only way to find out was to open the card and read
«Откликнуться другим резюме» — after the slot had already been spent. Between
2026-11-22 and 2026-12-02 that cost 23 of 38 attempts (see
domains/hh/INTENT-hh-apply.md, criterion `no_repeats`).

The «Отклики и приглашения» page lists every vacancy the account has a response
to, newest first, 26 per page. Three pages cover the recent window: all 23 of
those wasted attempts were on page 0–2. The page is fetched once per apply
preflight under the lease the caller already holds.

The set only grows: an id that appeared on the responses page means a response
exists and stays true, so a page that renders fewer cards (deleted negotiation)
must not erase it. A failed or implausible fetch writes nothing and exits 3 —
the caller keeps working exactly as before.

  python3 scripts/hh_applied_ids_live.py            # fetch and refresh the cache
  python3 scripts/hh_applied_ids_live.py --self-test  # pagination logic, no browser
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
PROFILE = Path(os.environ.get("HH_BROWSER_PROFILE", ROOT / ".chrome-hh-apply"))
AB = ["/usr/local/bin/agent-browser", "--profile", str(PROFILE)]
CACHE = ROOT / "state" / "hh_applied_ids_live.json"
FLAT = ROOT / "state" / "hh_applied_ids_live.txt"

BASE = "https://hh.ru/applicant/negotiations?filter=all"
MAX_PAGES = 6
MIN_SANE_IDS = 5
SCHEMA = 2  # 1 collected every vacancy link on the page (recommendations included)

EXTRACT = ('JSON.stringify([...new Set([...document.querySelectorAll('
           '\'[data-qa="negotiations-item"] a[href*="/vacancy/"]\')]'
           '.map(a=>(a.href.match(/\\/vacancy\\/(\\d+)/)||[])[1]).filter(Boolean))])')

PAGE_STATE = ('JSON.stringify({host:location.hostname,'
              'title:(document.title||""),'
              'h1:((document.querySelector("h1")||{}).innerText||"").trim(),'
              'login:!!document.querySelector(\'input[type=password]\')'
              '||/войти|sign in|log in/i.test((document.title||""))})')


def parse_eval(raw: str):
    value = json.loads(raw)
    return json.loads(value) if isinstance(value, str) else value


def page_url(index: int) -> str:
    return BASE if not index else f"{BASE}&page={index}"


def collect(fetch_page) -> tuple[list[str], int]:
    """Walk response pages until a page repeats or dries up.

    `fetch_page(index)` returns `(ids, state)`; `state` carries host/title/h1 so
    a login wall can never be mistaken for an empty responses list.
    """
    seen: list[str] = []
    known: set[str] = set()
    pages = 0
    for index in range(MAX_PAGES):
        ids, state = fetch_page(index)
        pages += 1
        if str(state.get("host") or "") not in {"hh.ru", "www.hh.ru"}:
            raise RuntimeError(f"page {index}: unexpected host {state.get('host')!r}")
        if state.get("login"):
            raise RuntimeError(f"page {index}: login wall")
        if index == 0:
            blob = f"{state.get('title') or ''} {state.get('h1') or ''}".lower()
            if not any(marker in blob for marker in
                       ("applications and invitations", "отклики и приглашения")):
                raise RuntimeError(f"page 0: not the responses page ({blob.strip()[:60]!r})")
        fresh: list[str] = []
        for item in ids:
            if item in known:
                continue
            known.add(item)
            fresh.append(item)
        if not fresh:
            break
        seen.extend(fresh)
        if len(ids) < 5:  # short page = last page
            break
    if len(seen) < MIN_SANE_IDS:
        raise RuntimeError(f"only {len(seen)} ids — keeping the previous cache")
    return seen, pages


def browser_fetch(index: int):
    url = page_url(index)
    command = [*AB, "open", url]
    subprocess.run(command, check=True, capture_output=True, text=True, timeout=45)
    time.sleep(2)
    state = parse_eval(subprocess.run([*AB, "eval", PAGE_STATE], check=True,
                                      capture_output=True, text=True, timeout=30).stdout)
    ids = parse_eval(subprocess.run([*AB, "eval", EXTRACT], check=True,
                                    capture_output=True, text=True, timeout=30).stdout)
    return [str(item) for item in ids], state


def previous_ids() -> set[str]:
    try:
        payload = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if payload.get("schema") != SCHEMA:  # an older extractor's set is not comparable
        return set()
    return {str(item) for item in payload.get("ids", [])}


def write_cache(ids: set[str], pages: int) -> None:
    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": BASE,
        "schema": SCHEMA,
        "pages": pages,
        "ids": sorted(ids),
    }
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=CACHE.parent,
                                     delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False)
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(CACHE)
    FLAT.write_text("\n".join(payload["ids"]) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true",
                        help="exercise pagination logic on fixtures, never touch the browser")
    args = parser.parse_args()

    if args.self_test:
        def fixture(pages: list[list[str]]):
            def fetch(index: int):
                ids = pages[index] if index < len(pages) else []
                return ids, {"host": "hh.ru", "title": "Applications and invitations", "h1": ""}
            return fetch

        first, second, third = ([str(i) for i in range(1000, 1026)],
                                [str(i) for i in range(1026, 1052)],
                                ["1052"] * 26)  # last page repeats: must stop, not loop
        got, pages = collect(fixture([first, second, third]))
        assert pages == 4, pages          # page 3 is empty, so the walk stops there
        assert len(got) == 53, len(got)   # the repeated page adds its id exactly once
        assert got[0] == "1000" and got[-1] == "1052", got[-1]

        try:  # a short page is the last page, and 3 ids is below the sane floor
            collect(fixture([first[:3]]))
        except RuntimeError as error:
            assert "previous cache" in str(error), error
        else:
            raise AssertionError("short page bypassed the sane floor")

        def login_wall(index: int):
            return [], {"host": "hh.ru", "title": "Вход", "login": True}

        try:
            collect(login_wall)
        except RuntimeError as error:
            assert "login" in str(error).lower(), error
        else:
            raise AssertionError("login wall was accepted as an empty list")

        try:
            collect(fixture([["1", "2"]]))
        except RuntimeError as error:
            assert "previous cache" in str(error), error
        else:
            raise AssertionError("implausibly small list was written")

        print("SELF_TEST ok")
        return 0

    try:
        ids, pages = collect(browser_fetch)
    except Exception as error:  # noqa: BLE001 — caller decides, cache stays untouched
        print(f"APPLIED_LIVE_FETCH_FAILED {type(error).__name__}: {error}", file=sys.stderr)
        return 3
    merged = previous_ids() | set(ids)
    write_cache(merged, pages)
    print(f"APPLIED_LIVE_FETCH ok pages={pages} fetched={len(ids)} total={len(merged)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
