# HH Employer-Side AI Assistant Screening

## Pattern overview

Some HH employers (e.g. СПЕЦВМТЕХ) use an **ИИ-помощник** (AI assistant) for automated candidate screening instead of a human recruiter. The chat opens with the AI assistant asking structured screening questions one at a time.

## How it looks

```
[Vacancy application] — initial application
[ИИ-помощник joined the chat]
Question 1: "Расскажите, пожалуйста, у вас есть завершённое высшее образование по экономике, технике или ИТ?"  09:12
Question 2: "Спасибо за информацию. Следующий вопрос: есть ли у вас опыт взаимодействия с компаниями добывающей промышленности в B2B?"  09:12
```

## Key characteristics

1. **Structured flow** — questions are asked one at a time in sequence. Each question acknowledges the previous answer ("Спасибо за информацию. Следующий вопрос:").
2. **Quick-reply buttons in the question frame** — embedded as part of the AI assistant's UI, not HH-generated post-send suggestions. E.g. "У меня есть профильный опыт", "Можно без опыта?", "Какая схема оплаты?". These are question-specific, not generic.
3. **Auto-typing response** — after you answer, the AI automatically starts typing a response. Sidebar shows "Typing" + unread count "1".
4. **Text input still available** — the standard textbox is present and functional. You can type a custom answer or click one of the quick-reply buttons — both work.
5. **AI typing speed is fast** — response appears within seconds.

## Variant: AI assistant buttons coexisting with employer auto-reply

**Observed 2026-07-15 (КФ 21, Product Manager):** The conversation had a standard auto-reply from Сергей ("Спасибо, что откликнулись... ознакомимся... свяжемся") as the latest employer message, BUT also had visible AI assistant quick-reply buttons ("Здравствуйте!", "Какая схема оплаты?", "У меня есть профильный опыт").

**Two possible explanations:**
- The employer configured both an auto-reply AND an AI assistant on the same chat
- The AI assistant was activated after-the-fact (employer turned it on later, after the auto-reply was already sent)

**Decision rule:** The auto-reply is still the latest employer message. The AI assistant buttons are a parallel mechanism, not a new employer message. Classify by the latest MESSAGE content, not by the presence of buttons. See `references/2026-07-15-cron-run.md`.

## How to handle

| Step | Action |
|------|--------|
| Read the question | Same as any employer message — read the full text |
| Check decision table | Most questions are "Clarifying question about experience/skills" → ✅ auto-reply |
| Answer | Either click a quick-reply button OR type a custom answer in the textbox and press Enter |
| Quick-reply vs custom | Quick-reply buttons give common structured answers (yes/no/standard response). Custom typing gives a more nuanced answer using Candidate's profile data. **Prefer custom typing** when the question needs nuance (e.g. "есть ли опыт? — нет прямого, но есть смежный"). |
| Confirm | After pressing Enter, snapshot shows empty textbox. Sidebar shows "Typing" → AI received the answer. |

## Decision classification

| AI question type | Auto-reply? | Example from this session |
|-----------------|-------------|--------------------------|
| Education background check | ✅ Yes | "Есть ли завершённое высшее образование по экономике, технике или ИТ?" |
| Domain experience check | ✅ Yes | "Есть ли опыт взаимодействия с компаниями добывающей промышленности в B2B?" |

## Visual pattern in sidebar

Before answering:
```
СПЕЦВМТЕХ 09:18
Спасибо за информацию. Следующий вопрос: есть ли у вас опыт...
```

After answering (AI typing):
```
СПЕЦВМТЕХ 11:03
Typing 1
```

The "1" is an unread message indicator on the AI's pending response, similar to the "Rejection1" pattern documented in `2026-07-05-cron-run.md`.

## Differences from HH-generated quick-reply buttons

