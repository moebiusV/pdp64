/* retire.c TRACE K MODE: the cost of the COMPLETE use-after-free policy in the slab MODEL of OpenBSD's malloc (the same model as ../colouring/slab.py and gen3.c: host glibc malloc traces of
 ../sizeclass/mtrace.c, x86-64, the first 2.5 M records of each: NOT an OpenBSD or pdp64 run; chunks of a multiple of 16 bytes up to 2048 in a 4096-byte page per bucket, the slot chosen at
 random among the usable free ones of the first page with room; larger requests are whole pages, unmapped on free; a freed chunk is free at once, W = 0).
 The policy: every slot has an occupancy counter; the colour of the n-th occupant is parity(slot) + 2*(n-1) (the colours of one slot are never repeated); when a slot has had K occupants
 and is freed it is RETIRED (colour 15 for ever, not handed out again) until its page drains.  A page with no live chunk drains: its physical frame goes back, and its VIRTUAL page is
 retired (never mapped again) -- MODE 0 -- or, MODE 1, kept reserved with the counters of its slots and re-mapped for the same bucket while no slot has used up its colours (it is
 retired for ever as soon as one slot has).  K = 0 means no retirement (the baseline: slots reused for ever, drained pages' addresses reused: what slab.py calls the baseline).
 Virtual addresses come from a bump pointer (never reused), so the number of virtual pages handed out is the address space spent.
 Output: one line of key=value.  Pages are 4096 bytes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define PG 4096
#define MAXC 2048
#define CAP 2500000L
static uint64_t rs = 88172645463325252ULL;
static uint64_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
typedef struct Page { int b, total, nfree, live, nret; long va; uint8_t *st, *n; int alive; } Page;   /* st: 0 free, 1 live, 2 retired */
typedef struct { Page **pg; int np, cap; int *part[129]; int npart[129], cappart[129]; Page **rein[129]; int nrein[129], caprein[129]; } Heap;
typedef struct { uint32_t pid; uint64_t ptr; uint32_t oid; } Ent;
typedef struct { uint8_t kind; int pg; int slot; int npg; long va; int n; uint32_t pid; } Obj;
static Ent *ht; static long HS = 1L << 22; static Obj *objs; static long nobj;
static Heap *heaps[1 << 16];
static int K, MODE; static long vabump;     /* virtual pages handed out */
static long foot, peak_foot, small_allocs, large_allocs, allocs, frees, retired_slots_total, drained, drained_reinst, va_retired_pages, unmaps, large_frees, live_slots_ret, peak_ret_bytes, cur_ret_bytes;
static long lpages_total; static long exhausted_drains, reinst_records_slots; static double ptmax = 0; static long pt_live_at, pt_win_at;
/* LMODE 1: large objects are rounded up to a class (4 classes per doubling of the page count) and a freed large region keeps its virtual address, reserved with an occupancy counter,
   for the next large request of its class; it is retired for ever after K occupants.  The colour of the n-th occupant is a page colour (PTE) or a granule colour. */
static int LMODE; typedef struct { long va; int n; int npg; uint32_t pid; } LR; static LR *lpool[1 << 16]; static int nl[1 << 16], capl[1 << 16]; static long lreuse, lretired, lround_extra;
static int lclass(int npg) { if (npg <= 4) return npg; int k = 0; while ((1 << (k + 1)) < npg) k++; int step = 1 << (k > 1 ? k - 1 : 0); return ((npg + step - 1) / step) * step; }
static int lbucket(int cp) { return (cp * 2654435761u) >> 16 & 0xFFFF; }
static long hfind(uint32_t pid, uint64_t ptr) { uint64_t h = (ptr * 0x9E3779B97F4A7C15ULL ^ pid * 0xC2B2AE3D27D4EB4FULL) >> 20; long i = h & (HS - 1);
    while (ht[i].oid) { if (ht[i].ptr == ptr && ht[i].pid == pid && ht[i].oid != 0xFFFFFFFFu) return i; i = (i + 1) & (HS - 1); } return -1; }
static void hput(uint32_t pid, uint64_t ptr, uint32_t oid) { uint64_t h = (ptr * 0x9E3779B97F4A7C15ULL ^ pid * 0xC2B2AE3D27D4EB4FULL) >> 20; long i = h & (HS - 1);
    while (ht[i].oid && ht[i].oid != 0xFFFFFFFFu) i = (i + 1) & (HS - 1); ht[i].pid = pid; ht[i].ptr = ptr; ht[i].oid = oid; }
