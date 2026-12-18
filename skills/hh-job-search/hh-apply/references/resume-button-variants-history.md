# Observed Resume Button Text Variants (History)

> **Исторический журнал.** Перенесён из hh-apply SKILL.md при split-рефакторинге 2026-08-05.
> SSOT данных профиля — hh-apply SKILL.md. Этот файл только для отладки и понимания поведения HH UI.

## Canonical aliases (актуальные, из hh-apply)

- `ai_lead`: "AI Lead | Внедрение AI в бизнес-процессы | AI-агенты, CRM-автоматизация, обучение команд"
- `cmo`: "AI-first CMO / Директор по маркетингу / ИИ в маркетинге"
- `ai_integrator`: "Hands-on AI Integrator | AI-агенты, RAG, чат-боты, voice AI, CRM/API-интеграции"

## Observed variants (date → actual HH button text)

- **2026-07-13:** "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
- **2026-07-14:** "CMO / Growth Marketing for Crypto, Web3, Blockchain" — was pre-selected, NOT the canonical CMO resume; required dropdown switch
- **2026-07-14:** "AI Lead | Архитектор AI-автоматизаций бизнес-процессов" — ai_lead resume
- **2026-07-16:** "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" — canonical CMO, selected via browser_click on button then option ref=e7
- **2026-07-16 (batch 3×):** ALL 3 had wrong "CMO / Growth Marketing for Crypto, Web3, Blockchain" pre-selected — switched each time
- **2026-07-16:** "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" — CORRECT CMO pre-selected (vac 135291580)
- **2026-07-20:** "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" — CORRECT CMO pre-selected (vacs 135361911, 135366428)
- **2026-07-21:** "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" — CORRECT CMO pre-selected (vacs 135421621, 135443497)
- **2026-07-22:** "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" — CORRECT CMO pre-selected (vac 135466554)
- **2026-07-22:** "AI Lead | Архитектор AI-автоматизаций бизнес-процессов" — ai_lead resume selected via dropdown (vac 135471536)

## Pattern: CMO pre-selection is INCONSISTENT

5 wrong variants out of 12 response-page loads (CMO / Growth Marketing for Crypto pre-selected).
7 out of 12 had correct canonical CMO resume pre-selected.

**Always verify full button text.** If it does NOT contain "Директор по маркетингу" or "AI-трансформация", open dropdown and switch.