# Dead-Browser Subagent Timing Gap

**First observed:** 2026-07-15 15:00 CET

**Scenario:** Orchestrator's browser is dead (ERR_TUNNEL_CONNECTION_FAILED on both hh.ru AND example.com). Auto-apply for Score ≥ 3 candidates is delegated to a subagent with its own independent browser session via `delegate_task`.

**Problem:** Background delegations are NOT durable across session boundaries. If the cron session ends (report delivered, job timeout) before the subagent finishes its work, the subagent's result is **discarded permanently**. The subagent may have successfully applied but the orchestrator never learns the outcome.

**Root cause:** `delegate_task` returns immediately with a delegation ID. The subagent runs in an isolated context. Its result re-enters the conversation as a new message when it finishes — but only if the parent session is still alive. Cron jobs have a finite lifespan (bounded by timeout or report delivery). The subagent may need 60-120 seconds to navigate vacancy pages, check filters, write cover letters, and submit applications.

**Impact:**
- The cron report says "attempted" not "applied/skipped"
- The candidate was appended to memory.md as "new" so it will be cross-referenced and re-scored in the next cycle
- If the subagent actually applied, the next cycle will detect "already applied" on the vacancy page and skip it
- Duplicate application is unlikely because the subagent browser session is independent — but if the same candidate is discovered again in a future cycle's search, and the subagent's application succeeded, the next cycle will find it in memory.md (since append_memory.py ran before the deadline) and skip it normally

**Mitigation:**
1. Accept the gap — the candidate will be re-evaluated next cycle
2. Report Score 3+ candidates with explicit "attempted but unconfirmed" notes
3. Do NOT re-dispatch in the same cron cycle — the subagent may still be running
4. For high-value Score 4-5 candidates only: dispatch the subagent FIRST (before search page collection, before memory.md update) to maximize its time budget
5. Add a clear note to the report so the user knows to check manually if they want the candidate applied urgently

**Detection:**
- The subagent was dispatched, the report was generated, and the parent session ended
- No subagent result message arrived between dispatch and session end
- The candidate scored ≥ 3 but the report shows "⏳ attempted via subagent" instead of "✓ applied"

**Related pitfalls:**
- `hh-vacancy-monitor` §6 Auto-Apply — dead-browser subagent delegation
- `hh-vacancy-monitor` §Known Issues — browser-use tunnel connection failure