#!/usr/bin/env bash
# Установка HH Autopilot в профиль Hermes.
# Использование: ./install.sh [путь-к-профилю]
# По умолчанию: /data/.hermes/profiles/orchestrator
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROFILE="${1:-${HERMES_PROFILE:-/data/.hermes/profiles/orchestrator}}"

say() { printf '%s\n' "$*"; }
fail() { printf 'ОШИБКА: %s\n' "$*" >&2; exit 1; }

[ -d "$PROFILE" ] || fail "профиль не найден: $PROFILE (укажи путь аргументом)"
[ -f "$PROFILE/.env" ] || say "ВНИМАНИЕ: $PROFILE/.env отсутствует — скопируй .env.example и заполни HH_EMAIL/HH_PASSWORD"

# 1. Скрипты
mkdir -p "$PROFILE/scripts"
copied=0
for f in "$SRC"/scripts/*; do
  [ -f "$f" ] || continue
  cp "$f" "$PROFILE/scripts/$(basename "$f")"
  copied=$((copied + 1))
done
chmod +x "$PROFILE"/scripts/*.sh 2>/dev/null || true
say "скрипты: $copied → $PROFILE/scripts"

# 2. Скиллы (каждый скилл — отдельная папка)
mkdir -p "$PROFILE/skills/hh-job-search"
for d in "$SRC"/skills/hh-job-search/*/; do
  name="$(basename "$d")"
  [ "$name" = ".archive" ] && continue
  mkdir -p "$PROFILE/skills/hh-job-search/$name"
  cp -R "$d". "$PROFILE/skills/hh-job-search/$name/"
done
cp "$SRC/skills/hh-job-search/config.yaml" "$PROFILE/skills/hh-job-search/config.yaml"
say "скиллы: $(ls -1 "$PROFILE/skills/hh-job-search" | wc -l) → $PROFILE/skills/hh-job-search"

# 3. Домен
mkdir -p "$PROFILE/domains/hh"
cp "$SRC"/domains/hh/*.md "$PROFILE/domains/hh/" 2>/dev/null || true
say "домен: → $PROFILE/domains/hh"

# 4. Переносимость: код хранит абсолютные пути профиля-источника.
# При установке в другой путь переписываем их на целевой.
SRC_PREFIX="/data/.hermes/profiles/orchestrator"
if [ "$PROFILE" != "$SRC_PREFIX" ]; then
  n=0
  while IFS= read -r f; do
    sed -i "s|$SRC_PREFIX|$PROFILE|g" "$f"
    n=$((n + 1))
  done < <(grep -rlI "$SRC_PREFIX" "$PROFILE/scripts" "$PROFILE/skills/hh-job-search" "$PROFILE/domains/hh" 2>/dev/null)
  say "пути переписаны: $n файлов ($SRC_PREFIX → $PROFILE)"
fi

# 5. Проверки
command -v python3 >/dev/null || fail "нужен python3"
python3 -c 'import sqlite3' || fail "python3 без sqlite3"
say "python3 и sqlite3: ok"

if command -v agent-browser >/dev/null; then
  say "agent-browser: $(agent-browser --version 2>/dev/null | head -1)"
else
  say "ВНИМАНИЕ: agent-browser не в PATH — браузерные шаги не заработают"
fi

# 6. Что дальше
cat <<EOT

Дальше вручную:
  1) .env профиля: HH_EMAIL, HH_PASSWORD, OPENROUTER_API_KEY, AGENT_BROWSER_EXECUTABLE_PATH
     chmod 600 $PROFILE/.env
  2) прогреть сессию hh.ru:
     $PROFILE/scripts/hh-session-watchdog.sh
  3) поставить кроны по cron/hh-jobs.json (hermes cron create), пример в README
  4) проверить, что Chrome-профиль на месте:
     ls $PROFILE/.chrome-hh
EOT
