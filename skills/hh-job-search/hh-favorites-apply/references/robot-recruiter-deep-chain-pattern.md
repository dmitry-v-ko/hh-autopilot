# Deep Robot Recruiter Chain — Persistent Probing After Negative Answers

## Pattern
A robot recruiter that asks **4+ sequential questions** even after the candidate provides honest "no" answers to skill-requirement screening questions. Unlike the Sifox pattern (yes/no buttons, robot leaves after) and the WebGears pattern (free-text relevant questions), this robot *continues probing* with increasingly specific domain questions.

## Distinguishing signal
- "User Робот-рекрутер joined the chat" lifecycle message present
- Robot asks a yes/no button question about skills
- Candidate answers "Нет" (no) — but the robot does NOT leave
- Robot asks another question (often a follow-up free-text question)
- And another. And another. 4+ questions total.

## Verified example — ECOMAF, 2026-07-21
Company: ECOMAF
Vacancy: Коммерческий директор (CCO) — manufacturing company in Astana
Domain: Manufacturing CCO — significant domain mismatch with Candidate's digital/AI profile

**Chain of 4 questions all answered honestly:**

| # | Question | Type | Answer |
|---|----------|------|--------|
| 1 | "Владеете ли вы 100% всеми навыками, указанными в вакансии?" | Yes/no buttons | "Нет, не всеми" |
| 2 | "Имеется у вас успешный опыт в: подборе команды, развитии экспортных направлений, развитии дилерской сети?" | Yes/no buttons | "Нет, не все" |
| 3 | "Какого годового оборота вы добивались лично?" | Free-text | $6M+ at {{EMPLOYER_1}}, {{COMMUNITY_SIZE}} community |
| 4 | "Опишите ваши достижения (подтвержденные)" | Free-text | 5 verified achievements from CV |

After all 4 answers, the robot rendered generic HH quick-reply buttons (not a new question). The robot never said "User left the chat" — it remained in the chat.

## Implications
- **Do NOT assume the robot will leave after a "no" answer.** It may continue probing with domain-specific questions even after acknowledging the skill gap.
- **Each question should still be answered honestly from CV data.** The robot's continued questions do not retroactively invalidate earlier "no" answers.
- **The chain can mix button-based and free-text questions.** After exhausting button options, the robot may switch to free-text.
- **Domain-mismatch screening may be multi-stage.** The robot tests progressively: global skills → specific domain skills → personal achievements → proven results.

## Action
Classify each question as "clarifying question" — auto-reply from Candidate's profile for each round. Same confidence rules (7-10). Answer each round independently from the CV/profile data, even if the overall domain fit is weak. The robot decides what to do with the answers — not the agent.

## Related
- `references/hh-ai-assistant-screening.md` — Named-agent AI screening (Олеся/AYA Group pattern)
- `references/2026-07-16-cron-run.md` — Sifox pattern (button-only robot, leaves after)
- `references/2026-07-21-run-2.md` (this file's creation session) — ECOMAF deep chain full transcript