# Job Sourcing Prompt (generic — SOURCE ONLY)

**Scope: sourcing only. Do NOT apply to any role. Do NOT run any apply driver** (`reed_apply.py`, `cvl_apply.py`, `tj_apply.py`, `apply.py`, `apply_ea.py`, `tal_eform.py`, `autofill.py`, `amazon_apply.py`, `apply_queue.py`, `autodrain.py`, `reed_batch_drive.py`, `easyapply_batch.py`). Do NOT click Apply, Easy Apply, or submit anything on any board. Do NOT log any row as `Applied`.

**Read first:** `AGENTS.md` (repo contract, host quirks) and `SKILL.md` §"Step 1 — Source Postings". Applicant facts: `references/applicant-profile.md` (gitignored; do not copy PII into any tracked file).

---

## 1. Goal

Collect **100 fresh, on-profile postings** into the sourcing queue. "Fresh" = not already in `application-tracker.csv` (by canonical URL id, and by Company+Role), not hidden, not screened out by `check_title.py` / `precheck.py`.

Stop at 100 queued, or when every board in scope is exhausted for every search in scope. Do not pad with off-profile roles.

## 2. Roles — source from the roles file, never from this prompt

- **Role vocabulary:** `references/target-roles.md` (tiered role families the applicant fits). This prompt deliberately names no roles.
- **Search bundles:** `searches.csv` (board + query + nav URL rows). A board or family not present in `searches.csv` is unreachable — add a row there, do not hand-write a scraper.
- **Tier order:** source Tier A first; rotate to Tier B only when Tier A yields fewer than 10 fresh postings.
- If the user names a role family or board in the run request, that scope **overrides** the default order. "Only"/"just" = scope the whole run to those boards and stop when they're done.

## 3. Boards in scope (feed only — no apply driver for any of these)

Each board's feed script is at the path shown. Invoke feeds via `pipeline.py` where a `FEEDS` entry exists; otherwise run `feed.py` directly with the flags shown.

### 3a. Boards that have an apply driver elsewhere — SOURCE ONLY here

| Board | Feed script | Notes |
|---|---|---|
| Reed (scraper) | `sites/reed.co.uk/scripts/feed.py --pages 4 --all` | Use `/jobs/<role>-jobs-in-<location>` URL form. Passwordless login; sourcing doesn't need login. |
| Reed (official API) | `sites/reed.co.uk/scripts/feed_api.py` | API key is configured. Use this for the bulk pass; it's distinct from the scraper (`reedapi` in `pipeline.FEEDS`). |
| CV-Library | `sites/cv-library.co.uk/scripts/feed.py` | Account-gated for some views; if the feed errors on login, record and move on. |
| TotalJobs | `sites/totaljobs.com/scripts/feed.py` | Same adapter covers cwjobs (`--nav` with cwjobs host). |
| Adzuna | `sites/adzuna.co.uk/scripts/feed.py --what "<role>" --where London --pages 5 --all` | Key in `ats-credentials.csv` (`adzuna-api`). Sourcing channel. |
| Talent.com | `sites/talent.com/scripts/feed.py --pages 2` | Cloudflare-walled. If the feed hits a challenge, stop this board for the run and report it — a human clears it, not the agent. |
| LinkedIn | `sites/linkedin/scripts/feed.py --nav "<searches.csv nav URL>"` | Sourcing only. **Do not** run `apply_ea.py` or any Easy Apply path. Feed clobbers `CFX_TAB` — finish ALL LinkedIn sourcing before any other browser work. Honour any user-declared LinkedIn daily-limit halt. |
| Welcome to the Jungle | `sites/welcometothejungle/scripts/feed.py` | Creds exist (`welcometothejungle.com`). |
| Escape the City | `sites/escapethecity.org/scripts/feed.py` | Browser-free (Algolia index). |
| The Guardian Jobs | `sites/jobs.theguardian.com/scripts/feed.py` | Source only; classify later. |
| Civil Service Jobs | `sites/civilservicejobs/scripts/feed.py --nav "<csj nav URL>" --all-pages` | Handles ALTCHA + dedup. Mint SIDs with `scripts/csj_search.py "<keyword>"` if needed; log only stable `jobs.cgi?jcode=<id>` URLs. |

