#!/usr/bin/env bash
# Ежедневный разбор открытых вопросов из переписок HH.
# Журнал ask_queue.jsonl помнит вопрос, но не помнит ответы, отправленные руками в
# интерфейсе, поэтому каждую переписку подтверждаем живым чтением (--live).
set -uo pipefail
cd /data/.hermes/profiles/orchestrator || exit 1

/usr/local/bin/python3 scripts/asks_to_inbox.py >/dev/null 2>&1

/usr/local/bin/python3 scripts/hh_browser_lease.py acquire chats --ttl 900 --max-commands 20 >/dev/null 2>&1
trap '/usr/local/bin/python3 scripts/hh_browser_lease.py release-active >/dev/null 2>&1' EXIT

/usr/local/bin/python3 scripts/hh_asks.py --live
