#!/usr/bin/env python3
"""summ2.py OUT: with and without the large-region classes (lmode): peak footprint against the plain baseline, virtual bytes, and the time to spend a user half at the five measured native run times"""
import sys, collections, statistics as S
d = collections.defaultdict(dict)
for l in open(sys.argv[1]):
    p = l.split(); tr = p[0][3:]; L = int(p[1][2:]); kv = dict(x.split('=') for x in p[2:]); d[tr][(int(kv['K']), int(kv['mode']), L)] = {k: float(v) for k, v in kv.items()}
trs = sorted(d)
NAT = {'gitlog': 2.56 * 2.5 / 3.0, 'find': 1.26, 'sed': 0.078, 'gawk2': 0.39, 'sort': 0.34}
USER = {'39-bit': 2 ** 38, '48-bit': 2 ** 47, '57-bit': 2 ** 56}
def fmt(sec): return '%.1f min' % (sec / 60) if sec < 7200 else '%.1f days' % (sec / 86400) if sec < 86400 * 400 else '%.1f years' % (sec / 31557600)
for K in (3, 7):
    for (m, L) in ((0, 0), (1, 0), (1, 1)):
        ra = sorted(d[t][(K, m, L)]['peakpages'] / d[t][(0, 0, 0)]['peakpages'] for t in trs)
        va = sorted(d[t][(K, m, L)]['vapages'] * 4096 / d[t][(K, m, L)]['allocs'] for t in trs)
        print('K=%d slab-reinstate=%d large-classes=%d: peak footprint / baseline median %.3f p75 %.3f max %.3f; virtual bytes per alloc median %.0f' % (K, m, L, S.median(ra), ra[int(.75 * len(ra))], ra[-1], S.median(va)))
print()
for K in (7,):
    for (m, L) in ((0, 0), (1, 0), (1, 1)):
        print('K=%d m=%d L=%d' % (K, m, L))
        for t in sorted(NAT):
            x = d[t][(K, m, L)]; g = x['vapages'] * 4096 / 1e9 / NAT[t]
            print('   %-7s VA %8.1f MB  peak/base %.3f  rate %.3f GB/s ->' % (t, x['vapages'] * 4096 / 1e6, x['peakpages'] / d[t][(0, 0, 0)]['peakpages'], g) + ''.join(' %s %s;' % (k, fmt(v / (g * 1e9))) for k, v in USER.items()))
print('\nper trace K=7 m=1 L=1: VA MB, peak/base, large reuses, large retired')
for t in trs:
    x = d[t][(7, 1, 1)]; print('%-7s %9.1f %.3f %6d %6d' % (t, x['vapages'] * 4096 / 1e6, x['peakpages'] / d[t][(0,0,0)]['peakpages'], x['lreuse'], x['lretired']))
