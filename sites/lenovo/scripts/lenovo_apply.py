#!/usr/bin/env python3
"""
sites/lenovo/scripts/lenovo_apply.py — Lenovo Careers (Workday) apply driver.

Canonical board script for `sites/lenovo/`. Reads the LAST matching
`jobs.lenovo.com (Lenovo Careers)` row of ats-credentials.csv at runtime
(never prints the password), drives the shared camofox tab via cfx + atsform,
screens each JD against references/applicant-profile.md, and logs outcomes
via sites/_common/scripts/log-application.py with --proof.

Subcommands:
  login            open /en_US/careers/Login, sign in, verify the session
  profile          open the candidate profile; report resume attachment state
  upload_resume    upload base-resume-anon.pdf to 'Upload your Resume' + save
  search <q> [loc] run a keyword (+country) search; print UK job rows
  apply <url>      screen + drive the Workday application to submission;
                   save confirmation proof, log the row
"""
import csv
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'sites', '_common', 'scripts'))
import cfx  # noqa: E402
import atsform  # noqa: E402
from precheck import already_applied, is_applied  # noqa: E402

BASE = 'https://jobs.lenovo.com/en_US/careers'
LOGIN_URL = BASE + '/Login'
CRED_SITE = 'jobs.lenovo.com (Lenovo Careers)'
APPLICATIONS = os.path.join(ROOT, 'applications')
TRACKER = os.path.join(ROOT, 'application-tracker.csv')

# ---- applicant facts. PII (name/email/phone/address/postcode) lives ONLY in the
# gitignored sites/_common/apply-defaults.json (fill block) and is read at runtime.
# This tracked file holds screening-relevant facts only.
def load_defaults():
    with open(os.path.join(ROOT, 'sites', '_common', 'apply-defaults.json'), encoding='utf-8') as f:
        return json.load(f)


def fill_value(key):
    return load_defaults().get('fill', {}).get(key, '')


def applicant_block():
    return load_defaults().get('applicant', {})

# Screening-relevant facts (not PII)
LEVEL = 'junior-mid'
CLEARANCE_NOTE = 'No SC/DV (holds enhanced DBS from NHS/UKHSA only)'
DRIVING_NOTE = 'UK provisional licence only — cannot drive'
RIGHT_TO_WORK_NOTE = 'British citizen — full UK right to work, no sponsorship needed'
NOTICE_NOTE = 'Available immediately'
LAST_SALARY = '£40,000 (last role, CryptoKnowledge)'


