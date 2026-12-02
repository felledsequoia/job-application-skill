# PII scrubber corrupts CODE tokens (2026-11-18)

The PII scrubber replaced the literal word `password` **inside code**, not just in prose:

- `row.get("password")` → `row.get("[REDACTED — see ats-credentials.csv]")` — empty credential lookups; API feeds exit 2 with an empty message (`adzuna`, `the-dots`).
- `passwordless` inside CSS selectors / variable names → `#signin_button_[REDACTED…]less_…` (login widgets never found).
- `resetpassword` inside a regex → `re.PatternError: bad character range s-c` at module import (`fetch_verification_code.py`).
- `_unused_password`, `def make_password`, `app_password` → `SyntaxError: invalid character '—' (U+2014)` at import (`reed_api`, `jooble`, `careerjet`, `save_credential`, `setup_gmail_imap`, `sf_apply`, `civilservicejobs/fast_stream`, `the-dots`).

## Symptoms

- A feed exits 2 with no useful message.
- A script dies during import with a regex compile error or a `U+2014` SyntaxError.
- IMAP/OTP helpers report no credentials even though `ats-credentials.csv` has an `imap…` row.

## Fix (do this, don't work around)

1. `grep -rn --include='*.py' '\[REDACTED — see ats-credentials.csv\]' sites/ scripts/` — **docstring hits are harmless; code hits are breakage.**
2. Restore CODE tokens from `git show HEAD:<file>` (canonical originals: `row.get("password")`, `passwordless`, `resetpassword`, `_unused_password`, `make_password`, `app_password`).
3. Verify `py_compile` over `sites/*/scripts/*.py scripts/*.py` (use a real temp `cfile`, not `os.devnull`/`nul`).
4. Record the repair in the affected board's `NOTES.md`.

Never add a board-local copy or a shim to dodge this — fix the canonical file in place.