| Type | When appears | Content | Purpose |
|------|-------------|---------|---------|
| HH-generated | After you send ANY message | Generic: "Где находится место работы?", "Какой график работы?", "Какая схема оплаты?" | HH suggestions, ignore unless match |
| AI assistant | Before you answer, as part of question UI | Question-specific: "У меня есть профильный опыт", "Можно без опыта?" | Structured answer options for the screening question |

## Lifecycle continuation: AI screening → human follow-up

**Observed 2026-07-15 (Заиченко Екатерина Александровна, Head of SMM / руководитель отдела блогеров / контента):** After the AI assistant completed its screening (asked about e-commerce experience → Candidate answered with detailed case results → AI left), a **human recruiter** (Светлана) joined the chat independently. The human sent an "Interview" badge **plus a Google Form link** (анкета соискателя).

Unlike the Stergo pattern (2026-07-13) where "Interview" badge is auto-assigned after robot recruiter with no human involvement, this is a **real human follow-up** after passing AI screening.

### How to distinguish human follow-up from auto-assigned "Interview" badge

| Signal | Human follow-up | Auto-assigned badge (Stergo pattern) |
|--------|----------------|--------------------------------------|
| Badge source | Human user (named, e.g. "Светлана") joined chat, badge appears with their first message | No human user joined; badge appears system-generated |
| Messages after AI | At least one human message (form link, question, invitation) | No human messages; only AI assistant lifecycle messages |
| Form link present | Often accompanies human introduction (Google Form URL) | Not present |
| Human profile visible | Avatar/name visible in chat, "Was online" timestamp shown | Only robot recruiter + system "User left" messages |

### Handling human follow-up with form

1. The form link is an **Application form / анкета** per step 5b decision table (confidence 7-10) → delegate to subagent with full candidate profile
2. Reply in chat acknowledging receipt of the form before subagent completes asynchronously
3. Subagent receives: form URL + full Candidate Profile from `/tmp/cv_share/profile/`
4. After form submission: verify success, then the subagent result enters conversation independently

### Variant: Human follow-up with form → scheduling (HighTouch pattern)

**Observed 2026-07-22 (Заиченко Екатерина Александровна, HighTouch, Head of SMM / руководитель отдела блогеров / контента):** A multi-stage lifecycle where the AI assistant screened, then a human recruiter sent a form link, Candidate replied, and the human then sent a scheduling question.

#### Full lifecycle

```
Day 1: AI assistant (ИИ-помощник) screening → asks questions → Candidate answers
Day 1: AI leaves ("User ИИ-помощник left the chat")
Day 1: Human recruiter (Светлана) joins → sends "Interview" badge + Google Form link (анкета)
Day 1: Candidate auto-replies: "Спасибо за приглашение и ссылку на анкету. Заполню её в ближайшее время. Готов к дальнейшему общению."
Day 2: Human recruiter (Светлана/Заиченко Е.А.) sends scheduling: "Здравствуйте, сегодня на минуток 15 смогли бы подключиться в зум в 15:30?"
Day 2: → ASK CANDIDATE (scheduling with specific time)
```

#### Key decision points

| Stage | Action |
|-------|--------|
| AI screening → human joins with form | ✅ Delegate form to subagent (анкета) |
| Candidate replies to form | ✅ Auto-reply is fine (confidence 7-10) |
| Human sends scheduling question | ❌ ASK CANDIDATE (scheduling with specific time) |

#### How to detect

1. The sidebar shows the human recruiter's name (e.g. "Заиченко Екатерина Александровна") in the chat list
2. Opening the chat reveals the AI assistant lifecycle was completed earlier
3. Candidate's own message (auto-reply to form) is visible in the DOM
4. The LATEST message is the human's scheduling question (no `message_my` class)
5. The HH survey overlay ("Рекомендуете ли вы своего работодателя?") may appear — dismiss it with the "x" button (e3 or similar) to see the actual messages

#### Distinguishing from Stergo pattern