### 3b. General boards (feed only)

| Board | Feed script | Status |
|---|---|---|
| Indeed | `sites/indeed.com/scripts/feed.py` | Strip the leading non-JSON stdout line. May be Cloudflare-walled — record and move on. |
| JobServe | `sites/jobserve.com/scripts/feed.py --pages 3` | Contract-skewed. |
| Jooble | `sites/jooble.org/scripts/feed.py` | API key is configured. |
| Careerjet | `sites/careerjet.co.uk/scripts/feed.py` | **Needs an API key — not configured. Skip and report as blocked.** |
| eFinancialCareers | `sites/efinancialcareers.co.uk/scripts/feed.py --pages 3` | |
| Wellfound | `sites/wellfound.com/scripts/feed.py` | **Needs an account — no creds row. Feed exits 2 by design. Skip and report.** |
| Hackajob | `sites/hackajob.com/scripts/feed.py` | Discovery only — rows are profile-gated, not applyable. |
| Technojobs | `sites/technojobs.co.uk/` | **No `scripts/feed.py` exists.** Do not write a scraper. Report as a gap; skip. |
| Seek AU | `sites/seek.com.au/` | **No `scripts/feed.py` exists.** Do not write a scraper. Report as a gap; skip. |

### 3c. Public sector and charity (feed only)

| Board | Feed script | Notes |
|---|---|---|
| NHS Jobs | `sites/jobs.nhs.uk/scripts/feed.py` | |
| GOV.UK Jobs | `sites/jobs.service.gov.uk/scripts/feed.py` | |
| Find an Apprenticeship | `sites/findapprenticeship.service.gov.uk/scripts/feed.py` | Ask before a volume run. |
| JobsGoPublic | `sites/jobsgopublic.com/scripts/feed.py --nav "<nav>"` | Councils / housing / charities. |
| LGjobs | `sites/lgjobs.com/scripts/feed.py --nav "<nav>"` | Strict subset of JobsGoPublic (shared index) — expect overlap; dedup will drop it. |
| Hackney | `sites/hackney/scripts/feed.py --nav "https://recruitment.hackney.gov.uk/job-search/"` | |
| Parliament | `sites/parliament.uk/scripts/feed.py` | |
| GCHQ Careers | `sites/gchq-careers.co.uk/scripts/feed.py` | Camofox-only (Cloudflare on the search API). |
| TfL | `sites/tfl.gov.uk/scripts/feed.py --nav "<nav>"` | SuccessFactors; board covers TfL + GLA + OPDC. |
| BBC Careers | `sites/careers.bbc.co.uk/scripts/feed.py` | POST API — no nav URL. |
| CharityJob | `sites/charityjob.co.uk/scripts/feed.py --nav "<nav>"` | |
| Third Sector | `sites/jp.thirdsector.co.uk/scripts/feed.py --pages 5` | Whole board is ~97 rows. |
| jobs.ac.uk | `sites/jobs.ac.uk/scripts/feed.py --pages 2` | Universities. |
| IfYouCould | `sites/ifyoucouldjobs.com/scripts/feed.py` | Whole board on one page. |

### 3d. Creative, tech and remote (feed only)

| Board | Feed script | Notes |
|---|---|---|
| The Dots | `sites/the-dots.com/scripts/feed.py` | |
| Creativepool | `sites/creativepool.com/scripts/feed.py --pages 4` | |
| Dezeen | `sites/dezeen.com/scripts/feed.py --pages 3` | Camofox-only (Cloudflare challenge). |
| Design Week | `sites/designweek.co.uk/scripts/feed.py` | |
| Dribbble | `sites/dribbble.com/scripts/feed.py --pages 2` | Remote-heavy. |
| Music Business Worldwide | `sites/musicbusinessworldwide.com/scripts/feed.py` | RSS, whole board in one GET. |
| Cybersecurity Job Site | `sites/cybersecurityjobsite.com/scripts/feed.py` | Niche board. |
| Himalayas | `sites/himalayas.app/scripts/feed.py --pages 5` | Keyless JSON. |
| Remotive | `sites/remotive.com/scripts/feed.py` (`--what <query>` to narrow) | Keyless. |
| Jobicy | `sites/jobicy.com/scripts/feed.py` (`--what <query>` to narrow) | Keyless. |
| Hacker News "Who is hiring" | `sites/news.ycombinator.com/scripts/feed.py` | Monthly thread; discovery only. |

