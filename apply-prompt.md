# Apply Prompt — work the sourced queue to terminal states

**Read `SKILL.md` first, in full, before the first application.** It is the operational playbook: the autonomous loop, hard stops, per-board rules, and the prior art for almost every failure you'll meet. Also read `AGENTS.md` (repo contract, host quirks). Applicant facts: `references/applicant-profile.md`. Per-board quirks: `sites/<board>/NOTES.md`. Deep playbooks: `references/*.md`.

If this prompt and SKILL.md disagree, SKILL.md wins unless the user has overridden that rule in writing for this run.

**SKILL.md is the answer key for edge cases, and you must consult it at the moment you're stuck, not just at the start.** Before you mark any application `Skipped` (unable to complete), `Blocked`, or stop, re-open `SKILL.md` and find the section for the symptom: use `grep -n` on its headings and keywords (`Autonomous Application Loop`, `CAPTCHA`, `Psychometric`, `Hard stops`, `Anti-detection`, `Common Pitfalls`), then read that section in full. Also run `python3 scripts/known_wall.py --ats <board> "<symptom>"` and `grep -ril "<keyword>" references/ sites/*/NOTES.md`. Apply the documented fix, or build the fix and record it. Only after that search finds nothing may you call it unresolved. Giving up without this search is the failure mode this prompt exists to prevent.

---

## 1. Task

Work every unhandled row in the sourced queue (`queue.jsonl` unless the user names another path) to a terminal state:

- `Applied` — submitted, with captured proof.
- `Skipped` — screened out, excluded by policy, or unable to complete after recovery (reason recorded).
- `Blocked` — undrivable after the recovery steps in §4, with reason and prior-art check recorded.

No row is left unhandled. No row is applied to twice. There is no run cap: the user has asked for the whole queue.

Preflight first: `python3 loop-preflight.py`. On `verdict=HOLD` (exit 11), stop and report the hold. Otherwise proceed.

## 2. Credentials

- All logins are in **`ats-credentials.csv`** (gitignored, `site,email,password,date`). Read the row for the site you're on.
- **Never print, echo, log or paste a password or code** into chat, a tracked file, `runcfg/`, or a screenshot caption.
- Fill login and password fields with the **`browser_vault`** tool (`action=list` first). Do not type secrets with the browser tool.
- Email OTP or verification codes: self-serve with `python3 scripts/fetch_verification_code.py --sender <substr> --wait 90` (uses the `imap…` row). Never ask the user to relay a code.
- No account on an ATS: sign up with the real email and a strong generated password, then append `site,email,password,date` to `ats-credentials.csv`.
- Prefer email/password over Google SSO. SSO can bind the wrong address, and some forms then refuse edits.

## 3. Per-posting loop

Follow SKILL.md §"Autonomous Application Loop" for every row. In short:

1. **Pick** the next unhandled row. Dedup on the canonical id, not the full URL. Track handled ids for the run.
2. **Screen.** Rows that fail `check_title` / `precheck` / tracker dedup are `Skipped` with the reason. Never re-screen by hand.
3. **Tailor — mandatory for every application, however long it takes.** Build the tailored resume and cover letter with `sites/_common/scripts/tailor.py apply <spec.json> --render` (see its header and `references/fast-loop.md`), and confirm `resume.pdf` exists in `applications/<slug>/` before step 4. Every fact comes from `references/applicant-profile.md`. Never submit with the un-tailored master or the account's stored CV when a tailored PDF exists. The driver must upload the tailored `resume.pdf` wherever the form has an upload field. Where a board only offers the stored CV with no upload (CV-Library 1-Click, TotalJobs one-click Smart Apply), do not submit: log `Blocked` with reason "no tailored upload path" and move on.
4. **Drive** with the shipped driver for that board — see `sites/<board>/NOTES.md` and `sites/<board>/scripts/`. For employer ATS forms: `sites/_common/scripts/atsform.py` and `references/external-ats-drive-playbook.md`.
5. **Review before submit.** `cfx.py shot` and check visually: no unsolved CAPTCHA, every radio and checkbox correct, applicant email correct, no banner covering a control.
6. **Submit**, then **capture proof** (`applications/<slug>/confirmation.png` or `.txt`). No captured confirmation means not `Applied`.
7. **Log** with `sites/_common/scripts/log-application.py` only. Never hand-append the tracker. `--proof` is mandatory for `Applied`.
8. **Dismiss** the posting on its source board at a terminal state (`Applied`/`Skipped`). Never dismiss `Blocked`.

