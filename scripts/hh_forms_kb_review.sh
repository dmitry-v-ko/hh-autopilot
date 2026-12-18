#!/usr/bin/env bash
# Недельный обзор базы знаний анкет: покрытие тем, почти-дубли алиасов, новые вопросы.
set -uo pipefail
cd /data/.hermes/profiles/orchestrator || exit 1
PY=python3

echo "Анкеты: обзор базы знаний"
$PY scripts/hh_forms_kb.py report | sed -n '1,3p'

NEW=0
for f in state/forms/*.json; do
  case "$f" in *answers.json|*knowledge.json|*submissions*) continue;; esac
  [ -f "$f" ] || continue
  out=$($PY scripts/hh_forms_kb.py learn "$f" 2>/dev/null)
  echo "$out" | sed -n '1p' | sed "s|^|$(basename "$f"): |"
  n=$(echo "$out" | grep -c -E '^  (PROPOSE|GAP)')
  NEW=$((NEW + n))
  echo "$out" | grep -E '^  (PROPOSE|GAP)' | head -5
done

echo "Требует решения: $NEW"
