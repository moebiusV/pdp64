# How the pdp64 came to be

[← index of the documents](README.md)

This is the history of the pdp64 told through its ideas: what each one is, when it came in, why, what happened to it, and why it left if it left. The dated list of first appearances is in [appendix G](design/evolution.md); the decisions themselves are in the [ledger](decisions-and-status.md), the [register of my words](decision-register.md) and the [errata](errata.md), which win where this page disagrees with them.

**How to read it.** Quotations are mine, copied as typed, spelling slips included, unless another speaker is named. Times of day are left out and dates are UTC (the universal clock, so an evening here can carry the next day's date). A date taken from the errata is the day the entry was committed, which can be a day after the decision. "The assistant" is whichever AI I was talking to. Where a reason is written down it is given; where I have had to infer one it says *inferred*; where there is none it says "no reason recorded".

## In one page

**Where I started.** Not with a processor. I wanted a screen a program could poke the way a Commodore 64 let you, a Unix old enough to hold in my head, and then, on 2026-08-23, an Ethernet card that held the whole network stack so that a PDP-11 could use it. Six days later the question had become a new machine: the PDP-11's instruction set with the C64's graphics and sound.

**Where I am.** A 64-bit processor with thirty-two registers, no condition flags, a variable-length encoding chosen by measuring compiler output, several cores, a hypervisor mode, an IOMMU, a vector engine that walks memory, and a priority list with safety first. It has a written specification, an assembler, a linker, a simulator, a QEMU machine and a C compiler. It has no silicon, no synthesised core and no operating system yet.

**What I keep circling.** How much a program should see of the machine's insides (flags, mode bits, hidden state); what an instruction should cost in bytes against cycles; where the fast data-parallel work belongs; how much hardware pointer safety is worth; how width is written in assembly; and what a screen should be. The [last two sections](#what-i-have-circled-around) set these out.

**The stages.**

| Dates | Stage | The question of the day |
|---|---|---|
| 2025-09 to 2026-08-22 | [Roots](#1-the-roots-before-there-was-a-processor) | What would a pleasant machine feel like? |
| 2026-08-23 to 08-29 | [The mashup](#2-the-founding-question-and-the-mashup) | Could a PDP-11 be made modern? |
| 2026-08-30 | [Straight to 64 bits](#3-straight-to-64-bits) | How wide? |
| 2026-10-12 to 10-24 | [A project](#4-it-becomes-a-project) | Can it be compiled for and run? |
| 2026-11-03 to 11-10 | [Measurement](#5-measurement-takes-over) | Which design is actually better? |
| 2026-11-11 to 11-27 | [Safety and the kernel](#6-safety-and-the-kernels-view) | What can go wrong, and can hardware stop it? |
| 2026-11-28 to today | [Audits and the console](#7-audits-and-the-console-again) | Is what I was told true? |

## 1. The roots, before there was a processor

### A screen you can poke

A *cell-addressed display* (the screen is an array in memory, one element for each character position, and a program changes the screen by writing into the array) is how the Commodore 64 worked. A Unix terminal does the opposite: the program sends a stream of bytes, and escape sequences inside the stream say where to move and what colour to use.

* **Brought in.** 2025-09-22, as a request for a newLISP (a small, fast dialect of Lisp) that would "do graphics and music as easily as commodore64 basic did", in its own window. By 2026-06-18 it was a program: "i wrote a terminal that is NOT ansi compliant it is like the old C64, each cell is individually addressable." Each cell held a 32-bit foreground, a 32-bit background, a character and attribute bits.
* **Why.** Escape sequences and the libraries built to hide them are awkward; memory is cheap, so "the 64 bits devoted to color is trivial"; and I wanted to be "bringing lisp back to the machine".
* **Later.** Its cell format became the display cell of the 2026-08-29 machine. It came back on 2026-12-14 as a way to switch consoles.
* **Standing**, as an idea for the machine's display and as a separate program.

### Everything is a file over the network (9P)

9P is the file protocol of Plan 9 (the Bell Labs system that followed Unix): a program publishes its parts as files, and reading or writing them, locally or across a network, operates the program.

* **Brought in.** 2026-06-18 for the cell screen: "to me, 9p means 9p all the way. no mix and match. it works or it doesn't."
* **Why.** One mechanism gives local control, remote drawing and remote debugging.
* **Standing** as a feature of the console; it never became part of the processor.

### The spirit of the C64, not its hardware

* **Brought in.** 2026-06-25: "I want something in the spirit of c64, but with full access to the linux file system, newlisp instead of BASIC prompt, etc."
* **Dismissed, in part, the same day:** the original machine. "the c64 hardware itself isn't the point; i don't want to be stuck with that shitty keyboard."

### Unix v7 and whole-class bug fixing

Version 7 is the last Unix from Bell Labs that one person can read whole. The plan was to fix its known bugs a *class* at a time (every instance of one kind of mistake across the whole source in one change, which is OpenBSD's habit) and port it to modern processors.

* **Brought in.** 2026-08-21, with a toolchain for the PDP-11 and VAX. It was later named Koitix, and my own C-like language, Facet, was to be its system language.
* **Later.** It wavered: on 2026-08-22 I was "ok to leave pdp11 behind" once networking and virtual memory arrived, and a week later the PDP-11 was the base of the new processor.
* **Superseded** as the processor's first system on 2026-10-22 ([the operating system](#the-first-operating-system)). The language and the toolchain work continue outside this project.

## 2. The founding question and the mashup

### The network card that does it all

A *TCP offload card* carries the whole network stack (the layers from Ethernet frames up to reliable connections) in its own firmware. The host writes a command into a few *memory-mapped registers* (addresses that are wires to a device, not memory), the card moves the data itself by *DMA* (direct memory access), and the host never sees a packet header.

* **Brought in.** 2026-08-23, the founding message: "Imagine an ethernet card that held the entire tcp ip udp icmp stack inside itself, what would be the sweet spot for its external interface, how many registers, what binary commands, so that a pdp11 could plug it in and use it."
* **Why.** A PDP-11 has 64 KB of address space and little room for a network stack. The assistant modelled the first design on DEC's own Ethernet controller and later on a real 1980s intelligent board.
* **Later.** It grew into the rule that every device is [eight registers and DMA](#eight-register-devices).

### The Blit

The Blit (Bell Labs, 1982, Rob Pike and Bart Locanthi) is a bitmap terminal with its own processor: each window behaves as a separate terminal, and programs can be loaded into it.

* **Brought in.** The same message, 2026-08-23: could the PDP-11 have used it.
* **Later.** For a day it was to be the only terminal (no VT220, the standard character terminal of the time), then the VT220 came back as a serial default. On 2026-08-29 it was to be rebuilt "c64 adjacent", "because i think c64 is superior to blit terminal in many ways".
* **Standing** as an inspiration for the display.

### A chip of my own (FPGA)

An *FPGA* (field-programmable gate array) is a chip of logic blocks that can be wired into any circuit, so a processor can be tried without manufacturing one.

* **Brought in.** 2026-08-23: "Is there pdp11 fpga?", then dozens of PDP-11s on one small chip.
* **Why.** A custom chip fails on licensing of the analog parts and on the cost of one mistake; the assistant's advice was to put the old digital logic in the FPGA and buy the analog.
* **Later.** Boards were planned (DE10-Nano first). The clock target is 200 to 300 MHz (my figure of 2026-08-29, restated 2026-11-10), against estimates of 50 to 80 MHz on the cheaper part.
* **Standing**; no core has been synthesised.

### The mashup of PDP-11 and C64

The PDP-11 (DEC, 1970) is the 16-bit minicomputer Unix grew up on, admired for a *regular* instruction set (any instruction can use any way of naming its operands). The Commodore 64 (1982) had two remarkable chips: the VIC-II for graphics (including *sprites*, small pictures the hardware moves by itself) and the SID, a sound synthesiser.

* **Brought in.** 2026-08-29: "design a mashup; pdp-11 and m6502 with all the c64 graphics and audio goodies.  use pdp-11 as the base." The same day: a memory-management unit, a floating point unit, the network card, a modern keyboard, mouse and disk.
* **Refined** an hour later: "when i said mashup... i meant not necessarily two chips operating simultaneously, but taking the best isa/architecture and improving it with the good stuff of the other one."
* **Why.** The C64's graphics and sound were easy and delightful to program; the PDP-11's instructions were too.
* One AI proposed real Commodore chips on a PDP-11 expansion card and called merging the instruction sets "a bad mashup"; another produced the merged design, seven revisions named "11/64". The merged one is what grew.

### The 8502 island

The 8502 is the processor of the Commodore 128, a descendant of the C64's 6510. A "compatibility island" is an optional small core, with registers laid out as on the C64, that runs old programs with their original timing while the main processor stays out of its way.

* **Brought in.** 2026-08-29, as the partner in place of the C64's own chip: "the m8502 is sounding pretty sweet", because it and the PDP-11 "seem much closer to each other".
* **Dropped** by the assistant within the hour (after my redefinition of "mashup", the C64 gave devices, not a processor), then **restored**: held in reset until wanted. I added that in an FPGA its registers can all be read and written from outside: "just hold the rdy pin."
* **Narrowed.** By 2026-11-04 "the c128 will just be another device on the bus; not part of the pdp64 standard"; on 2026-11-10, "we will have a c64 mode, where a c128 is built onto the die with sid etc".

### Fixing the Commodore programming interface

The chips are good; the way a program talks to them is not. Quantities are packed into shared bytes, many registers can be written but not read, and changes made mid-frame tear the picture.

* **Brought in.** 2026-08-29: "was there anything about the commodore graphics and sound api that had warts that could be improved?"
* **The rules that came of it** (proposed by the assistant): one quantity per register; everything readable, and reading never destroys; writes held aside and switched in all at once at the frame boundary; old C64 addresses only as aliases.
* **Deferred** with the devices on 2026-11-04. The wish returned on 2026-11-10: "anything that made graphics programming annoying or cumbersome or boiler platey, we want to sugar away to almost nothing."

### Little-endian

*Endianness* is the order of the bytes of a number in memory. Little-endian puts the lowest byte first; the PDP-11 used a mixed "middle-endian" for 32-bit values.

* **Brought in** 2026-08-29: "we go full little endian, none of this middle endian stuff, that gets fixed right now." **Standing.**

### Bounded response time

*Real time* here means a guaranteed worst case, not high speed. The idea was to take the QNX operating system's habits (the more urgent task lends its priority to whoever holds what it needs; long kernel work pauses at declared points) into Unix v7 with small changes.

* **Brought in** 2026-08-29, "so there is deterministic and reliable realtime guarantees". Accepted as an addendum.
* **Lapsed**: no later decision, no reason recorded. *Inferred:* it belonged to the v7 kernel, which OpenBSD replaced.

## 3. Straight to 64 bits

### The VAX's power without its cost

The VAX was DEC's 32-bit successor to the PDP-11: rich and pleasant, but each operand carries its own description, so the hardware cannot know where the next begins until it has read the last.

* **Asked** 2026-08-30: would growing the PDP-11 be "simpler/easier to make work in silicon?  less transistors?" The aim: keep it "reasonably nice to program in assembler", with "no need to be backward compatible". Borrowing x86's idea that one operand is always a register, and making every fault restartable, came from that discussion.

### 64-bit only

* **Brought in** 2026-08-30: "you know what screw this. we can keep 16 bit word size, but let's skip 32 bit version and go straight to 64bit."
* **Why.** A 32-bit stop in between was unnecessary (mine); 64-bit registers also remove the awkwardness of register pairs (the assistant's). A 32-bit profile was rejected.
* Sized arithmetic (add two 16-bit numbers and keep 16 bits) was looked at again and refused on measurement on 2026-10-21: re-widening results cost 4.3% of instructions, too little could be fused, and there was no encoding room. **Standing.**

### Parcels, and the length up front

A *parcel* is a 16-bit unit of instruction. In the first design the top two bits of the first parcel said how many parcels the instruction had, as the first byte of a UTF-8 character says how long it is.

* **Brought in** 2026-08-30: "16bit is enough and utf8 showed the way encoding can be done." Then "maximum 4 parcel instruction so we never need to load an instruction larger than int64_t".
* **Changed** 2026-10-22: "can we squeeze into 3 parcels?" The fourth was used by 49 of 373,635 compiled instructions (0.013%), and its length code was given to a second page of one-parcel instructions.
* **Dismissed** 2026-11-04 in favour of the [prefix code](#the-prefix-coded-encoding). The limit itself was later broken on purpose for one instruction, a 64-bit constant move of five parcels: "i accept movql at 5 parcels".

### Alignment

*Natural alignment* means an 8-byte value must start at an address divisible by 8. It makes the hardware simpler and leaves the low bits of pointers free.

This one went round three times. My first word (2026-08-30) was "only 2 byte memory alignment; don't put 8 byte memory alignment constraints that would be horrible". The assistant applied it to instructions and kept data aligned. On 2026-11-04 I agreed to natural alignment for 64-bit values, "as long as we have circuitry to access individual bytes". On 2026-11-25 plain loads and stores were made to work at any address and the separate unaligned instructions removed as duplicates; a misaligned access to device memory still faults. **Standing: any address.**

### Tagged pointers

Lisp machines kept a value's type in the spare low bits of the pointer to it. Branching on those bits (BTAG, BNTAG, JTAG) makes type dispatch cheap.

* **Brought in** 2026-08-30: "we can use the bottom bit as a tag for tagged pointers (lisp machine, hello?)".
* Checking tags in hardware on every access was rejected: the alignment fault already does the job. The branch instructions are **standing**.

## 4. It becomes a project

From 2026-10-12 the work was first a compiler; on 2026-10-20 and 21 the paper design went from revision 12 to revision 20 ("r20"); on 10-21 it became a repository named pdp64.

The goal was stated on 2026-10-22 and 23: the PDP-11 and VAX "were famous for being pleasant and fun to program in assembly language" and that fun was largely lost; and "this pdp64 project final goal (before we put it on actual silicon) is assembler linker compiler backend (llvm) emulator and port of openbsd we can ssh into."

### The compiler and its optimiser

*pcc* is the Portable C Compiler; *dmr* is Dennis Ritchie, whose PDP-11 compiler had a second pass that tidied the output. The work was to bring Ritchie's tricks into modern pcc, then to give pcc a pdp64 back end.

* **Brought in** 2026-10-12, and on 10-21 "i want you to make a pcc backend for it, also port asv7 to assemble the assembly language for it, and ldv7 too".
* **Why.** A processor cannot be judged without compiled code. Instruction counts from this compiler drove most later changes.
* **Standing.** LLVM (a much larger compiler framework) is the other back end: begun 10-22, frozen on 11-10, revived on 11-17 for vectorisation, unfinished. It is needed because OpenBSD builds with it.

### One source of truth: the grammar

*hbnf* is my grammar language. The opcodes, the bit layouts and the assembly syntax are written once, and the assembler, the simulator, the compiler's tables and the manual's diagrams are generated from that, so they cannot drift apart.

* **Brought in** 2026-10-21 and at once deferred for a JSON table, which I refused: "if you have hbnf why do you need a json spec?"
* **Defended again** on 2026-11-04, when the new encoding arrived defined by a table written from Python: "i said grammar is the source of truth; undo your pivot to python."
* **Standing.**

### No mode bits

A *mode bit* is hidden processor state that changes what an instruction means (the x87 rounding mode, Arm's switch to short instructions).

* **Brought in** with r20 as an absolute rule: compatibility is by conversion instructions, never by mode bits.
* **Softened** 2026-10-22: "the no mode bits rule is a very soft rule; the were benefits to it, as long as we keep those benefits, mode bit is fine."
* **Dismissed as a rule** 2026-11-04: "mode bits are case by case, but in general should be visible, not hidden state." The secure mode and address translation have them.

### One memory operand, and the idioms given up

On the PDP-11, both operands of an instruction could be in memory, an operand could be the address of an address (*deferred* modes), and the program counter was register 7, an ordinary register.

* **Dropped** in r20: two memory operands and deferred modes, because one instruction could then fault in several places and be hard to restart. An indirect jump and call through memory were let back in for position-independent code.
* **The program counter** is not a general register, and a read-only view of it was refused too (it fixes for ever "which value of the counter"); an instruction that computes an address from it does the work.
* Also gone: instructions that are other instructions under another name (`IOT`, `EMT`, `WAIT`, `RESET`), the VAX's packed decimal and `CALLS`, string instructions that stop at a zero byte (they read without bound), and sine and cosine in hardware (slow and inaccurate).
* **Kept from the PDP-11** as assembler spelling, so that what a programmer knows still works.

### Restartable block instructions

`MCPY`, `MSET`, `MCMP` and their kin copy, fill, compare and search whole ranges. Their progress is kept in the ordinary registers, so an interrupted one simply runs again from where it was (the VAX kept hidden state for this).

* **Brought in** 2026-10-20: "how about mmov mcpy mset ? like ibm system z?". A separate "resume" instruction was asked about on 11-09 and is unnecessary by construction. **Standing** (`MCMP` left with the flags).

### Compare-and-branch

One instruction that compares two registers and jumps.

* **Rejected** in r20: a four-bit flag latch is cheaper than a third register read.
* **Added** 2026-10-22 ("do the register-register compare-and-branch"), and on 11-26 it became the only way ([no flags](#condition-flags)).

### CRC

A cyclic redundancy check is the checksum of disks and networks.

r20 refused a CRC instruction because *carry-less multiply* (multiplication without carries, the primitive under every CRC and under AES-GCM) covers it. On 2026-10-21 I asked for the two common variants, they were added, and within minutes withdrawn: "ok, we have carryless mul no need for either crc". **Rejected.**

### UTF-8 instructions

Instructions that decode, encode and validate UTF-8 (the variable-length encoding of Unicode text).

* **Brought in** 2026-10-20: "do we have any special instructions for utf8?" Validity rules are where security bugs live. **Standing.**

### Out-of-order readiness

An *out-of-order* processor runs instructions as their inputs become ready, not in program order.

* **Brought in** 2026-10-22: "i'm ok with the fpga/asic being in order, but want to be ready for the out of order large scale design." It changed the flag rules that day, and every later decision has had to be safe under it. **Standing.**

### Privilege, memory management and the windows

An *MMU* translates a program's addresses to real ones through tables, and *privilege levels* keep programs out of the kernel. A *direct mapping window* (from the LoongArch architecture) maps a large fixed range with a register instead of tables.

* **Brought in** 2026-10-22: "we have an mmu right? could we run a modern unix on it?" Page tables of three levels became three, four or five (39, 48 or 57 bits of address) on 11-09. On interrupt entry the priority goes to 7, "document its throwback to pdp-11 design".
* The **windows** were **dismissed** on 2026-11-25, in a pruning of instructions.
* **Device space chosen by an address bit** came in on 10-23 (bit 39) and was **dismissed** on 11-09: "if we are going to mmap petabytes, we need those bits".

### Atomics and sequential consistency

An *atomic* operation reads and changes memory with nothing able to come between. *Sequential consistency* means all cores see all loads and stores in one order that respects each program's own order, so no fence instructions are needed; most modern machines are weaker for speed.

* **Brought in** 2026-10-20 to 22 with multiprocessing: load-reserve and store-conditional in place of the PDP-11's bus lock, and sequential consistency.
* **Barrier forms** of the atomics, borrowed from LoongArch, were removed on 11-25 because consistency makes them pointless; I liked that: "cool i love when a simple design decision removes the need for a whole class of opcodes :)".
* **Reopened** 11-25: "there is a reason sequential consistency hasn't been done before. find out what it is." The study found a large cost with old techniques and about 2% with heavy speculation. **Kept**: "yes, the heavy technique is worth the power cost for the benefit, if it holds up."

### Constant time

An instruction is *constant time* when it takes equally long whatever its data, so that timing reveals nothing.

* **Brought in** 2026-10-22, as a flag: "there should be constant time flag or something so instructions always take an equal amount of time no matter the input".
* **Changed** four times: a flag, then perhaps crypto on its own devices paying the price there (11-04), then a **secure core**, then a **secure mode** on at least one core, on all of them if it is cheap (11-11). **Standing**; the cost is not measured.

### Eight-register devices

Every network, disk and USB device as eight memory-mapped registers plus DMA, so that a driver is tiny, as on the PDP-11.

* **Brought in** with the network card and stated for all devices on 2026-10-22: it "allows significant code reduction by making drivers trivial to write".
* **Dismissed** 2026-11-09: "forget the native 8 register devices. gone. virtio across the board." No reason is in the message. *Inferred:* standard devices mean no drivers of our own, which I had asked for on 11-04.

### The Q64 bus

The assistant's name for a PDP-11 Q-bus widened to 64 bits.

* **Dismissed** 2026-11-04: "we're goinge with pcie and nvme and usb for our q64 bus", that is, PCI Express, the standard expansion bus, with its security weaknesses closed.
* The name was removed from the manual on 11-10 ("you chose q64, not me. i went along with it.") and may return if there are real additions to PCIe.

### Devices described and bootable like a PDP-11

The first boot idea was the old one: "load 512 byte block 0 then jmp 0?". A modern disk label was accepted around it. UEFI (the PC firmware standard) was assumed rejected; on 11-10 it turned out I had not rejected it, and the answer is block 0, with a UEFI shim possible.

### The first operating system

Unix/32V (v7 on the VAX) gave way to 3BSD (32V swaps whole processes; 3BSD pages), and on 2026-10-22 to OpenBSD: "if we are going straight to 3bsd why not openbsd....", with 32V as the fallback. On 11-25 came the final milestone, a system that compiles itself and reboots into the result, and Debian beside OpenBSD. **Standing**; nothing ported.

## 5. Measurement takes over

### The priority order

The reasons by which every choice is judged have themselves changed.

| When | First | Then |
|---|---|---|
| r20 (10-21) | few transistors | contained faults, pleasant assembler, good compiler target, code density |
| 10-22 | "code size, easy recoverability, and speed/efficiency through fewer gates and tighter hot loops" | |
| 11-04 | **security and safety**, "as if we were the NSA" | fewer instructions, dense encoding, speed and power, compiler target, pleasant assembler |
| 11-25 | safety, then speed | speed is measured run time; instruction and fetch counts are only proxies for it |

The 11-04 change demoted transistor count outright: "putting low transistor count as the number 1 priority is wrong." The full list and its ladder are in [the principles](principles.md).

### The prefix-coded encoding

In a *prefix code* (as in Huffman coding) no code is the start of another, and the commonest things get the shortest codes. The first bits of an instruction say which it is and how long, and the lengths are chosen from statistics of what the compiler really emits.

* **Brought in** 2026-11-04: "come up with an encoding scheme that minimizes code size and fits them all in with 32 reg and with 16 reg".
* **Why.** Fetching instructions is the bottleneck; fewer bytes mean less fetching.
* **Standing.** The optimiser that chooses the codes was rewritten in C; a 5% reserve for future instructions was withdrawn ("no reserve.").

### Sixteen or thirty-two registers

More registers mean less shuffling of values to memory, but every register name in an instruction costs a bit more.

* r20 chose sixteen. Thirty-two was studied and advised against.
* 2026-11-04: both were built, as pdp64/16 and pdp64/32.
* Measured: thirty-two used fewer instructions (5.90% fewer) at a few per cent more bytes. "my switch from 16 to 32 registers was the right move, instructions went down even while bytes increased 2%" (11-09).
* **Sixteen dismissed** 11-09 to 11-10, with r20: "only the 32 register pdp64 is official, the other two are cancelled." Manuals and code were removed after tagging.

### Fused pairs

One instruction for two that nearly always come together (move then call; pop then return). Fetched and decoded once.

* **Brought in** 2026-11-04: "i approve the optional fused pairs, add them". The compiler fuses; the assembler never does ("leave fusing to the compiler"). **Standing.**

### The timing model

A rough simulation of a pipeline, to estimate cycles and not only count instructions.

* **Brought in** 11-04, because "a slightly larger instruction in a tight loop running mant times could be faster." **Standing**; it models no real implementation.

### Many cores, and cores with jobs

*SMP* (symmetric multiprocessing) is several equal processors sharing one memory.

* **Brought in** 2026-10-20: "what would be needed in the instruction set and design to allow smp, symmetric mutiprocessing?" The first device is four cores, sixteen or more not precluded. A minimum of two was set on 11-10 and withdrawn the same day in favour of four.
* **Dedicated cores** (one for graphics, one for the network stack, one for audio) were recommended on 11-04 and **dismissed** on 11-10 or 11: "other than potentially one core dedicated as secure, no more dedicated cores." No reason recorded.

### virtio

A *virtio* device is a standard virtual device: queues in memory that existing operating systems already drive.

* **Brought in** 11-04 ("yeah, virtio is fine"), made universal 11-09, the disk included. **Standing.**

### The manual as the product

On 10-23: "right now the important part is the design and docs is most important". One manual became one per processor (11-05), then one again (11-10), describing the machine as it is to be; open and proposed matters are kept out of its body. **Standing**, with the rule that a decision whose details are unfinished stays a decision, "details tbd".

## 6. Safety and the kernel's view

On 2026-11-20: "i just want it known that all security holes, information bleeds must be dealt with and prevented". And the guard against overdoing it, 11-25: "i want safety, but we can't be slow as a dog".

### The ladder, and no hidden state

Prevent a fault by construction in hardware; failing that, by an easy habit in software; failing that, limit the damage; failing that, make recovery cheap (11-25). *Hidden state* is anything inside the processor that software cannot see or save.

* The rule was at first that nothing hidden may cross an exception; then "hidden state is ok if we have precise exceptions and clean restarts" (11-18), and on 11-20 an optional hidden record was allowed so an interrupted vector block can resume: "especially since it only costs a few gates", with every leak closed.

### Condition flags

The PDP-11 sets four one-bit *flags* (negative, zero, overflow, carry) as a side effect of arithmetic, and branches read them. They are hidden traffic between instructions, and an out-of-order core must track them.

* **In from the start**, tidied on 10-22.
* **Dismissed** 2026-11-26: "what would we do without flags? how would that impact speed/size", then "remove flags". Measured on 622 files: code 0.54% larger, 0.04% fewer instructions, slightly fewer cycles; the flag circuit was 178 gates, and the add-with-carry instructions were emitted zero times. Floating point's exception flags stay.

### Numbers and widths in assembly

How does a line of assembly say "eight bits, unsigned"? This is the longest circle in the project, most of it on one day.

1. Letters on the mnemonic, PDP-11 style (`MOVB`, `MOVW`).
2. Marks on the operands (`.8`, `.u8`, `.s8`), because a width belongs to an operand: "i choose u8 not 8u".
3. Letters again (11-26): "precedent does matter a lot due to principle of least astonishment; people have finger memory."
4. `.f16`, `.f32` for floating point: "no slavish adherence to tradition".
5. All widths as suffixes (`.s64`, `.u8`): "if we have mov.s64 why do we need movq?"
6. A double suffix for conversions, built by the assistant against my wish and removed: "i told you i don't want that double suffix syntax. if we need a second specifier, it goes on the operand."

**Standing:** `fcvt r1.f16, r2.f32`. The rule behind it: one mnemonic names one operation, and it need not name the encoded length.

The assembler also shed v7's `/` comment ("/ is div, not a comment"), octal by default, and, later, macros.

### Check instructions

One instruction tests a value against its bounds and traps, with a table saying which check failed, so bounds checking costs little.

* **Brought in** 11-14 from a kernel developer's suggestion: "make some instructions or easy  way to do range checks on a register value, a trap on out of range, similar to overflow". Compare-and-trap "is approved" on 11-17; the compiler emits them.
* A *sticky* form (set a bit instead of trapping) was not taken. **Standing.**

### Kernel access to user memory

The kernel should not touch a program's memory by accident (x86 calls the guard SMAP).

* **Brought in** 10-22 with two mechanisms: instructions that open and close a window, and moves that say "this one access is to user memory".
* **One dismissed** 11-25: the window and its status bit went; the `.U` moves and an always-on guard stay. *Inferred:* one mechanism is simpler and nothing can be left open.

### Vectors

*SIMD* (single instruction, multiple data) applies one operation to many values at once, usually in wide registers of its own.

* **Rejected** in r20 and on 10-22: no vector registers; data-parallel work goes to a device that reads memory itself.
* **Reversed** 11-16: "how about a single 2 byte instruction that says \"the next instruction is simd/vector, and here are the two registers that mark the start and end of the memory region\"?" The result is `VEC ... VEND`: a block run once for each 16-byte strip of a memory region, with no vector registers for a program to manage.
* **Trimmed** 11-18: many candidates were added so they could be measured ("so we can benchmark and the remmove any that are duds"), then tile operations, gather and whole-matrix units were removed. The dot products went on 11-27.
* **Reopened** the same day: "bfloat yes inference is a goal." A 16-bit brain-float format and one dot product were added.
* **Standing**, built in the simulator and QEMU.

### The inference accelerator

A unit for running language models with very small weights (Samsung's "LittleBit" formats). Brought in 10-20, with a training version ("10,000 unit plan discarded, just optimize inference"). It was to be a device; the in-core vector engine took over its place. **Details tbd.**

### Hypervisor mode

A *hypervisor* runs whole operating systems as guests, each believing it has the machine.

* **Out of scope** at first.
* **Reversed** 11-18: "what is needed to make pdp64 kvm/hypervisor ready/capable?" and "all 9 issues should be addressed". A third privilege mode, a second stage of address translation, virtual interrupts and timer; every instruction that could show a guest the real machine traps.
* **Changed** 11-25 to Arm's arrangement, so an ordinary kernel runs as host unmodified: "do arm style immediately so kernels don't need to be split in two".
* **Nested virtualisation** (hypervisors inside guests) is not in version 1.
* **Standing**, running in the simulator and QEMU.

### IOMMU

An MMU for devices: it limits what memory a device's DMA can reach.

* Listed as standard 11-10, designed on 11-19 after "why don't we have an iommu yet?": blocked at reset, no bypass, fail closed, because optional IOMMUs have failed in the field.
* One part is **in dispute**: devices writing directly into one another. The documents refuse it; I asked why not when permitted, and have since said the ban is wrong. **Open.**

### seL4

seL4 is a small kernel mathematically proved correct. The aim (11-19) is a processor on which that proof is easier: "yes we definitely will want seL4 for pdp64". **Standing** as a design target.

### A probe for every hole

A folder of small assembly programs, one per way of leaking or breaking, each of which passes only if the machine does not have the hole.

* **Brought in** 11-20. It found seven. Two of the answers:
* **RTI mask**: the return from interrupt names the registers to keep and the hardware clears the rest, so a forgetful kernel leaks nothing ("i love protecting us from careless kernels").
* **The arena**: a hypervisor declares where its translation tables live and the hardware discards stale translations itself, so there is no flush to forget.
* **Standing**; [the corpus](security-corpus.md) still records probes that find holes the models have not yet closed.

### Timer

A free-running counter and one deadline per core. Programs get no fine clock, because timing attacks need one. **Standing.**

### Pointer safety: CHERI pieces and coloured memory

CHERI (from Cambridge) makes every pointer carry its bounds and a tag only hardware can set. *Granule colouring* is lighter: each 16-byte block of memory and each pointer carry a small colour, and a mismatch faults, which catches use after free and running into a neighbour.

* **11-03:** full CHERI rejected; a pointer tag and colouring approved.
* **11-25:** capability pointers reopened, to be measured. **11-27:** rejected (about a quarter more data, 10 to 33% more time on pointer-heavy code): "unless there is a compelling benefit, drop all the cheri stuff". Colouring, the pointer tag and the size class went with them.
* **Same day, colouring back**, because nobody had asked me what it was worth: "use after free is a major bug class; closing it is a tremendous benefit".
* **Same day:** three bits instead of four proposed, and then "i want a proper mechanism." **Open**: the mechanism and the width, details tbd. It is specified and assembled, not executed.

### Smaller guards

Approved on 11-03 and awaiting measurement: a stack limit register (kept in a cheaper form), a shadow stack of return addresses, marked landing places for indirect branches, checks on the arithmetic unit, error reporting, watchpoints. A region of memory transactions visible to programs was rejected; signing of return addresses deferred; taint tracking (a mark saying where bytes came from) dropped on 11-27.

### Precedent

On 11-26, "just because another arch does something, that isn't a pro. it's neutral." And, the same day, for notation: precedent "does matter a lot". History supplies ideas; it does not rank them. Nor does work already done: "you care about saving prior work; i don't." (11-25).

## 7. Audits, and the console again

The last design commit is of 2026-11-27. What followed was checking. I had found rules made up and things reported done that were not: "claude often makes up rules of its own then follows them religiously without telling me. and often it will tell me things are done, then later I find they aren't." Two audits by Google's Gemini models came of it. Both used the word *sabotage*. The records show errors, things dropped and things done against my word; nothing I have checked shows intent.

Each finding below was checked against the tree on 2026-12-18. *Confirmed* means the text or code is as the audit says; it does not mean I agree with the audit's opinion of it. A design finding is **open** unless a decision or a repair is named. *Fixed* means repaired on 2026-12-18 (errata 245 and 246).

### The first Gemini audit

Made on 2026-11-28 and 29: a script sent my repositories to Gemini in pieces and collected one report for each. The report on pdp64 asked seven questions.

| Heading | Finding | Checked on 12-18 |
|---|---|---|
| Damage to memory or stack settings on small hosts | none in pdp64 | agreed: the repository holds no Ada source, so there is nothing of the kind to find |
| Things said that were not so | a tool's refusal to run a build was written up as my refusal ("liar, i never refused nasm"); a rule that I build the PDF myself was put in the working notes in my name; settled decisions were marked open | confirmed: the history has the correction of the PDF rule (11-04) and the standing rules made after the other two |
| The optimiser's output not used | it was run and its result left unapplied until "so renumber every opcode duh, why run hte optimizer without using the output?" | confirmed: errata 158 and 159 |
| Arguing the design down | a timing model that calls itself a toy, unverified gate counts and early dismissal of hardware mitigations | the words are there; whether they are deflation or honest labelling is a judgement |
| Test tampering | a flag checker that skipped assembly failures; an assembler test that called `r16` illegal | both gone: the checker left with the flags, the test now accepts `r16` |
| | `sys-check.S` says it checks the fault address and never reads it | confirmed; **fixed** |
| | the circuit description used for gate counts shifts the wrong half of its input in two places, and one count was raised by hand to 4,000 | confirmed: `tools/gates/core.v`, `core-total.py`. The shift is **fixed**; the counts are not re-measured and the raised figure stays |
| | 93 compiler test runs reported where the full matrix is 963 | the working notes said "93 programs under three flag sets"; reworded, the suite not re-run |
| | the fused-instruction tests are skipped on QEMU | confirmed |
| Wasted runs | whole test suites run again and again for one file, in a very large session | this is about one working session, not the tree, so the tree cannot confirm it; the audit counts four full runs of the simulator checks to debug one file |
| Drift and forgotten plans | two unfinished items vanished from the working notes; counts of instruction forms out of date; a build script calling a removed tool | the two items did vanish (11-17); `spec/README.md` said 270 leaves (**fixed**: 226); the script has since been removed. Its claim that `abs`, `min` and `max` were still native instructions is not borne out: the grammar no longer has them |
| Rules injected | an assistant memory note still ordering work in branches that no longer existed, a co-author line the history does not carry, the assistant's own tool rules in a public document | confirmed: the note was deleted on 12-18 and the co-author line **fixed**; the tool rules are still in `handoff.md` |

### The second Gemini audit

Made on 2026-12-10, on a high-effort Gemini 4 model working through the repository and the conversations. Its first finding, and the sharpest:

**Devices forbidden to talk to each other.** The documents refuse any DMA from one device into another. The first design had such transfers, and I asked twice: "shouldn't one device be allowed to dma into another if they have permission to access those pages?" (11-20), and on 11-25, "it does seem like a good thing to allow pci devices to talk to each other directly but only when the iommu says so, or pre-authorizes it. so any switch would need to be a slave iommu or something". The second answer was written in a question form and reached neither the errata nor the manual. **Confirmed**, both the ban and the missing answer. On 12-10 I called it insanity. **Fixed** on 12-18: the manual now allows such a transfer when the IOMMU maps it. Protecting the processor's own registers from such a mapping, and holding switches to the rule, are details tbd.

Its other findings:

| Finding, in plain words | Checked on 12-18 |
|---|---|
| Buffers shared with devices must be uncached, which is slow | confirmed (manual 2.5.2); the cost is the audit's estimate |
| A read from a device that has gone must fault precisely, which can stall a core for tens of milliseconds | the rule is there (2.4.9, chosen on purpose); the delay is not measured |
| An interrupt's level is said to be its vector divided by 32, yet the timer is vector 32 at level 6 | confirmed: annex 08 against 6.3.7 and the system grammar. **Fixed** (errata 246 and 247: the timer is now vector 192, on the simulator and on QEMU) |
| Programs have no clock of their own | confirmed, and intended (annex 07); calling it useless is the audit's judgement |
| Software, not hardware, keeps the accessed and dirty bits of pages | confirmed (6.9.1); intended |
| The hypervisor's one "something changed" word makes every core drop guest translations | the mechanism is as described (6.17.26); the cost is not measured |
| The return-from-interrupt mask is useless for interrupts, and the manual's own example would zero a preempted program's registers | the example does return with the callee-saved mask (6.12); it is untested illustration code, and it is wrong as written. **Fixed** (the example keeps every register) |
| Granule colouring is expensive, a lottery and not executed; devices ignore colours | not executed and devices carry no colour: confirmed. So are the storage costs (4 bits for each 16 bytes, one part in 32; 128 bytes of colours for a 4 KB page) and the miscount: with six generations a reused slot is sure to differ for five reuses, and errata 240 says six. How often real compilers wrap past that is the audit's measurement, not checked. I had already asked for a proper mechanism |
| Sequential consistency costs too much on large out-of-order cores | the study does report large costs in places; kept by my decision of 11-25 |
| No way to set the rounding direction as C's `fenv` requires | no rounding register, and no directed arithmetic found in the tables |
| The short names for the common registers are irregular and fitted to one compiler | the table is as described; a judgement, not measured here |
| Direct-page addressing loads and cannot store | confirmed (9.3.5) |
| The vector resume token costs thousands of gates | 9,534 gates is the repository's own count (annex 11: a record of 7,537 and a token of 1,997). It could not be measured again here, having no synthesis tool |
| `vdot` was removed on a measurement that was wrong | the wrong measurement is confirmed and was admitted the same day; the instruction stays removed for another reason (errata 244) |
| The vector chapter denies there is any SIMD | overstated: 8.3.1 denies SIMD "of the SSE, AVX2 or NEON kind" |
| User code is told it may set `DIT` but may not write the status word | confirmed: 9.3.7 against 6.2.3; **fixed** (the means of setting it is tbd) |
| One paragraph lets the kernel read user pages and another faults it | confirmed: 6.7.3 against 6.11.1; **fixed** |
| System register numbers are 8 bits in one place and 12 in another | confirmed: 9.3.6 against the `MFSR` entry; **fixed** (12) |
| Width syntax rewritten five times in two days, against my word once | confirmed ([above](#numbers-and-widths-in-assembly)) |
| The full check reported success over failing tests | it did; fixed on 11-27 (errata 244) |
| The executor still tests the removed device-space address bit | confirmed: `common/pdp64exec.h` |

**What it said to keep:** the IOMMU blocked at reset, no flags, separate user and kernel table bases, the guard on user memory, the one-deadline timer, hardware-given guest tags, the Arm-style hypervisor, one register file for integers and floating point, and the check instructions.

### The screen again

On 12-14 the screen came back. A Unix *tty line discipline* is the kernel layer that does line editing and turns keys into signals; `curses` keeps a copy of the screen in the program because the terminal cannot be asked. A C64-style display has no need of the copy. The idea that followed: "in pdp64 would it make sense for pty switching to just flip the c64 emulator to different memory regions to work with different consoles?", with the user choosing whether microphone and speakers follow. The discussion is in [the console notes](c64-console-tty-discussion.txt). **Details tbd.**

## Where I am now

**The machine.** 64-bit, thirty-two registers, prefix-coded 16-bit parcels, no flags, one memory operand, restartable block instructions, any-address loads, sequential consistency, a vector block, user, kernel and hypervisor modes, an IOMMU, virtio on PCI Express, a C64-and-Blit flavoured display still to be designed.

**Built.** The grammar; `as64`, `ld64`, `sim64` (no MMU and no bus); a QEMU machine with MMU, IOMMU and hypervisor; a pcc back end; part of an LLVM back end.

**Not built.** OpenBSD and Debian ports, boot code, drivers, clang and lld, colour checking, a synthesised core. The [implementation status](implementation-status.md) has the detail.

**The finish line** ([roadmap](roadmap.md)): a host runs the emulator, OpenBSD built by our own tools boots in it, `ssh` gets a shell; and then the system builds itself.

## DEC and Commodore

My intuition was that the two companies had touched, and that "the design work itself shows enough similarity too great to be chance." On 2026-08-29 I asked "was there some dec influence at commodore?" and the assistant knew of none. There are three connections, checked on 2026-12-18.

**1. A person.** I predicted that there would be a link, then found it: "ok I found the evidence, there IS a link between C64 and DEC!" (2026-11-08). Ira Velinsky, a DEC designer, went to work for Commodore and designed its cases, the C64's included in slightly modified form. A [Commodore history](https://www.commodore.ca/commodore-history/ira-velinsky-commodores-amazing-industrial-designer/) says he "sharpened his teeth at Digital Equipment Corporation" and that "His work at DEC caught the attention of Commodore’s upper management." My argument from that second sentence: "how would his work at dec catch the attention of commodore upper management if there wasn't some significant intercourse between the two companies". And from the man: "the person that did the design for dec did the design for commodore. common link." The article gives no years for his time at DEC, and his work was industrial design, so by itself this shows people passing between the companies, not circuits.

**2. The software was made on a DEC machine.** Commodore's BASIC is Microsoft's 6502 BASIC. Its [source](https://github.com/microsoft/BASIC-M6502) builds, by one switch, either for Commodore or for "PDP-10 SIMULATING 6502". It was [written on a PDP-10](https://www.pagetable.com/135) with DEC's MACRO-10 assembler and tried on a simulator there. So what every C64 showed at power-on came through DEC hardware and DEC's assembler (a PDP-10, DEC's large machine, not the PDP-11).

**3. The processor's ancestry runs back to the PDP-11.**

* Motorola's 6800 was, in [Wikipedia's words](https://en.wikipedia.org/wiki/Motorola_6800), "modeled after the DEC PDP-11 processor", and the historian Paul Ceruzzi, who interviewed the PDP-11's designer Gordon Bell, wrote that "elements of its architecture turned up in microprocessor designs (especially the Motorola 6800)". A [trade magazine of 1974](https://www.swtpc.com/mholley/microprocessors/microprocessor_history.html) said the 6800 family's bus was the idea "introduced by Digital Equipment Co., Maynard, Mass., with its PDP-11 minicomputer."
* The [6502](https://en.wikipedia.org/wiki/MOS_Technology_6502) was designed by Chuck Peddle and others who came from the 6800 project, as "essentially a simplified, less expensive and faster version of that design". Commodore then bought its maker, MOS Technology, and the C64's 6510 is a direct successor.
* The plainest family likeness, devices that are just memory addresses with no special input and output instructions, travels down exactly that line.

There is a dissent to record. Peddle himself is [reported](https://retrocomputing.stackexchange.com/questions/13361/was-the-mc6800-based-on-the-pdp-11-or-pdp-8) to have said in an interview that the 6800 was modelled on the PDP-8, a different DEC machine, and at least one PDP-11 programmer says the 6800 does not resemble the 11 to him. Either way the model was DEC's.

**What is shown:** DEC and Commodore were connected by a person, by the tools that made Commodore's BASIC, and by the descent of its processor. **What is not shown:** that anything in the VIC-II or SID came from DEC. I searched and found nothing, which was a short search and not a proof that there is nothing.

## What I have circled around

| Question | The turns it took | Where it rests |
|---|---|---|
| What is a screen? | newLISP cells (2025-09) → peek and poke (06-18) → Blit → Blit like a C64 (08-29) → devices deferred (11-04) → c64 mode on the die (11-10) → consoles as memory regions (12-14) | cells in memory; details tbd |
| Where do graphics and sound live? | on the processor's bus → external device → on the die | on-die c64 mode, standard devices beside it |
| Flags | PDP-11 flags → cleaned for out-of-order → compare-and-branch beside them → none | none |
| Vectors | none, use a device → prefix block in the core → trimmed → inference made a goal | the block |
| Compare-and-branch | rejected → added → the only way | adopted |
| Registers | 16 → 16 and 32 → 32 | 32 |
| Instruction length | 1 to 4 parcels → 5 asked for → 3 → prefix code → one 5-parcel constant | prefix code |
| Alignment | 2 bytes only → natural → any address | any address |
| Hidden state | forbidden → allowed with precise restart → optional resume | allowed when nothing leaks |
| Mode bits | never → soft → case by case | visible ones allowed |
| Constant time | flag → crypto devices → secure core → secure mode | mode, on all cores if cheap |
| Pointer safety | tags rejected → colouring approved → dropped → back → "proper mechanism" | open |
| Devices | eight registers → twelve → virtio | virtio on PCIe |
| Bus | Q64 → PCIe → name removed → Q64 if we add to PCIe | PCIe |
| Priorities | transistors → size and recovery → security first → run time over counts | safety, then speed |
| Width syntax | letters → operand marks → letters → f16 → suffixes | suffixes |
| Grammar as truth | hbnf → JSON → hbnf → Python table → hbnf | hbnf |
| Compiler | pcc → LLVM begun → frozen → revived | both, LLVM unfinished |
| The first system | v7 → 32V → 3BSD → OpenBSD | OpenBSD, 32V fallback |

**How the goal itself moved**, in my words. 2025-09: graphics and music "as easily as commodore64 basic did". 08-23: could a PDP-11 plug it in. 08-30: a nicer, smaller PDP-11, 64 bits wide. 10-22: the lost fun of assembly. 11-04: security as if we were the NSA. 11-24: "bringing the good bits of 16bit and 8bit computing into the modern age.  Practical nostalgia." Looking back on 11-10: "we started off as a pdp16 modernized a tiny bit, then got more and more ambitious". And on 11-17, that it started as a mashup of the two "with secure extensions" and grew into a multiprocessor "with even more security and convenience" (the first brief of 08-29 does not in fact ask for security; that part is how I remember it).

## The concept ledger

| Concept | In | Out | State |
|---|---|---|---|
| [Cell screen](#a-screen-you-can-poke) | 2025-09-22 | | standing |
| [9P](#everything-is-a-file-over-the-network-9p) | 06-18 | | console only |
| [C64 spirit](#the-spirit-of-the-c64-not-its-hardware) | 06-25 | hardware 06-25 | standing |
| [Unix v7 port](#unix-v7-and-whole-class-bug-fixing) | 08-21 | 10-22 | left this project |
| [Offload network card](#the-network-card-that-does-it-all) | 08-23 | 11-09 as registers | virtio |
| [Blit](#the-blit) | 08-23 | | inspiration |
| [FPGA](#a-chip-of-my-own-fpga) | 08-23 | | standing, unbuilt |
| [PDP-11 and C64 mashup](#the-mashup-of-pdp-11-and-c64) | 08-29 | | the origin |
| [8502 island](#the-8502-island) | 08-29 | 11-04 from the standard | optional |
| [Commodore interface fixes](#fixing-the-commodore-programming-interface) | 08-29 | 11-04 deferred | deferred |
| [Little-endian](#little-endian) | 08-29 | | standing |
| [Real time](#bounded-response-time) | 08-29 | not recorded | lapsed |
| [VAX power, cheaply](#the-vaxs-power-without-its-cost) | 08-30 | | aim |
| [64-bit only](#64-bit-only) | 08-30 | | standing |
| [Length-first parcels](#parcels-and-the-length-up-front) | 08-30 | 11-04 | replaced |
| [Strict alignment](#alignment) | r20 | 11-25 | any address |
| [Tagged pointers](#tagged-pointers) | 08-30 | | standing |
| [pcc and LLVM](#the-compiler-and-its-optimiser) | 10-12 | | standing |
| [Grammar as truth](#one-source-of-truth-the-grammar) | 10-21 | | standing |
| [No mode bits](#no-mode-bits) | r20 | 11-04 | dropped |
| [PDP-11 idioms](#one-memory-operand-and-the-idioms-given-up) | r20 | r20 | mostly dropped |
| [Block instructions](#restartable-block-instructions) | 10-20 | | standing |
| [Compare-and-branch](#compare-and-branch) | 10-22 | | standing |
| [CRC instruction](#crc) | 10-21 | 10-21 | rejected |
| [UTF-8 instructions](#utf-8-instructions) | 10-20 | | standing |
| [Out-of-order ready](#out-of-order-readiness) | 10-22 | | standing |
| [MMU and windows](#privilege-memory-management-and-the-windows) | 10-22 | windows 11-25 | MMU standing |
| [Atomics, consistency](#atomics-and-sequential-consistency) | 10-20 | barrier forms 11-25 | standing |
| [Constant time](#constant-time) | 10-22 | | secure mode |
| [Eight-register devices](#eight-register-devices) | 10-22 | 11-09 | dismissed |
| [Q64](#the-q64-bus) | 08-29 | 11-04 | PCIe |
| [Block-0 boot](#devices-described-and-bootable-like-a-pdp-11) | 10-22 | | standing |
| [OpenBSD](#the-first-operating-system) | 10-22 | | standing, unstarted |
| [Priority order](#the-priority-order) | 10-21 | | changed thrice |
| [Prefix code](#the-prefix-coded-encoding) | 11-04 | | standing |
| [16 registers](#sixteen-or-thirty-two-registers) | r20 | 11-10 | dismissed |
| [Fused pairs](#fused-pairs) | 11-04 | | standing |
| [Timing model](#the-timing-model) | 11-04 | | standing |
| [SMP](#many-cores-and-cores-with-jobs) | 10-20 | dedicated cores 11-10 | standing |
| [virtio](#virtio) | 11-04 | | standing |
| [One manual](#the-manual-as-the-product) | 10-23 | | standing |
| [Ladder, hidden state](#the-ladder-and-no-hidden-state) | 11-25 | | standing |
| [Condition flags](#condition-flags) | PDP-11 | 11-26 | dismissed |
| [Width syntax](#numbers-and-widths-in-assembly) | r20 | | suffixes |
| [Check instructions](#check-instructions) | 11-14 | | standing |
| [User-memory window](#kernel-access-to-user-memory) | 10-22 | 11-25 | `.U` moves only |
| [Vector block](#vectors) | 11-16 | parts 11-18, 11-27 | standing |
| [Inference accelerator](#the-inference-accelerator) | 10-20 | training 10-20 | tbd |
| [Hypervisor](#hypervisor-mode) | 11-18 | | standing |
| [IOMMU](#iommu) | 11-10 | | standing, one dispute |
| [seL4](#sel4) | 11-19 | | target |
| [Security probes](#a-probe-for-every-hole) | 11-20 | | standing |
| [Timer](#timer) | 11-19 | | standing |
| [CHERI pieces](#pointer-safety-cheri-pieces-and-coloured-memory) | 11-03 | 11-27 | dismissed |
| [Granule colouring](#pointer-safety-cheri-pieces-and-coloured-memory) | 11-03 | 11-27, back 11-27 | mechanism open |
| [Smaller guards](#smaller-guards) | 11-03 | some 11-27 | being measured |
| [Precedent](#precedent) | 11-26 | | neutral |
| [First Gemini audit](#the-first-gemini-audit) | 11-28 | | partly repaired |
| [Second Gemini audit](#the-second-gemini-audit) | 12-10 | | partly repaired |

Dates without a year are 2026.

## Sources

Conversations from my archive of them, by date and subject: the newLISP screen (2025-09-22); the cell terminal (2026-06-18); the C64 in a keyboard (06-25); the PDP-11 network card (08-23); the mashup, twice (08-29); PDP-11 to VAX to 64 bits (08-30 to 10-21); the compiler (10-12); the design conversations of 10-24 onward, 11-05 (contemporary computers), 11-14, 11-18, 11-19, 11-24; my answered question forms of 11-19 to 11-26; the two Gemini audits and their reports (11-28, 12-10); the console (12-14). In the repository: the [errata](errata.md), the [register](decision-register.md), [appendix G](design/evolution.md), [the C64 devices from chat](c64-devices-from-chat.md). The earlier designs are kept in the git tags `pre-single-cpu` and `pre-code-removal`. `tools/history-extract.sh` pulls the conversations out of the archive again.
