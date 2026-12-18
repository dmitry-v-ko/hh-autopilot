# Employer Questions Form Schema (HH.ru)

## Field discovery pattern

When HH shows employer questions before submitting an application, the form uses stable `name` attributes per question group. Use these to reliably find fields across page loads.

## Name attribute → field mapping

| name | type | index | label |
|------|------|-------|-------|
| `task_{id}` (years) | radio | 2 | "Более 5" |
| `task_{id}` (sphere) | radio | 0 | "B2C" |
| `task_{id}` (skills) | checkbox | 4 | "CRM-маркетинг" |
| `task_{id}` (skills) | checkbox | 5 | "Маркетинговая аналитика" |
| `task_{id}` (skills) | checkbox | 7 | "SMM и контент маркетинг" |
| `task_{id}` (mindbox) | radio | 1 | "Работал(а) с аналогами, но не с ней" |
| `task_{id}` (theory) | radio | 2 | "5 почему" |
| `task_{id}` (who_works) | checkbox | 0 | "Подчиненный" |

**Note:** The `task_{id}` suffix changes per session (e.g. `task_369025155`). Query by name prefix or iterate through all `<input>` elements and group by `name`.

## Textarea index mapping

| index | field |
|-------|-------|
| 0 | "В какой компании получили опыт" |
| 1 | (hidden) |
| 2 | "Опишите отдел маркетинга" |
| 3 | "Каналы 80% клиентов/реактивации" |
| 4 | "Метрики для решений" |
| 5-6 | (hidden) |
| 7 | "Как ставите задачи" |
| 8 | "Чем хотите/не хотите заниматься" |
| 9 | "Зарплатные ожидания" |
| 10 | "Дополнительный комментарий" (optional) |
| 11 | Cover letter (`data-qa="vacancy-response-popup-form-letter-input"`) |

## Submit button

- Selector: `button[type="submit"]` (also has `data-qa="vacancy-response-submit-popup"`)
- May require `scrollIntoView() + focus() + click()` sequence to trigger React form submission