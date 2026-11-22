# Source and Apply — 100 new applications

**Goal:** source fresh, on-profile roles and apply to **100 new roles**. Each one ends `Applied` with captured proof. Rows that end `Skipped` or `Blocked` don't count toward the 100, so keep sourcing and applying until 100 are `Applied` or every in-scope board and search is exhausted.

**Read `SKILL.md` first, in full, before the first application.** It is the operational playbook: the autonomous loop, hard stops, per-board rules, and the prior art for almost every failure you'll meet. Also read `AGENTS.md` (repo contract, host quirks). Applicant facts: `references/applicant-profile.md`. Per-board quirks: `sites/<board>/NOTES.md`. Deep playbooks: `references/*.md`.

If this prompt and SKILL.md disagree, SKILL.md wins unless the user has overridden that rule in writing for this run.

**SKILL.md is the answer key for edge cases, and you must consult it at the moment you're stuck, not just at the start.** Before you mark any application `Skipped` (unable to complete), `Blocked`, or stop, re-open `SKILL.md` and find the section for the symptom: use `grep -n` on its headings and keywords (`Autonomous Application Loop`, `CAPTCHA`, `Psychometric`, `Hard stops`, `Anti-detection`, `Common Pitfalls`), then read that section in full. Also run `python3 scripts/known_wall.py --ats <board> "<symptom>"` and `grep -ril "<keyword>" references/ sites/*/NOTES.md`. Apply the documented fix, or build the fix and record it. Only after that search finds nothing may you call it unresolved. Giving up without this search is the failure mode this prompt exists to prevent.

---

## 0. Gate and tab

1. `python3 loop-preflight.py`. On `verdict=HOLD` (exit 11), stop and report the hold. On `SLEEP` or `DONE`, stop and report the printed reason. This run's target is 100 new applications, which overrides the default daily target.
2. Only one browser tab in use at a time. Bootstrap with `python3 sites/_common/scripts/cfx.py init` before any browser-bound step.
3. Liveness checks use `ps -p <pid>`. Never `pgrep` (broken on this host). Backgrounded jobs run with `python3 -u`.

## 1. Credentials

- All logins are in **`ats-credentials.csv`** (gitignored, `site,email,password,date`). Read the row for the site you're on.
- **Never print, echo, log or paste a password or code** into chat, a tracked file, `runcfg/`, or a screenshot caption.
- Fill login and password fields with the **`browser_vault`** tool (`action=list` first). Do not type secrets with the browser tool.
- Email OTP or verification codes: `python3 scripts/fetch_verification_code.py --sender <substr> --wait 90` (uses the `imap…` row). Never ask the user to relay a code.
- No account on an ATS: sign up with the real email and a strong generated password, then append `site,email,password,date` to `ats-credentials.csv`.
- Prefer email/password over Google SSO. SSO can bind the wrong address, and some forms then refuse edits.

## 2. Source

**Role vocabulary:** `references/target-roles.md` (tiered families the applicant fits). Searches live in `searches.csv`. Don't name roles in this prompt; take them from those files. Tier A first. Rotate to Tier B only when Tier A yields fewer than 10 fresh postings.

