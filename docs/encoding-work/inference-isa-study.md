# What the instruction set needs for machine-learning inference

[← encoding work](README.md) · errata 237 and 243, R565 · programs and numbers in `bench/inference/` (every number below is in `bench/inference/results.txt`)

Written 2026-11-27. This is a study and a recommendation. Nothing tracked was changed; the experiments ran in scratch copies. Each number is marked **measured** (a program run in `sim64 -V`, model 1 of `docs/sim64.md`: single issue, a 16-byte memory port, one commit cycle a strip), **counted** (the same model, applied by hand or by `model.py` to words that no simulator here has; the model reproduces the eleven measured kernels it was checked on to within 0.1 percent: see the first block of the model output in `results.txt`), **assumed**, or **unverified**. There is no cache, no hardware and no silicon measurement in any of it.

## What I recommend

1. **Make bfloat16 a memory format of the vector words**, the way a byte or a halfword already is: a widening load `vld.bf.f` (16 bits into the top half of a binary32 lane) and a narrowing store `vst.f.bf` (round to nearest even, a NaN stays a quiet NaN). Two words in two forms that exist. *What it heals:* the only way to get a bfloat16 into a floating-point lane today is a shift and then a trick, because the assembler refuses to read integer lanes as floating point (below); and the C loop vectoriser gives up on every bfloat16 loop for the same reason. *What we lose:* a shifter on the load path and a rounding incrementer on the store path (about 15,000 to 30,000 NAND2 for the family of conversions, the repository's earlier estimate in `vec-gates.md`, not rechecked).
2. **Add `vdacc.bf Rd, vA, vB`**: a dot product of bfloat16 pairs added into a binary32 register, a new suffix of the word that already does `vdacc.b`, `.bu`, `.bsu`, `.w`. Measured and counted: a bfloat16 dot product is 4 times faster than the best sequence of today's words, a decode-style matrix-vector product 3 to 4.5 times, and a register-blocked 4 by 4 product reaches what an Arm-style accumulating dot-by-element would, with no accumulator block and so no 16-byte limit. *What we lose:* one word, a product of two bfloat16 values that is exact in binary32, and the same canonical sum order that `vacc.f` has.
3. **Keep the tile, the whole-GEMM unit, the gather and `vdot`, `vdotu`, `vdotsu` removed.** Inference does not change a single one of the errata 237 answers, with one correction to my own earlier measurement: `vdot` was 6.3 times slower than `vdacc` because the strip was counted in the accumulator's lane (4 bytes), not because of anything a dot product must do (section 4.2).
4. **Do not add a vector exponential, a bfloat16 `fcvt`, an 8-bit-float word or a 4-bit word now.** The exponential polynomial costs 21 vector instructions a strip and is about a twentieth of an attention step (counted); the scalar conversions are glue that runs once per element, not once per multiply-add; 4-bit integers and 4-bit floats run at the speed of 8-bit ones with the words we have (measured); 8-bit floats decode in 3 cycles an element with the current words (measured), which is the one item I would revisit when an 8-bit-float model is the target.
5. **Spell it `.bf16` on a scalar operand (`fcvt r1.bf16, r2.f32`) and `bf` as the vector memory type (`vld.bf.f`, `vst.f.bf`, `vdacc.bf`).** The scalar marks are a kind and a number of bits (`.s32`, `.u16`, `.f16`), and bfloat16 is a second 16-bit float kind, so it takes a two-letter kind; the vector words already use letters (`b w l q f d`), and `bf` collides with none of them. `.f16` stays binary16, as `docs/asm-syntax.md` says.

## 1. The workloads

Every kernel was written in the assembler, run, and its output checked (bit-exact where the answer is an integer or a conversion, to a stated tolerance where it is a binary32 sum). Harness: `lib.py`; kernels: `k_dot.py`, `k_gemm.py`, `k_conv.py`, `k_q.py`, `k_soft.py`, `cbuild.py` and `cdrv.c` (the C that LLVM compiles). Cycles are model 1, minus an empty harness.

### 1.0 A fact that shapes everything: integer lanes cannot become floating-point lanes

`vshl.l v0, v0, #16` turns a bfloat16 into the bits of a binary32, but the assembler (`vec_typecheck`, errata 168) follows the lane kind of every vector register in a block and refuses `vmul.f v0, v0, v1` on it ("reads v0 as floating-point lanes, but the last write in this block made it integer lanes"), and refuses `vmov.f v0, v0` too. The check is a safety feature and I do not want to remove it. The one escape the family has is `vbsl`, whose result takes the kind of its first value operand and whose mask and operands are bits: `vbsl v0, vZero, vFloat, v0` with an all-zero mask register and a float-typed donor register retags `v0`. That costs one instruction for each register, and two more at the head of a block for the zero and the donor (once, in a block with accumulators, which keep a `vclr`). Every bfloat16 kernel below with the current words pays it. *Measured.*

### 1.1 bfloat16 dot product, 4,096 elements, binary32 result (`k_dot.py`)

| way | strip 16 | strip 32 | strip 64 | instructions a strip |
|---|---:|---:|---:|---:|
| C, scalar (llc -O2; LoopVectorize does not vectorise it) | 40,972 (10.0 a element) | | | |
| current words, `vld.wu.l`, shift, retag, `vmul.f`, `vacc.f` | 11,270 | 6,150 | 3,590 | 10 (4 elements) |
| current words, two elements a lane (shift and mask), retag | 8,199 | 4,359 | 2,439 | 15 (8 elements) |
| `vld.bf.f` x2, `vmul.f`, `vacc.f` (counted) | 5,129 | 3,081 | 2,057 | 4 |
| **`vdacc.bf` (counted)** | **2,057** | **1,289** | **1,161** | 3 |
| an accumulating `bfdot` of 16-byte strips (counted) | 2,077 | 2,077 | 2,077 | 3 |

*Measured* for the first three, *counted* for the rest. Cycles for the 4,096 elements; the best current sequence is 2.0 cycles an element at strip 16, `vdacc.bf` is 0.50. In C: `llc` leaves the loop scalar because the loop vectoriser reports "Recipe with invalid costs prevented vectorization: bitcast" (the integer-to-float retag again; *measured*, `opt -pass-remarks-missed`).

### 1.2 Int8 with int32 accumulation (`k_gemm.py`, `k_q.py`, `k_vdot_old.py`)

* Dot product of 4,096 bytes: `vdacc.b` 1,034 / 650 / 586 cycles (3.96 / 6.3 / 7.0 multiply-adds a cycle), *measured*; the C loop compiles to the same block (1,039, *measured*).
* 16 x 16 x 256 int8 product (65,536 multiply-adds), a 4 x 4 block of `vdacc.b` with 16 scalar accumulators, 8 loaded vectors a strip: **7,388 / 4,188 / 3,100 cycles = 8.9 / 15.6 / 21.1 multiply-adds a cycle**, exact output. *Measured.* It scales with the strip because nothing is an accumulator block.
* `vdot`: I rebuilt the simulator of the commit before its removal (`abb8bc31~1`) in a scratch directory; `vdot.b` into an accumulator passes its check and takes 4,111 cycles, as in `vector-strip-and-wave1-measured.md`, **because that simulator counts the strip in the widest lane of the block, which is the 32-bit accumulator, so a strip carries 4 bytes**. I then edited the scratch copy so that a block with `vdot` counts its strip in the source lanes (as `vacc.<src>.<acc>` does): the same program runs in **1,046 cycles at every strip** (*measured*; `vdacc.b` is 1,036 at strip 16). So the 6.3-fold loss of errata 237 was the strip rule, not the dot product. What stays true: a `vdot` into accumulators is stuck at 16 bytes, so it does not speed up with the strip as `vdacc` does.
* Quantised, with a scale for every block of 32 (the layout of llama.cpp's `q8_0`, scales in binary16, the scale work in scalar code): **1.5 / 1.8 / 1.8 multiply-adds a cycle** (2,698 / 2,314 / 2,314 cycles for 128 blocks, *measured*, output equal to the reference), against 4 to 7 without scales. Eighteen to twenty-one cycles a block go to the scalar epilogue (two halves loaded and converted, a product, an integer converted, a fused multiply-add) and five to the vector work. This is the biggest inefficiency the study found and no instruction here fixes it: a register-blocked 4 x 4 version amortises the scale loads but not the 16 converts and fused multiply-adds, *counted* about 5 to 6 multiply-adds a cycle. The structural fix would be a scaled dot into a vector lane, which I do not recommend adding on this evidence (section 4.5).
* 4-bit integers (two weights a byte, low and high nibble as two streams of activations, `vand.b`, `vshr.b`, `vdacc.bsu`): **3.96 / 7.8 / 9.6 multiply-adds a cycle**, exact, *measured*: at strip 16 the same as the 8-bit stream, with half the weight bytes.
* 4-bit floats (E2M1, the 16 values as doubled int8 in a 16-byte table, two `vtbl.b`, `vdacc.b`): **3.17 / 6.28 / 8.33**, exact, *measured*. The table route costs 20 percent over the integer nibbles.

### 1.3 Matrix product with a register-blocked micro-kernel, 16 x 16 x 256 (`k_gemm.py`, `model.py`)

All with the repository's 8-row by 4-column accumulator micro-kernel (`vfmab`), 8 calls. The strip is 16 bytes in a block with accumulators, so the three strips give one number. *Measured* where a simulator ran the program; *counted* otherwise.

| kernel | cycles | multiply-adds a cycle | issue 2 (counted) | issue 4 (counted) |
|---|---:|---:|---:|---:|
| binary32 panels (the existing kernel, A and B already widened when packed) | 20,970 (measured) | 3.13 | 5.13 | 7.55 |
| B panel bfloat16, widened in the kernel (`vld.wu.l`, shift, retag, 8 `vfmab`) | 25,082 (measured) | 2.61 | 4.42 | 7.55 |
| `vld.bf.f` + a `vfmab` that broadcasts a bfloat16 | 20,970 (counted) | 3.13 | 5.13 | 7.55 |
| an accumulating `bfdot` by element (a broadcast pair, 8 x 4, K/2 steps) | 10,730 (counted) | 6.11 | 9.88 | 14.29 |
| **4 x 4 block of `vdacc.bf`** (8 loads, 16 dots a strip) at strip 16 / 32 / 64 | counted | **5.12 / 6.24 / 7.01** | 9.85 / 12.2 / 13.8 | 14.2 / - / - |
| 4 x 4 block of `vdacc.b`, int8 (measured at 1 issue) | 7,388 / 4,188 / 3,100 | 8.9 / 15.6 / 21.1 | 15.2 / 20.7 / 21.1 | 19.9 / 20.7 / 21.1 |
| an accumulating int8 `vdot` by element (8 x 4, 4 products a lane) | 5,610 (counted) | 11.7 | 18.4 | 25.8 |

The model's issue width is *assumed*, as in `bench/vecwave1/widths.py`; at issue 1 it is the single-issue model of `docs/sim64.md`.

Two things follow. First, a candidate **accumulating by-element dot** (what Arm's `BFDOT` by element and `SDOT` by element are) gets 6.1 multiply-adds a cycle where the existing kernel gets 3.1, but a **block of `vdacc` words** gets 5.1 at strip 16, 6.2 at 32 and 7.0 at 64, the same or better, with a word that exists. Second, the register-blocked `vdacc` kernel uses 16 scalar registers for the sums and 8 for the streams, 24 of the 32: that is a limit on the block size and a job for the register allocator and the library, not a new instruction. A larger accumulator block (12 or 14 rows instead of 8) buys about 10 percent (*counted*: 96 multiply-adds in 14 cycles against 64 in 10) and no instruction.

The **C compiler does not make any of these**: a 4 x 4 bfloat16 tile written as plain C loops runs scalar at 52,856 cycles for 4,096 multiply-adds (12.9 a multiply-add, *measured*; `cdrv.c` `k_tile`). The loop vectoriser makes dot products and maps; the micro-kernel is library code or a loop-nest recogniser to be written.

### 1.4 Matrix-vector product, bfloat16, 8 x 1,024, four rows a group (`k_q.py`)

The decode step of a transformer is this shape and is limited by reading the weights. With the current words: **10,292 / 5,684 / 3,380 cycles = 0.80 / 1.44 / 2.42 multiply-adds a cycle** (*measured*, output within 1e-5), from 39 vector instructions for 32 multiply-adds a strip. The memory floor of the port, weights only, is 8 multiply-adds a cycle for bfloat16 (2 bytes each at 16 bytes a cycle: *counted*). Counted with `vld.bf.f`: 9,244 / 5,660 / 3,868 (a 10 percent gain only: the conversion was not the main cost, the 4-element strip and the floating-point reduction were). Counted with **`vdacc.bf`: 3,612 / 2,332 / 1,692 cycles = 2.27 / 3.51 / 4.84 multiply-adds a cycle**, 2.8 to 2.0 times faster than the current words and within 76 percent of the floor at strip 64. Note the assumption that a binary32 dot into a register costs one cycle for each 16-byte chunk of its source (the rule for `vacc.f`, kept so that the order of the sum does not depend on the strip): it is why `vdacc.bf` does not climb to the floor.

### 1.5 Conversions and dequantisation, 4,096 elements (`k_conv.py`), cycles an element at strip 16 / 32 / 64

| loop | current words (measured) | with `vld.bf.f` / `vst.f.bf` (counted) |
|---|---|---|
| binary32 to bfloat16, round to nearest even, NaN kept quiet (bit-exact against a reference over ties, NaN payloads, infinities, subnormals) | 3.25 / 1.63 / 0.81 (12 instructions a strip) | 0.75 / 0.50 / 0.44 (a `vst.f.bf`) |
| the same without the NaN lines, finite data | 2.00 / 1.00 / 0.50 | |
| bfloat16 to binary32 into memory (the only way to retag) | 1.00 / 0.50 / 0.44 | 0.75 / 0.5 / 0.44 |
| int8 to binary32 times a scale | 1.25 / 0.63 / 0.38 | |
| int8 to bfloat16 times a scale | 3.00 / 1.50 / 0.75 | |
| E4M3 to binary32 (sign and exponent-mantissa moved into a binary32, times 2^120; NaN code not handled) | 3.00 / 1.50 / 0.75 | |
| scalar C, f32 to bf16 / bf16 to f32 | 15.0 / 5.0 (*measured*, one element a time) | |

The multiply-add is 4,096 times a larger thing than the conversion that surrounds it in a layer (an output element is one conversion and K multiply-adds), so the conversions cost about 1 percent of a K = 4,096 product even at 3.25 cycles an element (*counted*). They matter in the loops that have nothing else (the key-value cache, the elementwise layers), and they matter as a form: a bfloat16 vector load that is one instruction makes the loop vectoriser's job possible.

### 1.6 Softmax and RMSNorm in binary32, 1,024 elements (`k_soft.py`)

Softmax in three passes (maximum, `exp(x - max)` and sum, scale), with a degree-5 polynomial for `2^f` after an integer split, hand-written with the current words: **8.78 / 4.65 / 2.84 cycles an element** (8,988 / 4,764 / 2,908 cycles, *measured*, relative error 9.5e-7 against binary64), the exponential block being 21 vector instructions a strip. The same softmax in C with a scalar polynomial `expf` (compiled by `llc`, `k_softmax` in `cdrv.c`) is **60 cycles an element** (61,374, *measured*): the repository has no `libm`, so this C is the repository's code for the exponential. RMSNorm over 1,024: 2.52 / 1.52 / 1.27 cycles an element (*measured*). With a hypothetical `vexp` the three passes would be about 3.25 cycles an element at strip 16 (*counted*: 3 + 6 + 4 cycles a strip of 4).

### 1.7 An attention step (composed, not run as one program)

I did not write the fused loop; this is *counted* from the pieces above for one query, 128 keys, head width 128, bfloat16 keys and values: scores are 128 dots of 128 elements (with `vdacc.bf` about 50 cycles each at strip 32, 6,400 cycles), the softmax over 128 scores 128 x 4.65 (about 600 cycles with the polynomial, 420 with `vexp`), and the weighted sum of values 128 x 128 multiply-adds at about the same rate as a dot (about 8,000). The exponential is **under 5 percent** of the step with the polynomial, so `vexp` saves under 2 percent. With the current words the two dot parts are 4 to 6 times larger (1.1) and the exponential is under 1 percent. The key-value cache read, not the arithmetic, limits attention at long context (the repository's own model in `pdp64-lb64-accelerator.md` section 12.1 says 68 percent, an assumed configuration on a 2 GB/s board).

## 2. The candidate words, judged

### 2.1 bfloat16 conversions (the answer to the question under errata 242)

* **Scalar.** `bf16 -> binary32` needs no instruction: `mov.s16 (r1), r3` then `shl $16, r3` gives the canonical sign-extended binary32 (this is what `llc` emits for the scalar loop, and the run is correct; two instructions, exact). `binary32 -> bf16` with round to nearest even and a quiet NaN is 22 instructions from `llc` (15 cycles an element, *measured*). It is glue, executed once for each element of a layer's output; I rank it last and would add `fcvt r1.f32, r2.bf16` only if the owner wants a one-instruction conversion for its own sake (principle 6: mnemonics are cheap, but a word that maps onto no instruction is a new instruction).
* **Vector.** `vld.bf.f` and `vst.f.bf` as in recommendation 1. They fit the existing forms (`VLD.PI`, `VST.PI`) as new leaves, and no new operand shape. The load widens, the store rounds to nearest even and quiets a NaN, no flag is set (no vector lane operation touches `FPSR`, as the other conversions). I would define the same pair for binary16 (`vld.h.f`, `vst.f.h`), because the scales of the quantised formats are binary16 and every conversion unit that does one does the other cheaply; this is the owner's call (the question of `J.9.7`).
* **Notation.** Scalar: `.bf16` as the mark of an `fcvt` operand, `fcvt r1.bf16, r2.f32` and `fcvt r1.f32, r2.bf16`, and `bf16(x)` as the constant form beside `f16(x)` (errata 242). The kind of a mark is today `s u f`; `bf` is a second float kind, so the pattern kind-and-bits holds. The alternatives I rejected: a new one-letter kind (`g16`: arbitrary), and `b` (the byte letter, withdrawn). The prefix `0b` is a number prefix and cannot be confused with a mark that follows a dot. Vector: `bf` and `h` as memory types; the vector words use letters, and the two letters collide with none (`b w l q bu wu lu f d`).

### 2.2 The dot-product family

| word | what it saves (measured or counted) | words and bytes | by the principles |
|---|---|---|---|
| **`vdacc.bf`** (bfloat16 pairs into a binary32 register) | dot 4.0x, matrix-vector 2.0 to 2.8x over the best current sequence, the 4 x 4 block of section 1.3 at 5.1 to 7.0 multiply-adds a cycle | one word, the form `VDACC` that exists | safe (a register sum committed at the end of the strip, no hidden state); fast; fewer instructions (the current dot is 10 to 15 a strip, this is 3); one more suffix, no new form |
| an accumulating `bfdot` by element | 6.1 at issue 1, the same as the `vdacc.bf` block at strip 32 | a new form (a broadcast pair from memory), fixed 16-byte strip, hidden accumulator state | no better than the above; more state, a new form: **not added** |
| signed-by-unsigned int8 | `vdacc.bsu` exists (used in 1.2) | none | nothing to add |
| `vdot.b` as it was | no gain over `vdacc.b` blocks at strip 32 and above; 31 percent at strip 16 (11.7 against 8.9) | 4 words | **stay removed** |

### 2.3 Fused and widening multiply-add

`vfma.f` (`vD += vA * x`, x a vector or a scalar) and `vfmab.f` exist. A widening multiply-add of bfloat16 into binary32 (RISC-V's `vfwmaccbf16`) is what `vdacc.bf` and a `vfmab.bf` would do; the exact bfloat16 product in binary32 (checked in `check_semantics.py`) means the widening costs no precision. I recommend only `vdacc.bf` (2.2). If the owner wants a micro-kernel that works at 16 bytes without 24 scalar registers, `vfmab.bf` (a broadcast pair of bfloat16, 4 bytes at `(Ra)+`) is the form; it makes the kernel 2.0 times the binary32 one at issue 1 (counted, 6.1 against 3.1).

### 2.4 Is the 16-byte accumulator strip enough?

Yes, provided the dot is done by `vdacc`. The accumulator-block kernels are limited by the fixed strip (the existing kernel 3.1 multiply-adds a cycle for binary32, the `vfmab.bf` form 6.1) but the register-blocked `vdacc` kernels are not in an accumulator block, and reach 7.0 (bfloat16) and 21.1 (int8) at strip 64 on a single-issue unit. Blocking: the machine has 16 hidden vector registers, so an accumulator micro-kernel can hold at most 15 rows of 4 columns; 8 rows reach 3.13 and 14 rows 3.5 binary32 multiply-adds a cycle (*counted*), about 10 percent; the dot-to-register form needs scalar registers instead (24 of 32 for a 4 x 4 block). Packing: the existing packing costs 6.15 scalar instructions an element (*measured*, `vector-strip-and-wave1-measured.md`), 15 percent of the micro-kernel for 256-cubes and 3.8 percent for 1,024-cubes (*counted* there); in inference the weights are packed once, not for each call.

### 2.5 8-bit floats and 4-bit integers

* 4-bit integers: no word (1.2: 3.96 / 7.8 / 9.6 multiply-adds a cycle).
* 4-bit floats: `vtbl.b` as a table of 16 (1.2: 3.17 / 6.28 / 8.33); the table lookup is the right route, no word.
* 8-bit floats (E4M3 and E5M2): decode arithmetically (a shift, a mask, and a multiply by 2^120 for E4M3 and 2^112 for E5M2; the subnormals come out right because the bfloat16 and binary32 subnormals have the same exponent): 3.0 / 1.5 / 0.75 cycles an element for E4M3 (*measured*, retag included). A 256-entry table is 16 `vtbl.b` lookups (`bench/vecwave1`: 1.7 cycles a byte for a byte-to-byte table, two tables for a two-byte result): not better. A weight decoded once per use makes an 8-bit-float matrix-vector product about 0.3 multiply-adds a cycle with these words. A widening load `vld.e4m3.f` would be one more memory type in the same family. Parameters of the formats are **unverified here** (the OCP document could not be read; a secondary source gives bias 7 and 15, E4M3 with no infinity and its one NaN at S.1111.111: [ONNX float8 note](https://onnx.ai/onnx/technical/float8.html), [OCP OFP8 page](https://www.opencompute.org/documents/ocp-8-bit-floating-point-specification-ofp8-revision-1-1-final-pdf/)). I do not recommend the word now: no 8-bit-float model is the first target, and `vld.<fmt>.f` can take it later without a new form.

### 2.6 The tile, the whole-GEMM unit, the gather: what inference changes

Nothing that changes an answer.

* **Tile (`vtfmopa`).** The vecwave1 model: 10.4 multiply-adds a cycle at strip 32 with a one-cycle outer product and an array of VL x VL multiply-adders (*assumed*). The 4 x 4 `vdacc.bf` block reaches 7.0 at strip 64 on one issue slot and 13.8 at two, the int8 block 21 and 21, with no array and no tile state; the tile also needs the program to know VL. Stays removed.
* **Whole-GEMM unit.** Memory-bound at the port (vecwave1: 576 cycles of traffic against 256 of arithmetic), one instruction that runs for the whole matrix. As a **device**, not an opcode: the existing note (`pdp64-lb64-accelerator.md`) is for one workload (a binary-weight model), says it needs "nothing" of the instruction set but a memory type, a fence and atomics (its section 8), and puts the elementwise work and attention on the processor (its 6.1 and 6.2); so a GEMM device for bfloat16 would be a second device of the same descriptor kind, reached by the descriptor ring of chapter 5, not by an instruction. **This is a conflict in the documents that the owner should know about:** `docs/manual-src/08-vectors.md` still says the processor has no vector register file and no SIMD instruction set (the "device route"), while `vec-isa.md` and the grammar have a vector family of 363 words. I did not touch the manual.
* **Gather.** Inference needs no gather for dense models: an embedding lookup copies one contiguous row per token. Mixture-of-experts routing is a copy of a row too. Sparse work is not decided (R565); the 256-entry table is within 13 percent without it (errata 237).
* **Where the machine is limited, in a decode step:** the weights stream from memory; the vector unit, not memory, is the limit with today's words (0.8 against 8 multiply-adds a cycle for bfloat16) and with `vdacc.bf` it is within 76 percent of the floor.

### 2.7 What I could not measure

Silicon and power of any word (the 15,000 to 30,000 NAND2 for conversions is the repository's earlier estimate). Caches and misses. A hardware issue width above one (it is a model parameter, *assumed*). The scalar-register pressure of a `vdacc` block under the real register allocator (the hand kernel fits; LLVM was not made to). The candidate words in any simulator; their semantics are checked in numpy (`check_semantics.py`), their cycles are the validated model. LLVM's bfloat16 type and `__bf16` were not exercised.

## 3. The outside picture (what I could verify; the rest is marked)

* **RISC-V:** the ratified bfloat16 extensions are `Zfbfmin`, `Zvfbfmin` (conversions between binary32 and bfloat16: `vfwcvtbf16.f.f.v`, `vfncvtbf16.f.f.w`) and `Zvfbfwma` (the widening multiply-add into binary32: `vfwmaccbf16.vv/.vf`), ratified July 2024 ([riscv bfloat16 v1.0](https://jira.riscv.org/secure/attachment/10416/riscv-bfloat16-v1.0.pdf); [Zvfbfwma](https://riscv.github.io/riscv-unified-db/manual/html/isa/isa_20240411/exts/Zvfbfwma.html); [Zvfbfmin](https://riscv.github.io/riscv-unified-db/manual/html/isa/isa_20240411/exts/Zvfbfmin.html)). The 8-bit integer dot (`Zvqdotq`, `vqdot`, `vqdotu`, `vqdotsu`, said to be renamed `Zvdot4a8i` in one undated post) is **not ratified** in the sources I found: LLVM and QEMU carry it as experimental, from draft 0.0.1 to 0.0.2 ([LLVM assembler patch](https://lists.llvm.org/pipermail/cfe-commits/Week-of-Mon-20250317/686688.html); [QEMU v5, Jan 2026](https://patchew.org/QEMU/20260109073154.46251-1-max.chou@sifive.com/20260109073154.46251-3-max.chou@sifive.com); [post on the rename](https://fprox.substack.com/p/risc-v-vector-is-expanding)). The IME matrix proposals: not read, **unverified**.
* **Arm:** `BFDOT`, `BFMMLA`, `SDOT` (4-way, by element), `USDOT`, `SMMLA`, `USMMLA` are in the architecture; I read mirrors of the pages for `BFMMLA` (2 x 2 result, "at least as high as two BFDOT" peak throughput), `SDOT`, `USDOT`, `SMMLA` and the SME2 `BFDOT` ([BFMMLA](https://www.scs.stanford.edu/~zyedidia/arm64/bfmmla_advsimd.html); [SDOT by element](https://www.scs.stanford.edu/~zyedidia/arm64/sdot_advsimd_elt.html); [BFDOT, SME2](https://www.scs.stanford.edu/~zyedidia/arm64/bfdot_za_zzi.html)); the Arm Architecture Reference Manual itself was not read, and SVE2 BF16 and I8MM feature names are from memory (**unverified**).
* **x86:** `VDPBF16PS` (a dot of bfloat16 pairs into binary32), `VCVTNEPS2BF16` (binary32 to bfloat16, with round to nearest even) under `AVX512_BF16`, and `TDPBF16PS` in AMX ([Intel compiler documentation, 2021](https://intel.com/content/www/us/en/docs/cpp-compiler/developer-guide-reference/2021-9/intrinsics-for-avx-512-bf16-instructions.html); a community page for `TDPBF16PS`: [asm-dude wiki](https://github.com/HJLebbink/asm-dude/wiki/TDPBF16PS)); current Intel text not read.
* **Apple AMX and SME, POWER MMA:** not read, **unverified**.
* The shape of what the others added is the same two things I recommend in 1 and 2: a bfloat16 conversion and a bfloat16 dot or widening multiply-add into binary32. Precedent is neutral (the principles), so I judged each on the kernels above; that it agrees is a check on the method, not a reason.
* **How much of inference time is the matrix product:** one measurement I could find, on an Apple A17 Pro running llama.cpp, gives 87.6 percent for the matrix-multiply operator ([arXiv 2505.06461](https://arxiv.org/pdf/2505.06461v1); I read a search summary, not the paper: **unverified**). Arm's own llama.cpp guide says matrix operations are "a significant portion" and gives no number ([Arm learning path](https://learn.arm.com/learning-paths/servers-and-cloud-computing/llama_cpp_streamline/5_operator_deepdive/)). The elementwise layers (softmax, normalisation, conversion) are therefore the remaining roughly tenth; the numbers of 1.5 to 1.7 say what they cost here.

## 4. The recommendation in detail

### 4.1 In priority order

1. **`vld.bf.f` and `vst.f.bf`** (and, owner's call, `vld.h.f`, `vst.f.h`). *Heals:* the retag, the 12-instruction rounding loop, the loop vectoriser's refusal. *Costs:* 2 (or 4) words, a shifter and a rounding incrementer.
2. **`vdacc.bf Rd, vA, vB`**. *Heals:* a 10-to-15-instruction bfloat16 dot, a 0.8 multiply-adds a cycle decode loop. *Costs:* 1 word, a bfloat16 multiplier array and a tree into binary32 in the vector unit (not measured: **silicon unknown**); the canonical-order rule extended to it.
3. **A compiler job: the micro-kernel and the packing as a library**, and the register allocation of a 4 x 4 `vdacc` block (24 scalar registers). *Heals:* the 12.9 cycles a multiply-add of compiled tile code (*measured*). *Costs:* no instruction.
4. **A compiler job: the recogniser.** `PDP64VecLoop` already makes the int8 dot (`vdacc.b`, measured identical to the hand kernel, 1,039 cycles); it needs the pattern `zext i16 -> shl 16 -> bitcast` to lower to `vld.bf.f`, a reduction of `fmul` of two of them to `vdacc.bf`, and the round-to-nearest-even idiom of `f2bf` to `vst.f.bf`; and the cost model must stop returning an invalid cost for the bitcast. *Costs:* a pass change, not an instruction.
5. **Later, if wanted: `vexp`.** I find under 2 percent of an attention step (counted); **no**.
6. **Later, if an 8-bit-float model is the target: `vld.e4m3.f`, `vld.e5m2.f`**, the same form as 1.

### 4.2 Assembler and encoding sketch (no number allocated)

`vld.bf.f vD, (Ra)+ | d(Ra)[+]` and `vst.f.bf vS, (Ra)+ | d(Ra)[+]` are leaves of the existing forms `VLD.PI`/`VLD.B` and `VST.PI`/`VST.B`; the lanes are 4 bytes, 16-bit memory elements, so a strip of 4-byte lanes moves half as many memory bytes (`vld.wu.l` does the same). `vdacc.bf Rd, vA, vB` is a leaf of `VDACC` (operand shape R, V, V; the lanes of `vA`, `vB` are read as 2-byte bfloat16, the typechecker's class `VC_DACC` with source lane 2 and kind bfloat16: a new kind in `vec_typecheck`, which is a place where the retag question would be answered once). The strip of a block with `vdacc.bf` is the implementation's (no accumulator state), a binary32 sum in the canonical order of 16-byte chunks, exactly as `vacc.f`. I did not look for free encoding slots and I allocate nothing.

### 4.3 What stays removed, and why

The tile and the whole-GEMM unit (2.6); the gather (2.6); `vdot`, `vdotu`, `vdotsu` (2.2: no gain at strip 32 and above, a new accumulator form below), the accumulator strip fixed at 16 bytes (2.4: the dot form that matters is not an accumulator block); `vexp` and a bfloat16 scalar `fcvt` for now.

### 4.4 What the manual would say

Chapter 8's number-formats section would say that bfloat16 is a storage format of the vector unit like the 16-bit integers (a load that widens, a store that rounds), that a dot of bfloat16 pairs adds into a binary32 register, and give the conversion by shift for the scalar; and the chapter's opening statement that the processor has no vector registers would have to be reconciled with the vector family (an open conflict, 2.6).

### 4.5 What the owner must decide

1. Are the two memory-type words (and the binary16 pair) wanted, and is `bf` the vector spelling and `.bf16` the scalar one?
2. Is `vdacc.bf` wanted, accepting a canonical-order fixed cost of one cycle a 16-byte chunk (the rule that limits it to about 5 multiply-adds a cycle at strip 64)? The alternative, `vfmab.bf`, is a new accumulator form at 6.1 and needs no scalar registers.
3. The scale work of a block-quantised format (1.2: 1.5 to 1.8 multiply-adds a cycle in scalar epilogue) is the largest loss I found. Does the target use per-block scales (llama.cpp style) or per-row scales (no tail)? If the former, a scaled dot into a vector lane would be the next word to study; I did not judge it.
4. A real number for silicon and for the issue width of the vector unit; both are assumed here.
5. The manual's chapter 8 against the vector family.
