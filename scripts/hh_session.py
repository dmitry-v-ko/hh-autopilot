"""Сессии заполнения анкет: одна папка на прогон — след процесса.

Зачем: нужны не только итоговые ответы, но и то, как шёл процесс — что открылось,
где форма ругалась, какие поля чинились, чем кончилось. Читает это сторож кронов
(зависшие сессии) и человек, который разбирает провал. Оценка процесса читает не отсюда,
а текстовую версию прогона рядом с логом (logs/hh-forms/answers/).

Раскладка:
  state/forms/sessions/<run_id>/meta.json     — что, куда, когда, чем кончилось
  state/forms/sessions/<run_id>/journal.txt   — строки журнала именно этого прогона
  state/forms/sessions/<run_id>/report.json   — что реально заполнено и что осталось
  state/forms/sessions/index.jsonl            — очередь на разбор (status: unreviewed)
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
SESSIONS = ROOT / "state/forms/sessions"
INDEX = SESSIONS / "index.jsonl"
LOGS = ROOT / "logs/hh-forms"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def start(url: str, role: str, form: str = "") -> str:
    """Открыть сессию до первого действия с формой."""
    ts = _now()
    slug = "".join(ch if ch.isalnum() else "-" for ch in (role or form or "form"))[:32].strip("-")
    run_id = f"{ts.strftime('%Y%m%dT%H%M%SZ')}-{slug or 'form'}"
    folder = SESSIONS / run_id
    folder.mkdir(parents=True, exist_ok=True)
    meta = {"run_id": run_id, "url": url, "role": role, "form": form,
            "started_at": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "pid": os.getpid(),
            "status": "running"}
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return run_id


def finish(run_id: str, exit_code: int, report_path: Path | None = None,
           extra: dict | None = None) -> dict:
    """Закрыть сессию: срез журнала, отчёт, запись в очередь на разбор."""
    folder = SESSIONS / run_id
    folder.mkdir(parents=True, exist_ok=True)
    meta_path = folder / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {"run_id": run_id}
    started = meta.get("started_at", "")
    day = started[:10]

    log_path = LOGS / f"{day}.log"
    lines = []
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if started and line[:20] >= started.replace("Z", "Z"):
                lines.append(line)
    (folder / "journal.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if report_path and Path(report_path).exists():
        shutil.copyfile(report_path, folder / "report.json")

    meta.update({"finished_at": _now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "exit_code": exit_code,
                 "journal_lines": len(lines),
                 "status": "unreviewed",
                 "score": None})
    if extra:
        meta.update(extra)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    INDEX.parent.mkdir(parents=True, exist_ok=True)
    with INDEX.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"run_id": run_id, "at": meta["finished_at"], "status": "unreviewed",
                             "url": meta.get("url"), "role": meta.get("role"),
                             "exit_code": exit_code}, ensure_ascii=False) + "\n")
    return meta


def pending() -> list[dict]:
    """Сессии без разбора, старые первыми (для ручного разбора и сторожа)."""
    if not INDEX.exists():
        return []
    latest: dict[str, dict] = {}
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        latest[row["run_id"]] = row
    rows = [r for r in latest.values() if r.get("status") == "unreviewed"]
    return sorted(rows, key=lambda r: r.get("at") or "")


def all_sessions() -> list[dict]:
    if not INDEX.exists():
        return []
    latest: dict[str, dict] = {}
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        latest[row["run_id"]] = row
    return sorted(latest.values(), key=lambda r: r.get("at") or "", reverse=True)


def set_status(run_id: str, status: str, score: float | None = None) -> None:
    folder = SESSIONS / run_id
    meta_path = folder / "meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["status"] = status
        if score is not None:
            meta["score"] = score
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    with INDEX.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"run_id": run_id, "at": _now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "status": status, "score": score}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        for r in all_sessions()[:20]:
            print(f"{r['run_id']}  {r.get('status')}  score={r.get('score')}  {r.get('role')}")
    else:
        print(json.dumps([r["run_id"] for r in pending()], ensure_ascii=False))