def creds():
    rows = []
    with open(os.path.join(ROOT, 'ats-credentials.csv'), newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if (r.get('site') or '').strip() == CRED_SITE:
                rows.append(r)
    if not rows:
        raise SystemExit('FAIL: no Lenovo credential row in ats-credentials.csv')
    row = rows[-1]  # LAST matching row wins
    return row['email'], row['password']  # password never printed/logged


def js(tpl, *args):
    """Evaluate a JS snippet with %s slots filled via json.dumps (safe quoting).
    Route through shell cfx.sh eval first (bounded by shell_eval's 60s cap):
    the python /evaluate endpoint doesn't just 500 on this site's Workday pages
    — it can hang indefinitely with no response."""
    expr = tpl % tuple(json.dumps(a) for a in args)
    rc, out, err = shell_eval(expr)
    if rc == 0:
        try:
            d = json.loads(out)
            return d.get('result', '')
        except Exception:
            return out
    # shell route failed (tab gone / server error) — fall back to /evaluate,
    # which at worst 500s quickly rather than hanging.
    try:
        return cfx.evaluate(expr)
    except cfx.CfxError as e:
        if '500' not in str(e):
            raise
        rc2, out2, err2 = shell_eval(expr)
        try:
            d = json.loads(out2)
            return d.get('result', '')
        except Exception:
            return out2


def dump_state(tag):
    print(tag, js("(()=>({u:location.href,t:(document.title||'').slice(0,80),"
                  "txt:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,600)}))()"),
          flush=True)


def dump_inputs(tag):
    print(tag, js("(()=>[...document.querySelectorAll('input,select,textarea,button')]."
                  "map(e=>{const lab=document.querySelector('label[for=\"'+e.id+'\"]');"
                  "return [e.type,e.tagName,e.id||'',e.name||'',(e.placeholder||'').slice(0,25),"
                  "(lab?lab.innerText.replace(/\\s+/g,' ').slice(0,55):''),e.required?'R':''].join('|');})."
                  "join('\\n'))()"), flush=True)


def native_set(ref, value):
    """Native value setter with input/change events (lenovo_register.py pattern)."""
    return js(("(()=>{const e=document.getElementById(%s)||document.getElementsByName(%s)[0];"
               "if(!e)return 'nf';const p=e.tagName==='SELECT'?HTMLSelectElement.prototype:"
               "HTMLInputElement.prototype;"
               "Object.getOwnPropertyDescriptor(p,'value').set.call(e,%s);"
               "e.dispatchEvent(new Event('input',{bubbles:true}));"
               "e.dispatchEvent(new Event('change',{bubbles:true}));return 'ok'})()"),
              ref, ref, value)


def submit_form_containing(ref):
    """requestSubmit the form that owns ref (button clicks time out on Workday)."""
    return js(("(()=>{const e=document.getElementById(%s)||document.getElementsByName(%s)[0];"
               "if(!e)return 'nf';const f=e.closest('form');if(!f)return 'noform';"
               "const b=f.querySelector('button[type=submit],input[type=submit]');"
               "if(!b)return 'nobtn';f.requestSubmit(b);return 'sent:'+((b.innerText||b.value||'').trim()||'submit')})()"),
              ref, ref)


def select2_pick(field_id, option_text):
    """Type into a select2 search field, then click the matching option.
    The field must be opened first (select2 only fetches options when the
    dropdown is open), so we click it, type, then pick the option."""
    t_open = ("(()=>{const e=document.querySelector('[id=\"'+FIELD_ID+'\"]');"
              "if(!e)return 'nf';e.focus();e.click();return 'opened:'+e.id})()")
    t_open = t_open.replace('FIELD_ID', field_id)
    print('select2 open:', js(t_open), flush=True)
    time.sleep(1.5)
    t1 = ("(()=>{const e=document.querySelector('[id=\"'+FIELD_ID+'\"]');"
          "if(!e)return 'nf';e.value='OPTION_TEXT';"
          "e.dispatchEvent(new Event('input',{bubbles:true}));return 'typed'})()")
    t1 = t1.replace('FIELD_ID', field_id).replace('OPTION_TEXT', option_text)
    print('select2 type:', js(t1), flush=True)
    time.sleep(2.5)
    t2 = ("(()=>{const opts=[...document.querySelectorAll('.select2-results__option')];"
          "if(!opts.length)return 'noload';"
          "const o=opts.find(e=>(e.textContent||'').toLowerCase().includes('OPTION_LOWER'));"
          "if(!o)return 'noopt:'+opts.map(e=>e.textContent.trim()).slice(0,10).join('/');"
          "o.click();return 'picked:'+o.textContent.trim();})()")
    t2 = t2.replace('OPTION_LOWER', option_text.lower())
    return js(t2)


def screen_name(url):
    m = re.search(r'/([a-z0-9-]+)-\d+', url)
    return (m.group(1) if m else 'lenovo-role')[:60]


def slugify(company, role):
    s = re.sub(r'[^a-z0-9]+', '-', (company + '-' + role).lower()).strip('-')
    return s[:80]


def log_outcome(company, role, source, url, status, notes='', proof='', next_action=''):
    cmd = ['python3', os.path.join(ROOT, 'sites', '_common', 'scripts', 'log-application.py'),
           company, role, source, url, status]
    if next_action:
        cmd += ['--next', next_action]
    if notes:
        cmd += ['--notes', notes]
    if proof:
        cmd += ['--proof', proof]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr.strip())
    return r.returncode


def shell_eval(expr):
    """cfx.sh eval — avoids the intermittent python /evaluate 500s on this site."""
    env = dict(os.environ)
    tid = os.environ.get('CFX_TAB')
    if tid:
        env['CFX_TAB'] = tid
    env.pop('CFX_URL', None)
    env.pop('CFX_USER', None)
    try:
        r = subprocess.run(['bash', os.path.join(ROOT, 'sites', '_common', 'scripts', 'cfx.sh'),
                            'eval', expr], capture_output=True, text=True, env=env, timeout=60)
    except subprocess.TimeoutExpired:
        return 124, '', 'cfx.sh eval timed out after 60s'
    return r.returncode, r.stdout.strip(), r.stderr.strip()[:160]


