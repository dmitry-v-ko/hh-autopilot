# 2026-07-16: CMO resume correctly pre-selected (vacancy 135291580)

**Vacancy:** Продакт-менеджер (В2С, услуги, международные рынки) — Глебовская Екатерина Александровна (US company, business immigration services)

## What was different

This session is a **counter-example** to the wrong-CMO-default pattern. The canonical CMO resume was pre-selected from the start:

```
button "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" [ref=e5]
```

No dropdown intervention needed. This is only the 2nd documented instance of correct pre-selection (out of 7 total observations).

## Smooth flow — all steps

| Step | Detail |
|------|--------|
| Vacancy read | Via browser_navigate — loaded instantly (warm session from prior navigations) |
| Response page | `browser_navigate` to extracted href — loaded without timeout |
| Resume | Correct CMO variant pre-selected — no action needed |
| Employer questions | Generic "answer a few questions" text present, but `submit.disabled = false` and only 1 textarea (cover letter) found → no real questions |
| Cover letter textarea | Already visible in DOM — `textbox "Covering letter" [ref=e26]` — no toggle needed |
| CL writing | Written to file first → verified with `verify_cl.py --file /tmp/cl_text.txt` → ALL PASS → typed via `browser_type` |
| Submit | `browser_click` on "Send application" — immediate success |
| Verification | Navigated back to vacancy page — "You applied" badge confirmed |

## Cover letter construction for "international markets" request

The employer explicitly asked: *"Пожалуйста, указывайте в сопроводительном письме кейсы по развитию и выводу продуктов (услуг) на международных рынках"*

**CL deliberately chose the WhatsApp Business API fact** (from the permitted list) because:
- It explicitly mentions **international markets** context ("конверсия в продажу +2.6x на международных рынках")
- Other facts (voice AI agent, CRM enrichment, recruitment automation) don't have an international angle
- The AI content factory for Web3 fact could also work (Web3 is inherently global), but WhatsApp API is more product-focused

**Full CL (450 chars, ALL PASS on verify):**
```
Продуктовый маркетолог с опытом вывода продуктов на международные рынки и внедрения AI для роста. Запустил воронку WhatsApp Business API + CRM — конверсия в продажу +2.6x на международных рынках. Ваша задача — развитие продуктов на международных рынках с ИИ — прямое пересечение с моим опытом работы с маркетингом, продажами и IT. Применю системный подход к запуску и масштабированию продуктов, используя AI для ускорения процессов и роста конверсии.
```

**4-element breakdown:**
1. **Who I am:** "Продуктовый маркетолог с опытом вывода продуктов на международные рынки и внедрения AI для роста."
2. **Key achievement:** WhatsApp API + CRM → +2.6x conversion on international markets
3. **Why this role:** Direct connection between the job's task (product development + AI on international markets) and Candidate's cross-functional experience
4. **Value brought:** Systematic approach to product launch/scale + AI acceleration

## Key takeaways

- CMO resume pre-selection is genuinely **inconsistent** — verify every time, don't assume wrong
- When employer requests specific CL content (cases about X), choose the fact from the permitted list that best matches X
- The "answer a few questions" HH template text is always present — check `submit.disabled` to determine if real questions exist
- Smooth flow is possible on every apply; the known failure modes (cold timeout, React toggle stuck, wrong resume default) are session-specific, not deterministic