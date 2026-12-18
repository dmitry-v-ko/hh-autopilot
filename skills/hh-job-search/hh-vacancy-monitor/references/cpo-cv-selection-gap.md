# CPO → ai_integrator CV Selection Gap

## Pattern

When `score_titles.py` assigns Score 5 to a title containing "CPO" (Chief Product Officer), it selects `ai_integrator` as the CV because:
- "CPO" doesn't match marketing/growth keywords (cmo trigger)
- "CPO" doesn't match AI/LLM/агенты keywords (ai_lead trigger)
- `ai_integrator` is the fallback CV for Score 5 titles without a clear CV match

## Why This Is Wrong

CPO roles are product leadership roles — they own P&L, revenue, growth strategy, and product roadmap. At digital/SaaS/AI-native companies, the `cmo` resume (product marketing, growth, CMO, Head of Growth, CRM, retention, GTM) is a better fit than `ai_integrator` (hands-on AI integration).

## When to Override

Override `ai_integrator → cmo` when ALL of these are true:
1. Title is "CPO", "Chief Product Officer", "CPO | Head of Growth", "CPO | Head of Product", or similar
2. Company is a digital/SaaS/mobile app/AI-native company (not physical goods manufacturing)
3. Role description focuses on revenue, growth, monetization, product strategy, subscriptions, or user acquisition (not AI system implementation)

## Confirmed Cases

| Date | Vacancy ID | Company | Title | Verdict |
|------|-----------|---------|-------|---------|
| 2026-07-22 | 135478094 | Photo Lab (mobile apps, AI) | CPO | Head of Growth | cmo override — product leadership role at AI-native mobile app company |

## Related Patterns

See also:
- `references/2026-07-20-cpo-ai-company-pattern.md` in hh-apply (CPO at AI-native company → cmo resume)
- `references/2026-07-21-cpo-traveltech-no-cl-experiment.md` in hh-apply (CPO at non-AI company with AI requirement → cmo resume)
- Common Oversights in SKILL.md: "CPO at digital EdTech platform confirmed legitimate Score 5"