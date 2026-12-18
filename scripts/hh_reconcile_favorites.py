#!/usr/bin/env python3
"""Inventory and optionally remove terminal HH Favorites.

The default is a read-only dry run.  `--apply` removes live-applied and
terminal ledger entries from native Favorites after preserving blocked items
in the durable pending-user queue.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path


ROOT = Path("/data/.hermes/profiles/orchestrator")
PROFILE = Path(os.environ.get("HH_BROWSER_PROFILE", ROOT / ".chrome-hh-apply"))
LEASE = ROOT / "scripts/hh_browser_lease.py"
WATCHDOG = ROOT / "scripts/hh-session-watchdog.sh"
LEDGER = ROOT / "application-log.json"
PENDING = ROOT / "state/hh_pending_asks.json"
AB = ["/usr/local/bin/agent-browser", "--profile", str(PROFILE)]


def run(command: list[str], env: dict[str, str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, env=env, text=True, capture_output=True, check=check)


def parse_eval(raw: str):
    value = json.loads(raw)
    return json.loads(value) if isinstance(value, str) else value


def ab(env: dict[str, str], *args: str) -> str:
    try:
        return run([*AB, *args], env).stdout.strip()
    except subprocess.CalledProcessError as error:
        # HH can finish rendering while third-party resources keep navigation pending.
        if args[0] == "open" and "Operation timed out" in (error.stderr or ""):
            current = run([*AB, "get", "url"], env).stdout.strip()
            if current == args[1]:
                ready = json.loads(run([*AB, "eval", "document.readyState"], env).stdout)
                if ready in {"interactive", "complete"}:
                    return ""
        raise


def latest_ledger() -> dict[str, dict]:
    try:
        rows = json.loads(LEDGER.read_text(encoding="utf-8")).get("applications", [])
    except (OSError, json.JSONDecodeError):
        rows = []
    latest: dict[str, tuple[tuple[str, int], dict]] = {}
    for index, row in enumerate(rows):
        vacancy_id = str(row.get("vacancy_id") or row.get("id") or "").strip()
        if not vacancy_id:
            continue
        key = (str(row.get("timestamp") or ""), index)
        if vacancy_id not in latest or key >= latest[vacancy_id][0]:
            latest[vacancy_id] = (key, row)
    return {vacancy_id: item[1] for vacancy_id, item in latest.items()}


def collect_favorites(env: dict[str, str]) -> list[dict]:
    ab(env, "open", "https://hh.ru/applicant/favorites?tab=vacancies")
    ab(env, "wait", "1200")
    current = ab(env, "get", "url")
    if not current.startswith("https://hh.ru/applicant/favorites?tab=vacancies"):
        raise RuntimeError(f"unexpected Favorites URL: {current}")
    pages = parse_eval(ab(env, "eval", '''(()=>{const u=new URL(location.href);const nums=[...document.querySelectorAll('a[href*="page="]')].map(a=>Number(new URL(a.href).searchParams.get('page'))).filter(Number.isFinite);const max=Math.max(0,...nums);return JSON.stringify(Array.from({length:max+1},(_,i)=>{const p=new URL(u);if(i)p.searchParams.set('page',String(i));else p.searchParams.delete('page');return p.href}))})()'''))
    records: dict[str, dict] = {}
    extract = r'''JSON.stringify([...document.querySelectorAll('[data-qa="vacancy-serp__vacancy"]')].map(card=>{const a=[...card.querySelectorAll('a[href*="/vacancy/"]')].find(x=>/\/vacancy\/\d+/.test(x.href));if(!a)return null;const m=a.href.match(/\/vacancy\/(\d+)/);return m?{id:m[1],title:a.innerText.trim(),url:a.href.split('?')[0],live_applied:!!card.querySelector('[data-qa="vacancy-serp__vacancy_responded"]')||/You have applied|Вы откликнулись/i.test(card.innerText),live_apply:!!card.querySelector('[data-qa="vacancy-serp__vacancy_response"]')||/Apply|Откликнуться/i.test(card.innerText),archived:/Вакансия в архиве|The vacancy is archived|vacancy is archived/i.test(card.innerText)}:null}).filter(Boolean))'''
    for page in pages or ["https://hh.ru/applicant/favorites?tab=vacancies"]:
        ab(env, "open", page)
        ab(env, "wait", "900")
        for record in parse_eval(ab(env, "eval", extract)):
            records[record["id"]] = record
    return list(records.values())


def classify(record: dict, ledger: dict[str, dict]) -> tuple[str, dict]:
    row = ledger.get(record["id"], {})
    status = str(row.get("status") or "")
    # An archived vacancy is dead on HH: nobody can respond to it any more, so the
    # like is pure noise in Favorites and it must never take an apply slot. Checked
    # before every ledger branch because it is true whether or not we applied.
    if record.get("archived"):
        return "terminal_archived", row
    if record["live_applied"]:
        return "terminal_applied", row
    if record["live_apply"] and status in {"submitted", "applied", "already_applied_on_hh"}:
        return "ledger_conflict", row
    if status in {"submitted", "applied", "already_applied_on_hh"}:
        return "terminal_applied", row
    if status == "skipped":
        return "terminal_skipped", row
    if status == "blocked":
        reason = str(row.get("reason") or row.get("blocked_reason") or row.get("block_reason") or "")
        if reason == "resume_visibility_hidden":
            return "actionable_retry", row
        return "pending_user", row
    if status == "retry":
        return "actionable_retry", row
    return "actionable", row


def preserve_pending(record: dict, row: dict) -> None:
    try:
        data = json.loads(PENDING.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {"pending": []}
    pending = data.setdefault("pending", [])
    if any(str(item.get("vacancy_id") or "") == record["id"] for item in pending):
        return
    pending.append({
        "vacancy_id": record["id"],
        "title": record["title"],
        "company": str(row.get("company") or ""),
        "vacancy_url": record["url"],
        "reason": str(row.get("reason") or row.get("blocked_reason") or row.get("block_reason") or "blocked; see application ledger"),
        "resume_used": str(row.get("resume_used") or row.get("resume_title") or ""),
        "asked_at": str(row.get("timestamp") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
    })
    PENDING.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=PENDING.parent, delete=False) as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_name = handle.name
    os.replace(temp_name, PENDING)


VISIBLE_FAVORITE_STATE = r'''JSON.stringify({active:[...document.querySelectorAll('[data-qa="vacancy-body-mark-favorite_true"],[data-qa="vacancy-search-mark-favorite_true"]')].some(element=>element.offsetParent!==null)})'''

# A plain element.click() is registered as success by HH's Magritte widgets while
# the star never flips on old/archived vacancies, so the whole preflight aborted
# on leftover terminal Favorites. Dispatch a real pointer sequence instead and
# poll the visible state after each attempt.
TOGGLE_FAVORITE = r'''JSON.stringify({clicked:(()=>{const elements=[...document.querySelectorAll('[data-qa="vacancy-body-mark-favorite_true"],[data-qa="vacancy-search-mark-favorite_true"]')];const element=elements.find(item=>item.offsetParent!==null);if(!element)return false;const b=element.getBoundingClientRect();if(element.focus)element.focus();element.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,clientX:b.x+8,clientY:b.y+8}));element.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,clientX:b.x+8,clientY:b.y+8}));element.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:b.x+8,clientY:b.y+8}));return true})()})'''


PAGES_JS = r'''JSON.stringify((()=>{const u=new URL(location.href);const nums=[...document.querySelectorAll('a[href*="page="]')].map(a=>Number(new URL(a.href).searchParams.get('page'))).filter(Number.isFinite);const max=Math.max(0,...nums);return Array.from({length:max+1},(_,i)=>{const p=new URL(u);if(i)p.searchParams.set('page',String(i));else p.searchParams.delete('page');return p.href})})())'''


def unfavorite_in_list(env: dict[str, str], ids: set[str]) -> set[str]:
    """Remove likes straight from the Favorites list, without opening vacancies.

    Opening a vacancy page per removal costs a page view each (133 cards = 133
    navigations per sweep) and every one of them is a chance to meet a captcha.
    The list card carries its own star (`vacancy-search-mark-favorite_true`), and
    a real pointer sequence on it flips the like the same way the vacancy-page
    star does. Returns the ids that are still liked.
    """
    remaining = set(ids)
    for _attempt in range(3):
        if not remaining:
            break
        ab(env, "open", "https://hh.ru/applicant/favorites?tab=vacancies")
        ab(env, "wait", "1200")
        try:
            pages = parse_eval(ab(env, "eval", PAGES_JS))
        except Exception:
            pages = []
        if not pages:
            pages = ["https://hh.ru/applicant/favorites?tab=vacancies"]
        touched = False
        for page in pages:
            if not remaining:
                break
            ab(env, "open", page)
            ab(env, "wait", "900")
            on_page = set(parse_eval(ab(env, "eval", '''JSON.stringify([...document.querySelectorAll('a[href*="/vacancy/"]')].map(a=>(a.href.match(/\\/vacancy\\/(\\d+)/)||[])[1]).filter(Boolean))''')))
            for vacancy_id in sorted(remaining & on_page):
                result = parse_eval(ab(env, "eval", STAR_CLICK_ON_CARD.replace("__ID__", vacancy_id)))
                if not result.get("found"):
                    continue
                if result.get("already"):
                    remaining.discard(vacancy_id)
                    continue
                touched = True
                ab(env, "wait", "700")
                if not parse_eval(ab(env, "eval", STAR_STATE_ON_CARD.replace("__ID__", vacancy_id))).get("active"):
                    remaining.discard(vacancy_id)
        if not touched:
            break
    return remaining


STAR_CLICK_ON_CARD = r'''JSON.stringify((()=>{const id="__ID__";const anchor=[...document.querySelectorAll('a[href*="/vacancy/"]')].find(x=>x.href.includes("/vacancy/"+id));if(!anchor)return {found:false};const card=anchor.closest('[data-qa="vacancy-serp__vacancy"]');if(!card)return {found:false};const star=card.querySelector('[data-qa="vacancy-search-mark-favorite_true"]');if(!star)return {found:true,already:true};const b=star.getBoundingClientRect();if(star.focus)star.focus();for(const type of ['pointerover','pointerenter','pointerdown','pointerup']){star.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,view:window,clientX:b.x+b.width/2,clientY:b.y+b.height/2}))}star.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:b.x+b.width/2,clientY:b.y+b.height/2}));return {found:true,clicked:true}})())'''

STAR_STATE_ON_CARD = r'''JSON.stringify((()=>{const id="__ID__";const anchor=[...document.querySelectorAll('a[href*="/vacancy/"]')].find(x=>x.href.includes("/vacancy/"+id));if(!anchor)return {active:false,gone:true};const card=anchor.closest('[data-qa="vacancy-serp__vacancy"]');if(!card)return {active:false,gone:true};return {active:!!card.querySelector('[data-qa="vacancy-search-mark-favorite_true"]')}})())'''


def unfavorite(env: dict[str, str], record: dict) -> bool:
    ab(env, "open", record["url"])
    ab(env, "wait", "900")
    for _attempt in range(2):
        state = parse_eval(ab(env, "eval", VISIBLE_FAVORITE_STATE))
        if not state.get("active"):
            return True
        result = parse_eval(ab(env, "eval", TOGGLE_FAVORITE))
        if not result.get("clicked"):
            return False
        for _poll in range(4):
            ab(env, "wait", "800")
            if not parse_eval(ab(env, "eval", VISIBLE_FAVORITE_STATE)).get("active"):
                return True
    return False


def write_inventory(records: list[dict], classified: list, counts: Counter) -> None:
    """Persist the sweep so the discovery backpressure gate needs no browser.

    state/hh_backlog_gate.py decides whether discovery may add new Favorites
    while the apply cron is behind; it reads this file instead of opening HH.
    """
    from datetime import datetime, timezone

    inventory_path = ROOT / "state" / "hh_favorites_inventory.json"
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(records),
        "counts": dict(sorted(counts.items())),
        "items": [
            {"id": record.get("id"), "title": (record.get("title") or "")[:120], "category": category,
             "archived": bool(record.get("archived"))}
            for record, category, _ in classified
        ],
    }
    inventory_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = inventory_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(inventory_path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="remove terminal entries after inventory")
    parser.add_argument("--use-current-lease", action="store_true", help="reuse HH_BROWSER_LEASE_TOKEN from the caller")
    args = parser.parse_args()
    env = {**os.environ, "HOME": str(ROOT / "home")}
    env.setdefault("HH_BROWSER_PROFILE", str(PROFILE))
    env.setdefault("HH_BROWSER_SESSION", "hermes-hh-apply")
    env.setdefault("HH_BROWSER_LEASE_STATE", "/tmp/hermes-hh-browser-lease-apply.json")
    env.setdefault("HH_BROWSER_LEASE_LOCK", "/tmp/hermes-hh-browser-lease-apply.lock")
    env.pop("AGENT_BROWSER_SOCKET_DIR", None)
    owns_lease = not args.use_current_lease
    if owns_lease:
        # The lease owner must match the workflow the state file represents: a
        # profile ending in -apply is validated against owner="apply" by
        # hh_browser_lease.py (EXPECTED_OWNER), so acquiring as "reconcile" made
        # every browser call fail with HH_BROWSER_LEASE_NOT_OWNED.
        lease_owner = "discovery" if "discovery" in str(PROFILE) else "apply"
        lease = run([sys.executable, str(LEASE), "acquire", lease_owner, "--ttl", "1200", "--max-commands", "500"], env, check=False)
        if lease.returncode:
            print(lease.stderr.strip() or "DEFERRED_BROWSER_BUSY", file=sys.stderr)
            return lease.returncode
        token = lease.stdout.strip()
        env["HH_BROWSER_LEASE_TOKEN"] = token
    else:
        token = env.get("HH_BROWSER_LEASE_TOKEN", "")
        checked = run([sys.executable, str(LEASE), "check", "--token", token], env, check=False)
        if checked.returncode:
            print(checked.stderr.strip() or "HH_BROWSER_LEASE_NOT_OWNED", file=sys.stderr)
            return checked.returncode
    try:
        run([str(WATCHDOG)], env)
        records = collect_favorites(env)
        ledger = latest_ledger()
        classified = [(record, *classify(record, ledger)) for record in records]
        counts = Counter(category for _, category, _ in classified)
        print("HH_FAVORITES_RECONCILE", "mode=apply" if args.apply else "mode=dry-run", f"total={len(records)}", " ".join(f"{k}={v}" for k, v in sorted(counts.items())))
        write_inventory(records, classified, counts)
        for record, category, row in classified:
            print(f"{record['id']}\t{category}\t{record['title'][:100]}")
        if not args.apply:
            return 0
        removed = 0
        failed = 0
        targets = [(record, category, row) for record, category, row in classified
                   if category in {"terminal_applied", "terminal_skipped", "terminal_archived", "pending_user"}]
        for record, category, row in targets:
            if category == "pending_user":
                preserve_pending(record, row)
        # List-level removal first: one navigation per page instead of one per vacancy.
        still_liked = unfavorite_in_list(env, {record["id"] for record, _c, _r in targets})
        removed += len({record["id"] for record, _c, _r in targets}) - len(still_liked)
        for record, _category, _row in targets:
            if record["id"] not in still_liked:
                continue
            if unfavorite(env, record):
                removed += 1
            else:
                failed += 1
                print(f"UNFAVORITE_FAILED id={record['id']}", file=sys.stderr)
        print(f"HH_FAVORITES_CLEANUP removed={removed} failed={failed}")
        return 1 if failed else 0
    finally:
        if owns_lease:
            run([sys.executable, str(LEASE), "release", token], env, check=False)


if __name__ == "__main__":
    raise SystemExit(main())
