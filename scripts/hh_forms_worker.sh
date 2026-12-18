#!/bin/bash
# Одна анкета за прогон: взять из очереди, заполнить, честно отметить итог.
# Успех — только подтверждение формы (exit 0). Всё остальное остаётся в очереди.
set -uo pipefail
cd /data/.hermes/profiles/orchestrator || exit 1
export HH_BROWSER_LEASE_STATE=/tmp/hermes-hh-browser-lease-chats.json
export HH_BROWSER_LEASE_LOCK=/tmp/hermes-hh-browser-lease-chats.lock

# Вход в Google — человеческая стена, а не сбой: без него форма не открывается вовсе.
# Если сессия уже есть где-то рядом, переносим её в профиль анкет и работаем дальше.
PROF=$(python3 scripts/hh_google_session.py check 2>/dev/null | tail -1)
if [ -z "$PROF" ]; then
  python3 scripts/hh_google_session.py sync >/dev/null 2>&1 || true
  PROF=$(python3 scripts/hh_google_session.py check 2>/dev/null | tail -1)
fi
# Гейта на всю очередь нет: часть форм открывается анонимно. Стена входа
# определяется по каждой форме отдельно и гасит прогон сразу.
if [ -n "$PROF" ]; then
  export HH_FORM_PROFILE="$PROF"
  rm -f state/forms/login_wall.json
fi

ITEM=$(python3 scripts/hh_forms_queue.py next)
if [ "$ITEM" = "HH_QUEUE empty" ]; then
  # Тишина каждые полчаса неотличима от поломки: пустая очередь и мёртвый прогон
  # выглядят одинаково — нет сообщения. Раз в сутки говорим одной строкой, когда
  # была последняя подтверждённая форма, и молчим остальные 47 заходов.
  STAMP=state/forms/heartbeat_last.txt
  TODAY=$(date -u +%F)
  if [ "${HH_FORMS_HEARTBEAT_FORCE:-0}" = "1" ] || { [ "$(date -u +%H)" = "10" ] && [ "$(cat "$STAMP" 2>/dev/null)" != "$TODAY" ]; }; then
    printf '%s' "$TODAY" > "$STAMP"
    python3 - <<'PY'
import json
from pathlib import Path
p = Path("state/forms/submissions.jsonl")
rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []
if rows:
    r = rows[-1]
    print(f"Анкеты: очередь пуста. Последняя подтверждённая отправка — {str(r.get('at',''))[:10]}, "
          f"«{r.get('role') or 'без роли'}»: «{r.get('confirmation','')}». Всего отправлено: {len(rows)}.")
else:
    print("Анкеты: очередь пуста, подтверждённых отправок ещё нет.")
PY
  fi
  exit 0
fi

URL=$(printf '%s' "$ITEM" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('url',''))")
ROLE=$(printf '%s' "$ITEM" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('role','') or '')")
SOURCE=$(printf '%s' "$ITEM" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('source','') or '')")
[ -z "$URL" ] && exit 0

# Браузер один на всех: ждём его до четырёх минут, а не сдаёмся с первого отказа.
TOK=""
for i in 1 2 3 4 5 6; do
  TOK=$(python3 scripts/hh_browser_lease.py acquire chats --ttl 900 --max-commands 300 2>&1 | tail -1)
  printf '%s' "$TOK" | grep -qE '^[0-9a-f]{16,}$' && break
  sleep 40
done
if ! printf '%s' "$TOK" | grep -qE '^[0-9a-f]{16,}$'; then
  echo "Анкеты: браузер занят ($TOK), переношу на следующий заход."
  exit 0
fi

SLUG=$(printf '%s' "${ROLE:-form}" | tr 'A-Z' 'a-z' | tr -cs 'a-z0-9' '-' | sed 's/^-//;s/-$//')
python3 scripts/hh_form_fill.py --url "$URL" --role "$ROLE" --submit \
  --out "state/forms/${SLUG:-form}.json" 2>&1 | tail -12
CODE=${PIPESTATUS[0]}
python3 scripts/hh_browser_lease.py release "$TOK" >/dev/null 2>&1

case "$CODE" in
  0) python3 scripts/hh_forms_queue.py mark --url "$URL" --status done --note "отправлено, форма подтвердила"
     echo "Анкета «${ROLE}»: заполнена и подтверждена формой."
     # подтверждение в чат HH — из того же прогона, что отправил анкету
     case "$SOURCE" in
       chat:*) CHAT_ID=${SOURCE#chat:}
               python3 scripts/hh_form_chat_confirm.py "state/forms/${SLUG:-form}.json" "$CHAT_ID" 2>&1 | tail -2 ;;
     esac ;;
  3) python3 scripts/hh_forms_queue.py mark --url "$URL" --status needs_answers --note "часть полей ждёт ответа"
     echo "Анкета «${ROLE}»: остановилась на вопросах, которые нужно задать кандидату." ;;
  4) python3 scripts/hh_forms_queue.py mark --url "$URL" --status unconfirmed --note "форма не подтвердила приём"
     echo "Анкета «${ROLE}»: отправил, но форма не подтвердила приём — повторю." ;;
  6) python3 scripts/hh_forms_queue.py mark --url "$URL" --status login_required --note "форма требует вход в Google: нужен один вход кандидата"
     echo "Анкета «${ROLE}»: заполнена, но Google требует входа — без логина отправить нельзя." ;;
  *) python3 scripts/hh_forms_queue.py mark --url "$URL" --status blocked --note "страница не дала работать"
     echo "Анкета «${ROLE}»: страница/браузер не дали работать, повторю позже." ;;
esac
exit 0