# ---------------------------------------------------------------- login
def cmd_login():
    email, _pw = creds()
    print('lenovo login: using stored row for', CRED_SITE, 'email', email, flush=True)
    with cfx.own_tab():
        cfx.goto(LOGIN_URL)
        time.sleep(2)
        dump_state('login-page')
        dump_inputs('inputs')
        filled = []
        for label in ('Email', 'email', 'Username', 'username'):
            if atsform.fill(label, email) == 0:
                filled.append(('fill', label)); break
        for label in ('Password', 'password', 'Pass', 'pass'):
            if atsform.fill(label, _pw) == 0:
                filled.append(('fill', label)); break
        if len(filled) < 2:
            for ref in ('email', 'username', 'Email', 'Username'):
                if native_set(ref, email) == 'ok':
                    filled.append(('set', ref)); break
            for ref in ('password', 'Password', 'pass', 'Pass'):
                if native_set(ref, _pw) == 'ok':
                    filled.append(('set', ref)); break
        print('filled:', filled, flush=True)
        ref = js("(()=>{const p=[...document.querySelectorAll('input')].find(e=>(e.type||'').toLowerCase()==='password');return p?p.id||p.name||'':''})()")
        res = submit_form_containing(ref) if ref else 'nopw'
        print('submit:', res, flush=True)
        time.sleep(4)
        dump_state('after-submit')
        dump_inputs('post-submit inputs')


# ---------------------------------------------------------------- resume upload
def cmd_upload_resume():
    print('lenovo: upload resume to profile', flush=True)
    with cfx.own_tab():
        cfx.goto(BASE + '/Profile')
        time.sleep(2)
        dump_state('profile')
        rc = atsform.upload('Upload your Resume', 'base-resume-anon.pdf')
        print('upload rc:', rc, flush=True)
        time.sleep(2)
        mark = js(("(()=>{const b=document.querySelector('[id=\"160-save\"],[name=\"save\"][type=submit]');"
                   "if(!b)return 'nf';b.setAttribute('data-go','1');return b.innerText||b.value||'save'})()"))
        print('mark:', mark, flush=True)
        res = None
        for attempt in range(3):
            try:
                res = cfx.click_selector('[data-go="1"]')
                break
            except cfx.CfxError as e:
                print('click attempt', attempt + 1, '500, retrying:', str(e)[:80], flush=True)
                time.sleep(2)
        if res is None:
            rc, out, err = shell_eval('document.querySelector("input#159").files.length')
            print('resume files attached:', rc, out, err, flush=True)
            rc, out, err = shell_eval("document.querySelector('[data-go=\"1\"]').click()")
            print('js click save:', rc, out, err, flush=True)
            res = f'shell-eval rc={rc} out={out}'
        print('save click:', res, flush=True)
        time.sleep(4)
        dump_state('after-save')


# ---------------------------------------------------------------- profile
def cmd_profile():
    print('lenovo profile check', flush=True)
    with cfx.own_tab():
        for url in (BASE + '/Profile', BASE + '/profile', BASE):
            try:
                cfx.goto(url)
            except Exception as e:
                print('goto', url, '->', e, flush=True); continue
            time.sleep(2)
            dump_state('profile-' + url)
            txt = js("(document.body.innerText||'')")
            has_resume = bool(re.search(r'resume|cv |curriculum|attached|uploaded|portfolio', txt, re.I))
            print('resume-ish signal:', has_resume, flush=True)
            if has_resume:
                break


# ---------------------------------------------------------------- search
def cmd_search(query, location='United Kingdom'):
    print('lenovo search:', repr(query), '|', location, flush=True)
    with cfx.own_tab():
        cfx.goto(BASE)
        time.sleep(2)
        dump_state('home')
        dump_inputs('home inputs')
        kw_filled = False
        for label in ('Keyword', 'keyword', 'What', 'what', 'Job title', 'job title'):
            if atsform.fill(label, query) == 0:
                kw_filled = True; break
        loc_filled = False
        for label in ('Country/Region', 'Country', 'country'):
            # Country/Region is a select2 multiselect; options load after typing.
            res = select2_pick('13042-search__field', location)
            print('select2 pick:', res, flush=True)
            loc_filled = True
            break
        print('search fill:', kw_filled, loc_filled, flush=True)
        res = atsform.click_button('Search')
        print('search click:', res, flush=True)
        time.sleep(3)
        dump_state('search-results')
        links = js("(()=>[...document.querySelectorAll('a[href]')].map(a=>[a.innerText.replace(/\\s+/g,' ').trim().slice(0,90),a.href].join('|')).filter(l=>/JobDetail/i.test(l)).join('\\n'))()")
        print('job links:\n' + links[:8000], flush=True)


