# Scheduling Conversation Lifecycle

Consolidated reference for the multi-stage lifecycle of interview scheduling conversations on HH.ru.

## Lifecycle Stages

```
Stage 0: Employer sends open-ended invitation (no time)
    ↓
Stage 1: Candidate auto-replies asking for scheduling details
    ↓
Stage 2: Employer responds with specific date/time
    ↓
Stage 3: ASK CANDIDATE for confirmation
    ↓
Stage 4: Candidate confirms → send "Да, [time] подходит" to HH
    ↓
Stage 5: Employer may send day-of reminders/follow-ups
    ↓
Stage 6: Interview happens (or lifecycle expires via missed/declined)
```

## Detection per cron run

### Stage 0 → Stage 1 (auto-reply)

**Sidebar signal:** Employer message visible (e.g. "кандидат, здравствуйте! Хотела бы пригласить Вас на интервью. Возможно онлайн или в офисе. Пожалуйста, напишите удобные опции по дням и времени.")

**Action:** Auto-reply (confidence 7-10):
> "Здравствуйте, [Имя]! Спасибо за приглашение. Готов обсудить детали и время собеседования. Мне удобно как онлайн, так и в офисе. Напишите, когда вам будет удобно созвониться."

**No pending ask created** at this stage — the conversation is handled entirely by auto-reply. The cron moves on.

Reference: Decision table row "Interview invitation without date/time" → auto-reply.

### Stage 1 → Stage 2 (employer specifies time)

**Sidebar signal:** The sidebar preview NOW shows the employer's response with a specific date/time (e.g. "кандидат, удобно будет в среду в 14:00 онлайн?"). Candidate's earlier auto-reply is no longer the latest message.

**Detection:** After `browser_navigate` to the chat, use `message_my` CSS class check to find all messages. The employer's latest message will NOT have `message_my`. Candidate's earlier auto-reply WILL have `message_my`. The DOM order: [Candidate's application] [employer invitation] [Candidate's auto-reply asking for time] [employer: specific time] — the last element in DOM order (latest) is the employer.

**Action:** ASK CANDIDATE (scheduling type). Create a pending ask with type=`scheduling`. The employer_message is the specific date/time question.

**Pitfall:** Candidate's auto-reply (Stage 1) is visible in the sidebar as Candidate's own text — but the latest message is the employer's. Do NOT skip because the sidebar shows Candidate's text; always check what's the LATEST in DOM order. The sidebar preview may update slowly — the employer's time-specific message may not appear as the preview text immediately. Navigate into the chat to be sure.

Verified 2026-07-20: Нобилис — Анна's "удобно будет в среду в 14:00 онлайн?" was the latest DOM message after Candidate's auto-reply.

### Stage 2 → Stage 3 (pending ask, awaiting Candidate)

Standard pending ask lifecycle as documented in State Persistence section. Reminder cadence: every 1+ hours, incrementing reminder_count.

Check at each run: open the chat to see if Candidate already replied on HH (in which case the pending ask is unnecessary). Verify with `message_my` CSS class check — if Candidate's own messages contain a scheduling confirmation (e.g. "Да, 14:00 подходит"), mark as resolved immediately.

### Stage 3 → Stage 4 (Candidate confirms)

Candidate responds via Matrix with confirmation of the time. The cron receives the response and sends the reply to HH:
> "Да, 14:00 подходит. Спасибо за ссылку, подключаюсь."

Or Candidate may decline/request reschedule — apply his exact words.

After sending, mark the pending ask as resolved (resolved: true, candidate_response: "<sent text>").

### Stage 4 → Stage 5 (interview confirmed, employer follow-ups)

**"Interview reminder" pattern:** Employer sends "напоминалка — ждем сегодня в 14.00" on the day of the interview. The sidebar preview shows the reminder text. Since Candidate already confirmed, classify as informational — no reply needed. Update the pending ask's `employer_message` and `last_reminder_at`, increment `reminder_count`, but do NOT re-ASK Candidate.

Reference: Decision table row "Interview reminder / scheduling follow-up" pattern.

**"Day-of check" pattern:** Employer sends "Звонок сегодня в силе?" on the day of the interview. Since Candidate confirmed in a prior run, auto-reply confirming (confidence 10). Send: "Да, всё в силе. В [time] как договорились. Жду ссылку."

Reference: Decision table row "Employer follow-up after Candidate confirmed interview on HH" → auto-reply.

### Stage 5 → Stage 6a (interview happens)

If the interview time passes and no follow-up question from the employer, the conversation goes quiet. Mark the pending ask as resolved after 24 hours post-interview (Candidate can handle the outcome himself).

### Stage 5 → Stage 6b (missed — no Candidate response)

