"""Текстовая версия каждой анкеты: «вопрос — ответ», по файлу на прогон.

Этот файл — единственный вход для оценки процесса. Поэтому в нём не только вопросы и ответы,
но и машиночитаемые строки (Отправлено, Причина, База, Полей, Расхождений): адаптер
`scripts/selfimprove/adapters/hh_forms.py` читает только их и ничего больше не опрашивает.

Зачем текст вообще: JSON-дамп перезаписывается на следующем прогоне той же формы, а лог —
отладочный след. Остаётся вопрос «что именно ушло работодателю» — отвечает этот файл.

Место: logs/hh-forms/answers/<YYYY-MM-DD>/<run_id>.md — рядом с логом дня.
Срок: RETENTION_DAYS, по умолчанию 120 — столько же живёт лог hh-forms (общий семидневный
срок уборки их не трогает). Держать в согласии с блоком 1b в scripts/disk_cleanup.sh.

  python3 scripts/hh_answers_log.py --backfill     # снять текст с уже лежащих дампов (--force — перезаписать)
  python3 scripts/hh_answers_log.py --prune        # удалить старше срока
  python3 scripts/hh_answers_log.py --list         # что лежит
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
ANSWERS_DIR = ROOT / "logs/hh-forms/answers"
STATE = ROOT / "state/forms"

RETENTION_DAYS = 120

META_RE = re.compile(r"^(Анкета|Ссылка|Прогон|Снято|Код выхода|Отправлено|Причина|База|Полей|"
                     r"Расхождений при вводе):\s*(.*)$")


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _kb_stats() -> tuple[int, int]:
    """Тем с данными из всех тем — чтобы файл сам отвечал на вопрос о покрытии базы."""
    path = STATE / "knowledge.json"
    if not path.exists():
        return 0, 0
    try:
        kb = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0, 0
    topics = kb.get("topics") or []
    ready = [t for t in topics if (t.get("facts") or t.get("fact_refs") or (t.get("answers") or {}))]
    return len(ready), len(topics)


def _text(value) -> str:
    """Ответ бывает списком (чекбоксы) — в журнал он идёт строкой, а не падает на .strip().

    Без этого текстовая копия анкеты не писалась вовсе: `'list' object has no
    attribute 'strip'` роняло весь `write_transcript` после удачного заполнения
    (FELFRI, 2026-12-14).
    """
    if isinstance(value, (list, tuple)):
        return "; ".join(str(v).strip() for v in value if str(v).strip())
    return str(value or "").strip()


def _counts(report: dict) -> dict[str, int]:
    total = required = missing_req = filled = mismatches = 0
    missing_idx = {str(m.get("idx")) for m in report.get("missing") or [] if isinstance(m, dict)}
    for sec in report.get("sections") or []:
        for f in sec.get("fields") or []:
            idx = str(f.get("idx"))
            total += 1
            req = bool(f.get("required"))
            required += 1 if req else 0
            answer = _text(f.get("chosen") or f.get("value"))
            filled += 1 if answer else 0
            if req and idx in missing_idx:
                missing_req += 1
    for sec in report.get("sections_state") or []:
        mismatches += len(sec.get("mismatches") or [])
    if total == 0:
        # Дамп без `sections` — прогон шёл вне раннера (живая сессия, ручной сабмит) и сохранил
        # только состояние разделов: что заполнено, что выбрано. Это единственный след такого
        # прогона, и раньше он читался как «Полей: 0, с ответом 0», хотя форма приняла ответы.
        for sec in report.get("sections_state") or []:
            filled += len(sec.get("filled") or []) + len(sec.get("chosen") or [])
        total = filled
    return {"total": total, "required": required, "missing_req": missing_req,
            "filled": filled, "missing_all": max(total - filled, 0), "mismatches": mismatches}


def render(report: dict, run_id: str = "", exit_code: int | None = None,
           reason: str = "") -> str:
    url = report.get("url") or ""
    role = report.get("role") or ""
    dumped = report.get("dumped_at") or ""
    submitted = bool(report.get("submitted"))
    conf = ""
    if isinstance(report.get("confirmation"), dict):
        conf = (report["confirmation"].get("text") or "").strip()
    elif isinstance(report.get("confirmation"), str):
        conf = report["confirmation"].strip()

    c = _counts(report)
    ready, topics = _kb_stats()

    lines = [f"Анкета: {role or 'без названия'}",
             f"Ссылка: {url}",
             f"Прогон: {run_id or '—'}",
             f"Снято: {dumped or '—'}"]
    if exit_code is not None:
        lines.append(f"Код выхода: {exit_code}")
    lines.append(f"Отправлено: {'да' if submitted else 'нет'}")
    if conf:
        lines.append(f"Причина: форма подтвердила приём — {conf}")
    elif reason:
        lines.append(f"Причина: {reason}")
    elif not submitted:
        stalled = report.get("stalled") or {}
        incomplete = str(report.get("incomplete") or "")
        if stalled:
            lines.append(f"Причина: не отправлено — форма не перешла дальше страницы "
                         f"{stalled.get('section')}, обязательных без ответа "
                         f"{stalled.get('required_empty')}")
        elif incomplete.startswith("empty_page"):
            lines.append(f"Причина: не отправлено — страница {incomplete.split(':')[-1]} "
                         f"не отдала полей, форма не готова")
        elif c["missing_req"]:
            lines.append(f"Причина: не отправлено — {c['missing_req']} обязательных полей ждут кандидата")
        else:
            lines.append("Причина: не отправлено — форма снята без сабмита")
    lines.append(f"База: тем с данными {ready} из {topics}")
    lines.append(f"Полей: {c['total']}, с ответом {c['filled']}, без ответа {c['missing_all']}, "
                 f"обязательных {c['required']}, ушло кандидату {c['missing_req']}")
    lines.append(f"Расхождений при вводе: {c['mismatches']}")
    lines.append("")

    missing = {str(m.get("idx")) for m in report.get("missing") or [] if isinstance(m, dict)}
    for sec in report.get("sections") or []:
        name = str(sec.get("section") or "").strip()
        if name:
            lines.append(f"## Раздел {name}")
        for f in sec.get("fields") or []:
            idx = str(f.get("idx"))
            req = " (обязательное)" if f.get("required") else ""
            title = (f.get("title") or "").replace("\n", " ").strip()
            hint = (f.get("hint") or "").replace("\n", " ").strip()
            answer = _text(f.get("chosen") or f.get("value"))
            lines.append(f"[{idx}] {title}{req}")
            if hint:
                lines.append(f"    подсказка: {hint}")
            if answer:
                lines.append(f"    ответ: {answer}")
            elif idx in missing:
                lines.append("    ответ: — ушло кандидату, поля не было")
            elif f.get("options"):
                lines.append("    ответ: — вариант не выбран")
            else:
                lines.append("    ответ: — пусто")
        lines.append("")

    if not any((sec.get("fields") for sec in report.get("sections") or [])) \
            and report.get("sections_state"):
        # Прогон вне раннера: вопросы не сняты, но что ушло — записано по разделам.
        for n, sec in enumerate(report.get("sections_state") or [], 1):
            lines.append(f"## Раздел {sec.get('section') or n}")
            for item in sec.get("filled") or []:
                title = (item.get("field") or "").strip() or "без названия"
                value = _text(item.get("value") or item.get("answer"))
                lines.append(f"[текст] {title}")
                lines.append(f"    ответ: {value}" if value
                             else "    ответ: заполнено (значение в дампе не сохранено)")
            for item in sec.get("chosen") or []:
                title = (item.get("field") or "").strip() or "без названия"
                value = _text(item.get("chosen") or item.get("value"))
                lines.append(f"[выбор] {title}")
                lines.append(f"    ответ: {value}" if value
                             else "    ответ: вариант выбран (значение в дампе не сохранено)")
            lines.append("")
        lines.append("Перечень полей с вопросами этот прогон не сохранил: он шёл вне раннера, "
                     "дамп держит только состояние разделов. Число ответов — ровно то, что "
                     "форма приняла при отправке; текст ответов в дампе не записан.")
        lines.append("")

    if missing:
        lines.append("Индексы, которые ушли кандидату: "
                     + ", ".join(sorted(missing, key=lambda x: int(x) if x.isdigit() else 0)))
    return "\n".join(lines).rstrip() + "\n"


def target_path(run_id: str, report: dict | None = None, day: str = "") -> Path:
    if not day and report:
        day = (report.get("dumped_at") or "")[:10]
    day = day or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    name = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return ANSWERS_DIR / day / f"{name}.md"


def write_transcript(report: dict, run_id: str = "", exit_code: int | None = None,
                     reason: str = "", force: bool = False) -> Path:
    """Записать текст анкеты. Существующий файл не затирается без force."""
    path = target_path(run_id, report)
    if path.exists() and not force:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(report, run_id, exit_code, reason), encoding="utf-8")
    return path


def write_blocked(run_id: str, url: str = "", role: str = "", reason: str = "") -> Path:
    """Прогон, не дошедший до страницы: тоже попытка, значит тоже файл — но короткий."""
    path = target_path(run_id, None)
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    ready, topics = _kb_stats()
    text = "\n".join([
        f"Анкета: {role or 'без названия'}",
        f"Ссылка: {url}",
        f"Прогон: {run_id or '—'}",
        f"Снято: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "Код выхода: 5",
        "Отправлено: нет",
        f"Причина: {reason or 'прогон не дошёл до страницы формы'}",
        f"База: тем с данными {ready} из {topics}",
        "Полей: 0, с ответом 0, без ответа 0, обязательных 0, ушло кандидату 0",
        "Расхождений при вводе: 0",
        "",
        "Форма не открывалась: страница не загружена, полей не снято.",
    ])
    path.write_text(text + "\n", encoding="utf-8")
    return path


def parse(path: Path) -> dict:
    """Мета файла в словарь. Толерантно: чего нет — того нет."""
    meta: dict[str, str] = {"path": str(path)}
    try:
        head = path.read_text(encoding="utf-8").splitlines()[:16]
    except OSError:
        return meta
    for line in head:
        m = META_RE.match(line.strip())
        if m:
            meta[m.group(1)] = m.group(2).strip()
    return meta


def transcripts() -> list[dict]:
    if not ANSWERS_DIR.exists():
        return []
    return [parse(p) for p in sorted(ANSWERS_DIR.rglob("*.md"))]


def prune(retention_days: int = RETENTION_DAYS) -> int:
    if not ANSWERS_DIR.exists():
        return 0
    cutoff = time.time() - retention_days * 86400
    deleted = 0
    for path in ANSWERS_DIR.rglob("*.md"):
        if path.stat().st_mtime < cutoff:
            path.unlink()
            deleted += 1
    for day in sorted(ANSWERS_DIR.iterdir(), reverse=True):
        if day.is_dir() and not any(day.iterdir()):
            day.rmdir()
    return deleted


def backfill(force: bool = False) -> int:
    """Снять текст с дампов в state/forms. Прогон из дампа не восстановить — id из даты снятия."""
    written = 0
    for path in sorted(STATE.glob("*.json")):
        if path.name in {"knowledge.json", "answers.json"}:
            continue
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, dict):
            continue
        if "sections" not in report and not report.get("sections_state"):
            continue
        if not report.get("dumped_at"):
            # Дамп без времени снятия: время файла и есть время снятия.
            report["dumped_at"] = datetime.fromtimestamp(
                path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
        stamp = (report.get("dumped_at") or "")[:19].replace("-", "").replace(":", "")
        run_id = f"{stamp or 'dump'}-{path.stem}-backfill"
        before = target_path(run_id, report)
        if before.exists() and not force:
            continue
        out = write_transcript(report, run_id, force=force)
        written += 1
        print(f"  {_rel(out)}")
    return written


def main(argv: list[str]) -> int:
    if "--prune" in argv:
        days = int(argv[argv.index("--days") + 1]) if "--days" in argv else RETENTION_DAYS
        print(f"ANSWERS удалено старше {days} дн.: {prune(days)}")
        return 0
    if "--backfill" in argv:
        print(f"ANSWERS записано из дампов: {backfill(force='--force' in argv)}")
        return 0
    if "--list" in argv:
        rows = transcripts()
        for row in rows:
            print(f"{_rel(Path(row['path']))}  отправлено={row.get('Отправлено', '—')}  "
                  f"полей={row.get('Полей', '—')}")
        print(f"всего: {len(rows)}, срок хранения {RETENTION_DAYS} дн.")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
