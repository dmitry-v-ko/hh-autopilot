#!/usr/bin/env python3
"""Подтверждение в чат HH после реально отправленной анкеты.

Usage: hh_form_chat_confirm.py <out.json> <chat_id>

Пишет в чат одну короткую строку: анкета заполнена и отправлена, когда ждать
следующий шаг. Никаких перечней полей и блоков — работодателю это не нужно.
Ничего не отправляет, если форма приём не подтвердила (submitted != True) или
подтверждение по этому чату уже было.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
LOG = ROOT / "state/forms/chat_confirmations.jsonl"
SEND = ROOT / "scripts/hh_chat_send.py"

# служебные поля формы, которые в перечень не идут
SKIP_WORDS = ("контакт", "согласие", "нейросети и электронная торговля",
              "условия и выход на работу")


def blocks(report: dict) -> list[str]:
    names: list[str] = []
    for sec in report.get("sections_state") or []:
        for item in (sec.get("filled") or []) + (sec.get("chosen") or []):
            name = (item.get("field") or "").strip().rstrip("*").strip()
            if not name or any(w in name.lower() for w in SKIP_WORDS):
                continue
            if name not in names:
                names.append(name)
    return names


def compose(report: dict) -> str:
    """Короткая строка в чат: что сделано и когда ждать следующий шаг.

    Никаких перечней полей: работодатель видит анкету сам, ему нужен только
    факт отправки и следующий шаг. Роль вакансии тоже не называем — чат и так
    про одну вакансию.
    """
    return "Заполнил анкету. Когда ждать следующий шаг?"


def already(chat_id: str, url: str) -> bool:
    if not LOG.exists():
        return False
    for line in LOG.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if str(row.get("chat_id")) == chat_id and row.get("url") == url:
            return True
    return False


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    out = Path(sys.argv[1])
    chat_id = str(sys.argv[2]).strip()
    if not out.exists():
        print("CONFIRM skip: нет отчёта по анкете")
        return 0
    report = json.loads(out.read_text(encoding="utf-8"))
    url = report.get("url") or ""
    if not report.get("submitted"):
        print("CONFIRM skip: форма приём не подтвердила")
        return 0
    if already(chat_id, url):
        print("CONFIRM skip: подтверждение уже было")
        return 0
    text = compose(report)
    tmp = ROOT / "state/forms" / f"confirm_{chat_id}.txt"
    tmp.write_text(text, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SEND), chat_id, str(tmp)],
                          capture_output=True, text=True, timeout=420)
    tail = (proc.stdout or "").strip().splitlines()[-1:] or [""]
    ok = proc.returncode == 0 and "ok=True" in (proc.stdout or "")
    if ok:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"chat_id": chat_id, "url": url,
                                 "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 "text": text, "chars": len(text)}, ensure_ascii=False) + "\n")
        print(f"CONFIRM_SENT chat={chat_id} chars={len(text)}")
    else:
        print(f"CONFIRM_FAILED chat={chat_id} rc={proc.returncode} {tail[0]}")
    return 0 if ok else 7


if __name__ == "__main__":
    raise SystemExit(main())