static Heap *heap(uint32_t pid) { if (!heaps[pid & 0xFFFF]) heaps[pid & 0xFFFF] = calloc(1, sizeof(Heap)); return heaps[pid & 0xFFFF]; }
static void part_remove(Heap *h, int b, Page *p) { for (int i = 0; i < h->npart[b]; i++) if (h->pg[h->part[b][i]] == p) { memmove(&h->part[b][i], &h->part[b][i + 1], (h->npart[b] - i - 1) * sizeof(int)); h->npart[b]--; return; } }
static int pgindex(Heap *h, Page *p) { for (int i = 0; i < h->np; i++) if (h->pg[i] == p) return i; return -1; }
static void part_push_i(Heap *h, int b, int i) { if (h->npart[b] == h->cappart[b]) { h->cappart[b] = h->cappart[b] ? 2 * h->cappart[b] : 8; h->part[b] = realloc(h->part[b], h->cappart[b] * sizeof(int)); } h->part[b][h->npart[b]++] = i; }
static int addpage(Heap *h, Page *p) { if (h->np == h->cap) { h->cap = h->cap ? 2 * h->cap : 64; h->pg = realloc(h->pg, h->cap * sizeof(Page *)); } h->pg[h->np] = p; return h->np++; }
static void drain(Heap *h, Page *p, int idx) {
    /* the page has no live chunk: frame goes back */
    drained++; unmaps++; foot--; cur_ret_bytes -= (long)p->nret * p->b * 16;
    h->pg[idx] = NULL; p->alive = 0;
    int ex = 0; if (K) for (int s = 0; s < p->total; s++) if (p->n[s] >= K) { ex = 1; break; }
    if (MODE == 1 && K && !ex) {            /* keep the virtual page reserved with its counters */
        for (int s = 0; s < p->total; s++) p->st[s] = 0;
        p->nfree = p->total; p->live = 0; p->nret = 0;
        if (h->nrein[p->b] == h->caprein[p->b]) { h->caprein[p->b] = h->caprein[p->b] ? 2 * h->caprein[p->b] : 8; h->rein[p->b] = realloc(h->rein[p->b], h->caprein[p->b] * sizeof(Page *)); }
        h->rein[p->b][h->nrein[p->b]++] = p; reinst_records_slots += p->total; return;
    }
    if (ex) exhausted_drains++;
    va_retired_pages++; free(p->st); free(p->n); free(p);
}
static void release(Heap *h, long o) {
    Obj *ob = &objs[o];
    if (ob->kind == 0) { foot -= ob->npg; unmaps++; large_frees++;
        if (LMODE && K && ob->n < K) { int bk = lbucket(ob->npg); if (nl[bk] == capl[bk]) { capl[bk] = capl[bk] ? 2 * capl[bk] : 8; lpool[bk] = realloc(lpool[bk], capl[bk] * sizeof(LR)); } lpool[bk][nl[bk]].va = ob->va; lpool[bk][nl[bk]].n = ob->n; lpool[bk][nl[bk]].npg = ob->npg; lpool[bk][nl[bk]].pid = ob->pid; nl[bk]++; return; }
        lretired++; va_retired_pages += ob->npg; return; }
    Page *p = h->pg[ob->pg]; frees++; p->live--;
    if (K && p->n[ob->slot] >= K) { p->st[ob->slot] = 2; p->nret++; retired_slots_total++; cur_ret_bytes += p->b * 16; if (cur_ret_bytes > peak_ret_bytes) peak_ret_bytes = cur_ret_bytes; }
    else { p->st[ob->slot] = 0; p->nfree++; }
    if (p->live == 0) { part_remove(h, p->b, p); drain(h, p, ob->pg); return; }
    if (p->st[ob->slot] == 0 && p->nfree == 1) part_push_i(h, p->b, ob->pg);
}
static long peak_at_n; static uint8_t *winbits; static long winlen;
static void sample_pt(long recno) {
    long live = 0, wins = 0; memset(winbits, 0, winlen);
    for (int i = 0; i < 65536; i++) { Heap *h = heaps[i]; if (!h) continue; for (int j = 0; j < h->np; j++) if (h->pg[j]) { live++; long w = h->pg[j]->va >> 9; if (!winbits[w]) { winbits[w] = 1; wins++; } } }
    for (long o = 1; o <= nobj; o++) { /* large live objects: those not freed: tracked by ht scan below */ }
    /* large objects live: walk the table */
    for (long i = 0; i < HS; i++) if (ht[i].oid && ht[i].oid != 0xFFFFFFFFu) { Obj *ob = &objs[ht[i].oid]; if (ob->kind == 0) for (int k = 0; k < ob->npg; k++) { live++; long w = (ob->va + k) >> 9; if (!winbits[w]) { winbits[w] = 1; wins++; } } }
    if (live > 256) { double r = (double)wins / live; if (r > ptmax) { ptmax = r; pt_live_at = live; pt_win_at = wins; } }
}
int main(int argc, char **argv) {
    K = atoi(argv[2]); MODE = atoi(argv[3]); LMODE = argc > 4 ? atoi(argv[4]) : 0;
    FILE *f = fopen(argv[1], "rb"); if (!f) return 1;
    ht = calloc(HS, sizeof(Ent)); objs = malloc(CAP * sizeof(Obj) + 1024); nobj = 0; winlen = 1L << 24; winbits = malloc(winlen);
    struct { uint32_t op, pid; uint64_t size, ptr; } r; long cnt = 0;
    while (cnt < CAP && fread(&r, 24, 1, f) == 1) {
        cnt++; Heap *h = heap(r.pid);
        if (cnt % 312500 == 0 && K) sample_pt(cnt);
        if (r.op == 1) {
            long i = hfind(r.pid, r.ptr); if (i >= 0) { release(h, ht[i].oid); ht[i].oid = 0xFFFFFFFFu; }
            allocs++; uint64_t sz = r.size ? r.size : 1; Obj *ob = &objs[++nobj];
            if (sz <= MAXC) {
                int b = (sz + 15) / 16, nslots = PG / (b * 16); small_allocs++;
                if (!h->npart[b]) {
                    Page *p;
                    if (MODE == 1 && K && h->nrein[b]) { p = h->rein[b][--h->nrein[b]]; reinst_records_slots -= p->total; drained_reinst++; }
                    else { p = calloc(1, sizeof(Page)); p->b = b; p->total = nslots; p->nfree = nslots; p->st = calloc(nslots, 1); p->n = calloc(nslots, 1); p->va = vabump++; }
                    p->alive = 1; foot++; if (foot > peak_foot) peak_foot = foot;
                    part_push_i(h, b, addpage(h, p));
                }
                int pgi = h->part[b][0]; Page *p = h->pg[pgi]; int k = (int)(rnd() % p->nfree), slot = -1;
                for (int s = 0; s < p->total; s++) if (p->st[s] == 0 && k-- == 0) { slot = s; break; }
                p->st[slot] = 1; p->nfree--; p->live++; if (p->n[slot] < 255) p->n[slot]++;
                if (p->nfree == 0) part_remove(h, b, p);
                ob->kind = 1; ob->pg = pgi; ob->slot = slot;
            } else {
                int npg = (sz + PG - 1) / PG; large_allocs++; if (LMODE) { int c = lclass(npg); lround_extra += c - npg; npg = c; } foot += npg; if (foot > peak_foot) peak_foot = foot;
                ob->kind = 0; ob->npg = npg; ob->n = 1; ob->pid = r.pid;
                { int bk = lbucket(npg), found = -1; if (LMODE && K) for (int q = nl[bk] - 1; q >= 0; q--) if (lpool[bk][q].npg == npg && lpool[bk][q].pid == r.pid) { found = q; break; }
                  /* the bucket may hold other classes with the same hash: take the last region of exactly this size: regions of one bucket have one class unless collisions, checked below */
                  if (found >= 0) { ob->va = lpool[bk][found].va; ob->n = lpool[bk][found].n + 1; lpool[bk][found] = lpool[bk][--nl[bk]]; lreuse++; } else { ob->va = vabump; vabump += npg; lpages_total += npg; } }
            }
            hput(r.pid, r.ptr, (uint32_t)nobj);
        } else if (r.op == 2) {
            long i = hfind(r.pid, r.ptr); if (i < 0) continue; long o = ht[i].oid; ht[i].oid = 0xFFFFFFFFu; release(h, o);
        }
    }
    long live_slab = 0, ret_live = 0, slots_live = 0;
    for (int i = 0; i < 65536; i++) { Heap *hh = heaps[i]; if (!hh) continue; for (int j = 0; j < hh->np; j++) if (hh->pg[j]) { live_slab++; ret_live += hh->pg[j]->nret; slots_live += hh->pg[j]->total; } }
    printf("K=%d mode=%d allocs=%ld small=%ld large=%ld peakpages=%ld vapages=%ld drained=%ld reinst=%ld exh_drains=%ld unmaps=%ld retired_slots_total=%ld peak_ret_bytes=%ld end_live_slab_pages=%ld end_ret_slots=%ld end_slots=%ld ptmax=%.3f ptlive=%ld ptwin=%ld rein_slots=%ld lpages=%ld lreuse=%ld lretired=%ld lround=%ld\n",
           K, MODE, allocs, small_allocs, large_allocs, peak_foot, vabump, drained, drained_reinst, exhausted_drains, unmaps, retired_slots_total, peak_ret_bytes, live_slab, ret_live, slots_live, ptmax, pt_live_at, pt_win_at, reinst_records_slots, lpages_total, lreuse, lretired, lround_extra);
    return 0;
}
