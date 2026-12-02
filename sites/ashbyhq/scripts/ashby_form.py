#!/usr/bin/env python3
"""ashby_form.py — dump an Ashby posting's application-form questions (keyless, HTTP only).

Uses the public jobs.ashbyhq.com non-user GraphQL endpoint the job board itself calls, so
no browser tab is spent. Prints each field's title, type, required flag and selectable
options — exactly what an `ashby.py apply` config needs for `fill` / `radios` / `toggles`
/ `checkboxes` keys.

  python3 sites/ashbyhq/scripts/ashby_form.py <jobs.ashbyhq.com/<org>/<uuid> URL> [--json]
"""
import json
import re
import sys
import urllib.request

Q = """query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) {
  jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) {
    title locationName
    applicationForm { sections { title fieldEntries { ... on FormFieldEntry {
      isRequired
      field } } } }
  } }"""


def fetch(url):
    m = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", url)
    if not m:
        raise SystemExit(f"not an Ashby posting URL: {url}")
    body = json.dumps({"operationName": "ApiJobPosting", "query": Q,
                       "variables": {"organizationHostedJobsPageName": m.group(1),
                                     "jobPostingId": m.group(2)}}).encode()
    req = urllib.request.Request(
        "https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting", data=body,
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fields(url):
    jp = (fetch(url).get("data") or {}).get("jobPosting")
    if not jp:
        return None, []
    out = []
    for sec in (jp.get("applicationForm") or {}).get("sections") or []:
        for fe in sec.get("fieldEntries") or []:
            f = fe.get("field") or {}
            opts = [o.get("label") or o.get("title") for o in (f.get("selectableValues") or [])]
            out.append({"title": f.get("title"), "type": f.get("type"), "path": f.get("path"),
                        "required": fe.get("isRequired"), "options": opts,
                        "desc": ""})
    return jp, out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a:
        print(__doc__); return 2
    jp, fs = fields(a[0])
    if jp is None:
        print("posting not found / closed"); return 1
    if "--json" in sys.argv:
        print(json.dumps({"title": jp["title"], "location": jp.get("locationName"), "fields": fs}, indent=1))
        return 0
    print(f"{jp['title']} — {jp.get('locationName')}")
    for f in fs:
        o = f"  -> {f['options']}" if f["options"] else ""
        print(f"- [{f['type']}]{'*' if f['required'] else ' '} {f['title']}{o}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
