#!/usr/bin/env python3
"""
Lenovo UK harvester: keyword search -> paginate results -> parse (title, location, url)
per job -> keep UK-located jobs. Unique rows appended to OUT jsonl (dedup by url).
"""
import json, os, re, sys, time
ROOT = '/volume1/py/job-application'
sys.path.insert(0, os.path.join(ROOT, 'sites', '_common', 'scripts'))
import cfx  # noqa: E402

BASE = 'https://jobs.lenovo.com/en_US/careers'
OUT = '/var/services/homes/pry/.hermes/cache/scratch/lenovo_harvest.jsonl'
STATE = '/var/services/homes/pry/.hermes/cache/scratch/lenovo_harvest_state.json'
KEYWORDS = [
    'UX', 'UI', 'design', 'product', 'web', 'digital', 'frontend',
    'software', 'IT support', 'service desk', 'technical writer', 'content', 'QA',
]
SKIP = {'Apply', 'Share', 'Sort by', 'Next >>'}
REQ_RE = re.compile(r'^Req #:\s*(\S+)$')
COUNT_RE = re.compile(r'^\d+-\d+ of')


def js(tpl, *a):
    return cfx.evaluate(tpl % tuple(json.dumps(x) for x in a))


def load_seen():
    seen = set()
    if os.path.exists(OUT):
        for line in open(OUT):
            try:
                seen.add(json.loads(line)['url'])
            except Exception:
                pass
    return seen


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    try:
        with open(STATE, 'w') as f:
            json.dump(state, f)
    except Exception:
        pass


def parse_page(text, apply_hrefs, seen):
    """Return list of new UK job dicts from one results page."""
    links_by_order = [h for t, h in (ln.split('||', 1) for ln in apply_hrefs.split('\n') if '||' in ln)
                      if t == 'Apply' and '/JobDetail/' in h]
    lines = text.split('\n')
    jobs = []
    for i, line in enumerate(lines):
        rm = REQ_RE.match(line.strip())
        if not rm:
            continue
        found_lines = []
        idx = i - 1
        while idx >= 0 and len(found_lines) < 3:
            l = lines[idx].strip()
            if l and l not in SKIP and not COUNT_RE.match(l):
                found_lines.append(l)
            idx -= 1
        if len(found_lines) >= 2:
            jobs.append({'title': found_lines[-1], 'location': found_lines[0], 'req': rm.group(1)})
    out = []
    for j in range(min(len(jobs), len(links_by_order))):
        loc = jobs[j]['location']
        if not ('United Kingdom' in loc or ', England' in loc or loc.endswith(' England')):
            continue
        u = links_by_order[j]
        if u in seen:
            continue
        seen.add(u)
        out.append({'title': jobs[j]['title'], 'location': loc, 'req': jobs[j]['req'], 'url': u})
    return out


def harvest_keyword(kw, seen):
    new_total = 0
    state = load_state()
    offset = int(state.get(kw, 0))
    if offset:
        print(kw, 'resuming at offset', offset, flush=True)
    while True:
        url = '%s/SearchJobs?search=%s&jobRecordsPerPage=10&jobOffset=%d' % (
            BASE, kw.replace(' ', '+'), offset)
        try:
            cfx.goto(url)
        except Exception as e:
            print(kw, 'offset', offset, 'goto err', str(e)[:80], flush=True)
            break
        time.sleep(1.5)
        text = js("(document.body.innerText||'')")
        m = re.search(r'(\d+-\d+ of ([,\d]+) jobs)', text)
        total = int(m.group(2).replace(',', '')) if m else 0
        if offset == 0:
            print(kw, 'total jobs:', total, flush=True)
        if total == 0 or offset > total:
            print(kw, 'DONE (offset', offset, '>= total', total, ')', flush=True)
            state.pop(kw, None)
            save_state(state)
            break
        links = js("(()=>[...document.querySelectorAll('a[href]')].map(a=>[a.innerText.trim(),a.href].join('||')).join('\\n'))()")
        new = parse_page(text, links, seen)
        for r in new:
            r['keyword'] = kw
        new_total += len(new)
        print(kw, 'offset', offset, 'page', (offset // 10) + 1, 'of', (total // 10) + 1,
              'newUK', len(new), 'cumUK', new_total, flush=True)
        if new:
            with open(OUT, 'a') as f:
                for r in new:
                    f.write(json.dumps(r) + '\n')
        state[kw] = offset + 10
        save_state(state)
        offset += 10
    return new_total


def main():
    seen = load_seen()
    kw = sys.argv[1] if len(sys.argv) > 1 else None
    grand = 0
    with cfx.own_tab():
        if kw:
            grand = harvest_keyword(kw, seen)
        else:
            for k in KEYWORDS:
                grand += harvest_keyword(k, seen)
    print('DONE. new UK jobs this run:', grand, '| cumulative unique:', len(seen), flush=True)


if __name__ == '__main__':
    main()
