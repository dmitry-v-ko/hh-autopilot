# Word Trap: `ответственн` in verify_cl.py

## Problem

The `no_resume_rehash_words` check in `verify_cl.py` blocks any CL text containing the substring `ответственн` (lowercased). This is a substring match — it catches:

- `ответственность` (responsibility)
- `ответственности` (of responsibility)
- `ответственный` (responsible)

...all of which are **legitimate business terms**, not resume buzzwords. The banned word list was designed to catch `стрессоустойчивый` and `коммуникабельный` — the script overblocks `ответственн`.

## Example Failure (2026-07-13)

**CL text that failed (291 chars):**
> Управлял маркетингом в EdTech с оборотом от 500 млн руб. Внедрил AI-агента в CRM-воронку: +19% конверсии, +12% выручки. Ваш масштаб — 500+ сотрудников, выполнение плана по лидам и выручке — моя зона ответственности. Принесу data-driven маркетинг и AI-автоматизацию для роста ключевых метрик.

The substring `ответственности` (from `зона ответственности`) triggered the block.

## Rephrase Patterns That Pass

| Avoid | Use Instead |
|-------|-------------|
| `зона ответственности` | `моя прямая задача` |
| `в моей ответственности` | `на мне`, `я занимаюсь` |
| `ответственный за` | `я отвечаю за` — passes! |
| `несу ответственность` | `обеспечиваю` |

Note: `отвечаю` does NOT contain `ответственн` — it passes the check.

## Quick Pre-flight Check

Before running the verification script, grep your CL for the banned substring:

```bash
echo "$CL_TEXT" | grep -i ответсвтенн && echo "⚠️ BLOCKED" || echo "✅ clean"
```