# Appendix B. Glossary

[← manual index](00-index.md)

**Terms the manual uses, collected in one place.** Each entry gives the plain meaning and, in brackets, the chapter or section where the manual deals with it. Terms for the instruction groups (the "escape" opcodes) are listed by name and opcode; the full encodings are in the instruction-set text [`pdp64-isa.md`](../pdp64-isa.md).

## B.1 Architecture and encoding<a id="id10671"></a>

| Term | Meaning |
|---|---|
| **pdp64** | the 64-bit extension of the PDP-11 this manual describes, as the PDP-11 extended the PDP-10's ideas down and the VAX extended the PDP-11 up (chapter 1) |
| **`binary16`, `binary32`, `binary64`** | the IEEE formats of 16, 32 and 64 bits; the suffixes `.f16`, `.f32` and `.f64` name them (`.f16` is `binary16`, not `bfloat16`), and the constants `f16(x)`, `f32(x)` and `f64(x)` write a value in them ([9.5.4](09-isa.md#id10513)) |
| **parcel** | a 16-bit unit of instruction encoding; an instruction is one to three parcels, two to six bytes, or five parcels for `MOV` of a 64-bit constant ([9.4](09-isa.md#id10502)) |
| **leaf** | a group of mnemonics with one form, selected by a prefix of the first parcel; a sub-opcode picks the mnemonic ([9.1](09-isa.md#id10470)) |
| **prefix** | the top 3 to 16 bits of the first parcel; the prefixes form a prefix code (no prefix begins another), so the first parcel matches at most one leaf and fixes the length of the instruction ([9.1](09-isa.md#id10470)) |
| **form** | the list of operand shapes of a leaf: how each operand is written in assembly and how many bits each part has ([9.1](09-isa.md#id10470)) |
| **sub-opcode** | the field after the prefix that selects one mnemonic of the leaf ([9.1](09-isa.md#id10470)) |
| **hot register** | one of the eight (3-bit field) or sixteen (4-bit field) most-used registers, which a register field of a one-parcel form names by an index into a table; the tables are part of the ABI ([9.4](09-isa.md#id10502), appendix C) |
| **fused instruction** | `MOVCALL`, `POPRET`, `POPMRET` or `MOV2`: one instruction for a pair that the compiler finds adjacent ([9.10](09-isa.md#id10551)) |
| **relaxation** | the linker's choice, after the sections are laid out, of the shortest form that reaches for a call or an address; on by default ([9.5](09-isa.md#id10509)) |
| **`CBCC`** | compare-and-branch on condition: compares a register with zero, an immediate or a second register and branches in one instruction, writing nothing; the integer conditional branch of a machine with no condition codes ([9.10](09-isa.md#id10551)) |
| **`FCBCC`** | the floating-point compare-and-branch: compares two binary64 (or, with the suffix `.f32`, binary32) registers and branches, with the words `uo` and `or` for the unordered case ([9.10.8](09-isa.md#id10559)) |
| **`ROR.s32`** | rotate right by an immediate, 32-bit, sign-extended result (`ror.s32 r1, $5, r2`) |
| **`SOB`** | subtract one and branch, either direction ([9.10](09-isa.md#id10551)) |
| **`MCPY`, `MMOV`, `MSET`, `MCMP`, `MSCN`, `MSCNN`** | the block operations: copy, move (overlap-safe), fill, compare, scan for a byte, scan for the first byte not equal; progress is held in registers so a fault restarts for free ([9.11](09-isa.md#id10562)) |
| **`MVAL`** | block scan of valid UTF-8, one of the string instructions of the same family ([9.9](09-isa.md#id10543)) |
| **`PUSHM`, `POPM`** | push and pop a register set named by a mask; the useful half of the VAX's `CALLS` without the frame ([9.11](09-isa.md#id10562)) |
| **`JMPI`, `CALLI`** | jump and call through a memory word; the only deferred forms, used for PLT stubs and imports ([9.10](09-isa.md#id10551), [9.16](09-isa.md#id10586)) |
| **`JTAG`, `TAGOP`** | multiway dispatch on a pointer's low tag bits, and the tag-branch group ([9.10](09-isa.md#id10551)) |
| **`LPAD`** | marks a legal target of an indirect jump or call; optional in ABI version 1 (appendix [A.1](appendix-a-improvements.md#id10645)) |
| **`CLMUL`** | carry-less multiply, the primitive under every CRC and Galois-field operation ([9.9](09-isa.md#id10543)) |
| **`XNORPOP`, `POPCNT`** | bit-population instructions used by binary operations and bitsets ([8.5](08-vectors.md#id10462)) |
| **`SETCC`** | compare two values and set a register to 0 or 1: a comparison used as a value, and the carry of an addition (`SETLO`) ([9.7.5](09-isa.md#id10533)) |
| **`DP`** | the direct pointer: in user mode it is the thread pointer, in kernel mode the per-CPU pointer; a descendant of the 6502's zero page ([9.3](09-isa.md#id10491), [9.16](09-isa.md#id10586)) |
| **`PSW`** | the processor status word: trace bit, mode, priority and the guard bit ([6.2](06-kernel.md#id10254)) |
| **`N Z V C`** | the PDP-11's four condition codes: negative, zero, overflow, carry; the pdp64 has none ([9.3.4](09-isa.md#id10496)) |
| **canonical address** | a 64-bit address whose bits from 59 down to the top bit of the virtual address (bit 38, 47 or 56 with three, four or five levels) equal that bit; any other value faults, and bits 63 to 60 are the colour of the pointer, which translation ignores ([6.6](06-kernel.md#id10283), [6.8](06-kernel.md#id10295)) |
| **colour, granule** | a granule is 16 bytes of memory; its colour is a 4-bit number kept beside it, and a pointer carries the same four bits in bits 63 to 60; a load or a store whose pointer colour differs from the granule's faults ([6.8](06-kernel.md#id10295)) |
| **`lowtag`** | a type tag stored in the low bits of a pointer, free because objects are quad-aligned (instruction-set text, section [6.2](06-kernel.md#id10254); not otherwise used in this manual) |
| **SWAR** | SIMD within a register: using one wide scalar register as several narrow lanes through masking and carry-aware arithmetic (instruction-set text, glossary; the manual's bit and byte instructions of [9.9](09-isa.md#id10543) make it effective) |
| **`FPSR`** | the sticky floating-point exception flag register, read and written by `FSFLAGS` ([9.12](09-isa.md#id10570)) |

## B.2 Memory, protection and the kernel<a id="id10672"></a>

| Term | Meaning |
|---|---|
| **`MT`** | memory type, a two-bit page attribute: normal cached 0, normal uncached 1, device weakly ordered 2, device strongly ordered 3; the larger the number, the stricter; a plain access that is not aligned to its size faults on type 3 only ([2.3](02-bus.md#id10058), [6.7](06-kernel.md#id10288), [9.6.6](09-isa.md#id10524)) |
| **strongly ordered** | the device memory type (3): every access goes to the device in the order written, one at a time and never combined, so an access that is not aligned to its size takes the misalignment fault instead of becoming two ([9.6.6](09-isa.md#id10524)) |
| **`ASID`** | address space identifier: tags translation-buffer entries so a context switch flushes nothing ([6.9](06-kernel.md#id10310)) |
| **`G` bit** | global: a translation-buffer entry that ignores the `ASID` ([6.9](06-kernel.md#id10310)) |
| **TLB** | translation lookaside buffer: the cache of page-table entries; `TLBI` invalidates one, `TLBIA` all, `TLBSYNC` waits for other cores ([7.9](07-smp.md#id10421)) |
| **`MMUCTL`** | the register that enables translation and sets the table base ([6.5](06-kernel.md#id10280), [6.9](06-kernel.md#id10310)) |
| **virtual address, physical address** | the number a program uses, and the number the memory answers to; the page tables translate one into the other ([6.6](06-kernel.md#id10283)) |
| **page, frame, page table** | a 4 KB piece of virtual space, a 4 KB piece of physical memory, and the tree of tables of 512 entries that says which frame holds which page ([6.6](06-kernel.md#id10283)) |
| **PTE** | page-table entry: one 64-bit word with the valid, permission, accessed, dirty, global and memory-type bits and the physical page number ([6.7](06-kernel.md#id10288)) |
| **leaf, pointer** | the two kinds of page-table entry: one that maps a page (`R`, `W` or `X` set) and one that points to the next table ([6.7](06-kernel.md#id10288)) |
| **`KT11`, `PAR`, `PDR`** | the PDP-11's memory-management unit, with eight pairs of page address and page descriptor registers for each mode ([6.1](06-kernel.md#id10253), [6.6](06-kernel.md#id10283)) |
| **`EPC`, `EPSW`, `EVA`, `ECAUSE`** | the registers that exception entry writes: where to resume, the old status word, the faulting address, the vector number ([6.3](06-kernel.md#id10262)) |
| **`VBR`** | the vector base register: where the table of 512 eight-byte entries begins ([6.3](06-kernel.md#id10262)) |
| **`ISYNC`** | makes earlier writes to system registers take effect: wait for earlier instructions, discard later ones, fetch again ([6.5](06-kernel.md#id10280)) |
| **`MFSR`, `MTSR`** | move from and to a system register, by number ([6.5](06-kernel.md#id10280)) |
| **software-managed `A`, `D`** | accessed and dirty bits set by the kernel's page-fault handler, never by the walker ([6.9](06-kernel.md#id10310)) |
| **shootdown** | removing a stale translation from the buffers of other cores; on the pdp64 `TLBI` broadcasts and `TLBSYNC` waits ([6.9](06-kernel.md#id10310)) |
| **walker** | the hardware that reads page-table entries on a translation-buffer miss ([6.6](06-kernel.md#id10283)) |
| **`PROBER` / `PROBEW`** | test whether an address is readable or writable in a given mode without faulting ([6.11](06-kernel.md#id10321), [6.14](06-kernel.md#id10331)) |
| **PIE** | position-independent executable: loadable at any address; costs nothing here ([9.16](09-isa.md#id10586)) |
| **GOT, PLT** | global offset table and procedure linkage table: the indirection that lets position-independent code reach imported symbols ([9.16](09-isa.md#id10586)) |
| **ABI** | application binary interface: calling convention, register use, data layout; version 1 is given in appendix C |
| **trap, exception, interrupt** | a deliberate entry (`TRAP $n`), a fault raised by an instruction, and a signal from a device; all enter through the vector table ([6.3](06-kernel.md#id10262)) |
| **precise fault** | a fault after which every earlier instruction has completed and no later one has changed state ([6.4](06-kernel.md#id10276)) |
| **`SPL`** | set the interrupt priority level ([6.3](06-kernel.md#id10262)) |
| **`WFE`, `SEV`** | wait for an event and send an event: the idle and wake-up pair ([7.10](07-smp.md#id10426)) |
| **`FENCE`** | orders memory accesses; owed to devices and to other cores ([2.8](02-bus.md#id10098), [7.5](07-smp.md#id10395)) |
| **`ATOM`, monitor** | the atomic operations, built on a reservation monitor as in AXI and ARM, not a locked bus cycle ([7.4](07-smp.md#id10386)) |
| **SMP** | symmetric multiprocessing: several identical cores sharing memory (chapter 7) |
| **core class** | the read-only register of each core that gives its class and capacity, so that software can tell an in-order core from an out-of-order one ([7.11.1](07-smp.md#id10432)) |
| **secure mode** | the mode of a core in which every timing channel is removed (every instruction and cache fetch takes a time independent of its data), with private cache lines and no periodic tick; on every core or on one secure core, by the rule of [7.11.3](07-smp.md#id10434) |
| **coherence, snooping MSI** | the protocol that keeps each core's cache consistent with the others; snooping means each cache watches the bus; MSI is its three states (modified, shared, invalid) ([7.6](07-smp.md#id10405)) |
| **sequential consistency** | the memory model in which all cores see all accesses in one order; the pdp64 declares it ([7.5](07-smp.md#id10395)) |
| **hypervisor** | a small kernel whose programs are whole operating systems; it runs at the hypervisor level, `H` = 1 ([6.15](06-kernel.md#id10339), [6.17.3](06-kernel.md#id10344)) |
| **guest, host** | a guest is an operating system that runs under a hypervisor as if it owned the machine; the host is the real machine ([6.15](06-kernel.md#id10339)) |
| **`H`** | the state bit, outside the status word, that says the hypervisor is running ([6.17.3](06-kernel.md#id10344)) |
| **`HVE`** | the strap, fixed by the machine, that says it has a hypervisor mode; with it clear `H` is always 0 ([6.17.3](06-kernel.md#id10344)) |
| **exit** | the event by which a guest stops and the hypervisor starts: a trapped instruction, a hypercall, an interrupt or a fault in stage 2; `HEXITR` says which ([6.17.14](06-kernel.md#id10355)) |
| **hypercall** | a `TRAP` number routed to the hypervisor by the trap-control register; the guest's system call to the hypervisor ([6.17.11](06-kernel.md#id10352)) |
| **world switch** | the exit of one guest and the entry of the next, with the hypervisor saving and loading the guest's state between them ([6.17.20](06-kernel.md#id10361)) |
| **`GENTER`** | `GENTER $mask` enters a guest from the hypervisor; the mask names the registers it keeps ([6.17.17](06-kernel.md#id10358), [6.17.18](06-kernel.md#id10359)) |
| **stage 1, stage 2** | the guest's own page tables, and the hypervisor's tables that turn a guest-physical address into a real one ([6.17.21](06-kernel.md#id10362)) |
| **guest tag** | the 16-bit number, allocated by the hardware, that marks the translation-buffer entries of one guest ([6.17.22](06-kernel.md#id10363)) |
| **arena** | the one run of real pages in which the hypervisor keeps its stage-2 tables, so that the hardware knows when a table has changed ([6.17.26](06-kernel.md#id10367)) |
| **epoch word** | the word in memory that a core adds one to when it has changed the arena, and that other cores read at entry to a guest ([6.17.26](06-kernel.md#id10367)) |

## B.3 The bus, devices and boot<a id="id10673"></a>

| Term | Meaning |
|---|---|
| **Unibus, Q-bus** | the PDP-11's buses; PCI Express keeps their programming model, with devices in the address space ([2.3](02-bus.md#id10058)) |
| **`DATIP` / `DATO`** | Unibus and Q-bus transaction types forming a locked read-modify-write ([2.10](02-bus.md#id10106)) |
| **window** | a region of the physical address space that a device's base-address register describes, a whole number of pages, found by enumeration ([2.4](02-bus.md#id10066), [5.3](05-drivers.md#id10204)) |
| **root complex** | the root of the PCI Express bus: it enumerates the functions, assigns their windows, and reports arrivals and departures ([2.4](02-bus.md#id10066)) |
| **bridge** | a function that is itself a bus: it presents the functions behind it, so arbitrary buses (PCI Express, USB) can be connected to the bus and enumerated to any depth ([2.4.3](02-bus.md#id10069)) |
| **MMIO** | memory-mapped input/output: device registers reached by ordinary loads and stores ([5.3](05-drivers.md#id10204)) |
| **DMA** | direct memory access: a device moving data to or from memory without the processor ([5.10](05-drivers.md#id10242)) |
| **virtqueue, descriptor, available ring, used ring, doorbell** | the common device protocol: a table of 16-byte descriptors in memory, a ring in which the driver offers chains, a ring in which the device returns them, and a write that tells the device to look ([5.4](05-drivers.md#id10211)) |
| **`device_status`** | the common-configuration field through which the driver and the device handshake; writing zero resets the device ([5.4](05-drivers.md#id10211), [5.5](05-drivers.md#id10217)) |
| **virtio** | a standard family of devices of the same queue-and-descriptor shape, the pdp64's device interface ([5.4](05-drivers.md#id10211)) |
| **virtio-blk** | the standard disk: a virtqueue of read, write and flush requests ([5.6.1](05-drivers.md#id10224), [5.6.2](05-drivers.md#id10225)) |
| **NVMe, SCSI, ATA, SATA** | storage interfaces, each a command queue in memory and a doorbell, which is the same device pattern ([5.4](05-drivers.md#id10211)); an NVMe device may be attached as any PCI Express device may, but the standard disk is virtio-blk |
| **driver, strategy routine, device switch, probe, attach** | the kernel code for one kind of device; the routine that queues one block transfer; the table of such routines indexed by the major device number (`bdevsw`, `cdevsw`); the routines that test whether a device is present and set it up ([5.1](05-drivers.md#id10201), [5.5](05-drivers.md#id10217)) |
| **`INIT` and `READY`** | the PDP-11 CSR's reset command and done bit; on the pdp64 the `device_status` handshake ([5.5](05-drivers.md#id10217)) |
| **softc, `cfattach`** | OpenBSD's per-device structure and the table of a driver's `match` and `attach` functions ([5.13](05-drivers.md#id10250)) |
| **HDMI transmitter** | the chip that takes a pixel stream and does the link protocol; the pdp64 side is a pixel generator and registers ([3.10](03-graphics.md#id10139)) |
| **Blit** | Rob Pike's bit-mapped windowing terminal: an 8 MHz Motorola 68000 machine that received downloaded code, characters and editing messages from its host over a serial line and drew every pixel itself (its description as a precursor of the X11 protocol and of NeWS is stated by no source read ; the lineage the sources confirm runs from its `mux` to 8½ and `rio`); a framebuffer in the address space and a bit-block-transfer operation, done in software, that moves rectangles of pixels; with the C64, one of the two machines the pdp64's terminal is based on ([3.1](03-graphics.md#id10123)) |
| **blitter, raster operation** | a device that copies and combines rectangles of pixels; the raster operation says how source and destination combine ([3.8](03-graphics.md#id10135)) |
| **scanout, tearing, double buffering** | the display reading the picture out of memory row by row at a fixed rate; the seam where a picture changed during the reading shows old above and new below; drawing the next frame in a hidden second picture and swapping at the vertical blank ([3.15](03-graphics.md#id10156)) |
| **glyph map, glyph atlas** | a table of slots each holding the picture of one glyph, filled by a TrueType engine ([3.9](03-graphics.md#id10137)); the GPU form is one texture holding every glyph the screen uses ([3.7](03-graphics.md#id10133)) |
| **rio, NeWS** | Plan 9's window system, in which each window is a private screen served as files, a descendant of the Blit's `mux` through 8½; and Sun's window server that programs downloaded from the host could extend ([3.18](03-graphics.md#id10166)) |
| **mixer, ring buffer, underrun** | the program that sums the sample streams of several programs into one after converting their rates and formats; the circular buffer the sound device reads at the converter's clock; the reader reaching samples not yet written, audio's tear ([3.17](03-graphics.md#id10164)) |
| **GPU, shader** | a graphics processing unit, thousands of simple lanes; a shader is a small program it runs for every vertex or every pixel ([3.6](03-graphics.md#id10131)) |
| **bootstrap, boot ROM, block 0** | the program that loads programs; the ROM in the controller chip that reads the first block of the boot device into memory and jumps to it; that first 512-byte block ([4.1](04-boot.md#id10169), [4.4](04-boot.md#id10177)) |
| **BIOS** | the PC's firmware: bring-up and self-test, the first sector, a library of services called by software interrupt, and setup; the pdp64's "BIOS" is its boot ROM and monitor, with no resident services; open source ([4.2](04-boot.md#id10170), [4.3](04-boot.md#id10172)) |
| **first stage, second stage, `installboot`** | the program in block 0, which carries a list of where the next program lies; the C program that reads the label and the file system and loads `/bsd`; the tool that writes the first stage and its list ([4.3](04-boot.md#id10172), [4.5](04-boot.md#id10179), [4.6](04-boot.md#id10185)) |
| **partition, MBR, protective MBR** | a named region of a disk; the PC's first sector, with 446 bytes of boot code, a four-entry table and `0xAA55`; the MBR of a GPT disk, with one entry of type `0xEE` covering the disk ([4.2](04-boot.md#id10170), [4.5](04-boot.md#id10179)) |
| **GPT, disk label** | the GUID partition table wrapped around the disk's own label so other systems see the disk is in use; the BSD label that names the root, swap and other partitions inside one partition ([4.2](04-boot.md#id10170), [4.5](04-boot.md#id10179)) |
| **boot-information block** | the structure whose address the second stage passes in `r1`: memory ranges, cores, the root complex, the boot device, the console, the screen, the command line ([4.6](04-boot.md#id10185)) |
| **UEFI, PE/COFF, shim** | the PC's later firmware standard, which runs a loader file of the PE/COFF format and offers it boot services; not used by the pdp64; a shim is the small program that would offer those services over virtio to an existing loader ([4.2](04-boot.md#id10170), [4.9](04-boot.md#id10193)) |
| **`ODT`, monitor** | the PDP-11's console debugger; the ROM's console program for examine, deposit, load and start ([4.1](04-boot.md#id10169)) |
| **INIT, START-UP, spin table, hart** | x86's signals that start another core; ARM's table the waiting cores poll; RISC-V's word for a core; the pdp64 writes a start register instead ([4.7](04-boot.md#id10189)) |
| **APL, K** | array languages whose primitives work on whole arrays; one primitive maps to one descriptor ([8.5](08-vectors.md#id10462)) |

## B.4 Process and sources<a id="id10674"></a>

| Term | Meaning |
|---|---|
| **fair corpus** | the 827 or 841 C files that every back end compiles, used for all size comparisons ([1.7](01-introduction.md#id10044)) |
| **`pcc`** | the portable C compiler the project extends to emit pdp64 code ([1.7](01-introduction.md#id10044)) |
| **`sim64`, QEMU** | the instruction-set simulator and the full-system emulator the tests run on ([1.8](01-introduction.md#id10049), [10.5](10-conclusion.md#id10639); not otherwise described in this manual) |
| **Impact** | the line ending each decision's commentary: effect on the kernel, on the compiler and on the hardware layout (index) |