| Feature | Stergo (auto-assigned badge) | HighTouch (real human follow-up) |
|---------|------------------------------|----------------------------------|
| After AI leaves | System auto-assigns "Interview" badge, no human messages | Human recruiter joins with form link + message |
| Badge type | "Interview" badge with no human name | "Interview" badge WITH human sender name |
| Candidate reply needed | No — informational | Yes — form needs handling, then scheduling needs decision |
| Subsequent messages | None — badge is permanent | Human later sends scheduling question |

### Lifecycle visualization

```
AI assistant screening (ИИ-помощник)
  → Questions + Candidate's answers
  → AI leaves ("User ИИ-помощник left the chat")
  → [Stergo variant: system auto-assigns "Interview" badge, NO human → informational, skip]
  → [Заиченко variant (form): human joins → "Interview" badge + form → delegate + auto-reply]
  → [HighTouch variant (form → scheduling): human joins → form → Candidate replies → human sends scheduling → ASK CANDIDATE]
```

## Variant: Named-agent AI screening (Олеся pattern)

**Observed 2026-07-17 (AYA Group, AI Automation Engineer / Архитектора AI-решений):** A distinct pattern where the AI assistant operates under a **named human contact** (Олеся) rather than the generic "ИИ-помощник" system user, and asks sequential free-text technical questions.

## Variant: Named-agent AI screening (AINA pattern)

**Observed 2026-07-22 (Tech Duck, Founding Marketing Manager - B2B Growth):** A variant where the AI assistant is named "AINA" and operates under the company's (Tech Duck) profile. AINA sends screening questions as independent messages, each with its own unread count. The sidebar shows "2" unread for two AINA messages.

### Key characteristics

| Feature | AINA pattern | Олеся pattern |
|---------|--------------|---------------|
| Sender name | "AINA" (appears as a named contact under company profile) | Human recruiter's name (e.g. "Олеся") |
| Question format | Free-text messages with no quick-reply buttons | Free-text messages with no quick-reply buttons |
| Question types | Mixed: introductory acknowledgment + specific question (e.g. "What salary level are you considering? (in $)") | Open-ended technical questions (Low-code, Python/JS, Docker) |
| Number of rounds | Currently observed: 1-2 rounds (intro + question) | 3+ detailed technical questions |
| Visibility | AINA name visible in chat DOM, company name in sidebar | Human name visible in both sidebar and chat DOM |

### Example sequence from Tech Duck (2026-07-22)

```
AINA: "Thank you for your response. To better understand your experience, please answer the questions below"
AINA: "What salary level are you considering for this position? (in $)"
```

