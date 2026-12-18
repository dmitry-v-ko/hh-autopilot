# Missed Interview Lifecycle — Вотсбеттер Групп

## Full conversation timeline

| Date | Event | Details |
|---|---|---|
| Jul 9 | Candidate applies | "Vacancy application" badge |
| Jul 9 | Employer sends interview invitation | Ирина invites to interview (generic "Interview" badge) |
| Jul 10 (yesterday) | Екатерина joins the chat | User added to conversation |
| Jul 10 | Full interview invitation with details | "суббота 11 июля в 14.00, Zoom с Эдуардом Струговым" |
| Jul 10 03:54 UTC | Ирина sends detailed invite | Meeting link, Zoom credentials, confirmation requested |
| Jul 10 | Our reply: TG handle | We sent "Https://{{TELEGRAM_LINK}}" for alternative contact |
| Jul 11 01:30 UTC | Employer reminder | "кандидат, добрый день! Напоминалка - ждем сегодня в 14.00" |
| Jul 11 11:00 UTC | Interview time (14:00 MSK) | Interview passes with no Candidate response |
| Jul 11 12:02 UTC | Cron detects missed interview | Status set to missed, reminders stopped |

## Pending ask final state

After the interview passed without Candidate's response, the pending ask was updated:

```json
{
  "chat_id": "5465455956",
  "company": "Вотсбеттер Групп",
  "vacancy_title": "Директор по развитию / Business Development Director (influence-маркетинг)",
  "chat_url": "https://hh.ru/chat/5465455956?hhtmFrom=app",
  "employer_message": "кандидат, добрый день! Напоминалка - ждем сегодня в 14.00",
  "type": "scheduling",
  "asked_at": "2026-07-10T12:00:00+00:00",
  "last_reminder_at": "2026-07-11T10:01:23+00:00",
  "reminder_count": 5,
  "resolved": false,
  "candidate_response": null,
  "interview_time": "2026-07-11T11:00:00+00:00",
  "status": "missed",
  "missed_at": "2026-07-11T12:02:00+00:00"
}
```

## Key fields (extended schema)

| Field | Description | Set when |
|---|---|---|
| `status` | `"pending"` (default, implicit), `"missed"` | Set to `"missed"` when interview_time passes without candidate_response |
| `missed_at` | ISO timestamp of when the cron first detected the missed interview | Same moment as status=missed |
| `interview_time` | The scheduled interview time in UTC | Set when interview details are known |

## Behavior after missed status

1. **Do NOT send further reminders** — Candidate was asked 5+ times across 2 days
2. **Keep the ask unresolved** (`resolved: false`) — Candidate may still want to respond (apologize, reschedule)
3. **Report the miss in every cron report** until Candidate responds or the ask is cleaned up (7-day expiry)
4. **Do NOT auto-confirm** after the event passes — even if a native "Да, приду" button is available in the chat DOM
5. **The employer may send a new message** — if they do, the sidebar preview changes and the conversation should be re-evaluated (employer may be offering a reschedule)

## Verification notes

- Chat was navigated and all messages verified via browser_snapshot
- No new employer messages after the reminder — sidebar showed our TG reply as the latest message
- HH-native "Да, приду" / "Другое время" buttons that were present in earlier runs were no longer visible (they disappear after the interview time passes)
- Employer was last online at 04:10 UTC (07:10 MSK) — saw our TG link but no confirmation