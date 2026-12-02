#!/usr/bin/env python3
"""tj_login.py — log the browser tab into TotalJobs (StepStone) or CV-Library from ats-credentials.csv.

Same pattern as scripts/csj_login.py: the credential is read from the gitignored CSV inside this
process and written straight into the page; it is never printed, logged or put in argv.

Usage: python3 scripts/tj_login.py totaljobs|cvlibrary|reed     (CFX_TAB must be a live tab)
Exit 0 = logged in (verified by the page leaving the login URL / showing a sign-out control).
"""
import csv
import json
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "sites", "_common", "scripts"))
import cfx  # noqa: E402

SITES = {
    "totaljobs": {"row": "totaljobs.com", "url": "https://www.totaljobs.com/candidate/login",
                  "email": "input[type=email]", "pw": "input[type=password]", "submit": "button[type=submit]"},
    "cvlibrary": {"row": "cv-library.co.uk", "url": "https://www.cv-library.co.uk/login",
                  "email": "input[type=email],input[name=email]", "pw": "input[type=password]",
                  "submit": "button[type=submit],input[type=submit]"},
    "reed": {"row": "reed.co.uk", "url": "https://www.reed.co.uk/account/SignIn",
             "email": "input[type=email],input#signin_email,input[name=email]", "pw": "input[type=password]",
             "submit": "button[type=submit]"},
}

SET = ("(function(sel,val){const e=document.querySelector(sel);if(!e)return 'NOEL';e.focus();"
       "const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;"
       "s.call(e,val);e.dispatchEvent(new Event('input',{bubbles:true}));"
       "e.dispatchEvent(new Event('change',{bubbles:true}));return 'ok'})(%s,%s)")


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else ""
    if key not in SITES:
        print(__doc__)
        return 2
    cfg = SITES[key]
    email = pw = None
    for row in csv.reader(open(os.path.join(ROOT, "ats-credentials.csv"))):
        if row and row[0].lower().startswith(cfg["row"]) and len(row) >= 3:
            email, pw = row[1], row[2]
            break
    if not pw:
        print("no credentials row for", cfg["row"])
        return 3
    cfx.goto(cfg["url"])
    time.sleep(4)
    for sel, val in ((cfg["email"], email), (cfg["pw"], pw)):
        r = cfx.evaluate(SET % (json.dumps(sel), json.dumps(val)))
        if "ok" not in str(r):
            print("field not found:", sel.split(",")[0])
            return 4
    time.sleep(1)
    cfx.evaluate("document.querySelector(%s).click()" % json.dumps(cfg["submit"].split(",")[0]))
    time.sleep(6)
    url = cfx.evaluate("location.href")
    body = str(cfx.evaluate("document.body.innerText.slice(0,2000)")).lower()
    ok = "login" not in str(url) and "log in" not in body[:300] or "sign out" in body or "log out" in body
    print("logged_in" if ok else "login_failed", "| url:", str(url)[:80])
    return 0 if ok else 5


if __name__ == "__main__":
    sys.exit(main())
