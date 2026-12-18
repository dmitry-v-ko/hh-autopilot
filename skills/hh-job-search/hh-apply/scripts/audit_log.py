#!/usr/bin/env python3
"""Append one HH application attempt without rewriting or filtering history."""
import datetime
import fcntl
import json
import os
import re
import sys
import tempfile
from pathlib import Path


LOG_PATH = Path("/data/.hermes/profiles/orchestrator/application-log.json")
LOCK_PATH = LOG_PATH.with_name(LOG_PATH.name + ".lock")
PREVIOUS_PATH = LOG_PATH.with_name(LOG_PATH.name + ".prev")
WATERMARK_PATH = LOG_PATH.with_name(LOG_PATH.name + ".max-count")
BACKUP_DIR = LOG_PATH.parent / "backups" / "application-log-auto"


def load():
    if not LOG_PATH.is_file():
        return []
    try:
        data = json.loads(LOG_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("applications"), list):
            return data["applications"]
        raise ValueError("application ledger must be a list or {applications: [...]} document")
    except (json.JSONDecodeError, OSError, ValueError) as error:
        print(f"ERROR: refusing to append to invalid application ledger: {error}", file=sys.stderr)
        raise SystemExit(3)


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=path.name + ".", delete=False) as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
        temp_name = handle.name
    os.replace(temp_name, path)


def _same_event(entries, entry, window=600):
    """Та же вакансия, тот же статус, в пределах окна — это один и тот же случай, не второй слот."""
    vid = str(entry.get("vacancy_id") or "")
    status = str(entry.get("status") or "")
    if not vid or not status:
        return None
    try:
        stamp = datetime.datetime.fromisoformat(str(entry.get("timestamp")).replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=datetime.timezone.utc)
    for row in reversed(entries):
        if str(row.get("vacancy_id") or "") != vid or str(row.get("status") or "") != status:
            continue
        try:
            other = datetime.datetime.fromisoformat(str(row.get("timestamp")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if other.tzinfo is None:
            other = other.replace(tzinfo=datetime.timezone.utc)
        if abs((stamp - other).total_seconds()) <= window:
            return row
    return None


def save(entries):
    if LOG_PATH.exists():
        current = LOG_PATH.read_bytes()
        atomic_write(PREVIOUS_PATH, current)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        daily = BACKUP_DIR / f"application-log-{datetime.datetime.now(datetime.timezone.utc):%Y%m%d}.json"
        if not daily.exists():
            atomic_write(daily, current)
    payload = (json.dumps({"applications": entries}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    atomic_write(LOG_PATH, payload)


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "--json":
        print("Usage: audit_log.py --json '{...}'", file=sys.stderr)
        raise SystemExit(1)
    try:
        entry = json.loads(sys.argv[2])
    except json.JSONDecodeError as error:
        print(f"ERROR: invalid JSON: {error}", file=sys.stderr)
        raise SystemExit(1)

    entry.setdefault("timestamp", datetime.datetime.now(datetime.timezone.utc).isoformat())
    entry.setdefault("vacancy_url", "")
    entry.setdefault("title", "")
    entry.setdefault("company", "")
    entry.setdefault("resume_used", "")
    entry.setdefault("with_cl", False)
    entry.setdefault("cover_letter", "")
    entry.setdefault("cl_rejected_reason", None)
    entry.setdefault("submission_confirmed", False)
    entry["vacancy_url"] = entry.get("vacancy_url") or entry.get("url") or ""
    if not entry.get("vacancy_id"):
        match = re.search(r"(?:/vacancy/|vacancyId=)([0-9]+)", entry["vacancy_url"])
        if match:
            entry["vacancy_id"] = match.group(1)
    if entry.get("submission_confirmed") and not entry.get("vacancy_id"):
        print("ERROR: confirmed application requires a HH vacancy_id in vacancy_url", file=sys.stderr)
        raise SystemExit(2)
    if not entry.get("with_cl"):
        entry["cover_letter"] = ""
    else:
        # Путь — не письмо. Раньше сюда попадал путь к cl.txt, и замер читал длину
        # строки пути (69-74 знака) вместо письма: живой CL на 876 знаков считался
        # браком. Текст письма — единственное durable-доказательство того, что
        # работодатель прочитал; указатель на /tmp-файл и есть причина, по которой
        # доказательство исчезало при чистке кэша.
        raw = entry.get("cover_letter")
        if isinstance(raw, str):
            probe = raw.strip()
            if probe and "\n" not in probe and len(probe) < 400 and (
                    probe.startswith("/") or probe.startswith("~/")):
                path = Path(probe).expanduser()
                entry["cl_path"] = str(path)
                try:
                    entry["cover_letter"] = path.read_text(encoding="utf-8").strip()
                except OSError:
                    # Отклик с письмом, у которого нет текста, — не «мягкая деградация»,
                    # а ложь в журнале: строка утверждает with_cl, доказательства нет.
                    # Именно так 2026-12-05 пропали два письма (файл в cache/scratch
                    # убрала чистка 12-06), и замер честно считал их браком. Лучше
                    # отказать на записи, чем хранить непроверяемое «письмо было».
                    print(
                        f"ERROR: with_cl=true, но текст письма не читается: {path}. "
                        "Письмо с откликом не записывается без своего текста — "
                        "проверь путь или передай текст письма, а не имя файла.",
                        file=sys.stderr,
                    )
                    raise SystemExit(5)

    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOCK_PATH.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        entries = load()
        try:
            watermark = int(WATERMARK_PATH.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            watermark = len(entries)
        if len(entries) < watermark:
            print(
                f"ERROR: refusing append because application ledger shrank: "
                f"current={len(entries)} watermark={watermark}",
                file=sys.stderr,
            )
            raise SystemExit(4)
        twin = _same_event(entries, entry)
        if twin is not None:
            # Один отклик — одна строка. Второй вызов audit_log на том же шаге
            # (проверка после клика, повтор лога) писал ту же вакансию второй раз
            # с разницей в 6 секунд, и замер честно считал это повторной отправкой.
            for key, value in entry.items():
                if key in {"timestamp"} or value in (None, "", False, []):
                    continue
                if not twin.get(key):
                    twin[key] = value
            save(entries)
            print(f"MERGED duplicate row for {entry.get('vacancy_id', '?')} "
                  f"(status={entry.get('status', '?')}, окно 10 мин) — новых слотов не потрачено")
        else:
            entries.append(entry)
            save(entries)
            atomic_write(WATERMARK_PATH, f"{len(entries)}\n".encode("ascii"))
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    print(f"Logged {entry.get('with_cl', False) and 'with_cl' or 'without_cl'} for {entry.get('title', '?')} @ {entry.get('company', '?')}")


if __name__ == "__main__":
    main()
