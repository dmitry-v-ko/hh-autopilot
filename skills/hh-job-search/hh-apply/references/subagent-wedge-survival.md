# Subagent: full-system wedge survival guide

## When this applies

The browser cannot start because the process table is completely exhausted:
- pids.current ≥ 95% of pids.max (checked via /sys/fs/cgroup/)
- zombie count ≥ 300+ under init (PID 1 that doesn't reap orphans)
- `browser_navigate` fails with EAGAIN / `Errno 11` / code -9 repeatedly
- Even `ps aux` and `terminal` commands may fail intermittently with `fork: retry: Resource temporarily unavailable`

## What still works in a wedge

| Tool | Works? | Notes |
|---|---|---|
| `write_file` | ✅ YES | Does not fork — writes directly to disk. Survives the worst wedges |
| `read_file` | ✅ YES | Same reason — no fork needed |
| `terminal` (simple `cat`/`echo`) | ⚠️ Intermittent | Works if enough PIDs briefly free up; may timeout on complex commands |
| `browser_navigate` | ❌ NO | Needs ~400 free PIDs + npm subprocess spawn |
| `execute_code` | ❌ NO | Python import + subprocess needs threads |
| `patch` | ⚠️ Intermittent | May work if the underlying file read/write doesn't need a fork |
| `search_files` | ⚠️ Intermittent | rgp subprocess may fail |

## Survival workflow

When the browser is wedged during an HH application:

### Phase 1: Read the vacancy (works without browser)

```bash
python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-apply/scripts/read_vacancy_curl.py VACANCY_ID --json
```

This uses curl + a Python script that parses HTML server-side. It does NOT need the browser daemon at all.

### Phase 2: Prepare cover letter (no browser needed)

1. Read candidate profile from `/tmp/cv_share/` (it's already synced)
2. Generate CL per rules (4 elements, ≤500 chars)
3. Save to `/tmp/cl_<vacancy_id>.txt`
4. Verify with:
   ```bash
   python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-apply/scripts/verify_cl.py --file /tmp/cl_<vacancy_id>.txt
   ```

### Phase 3: Write result.json (final resort)

Write the result with clear failure context so the orchestrator can decide:

```json
{
  "status": "failed",
  "vacancy_id": 135668261,
  "vacancy_title": "...",
  "cover_letter_used": "...",
  "experiment_group": "with_cl",
  "resume_used": "cmo",
  "vacancy_text_read": true,
  "vacancy_text_snippet": "first 200 chars of description",
  "applied_timestamp": null,
  "error_details": "Full-system process table wedge (pids.current=N, pids.max=1000, zombies=N). browser_navigate fails with EAGAIN/Errno 11. Container restart required before browser-based operations can proceed. All prep work completed: vacancy read, cover letter generated and verified."
}
```

### Phase 4: Survive the wedge to write the file

If even `write_file` starts failing with `can't start new thread`, the wedge is **complete** — wait ~30 seconds (the system may reap a few zombies on its own) and retry. If that also fails, the only option is a container restart, and the session cannot produce a result.json at all.

## After container restart

When the subagent retries on a fresh container:
1. Run `fetch_candidate_data.sh` again (Drive data reset on restart)
2. Re-read the vacancy (curl fallback works immediately)
3. Submit via browser normally — the CL is already prepared

## Prevention

The orchestrator should:
- Check `/sys/fs/cgroup/pids.current` before starting any HH subagent
- If ≥85% of `/sys/fs/cgroup/pids.max`, run a container restart first
- Avoid starting multiple browser-intensive subagents concurrently