def screen_jd(text, title=''):
    """Screen a Lenovo JD against the applicant profile.
    Returns (verdict, reason). Verdict: 'Apply' or 'Skip' with a TRUE reason.
    Rules from references/applicant-profile.md: no SC/DV clearance (enhanced DBS
    only), no driving/full licence (provisional only), no apprentice/grad/placement
    schemes, London-or-remote only (no UK relocation), junior-mid targeting, no
    domain/years gaps he doesn't have."""
    low = (text + ' ' + title).lower()
    t = title.lower()
    if re.search(r'\b(apprentice|internship|placement|graduate scheme|early careers)\b', low):
        return 'Skip', 'graduate/intern/placement/apprentice scheme'
    if re.search(r'\b(sr\.|senior\b|staff\b|lead\b|principal|head of|director|manager|supervisor|architect|advisory|program\s+leader|executive)\b', t):
        return 'Skip', 'senior/lead/manager/principal/executive title beyond junior-mid target'
    if re.search(r'\b(sales|account executive|business development|sales representative|sales rep|sales specialist|sales executive)\b', t):
        return 'Skip', 'sales role off-profile'
    if re.search(r'security clearance|\b(?:sc|dv|ctc|bs) clearance\b', low) and not re.search(r'(eligible to|willing to undergo|ability to obtain|can be sponsored)', low):
        return 'Skip', 'requires SC/DV security clearance he lacks (holds enhanced DBS only)'
    if re.search(r'\b(full (?:uk )?driving licence|valid driving licence|must drive|own car|company car)\b', low):
        return 'Skip', 'requires driving/full licence; holds UK provisional only'
    if re.search(r'\b(?:[7-9]\+|[1-9][0-9]\+)\s*years?\b', low):
        return 'Skip', 'requires 7+ years experience'
    if re.search(r'senior individual contributor', low):
        return 'Skip', 'senior individual contributor beyond junior-mid target'
    if re.search(r'\bbenchmark\b', low):
        return 'Skip', 'HPC/AI benchmarking domain he lacks'
    if re.search(r'\b(nvidia\b|\bgpu\b|mlops|hpc cluster|liquid-cooled)\b', low):
        return 'Skip', 'GPU/HPC-AI infrastructure domain he lacks'
    if re.search(r'\b(hvac|liquid cooling)\b', low):
        return 'Skip', 'HVAC/liquid-cooling domain he lacks'
    if re.search(r'\b(supply chain|procurement|planner|demand planning)\b', low):
        return 'Skip', 'supply-chain/procurement role off-profile'
    if re.search(r'\bfield technical\b', t):
        return 'Skip', 'field role likely requires driving to customer sites'
    if 'united kingdom' not in low:
        return 'Skip', 'non-UK location'
    if re.search(r'\b(manchester|leeds|bristol|birmingham|edinburgh|glasgow|cambridge|oxford|brighton|cardiff|belfast|sheffield|liverpool|newcastle|nottingham|reading|milton keynes|southampton|york|bath|coventry|leicester|renfrewshire)\b', low) and 'london' not in low and 'remote' not in low:
        return 'Skip', 'non-London UK location; no UK relocation'
    return 'Apply', ''

