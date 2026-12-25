#!/usr/bin/env python3
"""summ.py OUT: tables from run.sh's output: memory held by retirement (peak pages against K=0), share of slots retired, virtual pages spent per allocation, unmaps per allocation"""
import sys, re, statistics as S, collections
d = collections.defaultdict(dict)
for l in open(sys.argv[1]):
    p = l.split(); tr = p[0][3:]; kv = dict(x.split('=') for x in p[1:])
    d[tr][(int(kv['K']), int(kv['mode']))] = {k: float(v) for k, v in kv.items()}
trs = sorted(d)
def med(x): x = sorted(x); return S.median(x)
def row(k, m):
    ratio = [d[t][(k, m)]['peakpages'] / d[t][(0, 0)]['peakpages'] for t in trs]
    ret = [d[t][(k, m)]['end_ret_slots'] / max(1, d[t][(k, m)]['end_slots']) * 100 for t in trs]
    va = [d[t][(k, m)]['vapages'] * 4096 / d[t][(k, m)]['allocs'] for t in trs]
    um = [d[t][(k, m)]['unmaps'] / d[t][(k, m)]['allocs'] for t in trs]
    return ratio, ret, va, um
print('K mode | peak footprint against K=0: median p75 max | share of slots retired at end (%): median max | virtual bytes per alloc: median max | unmaps per 1000 allocs: median max')
for m in (0, 1):
    for k in (1, 2, 3, 4, 7, 12):
        ra, re_, va, um = row(k, m)
        ra_s = sorted(ra)
        print('K=%2d m%d | %.3f %.3f %.3f | %.2f %.2f | %.0f %.0f | %.1f %.1f' % (k, m, S.median(ra), ra_s[int(len(ra_s) * .75)], max(ra), S.median(re_), max(re_), S.median(va), max(va), 1000 * S.median(um), 1000 * max(um)))
print('\nbaseline K=0 (no retirement): virtual bytes per alloc median %.0f max %.0f; unmaps per 1000 allocs median %.1f max %.1f' % (S.median([d[t][(0,0)]['vapages'] * 4096 / d[t][(0,0)]['allocs'] for t in trs]), max([d[t][(0,0)]['vapages'] * 4096 / d[t][(0,0)]['allocs'] for t in trs]), 1000*S.median([d[t][(0,0)]['unmaps']/d[t][(0,0)]['allocs'] for t in trs]), 1000*max([d[t][(0,0)]['unmaps']/d[t][(0,0)]['allocs'] for t in trs])))
for k in (3, 7):
    for m in (0, 1):
        print('\nper trace K=%d mode %d: trace allocs large%% peak/base retired%% end | VA MB | unmaps | exhausted-drains | reinst-records-slots | pt windows ratio' % (k, m))
        for t in trs:
            x = d[t][(k, m)]; b = d[t][(0, 0)]
            print('%-7s %8d %5.2f %6.3f %6.2f | %8.1f | %7d | %6d | %5d | %.4f' % (t, x['allocs'], 100 * x['large'] / x['allocs'], x['peakpages'] / b['peakpages'], 100 * x['end_ret_slots'] / max(1, x['end_slots']), x['vapages'] * 4096 / 1e6, x['unmaps'], x['exh_drains'], x['rein_slots'], x['ptmax']))
print('\nlarge part of virtual bytes (K=0 has the same large allocs): per trace large pages bytes / total at K=7 mode 1')
