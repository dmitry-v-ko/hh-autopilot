#!/usr/bin/env python3
from pathlib import Path
import re
import sys

root = Path("/tmp/cv_share/profile")
vacancy_id, title, url = sys.argv[1:4]
t = title.lower()
detail_path = Path(sys.argv[4]) if len(sys.argv) > 4 else Path("/tmp/hh_selected_favorite.txt")
try:
    detail = detail_path.read_text(encoding="utf-8", errors="replace")
except OSError:
    detail = ""
evidence = f"{title}\n{detail}".lower()

web3_signals = ("web3", "crypto", "blockchain", "крипт", "блокчейн")
marketing_or_product_signals = (
    "маркет", "marketing", "growth", "cmo", "brand", "бренд", "community",
    "комьюнити", "content", "контент", "gtm", "partnership", "партнер",
    "product", "продукт", "cpo",
)

if any(k in evidence for k in web3_signals) and any(k in evidence for k in marketing_or_product_signals):
    track = "Web3 CMO / Growth & Product"
    cv = "cv_actual/cv_web3_cmo_2026-06-03.md"
    advantages = "context/advantages_CMO.md"
    resume_id = "1e0a6adcff0c5b0d4e0039ed1f5a694e4f4249"
    resume_title = "CMO / Growth Crypto, Web3"
elif any(k in t for k in ("маркет", "marketing", "growth", "cmo", "brand", "бренд", "crm", "content", "контент", "pr", "seo", "media")):
    track = "CMO / marketing"
    cv = "cv_actual/cv_hh_cmo_v02.md"
    advantages = "context/advantages_CMO.md"
    resume_id = "f32e91d7ff0f70c62b0039ed1f62485a6b464a"
    resume_title = "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
elif any(k in t for k in ("интеграт", "integrator", "integration", "automation specialist")):
    track = "AI Integrator"
    cv = "cv_actual/cv_hh_ai_integrator_v02.md"
    advantages = "context/advantages_AI.md"
    resume_id = "33abfe83ff108bcb700039ed1f376b6c723876"
    resume_title = "AI Интегратор | Внедрение AI в бизнес-процессы | ИИ агенты, CRM, обучение команд"
else:
    track = "AI Lead"
    cv = "cv_actual/cv_hh_ai_lead_v02.md"
    advantages = "context/advantages_AI.md"
    resume_id = "37a93509ff0ef862850039ed1f357444756342"
    resume_title = "AI Lead | Архитектор AI-автоматизаций бизнес-процессов"


_CL_TERMS = ("сопроводительн", "cover letter", "covering letter", "motivation letter",
             "мотивационн")
_EN_TERMS = ("на английском", "на англ", "по-английски", "in english", "english-language",
             "english language")
_PERMISSIVE = ("можно", "допускается", "по желанию", "не обязательн", "приветствуется",
               "a plus", "is a plus", "optional", "either language", "любом языке",
               "или русск", "русском или", "или английском", "any language", "both languages")


def english_cl_mandate(evidence):
    """Вернуть кусок текста, если вакансия ТРЕБУЕТ письмо на английском.

    кандидат письма на английском не отправляет (правило профиля: английский CL
    недопустим, лучше пропустить вакансию). Такая вакансия тратила слот отклика
    впустую: агент открывал её, читал требование и писал `blocked` — слот уже
    израсходован (журнал 2026-11-24 …, срыв «Employer mandates the cover letter
    in ENGLISH»). Проверка стоит до открытия карточки, в паке контекста.

    Узкая намеренно: нужен термин про письмо рядом с упоминанием английского и
    без разрешительных слов («можно», «или русском», «a plus»). При пустом
    описании не срабатывает никогда — пропуск по догадке хуже пропущенной вакансии.
    """
    low = re.sub(r"\s+", " ", (evidence or "").lower())
    if not low:
        return None
    for term in _CL_TERMS:
        for hit in re.finditer(re.escape(term), low):
            window = low[max(0, hit.start() - 140): hit.end() + 160]
            if not any(en in window for en in _EN_TERMS):
                continue
            if any(p in window for p in _PERMISSIVE):
                continue
            return window.strip()
    return None


def excerpt(relative, limit):
    try:
        text = (root / relative).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return f"[missing refreshed Drive source: {relative}]"
    return re.sub(r"\s+", " ", text).strip()[:limit]


def identity_evidence(limit=2200):
    path = root / "context/candidate_combined_context.md"
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "[missing refreshed identity evidence]"
    priorities = (
        "| location |",
        "| english |",
        "портфолио",
        "portfolio",
        "web3 marketing lead",
        "crypto / blockchain",
    )
    chosen = [line.strip() for line in lines if any(x in line.lower() for x in priorities)]
    return "\n".join(chosen)[:limit] or "[no matching identity evidence]"


# Требование письма на английском закрывает вакансию до открытия карточки:
# отклик на неё — гарантированный слот в никуда (правило профиля «английский CL недопустим»).
# Preflight вызывает этот скрипт без разбора кода возврата, поэтому сигнал идёт
# не наружу процессом, а самим паком: агент читает /tmp/hh_apply_context.txt первым делом.
_mandate = english_cl_mandate(evidence)
if _mandate:
    skip_pack = f"""HH APPLICATION SKIP — вакансия не подходит, отклик не нужен
Vacancy: {vacancy_id} | {title}
URL: {url}
Правило: кандидат не отправляет сопроводительные письма на английском — такая вакансия закрывается
без траты слота отклика (журнал: срыв «Employer mandates the cover letter in ENGLISH»).
Найденное требование: {_mandate[:400]}

Что делать: НЕ открывать форму отклика, НЕ писать письмо, НЕ выбирать резюме.
Записать один аудит: status=skipped, submission_confirmed=false,
reason=english_cover_letter_mandated, vacancy_url — и остановиться.
"""
    Path("/tmp/hh_apply_context.txt").write_text(skip_pack, encoding="utf-8")
    print(f"CONTEXT_READY path=/tmp/hh_apply_context.txt chars={len(skip_pack)} resume=SKIP")
    print(f"HH_SKIP reason=english_cover_letter_mandated vacancy={vacancy_id}")
    raise SystemExit(0)

pack = f"""HH APPLICATION EVIDENCE PACK — fresh Drive sync
Vacancy: {vacancy_id} | {title}
URL: {url}
Recommended resume: {track} ({cv})
HH resume ID: {resume_id}
HH resume title: {resume_title}
Pre-submit rule: if an HH form preselects another resume, switch to this exact resume before evaluating visibility. A visibility warning from a different selected resume is not a block.
Use only truthful facts from this pack. If a required question needs a fact absent here, mark blocked and ask Candidate in Matrix. Do not invent.

IDENTITY, LANGUAGE, LOCATION, PORTFOLIO:
{identity_evidence()}

TRUTHFUL DEFAULTS FOR COMMON EMPLOYER QUESTIONS:
- Location: currently Montenegro; available for remote work.
- Portfolio: choose the role-matched Drive portfolio URL above. For Web3/crypto/PR use the Web3 cases link.
- English: C1; negotiations and business communication.
- Relocation question for Russia/Belarus: not applicable because current location is Montenegro; do not claim an unrecorded relocation commitment.

PROFILE SUMMARY:
{excerpt("context/summary.md", 1400)}

ROLE EVIDENCE:
{excerpt(advantages, 1800)}

MATCHING CV:
{excerpt(cv, 2000)}
"""

Path("/tmp/hh_apply_context.txt").write_text(pack, encoding="utf-8")
print(f"CONTEXT_READY path=/tmp/hh_apply_context.txt chars={len(pack)} resume={track}")
