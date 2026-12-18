#!/usr/bin/env python3
"""
score_titles.py — ЕДИНСТВЕННЫЙ SSOT для решения откликаться/пропускать.

Система: weighted scoring. Каждый сигнал даёт + или − баллы.
Сумма >= THRESHOLD → отклик. < THRESHOLD → пропуск.

Править ТОЛЬКО этот файл. Остальные скиллы вызывают через terminal().

Никаких instant return. Никаких score levels 0-5.
Только сложение и вычитание баллов, один порог.
"""

import sys
import os
import re as _re

THRESHOLD = 2


# ── Positive signals ───────────────────────────────────────────────────────

AI_KW = ["нейрон", "автоматизаци", "prompt", "промпт", "промт",
         "интегратор", "внедрени", "artificial intelligence",
         "искусственн"]
# → +3

# Короткие аббревиатуры — только как отдельный токен (word boundary).
# Иначе: "ai" матчит email/retail, "ml" матчит html/xml,
# "ии" матчит русские окончания -ции/-ии (реализации, продукции, площадей…).
AI_ABBREV = [
    r'(?<![a-z0-9])ai(?![a-z0-9])',
    r'(?<![a-z0-9])llm(?![a-z0-9])',
    r'(?<![a-z0-9])nlp(?![a-z0-9])',
    r'(?<![a-z0-9])ml(?![a-z0-9])',
    r'(?<![а-яё])ии(?![а-яё])',
]

LEAD_KW = ["руководител", "head", "lead", "директор", "director",
           "chief"]
# → +2

MKTG_KW = ["маркетинг", "marketing", "cmo", "growth", "crm",
           "retention", "sales", "b2b", "b2c",
           "сео", "seo", "продуктов", "product marketing",
           "реклам", "user acquisition", "affiliate",
           "бренд", "brand"]
# → +2

# Рядовой менеждер по продажам без AI/leadership — не совпадает ни с одним CV кандидата.
# Все его резюме C-level/руководительские. IC sales → −2.
PURE_SALES_RE = [r'менеджер по\s+\S*продаж']
# → −2

SENIOR_KW = ["senior", "старший", "ведущий", "главный"]
# → +1

MGMT_KW = ["менеджер", "manager"]
# → +1

# Профессии без явного AI-ключа, но релевантные
AI_ADJACENT = ["креативный продюсер"]
# → +2


# ── Negative signals ───────────────────────────────────────────────────────

IC_LOW = ["smm-менеджер", "smm manager", "crm-менеджер", "crm manager",
          "менеджер по онлайн-консультациям",
          "менеджер по консультациям",
          "менеджер по назначению встреч",
          "менеджер по работе с wildberries",
          "менеджер по wildberries"]
# → −3

PURE_DEV = ["python", "java", "golang", "rust", "c++", "c#",
            "php", "javascript", "typescript",
            "разработчик", "developer", "devops", "backend",
            "frontend", "fullstack", "программист"]
# → −2

HR_KW = ["по подбору персонала", "hr-менеджер", "hr manager",
         "рекрутер", "recruiter", "кадр", "подбор персонала",
         "people partner", "hr generalist",
         "менеджер по персоналу", "директор по персоналу",
         "hr director", "hrd", "hrbp", "hr bp"]
# → −2

DESIGN_KW = ["дизайнер", "designer", "копирайтер", "copywriter",
             "illustrator", "motion"]
# → −2

NARROW_KW = ["salesforce", "1c:erp", "1c-"]
# → −2

TEACHER_KW = ["преподавател", "учител", "педагог", "тренер", "методист"]
# → −2


# ── Instant block (всегда пропуск, даже с AI-ключами) ──────────────────────

BLOCKED = [
    "медицин", "врач", "клиническ", "фармацевт",
    "хирург", "стоматолог", "медсестр",
]


# ── Normalize ──────────────────────────────────────────────────────────────

def _normalize(t: str) -> str:
    """Убирает unicode-дефисы, схлопывает пробелы."""
    for ch in ['\u2011', '\u2012', '\u2013', '\u2014', '\u2015']:
        t = t.replace(ch, ' ')
    return _re.sub(r' +', ' ', t).strip()


# ── Score function ─────────────────────────────────────────────────────────

