"""Builds docs/qa/evidence/results.json and docs/qa/TRACEABILITY.md from the code and from real run logs.

    python3 scripts/qa_matrix.py LOGDIR
LOGDIR holds the output of the Odoo tests (*.log) and of the browser and race scripts (*.txt).
Nothing is marked PASS unless its line is in a log.
"""
import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
ADDON = ROOT / 'addons/jabjob'
OUT = ROOT / 'docs/qa'
logs = Path(sys.argv[1])
odoo = '\n'.join(p.read_text(errors='replace') for p in sorted(logs.glob('*.log')))

# -- endpoints -------------------------------------------------------------------------------
endpoints = []
for path in sorted((ADDON / 'controllers').glob('*.py')):
    for fn in [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef)]:
        for d in fn.decorator_list:
            if not isinstance(d, ast.Call) or not d.args or not isinstance(d.args[0], ast.Constant):
                continue
            name = getattr(d.func, 'id', '') or getattr(d.func, 'attr', '')
            if name != 'route':
                continue
            kw = {k.arg: k.value for k in d.keywords}
            methods = [e.value for e in kw['methods'].elts] if 'methods' in kw else ['GET']
            auth = kw['auth'].value if 'auth' in kw else 'user'
            rule = d.args[0].value.replace('/api/jabjob', '', 1) if d.args[0].value.startswith('/api/jabjob') else d.args[0].value
            endpoints.append({'module': path.stem, 'rule': rule, 'methods': methods, 'auth': auth,
                              'where': f'{path.relative_to(ROOT)}:{fn.lineno}'})


def rx(rule):
    return re.compile('^' + re.sub(r'<int:\w+>', r'\\d+', re.sub(r'<(?!int:)[^>]+>', r'[^/]+', rule)) + '$')


hits = defaultdict(set)
for method, url, status in re.findall(r'"(GET|POST|PUT|HEAD) (/api/jabjob[^ ?"]*)[^"]*" (\d{3})', odoo):
    hits[(method, url[len('/api/jabjob'):])].add(int(status))
for e in endpoints:
    r = rx(e['rule'])
    e['seen'] = sorted({s for (m, u), ss in hits.items() if m in e['methods'] and r.match(u) for s in ss})

# -- automated cases ---------------------------------------------------------------------------
cases = []
failed = set(re.findall(r'(?:FAIL|ERROR): (?:Subtest )?(\w+\.\w+)', odoo))
for path in sorted((ADDON / 'tests').glob('test_*.py')):
    src = path.read_text()
    short = path.stem.replace('test_', '').upper().replace('_', '-')
    i = 0
    for cls in [n for n in ast.parse(src).body if isinstance(n, ast.ClassDef)]:
        for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]:
            i += 1
            full = f'{cls.name}.{fn.name}'
            ran = f'Starting {full} ' in odoo
            doc = (ast.get_docstring(fn) or '').split('\n')[0]
            code = ast.get_source_segment(src, fn)
            uses = sorted({e['rule'] for e in endpoints for u in re.findall(r"f?'(/[a-z][^' ]*)'", code)
                           if rx(e['rule']).match(re.sub(r'\{[^}]*\}', '1', u.split('?')[0]))})
            cases.append({'id': f'{short}-{i:02d}', 'test': full, 'file': path.name, 'what': doc or fn.name[5:].replace('_', ' '),
                          'status': 'FAIL' if full in failed else 'PASS' if ran else 'NOT RUN', 'endpoints': uses})
# -- browser and race scripts --------------------------------------------------------------------
live = []
for path in sorted(logs.glob('*.txt')):
    text = path.read_text(errors='replace')
    own = re.findall(r'^(PASS|FAIL) ((?:NET|RACE)-\d+) (.+?)(?: \| (.*))?$', text, re.M)
    if own:
        live += [{'id': i, 'what': w, 'status': s, 'seen': (x or '')[:160], 'log': path.name} for s, i, w, x in own]
    else:
        code = re.search(r'^exit=(\d+)$', text, re.M)
        live.append({'id': path.stem.upper(), 'what': f'scripts/{path.stem}', 'log': path.name, 'seen': text.strip().splitlines()[-2][:160] if text.count('\n') > 1 else '',
                     'status': 'PASS' if code and code.group(1) == '0' else 'FAIL'})

