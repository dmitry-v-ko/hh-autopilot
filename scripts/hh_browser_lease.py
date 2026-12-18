#!/usr/bin/env python3
"""Cross-process lease for complete HH browser workflows.

The generic agent-browser wrapper serializes individual CLI commands.  This
lease prevents separate discovery/apply agents from interleaving those
commands against the same persistent HH tab.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import secrets
import sys
import time
from pathlib import Path


STATE_PATH = Path(os.environ.get("HH_BROWSER_LEASE_STATE", "/tmp/hermes-hh-browser-lease.json"))
LOCK_PATH = Path(os.environ.get("HH_BROWSER_LEASE_LOCK", "/tmp/hermes-hh-browser-lease-state.lock"))
EXPECTED_OWNER = {
    "hermes-hh-browser-lease-discovery.json": "discovery",
    "hermes-hh-browser-lease-apply.json": "apply",
    "hermes-hh-browser-lease-chats.json": "chats",
}.get(STATE_PATH.name)
if EXPECTED_OWNER:
    # Legacy callers keep their workflow identity but share one physical browser.
    STATE_PATH = STATE_PATH.with_name("hermes-hh-browser-lease.json")
    LOCK_PATH = STATE_PATH.with_name("hermes-hh-browser-lease-state.lock")
PROBE_OWNER = "hh-probe"
DEFAULT_TTL = 5 * 60
DEFAULT_MAX_COMMANDS = 200


def _load(now: float) -> dict | None:
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if float(state.get("expires_at", 0)) <= now:
        try:
            STATE_PATH.unlink()
        except FileNotFoundError:
            pass
        return None
    return state


def _save(state: dict) -> None:
    tmp = STATE_PATH.with_suffix(f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, STATE_PATH)


def _locked(action):
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOCK_PATH.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        return action()


def acquire(owner: str, ttl: int, max_commands: int) -> int:
    def action() -> int:
        now = time.time()
        current = _load(now)
        if current and current.get("owner") == PROBE_OWNER and owner != PROBE_OWNER:
            # hh-probe — служебная проба сессии: она не держит работу и не имеет
            # права блокировать настоящий workflow. Забираем lease себе.
            print(f"HH_BROWSER_PROBE_PREEMPTED by={owner}", file=sys.stderr)
            current = None
        if current:
            remaining = max(1, int(float(current["expires_at"]) - now))
            print(f"HH_BROWSER_BUSY owner={current.get('owner', 'unknown')} expires_in={remaining}s", file=sys.stderr)
            return 75
        token = secrets.token_hex(16)
        _save({"owner": owner, "token": token, "ttl": ttl, "max_commands": max_commands,
               "command_count": 0, "acquired_at": now, "expires_at": now + ttl})
        print(token)
        return 0

    return _locked(action)


def check(token: str) -> int:
    def action() -> int:
        now = time.time()
        current = _load(now)
        if not current:
            return 0
        if not token or not secrets.compare_digest(token, str(current.get("token", ""))):
            remaining = max(1, int(float(current["expires_at"]) - now))
            print(f"HH_BROWSER_BUSY owner={current.get('owner', 'unknown')} expires_in={remaining}s", file=sys.stderr)
            return 75
        current["expires_at"] = now + int(current.get("ttl", DEFAULT_TTL))
        _save(current)
        return 0

    return _locked(action)


def consume(token: str) -> int:
    def action() -> int:
        now = time.time()
        current = _load(now)
        if not current:
            return 0
        if not token or not secrets.compare_digest(token, str(current.get("token", ""))):
            remaining = max(1, int(float(current["expires_at"]) - now))
            print(f"HH_BROWSER_BUSY owner={current.get('owner', 'unknown')} expires_in={remaining}s", file=sys.stderr)
            return 75
        used = int(current.get("command_count", 0))
        maximum = int(current.get("max_commands", DEFAULT_MAX_COMMANDS))
        if used >= maximum:
            print(f"HH_BROWSER_ACTION_BUDGET_EXHAUSTED used={used} max={maximum}", file=sys.stderr)
            return 76
        current["command_count"] = used + 1
        current["expires_at"] = now + int(current.get("ttl", DEFAULT_TTL))
        _save(current)
        return 0

    return _locked(action)


def consume_active() -> int:
    """Charge the currently active workflow lease without transporting its token.

    The cron preflight and the model run are separate processes. Environment
    exported by preflight is not inherited by the model process, so requiring
    that token in the wrapper made every otherwise valid browser command fail.
    Acquisition remains exclusive; this command only consumes an existing
    lease and never creates one.
    """
    def action() -> int:
        now = time.time()
        current = _load(now)
        if not current:
            print("HH_BROWSER_LEASE_REQUIRED", file=sys.stderr)
            return 75
        if EXPECTED_OWNER and current.get("owner") != EXPECTED_OWNER:
            print("HH_BROWSER_LEASE_NOT_OWNED", file=sys.stderr)
            return 75
        used = int(current.get("command_count", 0))
        maximum = int(current.get("max_commands", DEFAULT_MAX_COMMANDS))
        if used >= maximum:
            print(f"HH_BROWSER_ACTION_BUDGET_EXHAUSTED used={used} max={maximum}", file=sys.stderr)
            return 76
        current["command_count"] = used + 1
        current["expires_at"] = now + int(current.get("ttl", DEFAULT_TTL))
        _save(current)
        return 0

    return _locked(action)


def set_budget(token: str, maximum: int, ttl: int) -> int:
    def action() -> int:
        now = time.time()
        current = _load(now)
        if not current or not token or not secrets.compare_digest(token, str(current.get("token", ""))):
            print("HH_BROWSER_LEASE_NOT_OWNED", file=sys.stderr)
            return 75
        current.update({"ttl": ttl, "max_commands": maximum, "command_count": 0, "expires_at": now + ttl})
        _save(current)
        return 0

    return _locked(action)


def release(token: str) -> int:
    def action() -> int:
        current = _load(time.time())
        if not current:
            return 0
        if not token or not secrets.compare_digest(token, str(current.get("token", ""))):
            print(f"HH_BROWSER_LEASE_NOT_OWNED owner={current.get('owner', 'unknown')}", file=sys.stderr)
            return 75
        try:
            STATE_PATH.unlink()
        except FileNotFoundError:
            pass
        return 0

    return _locked(action)


def release_active() -> int:
    """Release the active local workflow lease after its terminal report."""
    def action() -> int:
        current = _load(time.time())
        if not current:
            return 0
        if EXPECTED_OWNER and current.get("owner") != EXPECTED_OWNER:
            print("HH_BROWSER_LEASE_NOT_OWNED", file=sys.stderr)
            return 75
        try:
            STATE_PATH.unlink()
        except FileNotFoundError:
            pass
        print(f"HH_BROWSER_LEASE_RELEASED owner={current.get('owner', 'unknown')}")
        return 0

    return _locked(action)


def status() -> int:
    def action() -> int:
        now = time.time()
        current = _load(now)
        if not current:
            print("HH_BROWSER_LEASE_FREE")
            return 0
        remaining = max(1, int(float(current["expires_at"]) - now))
        print(f"HH_BROWSER_LEASE_ACTIVE owner={current.get('owner', 'unknown')} expires_in={remaining}s commands={current.get('command_count', 0)}/{current.get('max_commands', DEFAULT_MAX_COMMANDS)}")
        return 0

    return _locked(action)


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    acquire_parser = sub.add_parser("acquire")
    acquire_parser.add_argument("owner")
    acquire_parser.add_argument("--ttl", type=int, default=DEFAULT_TTL)
    acquire_parser.add_argument("--max-commands", type=int, default=DEFAULT_MAX_COMMANDS)
    check_parser = sub.add_parser("check")
    check_parser.add_argument("--token", default="")
    consume_parser = sub.add_parser("consume")
    consume_parser.add_argument("--token", default="")
    sub.add_parser("consume-active")
    budget_parser = sub.add_parser("set-budget")
    budget_parser.add_argument("token")
    budget_parser.add_argument("max_commands", type=int)
    budget_parser.add_argument("--ttl", type=int, default=DEFAULT_TTL)
    release_parser = sub.add_parser("release")
    release_parser.add_argument("token")
    sub.add_parser("release-active")
    sub.add_parser("status")
    args = parser.parse_args()
    if args.command == "acquire":
        if args.ttl < 60:
            parser.error("--ttl must be at least 60 seconds")
        if args.max_commands < 1:
            parser.error("--max-commands must be positive")
        return acquire(args.owner, args.ttl, args.max_commands)
    if args.command == "check":
        return check(args.token)
    if args.command == "consume":
        return consume(args.token)
    if args.command == "consume-active":
        return consume_active()
    if args.command == "set-budget":
        if args.max_commands < 1 or args.ttl < 60:
            parser.error("budget must be positive and --ttl at least 60 seconds")
        return set_budget(args.token, args.max_commands, args.ttl)
    if args.command == "release":
        return release(args.token)
    if args.command == "release-active":
        return release_active()
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
