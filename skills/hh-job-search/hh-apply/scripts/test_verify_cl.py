#!/usr/bin/env python3
"""Dry-run tests for verify_cl.py — no HH, no network, no browser.

Run:
    python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-apply/scripts/test_verify_cl.py

All 5 checks must PASS (exit 0). Any FAIL → exit 1.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_cl import verify

failures = 0

def t(name, condition):
    global failures
    print(f"  {'PASS' if condition else 'FAIL'}  {name}")
    if not condition:
        failures += 1

# T1: bad CL — generic profile summary for a sales role
bad_cl = "AI Lead · Внедрял AI-агентов, CRM-автоматизацию. {{CLIENT_BRAND}} (+40% LTV), Магнит. Запускал AI-воронки с 0 до revenue. Ищу роль где AI даёт измеримый результат."
r1 = verify(bad_cl, title="Менеджер по продажам", company="Рога и Копыта",
            vacancy_text="Ищем менеджера по продажам с опытом в B2B. Холодные звонки, переговоры, работа с возражениями.",
            evidence_dir="/nonexistent")
t("T1 bad CL (generic summary) -> FAIL", not r1["overall"])

# T2: same bad CL, second vacancy -> still fail (must not be reusable)
r2 = verify(bad_cl, title="PR-менеджер", company="Другая Компания",
            vacancy_text="Ищем PR-менеджера для работы со СМИ и блогерами.", evidence_dir="/nonexistent")
t("T2 same bad CL, second vacancy -> FAIL", not r2["overall"])

# T3: CL without confirmed fact
no_fact = "Отлично подхожу на эту роль. У меня 10 лет опыта. Буду полезен компании."
r3 = verify(no_fact, title="Менеджер", company="ООО Пример",
            vacancy_text="Ищем менеджера с опытом от 3 лет в продажах.", evidence_dir="/nonexistent")
t("T3 no confirmed fact -> FAIL", not r3["overall"])

# T4: CL not matching vacancy requirement
mismatch = "Руководил маркетингом в {{CLIENT_BRAND}}. Рост выручки +68%."
r4 = verify(mismatch, title="Backend-разработчик Python", company="ООО Тех",
            vacancy_text="Пишем микросервисы на Python, Kafka, PostgreSQL. Docker, Kubernetes, asyncio.",
            evidence_dir="/nonexistent")
t("T4 CL not matching vacancy reqs -> FAIL", not r4["overall"])

# T5: valid CL fixture
valid_cl = "Внедрил AI-агентов в WhatsApp-воронку для {{CLIENT_BRAND}}: конверсия +2.6x, затраты -46%. В вакансии указана работа с CRM-автоматизацией — моя специализация. Построю систему AI-коммуникаций под ваши процессы."
r5 = verify(valid_cl, title="CRM-маркетолог", company="{{CLIENT_BRAND}}",
            vacancy_text="Ищем CRM-маркетолога для автоматизации коммуникаций и внедрения AI-инструментов в клиентские процессы.",
            evidence_dir="/nonexistent")
t("T5 valid CL -> PASS", r5["overall"])
if not r5["overall"]:
    for k, v in r5["details"].items():
        print(f"      {k}: {'OK' if v[0] else 'FAIL'} {v[1]}")

print(f"\n{'ALL TESTS PASSED' if failures == 0 else f'{failures} TEST(S) FAILED'}")
sys.exit(0 if failures == 0 else 1)
