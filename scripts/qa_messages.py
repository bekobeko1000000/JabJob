"""Every message the server can show people has an Arabic version in web/src/serverMessages.ts.
    python3 scripts/qa_messages.py
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
TABLE = (ROOT / 'web/src/serverMessages.ts').read_text().replace("\\'", "'")
PATTERNS = [re.compile(p) for p in re.findall(r'^  \[/(.+)/, ', TABLE, re.M)]
# Only a broken or hand-made request gets these, or JabJob's own staff in the back office
NOT_SHOWN = re.compile(
    r'JSON body|must be|Expected a list|header|Unknown (signal|event|request)|Signal too|Bad audio|push token'
    r'|object storage|which video or job|one video, job or chat|Consent records|Already sent|Swipe right or left')

messages = {}
for path in (ROOT / 'addons/jabjob').rglob('*.py'):
    if {'tests', 'migrations'} & set(path.parts):
        continue
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Call) and getattr(n.func, 'id', '') in ('UserError', 'ApiError', 'ValidationError', 'PlanLimit') \
                and n.args:
            a = n.args[0]
            parts = a.values if isinstance(a, ast.JoinedStr) else [a]
            if all(isinstance(p, (ast.Constant, ast.FormattedValue)) for p in parts):
                text = ''.join(str(p.value) if isinstance(p, ast.Constant) else '7' for p in parts)
                messages.setdefault(text, path.name)
missing = [(f, m) for m, f in messages.items()
           if f"'{m}'" not in TABLE and not any(p.match(m) for p in PATTERNS) and not NOT_SHOWN.search(m)]
print(f'{len(messages)} messages, {len(missing)} without Arabic')
for f, m in missing:
    print(f'  {f}: {m}')
sys.exit(1 if missing else 0)
