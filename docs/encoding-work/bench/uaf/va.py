#!/usr/bin/env python3
"""va.py OUT: virtual address spent (K=7, mode 1 and mode 0), split into slab pages and large objects, and the time until a 39-, 48- or 57-bit user half is spent, at the native run times of five programs (host, MEASURED earlier: colouring-and-taint-design.md section 4; short bursts)"""
import sys, collections
d = collections.defaultdict(dict)
for l in open(sys.argv[1]):
    p = l.split(); tr = p[0][3:]; kv = dict(x.split('=') for x in p[1:]); d[tr][(int(kv['K']), int(kv['mode']))] = {k: float(v) for k, v in kv.items()}
# native seconds for the recorded part of the trace (the traces are capped at 2.5 M records; the full runs: gitlog 3 M records 2.56 s, find 1.26 s, sed 0.078 s, gawk 0.39 s, sort 0.34 s)
NAT = {'gitlog': 2.56 * 2.5 / 3.0, 'find': 1.26, 'sed': 0.078, 'gawk2': 0.39, 'sort': 0.34}
USER = {'39-bit': 2 ** 38, '48-bit': 2 ** 47, '57-bit': 2 ** 56}
print('trace   | K=7 mode0 MB (slab, large) | K=7 mode1 MB (slab, large) | rate GB/s m0 m1 | days/years to spend the user half (mode 1): 39 bit, 48 bit, 57 bit')
for t in sorted(d):
    r = []
    for m in (0, 1):
        x = d[t][(7, m)]; tot = x['vapages'] * 4096; lg = x['lpages'] * 4096; r.append((tot / 1e6, (tot - lg) / 1e6, lg / 1e6))
    s = '%-7s | %8.1f (%8.1f, %8.1f) | %8.1f (%8.1f, %8.1f) |' % ((t,) + r[0][:1] + r[0][1:] + r[1][:1] + r[1][1:])
    if t in NAT:
        g0 = r[0][0] / 1e3 / NAT[t]; g1 = r[1][0] / 1e3 / NAT[t]; s += ' %6.2f %6.2f |' % (g0, g1)
        for k, v in USER.items():
            sec = v / (g1 * 1e9); s += ' %s %.3g s (%s)' % (k, sec, ('%.1f min' % (sec / 60)) if sec < 3600 * 3 else ('%.1f days' % (sec / 86400)) if sec < 86400 * 400 else '%.1f years' % (sec / 31557600))
    print(s)
