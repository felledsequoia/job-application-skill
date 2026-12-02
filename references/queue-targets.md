# Queue-size sourcing targets

Use this when the user asks for N fresh postings rather than N applications.

## Steps

1. Treat `pipeline.py --target` as the **applied-count gate**, not the requested queue length. Set it above `applied_today` so the gate stays `WORK`; a `DONE` verdict from `loop-preflight.py` compares applications against that gate and is not a reason to stop a sourcing run with an explicit queue target.
2. Run the funnel across the configured `searches.csv` rows, then rescreen anything left past `--screen-limit`. Drop rows still unscreened after the retry (tab/navigation errors) instead of padding the count.
3. If the funnel wrote more than N keeps, back up `queue.jsonl`, remove unscreened/error rows, dedupe by URL, and keep the first N rows in the file's existing value order (`apply_rank - 2*fit`). Verify `len(rows) == N` and `len({r['url'] for r in rows}) == N`.
4. Before any apply batch, apply the strict London geo-filter to the queue. `precheck.py` admits out-of-London Reed/Reed API/Adzuna rows; the applicant profile is London-only, so those rows must not reach a submit driver just because precheck kept them.
5. Report per board: sourced / fresh / dropped (tracked, precheck, duplicate) / status, then the queued total against N.

## Multi-pass sourcing

One pipeline pass rarely reaches a large target. Run scoped passes and let them accumulate:

1. Pass 1 — the HTTP-only boards with `pipeline.py --target N --http-concurrent --force`. These are fast (off-tab) and produce the bulk of the queue.
2. Pass 2 — the browser-bound boards plus any high-volume HTTP board, with `--own-tab --budget <secs>`. A board with many families multiplies its harvest cost, so bound the pass rather than letting one board consume the whole call.
3. `pipeline.py` merges its output into `queue.jsonl`: existing rows are carried forward except those whose id was re-screened or whose board was in scope for the current pass. Scoped passes therefore accumulate safely; never concatenate queue files by hand.
4. Re-run the row-count/unique-URL check after each pass and stop as soon as the target is met.

## Reusing a drained queue (a new "more applications" round)

When every row in `queue.jsonl` already has a tracker status, a new instruction to keep applying reopens the work but does not reuse those rows:

1. Copy the terminal queue into a gitignored archive (`applications/.apply-run/queue-<round>.jsonl`) and truncate `queue.jsonl`. The pipeline merges rather than replaces, so an unarchived queue is carried forward and its dead rows are counted as pending work.
2. Set `--target` above `applied_today`; preflight `DONE` still fires, but an explicit new instruction overrides that gate (rules 1 and 20).
3. A budget-cut funnel can write hundreds of rows with `jd:null` and `screen_skipped` of `stop-budget`/`screen-limit`. Do not JD-screen them all: run the London geo-filter and the non-IT/off-profile title gate from row metadata in one script, log those `Skipped` rows in a single process (progress every 25; use `--append-new` when the logger reports a Company+Role collision for a genuinely distinct posting), then `jd.py --nav-batch` only the survivors. Keep the analysis file under a gitignored path.
4. Reconcile by canonical id **and** company+role after the funnel: fresh rows are often already tracked under a differently spelled company and must not be driven twice.

## Pitfalls

- Do not stop on a preflight `DONE` when the user's number refers to queue rows. Only `HOLD` stops an apply run; a sourcing run with an explicit N overrides the applied-count gate.
- Do not hand-write a scraper or a `sort -u` funnel to reach N. Add a board/query row to `searches.csv` and rerun the shipped pipeline instead.
- Never count `Applied?` rows as `Applied`; report strict tracker counts only.
- A feed exiting 2 with `pass --nav <url> or --what "<terms>"` means its `searches.csv` row has an empty query — add a query to that row, do not report the board as an outage.
- `urlopen error [SSL: CERTIFICATE_VERIFY_FAILED]` on a feed is a missing CA bundle, not a dead board. Retry once with `SSL_CERT_FILE="$(python3 -c 'import certifi;print(certifi.where())')"` before classifying it blocked.
- A shared script that registers POSIX-only signals dies at import on Windows CPython (`signal has no attribute 'SIGHUP'`). Guard the registration with `getattr(signal, "SIGHUP", None)` and call it only when present.
