#!/usr/bin/env python3
"""hcaptcha.py — hCaptcha auto-solver (checkbox + image challenges): VISION + TRUSTED CLICKS.

Builds ONLY on shared primitives — frame discovery/crop (`recaptcha._capture_hcaptcha_challenge`),
trusted `click-xy` (`recaptcha._click_xy`) and the per-tile YES/NO classifier provider chain
(`tilevision._chat_once`). Nothing is re-implemented here.

Two challenge shapes (read live from the challenge frame):
  * TILE  — `.task-image` cells with real rects (3x3 "select all images with X"): classify each
            tile, click the YES tiles, press the footer button.
  * CLICK — "find things you can recharge" collages drawn on ONE canvas (no per-cell DOM): slice
            the answer zone into a COLS x ROWS lattice, classify every cell concurrently, merge
            touching YES cells into blobs and click each blob's centre.
The VLM only answers YES/NO per cell; geometry, clicking and verification are local code.

Usage (CFX_TAB / CFX env as for the other drivers):
  hcaptcha.py solve [--rounds N]    click the checkbox if present, then solve any open challenge
                                    until the response token is set. Exit 0 solved, 1 not solved.
  hcaptcha.py status                token length + whether a challenge popup is open
Lever / 360Learning: call `solve` right before pressing Submit, then re-check the form.
"""
import io
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _here)
import cfx  # noqa: E402
import recaptcha  # noqa: E402
import tilevision  # noqa: E402

COLS, ROWS = 8, 5           # CLICK-mode lattice
WORKERS = 8
MAX_ROUNDS = 3

_TOKEN_JS = ("(() => { const e = document.querySelector('textarea[name=\"h-captcha-response\"],"
             "input[name=\"h-captcha-response\"]'); return e ? (e.value || '').length : -1; })()")


def token_len() -> int:
    try:
        return int(cfx.evaluate(_TOKEN_JS))
    except Exception:  # noqa: BLE001
        return -1


def _checkbox_center():
    r = cfx.evaluate(
        "(() => { const f = document.querySelector('iframe[src*=\"hcaptcha.com\"][src*=\"frame=checkbox\"],"
        "iframe[data-hcaptcha-widget-id]'); if (!f) return null; const r = f.getBoundingClientRect(); "
        "if (r.width < 10 || r.height < 10) return null; "
        "return JSON.stringify({x: r.x + 28, y: r.y + r.height / 2, w: r.width}); })()")
    return json.loads(r) if r else None


def _frame_rect():
    r = cfx.evaluate("(() => { const f = document.querySelector('iframe[data-hc-challenge=\"1\"]'); "
                     "if (!f) return null; const b = f.getBoundingClientRect(); "
                     "return JSON.stringify({x: b.x, y: b.y, w: b.width, h: b.height}); })()")
    return json.loads(r) if r else None


_TILES_JS = ("(() => { const t = Array.from(document.querySelectorAll('.task-image .image, .task-image'))"
             ".map(e => e.getBoundingClientRect()).filter(r => r.width > 30 && r.height > 30); "
             "const s = document.querySelector('.button-submit'); const sr = s ? s.getBoundingClientRect() : null; "
             "return JSON.stringify({tiles: t.map(r => ({x: r.x, y: r.y, w: r.width, h: r.height})), "
             "submit: sr ? {x: sr.x + sr.width / 2, y: sr.y + sr.height / 2} : null}); })()")


def _crop_png(img, box):
    buf = io.BytesIO()
    img.crop(tuple(int(v) for v in box)).save(buf, format="PNG")
    return buf.getvalue()


def _classify(pngs, task):
    """Concurrent per-cell YES/NO. Returns list[bool|None] (None = no provider answered)."""
    chain = tilevision.provider_chain()
    prompt = tilevision.tile_prompt(task)

    def one(png):
        for prov in chain:
            try:
                return tilevision._chat_once(prov, prompt, png)
            except RuntimeError:
                continue
        return None
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        return list(ex.map(one, pngs))


def _blobs(yes, cols, rows):
    """Connected components (4-neighbour) of YES cells -> list of [(c, r), ...]."""
    seen, out = set(), []
    for r in range(rows):
        for c in range(cols):
            if not yes[r * cols + c] or (c, r) in seen:
                continue
            stack, comp = [(c, r)], []
            seen.add((c, r))
            while stack:
                cc, rr = stack.pop()
                comp.append((cc, rr))
                for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nc, nr = cc + dc, rr + dr
                    if 0 <= nc < cols and 0 <= nr < rows and yes[nr * cols + nc] and (nc, nr) not in seen:
                        seen.add((nc, nr))
                        stack.append((nc, nr))
            out.append(comp)
    return out


