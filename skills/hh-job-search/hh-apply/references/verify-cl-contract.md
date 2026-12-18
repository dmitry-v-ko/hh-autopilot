# verify_cl.py contract & dry-run tests (2026-08-13)

## Exit-code contract (the pipeline relies on it)

```
exit 0  → CL valid, fill textarea and submit WITH CL
exit 1  → CL invalid, clear textarea and submit WITHOUT CL
exit 2  → reserved (mandatory-CL failure): HH requires CL but CL invalid → do NOT submit, log skipped: mandatory_cl_failed
```

The script exits 1 whenever ANY of these is true:
- CL is a generic profile summary with no reference to the specific role/company
- CL lacks a concrete requirement from the vacancy text (term-overlap check)
- CL contains a numeric claim not found in the evidence files (traceability)
- CL is a near-duplicate of one of the last 20 sent CLs (application-log.json)
- forbidden intro / trait words / no Russian / >500 chars

## Invocation (always pass vacancy + evidence)

```bash
python3 scripts/verify_cl.py \
  --file /tmp/cl_<vacancy_id>.txt \
  --title "<vacancy_title>" \
  --company "<company_name>" \
  --vacancy /tmp/vacancy_<vacancy_id>.txt \
  --evidence /tmp/cv_share/profile/context
```
`--vacancy` accepts raw text or a file path. `--evidence` defaults to
`/tmp/cv_share/profile/context`; pass `/nonexistent` to skip the evidence check
(for tests only — production must pass the real dir).

## Decision flow per vacancy (HH favorites/monitor)

1. Read full vacancy text. Failed → skip (vacancy_not_read).
2. Filters/score → skip if fails.
3. Draft CL ONLY on a pro model (flash never writes CL).
4. Run verify_cl.py:
   - exit 0 → with_cl
   - exit 1 → without_cl (clear textarea)
   - exit 1 + HH mandatory CL → skipped: mandatory_cl_failed
5. NEVER replace a bad CL with a generic/backup/short CL. Bad CL → no CL.

## Dry-run tests (no HH, no browser, no network)

`scripts/test_verify_cl.py` — 5 fixtures: bad generic summary → FAIL,
same bad CL second vacancy → FAIL, no-confirmed-fact → FAIL,
CL not matching vacancy requirements → FAIL, valid fixture → PASS.
Run: `python3 scripts/test_verify_cl.py` — exit 0 = all pass.

`scripts/test_pipeline_dryrun.py` — 3 scenarios mirroring the decision flow:
valid CL → with_cl; bad CL → without_cl; bad CL + HH_MANDATORY_CL=1 → skipped.
Run: `python3 scripts/test_pipeline_dryrun.py` — exit 0 = all pass.

## Audit log

`scripts/audit_log.py --json '{...}'` appends one entry to
`/data/.hermes/profiles/orchestrator/application-log.json` (list under `applications`).
Keys: timestamp, vacancy_url, title, company, resume_used, with_cl,
cover_letter (ONLY when with_cl — the script strips it otherwise),
cl_rejected_reason, submission_confirmed.

## Pitfalls

- `HH_MANDATORY_CL=1` env var must be set BEFORE calling verify()/script in the
  mandatory-CL scenario; the returned dict carries `mandatory: true`.
- The not_generic_summary check requires title AND/OR company — always pass them;
  with neither, the check is skipped (test-only leniency).
- matches_vacancy overlap threshold: ≥2 terms for normal vacancy text, ≥1 for short
  (<200 chars) text — prevents false rejects on terse vacancies.
- Keep test fixtures in the two test scripts, not inline in SKILL.md — they are
  re-runnable probes, not documentation.
