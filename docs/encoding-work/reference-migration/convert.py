#!/usr/bin/env python3
"""convert.py ROOT: move the manual from its own {{...}} references to buildabook's (run once, 2026-12-24).

    ## {{#name}} T        ->  ## [[sec:idNNNNN-name]] T           ### likewise
    **{{#name}}** text    ->  **[[sec2:idNNNNN-name]]** text
    ![{{#name}}alt](f)    ->  ![[[fig:idNNNNN-name|hide]]alt](f)
    {{r:name}}            ->  [[ref:idNNNNN-name]]                [{{r:n}}]({{u:n}}) the same
    {{c:id01006|n}}       ->  [[chap:id01006|n]]
    {{n}}. item           ->  1. item, 2. item ...

The ids run from id10001 in the order of the book.  The slug of an id is the old name."""
import glob, os, re, sys

ROOT = os.path.abspath(sys.argv[1])
NAME = r'[a-z0-9][a-z0-9-]*'
SKIP = ('bookrefs.py', 'tokenize_numbers.py', 'rename_name.py')
order = [os.path.basename(l.split()[1]) for l in open(os.path.join(ROOT, 'book', 'sources.txt')) if l.strip() and not l.startswith('#')]
md = [f for f in glob.glob(os.path.join(ROOT, 'docs/manual-src/*.md')) if not f.endswith('README.md')]
md.sort(key=lambda f: (order.index(os.path.basename(f)) if os.path.basename(f) in order else len(order), f))
md += sorted(glob.glob(os.path.join(ROOT, 'docs/design/src/**/*.md'), recursive=True))
annex = sorted(glob.glob(os.path.join(ROOT, 'docs/annex/src/*.md')))     # its entries are not numbered: their tokens write nothing
md += annex
py = [os.path.join(ROOT, 'tools/mkmanual.py')] + sorted(f for f in glob.glob(os.path.join(ROOT, 'tools/manual/*.py')) if os.path.basename(f) not in SKIP)

DEF = re.compile(r'(?m)^(## |### |\*\*|!\[)\{\{#(%s)\}\}' % NAME)
ids = {}
# names already given an id (a second run, over sources added since) keep it
for f in md:
    for m in re.finditer(r'\[\[(?:sec\d?|fig):(id(\d{5})-(%s))[\]|]' % NAME, open(f).read()):
        ids.setdefault(m.group(3), m.group(1))
top = max([10000] + [int(v[2:7]) for v in ids.values()])
for f in md:
    for m in DEF.finditer(open(f).read()):
        assert m.group(2) not in ids, m.group(2)
        top += 1
        ids[m.group(2)] = 'id%05d-%s' % (top, m.group(2))


def defined(m):
    lead, i = m.group(1), ids[m.group(2)]
    kind = {'## ': 'sec', '### ': 'sec', '**': 'sec2', '![': 'fig'}[lead]
    return '%s[[%s:%s%s]]' % (lead, kind, i, '|hide' if kind == 'fig' else '')


def convert(text):
    text = DEF.sub(defined, text)
    text = re.sub(r'\[\{\{r:(%s)\}\}\]\(\{\{u:\1\}\}\)' % NAME, lambda m: '[[ref:%s]]' % ids[m.group(1)], text)
    text = re.sub(r'\{\{r:(%s)\}\}' % NAME, lambda m: '[[ref:%s]]' % ids[m.group(1)], text)
    text = re.sub(r'\{\{c:(id\d{5})(?:\|n)?\}\}', r'[[chap:\1|n]]', text)
    out, k = [], 0
    for line in text.split('\n'):
        if line.startswith('{{n}}. '):
            k += 1
            line = '%d. %s' % (k, line[len('{{n}}. '):])
        else:
            k = 0
        out.append(line)
    return '\n'.join(out)


unknown = sorted({(os.path.relpath(f, ROOT), n) for f in md + py for n in re.findall(r'\{\{(?:r|u):(%s)\}\}' % NAME, open(f).read()) if n not in ids})
for f, n in unknown:
    print('%s: cites %s, which nothing declares' % (f, n))
if unknown:
    raise SystemExit(1)
for f in md + py:
    old = open(f).read()
    new = convert(old)
    if f in annex:
        new = re.sub(r'(?m)^(## \[\[sec:id\d{5}-annex-[a-z0-9-]+)\]\]', r'\1|hide]]', new)
    left = re.findall(r'\{\{(?:#|r:|u:|c:|n\}).{0,30}', new)
    if left:
        print('%s: left as it was: %s' % (os.path.relpath(f, ROOT), left[:5]))
    if new != old:
        open(f + '.new', 'w').write(new)
        os.replace(f + '.new', f)
# the template of an annex entry holds placeholders, not names
t = os.path.join(ROOT, 'docs/annex/00-template.md')
if os.path.exists(t):
    s = open(t).read()
    s = s.replace('# {{#annex-template}} ', '# ').replace('## {{#annex-NAME}} ', '## [[sec:idNNNNN-annex-NAME]] ')
    s = s.replace('{{r:name-of-the-statement}}', '[[ref:idNNNNN-name-of-the-statement]]')
    open(t + '.new', 'w').write(s)
    os.replace(t + '.new', t)
print('%d names have ids' % len(ids))
