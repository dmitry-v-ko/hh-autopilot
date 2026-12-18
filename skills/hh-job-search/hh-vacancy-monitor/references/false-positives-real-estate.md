# Real Estate Sales — False Positive Pattern

**Confirmed:** 2026-07-15 11:00 CET, vacancy 130624624

**Title:** Менеджер по продаже недвижимости/Риелтор/брокер

**Score:** 3 / `cmo` (triggered by `has_mktg and has_lead` — "Менеджер по продаже")

**Actual role:** Real estate agent/broker in Novosibirsk. No AI, tech, or marketing automation content.

## Detection

In the title-only scorer, any title containing both:
- A sales keyword (`продаж`, `sales`, `менеджер по продаж`)
- A leadership keyword (`менеджер`, `руководитель`)
- BUT ALSO a real estate indicator (`недвижимости`, `риелтор`, `брокер`, `агент по недвижимости`, `продажа квартир`, `продажа домов`)

→ Should be downgraded to Score 0-1.

## Pattern

Real estate sales roles are a consistent false positive source for the `has_mktg and has_lead` catch-all. The scorer sees "менеджер" + "продажа" and assigns Score 3/cmo, but the role is a real estate agent with no AI/tech/marketing automation angle.

## Individual Page Review Checklist

During individual page review on any Score 3 title containing:
- `недвижимости`
- `риелтор`, `риэлтор`
- `брокер`
- `агент по недвижимости`
- `продажа квартир`, `продажа домов`, `продажа земли`
- `ипотека`

→ Downgrade to Score 0-1. Hard reject regardless of other keywords.

## Related Patterns

This extends the "physical goods company" filter pattern (ТЕХНОНИКОЛЬ, WEISAN, etc.) to the service sector: real estate brokerage is a service industry with no AI/tech angle, similar to construction materials manufacturing or industrial equipment retail.