# Employer Questions in React Portal

## Problem

Employer questions (textareas in the apply form) are NOT accessible via standard `document.querySelectorAll('textarea')` from the document level. This query returns 0 elements even when the form visibly has textareas.

## Root Cause

HH renders the apply form in a React portal — a modal outside the main React mount point. The portal's DOM is attached to the document but the textarea elements aren't discoverable by tag-name queries from the document root. Their parent form element IS findable by ID.

## Detection

```js
// WRONG — returns [] even when textareas exist
document.querySelectorAll('textarea');

// RIGHT — works
var form = document.getElementById('RESPONSE_MODAL_FORM_ID');
var tas = form.querySelectorAll('textarea');
```

## Employer Questions Structure

When employer questions exist, the form's `innerHTML` contains:
```
INPUT: name=_xsrf (hidden)
INPUT: name=uidPk (hidden)  
INPUT: name=guid (hidden)
INPUT: name=startTime (hidden)
INPUT: name=testRequired (hidden)
TEXTAREA: name=task_XXXX_text  — employer question answer fields
```

Questions are named `task_{id}_text`. There can be 1-3+ of them. The question text/label is rendered by React and may not be in innerHTML.

## Handling

1. Detect textareas via `form.querySelectorAll('textarea')`
2. If found, check if `testRequired` input exists (value=true means the employer requires answers to proceed)
3. Each question textarea needs to be filled individually via the standard `nativeInputValueSetter` + dispatchEvent approach
4. On flash models — skip (can't write meaningful answers)
5. If submit disabled even after filling all textareas — form may need non-textarea interaction (radio, select) that can't be detected from DOM