# agent-browser CLI for HH: сессия и навигация

## Почему agent-browser, а не встроенные инструменты Hermes

- **Vercel agent-browser** (vercel-labs/agent-browser) — Rust CLI, 13 MB + Chrome 151+ (~277 MB). 40K ⭐
- **Вес:** ~769 MB total (binary + browser). Качается через `npm install -g agent-browser && agent-browser install`
- **Размер Chrome:** ~184 MB zip / ~277 MB распакованный (Chrome for Testing 151.0.7922.77)
- **Альтернатива (Camofox): ~663 MB** Camoufox-бинарники + Docker + Node.js сервер — не использовать

## Сессия HH: автосохранение кук + резервное копирование

agent-browser сохраняет куки + localStorage между запусками. **Рабочие аргументы:**

```bash
# Первый запуск — логин
agent-browser --session hh --profile /data/.hermes/profiles/orchestrator/.chrome-hh open https://hh.ru/account/login

# Второй запуск — куки уже подтянутся
agent-browser --session hh --profile /data/.hermes/profiles/orchestrator/.chrome-hh open https://hh.ru/applicant/favorite_vacancies
```

**Ключевые флаги:**
- `--session <name>` — изолированная сессия (отдельный daemon)
- `--session-name <name>` — имя для автосохранения/восстановления кук + localStorage
- `--profile <path>` — **обязательно** на Railway volume (иначе Chrome профиль в `/tmp/` сгорает при перезагрузке)
- `--args "--headless=new,--no-sandbox,--disable-gpu"` — **обязательно** для headless

**Где лежит session-файл:**
`~/.agent-browser/sessions/hh-persistent-hh.json` (JSON с куками, ~600KB)

**Резервное копирование:**
Session-файл может сгореть при сбоях. Скрипт `hh-session-keeper.sh`:
- Восстанавливает session-файл из backup'а (`/data/.hermes/profiles/orchestrator/hh-session-backup.json`)
- Сохраняет backup после каждого успешного браузерного шага

**Watchdog-скрипт (запускать перед любой HH browser-операцией):**
`bash /data/.hermes/profiles/orchestrator/scripts/hh-session-watchdog.sh`
Чистит зомби, перезапускает daemon, восстанавливает сессию, логинится если надо.

**Env var (прописать в `.env`):**
```
AGENT_BROWSER_SESSION_NAME=hh-persistent
```

## Логин в HH (HARD BLOCK — без verification code)

Watchdog делает логин сам. Если нужно вручную:

```bash
agent-browser --session hh --profile /data/.hermes/profiles/orchestrator/.chrome-hh open https://hh.ru/account/login
sleep 3
agent-browser --session hh snapshot
```

1. **НЕ нажимать «Дальше»** — это отправляет код
2. Выбрать **«Почта»**, ввести email: `{{HH_EMAIL}}`
3. Нажать **«Войти с паролем»** (ref=e5)
4. Ввести пароль
5. Нажать «Войти» (ref=e3)
6. Если HH принудительно просит код → подождать 30 сек и попробовать снова

**Креды:** `{{HH_EMAIL}}` / пароль в `.env`
**Отличие от profile email:** логин на HH отличается от рабочего email `{{PERSONAL_EMAIL}}`

## Когда agent-browser не стартует

- **"Resource temporarily unavailable"** — переполнение PID/thread budget. Проверить: `cat /sys/fs/cgroup/pids.current` vs `cat /sys/fs/cgroup/pids.max`
- **Рекомендуемый recovery:** `agent-browser close --all && sleep 2` (закрывает все сессии). Если не помогло — рестарт шлюза.
- **Camofox не мешает agent-browser** — они независимы. Camofox удалён (skill `hh-betterwright` DEPRECATED).

## Путь установки

```bash
npm install -g agent-browser
agent-browser install
# Chrome в: ~/.agent-browser/browsers/chrome-151.0.7922.77/chrome
```

Проверка: `agent-browser doctor --fix`