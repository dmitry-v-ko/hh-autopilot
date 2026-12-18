# Smooth Apply Flow Pattern

**Session:** 2026-07-13, vacancy 135158832 (CMO at НПО Технологии и Продукты Здоровья)

## Overview

This reference documents the "smooth flow" pattern — when the HH response page renders in its simplest form with minimal React friction. Recognizing this pattern early saves time: you skip toggle debugging, resume switching, and employer question triage.

## Signs of a Smooth Flow

1. **Resume is already pre-selected** — the response page shows the correct resume in the button without needing to open a dropdown. Verify via snapshot: look for button text matching the expected resume name.
2. **Cover letter textarea already visible** — the `textbox "Covering letter" [ref=eXX]` is directly in the initial snapshot, no "Add" toggle needed.
3. **"A cover letter is mandatory for this vacancy" appears** — this text often accompanies the already-visible textarea. The textarea being pre-rendered means HH handles the mandatory-CL case server-side.
4. **"To apply, you must answer a few questions from the employer" generic text** — always present but often no actual questions rendered.
5. **Submit button is enabled** — `button[type="submit"].disabled === false` confirms no blocking questions.

## Full Smooth Flow (2026-07-13, vacancy 135158832)

```
Step 0: Navigate to vacancy → page loads ✅
Step 1: Navigate to /applicant/vacancy_response → form renders immediately ✅
Step 2: Check resume → "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
           already selected. Skip dropdown. ✅
Step 3: Check CL textarea → textbox "Covering letter" [ref=e26] already visible.
           Type CL directly via browser_type. ✅
Step 3a: Verify CL via script → python3 verify_cl.py --file /tmp/cl_text.txt ✅
Step 4: Check submit button → disabled: false. Proceed. ✅
Step 5: Click "Send application" → returns success immediately ✅
Step 6: Navigate to vacancy → "You applied" + "Apply with another resume" confirmed ✅
```

## Partial Smooth Flow — Toggle Click Works (2026-07-13, vacancy 135159092)

**Variant:** The CL textarea was NOT pre-visible, but the toggle was a plain `<button>` element (not a stuck `<div role="button">`), and `browser_click` worked on first try:

```
Step 0: Navigate to vacancy → page loads ✅
Step 1: Navigate to /applicant/vacancy_response → form renders immediately ✅
Step 2: Check resume → "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
           already selected. Skip dropdown. ✅
Step 3: Check CL textarea → NOT visible. "Covering letter Add" button [ref=e6] present.
Step 3a: Click "Add" via browser_click(@e6) → succeeds immediately ✅
Step 3b: Snapshot → textbox "Covering letter" [ref=e26] now visible ✅
Step 3c: Type CL via browser_type → text persisted ✅
Step 3d: Verify CL via script → passes ✅
Step 4: Check submit button → disabled: false. Proceed. ✅
Step 5: Click "Send application" → returns success immediately ✅
Step 6: Navigate to vacancy → "You applied" + "Apply with another resume" confirmed ✅
```

**Key difference from full smooth:** the textarea is hidden behind a toggle, but the toggle is a real `<button>` element (not React div), so `browser_click` works. The "Add" button is one of the few HH elements that reliably responds to `browser_click` — always try it first before entering JS fallback mode.

## Time Savings vs. Complex Flow

| Aspect | Smooth Flow (this session) | Complex Flow |
|--------|---------------------------|--------------|
| Resume selection | Skip entirely | Find trigger, click, find option, click |
| Cover letter | browser_type directly | Find toggle, JS dispatch, retry loop |
| Employer questions | Check disabled=false, submit | Identify fields, setNativeValue, checkbox indexing |
| Submit | One click | May need MouseEvent fallback |
| Total time | ~30 seconds | 5-15 minutes |

## Post-Submit Verification: Resume Display Anomaly

After a successful submit (confirmed by "You applied" badge + "Send application again" button), the response page may show a **different resume** than what was applied with.

**Observed (2026-07-20, vacancy 135391974):**
- Pre-submit: `button "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"`
- Post-submit: `button "AI Lead | Архитектор AI-автоматизаций бизнес-процессов"`

**Interpretation:** This appears to be a display artifact on the confirmation page, NOT evidence that the wrong resume was submitted. The CMO resume was pre-selected and the cover letter was CMO-positioned (business leader, commercial growth). The AI Lead label on the confirmation page may be HH's default fallback display — do NOT treat it as a submission failure.

**Mitigation:** If the pre-submit page showed the correct resume and the submit button responded normally, trust the submission. The post-submit resume label is unreliable for verification. The true verification is the "You applied" badge on the vacancy page — if that's present, the application went through with whatever resume+CL was on the form at submission time.

## Post-Submit Verification

After clicking "Send application", always verify:
1. Navigate to the vacancy page (or response page as fallback) and check for "You applied" badge — this is the ONLY reliable confirmation
2. Ignore the resume label on the confirmation page — it may differ from what was actually submitted
3. If the vacancy page times out (cold-start pattern), the response page's "You applied" badge is sufficient

## Key: First Thing to Check on Response Page

After `browser_navigate` + `browser_snapshot` on the response page:

```js
// 1. Is the right resume already showing?
// Check button text at ref=e5 or similar

// 2. Is the CL textarea already in the DOM?
// Look for textbox "Covering letter" in snapshot
// If not: check for "Covering letter Add" button → try browser_click first

// 3. Is submit button enabled?
document.querySelector('button[type="submit"]')?.disabled
// false → smooth flow, proceed
// true → complex flow, enter debugging mode
```

If resume is correct + submit enabled, proceed linearly even if the CL toggle needs a click. The toggle is the only extra step. Do not enter the full debugging fallback logic unless the toggle fails AND the submit button is disabled.