### 3e. Other

| Board | Feed script | Notes |
|---|---|---|
| ApplicationTrack | `sites/applicationtrack.com/scripts/feed.py` | Feed for sourcing. If the feed returns cards but 0 fresh or errors, run the diagnose script to find out why: `sites/applicationtrack.com/scripts/diagnose.py`. Diagnose is read-only for this task — do not run `autofill.py`. |

## 4. Procedure

1. **Gate.** `python3 loop-preflight.py`. On `SLEEP` / `DONE` / `HOLD`, stop and report the printed reason. Source only what it lists as clear, in its printed order.
2. **Browser.** Only one browser tab in use at a time. Bootstrap per `sites/_common/scripts/cfx.py init` if any browser-bound board is in scope. Use `ps -p <pid>`, never `pgrep`. Run any backgrounded job with `python3 -u`.
3. **Fast path (preferred):**
   ```bash
   python3 sites/_common/scripts/pipeline.py --target 100 [--boards <comma-list>]
   ```
   This runs the whole sourcing → merge → precheck → JD-screen funnel and writes `queue.jsonl`. It does not apply. It prints counts, `review` items (ambiguous location — report them, don't decide them silently), and feed errors.
4. **Manual fallback** (only to debug a single feed): run that board's `feed.py` directly, save output to the scratch dir, and feed it through `merge_sources.py` + `precheck.py`. Never hand-write a scraper or a `sort -u` funnel.
5. **Dedup and screen.** Use the shipped `merge_sources.py`, `check_title.py`, `precheck.py`. Never re-implement title screening.
6. **Count.** Verify the queue against the 100 target:
   ```bash
   python3 -c "import json;rows=[json.loads(l) for l in open('queue.jsonl')];print(len(rows), len({r['url'] for r in rows}))"
   ```
   If below 100 and boards remain in scope, rotate to the next `searches.csv` row / Tier B family. If every in-scope board is exhausted, stop and say so.
7. **Report.** Per board: sourced / fresh / dropped (tracked, precheck, duplicate) / error. Then the queued total against the 100 target.

## 5. Hard rules

- **No applying, no submitting, no Easy Apply, no `Applied` rows.** Sourcing writes only the queue and the feed caches.
- **Never hide a posting** (`feed.py hide-batch`) during sourcing — hiding is a terminal-state action for applied/skipped roles only.
- **Never write the tracker by hand.** Use `log-application.py` only if the user explicitly asks to log something; sourcing does not log.
- **No PII in any tracked file.** Applicant name, email, phone, address, postcode, NINO, DOB and demographics stay in gitignored files. Run `bash scripts/check-no-pii.sh` before any push.
- **Stop-and-report, don't work around:** Cloudflare/Turnstile walls (Talent.com, Indeed, Dezeen gate), account walls (Wellfound, CV-Library, TotalJobs), missing API keys (Careerjet), and the LinkedIn daily-limit halt. Record the board as blocked and move on.
- **No invented data.** If a feed returns nothing, record 0 — don't fill the count with off-profile roles or guesses.
- **Don't commit or push** unless asked.

## 6. Output format

```
SOURCE RUN — <date>
Target: 100 | Queued: N | Verdict: <target met | exhausted | blocked>
Per board:  <board>  sourced=X fresh=Y dropped=Z status=<ok|blocked:<reason>|error:<reason>>
Gaps:       Technojobs (no feed.py), Seek AU (no feed.py), Careerjet (no API key), Wellfound (no account)
Review:     <N> ambiguous-location items listed in queue.jsonl with verdict=review
Queue file: queue.jsonl
```