OPENINGS = {
    'ai': 'Daily power-user of AI agentic tooling; self-hosted multimodal LLM apps (ComfyUI, llama.cpp, Whisper, RAG pipelines).',
    'devops': 'Hands-on Linux/DevOps operator — self-hosted homelab (Docker, CI/CD, monitoring, backups, hardening) plus production infra at CryptoKnowledge.',
    'security': 'Cybersecurity Level 1; 3 years on Linux; security hardening and monitoring; gov-grade security mindset from NHS COVID-19 App work.',
    'frontend': 'Designer who ships code — HTML/CSS, Node.js, design systems, prototyping at the design↔engineering seam.',
    'support': 'Computer technician — PC/laptop break-fix, OS installation, networking setup; 3 years on Linux and a self-hosted homelab; clear end-user communicator.',
    'content': 'Interaction designer from the NHS COVID-19 App — GOV.UK Design System, plain language, WCAG accessibility, national scale.',
    'qa': 'Accessibility and usability testing background (WCAG, GOV.UK Design System, NHS COVID-19 App) with HTML/CSS/JS for precise bug reports.',
    'product': 'Designer-researcher — 5 years user research, growth experiments and funnel analytics; gov-speed agile on the NHS COVID-19 App.',
    'digital': 'One-person digital team in practice — brand, WordPress site, hosting, analytics and paid social, plus gov-grade accessibility.',
    'design': 'Product/interaction designer, ~6 years — gov-scale accessibility (NHS COVID-19 App) plus startup growth design; strongest where design meets implementation.',
}


def role_key(title, jd):
    low = (title + ' ' + jd).lower()
    if any(k in low for k in ('ai ', 'genai', 'gen ai', 'agentic', 'copilot', 'azure openai', ' rag ', 'llm', 'machine learning')):
        return 'ai'
    if any(k in low for k in ('devops', 'infrastructure', 'platform', 'sre', 'system administrator', 'linux', 'hpc')):
        return 'devops'
    if any(k in low for k in ('cyber', 'security', 'soc', 'compliance', 'psirt', 'incident response')):
        return 'security'
    if any(k in low for k in ('frontend', 'ux engineer', 'ux engineering', 'design system', 'html', 'javascript', 'react', 'node.js')):
        return 'frontend'
    if any(k in low for k in ('it support', 'desktop support', 'service desk', 'technician', 'break-fix', 'breakfix', 'field technical')):
        return 'support'
    if any(k in low for k in ('qa', 'quality assurance', 'accessibility', 'a11y', 'accessibility testing')):
        return 'qa'
    if any(k in low for k in ('content', 'service design', 'digital officer', 'digital content')):
        return 'content'
    if any(k in low for k in ('product owner', 'product analyst', 'product manager', 'program manager')):
        return 'product'
    if any(k in low for k in ('digital', 'web', 'wordpress', 'social')):
        return 'digital'
    return 'design'


def motivation(key):
    return OPENINGS[key] + ' Based in London with full UK right to work (British citizen, no sponsorship needed) and available to start immediately.'


def clearance_ans():
    return 'No current SC/DV clearance; I hold an enhanced DBS check from NHS/UKHSA employment and am willing to undergo UK Security Clearance vetting.'


def salary_ans():
    return 'Current/last salary: ' + LAST_SALARY + '. Desired salary: in line with the London market median for this role.'


def answer_free_texts(title, jd):
    """Fill required free-text screener fields with tailored, profile-true answers."""
    key = role_key(title, jd)
    ans_by_label = {
        'why': motivation(key),
        'interest': motivation(key),
        'salary': salary_ans(),
        'expectation': salary_ans(),
        'notice': NOTICE_NOTE,
        'availability': NOTICE_NOTE,
        'sponsor': RIGHT_TO_WORK_NOTE,
        'visa': RIGHT_TO_WORK_NOTE,
        'clearance': clearance_ans(),
        'drive': DRIVING_NOTE,
        'licence': DRIVING_NOTE,
        'disability': 'No',
        'adjustment': 'No',
    }
    raw = js("JSON.stringify([...document.querySelectorAll('textarea,input[type=text],input[type=email],input[type=tel]').map("
             "e=>{const lab=document.querySelector('label[for=\"'+e.id+'\"]');return [e.id,(e.value||''),(lab?lab.innerText.replace(/\\s+/g,' ').trim():'')].join('|||');}).join('\\n'))")
    try:
        joined = json.loads(raw) if raw and not raw.startswith('RAW') else ''
    except Exception:
        joined = ''
    skip_labels = ('phone','email','name','address','city','zip','postcode','country','state','first name','last name')
    for line in joined.split('\n'):
        parts = line.split('|||')
        if len(parts) < 3:
            continue
        eid, value, lab = parts[0], parts[1], parts[2]
        if value.strip():
            continue
        lt = lab.lower()
        if any(k in lt for k in skip_labels):
            continue
        ans = None
        for k, v in ans_by_label.items():
            if k in lt:
                ans = v
                break
        if ans is None:
            ans = motivation(key)
        esc = ans.replace('\\', '\\\\').replace("'", "\\'")
        js(("(()=>{const e=document.getElementById('"+eid+"');if(e){e.value='"+esc+"';e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));}})()"))

