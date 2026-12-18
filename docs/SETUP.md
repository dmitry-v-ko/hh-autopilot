# Установка

Перенос на другую машину или в другой профиль Hermes. Ничего специфичного для одного хоста в коде нет — только пути, которые задаются при установке.

## 1. Предпосылки

```bash
python3 --version          # 3.12+
python3 -c "import sqlite3" # должен молчать
agent-browser --version    # CLI для браузера
hermes --version
```

Chrome ставится отдельно (сборка в `~/.agent-browser/browsers/`), путь к бинарю — в `AGENT_BROWSER_EXECUTABLE_PATH`.

## 2. Код

```bash
git clone <репозиторий> hh-autopilot
cd hh-autopilot
cp .env.example .env
```

В `.env`:

```
HH_EMAIL=<почта hh.ru>
HH_PASSWORD=<пароль hh.ru>
OPENROUTER_API_KEY=<ключ>
AGENT_BROWSER_EXECUTABLE_PATH=<путь к chrome>
```

```bash
chmod 600 .env
./install.sh /data/.hermes/profiles/orchestrator
```

`install.sh` копирует `scripts/` (с `chmod +x` на `.sh`), `skills/hh-job-search/*` и `domains/hh/*` в указанный профиль. Ничего не удаляет и не перезаписывает `.env`.

**Пути.** Скрипты хранят абсолютный путь профиля-источника (`/data/.hermes/profiles/orchestrator`). Если профиль ставится по другому пути, `install.sh` переписывает этот префикс в скопированных файлах на целевой. Проверка после установки:

```bash
grep -rlI "/data/.hermes/profiles/orchestrator" $PROFILE/scripts $PROFILE/skills | wc -l   # должно быть 0
```

## 3. Браузерный профиль

Профиль `.chrome-hh` создаётся первым запуском watchdog. Нужен один живой логин hh.ru:

```bash
$PROFILE/scripts/hh-session-watchdog.sh
```

Если логина нет — watchdog логинится по `HH_EMAIL`/`HH_PASSWORD`. Если hh.ru просит капчу или код, прогонка останавливается: код/капчу вводит человек (в браузере на экране сервера), после этого повторный запуск watchdog.

## 4. Кроны

Семь задач из `cron/hh-jobs.json`. Примеры (промпт копировать из JSON целиком):

```bash
hermes cron create "0 7,13 * * *" "<prompt>" --name "HH мониторинг" \
  --script hh_discovery_preflight_fastcheck.sh --skill hh-runtime --skill hh-vacancy-monitor

hermes cron create "20,50 8,9,10,14,15,16 * * *" "<prompt>" --name "HH избранное — отклик" \
  --script hh_favorites_preflight.sh --skill hh-runtime --skill hh-favorites-apply --skill hh-apply

hermes cron create "10 7-20 * * *" "<prompt>" --name "HH переписки — вопросы и выход из отказов" \
  --script hh_chats_preflight.sh --skill hh-runtime --skill hh-forms

hermes cron create "0 9 * * *" "" --name "Переписка — вопросы без ответа" \
  --script hh_asks_daily.sh --no-agent

hermes cron create "*/15 7-22 * * *" "" --name "HH приглашения — сигнал о продолжении диалога" \
  --script hh_invite_watch.sh --no-agent

hermes cron create "30m" "" --name "Анкеты — заполнение" \
  --script hh_forms_worker.sh --no-agent

hermes cron create "0 10 * * 1" "" --name "Анкеты — недельный обзор базы знаний" \
  --script hh_forms_kb_review.sh --no-agent
```

Доставку (`--deliver`) поставить на свой канал: `telegram`, `matrix:!room:server` или `local`.

## 5. Конфиг кандидата

`skills/hh-job-search/config.yaml` заполняется под конкретного человека:

- `candidate` — имя, позиционирование, стек, кейсы с цифрами
- `search.urls` — сохранённые поиски hh.ru (поиск работает по ним, не по ключевым словам)
- `scoring.hard_gates` — что отсекается всегда (зарплата ниже порога, офис при удалёнке, не тот уровень)
- `cover_letter` — структура, длина, запрещённые формулировки

## 6. Проверка

```bash
# 1. логин жив
$PROFILE/scripts/hh-session-watchdog.sh && echo ok

# 2. очередь избранного читается
python3 $PROFILE/scripts/hh_backlog_gate.py; echo "exit=$?"

# 3. lease свободен
python3 $PROFILE/scripts/hh_browser_lease.py status 2>/dev/null || true

# 4. первый прогон вручную, без крона
hermes cron run "HH мониторинг" 2>/dev/null || true
```

Первый прогон лучше смотреть глазами: он покажет, распознаётся ли выдача hh.ru и работают ли селекторы.

## Перенос с другой машины

Что переносить **нельзя** (создаётся заново): `.chrome-hh*`, `application-log.json`, `state/hh_*`. Их копирование между машинами бессмысленно: cookie зашифрованы ключом ОС, а ledger привязан к аккаунту hh.ru.

Что переносить **нужно**: `config.yaml`, очередь анкет (`hh_forms_kb.py` база), `application-log.json` — если нужна история откликов.