def score_title(title: str) -> tuple[int, dict[str, int]]:
    """
    Возвращает (points, signals).
    points >= THRESHOLD → отклик.
    signals — break-down: какие сигналы сработали и на сколько.
    """
    t = _normalize(title.lower())

    # 1. Instant block — медицина, стройка
    for kw in BLOCKED:
        if kw in t:
            return (-10, {"blocked": -10})

    signals: dict[str, int] = {}

    # 2. Positive signals
    if (any(k in t for k in AI_KW)
            or any(_re.search(p, t) for p in AI_ABBREV)
            or ("агент" in t and "агентств" not in t and "агентск" not in t)):
        signals["ai"] = 3

    if any(k in t for k in AI_ADJACENT):
        signals["ai_adjacent"] = 2

    if any(k in t for k in LEAD_KW):
        signals["leadership"] = 2

    if any(k in t for k in MKTG_KW):
        signals["marketing"] = 2

    if any(k in t for k in SENIOR_KW):
        signals["senior"] = 1

    if any(k in t for k in MGMT_KW):
        signals["management"] = 1

    # 3. Negative signals
    if any(k in t for k in IC_LOW):
        signals["ic_low"] = -3

    if any(_re.search(p, t) for p in PURE_SALES_RE):
        signals["ic_sales"] = -2

    if any(k in t for k in PURE_DEV):
        signals["dev"] = -2

    if any(k in t for k in HR_KW):
        signals["hr"] = -2

    if any(k in t for k in DESIGN_KW):
        signals["design"] = -2

    if any(k in t for k in NARROW_KW):
        signals["narrow"] = -2

    if any(k in t for k in TEACHER_KW):
        signals["teacher"] = -2

    points = sum(signals.values())
    return (points, signals)


# ── Choose CV (LLM, не Python) ────────────────────────────────────────────

def choose_cv(title: str) -> str:
    """Заглушка — CV выбирает LLM на этапе отклика. Критерии в SKILL.md."""
    return "llm"


# ── Main ───────────────────────────────────────────────────────────────────

def main() -> None:
    pairs: dict[str, str] = {}
    input_path = None

    if len(sys.argv) > 2 and sys.argv[1] == '--input':
        input_path = sys.argv[2]
        with open(input_path, 'r') as f:
            for line in f:
                line = line.strip()
                if '|' in line and not line.startswith('#'):
                    parts = line.split('|', 1)
                    pairs[parts[0]] = parts[1]
    elif not sys.stdin.isatty():
        for line in sys.stdin:
            line = line.strip()
            if '|' in line and not line.startswith('#'):
                parts = line.split('|', 1)
                pairs[parts[0]] = parts[1]
    else:
        print("Usage: python3 score_titles.py --input /path/to/ids_titles.txt")
        print("   or: cat ids_titles.txt | python3 score_titles.py")
        sys.exit(1)

    print(f"Scoring {len(pairs)} vacancies...  (threshold = {THRESHOLD})\n")

    apply_list: list[tuple[str, str, int, dict]] = []
    skip_list: list[tuple[str, str, int, dict]] = []

    for id_, title in sorted(pairs.items()):
        points, signals = score_title(title)
        if points >= THRESHOLD:
            apply_list.append((id_, title, points, signals))
        else:
            skip_list.append((id_, title, points, signals))

    # Print APPLY
    apply_list.sort(key=lambda x: -x[2])  # highest points first
    print(f"✅ ОТКЛИК — {len(apply_list)} вакансий\n")
    for id_, title, pts, sig in apply_list:
        if sig.get("blocked") == -10:
            sig_str = "⛔ blocked"
        elif sig:
            sig_str = " + ".join(f"{k}={v}" for k, v in sorted(sig.items()))
        else:
            sig_str = "no signals"
        print(f"  {pts:>3}  {id_:<12} {title[:56]:<56}  [{sig_str}]")
    print()

    # Print SKIP (first 15)
    skip_list.sort(key=lambda x: -x[2])  # highest points first
    print(f"⏭ ПРОПУСК — {len(skip_list)} вакансий")
    for id_, title, pts, sig in skip_list[:15]:
        if sig.get("blocked") == -10:
            sig_str = "⛔ blocked"
        elif sig:
            sig_str = " + ".join(f"{k}={v}" for k, v in sorted(sig.items()))
        else:
            sig_str = "no signals"
        print(f"  {pts:>3}  {id_:<12} {title[:56]:<56}  [{sig_str}]")
    if len(skip_list) > 15:
        print(f"  ... and {len(skip_list) - 15} more")
    print()

    print("=" * 60)
    print(f"Отклик (>{THRESHOLD}): {len(apply_list)}")
    print(f"Пропуск (<{THRESHOLD}): {len(skip_list)}")
    print(f"Средний балл apply: {sum(p for _, _, p, _ in apply_list) / max(len(apply_list), 1):.1f}")

    # Save files
    outdir = "/tmp"
    with open(os.path.join(outdir, "scored_apply.txt"), 'w') as f:
        for id_, title, pts, sig in apply_list:
            f.write(f"{id_}|{title}|{pts}\n")
    with open(os.path.join(outdir, "scored_skip.txt"), 'w') as f:
        for id_, title, pts, sig in skip_list:
            f.write(f"{id_}|{title}|{pts}\n")
    print(f"\nSaved: {outdir}/scored_apply.txt, {outdir}/scored_skip.txt")


if __name__ == "__main__":
    main()