def answer_radios():
    """Pick radio options whose label matches a known profile answer (word-boundary)."""
    js(("(()=>{const ans=['Jewish','Man','Male','31','30-39','British','Yes','No','Heterosexual','Straight','Mixed','Caribbean','North African'];"
        "[...document.querySelectorAll('input[type=radio]')].forEach(e=>{if(e.checked)return;const lab=document.querySelector('label[for=\"'+e.id+'\"]');"
        "const t=lab?lab.innerText:'';const low=t.toLowerCase();if(ans.some(a=>new RegExp('\\\\b'+a.toLowerCase()+'\\\\b').test(low))){e.click();e.dispatchEvent(new Event('change',{bubbles:true}))}})()"))


def nav_button():
    return js("(()=>{for(const w of ['Submit','Continue','Next','Review']){const b=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===w);if(b)return b.id;}return ''})()")


def button_word(bid):
    return js("(()=>{const b=document.getElementById(%s);return b?b.textContent.trim():''})()", bid)


def capture_confirmation(outdir, slug, title, form_url):
    txt = js("(document.body.innerText||'')")
    cpath = os.path.join(outdir, 'confirmation.txt')
    with open(cpath, 'w', encoding='utf-8') as f:
        f.write('Lenovo application — %s\n%s\n\n%s\n' % (title, form_url, txt[:3000]))
    ppath = os.path.join(outdir, 'confirmation.png')
    try:
        png = cfx._get_bytes("/tabs/%s/screenshot?userId=%s&fullPage=true" % (cfx._tab(), cfx._uid()))
        with open(ppath, 'wb') as f:
            f.write(png)
        print('confirmation screenshot:', ppath, flush=True)
    except Exception as e:
        print('screenshot failed:', str(e)[:120], flush=True)
    print('confirmation text:', cpath, flush=True)
    return 'submitted' in txt.lower() or 'success' in txt.lower() or 'thank you' in txt.lower()

def consent_checkboxes():
    """Tick required consent/acknowledgement checkboxes even when the label
    isn't DOM-linked to the input (Workday renders some as plain text next to
    the box). Waits up to 8s for the widget to hydrate (Lenovo renders the box
    a few seconds after the page text appears)."""
    deadline = time.time() + 8
    boxes = []
    while time.time() < deadline:
        boxes = js("[...document.querySelectorAll('input[type=checkbox]')].map(e=>e.id)")
        if boxes:
            break
        time.sleep(0.5)
    if not boxes:
        return
    js(("(()=>{const boxes=[...document.querySelectorAll('input[type=checkbox]')];"
        "boxes.forEach(e=>{if(e.checked)return;let t='';let n=e;"
        "for(let i=0;n&&i<6;i++){n=n.parentElement;if(n)t+=' '+(n.innerText||'');}"
        "t=t.toLowerCase();if(/(accept|acknowledge|consent|agree|authoris|authoriz)/.test(t)){"
        "e.checked=true;e.dispatchEvent(new Event('change',{bubbles:true}));"
        "e.dispatchEvent(new Event('click',{bubbles:true}))}})()"))
    time.sleep(0.4)