## 4. Strong applications, no sandbagging, self-healing

- **Make every application strong.** Tailored resume, a specific cover letter that names the role and what the applicant has actually done, every required field answered completely and truthfully. Don't shortcut a form to save time.
- **Infrastructure is not a reason to stop. Build around it.** When something breaks, diagnose it, fix it, record the fix, and continue:
  - Wedged or dead browser tab → `references/camofox-dead-tab-recovery.md`, `camofox-tab-wedge-recovery.md`, `camofox-env-recovery.md`. Re-mint your own tab.
  - Expired session → that board's re-login script (e.g. `scripts/reed_login.py`).
  - Widget won't bind → `scripts/probe_widget.py "<label>"` finds a working strategy. Fix the shared engine (`atsform.py`) in place. Never fork a board-local copy.
  - Changed flow or selector → check `references/*` and `NOTES.md` for prior art, then adapt the driver in place.
  - Script crash → read the traceback, patch the canonical file, re-run that one posting.
  - Write each recovery into the board's `NOTES.md` so the next run starts with it.
- **Attempt cap:** 2 genuine attempts at a form with no forward progress, then `Blocked` with the concrete reason. Infra recovery does not count as an attempt. A structural form wall does.
- **Unable to complete → skip, don't stop.** If you cannot finish an application after the recovery steps above, skip it: log it `Skipped` with the reason (e.g. "unable to complete: <concrete reason>"), and move to the next row. Never end the run or wait on a single application because it can't be finished.
- **Blocked is not stopped.** Log it, notify once, and move to the next row.

## 5. Hard stops (non-negotiable — they override "do all")

- **CAPTCHA:** solve it whenever it arises (`recaptcha.py`, `turnstile.py`, CSJ ALTCHA, others per `references/captcha-policy.md`). 3 failed attempts on a posting → `Blocked`, next row. Never halt for one.
- **Login wall that needs a human** (not an OTP you can fetch): stop that site, message the user, wait for "logged in".
- **Never withdraw a submitted application.** If a mismatch shows up after submission, flag it and leave the application exactly as submitted.
- **Never fabricate** employers, dates, grades, certifications, metrics or eligibility answers. Optional EEO questions → "Prefer not to say". Psychometric tests are completed per SKILL.md §Psychometric.
- **Excluded or forbidden sources stay `Skipped`** unless the user has re-enabled them in writing for this run. SKILL.md §Forbidden lists them. Currently: LinkedIn Easy Apply may never be logged `Applied`, and Talent.com and Indeed are excluded by user decree.
- **Payment requests** → `Skipped`, treated as scam.
- **Legally binding attestations** beyond "the information is accurate" → `Blocked`, notify once.
- **Birth and nationality facts** come from `references/applicant-profile.md`. Don't re-ask the user.

## 6. Tab hygiene

- The browser tab is a single serial resource. One driver at a time.
- When a posting reaches a terminal state, or is `Blocked`, close that posting's tab.
- When the run finishes or is blocked, close **your own** `$CFX_TAB`. Do not run `cfx.py prune-tabs`; it reaps other processes' tabs.
- Liveness checks use `ps -p <pid>`. Never `pgrep` (broken on this host). Backgrounded drives run with `python3 -u`.

## 7. Close-out (before reporting any count)

```bash
python3 scripts/close_out.py                      # reconcile tracker vs artifacts; prints GROUND TRUTH
python3 sites/_common/scripts/tracker_stats.py --count
```

Exit 3 means conflicts: fix them first. Report the numbers `close_out.py` prints, not hand-written totals. Strict counts exclude forbidden Easy Apply rows.

Run `bash scripts/check-no-pii.sh` before any push. Don't commit or push unless asked.

## 8. Report

```
APPLY RUN — <date>
Applied: <n> (proof captured)  Skipped: <n>  Blocked: <n>  Unhandled: 0
Recovered infra: one line per recovery
Blocked:
  - <company> — <role> — <reason> — prior-art checked: yes/no
Human needed: <login item + VNC link>, if any
close_out exit: <code> | tracker_stats --count: <n>
```

Terse. Numbers and blockers only. No process narration.
