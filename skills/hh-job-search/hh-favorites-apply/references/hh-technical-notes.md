# HH Technical Notes

> Originally from `/data/.hermes/profiles/recruiter/skills/hh-job-search/references/hh-technical-notes.md`
> Copied here 2026-07-01 for consolidation. Original is DEPRECATED.

## Browserbase & HH.ru Technical Notes

**See also:** `references/hh-ai-assistant-screening.md` — employer-side AI assistant (ИИ-помощник) screening chat pattern. Structured questioning flow, quick-reply buttons, auto-typing response.

## Hybrid message patterns

### НАЙМОНЛАЙН — test assignment + quote request + redirect (2026-07-17)

**Company:** НАЙМОНЛАЙН (Архитектор ИИ-решений и бизнес-интеграций)
**Recruiter:** Шмакова Елена
**Chat ID:** 5446754898

**Message content:**
> "Candidate Vladimirovich, здравствуйте!
>
> Задача пока не большая тестовая.
> Один из моих проектов «Топ под ключ». В нем нужно создание бота который будет собирать анкеты (опыт и тип личности) с потенциальных кандидатов и создавать из них базу кандидатов по которому я смогу быстро работать.
> пожалуйста укажите стоимость и напишите мне в Макс или тг по телефону +795****6260. Благодарю.
>
> Шмакова Елена"

**Classification:** Hybrid: test assignment + quote request + redirect. The primary action is a test assignment (build a bot, quote a price) — the redirect to TG/phone is secondary. Classify as ASK CANDIDATE (confidence 1-3).

**HH survey timeline:** Employer message at 02:21, HH survey feedback prompt at 02:58. The survey is a POST-event overlay that replaces the sidebar preview but does not delete the employer's message content.