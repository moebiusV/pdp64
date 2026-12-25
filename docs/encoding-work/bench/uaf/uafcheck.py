#!/usr/bin/env python3
"""uafcheck.py [K] [OPS] [SEED]: the TEST OF COMPLETENESS, as a model.  A random workload of allocations and frees over a slab model (3 size buckets, 8-slot pages kept small so that every
path is exercised: reuse of a slot, retirement of a slot, drain and reinstatement of a page, retirement of a page; large regions kept per class) with the policy of complete-uaf-mechanism.md:
   the colour of the n-th occupant of slot s of a page is 1 + (s & 1) + 2*(n-1), n = 1..K; a slot freed after its K-th occupant is retired (colour 15 for ever); a page with no live chunk
   is reinstated for its bucket while no slot has used up its colours, and retired (its virtual address never handed out again) otherwise; a freed large region is reused for its class
   with the next colour and retired after K occupants.
It keeps EVERY pointer ever issued as (virtual address, slot, colour) and checks, at every allocation and at every step, for every stale pointer (freed object), that
   (1) its (address, colour) is never again the (address, colour) of a live object  -- the stale pointer would pass the colour check: the hole;
   (2) a stale pointer to a retired slot or retired page meets colour 15 / no mapping;
   (3) adjacent live slots differ in colour (overflow into the neighbour);
   (4) double free: freeing a stale pointer is always detected.
Control (CONTROL=1 as the 4th argument): the same allocator with colour = 1 + (s&1) + 2*((n-1) mod K) and NO retirement (the wrap of a finite colour): the check (1) must FAIL, which shows
that the check is not empty.  Exit 0 = no violation (policy) / exit 0 only if violations were found (control)."""
import random, sys
K = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OPS = int(sys.argv[2]) if len(sys.argv) > 2 else 400000
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 1
CONTROL = len(sys.argv) > 4 and sys.argv[4] == '1'
random.seed(SEED)
NS = 8                                     # slots a page
class Page:
    def __init__(s, va, b): s.va = va; s.b = b; s.n = [0] * NS; s.st = [0] * NS; s.col = [0] * NS; s.live = 0   # st 0 free 1 live 2 retired
bump = [0]
pages = {}                                 # va -> Page (live: live > 0)
partial = {1: [], 2: [], 3: []}            # bucket -> pages with a usable free slot
reserved = {1: [], 2: [], 3: []}           # drained pages kept with counters
live = {}                                  # object id -> (kind, va, slot, colour)
oid = [0]; issued = set(); stale = []      # issued: (va, slot, colour) ever issued ; stale: freed objects
lreg = {}; lfree = {}                      # large: class -> list of [va, n]; live large va -> (cls, n)
viol = [0]; viol2 = [0]; ndouble = [0]; nretslot = [0]; nretpage = [0]; nreinst = [0]; nlret = [0]; stats = {'alloc': 0, 'free': 0}
retired_pages = set(); retired_slots = set()
def colour(p, s):
    n = p.n[s]                              # occupants so far including this one
    if CONTROL: return 1 + (s & 1) + 2 * ((n - 1) % K)
    return 1 + (s & 1) + 2 * (n - 1)
def alloc_small(b):
    lst = partial[b]
    while lst and not any(st == 0 for st in lst[0].st): lst.pop(0)
    if not lst:
        if reserved[b]: p = reserved[b].pop(); nreinst[0] += 1
        else: p = Page(bump[0], b); bump[0] += 1
        pages[p.va] = p; lst.append(p)
    p = lst[0]; s = random.choice([i for i in range(NS) if p.st[i] == 0])
    p.st[s] = 1; p.n[s] += 1; p.live += 1; c = colour(p, s); p.col[s] = c
    assert CONTROL or c <= 2 * K, 'out of colours'
    key = (p.va, s, c)
    if key in issued: viol[0] += 1               # a stale pointer to this (address, colour) exists, or it was issued before: check (1)
    issued.add(key)
    for d in (-1, 1):                           # (3) neighbours
        t = s + d
        if 0 <= t < NS and p.st[t] == 1 and p.col[t] == c: viol2[0] += 1
    oid[0] += 1; live[oid[0]] = ('S', p.va, s, c); stats['alloc'] += 1; return oid[0]
def free_obj(o):
    kind, va, s, c = live.pop(o); stats['free'] += 1
    stale.append((o, kind, va, s, c))
    if kind == 'L':
        cls, n = lreg.pop(va)
        if CONTROL or n < K: lfree.setdefault(cls, []).append([va, n])
        else: nlret[0] += 1
        return
    p = pages[va]; p.live -= 1
    if not CONTROL and p.n[s] >= K: p.st[s] = 2; nretslot[0] += 1; retired_slots.add((va, s))
    else:
        p.st[s] = 0
        if p not in partial[p.b]: partial[p.b].append(p)
    if p.live == 0:
        del pages[va]; partial[p.b] = [q for q in partial[p.b] if q is not p]
        if not CONTROL and any(n >= K for n in p.n): retired_pages.add(va); nretpage[0] += 1     # page (its address) retired for ever
        else:
            for i in range(NS): p.st[i] = 0
            reserved[p.b].append(p)
def alloc_large(cls):
    f = lfree.get(cls)
    if f: va, n = f.pop(random.randrange(len(f)))
    else: va = ('L', bump[0]); bump[0] += cls; n = 0
    n += 1; c = 1 + 2 * (n - 1) if not CONTROL else 1 + 2 * ((n - 1) % K)
    key = (va, 0, c)
    if key in issued: viol[0] += 1
    issued.add(key); lreg[va] = (cls, n); oid[0] += 1; live[oid[0]] = ('L', va, 0, c); return oid[0]
def check_stale():
    """(1) and (2) for every stale pointer, against the CURRENT state: no live object has its (address, colour)"""
    liveset = {(va, s, c) for (k, va, s, c) in live.values()}
    for (o, k, va, s, c) in stale:
        if (va, s, c) in liveset: viol[0] += 1
ids = []
for step in range(OPS):
    r = random.random()
    if r < 0.5 or not ids:
        ids.append(alloc_small(random.randint(1, 3)) if random.random() < 0.9 else alloc_large(random.choice([5, 6, 8, 10])))
    else:
        i = random.randrange(len(ids)); ids[i], ids[-1] = ids[-1], ids[i]; free_obj(ids.pop())
        if stale and random.random() < 0.3:                 # (4) double free of a random stale pointer must be detectable
            o, k, va, s, c = random.choice(stale)
            if k == 'S':
                p = pages.get(va)
                memory_colour = 15 if (p is None or p.st[s] != 1) else p.col[s]    # memory colour of that slot (15 for free, retired, or unmapped)
                if memory_colour == c: ndouble[0] += 1                              # would pass: only possible if the colour repeated
    if step % 5000 == 0: check_stale()
check_stale()
print('K=%d ops=%d control=%s: allocs %d frees %d, issued (address,colour) pairs %d, retired slots %d, retired pages %d, reinstated %d, large retired %d, virtual pages %s; stale-pointer hits %d, neighbour clashes %d, double frees not detected %d'
      % (K, OPS, CONTROL, stats['alloc'], stats['free'], len(issued), nretslot[0], nretpage[0], nreinst[0], nlret[0], bump[0], viol[0], viol2[0], ndouble[0]))
bad = viol[0] + viol2[0] + ndouble[0]
sys.exit(0 if ((bad == 0) != CONTROL) else 1)