**Fast path:**
```bash
python3 sites/_common/scripts/pipeline.py --target 100 [--boards <comma-list>]
```
This runs the whole sourcing → merge → precheck → JD-screen funnel and writes `queue.jsonl`. It prints counts, `review` items (ambiguous location — report them, don't decide silently), and feed errors. Debug a single feed with that board's `feed.py` directly, then feed it through `merge_sources.py` and `precheck.py`. Never hand-write a scraper or a `sort -u` funnel.

**Fresh = new.** Before applying, drop any row whose canonical id matches a tracker row in a terminal state (`Applied`, `Skipped`, `Blocked`, with `Applied` taking priority). Dedup on Company+Role as well, because a role cross-posted under another URL is still the same role. Use `merge_sources.py --drop-tracked`, `check_title.py` and `precheck.py`. Don't re-implement any of them.

**Boards** (`sites/<board>/scripts/feed.py`; sourced by `pipeline.py` where a `FEEDS` entry exists). The "Apply" column says whether this run may apply through that board:

| Board | Feed | Apply driver | Notes |
|---|---|---|---|
| Reed | `sites/reed.co.uk/scripts/feed.py --pages 4 --all`; `feed_api.py` (API key configured) | `scripts/reed_apply.py <job_id>` | Passwordless: emailed code via IMAP. Re-login: `scripts/reed_login.py`. |
| CV-Library | `sites/cv-library.co.uk/scripts/feed.py` | `sites/cv-library.co.uk/scripts/cvl_apply.py` | Needs account; CV-upload bridge. |
| TotalJobs | `sites/totaljobs.com/scripts/feed.py` | `sites/totaljobs.com/scripts/tj_apply.py` | Needs account. |
| Adzuna | `sites/adzuna.co.uk/scripts/feed.py --what "<role>" --where London --pages 5 --all` | `sites/adzuna.co.uk/scripts/apply.py` | **ApplyIQ form only.** Any other redirect → `Blocked`. |
| Talent.com | `sites/talent.com/scripts/feed.py --pages 2` | `sites/talent.com/scripts/apply.py` | **Excluded by user decree.** Stays `Skipped` unless the user re-enables it in writing. |
| LinkedIn | `sites/linkedin/scripts/feed.py --nav "<searches.csv nav URL>"` | `sites/linkedin/scripts/apply_ea.py` | **Easy Apply is forbidden — never logged `Applied`.** Stays `Skipped` unless re-authorised in writing. Feed clobbers `CFX_TAB`: finish all LinkedIn sourcing before any other browser work. Honour any LinkedIn daily-limit halt. |
| Welcome to the Jungle | `sites/welcometothejungle/scripts/feed.py` | `sites/welcometothejungle/scripts/apply.py` | In-platform apply at `app.welcometothejungle.com/account/applications`. |
| Escape the City | `sites/escapethecity.org/scripts/feed.py` | `sites/escapethecity.org/scripts/apply.py` | Browser-free feed. Driver may need VNC; `Blocked` if a human is needed. |
| The Guardian Jobs | `sites/jobs.theguardian.com/scripts/feed.py` | `sites/jobs.theguardian.com/scripts/apply.py` | Classify `in-platform` vs `external` first. External = employer ATS account wall → `Blocked`. |
| Civil Service Jobs | `sites/civilservicejobs/scripts/feed.py --nav "<csj nav>" --all-pages` | `sites/civilservicejobs/scripts/tal_eform.py` (S1), `tal_sec2.py` (S2) | ALTCHA auto-solved. Log only stable `jobs.cgi?jcode=<id>` URLs. |
| Indeed | `sites/indeed.com/scripts/feed.py` | none | Feed only. Excluded by user decree. |
| JobServe, eFinancialCareers | `sites/jobserve.com/…`, `sites/efinancialcareers.co.uk/…` | none | Feed only. |
| Jooble | `sites/jooble.org/scripts/feed.py` | none | Feed only (API key configured). |
| Careerjet | `sites/careerjet.co.uk/scripts/feed.py` | none | **No API key — report as blocked.** |
| Wellfound | `sites/wellfound.com/scripts/feed.py` | none | **No account — report as blocked.** |
| Hackajob | `sites/hackajob.com/scripts/feed.py` | none | Discovery only. |
| Technojobs, Seek AU | none | none | **No feed script exists — report as a gap. Don't write a scraper.** |
| NHS Jobs, GOV.UK Jobs, Find an Apprenticeship, JobsGoPublic, LGjobs, Parliament, TfL, BBC Careers, CharityJob, Third Sector, jobs.ac.uk, IfYouCould | `sites/<board>/scripts/feed.py` | none | Feed only. Hackney: `sites/hackney/scripts/feed.py`. GCHQ Careers: camofox-only. |
| The Dots, Creativepool, Dezeen, Design Week, Dribbble, Music Business Worldwide, Cybersecurity Job Site, Himalayas, Remotive, Jobicy, Hacker News | `sites/<board>/scripts/feed.py` | none | Feed only. Dezeen: camofox-only (Cloudflare). |
| ApplicationTrack | `sites/applicationtrack.com/scripts/feed.py` | `sites/applicationtrack.com/scripts/autofill.py` (see `NOTES.md`) | If the feed returns cards with 0 fresh, run `diagnose.py` (read-only). |

**Board order:** the user's stated starting point or scope overrides the default. Otherwise start with the apply-capable boards, then the rest for overflow. A board that's exhausted or in cooldown is done for the run, so move on.

## 3. Apply loop

Work each fresh queue row to a terminal state until 100 are `Applied`. Follow SKILL.md §"Autonomous Application Loop" for each row:

1. **Pick** the next unhandled row. Dedup on the canonical id. Track handled ids for the run.
2. **Screen.** Anything that fails `check_title` / `precheck` / tracker dedup is `Skipped` with the reason.
3. **Tailor — mandatory for every application, however long it takes.** Build the tailored resume and cover letter with `sites/_common/scripts/tailor.py apply <spec.json> --render` (see its header and `references/fast-loop.md`), and confirm `resume.pdf` exists in `applications/<slug>/` before step 4. Every fact comes from `references/applicant-profile.md`. Never submit with the un-tailored master or the account's stored CV when a tailored PDF exists. The driver must upload the tailored `resume.pdf` wherever the form has an upload field. Where a board only offers the stored CV with no upload (CV-Library 1-Click, TotalJobs one-click Smart Apply), do not submit: log `Blocked` with reason "no tailored upload path" and move on.
4. **Drive** with the board's driver from the table above, or `sites/_common/scripts/atsform.py` for employer ATS forms (`references/external-ats-drive-playbook.md`).
5. **Review before submit.** `cfx.py shot` and check visually: no unsolved CAPTCHA, every radio and checkbox correct, applicant email correct, no banner covering a control.
6. **Submit**, then **capture proof** (`applications/<slug>/confirmation.png` or `.txt`). No captured confirmation means not `Applied`.
7. **Log** with `sites/_common/scripts/log-application.py` only. Never hand-append the tracker. `--proof` is mandatory for `Applied`.
8. **Dismiss** the posting on its source board at a terminal state (`Applied`/`Skipped`). Never dismiss `Blocked`.
9. Check the running count of `Applied` this run. If it's below 100 and the queue has more rows, continue. If the queue runs out, source again (§2, next `searches.csv` row or Tier B family). If every board is exhausted, stop.

**Make every application strong.** Tailored resume, a specific cover letter that names the role and what the applicant has actually done, every required field answered completely and truthfully. Don't shortcut a form to save time.

**Infrastructure is not a reason to stop. Build around it.** Diagnose it, fix it, record the fix, and continue:
- Wedged or dead browser tab → `references/camofox-dead-tab-recovery.md`, `camofox-tab-wedge-recovery.md`, `camofox-env-recovery.md`. Re-mint your own tab.
- Expired session → that board's re-login script (e.g. `scripts/reed_login.py`).
- Widget won't bind → `scripts/probe_widget.py "<label>"` finds a working strategy. Fix the shared engine (`atsform.py`) in place. Never fork a board-local copy.
- Changed flow or selector → check `references/*` and `NOTES.md`, then adapt the driver in place.
- Script crash → read the traceback, patch the canonical file, re-run that one posting.
- Write each recovery into the board's `NOTES.md`.

**Attempt cap:** 2 genuine attempts at a form with no forward progress, then `Blocked` with the concrete reason. Infra recovery doesn't count as an attempt. A structural form wall does. **Blocked is not stopped:** log it, notify once, and move to the next row.

## 4. Hard stops (non-negotiable — they override the 100 target)

- **CAPTCHA:** solve it whenever it arises (`recaptcha.py`, `turnstile.py`, CSJ ALTCHA, others per `references/captcha-policy.md`). 3 failed attempts on a posting → `Blocked`, next row. Never halt for one.
- **Login wall that needs a human** (not an OTP you can fetch): stop that site, message the user, wait for "logged in".
- **Never withdraw a submitted application.** If a mismatch shows up after submission, flag it and leave the application exactly as submitted.
- **Never fabricate** employers, dates, grades, certifications, metrics or eligibility answers. Optional EEO questions → "Prefer not to say". Psychometric tests are completed per SKILL.md §Psychometric.
- **Excluded or forbidden sources** stay `Skipped` unless re-enabled in writing for this run: LinkedIn Easy Apply (never `Applied`), Talent.com, Indeed.
- **Payment requests** → `Skipped` (scam).
- **Legally binding attestations** beyond "the information is accurate" → `Blocked`, notify once.
- **Birth and nationality facts** come from `references/applicant-profile.md`. Don't re-ask the user.

## 5. Tab hygiene

- One driver at a time. The tab is a single serial resource.
- When a posting reaches a terminal state, or is `Blocked`, close that posting's tab.
- At the end, close **your own** `$CFX_TAB`. Never run `cfx.py prune-tabs`; it reaps other processes' tabs.

## 6. Close-out (before reporting any count)

```bash
python3 scripts/close_out.py                      # reconcile tracker vs artifacts; prints GROUND TRUTH
python3 sites/_common/scripts/tracker_stats.py --count
```

Exit 3 means conflicts: fix them first. Report the numbers `close_out.py` prints, not hand-written totals. Strict counts exclude forbidden Easy Apply rows.

Run `bash scripts/check-no-pii.sh` before any push. Don't commit or push unless asked.

## 7. Report

```
SOURCE+APPLY RUN — <date>
Target: 100 new | Applied: <n> (proof captured) | Skipped: <n> | Blocked: <n> | Unhandled: 0
Verdict: <target met | exhausted | halted (reason)>
Per board: <board> sourced=X fresh=Y applied=Z skipped=S blocked=B
Gaps: Technojobs (no feed), Seek AU (no feed), Careerjet (no key), Wellfound (no account)
Recovered infra: one line per recovery
Blocked:
  - <company> — <role> — <reason> — prior-art checked: yes/no
Human needed: <CAPTCHA or login item + VNC link>, if any
close_out exit: <code> | tracker_stats --count: <n>
```

Terse. Numbers and blockers only. No process narration.
