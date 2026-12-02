# Verifying canonical Reed submits

Use when driving Reed with `scripts/reed_apply.py` and turning its reports into proof-backed `Applied` rows.

## Steps

1. Run batches with `CFX_UPLOAD_MODE=inline` when the Camofox server is remote. The script logs `Applied?` on a reported SUBMIT; that status is unconfirmed and is not a strict `Applied`.
2. Verify every reported submit on `https://www.reed.co.uk/account/jobs/applications` in the **same browser session the driver used**. A local Playwright/Edge profile can be signed into a different Reed account and will show false negatives; use the Camofox session with the driver's CFX tab. Check `innerText` for the company name with **both sides lowercased** — Reed renders `CD Recruitment Ltd` where the tracker holds `CD RECRUITMENT LTD`, so a case-sensitive `includes` produces a false negative and a false `Blocked`. Match on role + location + applied date too — the dashboard often shows a trading name (`Oscar Associates`) where the tracker holds the recruiter's legal name (`Oscar Technology`). Absence from a healthy dashboard means the submit did not land.
3. For confirmed rows, copy the dashboard screenshot into `applications/<slug>/confirmation.png` and upgrade with `log-application.py <Company> <Role> Reed <url> Applied --proof applications/<slug>/confirmation.png`.
4. Dedupe handled postings by canonical job id parsed from the URL (`/jobs/ux-designer/<id>`, `?jobId=<id>`), not by exact URL: the driver logs a canonical URL while the queue holds search URLs, so exact-URL matching makes submitted rows look unhandled.
5. Two genuine attempts ending in `STUCK` or `NO APPLY BUTTON` are a structural wall: log `Blocked` with the concrete reason and prior-art checked, then move on. If the geo-filter removed the posting from `queue.jsonl` after it was attempted, recover its company/role from the pre-filter backup before logging — a terminal state still has to be written.

## Pitfalls

- `log-application.py` reaps idle tabs after each resolved application, so a `$CFX_TAB` captured before a batch is dead afterward. Run `cfx.py init` in a **fresh shell** and re-source `.jobenv.run` before verification; `init` in the same shell rewrites the pointer file but leaves the shell's stale variable.
- `log-application.py` refuses to downgrade `Applied?` to `Unverified`, and `reed_apply.py` refuses a duplicate submit while the row is `Applied?`. An unconfirmed row therefore stays `Applied?` with a note — do not retry it through the driver.
- A browser restart mid-batch makes every driver call fail `HTTP 410 Tab no longer exists`. That is an infra window, not a structural wall: re-init and re-drive before writing any `Blocked`. `cfx.py init` may report the same (now healthy) tab id after the restart, so re-verify the dashboard rather than trusting either the 410 or the reused id.
- A dashboard badge count is not proof for an individual posting; check the company name in the visible applications list.
- If `cfx.py init` declares the backend degraded while `/health` reports `browserConnected: true` and `activeTabs >= 0`, check `CFX_URL` in `.jobenv.run`: a failed init may have replaced the remote host with `localhost`. Restore it, then do verification in one Python process with `cfx.open_tab()`, `cfx.set_tab()`, `cfx.goto()`, `cfx.evaluate('document.body.innerText')` and `cfx.shot(path)` — this bypasses stale CLI tab pointers entirely.