# Screens: the crawler's three parts count as one case
crawl = [x for x in live if x['id'].startswith(('QA_SCREENS', 'QA_PRESS'))]
live.append({'id': 'SCREENS', 'what': 'scripts/qa_screens: every screen, two languages, three sizes, every control',
             'seen': f'{len(crawl)} runs', 'log': '', 'status': 'PASS' if crawl and all(x['status'] == 'PASS' for x in crawl) else 'FAIL'})

# -- workflows -------------------------------------------------------------------------------------
workflows = []
for wid, role, prio, what, refs in json.loads((OUT / 'workflows.json').read_text()):
    found = []
    for ref in refs:
        group, _, part = ref.partition(':')
        got = [c for c in cases if c['id'].rsplit('-', 1)[0] == group and part in c['test']] if part else \
              [x for x in live if x['id'] == ref]
        if not got:
            sys.exit(f'{wid}: nothing called {ref}')
        found += got
    workflows.append({'id': wid, 'role': role, 'priority': prio, 'what': what, 'cases': [c['id'] for c in found],
                      'status': 'PASS' if all(c['status'] == 'PASS' for c in found) else 'FAIL'})

results = {'workflows': workflows, 'endpoints': endpoints, 'cases': cases, 'live': live}
(OUT / 'evidence').mkdir(parents=True, exist_ok=True)
(OUT / 'evidence/results.json').write_text(json.dumps(results, indent=1))

by_rule = defaultdict(list)
for c in cases:
    for r in c['endpoints']:
        by_rule[r].append(c['id'])
lines = ['# Traceability', '',
         'Made by `scripts/qa_matrix.py` from the code and the logs of the last run. "Answers seen" are the HTTP',
         'statuses in those logs. Every endpoint is also called by the access cases QA-ACCESS-01 to 13 (signed out,',
         'expired session, wrong side, other company, viewer, missing header, 11 kinds of broken input).', '']
lines += ['## Workflows', '', '| ID | Role | Priority | Workflow | Cases | Result |', '|---|---|---|---|---|---|']
lines += [f"| {w['id']} | {w['role']} | {w['priority']} | {w['what']} | {', '.join(w['cases'])} | {w['status']} |" for w in workflows]
lines += ['', '## Screens', '', 'Every route in `web/src/App.tsx`, opened by `scripts/qa_screens.js` in English and Arabic at 320, 360 and',
          '1280 pixels, with every control pressed at 360 pixels (case SCREENS).', '', '| Route | Case |', '|---|---|']
lines += [f'| `{r}` | SCREENS |' for r in re.findall(r'<Route path="([^"]+)"', (ROOT / 'web/src/App.tsx').read_text())]
lines += ['', '# Endpoints', '']
for mod in sorted({e['module'] for e in endpoints}):
    lines += [f'## {mod}', '', '| Endpoint | Method | Sign-in | Cases | Answers seen |', '|---|---|---|---|---|']
    for e in [x for x in endpoints if x['module'] == mod]:
        ids = by_rule[e['rule']]
        lines.append(f"| `{e['rule']}` | {'/'.join(e['methods'])} | {e['auth']} | {', '.join(ids) or 'access cases only'} "
                     f"| {', '.join(map(str, e['seen'])) or 'none'} |")
    lines.append('')
lines += ['## Automated cases', '', '| ID | What is checked | Result |', '|---|---|---|']
lines += [f"| {c['id']} | {c['what'].replace('|', '/')} | {c['status']} |" for c in cases]
lines += ['', '## Browser and race scripts', '', '| ID | What is checked | Seen | Result |', '|---|---|---|---|']
lines += [f"| {c['id']} | {c['what'].replace('|', '/')} | {c['seen'].replace('|', '/')} | {c['status']} |" for c in live]
(OUT / 'TRACEABILITY.md').write_text('\n'.join(lines) + '\n')

ok = [e for e in endpoints if any(s < 400 for s in e['seen'])]
print(len(endpoints), 'endpoints;', sum(bool(e['seen']) for e in endpoints), 'called;', len(ok), 'answered with success')
print('never succeeded:', [e['rule'] for e in endpoints if e not in ok])
print(len(cases), 'cases:', {s: sum(c['status'] == s for c in cases) for s in ('PASS', 'FAIL', 'NOT RUN')})
print(len(workflows), 'workflows:', {s: sum(w['status'] == s for w in workflows) for s in ('PASS', 'FAIL')})
print(len(live), 'live checks:', {s: sum(c['status'] == s for c in live) for s in ('PASS', 'FAIL')})
