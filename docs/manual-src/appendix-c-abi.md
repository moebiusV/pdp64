# Appendix [[chap:id03004|n]]. The ABI, version 1

[← manual index](00-index.md)

**The application binary interface fixes how compiled code, the linker and the operating system agree: the sizes of types, which registers carry arguments and results, who saves what, how the stack looks, and how position-independent code reaches its data.** These are decided choices (section [[ref:id10586-position-independent-code]] states what the instruction set makes cheap). The source is [`abi.md`](../abi.md); the compiler, the assembler and the linker follow it, and the version number allows a later change without breaking old binaries; in version 1 `long double` is `double`.

## [[sec:id10675-conventions]] The conventions


| | |
|---|---|
| Data model | LP64: `char` 8, `short` 16, `int` 32, `long` 64, `long long` 64, pointers 64. Little-endian. `char` is signed. `long double` is `double`. |
| Alignment | natural, for the layout of types; the stack pointer is a multiple of **8** at all times (`PUSHX` and `POPX` fault on a stack pointer that is not, and the calling sequence keeps it so). A plain load or store works at any address, so a packed structure is read with plain loads; the atomics need natural alignment; the 2-byte parcel alignment is for instructions. No 16-byte alignment: no type or register is wider than a quad. |
| Registers | `R0`-`R5` arguments, `R0` (and `R1`) results, `R0`-`R7`, `R12` and `R16`-`R23` caller-saved; `R8`-`R11`, `R15` and `R24`-`R31` callee-saved; `R12` scratch of the linker and of the assembler's expansions; `R13` frame pointer (callee-saved, optional); `R14` stack pointer. |
| Floating point | `binary64` in a general register, `binary32` in the low 32 bits sign-extended (ISA 2.3); passed and returned exactly like integers. |
| Arguments | in order in `R0`-`R5` (a struct of up to 16 bytes takes one or two consecutive, as many as needed); the rest pushed right to left, each in an 8-byte slot (a larger struct in as many slots as it needs, by value). |
| Results | `R0`; `R0:R1` for a 128-bit pair or a struct up to 16 bytes; a larger struct through a hidden pointer passed in `R0` (the arguments then start at `R1`), and returned in `R0`. |
| Calls | `CALL`/`CALLI` push the return address; `RET` pops it. The caller removes stack arguments. |
| Varargs | the callee stores `R0`-`R5` in a save area directly below the stack arguments; `va_list` is a pointer into the area, then on into the stack arguments. One area suffices because floats use the same registers. |
| Red zone | none (version 1). |
| Symbols | no leading underscore. |
| Landing pads | off in version 1; the assembler provides `.lpad`. |
| PIC | globals through `d(PC)`; imported symbols through `MOV got(PC),Rd`; calls to imports through `CALLI got(PC)`; TLS local-exec `MOV off(DP),Rd`. |


## [[sec:id10676-variadic-calls]] Variadic calls

In a call to a function declared with `...`, every argument goes in an 8-byte slot, in order: slots 0-5 are `r0`-`r5`, later slots are on the stack. A
structure of any size is passed by value in consecutive slots and may split between `r5` and the stack. A variadic callee leaves its named parameters in
their slots (`fp+16+8k`) and `va_start` is the address after the last named slot; `va_list` is a `char *` and `va_copy` is assignment. The prologue pops the
return address, pushes `r5`..`r0` and pushes the return address again, so the register save area is contiguous with the stack arguments.

## [[sec:id10677-hot-register-tables]] The hot-register tables

**[[sec2:id10678-abi-one-parcel-form-register-index]]** In a one-parcel form a 3-bit register field is an index into a table of the eight hottest registers, and a 4-bit field is an index into a table of the sixteen hottest. The tables are part of the ABI, because the encoding depends on them and the compiler's register allocator prefers the hot registers.

| 3-bit table (index 0 to 7) | 4-bit table (index 0 to 15) |
|---|---|
| `R0 R1 R8 R2 SP R3 R9 R10` | `R0 R1 R8 R2 SP R3 R9 R10 R11 R4 R15 R5 R24 R25 R26 R6` |

**[[sec2:id10679-three-bit-table-covers-most-register-uses]]** The 3-bit table covers 90.8% of the register uses of the compiled corpus. `MOV2` takes only registers of the 3-bit table. A different allocation changes the sizes and not the correctness; the measured effect of preferring the hot registers in the allocator is at most 0.03%. (estimated)

**[[sec2:id10680-register-index-beyond-a-table]]** A register index beyond a table is an illegal instruction.

## [[sec:id10681-register-save-masks-and-the-registers]] The register-save masks and the registers above R15

**[[sec2:id10682-pushm-popm-and-popmret-name]]** `PUSHM`, `POPM` and `POPMRET` name registers by bit: bit n is `R`n. The mask is 32 bits, carried in 8, 16, 24 or 32 bits by the length of the form. The 8-bit mask of `POPMRET` is scaled by 256 and names `R8` to `R15`, so a save of `R24` to `R31` is not fused with its return.
**[[sec2:id10683-abi-r16-to-r31-are-ordinary]]** `R16` to `R31` are ordinary registers to the hardware; `R24`, `R25` and `R26` are among the sixteen hot registers. `R16` to `R23` are caller-saved scratch and `R24` to `R31` are callee-saved, so the callee-saved set is `R8` to `R11`, `R13`, `R15` and `R24` to `R31`.

**[[sec2:id10684-mask-of-a-return]]** The mask of a return to a lesser mode (`RTI`, `RTT`, `GENTER`; [[ref:id10271-mask-is-32-bits-bit]]) has the layout of [[ref:id10682-pushm-popm-and-popmret-name]], bit n for `Rn`, with bit 14 naming the vector registers and the floating-point flags. The default mask of a system-call return is `RTIMASK_SYSCALL`: `R0`, the result, and the callee-saved registers; a call that returns two words adds `R1`.
