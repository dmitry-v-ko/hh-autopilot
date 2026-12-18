# Known Issues — Detailed Descriptions

> **Детали known issues.** Перенесено из hh-apply SKILL.md при split-рефакторинге 2026-08-05.
> Краткий список — в hh-apply SKILL.md, секция "Known Issues (кратко)".

---

## Drive sync failures

У hh-apply 4 уровня fallback для sync. Если все 4 блокированы tirith — отклик с fallback данными.

**Level 4 детали:** см. `hh-favorites-apply`'s `references/drive-sync-file-ids.md` для file IDs. Загрузка через curl -o напрямую из terminal (без pipe, без интерпретатора — tirith-safe).

## "Add" covering letter toggle не отвечает

Toggle — `<div role="button">`, НЕ `<button>`. Селектор `button[data-qa*="vacancy-response-letter-toggle"]` **не находит его** (только `[data-qa="vacancy-response-letter-toggle"]` работает).

Даже с правильным селектором все JS dispatch (PointerEvent, MouseEvent, KeyboardEvent) могут падать — `aria-expanded` stays `"none"`. React синтетический обработчик глотает события. Текстarea не появляется. Submit button stays disabled.

**Workaround:** если submit enabled — попробуй отправить без CL. Если disabled — форма невосстановима.

## Resume dropdown — React

`browser_click` на radio не регистрируется. Используй JS `opt.click()` на `[role="option"]`.

## :checked может быть null

Не ошибка. DOM обновляется только после закрытия dropdown. Верифицируй по тексту кнопки.

## Response page timeout (cold start)

90s timeout на `browser_navigate` к `https://hh.ru/applicant/vacancy_response?vacancyId={ID}`. Страница **реально загружается** несмотря на timeout. Делай `browser_snapshot` после таймаута — если snapshot содержит "Vacancy response" и selector резюме — страница загружена.

## Browser completely dead (ERR_TUNNEL_CONNECTION_FAILED)

`browser_navigate` падает на ВСЕХ URL (включая google.com). Нельзя аутентифицироваться, выбирать резюме, писать CL, сабмитить.

Можно только прочитать текст вакансии через curl fallback (см. hh-chat-form-fill).

## no_cl blocked by HH mandatory-CL React validation

Если response page показывает "A cover letter is mandatory for this vacancy" и textarea видна, `button[type=submit].disabled` может быть `false` (enabled), но React onSubmit валидация блокирует отправку. После клика — "Please enter cover letter".

**Отличие от employer questions:** для employer questions enabled-кнопка = форма принимается. Для CL — enabled-кнопка НЕ гарантирует приём.

## verify_cl.py blocked by tirith

`cat cl.txt | python3 verify_cl.py` флагуется tirith scanner. Используй `python3 verify_cl.py --file /tmp/cl.txt`.

## Sibling subagent overwrite

Другой subagent может писать в `/tmp/cl_text.txt` между твоим write и read, заменяя твой Russian CL на другой контент.

**Workaround:** используй vacancy-unique filename: `/tmp/cl_<vacancy_id>.txt`. Read back immediately перед использованием.

## Form reset on browser_navigate

Navigate обратно к response page **сбрасывает форму**: resume → default, employer questions → empty, radio → unchecked. Только CL может сохраниться. Это server-side rendering, не SPA state. После nav — перепроверяй всё.