The salary question is a **compensation** type ask per the decision table → ASK CANDIDATE (confidence 1-3 for auto-reply, must wait for Candidate's input).

### How to handle

1. **Treat as named-agent AI screening** — same as Олеся pattern: each question is a separate message
2. **Classify per decision table** — the question type determines the response (salary → ASK CANDIDATE, experience → auto-reply, etc.)
3. **No quick-reply buttons** — type custom answers in the textbox
4. **The AI name is irrelevant** — the decision rule is based on the employer_message content, not the AI assistant's name

### Detecting in the sidebar

The sidebar shows `CompanyName VacancyTitle Time CompanyName AINAMessageText` — the sender "AINA" is not visible in the sidebar preview text. Only the message content shows. The AINA messages appear as regular employer messages with an unread count. Navigation into the chat reveals the AINA sender name in the DOM.

### Decision table application

| AINA question type | Classification | Action |
|--------------------|----------------|--------|
| "Thank you for your response... answer the questions below" | Introductory (no reply needed) | ⏭ Skip — the next message is the actual question |
| "What salary level are you considering?" | Salary / compensation | ❌ ASK CANDIDATE |
| Experience/skills question | Clarifying question | ✅ Auto-reply from profile |

### Key differences from ИИ-помощник (robot recruiter) pattern

| Feature | ИИ-помощник (robot recruiter) | Named-agent (Олеся pattern) |
|---------|-------------------------------|------------------------------|
| Sender name | "ИИ-помощник" (system user) | Human recruiter's name (e.g. "Олеся") |
| Question format | Question-specific quick-reply buttons available | Free-text only — no buttons offered |
| Question types | Structured screening (yes/no, education, domain) | Open-ended technical questions (Low-code, Python/JS, Docker) |
| Number of rounds | Configurable, but typically 2-3 simple questions | 3+ detailed technical questions |
| Closing round | Not standard — system leaves after questions | Explicit "Спасибо за твои ответы! Есть ли вопросы?" |
| System lifecycle | "User ИИ-помощник joined/left" messages visible | No system lifecycle messages — appears as human conversation |

### Example sequence from AYA Group (2026-07-17)

```
Round 1: "Отлично! Расскажи, пожалуйста, о твоем опыте работы с low-code/No-code платформами,
         особенно с n8n, Botpress, Dify.ai или их аналогами (Make, LangFlow и т.п.)?"
→ Answer: detailed experience with n8n, Make, honest about Botpress/Dify.ai

Round 2: "Понял, отлично! А есть ли у тебя опыт написания кастомных скриптов на Python
         и/или JavaScript? Если да, то в каких задачах использовал?"
→ Answer: Python for CRM integrations, RAG pipelines, Claude CLI agents; JS for n8n

Round 3: "Спасибо за подробный ответ! Расскажи, есть ли у тебя опыт работы с Docker
         и селф-хост решениями?"
→ Answer: Basic Docker (docker-compose for n8n, LLM services), self-hosted workflow,
           honest about no deep DevOps experience

Round 4 (closing): "Спасибо за твои ответы! У меня больше нет вопросов. Есть ли что-то,
                   что ты хотел бы уточнить по вакансии?"
→ Answer: "Всё понятно, вопросов нет. Готов к дальнейшему общению или собеседованию."
```

### How to handle

1. **Same as clarifying questions** — each question is about experience/skills → confidence 7-10, auto-reply from Candidate's profile
2. **No quick-reply buttons** — type custom answers in the textbox (ref=e35 or similar)
3. **Be honest about gaps** — if Candidate's CV doesn't document a specific tool (e.g. Botpress, Dify.ai, Docker), say so honestly. The AI is screening for fit, not testing knowledge
4. **The closing round is not optional** — respond to it briefly. The AI is checking if the candidate is engaged. A simple "Всё понятно, готов к дальнейшему общению" is sufficient
5. **After answering the closing question** — the conversation is considered complete from the AI's side. The sidebar will show our reply as the latest message. The screening data is passed to a human recruiter who follows up later
6. **No "User left" lifecycle message** — unlike the ИИ-помощник pattern, there is no system message indicating the AI left. The conversation simply stops after the closing round

### Detecting in the sidebar

The sidebar preview for this pattern shows a **named contact** (e.g. "Олеся") not "ИИ-помощник". The preview text is the actual question text, not a badge. The conversation appears identical to a human employer conversation in the sidebar — only the nature of the questions (sequential, structured) reveals it's an AI assistant.

### Ambiguity: Human vs AI assistant

Since the sender name is a real human name (Олеся), the conversation looks like a human employer chat. The distinguishing signal is the **sequential question pattern** — each question acknowledges the previous answer (e.g. "Спасибо за подробный ответ! ...") and asks a new one. A human recruiter typically asks all questions in one message, not one-at-a-time with acknowledgment.

**Decision rule:** If the sidebar shows a named contact and the conversation opens into sequential single-question rounds with acknowledgment phrases, treat it as AI assistant screening. Apply the clarifying-question auto-reply rule (confidence 7-10) for each round.

## First encounter
2026-07-05 cron run — СПЕЦВМТЕХ, vacancy "Специалист по искусственному интеллекту"