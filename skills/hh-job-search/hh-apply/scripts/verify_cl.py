#!/usr/bin/env python3
"""Verify cover letter against hh-apply rules BEFORE sending.

Usage:
    python3 verify_cl.py --cl 'CL text' --title 'title' --company 'Company' --vacancy 'desc' --evidence /tmp/cv_share/profile/context/
    python3 verify_cl.py --file /tmp/cl_123.txt --title '...' --company '...' --vacancy /tmp/vac.txt
    python3 verify_cl.py --test-all

All checks must pass for exit 0. Exit 1 = CL should NOT be sent.
Exit 2 = mandatory CL failed (HH requires CL but CL is invalid) → skip vacancy.
"""

import hashlib
import json
import os
import re
import sys

CL_LOG = "/data/.hermes/profiles/orchestrator/application-log.json"
EVIDENCE_DIR = "/tmp/cv_share/profile/context"
RECENT_WINDOW = 20

FORBIDDEN_PHRASES = [
    "стрессоустойчив", "коммуникабельн", "ответственн",
    "быстро обучаюсь", "легко обучаюсь", "проактивн",
    "ориентирован на результат", "нацелен на результат",
    "командный игрок", "team player",
]


def read_file(path):
    if not path or not os.path.isfile(path):
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def fingerprint(text):
    t = text.lower()
    t = re.sub(r"[^a-zа-яё0-9\s]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def load_recent_cls():
    if not os.path.isfile(CL_LOG):
        return []
    try:
        with open(CL_LOG, "r", encoding="utf-8") as f:
            data = json.load(f)
        entries = data if isinstance(data, list) else data.get("applications", [])
        return [e for e in entries if e.get("with_cl")][-RECENT_WINDOW:]
    except (json.JSONDecodeError, IOError):
        return []


def verify(cl, title="", company="", vacancy_text="", evidence_dir=EVIDENCE_DIR):
    """Run all checks. Returns dict with overall bool and details."""
    details = {}
    all_ok = True
    is_mandatory = os.environ.get("HH_MANDATORY_CL") == "1"

    def check(name, ok, msg=""):
        nonlocal all_ok
        details[name] = (bool(ok), msg)
        if not ok:
            all_ok = False

    # 1. Length
    check("max_500", len(cl) <= 500, f"{len(cl)} chars (limit 500)")

    # 2. Forbidden intros
    check("no_zdravstvuyte", "здравствуйте" not in cl.lower())
    check("no_dobry_den", "добрый день" not in cl.lower())
    check("no_hello", "hello" not in cl.lower())
    check("no_privet", "привет" not in cl.lower())
    check("no_name_intro", "меня зовут" not in cl.lower())
    check("no_zainteresovala_vacancy", "заинтересовала ваша вакансия" not in cl.lower())
    check("no_zainteresovala_position", "меня заинтересовала" not in cl.lower())
    check("no_thanks", "спасибо" not in cl.lower())

    # 3. Personality traits
    hits = [w for w in FORBIDDEN_PHRASES if w in cl.lower()]
    check("no_personality_traits", not hits, ", ".join(hits) if hits else "")

    # 4. Russian language
    check("russian_language", any(ord(c) > 1024 for c in cl))

    # 5. Human, direct prose rather than an application preamble or keyword dump
    check(
        "no_application_meta_intro",
        not re.search(
            r"^\s*(?:я\s+)?(?:откликаюсь|подаю\s+отклик|хочу\s+откликнуться|"
            r"пишу\s+(?:вам\s+)?по\s+поводу)",
            cl,
            re.IGNORECASE,
        ),
        "start with relevant fit, not the act of applying",
    )

    company_slogan_opening = False
    if company:
        company_slogan_opening = bool(
            re.match(rf"^\s*{re.escape(company)}\s*[—–:-]", cl, re.IGNORECASE)
        )
    check(
        "no_company_slogan_opening",
        not company_slogan_opening,
        "do not open by explaining the employer to itself",
    )

    sentences = [
        part.strip()
        for part in re.split(r"(?<=[.!?])\s+", cl.strip())
        if part.strip()
    ]
    check(
        "connected_prose",
        3 <= len(sentences) <= 5,
        f"{len(sentences)} sentences (expected 3-5)",
    )

    latin_terms = re.findall(r"(?<![А-Яа-яЁё])[A-Za-z][A-Za-z0-9+./-]{1,}", cl)
    check(
        "no_jargon_stack",
        len(latin_terms) <= 6,
        f"{len(latin_terms)} Latin terms (limit 6): {', '.join(latin_terms[:8])}",
    )

    weak_closer = bool(
        re.search(
            r"(?:^|[.!?]\s*)готов(?:а)?\s+(?:расти|применить|выстроить|"
            r"построить|собрать|масштабировать|внедрить)[^.!?]*[.!?]?\s*$",
            cl,
            re.IGNORECASE,
        )
    )
    check(
        "no_generic_promise_closer",
        not weak_closer,
        "end with credible value, not a generic promise",
    )

    # 6. Not a generic profile summary — must reference role or company
    if title or company:
        cl_fp = fingerprint(cl)
        role_tokens = [w for w in fingerprint(title).split() if len(w) > 3]
        company_tokens = [w for w in fingerprint(company).split() if len(w) > 3]
        found_role = any(tok in cl_fp for tok in role_tokens)
        found_company = any(tok in cl_fp for tok in company_tokens) if company_tokens else False
        found_vacancy_context = False
        if vacancy_text:
            cl_terms = set(re.findall(r"[^\W\d_]{4,}", cl_fp, flags=re.UNICODE))
            vacancy_terms = set(re.findall(r"[^\W\d_]{4,}", fingerprint(vacancy_text), flags=re.UNICODE))
            found_vacancy_context = len(cl_terms & vacancy_terms) >= 2
        if not found_role and not found_company and not found_vacancy_context:
            check("not_generic_summary", False,
                  f"no reference to role ('{title}'), company ('{company}'), or vacancy context in CL")
        else:
            check("not_generic_summary", True)
    else:
        check("not_generic_summary", True)

    # 6. Near-duplicate with recent CLs
    dup = None
    cl_fp_hash = hashlib.md5(fingerprint(cl).encode()).hexdigest()
    for entry in load_recent_cls():
        old_cl = entry.get("cover_letter", "")
        if not old_cl or not isinstance(old_cl, str):
            continue
        if hashlib.md5(fingerprint(old_cl).encode()).hexdigest() == cl_fp_hash:
            dup = f"near-duplicate of CL sent to {entry.get('title', '?')} @ {entry.get('company', '?')}"
            break
    check("not_duplicate", dup is None, dup or "")

    # 7. Match with vacancy requirements
    if vacancy_text:
        vac_lower = fingerprint(vacancy_text)
        cl_terms = set(re.findall(r"[a-zа-яё]{4,}", fingerprint(cl)))
        vac_terms = set(re.findall(r"[a-zа-яё]{4,}", vac_lower))
        overlap = cl_terms & vac_terms
        # Require overlap of at least 2 terms OR at least 1 term if vacancy is short
        min_overlap = 1 if len(vacancy_text.strip()) < 200 else 2
        if len(vacancy_text.strip()) > 100 and len(overlap) < min_overlap:
            check("matches_vacancy", False, f"only {len(overlap)} terms overlap with vacancy text")
        else:
            check("matches_vacancy", True, f"{len(overlap)} overlapping terms")
    else:
        check("matches_vacancy", True, "no vacancy text provided — skipped")

    # 8. Traceable facts from evidence
    if evidence_dir and os.path.isdir(evidence_dir):
        ctx_file = os.path.join(evidence_dir, "candidate_combined_context.md")
        combined = read_file(ctx_file).lower()
        if not combined:
            for f in sorted(os.listdir(evidence_dir)):
                if f.endswith((".md", ".yaml", ".txt")):
                    combined += read_file(os.path.join(evidence_dir, f)).lower() + "\n"
        if combined:
            metrics = re.findall(
                r"(?:[$€₽]\s*)?\d+(?:[.,]\d+)?\+?%?|[xх×]\s*\d+(?:[.,]\d+)?",
                cl,
                flags=re.IGNORECASE,
            )
            normalized_evidence = combined.replace(" ", "").lower()
            missing = [
                m for m in metrics
                if m.replace(" ", "").lower() not in normalized_evidence
            ]
            if missing:
                check("facts_traceable", False, f"metric(s) not in evidence: {', '.join(missing[:3])}")
            else:
                check("facts_traceable", True, "all numeric claims found in evidence" if metrics else "no numeric claims")
        else:
            check("facts_traceable", True, "no evidence files — skipped")
    else:
        check("facts_traceable", True, "evidence dir missing — skipped")

    return {"overall": all_ok, "details": details, "mandatory": is_mandatory}


def run_tests():
    failures = 0

    def t(name, condition):
        nonlocal failures
        print(f"  {'PASS' if condition else 'FAIL'}  {name}")
        if not condition:
            failures += 1

    # Test 1: bad CL — generic profile summary for a sales role
    bad_cl = "AI Lead · Внедрял AI-агентов, CRM-автоматизацию. {{CLIENT_BRAND}} (+40% LTV), Магнит. Запускал AI-воронки с 0 до revenue. Ищу роль где AI даёт измеримый результат."
    r1 = verify(bad_cl, title="Менеджер по продажам", company="Рога и Копыта",
                vacancy_text="Ищем менеджера по продажам с опытом в B2B. Холодные звонки, переговоры, работа с возражениями.",
                evidence_dir="/nonexistent")
    t("T1 bad CL (generic summary) → FAIL", not r1["overall"])

    # Test 2: same bad CL for a different vacancy → still fail (generic)
    r2 = verify(bad_cl, title="PR-менеджер", company="Другая Компания",
                vacancy_text="Ищем PR-менеджера для работы со СМИ и блогерами.", evidence_dir="/nonexistent")
    t("T2 same bad CL, second vacancy → FAIL", not r2["overall"])

    # Test 3: CL without confirmed fact
    no_fact = "Отлично подхожу на эту роль. У меня 10 лет опыта. Буду полезен компании."
    r3 = verify(no_fact, title="Менеджер", company="ООО Пример",
                vacancy_text="Ищем менеджера с опытом от 3 лет в продажах.", evidence_dir="/nonexistent")
    t("T3 no confirmed fact → FAIL", not r3["overall"])

    # Test 4: CL not connected to vacancy requirement
    mismatch = "Руководил маркетингом в {{CLIENT_BRAND}}. Рост выручки +68%."
    r4 = verify(mismatch, title="Backend-разработчик Python", company="ООО Тех",
                vacancy_text="Пишем микросервисы на Python, Kafka, PostgreSQL. Docker, Kubernetes, asyncio.",
                evidence_dir="/nonexistent")
    t("T4 CL not matching vacancy reqs → FAIL", not r4["overall"])

    # Test 5: valid CL fixture
    valid_cl = "Внедрил AI-агентов в WhatsApp-воронку для {{CLIENT_BRAND}}: конверсия +2.6x, затраты -46%. В вакансии указана работа с CRM-автоматизацией — моя специализация. Построю систему AI-коммуникаций под ваши процессы."
    r5 = verify(valid_cl, title="CRM-маркетолог", company="{{CLIENT_BRAND}}",
                vacancy_text="Ищем CRM-маркетолога для автоматизации коммуникаций и внедрения AI-инструментов в клиентские процессы.",
                evidence_dir="/nonexistent")
    t("T5 valid CL → PASS", r5["overall"])

    print(f"\n{'ALL TESTS PASSED' if failures == 0 else f'{failures} TEST(S) FAILED'}")
    sys.exit(0 if failures == 0 else 1)


def main():
    args = sys.argv[1:]

    if "--test-all" in args or "--test-valid" in args or "--test-bad" in args:
        run_tests()
        return

    # Parse args
    def get_flag(flag, default=""):
        for i, a in enumerate(args):
            if a == flag and i + 1 < len(args):
                return args[i + 1]
        return default

    cl_text = ""
    if "--cl" in args:
        cl_text = get_flag("--cl").strip()
    elif "--file" in args:
        cl_text = read_file(get_flag("--file")).strip()

    if not cl_text:
        print("ERROR: No cover letter text provided")
        print("Usage: python3 verify_cl.py --cl '...' [--title ...] [--company ...] [--vacancy ...] [--evidence ...]")
        sys.exit(1)

    title = get_flag("--title")
    company = get_flag("--company")
    vacancy_arg = get_flag("--vacancy")
    evidence = get_flag("--evidence", EVIDENCE_DIR)

    vacancy_text = ""
    if vacancy_arg:
        if os.path.isfile(vacancy_arg):
            vacancy_text = read_file(vacancy_arg)
        else:
            vacancy_text = vacancy_arg

    missing_context = []
    if not title.strip():
        missing_context.append("--title")
    if not company.strip():
        missing_context.append("--company")
    if not vacancy_text.strip():
        missing_context.append("--vacancy with non-empty text")
    if not evidence or not os.path.isdir(evidence):
        missing_context.append("--evidence directory")
    else:
        evidence_files = [
            os.path.join(evidence, name)
            for name in os.listdir(evidence)
            if name.endswith((".md", ".yaml", ".txt"))
        ]
        if not any(read_file(path).strip() for path in evidence_files):
            missing_context.append("--evidence with non-empty profile files")

    if missing_context:
        print("ERROR: Missing required verification context: " + ", ".join(missing_context))
        print("Result: ❌ FAIL — DO NOT SEND this CL")
        sys.exit(1)

    result = verify(cl_text, title, company, vacancy_text, evidence)

    print(f"Length: {len(cl_text)} chars")
    print(f"Title: {title or '(not provided)'}")
    print(f"Company: {company or '(not provided)'}")
    print("---TEXT---")
    print(cl_text)
    print("---END---")

    for name, (ok, msg) in sorted(result["details"].items()):
        status = "✅" if ok else "❌"
        print(f"  {status} {name}{(' — ' + msg) if msg else ''}")

    if result["overall"]:
        print("\nResult: ✅ ALL PASS — CL may be sent")
        sys.exit(0)
    else:
        print("\nResult: ❌ FAIL — DO NOT SEND this CL")
        sys.exit(1)


if __name__ == "__main__":
    main()
