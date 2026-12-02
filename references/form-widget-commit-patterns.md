# React form-widget commit patterns (Camofox)

Use when a driver reports a field "filled" but submit is still blocked, or when a control
looks present but its handler never fires. The shared engines in `sites/_common/scripts/`
are the first place to fix; patch the canonical driver, not a board-local copy.

## OTP / one-char-per-input widgets

React OTP widgets listen for `InputEvent` with an `inputType`, not for generic `Event('input')`
or `change`. Setting the native `value` setter and dispatching plain events leaves the DOM
looking correct while the widget's state stays empty and the Verify button stays disabled.

Recipe (one digit at a time, after the native setter):

```js
var s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
s.call(el, ch);
el.dispatchEvent(new InputEvent('input', {bubbles:true, inputType:'insertText', data:ch}));
el.dispatchEvent(new KeyboardEvent('keyup', {key:ch, bubbles:true}));
```

Verification signal: the submit/Verify button transitions from disabled to enabled. Reading
`input.value` back is NOT verification — it reflects the DOM write, not React state.

Sign-in pages that gate the OTP inputs behind a tab may default to a Register view; make the
driver reveal the sign-in form (click the visible "Sign in" tab text) before filling, and fail
with an explicit `STUCK_NO_EMAIL_FIELD` if the field stays hidden.

## Buttons that ignore `.click()`

Some React handlers do not fire from `element.click()`. When a control is present but no modal
opens and no navigation happens, dispatch a trusted-shape event:

```js
b.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window}));
```

Apply this to Apply-now / Continue controls before concluding "no Apply CTA" or a dead session.
Keep the text-matched lookup (exact trimmed `innerText`) so account-menu buttons are not hit.

## CAPTCHA checkbox that ignores a frame click

`recaptcha.py click` drives the anchor through an iframe selector. When it returns
`NO-CHANGE … fingerprint-distrust` with no challenge and no token, suspect a click that
never landed rather than a wall. Before handing the posting to a human, do one trusted
coordinate click: scroll the anchor iframe into view, read `getBoundingClientRect()`, then
click `x+28, y+39` (checkbox sits near the top-left of the anchor box).

On Windows, drive that click through the cfx REST endpoint from Python, not the shell wrapper:

```python
cfx.post(f"/tabs/{cfx._tab()}/click",
         {"userId": cfx._uid(), "coordinates": {"x": int(x), "y": int(y)}})
```

`cfx.sh click-xy` silently no-ops when launched from a Windows Python subprocess because the
MSYS child does not inherit `CFX_*` (and sourcing the env file inside that child does not help);
the REST call uses the same endpoint with the cfx module state already loaded. Keep `cfx.sh`
at LF line endings — CRLF makes its `click-xy` branch fail with `$'\r': command not found`.

Verification is a populated `g-recaptcha-response` token (length > 0) or a green check in a
screenshot — never the click's return value. A token proves the sanctioned solve worked, so
continue the same application instead of halting. Do not apply this fallback to a non-listed
CAPTCHA (custom WAF "confirm you are human", hCaptcha): those still halt immediately.

## A11y snap vs DOM truth

`cfx.sh snap` output can omit the live form when a stale overlay (for example a
"Session expired" dialog) is mounted alongside it. Drivers that decide from snap text —
`at_review()` checking for submit text, `modal_question()` requiring a `progressbar:` line —
will report `NO-REVIEW` on a form that is actually filled and submittable.

Before classifying such a posting `Blocked`, read the page directly:

- `document.body.innerText` for submit text and filled values.
- `[role=dialog]` elements for the live application modal.

If the DOM shows a complete form, the failure is a detection bug in the driver: fix the driver
in place so later postings on the same board convert.

## Hard email gate and in-flow editability

A form whose contact email is bound to an account may expose an "About you / Edit" control that
allows only name, title and phone. If the bound address fails the hard email gate and no email
field appears in that editor, the board is structurally undrivable for that run. Check this
**before** sourcing a large queue from the board; report the gate and request a decision instead
of applying with the bound address or repeatedly re-driving.
