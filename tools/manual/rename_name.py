#!/usr/bin/env python3
"""rename_name.py OLD NEW FILE... : rename the name (the slug of an id) of a section, statement or figure, in its definition and every citation, in the given files
(docs/manual-src/*.md, docs/design/src and the Python generators).  The id, which is the identity, stays.  Refuses a NEW that is not a slug or is in use."""
import re, sys
old, new, files = sys.argv[1], sys.argv[2], sys.argv[3:]
if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', new):
    raise SystemExit('bad name ' + new)
texts = {f: open(f).read() for f in files}
if any(re.search(r':id\d{5}-%s(?![a-z0-9-])' % re.escape(new), t) for t in texts.values()):
    raise SystemExit(new + ' is already in use')
total = 0
for f, t in texts.items():
    u, n = re.subn(r'(\[\[[a-z]+\d?:id\d{5}-)%s(?![a-z0-9-])' % re.escape(old), r'\g<1>' + new, t)
    u, m = re.subn(r"(['(])%s(['),])" % re.escape(old), r'\g<1>' + new + r'\g<2>', u) if f.endswith('.py') else (u, 0)     # R('name') and the home sections
    if n + m:
        total += n + m
        open(f, 'w').write(u)
print('%d occurrences renamed' % total)