def solve_round() -> str:
    """One capture -> classify -> click -> submit cycle. Returns 'no-challenge' | 'submitted' | 'failed'."""
    cap = recaptcha._capture_hcaptcha_challenge(os.environ.get("TMPDIR", "/tmp"))
    if not cap:
        return "no-challenge"
    from PIL import Image
    full = Image.open(cap["full"])
    fr = _frame_rect()
    task = cap["instruction"]
    print(f"hcaptcha: task={task!r}")
    # scale between screenshot pixels and CSS pixels (1.0 on this host, but don't assume)
    try:
        vw = float(cfx.evaluate("innerWidth"))
        sx = full.width / vw if vw else 1.0
    except Exception:  # noqa: BLE001
        sx = 1.0
    geo = json.loads(cfx.eval_frame(recaptcha.HCAPTCHA_FRAME, _TILES_JS) or '{"tiles": [], "submit": null}')
    submit = geo.get("submit")
    clicks = []
    if len(geo["tiles"]) >= 4:                        # TILE mode — rects are frame-local
        tiles = geo["tiles"]
        pngs = [_crop_png(full, ((fr["x"] + t["x"]) * sx, (fr["y"] + t["y"]) * sx,
                                 (fr["x"] + t["x"] + t["w"]) * sx, (fr["y"] + t["y"] + t["h"]) * sx)) for t in tiles]
        verdicts = _classify(pngs, task)
        for t, v in zip(tiles, verdicts):
            if v:
                clicks.append((fr["x"] + t["x"] + t["w"] / 2, fr["y"] + t["y"] + t["h"] / 2))
        print(f"hcaptcha: TILE mode {len(tiles)} tiles, {len(clicks)} picked")
    else:                                             # CLICK mode — lattice over the answer zone
        b = cap["box"]
        zl, zt, zr, zb = b["left"], b["top"], b["right"], b["bottom"]
        cw, ch = (zr - zl) / COLS, (zb - zt) / ROWS
        pngs = [_crop_png(full, ((zl + c * cw) * sx, (zt + r * ch) * sx,
                                 (zl + (c + 1) * cw) * sx, (zt + (r + 1) * ch) * sx))
                for r in range(ROWS) for c in range(COLS)]
        verdicts = _classify(pngs, task)
        yes = [bool(v) for v in verdicts]
        if all(v is None for v in verdicts):
            print("hcaptcha: no vision provider answered — cannot solve")
            return "failed"
        for comp in _blobs(yes, COLS, ROWS):
            cx = sum(c + 0.5 for c, _ in comp) / len(comp)
            cy = sum(r + 0.5 for _, r in comp) / len(comp)
            clicks.append((zl + cx * cw, zt + cy * ch))
        print(f"hcaptcha: CLICK mode {COLS}x{ROWS} lattice, {sum(yes)} YES cells -> {len(clicks)} blobs")
    for x, y in clicks:
        recaptcha._click_xy(x, y)
        time.sleep(0.35)
    if fr and submit:
        recaptcha._click_xy(fr["x"] + submit["x"], fr["y"] + submit["y"])
    time.sleep(2.5)
    return "submitted"


def solve(max_rounds: int = MAX_ROUNDS) -> int:
    if token_len() > 20:
        print("hcaptcha: token already present")
        return 0
    cb = _checkbox_center()
    if cb:
        print("hcaptcha: clicking checkbox")
        recaptcha._click_xy(cb["x"], cb["y"])
        time.sleep(3)
        if token_len() > 20:
            print("hcaptcha: SOLVED (checkbox only)")
            return 0
    for rnd in range(1, max_rounds + 1):
        res = solve_round()
        if token_len() > 20:
            print(f"hcaptcha: SOLVED after round {rnd}")
            return 0
        if res == "no-challenge":
            time.sleep(2)
            if token_len() > 20:
                print("hcaptcha: SOLVED")
                return 0
            print("hcaptcha: no challenge open and no token")
            return 1
        print(f"hcaptcha: round {rnd} -> {res}, retrying")
    print("hcaptcha: NOT solved")
    return 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "status":
        print(f"token_len={token_len()} challenge_open={bool(recaptcha._hcaptcha_answer_box())}")
        return 0
    if argv[0] == "solve":
        n = MAX_ROUNDS
        if "--rounds" in argv:
            n = int(argv[argv.index("--rounds") + 1])
        return solve(n)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
