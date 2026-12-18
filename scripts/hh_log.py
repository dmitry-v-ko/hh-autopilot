"""Датированный журнал для HH-скриптов: logs/<ключ>/YYYY-MM-DD.log.

Зачем: строчный лог с датой в имени файла можно просто открыть и прочитать
за нужный день, не фильтруя гигантский общий лог. Ротация по возрасту — 120 дней.
"""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
LOGS = ROOT / "logs"
KEEP_DAYS = 120


def _prune(folder: Path) -> None:
    files = sorted(folder.glob("*.log"))
    for old in files[:-KEEP_DAYS]:
        try:
            old.unlink()
        except OSError:
            pass


def log(msg: str, key: str = "hh-forms", echo: bool = True) -> str:
    """Дописать строку в файл сегодняшнего дня и вернуть её."""
    ts = datetime.now(timezone.utc)
    line = f"{ts.strftime('%Y-%m-%dT%H:%M:%SZ')} {msg}"
    folder = LOGS / key
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{ts.strftime('%Y-%m-%d')}.log"
    fresh = not path.exists()
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    if fresh:
        _prune(folder)
    if echo:
        print(line, flush=True)
    return line


def tail(key: str = "hh-forms", day: str | None = None, lines: int = 40) -> list[str]:
    folder = LOGS / key
    day = day or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = folder / f"{day}.log"
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()[-lines:]


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "tail":
        for row in tail(*sys.argv[2:3], lines=60):
            print(row)
    else:
        log("journal self-test " + (sys.argv[1] if len(sys.argv) > 1 else "ok"))
