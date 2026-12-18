---
name: hh-vacancy-monitor
description: Flash discovery with a durable handoff queue for qualified HH vacancies.
---

# HH discovery

The attached `hh-runtime` skill is runtime SSOT. Source and scoring SSOT is
`/data/.hermes/profiles/orchestrator/skills/hh-job-search/config.yaml`.
Never use the deleted `recruiter` profile, an alternate browser backend, or apply to a vacancy.

The scheduler preflight has already acquired the discovery browser lease and verified the shared HH session. The canonical `agent-browser` wrapper consumes that lease automatically for `--profile /data/.hermes/profiles/orchestrator/.chrome-hh-discovery`. Release it after the terminal report with the exact `release_command` printed by preflight. If the run ends unexpectedly, the lease expires automatically.

Canonical helper paths:

- rejected IDs: `/data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/rejected_ids.py`
- qualified pending queue: `/data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/pending_favorites.py`
- queue store: `/data/.hermes/profiles/orchestrator/state/hh_pending_favorites.json`
- checkpoint outbox: `/data/.hermes/profiles/orchestrator/state/hh_discovery_checkpoint.json`
- native Favorites page: `https://hh.ru/applicant/favorite_vacancies` (never invent or use `/favorites/vacancies`)

1. Run `pending_favorites.py prune-ledger`, then `pending_favorites.py list`.
2. If the queue is non-empty at the start of the run, do not search or score a new source. Process queued records FIFO. Skip browser work and remove an item if `application-log.json` or live HH says it is already applied. If live HH says it is already in Favorites, remove it. Otherwise add it to native HH Favorites. Remove an item only after reopening `https://hh.ru/applicant/favorite_vacancies` in the same canonical session and seeing that exact vacancy ID/title. On failure, leave it queued. Drain as many items as the action budget permits, then report the remaining queue and stop.
3. If the queue is empty at the start, process exactly one discovery URL. Flatten `search.urls.by_resume`, `search.urls.ai_keyword`, `search.urls.ii_keyword`, then every `search.by_resume_urls` entry in config order. Select index `(floor(UTC Unix timestamp / 86400) * 2 + floor((UTC hour - 7) / 6)) mod N`, where N is the flattened source count. The scheduled UTC hours are 07 and 13, so this advances one source per run and covers all 10 sources in five days.
4. Deduplicate programmatically with live HH state, `application-log.json`, rejected IDs, and `pending_favorites.py ids`. Do not open a vacancy already applied, already in Favorites, already rejected, or already queued.
5. Scan result pages by rewriting the URL, never by hunting for a pager: append `&page=0`, `&page=1`, … to the same search URL (0-based, verified 2026-12-09 on `hh.ru/search/vacancy`: page 0 and page 1 returned 50 results each with zero overlap). Stop at 5 pages, or earlier when a page repeats ids already collected, returns nothing, or the browser action budget is exhausted. The 2025-11+ layout has no `pager-next` element, so a pager-based loop always ends after page 1 — that silent stop was the whole search coverage on 07–08.12. Extract compact records only: vacancy ID, title, company, salary/work-format snippet, source URL and result page. Deduplicate the complete collected set before scoring.
6. Run two-stage scoring with Flash and the active config: first pass evaluates all compact unseen records and rejects only clear all-profile mismatches; rank survivors by likely fit, then open and fully score up to 12 of the strongest survivors across the scanned pages. For every full description, apply `scoring.hard_gates` before profile matching, then score every profile and use the maximum allowed profile fit. Hard-gate caps are mandatory: matching a function keyword such as CRM, retention, growth, content or AI cannot raise a vacancy above a failed salary, work-format, schedule, seniority or ownership gate. Salary fails only when an explicit guaranteed range is wholly below the configured floor; an omitted salary is `unknown` and must not lower the score by itself. In particular, a marketing Specialist or ordinary functional manager without team, budget, strategy and ownership of the whole function is not a CMO fit and cannot score above 2.
7. Persist every fully scored vacancy immediately; the checkpoint size is exactly one. Before opening another description, write a qualifying record to the exact checkpoint outbox path above and make the very next tool call the absolute `pending_favorites.py add-file` command, or persist a below-threshold ID through the absolute `rejected_ids.py add` command. Do not batch scores, emit prose, or do more browser work between scoring and persistence. The next deterministic preflight imports and archives a stranded outbox idempotently, so a browser failure, model iteration cap or action cap cannot discard completed scoring.
8. Report source, `pages_scanned`, `pagination_stop_reason`, compact records collected, inspected, rejected, fully scored, newly queued, newly favorited, queue remaining, duplicates, retries/errors and the exact blocking reason. Release the browser lease after reporting.

Favorites is the shared inbox. The separate apply cron handles one complete application per invocation.
