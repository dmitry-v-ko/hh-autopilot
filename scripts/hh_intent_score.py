"""Оценка навыка анкет против его интента — тонкая обёртка над общим ядром.

Раньше здесь жил отдельный замер с зашитыми весами. Теперь веса, цели и стоп-сигналы
читаются из шапки `domains/hh/INTENT-hh-forms.md`, а мерит общее ядро
`scripts/selfimprove/core.py` через адаптер `scripts/selfimprove/adapters/hh_forms.py`.
Файл оставлен ради кронов и привычных флагов; логики замера здесь нет.

  python3 scripts/hh_intent_score.py                # оценка + разрывы
  python3 scripts/hh_intent_score.py --json         # машинно
  python3 scripts/hh_intent_score.py --to-backlog   # разрывы -> общая очередь
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path("/data/.hermes/profiles/orchestrator")
sys.path.insert(0, str(ROOT / "scripts/selfimprove"))
sys.path.insert(0, str(ROOT / "scripts"))

import core  # noqa: E402

SKILL = "hh-forms"


def main(argv: list[str]) -> int:
    try:
        result = core.measure(SKILL)
    except Exception as exc:  # noqa: BLE001
        print(f"HH_INTENT ERROR {exc}")
        return 1

    if "--json" in argv:
        import json
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0

    print(f"HH_INTENT score={result['score']}/10 threshold={result['threshold']} "
          f"({result['verdict']})")
    for c in result["criteria"]:
        mark = "!" if c["below_target"] else " "
        print(f" {mark} {c['name']:<15} {c['value']:>4}/10 вес {c['weight']:>2.0f}%  {c['note']}")
    for gap in result["gaps"]:
        print(f"   - [{gap['priority']}] {gap['criterion']}: {gap['change']}")
    if "--to-backlog" in argv:
        added = core.to_backlog(result)
        print(f"HH_INTENT added={added} score={result['score']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
