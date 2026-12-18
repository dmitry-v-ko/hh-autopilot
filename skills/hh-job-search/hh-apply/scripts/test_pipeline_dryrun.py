#!/usr/bin/env python3
"""End-to-end dry-run: verify_cl.py decision + audit log simulation.

Run:
    python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-apply/scripts/test_pipeline_dryrun.py

Simulates the apply pipeline WITHOUT HH:
1. valid CL → verify exit 0 → with_cl
2. bad CL  → verify exit 1 → without_cl
3. mandatory CL + bad CL → verify exit 1 + HH_MANDATORY_CL=1 → skipped
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_cl import verify

BAD_CL = "AI Lead · Внедрял AI-агентов, CRM-автоматизацию. {{CLIENT_BRAND}} (+40% LTV), Магнит. Запускал AI-воронки с 0 до revenue. Ищу роль где AI даёт измеримый результат."
VALID_CL = "Внедрил AI-агентов в WhatsApp-воронку для {{CLIENT_BRAND}}: конверсия +2.6x, затраты -46%. В вакансии указана работа с CRM-автоматизацией — моя специализация. Построю систему AI-коммуникаций под ваши процессы."
VACANCY = "Ищем CRM-маркетолога для автоматизации коммуникаций и внедрения AI-инструментов в клиентские процессы."
TITLE = "CRM-маркетолог"
COMPANY = "{{CLIENT_BRAND}}"

failures = 0

def section(name):
    print(f"\n=== {name} ===")

def t(name, condition):
    global failures
    print(f"  {'PASS' if condition else 'FAIL'}  {name}")
    if not condition:
        failures += 1

# Scenario 1: valid CL → with_cl
section("Scenario 1: valid CL -> with_cl")
r1 = verify(VALID_CL, title=TITLE, company=COMPANY, vacancy_text=VACANCY, evidence_dir="/nonexistent")
t("verify exit 0 (valid CL)", r1["overall"])
if r1["overall"]:
    print("  -> decision: with_cl")
else:
    print("  -> decision: without_cl (WRONG)")
    for k, v in r1["details"].items():
        if not v[0]:
            print(f"      {k}: {v[1]}")
t("result is with_cl", r1["overall"])

# Scenario 2: bad CL → without_cl
section("Scenario 2: bad CL -> without_cl")
r2 = verify(BAD_CL, title=TITLE, company=COMPANY, vacancy_text=VACANCY, evidence_dir="/nonexistent")
t("verify exit 1 (bad CL)", not r2["overall"])
print("  -> decision: without_cl")
t("result is without_cl", not r2["overall"])

# Scenario 3: mandatory CL + bad CL → skipped
section("Scenario 3: mandatory CL + bad CL -> skipped")
os.environ["HH_MANDATORY_CL"] = "1"
r3 = verify(BAD_CL, title=TITLE, company=COMPANY, vacancy_text=VACANCY, evidence_dir="/nonexistent")
t("verify exit 1 (bad CL)", not r3["overall"])
t("mandatory flag set", r3.get("mandatory", False))
print("  -> decision: skipped (mandatory_cl_failed)")
t("result is skipped (mandatory_cl_failed)", not r3["overall"] and r3.get("mandatory", False))

print(f"\n{'ALL SCENARIOS PASSED' if failures == 0 else f'{failures} SCENARIO(S) FAILED'}")
sys.exit(0 if failures == 0 else 1)