If the interview time passes without Candidate confirming (pending ask unresolved since Stage 2/3):

Run the "Interview deadline approaching" escalation from State Persistence rules:

1. **>1 hour before interview:** Escalate urgency in report ("Интервью через X минут, кандидат, нужно решение").
2. **Interview time passed:** Mark as `status: missed`, `missed_at=<ISO-timestamp>`. Do NOT auto-confirm. Do NOT keep incrementing reminders. Flag in report as **⚠️ ПРОПУЩЕНО — собеседование не подтверждено**.
3. **First-time encounter, already past:** If the cron encounters the conversation for the FIRST time after the interview already passed, add to pending asks with `status: missed` immediately (no need to ask Candidate — the time is already past).

Reference: State Persistence rules step 5, `references/2026-07-11-missed-interview-lifecycle.md`, `references/2026-07-15-cron-run.md`.

## Key pitfalls

- **Sidebar preview lags behind DOM state.** After Candidate auto-replies (Stage 1), the sidebar may still show the employer's Stage 0 message as the preview for ~1-2 cron cycles. Navigate into the chat to check the actual latest message.
- **Don't confuse "interview reminder" with "new scheduling question".** A reminder about an already-confirmed time is informational. A new time proposal after a missed interview is a NEW scheduling question that needs re-confirmation.
- **HH-native interview confirmation buttons** ("Да, приду" / "Другое время..." / "Спасибо, неинтересно") appear when an invitation has a specific date/time. These ALSO require ASK CANDIDATE — do NOT click them without confirmation.
- **"Interview" badge after completed AI screening (робот-рекрутер)** is NOT a human interview invitation — HH auto-assigns the badge after robot screening completes. This is informational. See `references/hh-ai-assistant-screening.md`.
- **"Interview" badge on TG redirect** (employer provides their contact info) is NOT a scheduling conversation — it's a redirect. Skip (informational). See decision table "Redirect variant: employer asks candidate to reach out".
- **`asked_at` must be updated when `employer_message` changes.** If the employer sends a new message (e.g. a specific time proposal after Candidate's auto-reply), the pending ask's `employer_message` field is updated by the cron. **The `asked_at` field MUST also be updated to the new message's timestamp.** Failure to do so causes the `asked_at` to drift backward (e.g. showing July 20 when the actual message was July 22), which breaks reminder cadence calculations and can lead to incorrect `status: missed` assignments. Verified 2026-07-22: Нобилис — pending ask had `asked_at: 2026-07-20T08:01:00+00:00` but the actual scheduling question was sent 2026-07-22T04:38:00+00:00; the old `asked_at` was from the initial open-ended invitation, not the specific time proposal.
- **`reminder_count` should be reset when a new employer message creates a fresh scheduling question.** When the employer_message changes (Stage 0→Stage 2 transition), the old `reminder_count` represents reminders for the PREVIOUS question. The new scheduling question is a fresh ask — reset `reminder_count` to 1. This prevents the cron from immediately showing "reminder X of 10+" for a question that was just asked. Verified 2026-07-22: Нобилис had `reminder_count: 16` and `status: missed` for a scheduling question that was actually asked 38 minutes ago — the count was carried over from the Stage 0 invitation.

## Real example: Нобилис (2026-07-20)

```
Jul 17: Candidate applies
Jul 17: Анна sends open-ended interview invitation
Jul 20 01:07: Auto-reply: "Готов обсудить... напишите, когда удобно"
Jul 20 01:38: Анна: "удобно будет в среду в 14:00 онлайн?"
→ Pending ask created (scheduling, Wednesday 22 Jul 14:00 MSK)
→ Pending at time of writing (3+ reminders)
```

See `references/2026-07-20-cron-run.md` for the original run report.

---

## Variant: Recurring scheduling question (employer re-asks after missed interview)

**Observed 2026-07-23 (HighTouch, Head of SMM / руководитель отдела блогеров / контента):** After Candidate missed a scheduling question (July 22), the employer sent the EXACT SAME question text for the next day (July 23).

### How it differs from the standard lifecycle

| Feature | Standard lifecycle | Recurring scheduling variant |
|---------|-------------------|------------------------------|
| Previous state | Pending ask was unresolved | Status=missed (interview time passed) |
| Employer action | First scheduling attempt | Re-asks same question for new day |
| Message text | New question | Identical text (but "сегодня" now refers to new date) |
| Cron action | Create pending ask (type=scheduling) | **Update existing pending ask**: reset `asked_at`, `reminder_count=1`, `status="pending"` |

### Detection

The sidebar shows the same employer message text as before, but with a NEW timestamp (today's date). The cron's `asked_at` drift rule (3-field reset) applies. The key distinguishing signal: the employer's message text is the same but the timestamp is new, AND the conversation's pending ask has `status: missed` or `status: stale`.

### Action

Apply the 3-field reset rule:
1. Update `asked_at` to the new message's timestamp
2. Reset `reminder_count` to 1
3. Reset `status` from `"missed"` to `"pending"`

The question is a fresh scheduling proposal for a new date — treat it as a new ASK CANDIDATE, not a repeat of the old one.

### Pitfall: same text, different meaning

The employer message reads "сегодня на минуток 15 смогли бы подключиться в зум в 15:30?" — "сегодня" (today) is a relative reference. On July 22 it meant July 22 at 15:30. On July 23 it means July 23 at 15:30. The cron must NOT treat the identical text as the same question — the date context changed.

### Pitfall: don't confuse with "Interview reminder" pattern

A reminder says "напоминалка — ждем сегодня" about an ALREADY CONFIRMED interview. A recurring scheduling question is a NEW proposal after a missed interview. The distinguishing signal: check the conversation history — if Candidate never confirmed (no `message_my` with confirmation text), the employer's new message is a fresh scheduling attempt, not a reminder.

### Full lifecycle trace

```
Day 1: AI assistant screening → Candidate answers
Day 1: Human sends form link → Candidate acknowledges
Day 2: Employer sends scheduling question: "Сегодня в 15:30?"
  → Pending ask created (scheduling)
Day 2-3: Candidate doesn't respond → status=missed
Day 3: Employer sends SAME question: "Сегодня в 15:30?" (new date)
  → 3-field reset: asked_at updated, reminder_count=1, status=pending
```

See `references/2026-07-23-cron-run.md` for the full run details.

## Variant: AI screening → form → scheduling (no open-ended invitation)

**Observed 2026-07-22 (HighTouch, Head of SMM / руководитель отдела блогеров / контента):** A lifecycle path where the scheduling question arrives WITHOUT a prior open-ended invitation. The employer's first scheduling message is a direct time proposal, not a response to Candidate's "when is convenient" auto-reply.

### How it differs from the standard lifecycle

| Feature | Standard lifecycle | HighTouch variant |
|---------|-------------------|-------------------|
| Initial contact | Employer sends open-ended invitation | AI assistant screens → human sends form link |
| Candidate's reply | "Готов обсудить... напишите, когда удобно" | "Спасибо за анкету, заполню. Готов к общению." |
| Employer's next message | Specific time proposal (response to Candidate's ask) | Direct scheduling question (not a response to a time ask) |
| Decision | ASK CANDIDATE (scheduling) | ASK CANDIDATE (scheduling) — same outcome |

### Why this matters

The standard lifecycle places the scheduling question as Stage 2 (response to Candidate's Stage 1 auto-reply). In the HighTouch variant, there is NO Stage 1 auto-reply asking for a time — the scheduling question arrives out of the blue, after a form submission acknowledgment. The cron must still create a pending ask (scheduling type) even though the conversation history doesn't follow the standard pattern.

### Detection

The sidebar shows the human recruiter's name + scheduling question. Opening the chat reveals:
- Candidate's last message was a form acknowledgment (not a time-asking auto-reply)
- The employer's scheduling question is the latest message
- No `message_my` class on the latest message

**Action is the same:** ASK CANDIDATE with type=scheduling.

### Pitfall

Don't confuse this with the "post-interview employer follow-up" pattern (where the interview was already confirmed). In this variant, no interview was ever scheduled — the scheduling question IS the first attempt to set a time. The decision table row "Interview invitation with date/time" applies.

### Full lifecycle trace

```
Day 1: AI assistant (ИИ-помощник) screening → Candidate answers
Day 1: AI leaves ("User ИИ-помощник left the chat")
Day 1: Human recruiter (Светлана/Заиченко Е.А.) joins → sends form link
Day 1: Candidate auto-replies: "Спасибо за анкету, заполню. Готов к общению."
Day 2: Human sends scheduling: "Сегодня на минуток 15 смогли бы подключиться в зум в 15:30?"
Day 2: → ASK CANDIDATE (scheduling, same as Stage 2/3)
```

See `references/hh-ai-assistant-screening.md` for the AI screening lifecycle details.

## Real example: Вотсбеттер Групп (2026-07-10 through 2026-07-11)

Full lifecycle from open-ended invitation → auto-reply → specific time → ASK CANDIDATE → 5+ reminders → interview passed without Candidate response → status=missed.

See `references/2026-07-10-run-3.md` (Run 1-3 evolution), `references/2026-07-10-run-4.md` (Run 4: interview invitation with date/time → ASK CANDIDATE), `references/2026-07-11-missed-interview-lifecycle.md` (lifecycle finale).