#!/usr/bin/env python3
"""Вход в Google: где он есть и как перенести его в профиль анкет.

Формы Google для этих вакансий настроены «только для вошедших», поэтому анкета
не открывается анонимно. Вход делает человек один раз на живом экране
(профиль .chrome-live). Дальше сессия живёт в куках профиля, и её можно
перенести в профиль, которым работает автоматика, — пароль не нужен нигде.

  python3 scripts/hh_google_session.py check   # путь профиля с живой сессией
  python3 scripts/hh_google_session.py sync    # перенести куки в профиль анкет
  python3 scripts/hh_google_session.py status  # по всем профилям: сколько кук живёт
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
TARGET = Path("/data/.hermes/profiles/orchestrator/.chrome-hh-chats")
SOURCES = [TARGET, ROOT / ".chrome-live", ROOT / ".chrome-hh", ROOT / ".chrome-hh-apply"]
NAMES = ("SID", "HSID", "SSID", "APISID", "SAPISID", "__Secure-1PSID", "__Secure-3PSID")


def _db(profile: Path) -> Path:
    return profile / "Default" / "Cookies"


def _alive(profile: Path) -> int:
    """Сколько google-кук в профиле ещё не истекли."""
    db = _db(profile)
    if not db.exists():
        return 0
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
        marks = ",".join("?" * len(NAMES))
        now = time.time()
        n = con.execute(
            f"select count(*) from cookies where host_key like '%google.com' "
            f"and name in ({marks}) and (expires_utc = 0 or expires_utc/1000000-11644473600 > ?)",
            (*NAMES, now),
        ).fetchone()[0]
        con.close()
        return int(n)
    except Exception:  # noqa: BLE001
        return 0


def check() -> int:
    for profile in SOURCES:
        if _alive(profile):
            print(profile)
            return 0
    return 1


def sync() -> int:
    """Копия сессии из живого профиля в профиль анкет: одинаковые строки заменяются."""
    src = next((p for p in SOURCES if p != TARGET and _alive(p)), None)
    if src is None:
        print("NOSESSION")
        return 1
    if not _db(TARGET).exists():
        print(f"NOTARGET {_db(TARGET)}")
        return 1
    con = sqlite3.connect(str(_db(TARGET)), timeout=15)
    con.execute("attach database ? as live", (str(_db(src)),))
    cols = [r[1] for r in con.execute("pragma main.table_info(cookies)")]
    common = [c for c in cols if c in [r[1] for r in con.execute("pragma live.table_info(cookies)")]]
    fields = ",".join(common)
    con.execute(
        f"delete from main.cookies where host_key like '%google.com' "
        f"and name in ({','.join('?' * len(NAMES))})", NAMES)
    con.execute(
        "insert or replace into main.cookies (%s) select %s from live.cookies "
        "where host_key like '%%google.com'" % (fields, fields))
    con.commit()
    n = con.execute("select count(*) from main.cookies where host_key like '%google.com'").fetchone()[0]
    con.execute("detach database live")
    con.close()
    print(f"SYNCED {n} from {src.name}")
    return 0


def status() -> int:
    for profile in SOURCES:
        print(f"{'живая' if _alive(profile) else '  нет'} google={_alive(profile):<3} {profile}")
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "sync":
        return sync()
    if cmd == "check":
        return check()
    return status()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