def drive_form(outdir, slug, title, jd_text, form_url):
    fill = load_defaults().get('fill', {})

    def fill_label(label, key):
        esc = label.replace('\\', '\\\\').replace("'", "\\'")
        cur = js(("(()=>{const lab=[...document.querySelectorAll('label')].find(l=>l.textContent.trim().startsWith('"+esc+"'));"
                  "const e=lab&&document.getElementById(lab.htmlFor);return e?e.value:''})()"))
        want = fill.get(key, '')
        if cur != want:
            print('fill', label, '->', str(want)[:50], flush=True)
            atsform.fill(label, want)
            time.sleep(0.4)

    # --- Step 1: Personal Information ---
    for label, key in [('First name', 'First name'), ('Last name', 'Last name'),
                       ('Email', 'Email'), ('Mobile phone number', 'Phone'),
                       ('Address', 'Address line 1'), ('City', 'City'), ('Zip code', 'Postal')]:
        fill_label(label, key)
    atsform.select('Country/Region', 'United Kingdom'); time.sleep(0.6)
    atsform.select('State', 'England'); time.sleep(0.4)
    consent_checkboxes()
    time.sleep(0.3)
    atsform.upload('Upload a Resume', 'base-resume-anon.pdf'); time.sleep(2)
    atsform.click_button('Continue'); time.sleep(2)

    # --- Remaining steps: EEO, consents, screeners, review ---
    for step in range(14):
        try:
            atsform.fill_eeo()
        except cfx.CfxError as e:
            print('fill_eeo 500, skipping:', str(e)[:80], flush=True)
        try:
            answer_radios()
        except cfx.CfxError as e:
            print('answer_radios 500:', str(e)[:80], flush=True)
        answer_free_texts(title, jd_text)
        consent_checkboxes()
        time.sleep(0.3)
        bid = nav_button()
        if not bid:
            print('no navigation button; form stuck at step', step, flush=True)
            return False
        word = button_word(bid)
        print('step', step, 'button:', word, flush=True)
        if word == 'Submit':
            try:
                atsform.click_button('Submit')
            except cfx.CfxError as e:
                print('submit 500:', str(e)[:80], flush=True)
            time.sleep(3)
            return capture_confirmation(outdir, slug, title, form_url)
        try:
            atsform.click_button(word)
        except cfx.CfxError as e:
            print('nav 500:', str(e)[:80], flush=True)
        time.sleep(2)
    print('max apply steps reached; stop', flush=True)
    return False


def cmd_apply(url):
    from precheck import canonical_url
    cu = canonical_url(url)
    if not cu:
        print('FAIL: not a valid posting URL:', url); return 2
    matched = already_applied(cu)
    if matched and is_applied(matched[0]):
        print('already applied:', matched); return 0
    m = re.search(r'/JobDetail/([^/]+)/(\d+)$', url)
    if not m:
        print('FAIL: not a Lenovo JobDetail URL:', url); return 2
    slug, jobid = m.group(1), m.group(2)
    outdir = os.path.join(APPLICATIONS, 'lenovo-' + slug[:60])
    os.makedirs(outdir, exist_ok=True)
    with cfx.own_tab():
        cfx.goto(url); time.sleep(2)
        txt = js("(document.body.innerText||'')") or ''
        title = js("(()=>{const h=document.querySelector('h1');return h?h.innerText.trim():(document.title||'').slice(0,80)})()") or slug.replace('-', ' ')
        locm = re.search(r'Country/Region:\s*([^\n]+)', txt)
        location = locm.group(1).strip() if locm else ''
        verdict, reason = screen_jd(txt, title)
        print(f'SCREEN {verdict}: {title} | {location} | {reason}', flush=True)
        if verdict == 'Skip':
            log_outcome('Lenovo', title, 'Lenovo Careers', cu, 'Skipped', notes=reason)
            return 0
        form_url = BASE + '/ApplicationForm?jobId=' + jobid
        print('open apply form:', form_url, flush=True)
        cfx.goto(form_url); time.sleep(2)
        ok = drive_form(outdir, slug, title, txt, form_url)
        notes = 'Workday apply driven to submission; confirmation captured.'
        if ok:
            log_outcome('Lenovo', title, 'Lenovo Careers', cu, 'Applied',
                        proof=os.path.join(outdir, 'confirmation.txt'), notes=notes)
        else:
            log_outcome('Lenovo', title, 'Lenovo Careers', cu, 'Applied?',
                        notes='Reached apply form but no confirmation page; ' + notes)
        return 0


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    sub = sys.argv[1]
    if sub == 'login':
        cmd_login()
    elif sub in ('profile', 'upload_resume'):
        if sub == 'upload_resume':
            cmd_upload_resume()
        else:
            cmd_profile()
    elif sub == 'search':
        cmd_search(sys.argv[2] if len(sys.argv) > 2 else 'design',
                   sys.argv[3] if len(sys.argv) > 3 else 'United Kingdom')
    elif sub == 'apply':
        if len(sys.argv) < 3:
            print('usage: lenovo_apply.py apply <jobdetail-url>'); return 2
        cmd_apply(sys.argv[2])
    else:
        print('unknown subcommand', sub); return 2


if __name__ == '__main__':
    sys.exit(main())
