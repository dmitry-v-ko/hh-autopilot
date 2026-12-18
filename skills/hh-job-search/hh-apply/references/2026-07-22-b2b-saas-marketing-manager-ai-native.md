# 2026-07-22 — Founding Marketing Manager - B2B Growth (Creally / Tech Duck)

**Vacancy:** 135466554
**Company:** Creally — AI-centric creator marketing platform (early-stage B2B SaaS)
**Role:** Founding Marketing Manager - B2B Growth
**Resume used:** cmo (pre-selected correctly)
**Experiment:** with_cl (50/50 flipped to 0)

## Flow

1. Vacancy page loaded via `browser_navigate` — no timeout, English-language
2. Response page loaded at `https://hh.ru/applicant/vacancy_response?vacancyId=135466554` — no cold-start timeout
3. CMO resume pre-selected: "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" — **correct variant**, no dropdown intervention needed
4. Employer questions: generic HH template text only ("To apply, you must answer a few questions from the employer") — `button[type=submit].disabled === false`, 0 real fields in DOM
5. Cover letter toggle: textarea (`textbox "Covering letter" [ref=e26]`) appeared after `browser_click(@e6)` on the "Add" button — no React issues
6. Submit: `browser_click(@e6)` on "Send application" — submitted on first click
7. Verification: "You applied" badge + "Apply with another resume" + "Chat" buttons confirmed on vacancy page

## Cover letter (English)

```
Marketing leader who built AI-driven growth systems for early-stage B2B companies, generating measurable pipeline. Built an AI content factory for a Web3 startup — CAC of $0.05 and CTR up to 9.4%. Your need for end-to-end pipeline ownership at a B2B SaaS startup matches my experience building multi-channel inbound from scratch. I'll design a data-driven marketing engine that moves pipeline from awareness to MQL, using AI automation to do more with limited resources.
```

- Fact used: AI content factory for Web3 (CAC $0.05, CTR 9.4%)
- Structure: 4 elements (who → achievement → why role → value)
- 470 chars
- Passed all verification checks including `russian_language` (em dash U+2014 satisfied ord > 1024)

## Key takeaways

1. **B2B SaaS Marketing Manager at an AI-native startup** → CMO resume + AI content factory fact (CAC/CTR optimization maps well to growth marketing ownership)
2. **English CL with typographic characters passes `russian_language` check** — em dash (—) has ord=8212 > 1024, so this English CL passed automatically. Only pure-ASCII English CLs (no smart quotes, em dashes, etc.) need manual override.
3. **7th correct CMO pre-selection out of 12 loads** — the canonical "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" variant is slowly establishing as the more common default.
4. **No employer questions** — another case confirming the generic HH template text does not mean actual questions exist.
