# HH Browser JS Utils

Reusable JavaScript snippets for HH.ru interactions via Browserbase.

## Vacancy Response URL Extraction

```js
// Extract the first Respond href on a favorites page (SPA-safe)
document.querySelector('a[href*="/vacancy_response?"]')?.href

// Get ALL vacancy links from favorites list — scope to <main> to exclude sidebar suggestions
Array.from(document.querySelectorAll('main a[href*="/vacancy/"]'))
  .map(a => ({text: a.textContent.trim().substring(0,80), href: a.href}))
```

⚠️ **Why scope to `main`:** The favorites page renders a "suitable vacancies" sidebar section with its own `<a href="/vacancy/...">` elements. Without `main`, those sidebar suggestions pollute the results. Scope to `main a[href*="/vacancy/"]` and verify each result has `hhtmFrom=favorite_vacancy_list` to confirm it's from the favorites list.

⚠️ **Snapshot may show fewer items than actually exist:** The compact `browser_snapshot` truncates favorites items beyond the visible viewport. A page showing only ~9 items in the snapshot may contain 13+ actual favorites. Always use JS extraction (`document.querySelectorAll('main a[href*="/vacancy/"]')`) to get the complete list, then cross-reference with the snapshot for "You have applied" / "Chat" badge status per item.

## Employer ID Extraction

```js
// Get all employer links and IDs from page
Array.from(document.querySelectorAll('a[href*="/employer/"]'))
  .map(a => ({text: a.textContent.trim(), href: a.href}))
```

Employer URL format: `https://hh.ru/employer/{employerId}?dpt=...&hhtmFrom=...`

## Vacancy Response URL Construction

If the direct querySelector fails or returns the wrong vacancy:

```
https://hh.ru/applicant/vacancy_response?vacancyId={VACANCY_ID}&employerId={EMPLOYER_ID}
```

## Resume Selection (React Combo Box)

### Attempt 1: Simple JS click on option

```js
var opts = document.querySelectorAll('[role="option"]');
for(var i=0; i<opts.length; i++) {
  if(opts[i].textContent.includes('CMO / Директор по маркетингу')) {
    opts[i].click();
    break;
  }
}
```

### Attempt 2: JS click on radio input inside option

```js
var radios = document.querySelectorAll('[role="option"] input[type="radio"]');
for(var i=0; i<radios.length; i++) {
  if(radios[i].closest('[role="option"]').textContent.includes('CMO / Директор по маркетингу')) {
    radios[i].click();
    break;
  }
}
```

### Attempt 3: Native PointerEvent + MouseEvent dispatch

```js
var cmoOpt = document.querySelector('[role="option"]:nth-child(6)'); // position may vary
if(cmoOpt) {
  cmoOpt.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true,cancelable:true,view:window}));
  cmoOpt.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,cancelable:true,view:window}));
  cmoOpt.dispatchEvent(new MouseEvent('click', {bubbles:true,cancelable:true,view:window}));
}
```

### Verify selection

```js
// Check selected option while dropdown is open
var sel = document.querySelector('[aria-selected="true"]');
sel ? sel.textContent : 'not selected';

// ⚠️ Check which radio is checked — may return 'none checked' even when selection succeeded
// HH's React combobox sometimes doesn't update the native radio :checked attribute in real time.
// The radio IS checked in HH's internal state, but querySelector(':checked') misses it.
var checkedRadio = document.querySelector('[role="option"] input[type="radio"]:checked');
checkedRadio ? checkedRadio.closest('[role="option"]').textContent : 'none checked (may be false negative)';
```

### Confirm selection by button text (most reliable)

The radio `:checked` query can be a false negative. **The real proof is the button text after closing the dropdown:**
```js
// Read the resume button text after the dropdown is dismissed
document.querySelector('button[id*="resume"],[class*="resume-select"]')?.textContent?.trim();
// Or any button below the "Resumes to response to" label that contains a resume title
```
If the button text changed to your target resume, selection worked even if `:checked` returned null.

## Cover Letter

```js
// Fill cover letter via JS (works even if textarea is hidden)
var ta = document.querySelector('textarea');
if(ta) {
  ta.value = 'Ваш текст сопроводительного письма...';
  ta.dispatchEvent(new Event('input', {bubbles:true}));
  ta.dispatchEvent(new Event('change', {bubbles:true}));
}
```

## Submit Application

```js
var btns = document.querySelectorAll('button');
for(var i=0; i<btns.length; i++) {
  if(btns[i].textContent.includes('Send application')) {
    btns[i].dispatchEvent(new PointerEvent('pointerdown', {bubbles:true,cancelable:true,view:window}));
    btns[i].dispatchEvent(new PointerEvent('pointerup', {bubbles:true,cancelable:true,view:window}));
    btns[i].dispatchEvent(new MouseEvent('click', {bubbles:true,cancelable:true,view:window}));
    break;
  }
}
```

## Application Verification

After clicking "Send application", the page redirects to the vacancy URL. Confirm by checking for badges:

```js
// Verify we're on the vacancy page (not the response form)
window.location.href.includes('/vacancy/') && !window.location.href.includes('vacancy_response')

// Confirm "You applied" badge is present
document.querySelector('[class*="applied"i]')?.textContent

// Confirm "Apply with another resume" or "Chat" button appeared
document.querySelector('button:has-text("Apply with another resume"), button:has-text("Chat")')?.textContent
```

## Chat URL Extraction

```js
// Basic extraction — works on the main /chat page but returns only ~11 visible conversations
Array.from(document.querySelectorAll('a[href*="/chat/"]'))
  .map(a => ({text: a.textContent.trim().substring(0,50), href: a.href}))
```

### Complete chat list via sidebar (recommended)

The main `/chat` page lazy-loads only the ~11 most recent conversations. To get a **more complete list** (18-22 conversations), navigate into any specific chat first, then query the sidebar DOM:

```js
// Step 1: Navigate to any specific chat first (sidebar renders a larger list)
// Step 2: Extract from sidebar — yields ~18-22 conversations vs ~11 on main page
Array.from(document.querySelectorAll('a[href*="/chat/"]'))
  .map(a => ({text: a.textContent.trim().substring(0,80), href: a.href}))
  .filter(c => c.text.length > 0 && c.href.includes('/chat/') && !c.href.endsWith('/chat/-1'))
```

The sidebar renders an older/wider window of conversations. For **true completeness**, navigate into the oldest and newest chats in the list and repeat the extraction — each navigation may reveal a different lazy-loaded window.

## Chat Message Extraction (data-qa attribute approach)

Reliable way to read all messages in a chat conversation after navigating to its URL:

```js
// Extract messages from a chat — works on the chat detail page
Array.from(document.querySelectorAll('[data-qa*="message"]'))
  .map(m => m.textContent.trim())
  .filter(t => t.length > 0)
```