# HH Chat: Edit sent CL via «...» → Change (observed 2026-08-12)

## When to use

Отклик уже отправлен, но CL оказался плохим (английский, generic, не по правилам). HH позволяет изменить его через чат — без переотклика.

## Process

1. Find chat ID: `https://hh.ru/chat` → JS query `[...document.querySelectorAll('a[href*="/chat/"])].map(a => ({text: a.textContent.substring(0,50), href: a.href}))`
2. Open chat: `https://hh.ru/chat/{chatId}`
3. Find "Vacancy application" card in snapshot (generic with the CL text, e.g. ref=e37)
4. Inside card: button (ref=e46) — это «...» меню
5. Click inner button → dialog "Change" appears: `menu "Change"` → `menuitem "Change"` → `button "Change"`
6. Click "Change" button (via JS: `document.querySelectorAll('button').filter(b => b.textContent.trim() === 'Change')[0].dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true}))`)
7. Textarea appears with the old CL text — replace with new CL
8. Fill through eval with json.dumps() (same technique as cover letter fill in hh-apply step 4)
9. Send button becomes enabled

## Snapshot element hierarchy (typical)

```
- link "CompanyName" [ref=e45]
- button "menu" [ref=e47]            ← chat menu (About company, Chat members, Leave chat)
- link "Go" [ref=e48]
- generic "Vacancy application[CL text]" [ref=e37]  ← application card
  - button [ref=e46]                  ← THIS is the «...» menu
- button quick replies...
```

After clicking the inner button [ref=e46]:
```
- dialog "Change" [ref=e1]
  - menu "Change" [ref=e4]
    - menuitem "Change" [ref=e15]
      - button "Change" [ref=e17]
```

After clicking "Change":
```
- button "Close message preview" [ref=e15]
  - textbox "Message" [ref=e17]: [old CL text]
```

## Pitfalls

- **«...» button is NOT the chat menu button** (ref=e47). The chat menu is "About the company / Chat members / Disable chat notifications / Leave the chat". The application «...» is INSIDE the "Vacancy application" card.
- **agent-browser `click @e46` opens the menu, but `click @e15` on the "Change" button may not work** — the React menu button inside the dialog needs dispatchEvent, not snapshot click. Use JS: `document.querySelectorAll('button').filter(b => b.textContent.trim() === 'Change')[0].dispatchEvent(new MouseEvent(...))`.\n- **Always verify the Change dialog appeared** — after clicking the «...» menu, check `document.querySelectorAll('button').filter(b => b.textContent.includes('Change')).length > 0` before clicking "Change". If 0, the menu didn't open (wrong index or page state changed).
- **snapshot refs are unstable across page navigations** — the `@e` refs change every page load. Prefer finding buttons by JS index: `document.querySelectorAll('button')[10].dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true}))` — index 10 is typically the «...» button in the chat application card.
- **React "Enter — send message" button stays disabled after CL fill** — the standard `setNativeValue` pattern may not trigger React state. Use **proto-setter** instead of element's own setter:
  ```js
  let ta = document.querySelector('textarea');
  let proto = Object.getPrototypeOf(ta);
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(ta, newCLText);
  ta.dispatchEvent(new Event('input', {bubbles:true}));
  ```
  This activates React's internal state tracking and enables the disabled send button.
- **agent-browser daemon crashes on eval with Russian text** — see workaround below.
- **The page may redirect to login** — session cookies expire. Restore session first.
- **Variable name collision on repeated evals** — the browser context persists variables across eval calls (confirmed heavy pain point 2026-08-12). Use unique names each call (e.g. `btns1`, `btns2`, `txt1`, `txt2`) or wrap EVERY eval in an IIFE: `(() => { let ta = ...; ... })()` — this scopes variables to the expression, preventing redeclaration errors.

## Daemon crash workaround

When agent-browser daemon dies on long eval with Cyrillic:
1. Write CL text to file: `/tmp/cl_{vacancy_id}.txt`
2. Generate JS with escaped unicode via Python:
   ```python
   import json
   with open('/tmp/cl_fix.txt') as f:
       cl = f.read().strip()
   escaped = json.dumps(cl)
   js = f"""let ta = document.querySelector('textarea');
   let setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
   setter.call(ta, {escaped});
   ta.dispatchEvent(new Event('input', {{bubbles:true}}));
   ta.dispatchEvent(new Event('change', {{bubbles:true}}));
   ta.value.length;"""
   print(js)
   ```
3. Restart daemon: `rm -f ~/.agent-browser/default.* && agent-browser --session hh --profile /data/.hermes/profiles/orchestrator/.chrome-hh open ...`
4. Re-login (see login flow below)
5. Navigate to chat, open Change, run eval with the generated JS