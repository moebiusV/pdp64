"""bookbuild.py -- the numbers and the resolved text of the manual come from buildabook (github.com/moebiusV/buildabook).

The sources declare their sections, statements and figures and cite them in buildabook's own tokens (docs/manual-src/README.md); nothing here numbers or
resolves anything.  A directory under tmp/ is staged with book/outline.txt, a filemap made from book/sources.txt and the files given, and buildabook is run
in it.  buildabook is found on PATH, or in $BUILDABOOK, or at ../buildabook/buildabook (a sibling of this repository)."""
import csv, os, re, shutil, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STAGE = os.path.join(ROOT, 'tmp', 'manual-build')


class BookError(Exception):
    pass


def program():
    for p in (os.environ.get('BUILDABOOK'), shutil.which('buildabook'), os.path.join(os.path.dirname(ROOT), 'buildabook', 'buildabook')):
        if p and os.access(p, os.X_OK):
            return p
    raise BookError('buildabook not found (put it on PATH or set BUILDABOOK)')


def sources():
    """book/sources.txt: {file name: uuid}, in the order of the book"""
    out = {}
    for line in open(os.path.join(ROOT, 'book', 'sources.txt')):
        line = line.strip()
        if line and not line.startswith('#'):
            tok, path = line.split(None, 1)
            out[os.path.basename(path)] = tok.split(':', 1)[1]
    return out


def _run(files, args, unlisted=()):
    """stage `files` (name -> text) and run buildabook there; `unlisted` names get a u: row of their own.  Returns the directory."""
    shutil.rmtree(STAGE, ignore_errors=True)
    os.makedirs(os.path.join(STAGE, 'chapters'))
    outline = open(os.path.join(ROOT, 'book', 'outline.txt')).read()
    filemap = ['%s:%s' % (u, fn) for fn, u in sources().items()]
    for i, name in enumerate(unlisted):
        outline += 'u:id09%03d\n' % (i + 1)
        filemap.append('id09%03d:%s' % (i + 1, name))
    open(os.path.join(STAGE, 'outline.txt'), 'w').write(outline)
    open(os.path.join(STAGE, 'filemap.txt'), 'w').write('\n'.join(filemap) + '\n')
    for name, text in files.items():
        open(os.path.join(STAGE, 'chapters', name), 'w').write(text)
    r = subprocess.run([program()] + args, cwd=STAGE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if r.returncode:
        raise BookError(r.stdout.strip())
    return STAGE


class Numbers:
    """number_map.csv of the book: the number of every entry by its id, and the id of every name (the slug of its id)"""

    def __init__(self, files):
        d = _run(files, ['number-map'])
        self.by_id, self.ids, self.kind = {}, {}, {}
        for row in csv.DictReader(open(os.path.join(d, 'number_map.csv'))):
            u = row['uuid']
            self.by_id[u] = row['rendered']
            self.kind[u] = row['kind']
            if row.get('slug'):
                self.ids[row['slug']] = u
        self.declared = len(self.ids)

    def number(self, uuid):
        """the number alone: "6.2.5", and "6" or "C" for a chapter or an appendix"""
        return self.by_id[uuid].split()[-1]

    def text(self, s):
        """s with every citation replaced by its number: for text that is not Markdown (the figures) or is wanted before the Markdown is made"""
        return re.sub(r'\[\[(?:ref|chap|sec\d?):(id\d{5})(?:-[a-z0-9-]*)?(?:\|n)?\]\]', lambda m: self.number(m.group(1)), s)


def markdown(files, unlisted=()):
    """the plain Markdown buildabook writes for `files`: {name: text}"""
    d = _run(files, ['markdown', '--force'], unlisted)
    out = {name: open(os.path.join(d, 'rendered-md', name)).read() for name in files}
    shutil.rmtree(d)
    return out
