# A complete mechanism against use after free, double free and overflow into a neighbour

[← encoding work](README.md) · errata 239, 240, 243, 244 · R561, R562, R565, R566 · builds on `colouring-and-taint-design.md`, `colour-width-3-or-4.md`, `cheri-pieces-judged.md`, `capability-pointers-measured.md` · tools and results: `bench/uaf/` (`retire.c`, `run.sh`, `summ.py`, `summ2.py`, `va.py`, `uafcheck.py`, `results/`)

Written 2026-11-27. Nothing in the grammar, the assembler, the executor, the tests or the manual is changed; this is a recommendation and a model. Every number is labelled **measured** (I ran it here: in the slab model, on the 18 host malloc traces, glibc on x86-64, the first 2.5 M records of each, not an OpenBSD or pdp64 run; the model is mine), **counted** (arithmetic or a count over text), **assumed**, **fetched** (read in the primary text I fetched on 2026-11-27) or **unverified** (a search summary, or my memory).

## The recommendation, headline first

**Close use after free and double free by never giving the same name to two objects: a name is a virtual address plus a colour, and neither is ever issued twice at one address. Then a stale pointer can never match, for the life of the process, and the one end this design has (the address space running out) stops the program instead of letting a pointer alias.** Five parts:

1. **A slot's colours are used up, not recycled.** In a slab each slot has an occupancy count; the n-th occupant gets colour `1 + parity(slot) + 2(n-1)`. After its K-th occupant a freed slot is **retired**: colour 15 for ever, never handed out, until its page dies. With four colour bits K = 7 (14 live colours, 7 for each parity); with three, K = 3. Parity keeps neighbours different with no look at them.
2. **A page's address is never reissued with a repeated colour.** A page with no live chunk gives its frame back; its virtual page is either **retired** or, better, **kept reserved with its slots' counters** and mapped again for the same size bucket while no slot has used up its colours (the counters are four spare bits in the table OpenBSD `malloc` already keeps for each chunk, counted).
3. **Large objects (over 2,048 bytes) are unmapped on free and their virtual range is retired** (no colours; a guard page, as errata 240 has it).
4. **The kernel gives out virtual addresses from a rising mark** for a process that asks (a per-process flag, set by `malloc`'s owner): an unmapped range is never handed out again. The page caches of `malloc` (which reuse addresses: read in `malloc.c`) must keep the counters or be off.
5. **At exhaustion the allocator fails (ENOMEM, `malloc` returns NULL or the process aborts); it never wraps.** Wrapping would need a revocation sweep, which needs pointer tags that R560 dropped.

**The hardware needs nothing beyond the colouring already specified** (4-bit colour in the pointer, 4 bits a granule, colour 0 uncoloured, 15 freed). The mechanism is an allocator and kernel policy. Its **measured** cost (K = 7, model, 18 traces): peak memory against the model baseline **+0.0 percent (median), +0.4 (75th percentile), +6.2 (worst, gcc)**; about 15 instructions a malloc and free pair (counted from a sketch, assumed to be right); address space as in section 3. The colour width follows from this: **three bits are enough for the same completeness (K = 3: +0.4 percent median, +10.9 worst); I would keep four** (section 5).

**What stays open, stated plainly:** (i) *stack objects, globals and memory that does not come from the checked allocator* are not covered (a stack frame is reused by its nature); (ii) *overflow that skips an object* and *overflow inside the last 16-byte granule* are not closed by colours, and **no complete closure of overflow exists without a bound in the pointer or a check in the code** (section 4); (iii) *a forged pointer* (a guessed colour) is not a stale pointer, and is a lottery; (iv) *the address space is finite*: complete means "until it is spent, then stopped", measured in minutes (39-bit) to years (57-bit) (section 3).

## 1. What "complete" means, and why a colour alone cannot be

**The definition I use.** A stale pointer is a pointer that was valid for an object that has been freed. The mechanism is *complete* if, for the whole life of the process, **every access through a stale pointer, and every `free` of one, faults (or the process has been stopped), and none of them ever reaches memory that belongs to another object.** Not "with probability 15 in 16": never.

**The impossibility argument (counted: a pigeonhole).**

* An access succeeds when the pointer's value names live memory: the translated address (39, 48 or 57 bits) and the colour (3 or 4 bits) match what memory holds. So the *name* of an object is the pair (address, colour), a finite set of N = 2^(address bits + colour bits) values.
* A program can run for ever and make more than N objects. It can keep a pointer for ever, in a register, in memory or on disk. So a finite name set must at some time give a name to a second object that an earlier, freed object had. **A stale pointer to the first then matches the second.** This holds for any finite width: 4 bits of colour make it rarer, they cannot make it never.
* The only ways out are three, and each costs something:

| way out | what it needs | what it costs | what the machine has |
|---|---|---|---|
| **A. Never reuse a name** until the program ends (one-time allocation) | a virtual address that is not reissued; a colour that is not repeated at an address | address space, which is finite, so the guarantee ends at exhaustion (section 3), memory held in retired slots (section 2) | nothing new beyond colouring |
| **B. Know that no stale pointer exists, then reuse** (revocation, marking) | to find every pointer to the freed memory | a sweep of memory; **hardware tags, or a conservative scan** (section 6) | tags dropped (R560): not available |
| **C. Make the identity unbounded** (a capability with a non-reusable object id) | a wide pointer | **16-byte pointers**: 4 to 38 percent more data, 12 to 40 percent run time on pointer code (measured, `capability-pointers-measured.md`; R559 dropped it) | no |

* **A is the only one the machine can have now, and it is complete in exactly this sense: while names remain.** The honest end: the process stops. A long-running server restarts (as OpenBSD's privilege-separated daemons already do per connection); a revocation sweep (B) could extend it, at a price the machine cannot pay without tags.

**Why K colours at an address, and the page's address, together close it.** Let a *name* be (page address, slot, colour). The policy issues each name at most once:

* *Within a live page:* slot s gets the colours of its parity class in order, each once, and is then retired. A stale pointer to occupant n carries colour c(s, n), which no later occupant of s has (counted, by construction), and a retired slot is 15, which faults every ordinary pointer.
* *Across a page's death:* either the page's address is never mapped again (retired), or it is mapped again with its counters kept, so slot s continues its sequence at occupant n+1. The same argument holds; the kept counters are allocator state.
* *Neighbours:* parity of the slot number separates adjacent slots at every moment (counted); the two ends of a page are separated by the leftover granule or by the even slot count (counted over the 128 size buckets in `colour-width-3-or-4.md` section 2).
* **Is there a stale path that survives both?** I looked for one and found three, none a hole of the policy: the allocator's own counters corrupted by a bug (they must live where a program pointer cannot reach: OpenBSD keeps `chunk_info` apart, with guard pages round the pool, read in `malloc.c`, and the colour 15 pointer is the allocator's alone); a pointer whose colour was stripped (colour 0 is not a match for coloured memory: it faults, it is not a way in); a pointer *forged* with a guessed colour (not stale). A path that survives *both* the colour and the address is excluded by the invariant "no (address, slot, colour) is issued twice", which I tested (section 7).

## 2. The retirement policy, measured

**The model** (`bench/uaf/retire.c`): the slab model of `slab.py` and `gen3.c` (4,096-byte pages, a bucket for each multiple of 16 bytes up to 2,048, a random free slot of the first page with room, a freed chunk free at once, larger requests whole pages). New: a count for every slot; a slot freed after its K-th occupant is retired; a page with no live chunk drains (mode 0: its address is retired; mode 1: kept reserved with its counters and mapped again while no slot has used up its colours); virtual pages come from a rising mark. K = 0 is the baseline (no retirement). The results are in `bench/uaf/results/`.

**Table 1 (measured). Peak footprint, against the baseline, over 18 traces** (a page counts 4,096 bytes; large objects counted too; K = 1 is the "one-time slot" policy of the earlier note, which this reproduces: +4 percent median, +22 worst):

| K | colours it needs | peak memory: median | 75th percentile | worst trace | share of slots retired at the end of the trace: median, worst |
|---|---|---|---|---|---|
| 1 | 2 live (2 bits) | +4.1% | +8.0% | +22.3% | 41.5%, 70.3% |
| 2 | 4 live | +0.6% | +1.8% | +13.2% | 16.3%, 59.9% |
| **3** | **6 live (3 bits)** | **+0.4%** | **+1.0%** | **+10.9%** (gcc) | 7.6%, 51.1% |
| 4 | 8 live | +0.0% | +0.5% | +9.3% | 5.5%, 46.3% |
| **7** | **14 live (4 bits)** | **+0.0%** | **+0.4%** | **+6.2%** (gcc) | **0.9%, 36.0%** (gcc; find 25.5, gitlog 32.7, sed 21.7, clang 14.8) |
| 12 | 24 (5 bits) | +0.0% | +0.0% | +4.1% | 0.1%, 26.9% |

(The colours a policy needs: parity makes two classes, so K occupants need 2K live colours, plus colour 0 and colour 15: K = 7 is the four-bit field exactly, K = 3 the three-bit field exactly, K = 1 fits two bits.)

*Reading it.* Most slots die before their seventh occupant, so most are never retired: the median program pays nothing, and the cost concentrates in allocation-heavy programs whose small pages stay alive (gcc, find, gitlog, sed, clang), where a third of the slots of live pages are retired by the end. A retired slot is memory that stays held until its page empties; a page with one long-lived chunk pins its retired slots. **There is no bound on this in theory** (a page of 256 sixteen-byte slots could hold one live chunk and 255 retired ones); the worst I measured is 6.2 percent at K = 7. Memory is **held**, not lost: it returns when the page drains.

**What a stronger neighbour-aware choice buys** (not modelled here, counted from `colour-width-3-or-4.md` section 2): with a history mask a slot can have L - 2 occupants (12 at four bits) instead of 7 before retirement, at 14 bits of state a slot against 3. Since K = 7 already costs +0.4 percent at the 75th percentile I do not recommend it.

**Table 2 (measured). Dead pages, and the address a program spends:**

| per allocation (median / worst of 18 traces) | baseline | K = 7, mode 0 (a drained page's address retired) | K = 7, mode 1 (kept with counters) |
|---|---|---|---|
| virtual bytes handed out | 632 / 2,405,651 | 1,531 / 2,405,679 | **514** / 2,405,617 |
| unmaps per 1,000 allocations | 26 / 843 | 71 / 948 | 71 / 948 |

Mode 1 matters for small, short programs: `sed` spends **294 MB of address (mode 0) against 2.0 MB (mode 1)** for the same 75,749 allocations, because it allocates one chunk, frees it and drains the page 71,768 times. What mode 1 does not change is large objects, which are most of the remaining address (section 3).

**Page-table cost (measured).** Fresh addresses come from a rising mark, so live pages are scattered over leaf page-table pages. I sampled eight times in each trace the number of 2 MB windows that hold a live page, against the number of live pages: median about 0.002 (the dense ideal, 1/512), **worst 0.042 at K = 7 mode 1 (gcc), 0.088 at K = 3 mode 0**: so at worst about 4 to 9 percent of live memory goes to leaf page-table pages, against 0.2 percent. (Counted from the sampling; the model has no page tables.)

**The unmap rate.** Median 71 unmaps per 1,000 allocations in the model, worst 948 (a program that allocates and frees one chunk at a time), against a baseline median of 26 (this model has no page cache). Each is a system call and a TLB shootdown on a multiprocessor. **Batching removes it:** a drained page is already all colour 15 (every slot is free), so a stale pointer faults by colour before the page is unmapped; the allocator may keep up to 64 drained pages mapped and give them back in one call (assumed; it divides the rate by up to 64). OpenBSD's own `malloc` already caches freed pages (`MALLOC_DEFAULT_CACHE` 64, small cache for sizes up to 32 pages, a big cache above: read) **and reuses their addresses**: that is a stale-pointer path for large objects, so in this mechanism the cache keeps the page's counter (mode 1) or is turned off (the field is `def_maxcache`; I did not verify which option letter sets it).

## 3. Address space: the arithmetic of the end

**The space.** The user half is 2^(top translated bit): **256 GiB at 39 bits, 128 TiB at 48, 64 PiB at 57** (counted; the earlier note used the whole range, a factor of two more). The 4-bit colour field sits above the translated bits and takes nothing from it.

**What is spent (measured, K = 7).** In mode 1 the slab pages are almost free; **large objects are nearly all of what is left.** Per trace (MB of address): `gitlog` 2,855 (slab 30, large 2,825), `sort` 2,071 (all large: a few huge arrays), `find` 279 (7, 272), `gawk` 182 (18, 164), `gcc` 792 (53, 738), `clang` 541 (82, 459), `sed` 2.0.

**Time to spend it** (counted: address spent divided by the measured native run time of the same program on the host, so a *burst* rate; a long-running program will not sustain it, but I have nothing to put in its place; the traces are capped at 2.5 M records, the run times of `gitlog` scaled to match):

| program (rate, K = 7, mode 1) | 39-bit | 48-bit | 57-bit |
|---|---|---|---|
| `gitlog`, 1.34 GB/s | 3.4 minutes | **1.2 days** | **1.7 years** |
| `gawk`, 0.47 GB/s | 9.8 minutes | 3.5 days | 4.9 years |
| `find`, 0.22 GB/s | 21 minutes | 7.4 days | 10 years |
| `sed`, 0.025 GB/s | 3 hours | 65 days | 91 years |
| `sort`, 6.1 GB/s (one-shot) | 0.8 minutes | 0.3 days | 137 days |

**Consequences.** The 39-bit form cannot run this policy for a long-lived program (minutes to hours); the 48-bit form gives days to months; the 57-bit form gives years at these rates. Per second of allocation the space left is `(user half - spent) / time`; at 1.34 GB/s the 57-bit form loses 0.0000002 percent of its space each second (counted).

**Can large objects spend less?** Yes, with the same idea one level up (`bench/uaf/retire.c`, `lmode`, measured): round a large request up to a class (four classes per doubling), keep a freed region's address reserved with a counter for the next request of its class, retire it after K occupants. That needs colours on large objects (a bulk colour write at allocation and free: tag traffic about 3 percent of the object bytes twice, assumed) and costs rounding:

| K = 7, mode 1 | virtual bytes per allocation (median) | peak memory: median, 75th percentile, worst |
|---|---|---|
| large objects retired on free (errata 240) | 514 | +0.0%, +0.4%, +6.8% |
| large classes with counters | **241** | **+2.6%, +9.1%, +18.8%** |

`gitlog` goes from 2,855 MB to 605 MB (1.2 days to 5.7 days at 48 bits), `find` from 279 to 59 MB, `sort` unchanged. **I would not do this in version 1**: it halves the address spent, costs 2.6 percent of memory at the median and puts colours on large objects, which errata 240 chose not to. The 57-bit form buys more than that for no memory.

**What to do at exhaustion.** The kernel's mmap returns ENOMEM when the rising mark meets the top; `malloc` fails; the program's own failure path (or `abort`) stops it. This is *fail-stop*, the fourth rung of the ladder (cheap recovery), reached only after the first three held. Not a wrap, not a lottery. A process that must live longer than the space allows needs a restart (re-exec) or the revocation of section 6.

## 4. Overflow into a neighbour, and underflow

**What is closed completely now (counted, measured):**

* *Into the adjacent slot of a slab:* parity differs by construction at every moment, a freed neighbour is 15, a retired one is 15: **zero violations in 18 traces by construction** (`gen3.c`) and zero in `uafcheck.py` (section 7).
* *Off the end of a page of slots:* the leftover granule is colour 0, or the even slot count separates the page ends.
* *Into a large object or off its end:* a guard page (errata 240), every time.
* *An array index past the end when the compiler knows the length:* `cthis` / `ctcc` and `chk2` of the check instructions (errata 152; the census: 6,923 check sites in 841 files, all of the form index against a constant; `check-instructions.md`), and the stack limit checked at system-call and fault entry (R560).

**What is not closed, and cannot be by colours:**

* *An overflow that skips an object.* An index that jumps over one whole slot lands on a slot of the same parity; its colour equals the pointer's colour when the two slots are at the same occupant count, which is the common case for a fresh page. With 14 colours no assignment makes every slot of a 256-slot page differ from all others (counted); with colours chosen from history the two-away slot matches about 1 in 7 (assumed, from parity classes). **A far overflow is therefore a lottery of about 1 in 7 by colours alone.**
* *An overflow inside the last granule.* 72.6 percent of allocations (median) are not a multiple of 16 bytes (measured, `summary.txt`); the slack, a median of 5.75 bytes, is inside the granule and unchecked. Placing the object at the granule's end instead moves the hole to underflow.
* *A walking pointer* that never leaves its own object's granules but corrupts a field of the same object (an intra-object overflow).

**Is a complete closure possible without wide pointers? No.** A deterministic bound on every pointer needs the pointer to carry its bound (a capability: 4 to 38 percent more data, measured) or needs a check where the bound is known. The best combination without wide pointers is:

| closes completely | leaves open |
|---|---|
| adjacent slot, either direction (parity); page ends; large objects (guard page); every subscript of an array of known length (`cthis`, `chk2`, pcc `-xchecks`); stack depth at entry | an index or `memcpy` length past a `malloc`'d buffer (no length in the code), skipping an object (about 1 in 7 caught), the 16-byte granule slack, intra-object overflow |

A cheap addition for the `malloc`'d buffer is a compiler-inserted `ctcc` against the allocation size when the size is a visible variable; that is the software check, not a hardware closure, and I did not measure how many sites it would reach (no bug corpus exists here).

## 5. How many colour bits: three or four

**With this mechanism the colour width is no longer a safety margin; it is a memory price.** Completeness holds at every width at which K ≥ 1 and the neighbour rule is met. The widths and what they cost, **memory in percent of RAM, medians added** (side band: counted; retirement: Table 1; the sum of two medians is not the median of the sum, and the worst traces differ):

| bits | K | side band | retirement (median / worst) | sum (median / sum of worsts) | packing |
|---|---|---|---|---|---|
| 2 | 1 | 1.56 | +4.1 / +22.3 | **5.7** / 23.9 | two bits: 4 granules a byte |
| **3** | 3 | 2.34 | +0.4 / +10.9 | **2.7** / 13.2 | awkward: 8 granules in 3 bytes; a tag fill straddles 64-byte bursts 25 percent of the time (counted, `colour-width-3-or-4.md`) |
| **4** | 7 | 3.13 | +0.0 / +6.2 | **3.1** / 9.3 | two granules a byte, power-of-two tag line |
| 1 (poison only, no pointer colour) | 1 | 0.78 | +4.1 / +22.3 and red zones +6.5 | about 11.4 | no pointer bits; closes use after free the same way, but no colour check of far overflow, and it needs red zones |

**My recommendation: keep four.** Three bits are complete too and win by 0.4 points at the median; they lose by 4 points at the worst trace, and they cost an awkward layout (the straddle, the page of 96 bytes). The sum differs by less than the noise of my model. The fourth bit also gives the allocator headroom (K up to 12 with history) and costs the least where it hurts. **If you prefer three bits, nothing in the mechanism changes except K = 3.** Two bits would work with K = 1 and cost the most memory at the worst trace; I do not recommend it.

## 6. The other defences, and why they are not the answer here

Only what I fetched is stated as fact.

* **One-time allocation (FFmalloc).** *Fetched* (Wickman et al., USENIX Security 2021, the paper's text): "For any virtual address, an OTA allocator will assign it to the program only once and will never reuse it"; "does not eliminate use-after-free bugs, but renders all of them unexploitable"; small requests (under 2K) use a binning allocator, larger are returned sequentially; on SPEC CPU2006 a geometric mean of **2.3 percent CPU and 61.0 percent memory overhead**, **33.1 percent CPU and 50.5 percent memory on PARSEC 3**; it names the three problems (a page is released only when no byte is in use: "in the worst case, it may waste 4095 bytes per page"; the kernel's VMA limit of 65,535; system calls) and says it needs a 64-bit address space. This is way A. **My mechanism is FFmalloc's idea with the colours doing the small-object work**: the colour catches the stale pointer while a page lives, the page's address handles its death, and the retirement closes the repeat. My measured memory (+0.0 median at K = 7) is a *model* figure and is not comparable to their measured 61 percent; their figure includes real fragmentation of a real allocator (unverified how much a pdp64 `malloc` would see).
* **Revocation by sweeping (CHERIvoke, Cornucopia).** *Fetched* (Filardo et al., IEEE S&P 2020, the paper's text): "capability pointers ... are tagged, allowing them to be reliably identified in memory, consequently solving one of the major challenges to C temporal-safety"; a quarantine limit of **25 percent of the heap**; "average overhead of less than 2% and a worst-case of 8.9% for concurrent revocation on compatible SPEC CPU2006 benchmarks" on a CHERI CPU on an FPGA. This is way B, complete because the tag identifies every pointer. **It needs what the machine dropped:** a tag per pointer-sized word (counted: 1 bit per 8-byte word is 1.56 percent of memory; per 16-byte granule 0.78 percent) and a **tag that a non-pointer store clears while pointer moves keep it**. On a machine where a pointer is an ordinary 64-bit integer in an ordinary register, which stores are "pointer stores" is not defined (the bleed: a pointer copied by `memcpy` through integer registers loses its tag and would escape the sweep; CHERI avoids it with capability-aware moves). *Counted, assumed:* the sweep reads the whole pointer-bearing heap once each time the quarantine fills, so with a 25 percent quarantine each freed byte costs about 4 bytes of sweeping; at 1 GB/s of frees that is 4 GB/s of memory bandwidth (40 percent of a 10 GB/s channel); tags let it skip lines without pointers. I do not recommend it for version 1 but it is the only way to *extend* beyond the address space.
* **Marking (MarkUs).** *Fetched* (Ainsworth and Jones, IEEE S&P 2020): quarantine plus delay of reuse until a marking pass finds no pointer to the memory; "an average slowdown of just 1.1x (2x worst case)" and about 15 percent more memory on SPEC CPU2006 (from the abstract and the search summary; the text I fetched is the paper but I read only the abstract and the passages on conservative marking). It *identifies pointers conservatively* (any aligned word that looks like an address), needs no hardware tag, and is complete only if no pointer is hidden (XOR'd, split, stored as a difference). It reuses memory (it does not exhaust) at a run-time cost of about 10 percent (their figure, on x86) and a background thread. **It is the best complement to my mechanism if the owner wants no exhaustion**: the colours and retirement stay as the guarantee; marking only decides *when a retired address can come back*. I did not measure it.
* **Oscar** (shadow virtual pages, one per object). *Fetched, through the FFmalloc paper's text only*: "creating these shadow pages can introduce more than 40% overhead due to frequent system calls". Not read in its own paper.
* **Cling** (type-safe reuse). *Fetched, through the FFmalloc paper's text only*: "prevents memory reuse between mismatched types, but leaves space to exploit use-after-free bugs within compatible types". So it is not complete, and C has no types at run time (the allocator would need the allocation site as a stand-in: assumed).
* **Arm MTE, SPARC ADI** (a few colour bits, probabilistic). I could not read the Arm document (the page returned no body) and did not fetch Oracle's: **unverified**. The repository's earlier study records MTE as a 4-bit tag on 16-byte granules (`retire-stage-candidates.md`, read in earlier notes, not re-read). The point for this note is arithmetic, not precedent: a colour that repeats cannot be complete (section 1); the retirement is what MTE-style hardware lacks in its allocator policy.
* **Chrome's BackupRefPtr / MiraclePtr** (reference counting on raw pointers). The PartitionAlloc page I fetched (`PartitionAlloc.md`) says only "PartitionAlloc will only reuse an address space region for the same partition" and does not describe BackupRefPtr: **the mechanism is unverified here.** From my memory (unverified) it counts references from `raw_ptr` objects, which needs the source to use the smart pointer: a source change, not hardware.
* **DangSan, DangNull, pSweeper** (pointer tracking), **Rust ownership, garbage collection**: not fetched, not judged. They need either a pointer registry (a run-time cost on every pointer store: FFmalloc's paper gives 127.1 percent for DangNull and 148.1 percent for DangSan on SPEC, *fetched*) or a different language.

## 7. The test of completeness

**What I ran (`bench/uaf/uafcheck.py`, a model of the policy with small pages so that every path is hit).** A random workload of 300,000 operations over three buckets and four large classes, with every pointer ever issued kept as (address, slot, colour). Checks: (1) no stale pointer's (address, colour) is ever the (address, colour) of a live object; (3) no two adjacent live slots share a colour; (4) a double free of any stale pointer is detected (its colour is not the memory's, or the slot is 15). **Measured: zero violations at K = 1, 3 and 7** (the runs retired 134,711, 43,173 and 14,810 slots, retired 17,706, 5,778 and 2,568 pages, reinstated 0, 364 and 3,515 pages, and handed out 127,560, 41,922 and 18,316 virtual pages). **The control** (the same allocator with `colour = ... ((n-1) mod K)` and no retirement, the wrap of a finite colour) **fails: 1,160,633 stale-pointer hits and 8,418 double frees not detected in the same workload**, so the check is not empty. The test is a model of my policy, not of the hardware.

**The repository test, to write when the colouring executor exists (phase B; today `ldcol`, `mcol`, `mcolrd`, `mcolwr` trap as unimplemented, `tests/sim/unimpl-*.s`).** One probe in the `tests/sec` generator (`gen_sec.py`), exit 0 when the hole is absent:

1. A model allocator in assembler (a four-slot slab page, the counters in a table, `colset` for the slot, `colins` for the pointer; the allocator's colour-15 pointer built only there).
2. **Reuse N times**: for N = 1 to 200, allocate slot s, keep the pointer, free it. After the K-th occupant the allocator must pick another slot or a fresh page: check the retirement (the slot is colour 15, `ldcol` through the allocator's pointer returns 15).
3. **Every stale pointer faults, for every N:** after each free, read through every stale pointer kept so far (the fault handler counts and resumes after the instruction, as `user_case` does); the probe passes only if the number of faults equals the number of stale pointers probed, for every N. Include a stale pointer to the first occupant when N is large (the case the lottery loses).
4. **Double free:** `free` of every stale pointer takes the colour fault (the allocator's `ldcol` and compare, or the first touch of the chunk).
5. **Page death:** free every chunk of a page, then allocate again; stale pointers from before the drain fault (retired address: unmapped; kept address: counters continue, so no repeat).
6. **Exhaustion:** with the rising mark set near the top, `mmap` fails with ENOMEM and `malloc` returns NULL; the probe checks that no stale pointer matched in between.
7. **Control** (the same probe with K = infinity, colour modulo the width): it must show a hit at N = K + 1 or later, so the probe is not empty (the rule the corpus already follows: "even where the test only shows that the implementation does not have the hole").

## 8. What the operating system and the C library must do

* **Kernel (`uvm`).** A per-process flag (a `mmap` flag or a `pledge`-like promise) selecting *address from a rising mark, never reissue an unmapped range*. OpenBSD's mmap already randomises addresses; this replaces the search for free space by a bump, which is less work, not more. `munmap` of a range leaves the address in a "retired" state; `MAP_FIXED` by the allocator into its own reserved range (mode 1) stays allowed. At the top the call fails with ENOMEM. **Page-table pages of emptied windows must be freed** (the 4 to 9 percent measured above assumes they are).
* **C library (`malloc`).** What it already does, read in `lib/libc/stdlib/malloc.c`: freed pages can be `mprotect`ed to `PROT_NONE` (`U` and `F` options, `malloc_freeunmap`) or junk-filled (`J`); large frees go to a page cache and **are reissued at the same address**; small chunks use a bitmap and a delay of 16 random slots (`MALLOC_DELAYED_CHUNK_MASK` 15); `free` checks the chunk bitmap ("double free"), and the requested-size table holds the size in a `u_short`: sizes of at most 2,048 need 12 bits, so **four bits of each entry are free for the occupancy count (counted)**. What it must add: the count and the retirement test in `free` (a chunk that has had K occupants does not set its free bit), the colour choice and the colour writes in `malloc` and `free`, a page cache that keeps the counter or is empty, a `chunk_info` record kept for a drained page that still has colours to give (measured, K = 7: at most 62,590 slots, 125 KB, at the end of the clang trace; 25,269 slots for `diff`), and the failure at exhaustion.
* **Instructions per call** (counted from a sketch, assumed: no pdp64 `malloc` exists). `malloc`: read the count with the size (shared load), compute the colour (`and`, shift, add: 3), insert it in the pointer (1), write the colour over the chunk (one block colour write), increment and store the count (2): about 8. `free`: read the colour (`ldcol`) and compare (2), increment the count and compare with K (3), write 15 over the chunk (one block write), skip the free bit when retired (1): about 7. So about 15 instructions a pair on top of a fast path of about 100 to 150 (unverified), well inside the owner's 40 percent; the colour block writes cost the tag traffic already measured (2.4 to 4.3 percent of DRAM bytes, `colouring-and-taint-design.md`).

## 9. What I did not measure, and what would change the answer

* **The traces are host glibc runs**, the allocator is my model, the rates are native host run times (five programs, burst), the stale-use distance is not needed here (this design does not depend on it, which is the point). A real pdp64 `malloc` run could change the retirement shares in either direction.
* **Fragmentation**: the +6.2 percent worst is the model's; FFmalloc's measured 61 percent on SPEC (fetched) is a warning that real programs may be worse; the model has 18 small command-line programs, no server and no browser.
* **The page-table cost** is sampled, not a page-table model.
* **Long-running processes**: the exhaustion times use burst rates; a daemon's sustained rate is unknown. If daemons live longer than the 48-bit form allows, the choices are the 57-bit form, the large-class option of section 3, a restart policy, or marking (section 6).
* **Stack objects and globals** are not covered (section 1); stack colouring stays a compiler option (errata 240), and complete closure of stack use after return would need each frame to be a fresh address (a heap-allocated, never-reused frame: costly: not measured).
* **Colours on a forged pointer**: out of scope; one guess in 14.

## 10. The decisions, with my recommendation

1. **Adopt the retirement policy as the way use after free and double free are closed completely** (K occupants a slot, then retire; drained pages kept with counters; large objects unmapped). *Recommend: yes.* It needs no hardware beyond errata 240, costs +0.0 percent median memory and +6.2 worst (model), and answers R566 deterministically up to the stated end. *Lose:* a 4-bit colour is a promise "until the address runs out" and not "for ever".
2. **Colour width.** *Recommend: keep four bits (K = 7).* Three bits (K = 3) are equally complete and 0.4 points cheaper at the median, 4 points dearer at the worst, and awkward to lay out. Say if you prefer three; the mechanism does not change.
3. **Kernel rising-mark mode** (a per-process flag, ENOMEM at the top). *Recommend: yes.* It is the part that needs the operating system; without it the retirement of page addresses is not enforced and the guarantee reverts to "until the kernel reuses an address".
4. **What to do at exhaustion.** *Recommend: fail-stop* (ENOMEM, then the program's own end); no sweep. *Alternative:* a conservative marking pass (MarkUs style) to recycle addresses: about 10 percent time by their figure, no hardware, not complete if pointers are disguised; an option for later.
5. **Address-space form for long-running processes.** *Recommend: 48-bit is enough for command-line programs and batch work; a long-running daemon wants the 57-bit form (years at the burst rates above) or a restart policy.* The 39-bit form cannot run this policy for a long-lived program.
6. **Large objects: retire on free (recommended) or size classes with counters.** *Recommend: retire on free;* the class option halves the address spent for +2.6 percent median memory (+18.8 worst) and puts colours on large objects.
7. **Overflow:** accept that **no complete closure exists without a bound in the pointer or a check in the code**, and that the machine closes the adjacent slot, page ends, large objects and every subscript of a known-length array completely, leaving skipping overflow, granule slack and intra-object overflow. *Recommend: accept;* if you rank deterministic far-overflow above a quarter more data and a tenth or more of time on pointer code, the capability step (R559) is the only answer, and I would then revisit it with this note's retirement policy as the temporal half.
8. **The test.** *Recommend: add the probe of section 7 with the phase B executor, with its control.* `uafcheck.py` is the model-level evidence meanwhile.
