# [[chap:id01002|n]]. The bus

[← manual index](00-index.md)

**The processor reaches the world through one bus, PCI Express (backward compatible, so an ordinary card works on it unchanged) with convenience and security circuitry added; every standard device is a virtio device (the disk is virtio-blk) or a USB controller, and any other PCI Express device may be attached, all found by PCI Express enumeration; every transfer of data is a descriptor in a queue in memory that the device carries out and marks done.**

The chapter starts from the Unibus of the PDP-11 and explains each later idea by contrast with it: the PCI Express link, the configuration space, base-address registers, bus-mastering DMA, message-signalled interrupts, virtio and the IOMMU. Between the PDP-11 and the pdp64 it names the intermediate steps that changed the idea (the Q-bus, the VAX interconnect, PCI, PCI Express, virtio), each with the one thing it contributed; section [[ref:id10053-bus-what-you-already-know]] gives the route in a table, and each commentary repeats the part of it that concerns its topic. The numbered statements are the rules; the rest is explanation. A fact about PCI Express or virtio that could not be checked on this machine is marked *unverified* and listed in section [[ref:id10122-bus-what-was-checked]]; the facts about the Q-bus were checked against DEC handbooks (section [[ref:id10122-bus-what-was-checked]]). How a driver talks to a device, the virtio transport and the default devices are in chapter [[chap:id01005|n]]; interrupts and modes are chapter [[chap:id01006|n]]; the other cores are chapter [[chap:id01007|n]].

A term is defined where it first appears, as the technical word followed by a plain restatement. The boxes-and-arrows figures are the kind a textbook draws for a linked list: a box is a piece of memory, an arrow is an address stored in it. Code blocks are pseudocode (C-like; `mmio_read16(address)` and the like are ordinary loads and stores to a device register, section [[ref:id10058-address-space]]); the PDP-11 assembly is quoted from a 2.11BSD driver or written in its style.

## [[sec:id10053-bus-what-you-already-know]] What you already know: the Unibus

A PDP-11 reaches everything outside the processor over its **bus** (a set of shared wires that every part of the machine hangs on), the Unibus. Four ideas of it matter here, because each later idea in this chapter keeps or replaces one of them.

**Registers at fixed addresses.** The Unibus has 18 address lines, so 256 KB of **address space** (the set of numbers that name locations). The top 8 KB of it is the **I/O page** (the region where devices, not memory, answer). A device is a handful of 16-bit **registers** (small storage cells in the device that the processor can read or write) at addresses that were set by switches on the card. Nothing tells the processor what is plugged in. 2.11BSD's standalone boot code has the RK11 at `0o177400` written into it (`pdpstand/rk.c`), and the kernel's autoconfiguration has a probe routine per device that pokes the controller (`rkprobe` in `autoconfig/rkauto.c` writes a drive reset with interrupt enable and returns `ACP_IFINTR`, a flag meaning "present if it interrupts"). A driver is written against a C structure laid over those addresses; this is the whole of 2.11BSD's declaration for the RK05 disk controller (`rkreg.h`):

```
struct rkdevice {
        short   rkds;   /* drive status        */
        short   rker;   /* error bits          */
        short   rkcs;   /* control and status  */
        short   rkwc;   /* word count          */
        caddr_t rkba;   /* bus address         */
        short   rkda;   /* disk address        */
};
```

![[[fig:id10054-fig-unibus-address-space|hide]]The Unibus: address space and the registers of a disk](figures/bus-unibus.svg)

**The CSR convention.** Most devices have a **CSR** (control and status register: one word whose bits both command the device and report on it). The RK11's has GO in bit 0 (do it now), READY in bit 7 (the device is idle and may be given work), IDE in bit 6 (interrupt on done enable) and ERROR in bit 15 (`rkreg.h`: `RKCS_GO` 0o1, `RKCS_RDY` 0o200, `RKCS_IDE` 0o100, `RKCS_ERR` 0o100000). The console serial line has the same shape: its status register is at `0o177560` in `pdp/cons.c`, with a **DBR** (data buffer register: the word the data passes through) beside it, `dlrbuf`; the line printer has `lpcs` and `lpdb` (`pdpuba/lp.c`).

**DMA.** To move a block, the processor does not copy words: it writes the memory address into a register (`rkba`), a negative count into another (`rkwc`), the disk address into a third and then GO. The controller becomes a **bus master** (a part that is allowed to start transfers itself, not only answer them) and **DMA** (direct memory access: moving data between a device and memory without the processor's help) does the copying, requesting the bus by **NPR** (non-processor request: the Unibus line a device raises to be given the bus for a data transfer at once, at a priority above every interrupt). The 18-bit bus address was too narrow once memory grew, and a **map register** (a table entry that translates a device's address to a memory address) appears in 2.11BSD as the UNIBUS map: `struct ubmap` (two 16-bit words per register) at `0o170200`, allocated by `mapalloc` (`h/uba.h`, `pdp/machdep.c`). It is the ancestor of the IOMMU of section [[ref:id10110-iommu-a-page-table-per-device]].

**Interrupts.** A device that wants attention asserts one of four **BR** lines (bus request, levels 4 to 7: the priority at which it wishes to interrupt; `br4` to `br7` in 2.11BSD's `pdp/scb.s`); when the processor's priority is lower, it grants the bus, and the device places its own **interrupt vector** (the address of a pair of words, new program counter and new status word, that the processor loads) on the data lines. The vector too was set by switches on the card; the RK11's is `0o220` at level 5 (`DEVTRAP(220, rkintr, br5)` in `pdp/scb.s`). The interrupt routine returns with `RTI` (return from interrupt). A driver that does not want interrupts **polls** (reads the status register again and again until the bit it wants changes).

Here is the RK11 driver in the two styles, both real or in the style of the real code. The interrupt-driven start, from 2.11BSD `pdpuba/rk.c`:

```
rkaddr->rkda = (dn << 13) | (cn << 4) | sn;     /* disk address     */
rkaddr->rkba = bp->b_un.b_addr;                  /* where in memory  */
rkaddr->rkwc = -(bp->b_bcount >> 1);             /* words, negative  */
com = ((bp->b_xmem & 3) << 4) | RKCS_IDE | RKCS_GO;
com |= (bp->b_flags & B_READ) ? RKCS_RCOM : RKCS_WCOM;
rkaddr->rkcs = com;                              /* go; return; rkintr() runs when done */
```

and the same command polled, in PDP-11 assembly (the registers are at `0o177400` plus the structure's offsets: `rkds` 0, `rker` 2, `rkcs` 4, `rkwc` 6, `rkba` 0o10, `rkda` 0o12; `RCOM` is `RKCS_RCOM`, 0o4):

```
        MOV  #<disk address>, @#177412     ; RKDA
        MOV  #<buffer>,       @#177410     ; RKBA
        MOV  #-256.,          @#177406     ; RKWC: 256 words, negative
        MOV  #RCOM+GO,        @#177404     ; RKCS: read, go, no interrupt enable
1$:     TSTB @#177404                      ; bit 7 of the low byte is READY
        BPL  1$                            ; plus means not yet: look again
        TST  @#177404                      ; bit 15 is ERROR
        BMI  error
```

The processor knows the register layout, loads each register, waits, and knows the meaning of every bit of that one device. A device with different registers needs a new driver. The rest of the chapter is the answer the pdp64 adopts: every device has the same shape.

Gone in the pdp64: the fixed I/O page, the switches, the vectors on the data lines, the bus request levels, and the single shared set of wires (with it the locked read-modify-write `DATIP`/`DATO`, section [[ref:id10106-atomics-on-the-bus]]). Kept: devices are locations in the one address space, reached by ordinary loads and stores with no I/O instructions ([[ref:id10061-devices-live-in-the-ordinary]]); the device moves its own data by DMA; the interrupt says only "look at the device"; polling stays allowed ([[ref:id10085-driver-may-mask-a-device]]).

**The Q-bus, the Unibus's lower-cost sibling.** DEC made a second PDP-11 bus, the **Q-bus**, which gives a driver the same programming model: registers in an I/O page, interrupt vectors, the BR priority levels. DEC's own handbooks call it the **LSI-11 bus**; the word "Qbus" appears in the Micro/PDP-11 Handbook (MH, p. 11, 1983-84) and the 22-bit backplane layout is labelled "Q22 format" there (MH, p. 28). Sources, cited by printed page: BH is DEC's *PDP-11 Bus Handbook* (1979), MH is the *Micro/PDP-11 Handbook* (EB-24944-18, 1983-84), LH is the *LSI-11 Processor Handbook* (1975-76), all scans on bitsavers.org (section [[ref:id10122-bus-what-was-checked]]). 2.11BSD's `intro(4)` says its autoconfiguration probes for a device "on either the UNIBUS (or Q-bus)", and 2.11BSD has Q-bus drivers such as `qe` (the DEQNA Ethernet interface). The I/O page is checked: the Unibus reserves "the top 4,096 word locations" (8 KB) for device registers (BH p. 7), and on the Q-bus the master asserts a line, `BBS7` ("bank 7 select"), when the address is in "the I/O page (the upper 4K address space)", and a device decodes `BBS7` with the thirteen low address bits and ignores the high ones (BH pp. 107-108). Interrupts keep the Unibus model: a device that wins the acknowledge puts its vector on the bus, and the vector is the first of a pair of words, a new PC and a new status word, below location 1000 octal (BH pp. 117-121); there are four request levels, `BIRQ4` to `BIRQ7`, but only the 11/23 class of processor tells them apart, while the 11/03 class "treats all interrupts as level 4" (BH p. 118).

What differs is below the driver. The Q-bus **multiplexes** address and data: "16 multiplexed data/address lines" (LH p. 1-3), `BDAL<15:00>`, carry the address first and the data after it, 38 lines in all for the processor, memory and devices (BH p. 97), where the Unibus has 16 data lines and 18 address lines of its own (BH p. 21). DEC says why: the LSI-11 bus is "similar in concept to the UNIBUS but with fewer lines for lower cost" (MH p. 19), and "the low-end member of DIGITAL's bus family" (MH p. 247); a buyer is told to prefer the Micro/PDP-11 "if low cost is a key factor" and the Unibus PDP-11 otherwise (MH p. 11). Which machine came first is also checked, and it corrects an earlier guess here: the PDP-11/03, the LSI-11, "used the new LSI-11 bus", and "the PDP-11/23 became the second LSI-11 bus processor" in 1979 (MH p. 19); the LSI-11 is therefore the first Q-bus machine and the 11/23 the second. The 2.10 setup file (`doc/2.10/setup.2.10/a.t`) lists the 11/23, 11/53, 11/73 and 11/83 among the machines that never have Unibus map registers, and its `Q22` option ("22-bit Qbus with no 18-bit devices") is "always" for the 11/53, 11/73 and 11/83 and "sometimes" for the 11/23. The cycles have the same shape as on the Unibus but the cycle type is not coded in two control lines (`C0`, `C1`, BH p. 22) but is told by the strobes: the master puts the address on `BDAL` and asserts `BSYNC`; for a read it then asserts `BDIN` and the slave answers with data and `BRPLY`; for a write the master asserts `BWTBT` with the address, then puts data on the lines and asserts `BDOUT`, and the slave answers `BRPLY` (BH pp. 103-109). The named cycles are `DATI` (read word), `DATO` (write word), `DATOB` (write byte), `DATIO` (read-modify-write word, done by holding `BSYNC` asserted between the read and the write) and `DATIOB` (BH pp. 106, 108); the Q-bus has `DATIO` where the Unibus has the locked `DATIP`/`DATO`.

**Q22 and block transfers.** The 16-bit bus carried 18 address bits through `BDAL<17:16>`, which are "used for extended addressing, memory parity error, and memory parity error enable" (BH p. 106). **Q22** is the extended bus with four more lines, `BDAL<21:18>`, for 22-bit addresses (4 MB); the 22-bit addressing of the 11/23, the Micro/PDP-11 and the 11/23-PLUS needs it ("the extended LSI-11 Bus is required", MH p. 247), and the I/O page is then recognised by `BBS7` with the high nine bits ignored (MH p. 253). A controller built for the 18-bit Unibus, such as the RK11, cannot reach memory above 256 KB there (18 bits; the Computer History Wiki's Q-bus page, a pointer only, says the same); 2.11BSD handles it with the **soft Unibus map**: `sofub_alloc` in `pdp/machdep.c`, "for 18 bit controllers present in a 22-bit q-bus systems", copies the data through a bounce buffer below 256 KB (`QMEG`) with `copyv` and `sofub_relse` copies it back (chapter [[chap:id01005|n]], [[ref:id10201-drivers-what-you-already-know]]). That is the bounce buffer of section [[ref:id10110-iommu-a-page-table-per-device]] on the PDP-11. The later handbook adds **block transfers**, `DATBI` and `DATBO`: the address is sent once and the data words follow to consecutive addresses, which "almost doubled" the rate; the master asks for it by re-using `BBS7`, and a slave that can take another word says so with `BREF` (MH pp. 251-253, 263-266). A master that does not use block mode may transfer at most four `DATI`, four `DATO` or two `DATIO` per acquisition of the bus (MH p. 267).

**Arbitration and parity.** How the Q-bus arbitrates is checked: the interrupt acknowledge (`BIAKI`, `BIAKO`) and the DMA grant (`BDMGI`, `BDMGO`) "are physically unidirectional in a daisy-chain fashion" (BH p. 97). A **daisy chain** (each card passes the grant on unless it wants the bus, so the card nearest the processor wins) is spelt out for both: a device accepts the acknowledge only if it requested an interrupt and holds the highest-priority request, else it passes it on, and a DMA device accepts the grant only if it raised `BDMR` (BH pp. 104-105, 115-116). A DMA master then asserts `BSACK` and stays master until it releases it (BH p. 115). The Unibus passes the grant slot to slot too ("passing the grant", BH p. 18), but with five grant lines (BG4 to BG7 and NPG; BH p. 4) where the Q-bus has one acknowledge and one DMA grant, so the Q-bus 11/23 class decides among the four levels by having each device watch the higher request lines before it takes the acknowledge (BH pp. 120-121). Parity is optional and rides on the address lines: memory drives `BDAL16` during the read to say that an error occurred and `BDAL17` says that parity checking is enabled; the processor traps through location 114 octal when both are asserted (BH pp. 113-114, KDF11-AA); MH p. 247 calls them the "two multiplexed address/parity lines".

**The route from the Unibus to the pdp64.** Each row is one step and what it contributed; the later sections say where the contribution is used.

| step | what it contributed | basis |
|---|---|---|
| PDP-11 Unibus | registers in one address space, CSR, DMA by NPR, vectors and BR levels, map registers | 2.11BSD sources |
| PDP-11 Q-bus | the same programming model on multiplexed address and data lines, 18 shared in place of 34 separate, at lower cost (the LSI-11 of 1975-76 first, the 11/23 second); one interrupt acknowledge and one DMA grant, each passed by daisy chain; `DATIO` for the locked read-modify-write; later block transfers (`DATBI`, `DATBO`); Q22, 22-bit addresses, so that an 18-bit controller needs the soft Unibus map, a bounce buffer | DEC *PDP-11 Bus Handbook* 1979 pp. 7, 21, 97, 104-122; *Micro/PDP-11 Handbook* 1983-84 pp. 11, 19, 247, 253, 263-267; *LSI-11 Processor Handbook* p. 1-3; 2.11BSD `pdp/machdep.c`, `doc/2.10/setup.2.10/a.t`, `intro(4)` |
| VAX-11/780 | devices behind adapters on an interconnect whose slots report their type in a status register, so the kernel scans instead of being told; the Unibus adapter keeps the map registers and adds buffered data paths that a driver purges; a Massbus adapter is a second kind of adapter (`NEX_MBA`, `NEX_UBA0`) | 4.3BSD `nexus.h`, `ubareg.h`, `autoconf.c` |
| PCI | every function describes itself in a configuration space, and windows are placed by software through base-address registers | the layout is checked in `pci_regs.h`; the date and history are *unverified* |
| PCI Express | the same software model over point-to-point links and packets; MSI-X interrupts as memory writes; bus mastering as a command bit | `pci_regs.h`, QEMU `docs/pcie.txt` |
| virtio | one transport and one queue structure for every device kind | `virtio_*.h`, QEMU |
| the pdp64 | PCI Express with the pdp64's decided additions: no device-space address bit, an IOMMU, precise faults and one fence rule | my decisions on the bus |

## [[sec:id10055-pci-express-links-packets-and-configuration]] PCI Express: links, packets and configuration space

PCI Express (written PCIe) is the bus of PCs and servers (*unverified*: that it has been so since about 2005 is general knowledge, not in any source here). It descends from PCI, the 1990s parallel bus (*unverified* likewise: dates and lineage) whose configuration space and software model it kept. Its ideas, each against the Unibus.

**A link, not a shared bus.** A Unibus is one set of wires that all devices share, so only one transfer happens at a time and every card loads the wires. PCI Express uses **point-to-point links** (a connection between exactly two ends; nothing else is on it). A **lane** is the unit of width: a pair of wires carrying data one way and a second pair the other way, so a lane sends and receives at the same time. A link of more lanes is faster: `pci_regs.h` defines negotiated widths x1, x2, x4 and x8 and has a six-bit width field (x16 and wider are *unverified*). The speed codes of `pci_regs.h` are 2.5, 5, 8, 16, 32 and 64 **GT/s** (gigatransfers a second: signal changes, not yet bytes); each generation is faster than the last. Software sees none of this; it sees addresses.

**A tree.** Because links are point-to-point, a machine is a tree. The root is the **root complex** (the part, in the processor chip or beside it, that connects the processor and memory to the tree and is the PCI Express counterpart of the Unibus's processor-side logic); below it are **root ports** (its links to the outside), **switches** and **bridges** (parts with one link up and several down, which pass traffic between them; to software a switch is a set of bridges) and at the leaves **endpoints** (the devices). QEMU's `docs/pcie.txt` uses these words: root complex, root port, downstream port, bridge, integrated endpoint.

![[[fig:id10056-fig-pci-express-tree|hide]]A PCI Express tree](figures/bus-tree.svg)

**Packets.** Where the Unibus signals on dedicated wires, PCI Express sends everything as a **packet** (a small message with a header that says what it is, where it goes and how much data follows). The packets that carry reads and writes are **TLPs** (transaction layer packets: the unit software sees, above the layers that frame bytes and retry on error). The kinds a programmer meets (*unverified*; the specification is not on this machine): a memory write (address and data, with no answer, called **posted**: the sender has handed it over and moves on); a memory read (address and length), answered later by a **completion** (a packet carrying the data back); configuration reads and writes; and messages. A read is a **split transaction** (request and answer are separate packets, and the link is free in between); on the Unibus the bus master held the bus, with `MSYN` asserted, until the slave replied with `SSYN` (*unverified* here). Two consequences: a write has "happened" in the program's mind while it is still on its way, which is why section [[ref:id10098-what-the-processor-owes-the-bus]] has a `FENCE`; and an interrupt (section [[ref:id10081-msi-interrupts-that-are-writes]]) can be a packet like any other.

**Configuration space: the device describes itself.** The Unibus had nothing like it. Every device, which PCI Express calls a **function** (one logical device; a card may carry several), has a **configuration space** (a block of 4096 bytes of registers, separate from the device's working registers, that says who made the device, what it is and how much address space it wants). The first 256 bytes are the older PCI part, with a 64-byte header; the 4096 bytes in all are the PCI Express part (`PCI_CFG_SPACE_SIZE` 256 and `PCI_CFG_SPACE_EXP_SIZE` 4096). A function is named by three numbers, its **bus**, **device** and **function** numbers (the position in the tree). The processor reaches the configuration space of function (b, d, f) with ordinary loads and stores to one address range: byte `offset` of function (b, d, f) is at `base + (b << 20) + (((d << 3) + f) << 12) + offset` (this is **ECAM**, enhanced configuration access mechanism; the shifts are from QEMU's `pcie_host.h`, `PCIE_MMCFG_BUS_BIT` 20 and `PCIE_MMCFG_DEVFN_BIT` 12).

![[[fig:id10057-fig-configuration-space-header|hide]]The configuration-space header and the capability list](figures/bus-config-header.svg)

The 64-byte header of an ordinary function (type 0) holds, as the figure shows and `pci_regs.h` defines: the **vendor ID** and **device ID** (two 16-bit numbers that name the maker and the product; 0xFFFF as a vendor ID means that no function answers), the **command** register (bit 1 lets the function answer memory addresses, bit 2 lets it be a bus master, bit 10 turns off its old-style interrupt pin), the **status** register, the **class code** (what kind of device), the **header type** at 0x0E (0 for an ordinary function, 1 for a bridge, with bit 7 set when the card has several functions) and six **base-address registers** at 0x10 to 0x24 (section [[ref:id10066-enumeration]]). A pointer to the capability list is at 0x34. A bridge's header (type 1) has a different layout after the first 16 bytes; the bus-number bytes at 0x18 to 0x1A are its.

**Capabilities.** The header is fixed; everything optional hangs off a **capability list**: a linked list, inside the configuration space, of small records, each starting with an identifier byte and a byte holding the offset of the next record (0 ends the list). It is a linked list of the kind drawn in section [[ref:id10086-virtio-one-shape-for-every-device]]. The records a pdp64 driver looks for are the MSI-X record (identifier 0x11, section [[ref:id10081-msi-interrupts-that-are-writes]]), the PCI Express record (0x10) and the vendor-specific record (0x09) which virtio uses to say where its structures are (section [[ref:id10086-virtio-one-shape-for-every-device]]).

**What the pdp64 adds.** A PCI Express endpoint looks to software like a PCI device, so one driver model serves both, and has served about thirty years of hardware (*unverified* as history). My decision is that the bus is PCI Express, so an ordinary card works on it unchanged, with circuitry added on the processor side for convenience and security ([[ref:id10063-transactions-on-the-bus]]).

## [[sec:id10058-address-space]] The address space

**Memory-mapped registers.** On the PDP-11 the registers of a device are **memory-mapped** (they have addresses in the same address space as memory, so the instruction that reads memory reads a register). The pdp64 keeps this and widens it: a function's registers are in **windows** (ranges of the physical address space that the function answers), and a driver reaches them with ordinary loads and stores, with no input or output instructions. What changed is who chooses the addresses. On the Unibus the switches on the card did. In PCI Express the function says how much room it needs, the system assigns an address, and the function answers there (section [[ref:id10066-enumeration]]). The **base-address register** (BAR: a register in the configuration-space header that holds where a window starts and, by the trick of section [[ref:id10066-enumeration]], how big it is) places a window in the address map:

![[[fig:id10059-fig-base-address-register|hide]]A base-address register and its window](figures/bus-bar-window.svg)

Against the Unibus, three things differ. The fixed I/O page at the top of the address space is gone (no address bit says "device"); the address is wider (40 to 64 bits, against 18); and a window may be placed anywhere except the first few pages, where the boot code and boot data are loaded.

**[[sec2:id10060-system-bus-is-pci-express]]** The system bus is PCI Express, so that an ordinary PCI Express device works on it unchanged, with the programming model of the PDP-11 Q-bus (devices as memory locations in the one address space) widened to 64-bit data and a physical address that is not limited to 40 bits, and with convenience and security circuitry added.

**[[sec2:id10061-devices-live-in-the-ordinary]]** Devices live in the ordinary address space; the processor has no input or output instructions.

**[[sec2:id10062-every-page-has-a-memory]]** Every page has a memory type: normal cached, normal uncached, device weakly ordered, or device strongly ordered, numbered 0 to 3 in that order, which is the order of strictness. A plain access that is not aligned to its size is made on the first three and is the misalignment fault on the last ([[ref:id10524-strongly-ordered-device-access-faults]]): a device never sees half of an access.

**[[sec2:id10063-transactions-on-the-bus]]** The transactions on the bus are those of PCI Express; the circuitry the pdp64 adds is for convenience (overlays, helper registers) and security (the IOMMU, error and reset rules), and is measured against the list of pain points of `kernel-pain-points.md`. An extension is announced to a card, through a PCI Express extended capability, only if the card must take part in it; a mitigation that lives on the processor side is invisible to cards.

**[[sec2:id10064-no-bit-of-the-physical]]** No bit of the physical address selects device space: a device window is an ordinary range of physical addresses, found by enumeration (section [[ref:id10066-enumeration]]), and the physical address is at least 40 bits and at most 64, an implementation choosing its width in that range, so that mappings of petabytes are possible. A window can be mapped anywhere in the physical address space except the first few pages, where the boot code and boot data are loaded.

**[[sec2:id10065-windows-of-a-device]]** The windows of a device (the regions its base-address registers describe) start on 4 KB page boundaries and are a whole number of pages, so that one device can be mapped to one protection domain.

*Commentary on [[ref:id10064-no-bit-of-the-physical]].* **Chain.** The PDP-11 put its devices in a fixed page at the top of the address space (a driver's pointer to its registers is a constant in that page: `cnaddr = 0o177560` in 2.11BSD `pdp/cons.c`). The VAX-11/780 put them in nexus space from `0x20000000`, one 8 KB window (`NEXSIZE` 0x2000) per slot (`NEX780` in 4.3BSD `nexus.h`), and `nexus.h` gives the 11/750, 730 and 8600 different bases, so the VAX kept changing the map from model to model. PCI Express places each function's windows where enumeration assigns them. The pdp64 follows PCI Express. **Trade-off.** A decoding bit makes the first routing decision in the fabric trivial and makes a mapping of the wrong memory type detectable, at the cost of half the physical address space; I dropped it because mapping petabytes needs those bits. Without it, the address does not say that a DMA goes to another device; the IOMMU's table for the sending device is what allows or refuses it. **Impact.** The kernel maps devices where enumeration says and recognises a device mapping by its memory type and window; the root complex decodes the windows it has assigned. Whether other systems split the map by platform-chosen ranges, and whether x86 has a separate port space, are *unverified* here.

## [[sec:id10066-enumeration]] Enumeration

**Finding the devices.** The PDP-11 kernel is told where each device is and probes the address ([[ref:id10053-bus-what-you-already-know]]); the VAX kernel scans the slots of its interconnect and reads each one's type; the pdp64 kernel asks every function. **Enumeration** (walking the whole tree and reading each function's configuration space to find out what is there) goes: for every bus, for every device number 0 to 31 and function number 0 to 7, read the vendor ID; if a function answers, read its header type; if it is a bridge, give the bus behind it a number and walk that bus too; if it is an ordinary function, size and place its windows and record it. The pseudocode (the bus numbers follow the `PCI_PRIMARY_BUS`, `PCI_SECONDARY_BUS` and `PCI_SUBORDINATE_BUS` bytes at offsets 0x18 to 0x1A of a bridge's header):

```
next_bus = 1                                   # bus 0 is the root complex's own

scan(bus):
    for dev in 0 .. 31:
        for fn in 0 .. 7:
            vendor = cfg_read16(bus, dev, fn, 0x00)
            if vendor == 0xFFFF:               # nothing here
                if fn == 0: break              # no function 0, no card: skip its other functions
                continue
            htype = cfg_read8(bus, dev, fn, 0x0E)
            if (htype & 0x7F) == 1:            # a bridge: a bus lies behind it
                secondary = next_bus++
                cfg_write8(bus, dev, fn, 0x18, bus)           # primary bus
                cfg_write8(bus, dev, fn, 0x19, secondary)     # secondary bus
                cfg_write8(bus, dev, fn, 0x1A, 255)           # subordinate: provisional
                scan(secondary)                               # the recursion
                cfg_write8(bus, dev, fn, 0x1A, next_bus - 1)  # now the real highest number
            else:
                size_and_place_bars(bus, dev, fn)
                add_to_device_list(bus, dev, fn, vendor, cfg_read16(bus, dev, fn, 0x02))
            if fn == 0 and not (htype & 0x80): break          # single-function card
```

(`cfg_read16` is a load from the ECAM address of section [[ref:id10055-pci-express-links-packets-and-configuration]]. A real PCI Express root complex and QEMU answer all ones for an empty position (*unverified* on real hardware); the pdp64's root complex does so by decision ([[ref:id10073-read-of-a-configuration-position]]). The windows of a bridge must also be programmed so that traffic for the functions behind it passes; that step is omitted here.)

**Sizing a window.** The register must say how big its window is, and it is the same register that holds the address. The bits below the size are not storage: they always read as zero. So the system writes all ones, reads the register back, and the bits that stuck show the size (the header comment of `pci_regs.h` says the same: "writing a value of 0xffffffff to the register, and reading it back. Only 1 bits are decoded"; QEMU builds the answer as `~(size - 1)`). The low four bits of a memory BAR are not part of the address (the listing below handles memory BARs only): bit 0 is 0 for memory and 1 for an I/O port, bits 2:1 give the width (00 is a 32-bit address, 10 a 64-bit one that uses the **next** BAR as its high half), and bit 3 says the memory is **prefetchable** (reading it has no side effects, so it can be read ahead).

```
size_bar(bus, dev, fn, index):                       # returns (size, is_64bit)
    reg = 0x10 + 4 * index
    cmd = cfg_read16(bus, dev, fn, 0x04)
    cfg_write16(bus, dev, fn, 0x04, cmd & ~0x2)      # stop the function answering memory while we play
    old = cfg_read32(bus, dev, fn, reg)
    cfg_write32(bus, dev, fn, reg, 0xFFFFFFFF)
    got = cfg_read32(bus, dev, fn, reg)
    cfg_write32(bus, dev, fn, reg, old)              # put it back
    is64 = ((got >> 1) & 3) == 2
    if is64:                                         # the same dance on the high half
        oldh = cfg_read32(..., reg + 4)
        cfg_write32(..., reg + 4, 0xFFFFFFFF)
        goth = cfg_read32(..., reg + 4)
        cfg_write32(..., reg + 4, oldh)
        mask = (goth << 32) | (got & 0xFFFFFFF0)
        size = (~mask + 1) & 0xFFFFFFFFFFFFFFFF
    else:
        mask = got & 0xFFFFFFF0
        size = (~mask + 1) & 0xFFFFFFFF
    cfg_write16(bus, dev, fn, 0x04, cmd)             # restore the command register
    return (size, is64)

size_and_place_bars(bus, dev, fn):
    index = 0
    while index < 6:
        (size, is64) = size_bar(bus, dev, fn, index)
        if size != 0:
            base = allocate(size, align = size)      # a window starts on a multiple of its own size
            cfg_write32(bus, dev, fn, 0x10 + 4*index, base & 0xFFFFFFFF)
            if is64: cfg_write32(bus, dev, fn, 0x14 + 4*index, base >> 32)
        index += 2 if is64 else 1
    cmd = cfg_read16(bus, dev, fn, 0x04)
    cfg_write16(bus, dev, fn, 0x04, cmd | 0x2 | 0x4) # answer memory (bit 1); may be a bus master (bit 2)
```

The worked example of the figure: reading back 0xFFFFC000 means the low 14 bits are not storage, so the size is 2^14 = 16 KB. The last line sets bit 2 of the command register; until it is set the function may not start a transfer of its own (section [[ref:id10076-dma-coherence-and-the-hand-off]]).

**[[sec2:id10067-processor-finds-the-devices]]** The processor finds the devices by PCI Express enumeration: it reads the configuration space of each function through the root complex, sizes the base-address registers of the function and assigns its windows in device space.

**[[sec2:id10068-function-is-a-virtio-device]]** A function is a virtio device when its configuration space says so (the virtio vendor identifier and a device identifier that carries the virtio device type); the capabilities in its configuration space locate the virtio structures in its windows (chapter [[chap:id01005|n]]). One transport driver serves every virtio device.

**[[sec2:id10069-function-may-itself-be]]** A function may itself be a bus: a PCI Express bridge presents the functions behind it, and a USB host controller (itself a PCI Express function) enumerates its own tree of hubs and devices, so any bus can be attached to the bus and its devices enumerated, to any depth. The kernel's enumeration is one recursive walk.

**[[sec2:id10070-bus-alerts-the-processor-when]]** The bus alerts the processor when a device enters or leaves, by an interrupt; the kernel then rescans the bus, which is also what it does at boot.

**[[sec2:id10071-queued-work-of-a-departed]]** The queued work of a departed device stays in memory untouched, so the driver can read, save, resend or fail it.

**[[sec2:id10072-bus-reset-produces-no-removal]]** A bus reset produces no removal events, so a reset is not mistaken for the removal of every device, and the identity of every function is defined after the bus has lost power.

**[[sec2:id10073-read-of-a-configuration-position]]** A read of a configuration position that never held a function completes normally and returns all ones in every byte, so a vendor ID of `0xFFFF` means that nothing is there; it is not a bus fault (the read of other non-existent addresses stays a precise `BUSFAULT`, [[ref:id10279-read-of-non-existent-memory]]).

**[[sec2:id10074-root-complex-records-such]]** The root complex records such a miss in a sticky bit of its own status register, cleared by writing a one to it, so that a dead link can be told from an empty slot.

**[[sec2:id10075-when-a-device-leaves]]** When a device leaves, an access to its windows is at once a precise bus fault, not a read of all ones: a read of the window faults, a posted write is dropped and counted, and the device's in-flight bus transactions are aborted.

*Commentary on [[ref:id10075-when-a-device-leaves]].* The PDP-11 kernel was not told when a device left. On a surprise removal PCI Express returns all ones (*unverified*), so every driver would have to treat all ones as a possible error. The pdp64 gives instead the precise bus fault that the instruction set already defines ([[ref:id10279-read-of-non-existent-memory]]), so a driver has one recovery path, and a rescan on an event makes hot-plug and boot the same code.

*Commentary.* **Chain.** The PDP-11 had no enumeration: devices at switch-set addresses, found by probes such as `rkprobe`. The VAX scanned its interconnect: `probenexi()` in 4.3BSD `autoconf.c` reads each nexus slot's status register (`badaddr` first, then the type field, `NEX_MEM4`, `NEX_MBA`, `NEX_UBA0` and so on), and `unifind()` probes the devices behind each Unibus adapter. PCI added configuration space and sizing by writing all ones, so a card can be placed anywhere. PCI Express keeps that. The pdp64 uses standard enumeration, so an ordinary card works unchanged and the kernel needs one address, the root complex's. Amiga AutoConfig (each board announces itself at a fixed address and is told where to live) and NuBus (a fixed share of the address space per slot) are other answers (*unverified* here); assignment on demand supports any layout at the cost of a sizing step at boot, a fixed window per slot needs no assignment and limits the slot count. **Where the pdp64 differs.** An empty configuration position reads all ones, as in PCI, by decision and not as a fault ([[ref:id10073-read-of-a-configuration-position]]). **Impact.** One recursive loop over the functions of each bus; the root complex is a standard one.

*Commentary on [[ref:id10069-function-may-itself-be]].* **Chain.** The VAX did this: the Unibus hung off the 11/780's interconnect through a Unibus adapter, a nexus device whose registers include the map registers for DMA and whose Unibus memory (the devices' registers) appears in a window of its own (`UMEM780(i)` at `0x20100000 + i * 0x40000`, `vaxuba/ubareg.h`, 4.3BSD). PCI-to-PCI bridges nest buses, a USB host controller enumerates a tree of hubs and devices, and Thunderbolt tunnels PCI Express over a cable, and CXL and the device-tree and ACPI descriptions of nested buses are further examples (all *unverified*). The pdp64 allows any bus to be attached behind a bridge. **Trade-off.** Each level adds a mapping of windows and a hop of latency; a bridge's windows are ordinary device windows ([[ref:id10064-no-bit-of-the-physical]]). **Impact.** A new bus costs one bridge and no change to the processor, the kernel's walk or the driver model; a bridge is a standard PCI Express bridge.

## [[sec:id10076-dma-coherence-and-the-hand-off]] DMA, coherence and the hand-off

**Bus mastering.** On the Unibus any device could become master by winning an NPR grant. In PCI Express a function is a **bus master** (it may originate memory reads and writes of its own, as packets, instead of only answering) once the processor sets bit 2 of its command register; until then it only answers. A DMA transfer is a function sending memory-write packets (to deliver data) or memory-read packets (to fetch it) to addresses in memory the processor gave it. There is no request line, no grant chain and no priority between devices; the switches of the tree carry the packets. The danger is the one the Unibus map registers hinted at: a device that can write anywhere can write into the kernel (section [[ref:id10110-iommu-a-page-table-per-device]]).

**The hand-off.** Telling each side that the data is ready is the harder half of DMA, and a queue in memory does it (section [[ref:id10086-virtio-one-shape-for-every-device]]). Statement [[ref:id10079-hand-off-is-five-steps]] gives the five steps in order.

**[[sec2:id10077-between-processors-the-data-caches]]** Between processors the data caches are coherent without any software action, by snooping with three states (modified, shared, invalid), for two to four cores.

**[[sec2:id10078-between-a-processor]]** Between a processor and a DMA device they are not: buffers are mapped uncached and the hand-off is explicit.

**[[sec2:id10079-hand-off-is-five-steps]]** The hand-off is five steps: the processor builds the descriptors and data in uncached memory, executes `FENCE`, writes the device's notification address; the device walks the descriptors, moves the data by DMA, writes the result and its used-ring entry, and raises an interrupt; the processor reads the result.

**[[sec2:id10080-write-that-raises-a-device]]** The write that raises a device's interrupt (a message-signalled write) cannot overtake the data writes that precede it on the same path.

*Commentary.* **Chain.** The RK11 driver of [[ref:id10053-bus-what-you-already-know]] contains no cache or ordering step. On the VAX the Unibus adapter had buffered data paths, and a driver had to purge them before reading what a device had written (`UBA_PURGE780` and `UBA_PURGE750` in 4.3BSD `ubareg.h`). That a PDP-11/70's cache watched Unibus writes so that DMA appeared coherent is *unverified* here. Modern x86 DMA is coherent, while ARM and MIPS systems with non-coherent DMA need a kernel layer that places cache maintenance (*unverified*). The pdp64 chooses two mechanisms, each where it is cheap: snooping between cores, which are few, and uncached buffers with an explicit hand-off for DMA, which is large and infrequent. **Trade-off.** The processor reads received data from uncached memory, which is slow. No driver can forget a cache clean or invalidate, because there is none. **Impact.** A snoop port on each data cache for core coherence only; none for DMA.

## [[sec:id10081-msi-interrupts-that-are-writes]] Interrupts that are writes: MSI and MSI-X

On the Unibus an interrupt was a signal: a BR line went up, the processor granted the bus, and the device put its vector on the data lines. A PCI Express link has no such lines to raise. The first answer, kept for old devices, was four shared **interrupt pins** per slot (`INTA` to `INTD`; the header's **interrupt line** and **interrupt pin** bytes at 0x3C and 0x3D describe them, and bit 10 of the command register turns the function's pin off), which several devices share, so that the handler must ask each in turn whether it was the one. PCI Express emulates the pins with messages for old software (*unverified*).

The answer for new devices is that **an interrupt is a memory write**. A function that wants attention does not raise a signal; it performs a write, of a value the system chose, to an address the system chose, and the part of the machine that owns that address (the **interrupt controller**: the unit that decides which core runs which handler) takes the arrival of the write as the interrupt. **MSI** (message-signalled interrupts, capability identifier 0x05) gives a function one address and one data value; how it varies the data to give several interrupts is *unverified*. **MSI-X** (capability 0x11, the "extended" form, and the form virtio uses, section [[ref:id10086-virtio-one-shape-for-every-device]]) gives a function a **table** (an array in one of its windows) of entries, up to 2048 of them (the table-size field is 11 bits, `PCI_MSIX_FLAGS_QSIZE` 0x07FF), each with a separate address and data, so that every queue of every device can have an interrupt of its own, aimed at a core of its own.

![[[fig:id10082-fig-msi-x-table-entry|hide]]An MSI-X table entry](figures/bus-msix.svg)

The capability record (`pci_regs.h`, offsets from the record's start) is: the identifier and next byte; a 16-bit **message control** at 2, whose bit 15 enables MSI-X, bit 14 masks every vector of the function and bits 10:0 hold the table size minus one; a 32-bit word at 4 whose low three bits say which BAR holds the table (the **BIR**, BAR indicator register) and the rest an offset in it; and a 32-bit word at 8 of the same form for the **PBA**, the **pending-bit array** (one bit per vector, set by the function when it wanted to interrupt and could not because the entry was masked). An entry is 16 bytes: the message address, low half at 0 and high half at 4; the message data at 8; and at 12 the **vector control**, whose bit 0 is the **mask** (while it is set the function sends nothing for that vector and records the wish in the PBA).

```
enable_msix(fn, nvec):
    cap  = find_capability(fn, 0x11)
    ctrl = cfg_read16(fn, cap + 2)
    table_bar    = cfg_read32(fn, cap + 4) & 7
    table_offset = cfg_read32(fn, cap + 4) & ~7
    table = bar_base(fn, table_bar) + table_offset
    cfg_write16(fn, cap + 2, ctrl | 0x8000 | 0x4000)     # enable, but mask every vector for now
    for v in 0 .. nvec - 1:
        entry = table + 16 * v
        (addr, data) = interrupt_controller_allocate(core_for(v), handler_for(v))
        mmio_write32(entry + 0,  addr & 0xFFFFFFFF)
        mmio_write32(entry + 4,  addr >> 32)
        mmio_write32(entry + 8,  data)
        mmio_write32(entry + 12, 0)                      # unmask this vector
    cfg_write16(fn, cap + 2, (ctrl | 0x8000) & ~0x4000)  # lift the function-wide mask

# in virtio (section 2.7.4), each queue is told its vector, and the device-wide changes have one too:
write16(msix_config, 0);  write16(queue_msix_vector, 1)    # 0xFFFF means no vector
```

When the device raises vector *v*, it sends a write of `data[v]` to `address[v]`, if the entry is not masked; a handler then learns what happened by reading the used ring ([[ref:id10095-posting-a-buffer-and-reaping]]) and, for the device as a whole, the interrupt-status structure of the virtio capabilities (type 3, section [[ref:id10088-finding-a-virtio-device]], which comes next). On the Unibus there were four levels and the RK11's vector was `0o220` at level 5, so a handler for a level shared with other devices had to find out which had spoken; here there is a vector for each queue, assigned by software, and no wire.

**[[sec2:id10083-device-interrupts-by-a-message]]** A device interrupts by a message-signalled write (MSI-X): the configuration change and each queue have a vector that the driver sets in the common configuration, and the interrupt status structure says why ([[ref:id10237-drivers-device-interrupts-by-a-message]]). The standard devices are virtio devices, so this is the interrupt of every one of them, and the interrupt controller must be the target of the writes. The controller's side for a core is system registers, which only kernel mode reads and writes; its interrupt page is for devices only, and refuses any access from a core ([[ref:id10371-device-can-be-assigned]]).

**[[sec2:id10084-write-that-raises-an-interrupt]]** The write that raises an interrupt cannot overtake the data writes that precede it on the same path, so a handler that runs because of the interrupt finds the data in memory ([[ref:id10080-write-that-raises-a-device]]).

**[[sec2:id10085-driver-may-mask-a-device]]** A driver may mask a device's interrupts and poll the used ring instead ([[ref:id10097-suppressing-notifications-and-interrupts]], [[ref:id10238-drivers-driver-may-mask-a-device]]).

*Commentary.* **Chain.** PDP-11: four BR levels and switch-set vectors, a scarce shared resource (`pdp/scb.s`). VAX: the Unibus adapter latched the vector of each level in a **receive vector register**, one per BR level (`uba_brrvr[4]`, `UBABRRVR_DIV`, `ubareg.h`, 4.3BSD). PCI: four shared interrupt pins per slot, described by the header bytes at 0x3C and 0x3D (`pci_regs.h`). PCI Express adds MSI and MSI-X, an interrupt as a write (`pci_regs.h`, QEMU `hw/pci/msix.c`). virtio gives each queue its own vector. **Trade-off.** A message carries its own vector, so no switch and no assignment table are needed and there can be thousands; the interrupt controller must be an address that many devices write, and a confused device that writes to the wrong address causes an interrupt (the IOMMU of [[ref:id10110-iommu-a-page-table-per-device]] can refuse a write to an address that is not allowed). That the x86 local APIC and the ARM GIC's translation service receive such writes is *unverified*. **Impact.** An interrupt routine reads the used ring and the status structure; the table is programmed once at attach.

## [[sec:id10086-virtio-one-shape-for-every-device]] virtio: one shape for every device

The Unibus gave every device its own registers, and every driver learned them. **virtio** (a specification for devices meant to be imitated in software; the name is from "virtual I/O") gives every device the same few structures in memory, and only the meaning of the requests differs. A **driver** (the program that runs a device) and a **device** (the hardware, or the emulator that pretends to be it) talk by **shared memory** (both sides read and write the same region of memory under a fixed protocol, instead of passing values through registers). I decided on virtio for every standard device: the network card, the graphics device, the audio device and the disk are virtio-net, virtio-gpu, virtio-snd and virtio-blk. One transport driver ([[ref:id10088-finding-a-virtio-device]]) and a thin driver per device kind serve the machine. The chain from the RK11: one register set per device (PDP-11); the VAX added a second adapter kind, the Massbus (`NEX_MBA`), beside the Unibus adapter, so its interconnect carried several device interfaces; PCI Express made discovery and addressing uniform and left the device interface to each vendor (NVMe is one such interface and may still be attached); virtio makes the device interface uniform too. Chapter [[chap:id01005|n]] states the rules; this section teaches the shape.

### [[sec:id10087-five-ideas-against-the-rk11]] The five ideas, against the RK11

| the RK11 | virtio |
|---|---|
| the kernel is told where the device is | the device is found by enumeration, by vendor and device ID ([[ref:id10088-finding-a-virtio-device]]) |
| six registers, each with bits of its own | a standard set of registers of **feature bits** and a **status** byte, the same for every device ([[ref:id10089-handshake-status-and-features]]) |
| one command at a time: load the registers, GO | a **virtqueue**, a queue of commands in memory, so many are outstanding at once ([[ref:id10090-virtqueue-three-areas-of-memory]]) |
| the command is in the registers | the command is a **descriptor chain**, boxes in memory linked like a list ([[ref:id10091-descriptor-and-the-chain]]) |
| READY bit, or an interrupt, says it is done | the device writes the finished chain into the **used ring** in memory, and may interrupt ([[ref:id10093-available-ring-and-the-used-ring]], [[ref:id10081-msi-interrupts-that-are-writes]]) |

### [[sec:id10088-finding-a-virtio-device]] Finding a virtio device

A virtio function is recognised by its identifiers: the vendor ID is 0x1AF4 (QEMU's `PCI_VENDOR_ID_REDHAT_QUMRANET`), and its device ID is 0x1040 plus the **device type** (QEMU's `PCI_DEVICE_ID_VIRTIO_10_BASE`). The types are in the Linux header `virtio_ids.h`: network 1, block 2, console 3, GPU 16, sound 25, so virtio-blk is device ID 0x1042, virtio-net 0x1041, virtio-gpu 0x1050 and virtio-snd 0x1059. (These are the "modern" device IDs. An older numbering exists; that it starts at 0x1000 is *unverified*, and it is not used, section [[ref:id10089-handshake-status-and-features]].)

The registers are not at fixed places in the window. The function's **vendor-specific capabilities** (capability identifier 0x09 in the list of section [[ref:id10055-pci-express-links-packets-and-configuration]]) say where each structure is. Each record is the 16 bytes of `struct virtio_pci_cap`: the identifier, the next-record offset, the record length, a `cfg_type` byte that says which structure it describes, a `bar` byte (which of the six windows), an `id` byte, two bytes of padding, a 32-bit `offset` into that window and a 32-bit `length`. The `cfg_type` values are 1 common configuration, 2 notifications, 3 interrupt status, 4 device-specific configuration, 5 a PCI configuration access window, 8 shared memory, 9 vendor data (`virtio_pci.h`); a driver for the pdp64 needs 1 to 4. The notification record (`struct virtio_pci_notify_cap`) is four bytes longer: it ends with a 32-bit `notify_off_multiplier`.

```
find_virtio_structures(fn):
    cap = cfg_read8(fn, 0x34)                       # head of the capability list
    while cap != 0:
        if cfg_read8(fn, cap + 0) == 0x09:          # vendor-specific: could be virtio
            type   = cfg_read8 (fn, cap + 3)
            bar    = cfg_read8 (fn, cap + 4)
            offset = cfg_read32(fn, cap + 8)
            length = cfg_read32(fn, cap + 12)
            where[type] = bar_base(fn, bar) + offset         # the physical address of the structure
            if type == 2: notify_multiplier = cfg_read32(fn, cap + 16)
        cap = cfg_read8(fn, cap + 1)                # follow "next"
```

### [[sec:id10089-handshake-status-and-features]] The handshake: status and features

The **common configuration** structure is a block of registers, the same in every device; chapter [[chap:id01005|n]] ([[ref:id10212-driver-finds-a-virtio-device]]) lists them with their offsets, from `device_feature_select` at 0x00 to `queue_device` at 0x30 (the Linux header `virtio_pci.h` spells the last three `queue_desc_lo`, `queue_avail_lo` and `queue_used_lo` with `_hi` halves, and the feature registers `guest_feature_select` and `guest_feature`; the offsets follow from its field order). Three are the handshake.

`device_status` is one byte whose bits the driver sets in order, each meaning "I have got this far": ACKNOWLEDGE (1, "I have seen you"), DRIVER (2, "I know how to drive you"), FEATURES_OK (8, "I have chosen my features"), DRIVER_OK (4, "I am running"); the device may set NEEDS_RESET (0x40) and the driver FAILED (0x80) (`virtio_config.h`). Writing 0 resets the device (*unverified*: the Linux headers do not say). The RK11's GO and READY, spread over a conversation, correspond to these bits.

**Feature bits** let two sides that were not written together agree. The device offers a 64-bit set of **features** (optional abilities, one bit each; for example indirect descriptors, bit 28), read 32 bits at a time through a window selected by `device_feature_select`; the driver writes back the subset it will use, and nothing outside that subset is used. A device can add a feature without breaking an old driver, which never asks for it. One feature is required of every device the pdp64 drives, `VIRTIO_F_VERSION_1` (bit 32: "modern layout"; [[ref:id10215-driver-and-device-agree]]). Two more matter to the processor: `VIRTIO_F_ACCESS_PLATFORM` (bit 33: device addresses go through the platform's translation, section [[ref:id10110-iommu-a-page-table-per-device]]) and `VIRTIO_F_ORDER_PLATFORM` (bit 36: the device respects the platform's ordering rules).

```
init_device(fn):
    status = 0;               write_status(0)                    # reset
    write_status(status |= ACKNOWLEDGE)                          # 1
    write_status(status |= DRIVER)                               # 2
    wanted = (1 << 32) | class_driver_features                   # VERSION_1 and what this driver uses
    offered = read_features_64()                                 # 2 reads through device_feature_select
    if (offered & (1 << 32)) == 0: fail()
    write_features_64(wanted & offered)                          # 2 writes through the driver's feature-select window
    write_status(status |= FEATURES_OK)                          # 8
    if (read_status() & FEATURES_OK) == 0: fail()                # the device may refuse the subset
    for q in 0 .. num_queues - 1: setup_queue(q)                 # section 2.7.4
    write_status(status |= DRIVER_OK)                            # 4: go
```

### [[sec:id10090-virtqueue-three-areas-of-memory]] A virtqueue: three areas of memory

A **virtqueue** (a queue of requests that lives in ordinary memory, shared by the driver and the device) is three arrays, each in memory the driver allocates: the **descriptor table** (the requests), the **available ring** (the driver's list of which requests are new) and the **used ring** (the device's list of which are finished). The size, a power of two, is a number of entries chosen by the driver up to the device's maximum. Sizes: a descriptor is 16 bytes aligned to 16, the available ring is aligned to 2 and the used ring to 4 (the `VRING_*_ALIGN_SIZE` of `virtio_ring.h`); all fields are little-endian ([[ref:id10208-registers-are-naturally-aligned]]). The driver tells the device where the three are by writing their physical addresses into `queue_desc`, `queue_driver` and `queue_device` (offsets 0x20, 0x28 and 0x30) after selecting the queue with `queue_select`, and then sets `queue_enable`.

```
setup_queue(q):
    write16(queue_select, q)
    n = min(read16(queue_size), 256)                 # the device proposes a size; the driver may lower it
    write16(queue_size, n)
    desc  = alloc_uncached(16 * n, align = 16)       # the descriptor table
    avail = alloc_uncached(6 + 2 * n, align = 2)     # flags, idx, ring[n], one optional word
    used  = alloc_uncached(6 + 8 * n, align = 4)     # flags, idx, ring[n] of 8-byte elements
    zero(desc, avail, used)
    write64(queue_desc, desc);  write64(queue_driver, avail);  write64(queue_device, used)
    write16(queue_msix_vector, vector_for(q))        # section 2.6
    write16(queue_enable, 1)
    notify_addr[q] = where[2] + read16(queue_notify_off) * notify_multiplier    # the doorbell of this queue
    free_head = 0; link all n descriptors into a free list through their `next` fields
    avail_idx = 0; last_used = 0                     # the driver's private counters
```

(The queue memory is in uncached memory on the pdp64, [[ref:id10078-between-a-processor]], so no cache instructions appear anywhere. The sizes 6 + 2n and 6 + 8n follow from the structures `struct vring_avail` and `struct vring_used` of `virtio_ring.h`, each two 16-bit fields followed by the ring, and a final optional 16-bit field, section [[ref:id10097-suppressing-notifications-and-interrupts]].)

### [[sec:id10091-descriptor-and-the-chain]] The descriptor, and the chain

A **descriptor** is 16 bytes, four fields (`struct vring_desc`): `addr`, a 64-bit physical address of a buffer; `len`, a 32-bit length in bytes; `flags`, 16 bits; and `next`, a 16-bit index of another descriptor. The flags are `NEXT` (1: the request continues in the descriptor `next` names), `WRITE` (2: the device will write into this buffer; absent, the device only reads it) and `INDIRECT` (4: the buffer is itself a table of descriptors). One request is a **chain** (a sequence of descriptors, each pointing to the next by index, ending at one without `NEXT`): in the language of a textbook, a linked list whose nodes are the 16-byte descriptors, whose pointers are table indices and whose payloads are the buffers.

![[[fig:id10092-fig-chain-of-descriptors|hide]]A chain of descriptors](figures/bus-desc-chain.svg)

The figure is a virtio-blk read of one sector. The first box is the header the driver filled in (`struct virtio_blk_outhdr`: a 32-bit request type, a 32-bit priority, a 64-bit sector number counted in 512-byte units; type 0 is a read, 1 a write, 4 a flush: `virtio_blk.h`); it has no `WRITE` flag because the device only reads it. The second is the 512-byte buffer for the data, with `WRITE`, because for a read the device fills it. The third is one byte the device writes with the result (0 is OK, 1 an I/O error, 2 unsupported). A chain may use any free slots of the table in any order; the free ones are kept on a list of the driver's own. A buffer that straddles a page is simply two descriptors ([[ref:id10244-buffer-that-crosses-a-page]]). Compare the RK11: the whole request was in registers, and could not be more than one; here it is memory the device reads, and the table holds many.

### [[sec:id10093-available-ring-and-the-used-ring]] The available ring and the used ring

The two rings are arrays of 16-bit and 32-bit numbers with an index each.

![[[fig:id10094-fig-descriptor-table-the-available-ring|hide]]The descriptor table, the available ring and the used ring](figures/bus-rings.svg)

The **available ring** (`struct vring_avail`) is a 16-bit `flags`, a 16-bit `idx` and `ring[]`, 16-bit entries. The driver puts the index of the **head** (first descriptor) of a chain into `ring[idx mod size]` and then adds 1 to `idx`; `idx` only ever increases and wraps at 65536, so that "how many have been offered in all" is the difference of two readings and no extra state is kept. The **used ring** (`struct vring_used`) is the mirror: `flags`, `idx` and `ring[]` of **used elements** (`struct vring_used_elem`), each a 32-bit `id` (the head of the finished chain) and a 32-bit `len` (the number of bytes the device wrote into the chain's buffers). The device writes the element and then adds 1 to its own `idx`. Each side keeps a private count of how far it has read the other's ring (`last_used` for the driver); each ring has one writer, so neither side waits for the other and no lock is needed: the one place a lock would be needed on the Unibus, two parties writing one location, does not occur (inference from the single-writer rule). This is the **producer-consumer ring** (a fixed circular array with one writer and one reader, each owning one index) that the 4.3BSD DEUNA's transmit and receive rings already were, except that the "own" bit of each DEUNA entry is replaced by the two indices.

### [[sec:id10095-posting-a-buffer-and-reaping]] Posting a buffer and reaping the completions

```
post(q, head):                                       # head: first descriptor of a built chain
    avail.ring[avail_idx mod n] = head               # 1. name the chain
    FENCE                                            # 2. the descriptors and the ring entry are visible...
    avail_idx = avail_idx + 1 (mod 65536)
    avail.idx = avail_idx                            # 3. ...before the device is told there is one more
    FENCE
    if (used.flags & NO_NOTIFY) == 0:                # the device may ask not to be rung (section 2.7.9)
        mmio_write16(notify_addr[q], q)              # 4. the doorbell

reap(q):                                             # called from the interrupt routine, or when polling
    while last_used != used.idx:                     # the device has added finished chains
        FENCE                                        # read the index first, then the element and the data (5.10.3)
        e = used.ring[last_used mod n]               # e.id = head of chain, e.len = bytes written
        complete(e.id, e.len)                        # the class driver reads status, frees the chain
        free_chain(e.id)
        last_used = last_used + 1 (mod 65536)
```

The doorbell is an ordinary 16-bit write to a notification address: the address is the notification area's base plus `queue_notify_off` times the `notify_off_multiplier` (QEMU decodes the queue from the address, `addr / multiplier`; what value the specification asks the driver to write is *unverified*: the code above writes the queue number, which QEMU ignores). The `FENCE` between step 1 and step 3 is the pdp64's statement [[ref:id10100-driver-can-be-sure]]; the processor owes nothing else ([[ref:id10099-processor-owes-the-bus-exactly]]).

A complete read of one sector, from the driver's side, putting the pieces of this section together:

```
blk_read(sector, buf):                               # buf: a physical address of 512 bytes
    h = alloc_hdr();  h.type = 0; h.ioprio = 0; h.sector = sector      # 16 bytes
    s = alloc_status_byte()
    d0 = get_free();  d1 = get_free();  d2 = get_free()
    desc[d0] = { addr: h,   len: 16,  flags: NEXT,         next: d1 }
    desc[d1] = { addr: buf, len: 512, flags: NEXT | WRITE, next: d2 }
    desc[d2] = { addr: s,   len: 1,   flags: WRITE,        next: 0  }
    post(q, d0)
    wait_for_completion(d0)                          # polled or interrupt-driven
    return status_byte(s) == 0
```

### [[sec:id10096-polled-driver-two-ways]] The polled driver, two ways

The two loops side by side, the RK11 of section [[ref:id10053-bus-what-you-already-know]] and the same job as virtio-blk:

```
RK11 (the PDP-11 way)                         virtio-blk (the virtio way)
-------------------------------------------   -----------------------------------------------
write RKDA, RKBA, RKWC                        build 3 descriptors in memory (blk_read above)
write RKCS = READ | GO                        post(q, head)           # one doorbell write
while (RKCS & READY) == 0 : spin              while last_used == used.idx : spin   # reads memory
if RKCS & ERROR : read RKER, reset            status = the byte the device wrote in d2
one command in flight                         up to `size` commands in flight
the registers are this device's               the structures are every device's
```

The polling loop differs only in what it reads: a word of memory, the used index, where the RK11 loop reads a register. The read is an ordinary load as the page's memory type says, not a transaction on the device's link, which is also why a driver can poll the used ring while the device is on the other side of a bridge (inference: the ring is memory the driver owns).

### [[sec:id10097-suppressing-notifications-and-interrupts]] Suppressing notifications and interrupts

Doorbells and interrupts cost time on both sides, so each side can ask the other to stay quiet. Both flags are in the rings' `flags` fields and both are **hints** (a request the other side may, for a short time, not honour; the driver must work either way). The device sets `VRING_USED_F_NO_NOTIFY` (bit 0 of `used.flags`) to say "do not ring the doorbell; I am looking at the available ring anyway". The driver sets `VRING_AVAIL_F_NO_INTERRUPT` (bit 0 of `avail.flags`) to say "do not interrupt; I am polling". A finer scheme exists when feature bit 29 (`VIRTIO_RING_F_EVENT_IDX`) is agreed: each side writes into an extra 16-bit word at the end of its ring the **index** at which it wants to be woken, and the other side then rings or interrupts only when it crosses that number (`virtio_ring.h`: the driver "publishes the used index for which it expects an interrupt at the end of the avail ring"; the host "publishes the avail index for which it expects a kick at the end of the used ring"). A driver may mask a device's interrupts and poll the used ring ([[ref:id10085-driver-may-mask-a-device]]).

## [[sec:id10098-what-the-processor-owes-the-bus]] What the processor owes the bus

**[[sec2:id10099-processor-owes-the-bus-exactly]]** The processor owes the bus exactly three things: a memory type per page, a `FENCE` instruction whose meaning against PCI Express is defined, and atomics that can reach device memory.

**[[sec2:id10100-driver-can-be-sure]]** A driver can be sure a descriptor is visible before it notifies the device: it builds the descriptor and publishes it in the queue, executes `FENCE`, and writes the queue's notification address (the doorbell).

*Commentary.* **Chain.** The RK11 driver of [[ref:id10053-bus-what-you-already-know]] contains no ordering step; its writes reach the device in program order over one bus (*unverified* for models with a cache). PCI Express posts writes, and the driver must order them ([[ref:id10055-pci-express-links-packets-and-configuration]]); multi-core machines add the same need between cores. ARM's `DMB`/`DSB` and device-memory types, and RISC-V's `FENCE` with I/O bits, play the same part (*unverified*). The pdp64's contract has three items: a memory type per page, a `FENCE` whose meaning against PCI Express is defined, and atomics that reach device memory. A virtio device is written against the virtio specification and these three promises alone, without knowing the processor's pipeline. **Impact.** One `FENCE` before the doorbell is the whole ordering rule; `FENCE` is a compiler intrinsic; the memory type is two bits per page-table entry ([[ref:id10290-page-table-entry-is-64]]) and the bus honours it.

## [[sec:id10101-when-an-access-fails]] When an access fails

**[[sec2:id10102-read-or-instruction-fetch]]** A read or instruction fetch of non-existent memory is a precise abort with cause `BUSFAULT`, at the faulting instruction.

**[[sec2:id10103-posted-write-that-times-out]]** A posted write that times out, and an uncorrectable memory error, are machine checks: imprecise and not restartable. A `FENCE` before a probe makes even a posted write precise at a known point.

**[[sec2:id10104-prober-and-probew-test-whether]]** `PROBER` and `PROBEW` test whether an address can be read or written without faulting.

**[[sec2:id10105-resetting-the-bus]]** Resetting the bus is a write to a register of the root complex, not an instruction.

*Commentary.* **Chain.** On the PDP-11 a read of a missing address takes the bus-error trap through vector 4 (`T_BUSFLT`, `pdp/scb.s`), which the kernel could not restart; V7's `nofault` idiom (`m40.s`: set `nofault`, touch the address, clear it) existed to probe for devices without dying. The pdp64 makes the read timeout a precise, restartable abort, and `PROBER` and `PROBEW` do what the idiom did; a driver handles a missing device in a few lines of ordinary fault handling. x86 machine checks and ARM's `SError` correspond to the imprecise class, and PCI returns all ones for a read of a removed device (both *unverified*), which every driver must learn to distrust; the pdp64 returns all ones only for an empty configuration position ([[ref:id10073-read-of-a-configuration-position]]). **Impact.** A timeout counter in the bridge and a way to make a read abort precise.

## [[sec:id10106-atomics-on-the-bus]] Atomics on the bus

**[[sec2:id10107-atomics-are-defined]]** The atomics are defined on a monitor: a load-linked takes a reservation, a write by any initiator clears it, and a store-conditional succeeds only if it is intact; the Unibus's `DATIP`/`DATO` locked pair is not an architectural primitive.

**[[sec2:id10108-device-that-writes-memory-shared]]** A device that writes memory shared with a core takes part by clearing reservations.

**[[sec2:id10109-device-atomic-needs-write]]** An atomic that a device makes through the IOMMU needs write permission on the page, as a device's write does, and is refused with a fault cause of its own (`atomic`, beside `no-write`, in the fault record), so that a device atomic is never mistaken for a plain refusal; version 1 has no device atomics and the unit refuses every one. The memory that devices write, the DMA buffers, is uncached, where a core's atomic takes a fault ([[ref:id10394-atomic-memory-must-be-ordinary]]), so no core and no device ever depends on an atomic that the machine did not keep whole.

*Commentary.* **Chain.** PDP-11: the locked read-modify-write `DATIP`/`DATO` (*unverified* here; `decisions-pending.md` records it). VAX: interlocked instructions (`BBSSI`, `BBCCI`, `ADAWI`, `INSQHI`, checked in `decisions-pending.md` against the VAX-11 Architecture Reference Manual). Both lock; a lock is simple and a bottleneck as cores multiply. RISC-V `LR`/`SC` and AArch64 exclusive loads and stores use a monitor, which maps onto AXI exclusive access, at the cost of forward-progress rules; large systems also have atomics that perform the operation at the memory (all *unverified* here). The pdp64 chose the monitor. **Impact.** Lock words and lock-free structures use the atomics of chapter [[chap:id01007|n]]; C11 atomics lower to them; the hardware needs a reservation monitor and an exclusive access, not a bus lock.

## [[sec:id10110-iommu-a-page-table-per-device]] The IOMMU: a page table for each device

A device that is a bus master (section [[ref:id10076-dma-coherence-and-the-hand-off]]) can write wherever its packets say, and a descriptor is only an address the driver gave it. If the driver is wrong, or the device is, or the device has been modified by an attacker, that address can be the kernel's. The chain: on the PDP-11 the map registers of [[ref:id10053-bus-what-you-already-know]] (`UBMAP` at `0o170200`) existed so that an 18-bit address could reach more memory, and as a side effect limited what a device could reach; the VAX Unibus adapter kept them (`ubareg.h`). The **IOMMU** (input-output memory management unit: a translator between the device's addresses and memory's addresses, with a page table of its own for each device, as the processor's MMU has for each program) makes the limit the purpose. A device is given **device addresses** (also called I/O virtual addresses) in its descriptors; the IOMMU walks that device's table to turn each into a physical address, and refuses the access if the table has no entry or the entry forbids that kind of access. The table is per device (the unit is a **domain**: a set of mappings that one or more devices share), so a network card can reach its buffers and nothing else.

An IOMMU is part of the design. The five recommendations of the synthesis in `decisions-pending.md` (F25) are accepted: translation is on by default; each device is its own domain; descriptors contain no kernel pointers (a device never sees an address that is useful to an attacker as the address of kernel data); the mappings of the rings, which stay put for the life of the queue, are permanent; and a small buffer is **bounced** (copied into a buffer mapped for the device, so the device cannot reach the page that holds other data). The IOMMU's leaf entry shares bits 0 to 39 with the processor's page-table entry, and bits 40 to 63 are free. 

Without translation a device addresses all of memory, and a user-space driver can direct its device to write anywhere in memory.

**[[sec2:id10111-device-is-identified]]** A device is identified by the 16-bit requester identity of PCI Express, in one identity space. The device table is a directory of 512 entries of 8 bytes, each pointing to a leaf page of 128 device entries of 32 bytes (a 9 and a 7 bit split, one page each). A mode field says blocked, one level or two levels; the unit is **blocked at reset**.

**[[sec2:id10112-when-a-device-is-assigned]]** When a device is assigned to a guest the unit translates in two levels: **level A**, which the guest writes, turns a device address into a guest-physical address, and **level B**, which the hypervisor writes, turns that into a physical address. The device table that the unit reads stays the host's; the guest sees a virtual unit with the same registers, which the hypervisor traps and forwards ([[ref:id10371-device-can-be-assigned]]), and there is no guest-visible hardware ring in version 1.

**[[sec2:id10113-device-entry-is-32-bytes]]** A device entry is 32 bytes: a valid bit V, a mute bit MUTE, the stages (A, B, or A then B), the levels of each stage, a domain tag and a guest tag, two root words, and one word reserved for the interrupt table. Reserved bits must be zero or the device is refused. There is **no bypass mode**.

**[[sec2:id10114-leaf-entry-has-v-r]]** The leaf entry has V, R, W and the page number, and W requires R. The bits X, U, G and the memory type must be zero; A and D are ignored. Large pages are allowed, with 3, 4 or 5 levels for each device. Bits 40 to 63 are not allocated.

**[[sec2:id10115-there-is-one-unit]]** There is one unit, at the root complex, and its registers are in the root complex's own block, not a PCI Express function, so that it exists from reset. A third-party switch that lets two devices reach each other directly is invisible to the unit; such devices form a **group** that is assigned together, which is the one exception to "each device its own domain".

**[[sec2:id10116-unit-refuses-a-device]]** The unit refuses a device's write to a page of the hypervisor's arena of second-stage tables ([[ref:id10367-guest-never-sees-a-stale]]), as it refuses a device's write to a system register, and counts it. A refused read is answered with an error completion; a refused posted write is dropped and counted. Every refusal is logged in a ring in memory, with an interrupt, a sticky overflow bit and count, and a per-device mute bit. A bad table fails closed: never all ones, never a machine check. For a guest, the hypervisor forwards the faults of level A to the guest's virtual log.

**[[sec2:id10117-unit-cached-translations]]** The unit's cached translations are keyed by the requester identity, the guest tag, the domain tag, the page and the level. The commands are invalidate device, domain, guest and all, and sync. The hardware discards every cached translation on a change of the device-table pointer, on the reset bit and on reset. Invalidate device does not complete until the device's requests in flight are finished or refused. A guard blocks a device whose guest is being invalidated. An implementation may discard more. The tables and the cache of a domain are reset together or not at all ([[ref:id10316-reset-leaves-no-cached-translation]]).

**[[sec2:id10118-guest-tag-has-the-same]]** The guest tag has the same number space and width as the processor's: 16 bits, handed out by the hardware ([[ref:id10363-gtbr-holds-the-whole]]), and 0 is the host. When the hardware hands out a tag it first discards by that tag the translations that the unit holds. Resetting a guest is the hypervisor's duty: block its devices, invalidate its translations, then reset.

**[[sec2:id10119-unit-does-not-offer-translation]]** The unit does not offer translation requests (ATS or page requests) in version 1: it answers a translation request with an error.

**[[sec2:id10120-registers-are-64-bits-wide]]** The registers are 64 bits wide at 8-byte spacing. The first eight are those of the common device pattern, with the command ring: ID, CONTROL, STATUS, RING_BASE, RING_SIZE, DOORBELL, IRQ and DEVICE (the device-table pointer); then CAPS, the fault-ring registers and the invalidate register. Both a command ring and an invalidate register are on one executor.

**[[sec2:id10121-unit-own-interrupt]]** The unit's own interrupt is a wired line to the processor like the timer's.

The driver's side (the buffers, the uncached mappings and the order of the writes) is in [[ref:id10242-dma-and-the-buffer-memory]].

With no address bit that says "device", another device's window is an ordinary address, so one device may DMA into another's window, and only when the first device's table in the IOMMU maps that window: the kernel decides, and nothing is mapped by default ([[ref:id10064-no-bit-of-the-physical]]). Details tbd: whether the unit itself refuses a mapping onto the processor's own registers (the timer, the interrupt controller, the unit), and how a PCI Express switch that can pass a transfer from one port to another is held to the unit's permission. In virtio the feature bit `VIRTIO_F_ACCESS_PLATFORM` (33) states that the addresses in a device's descriptors are subject to the platform's translation; ([[ref:id10089-handshake-status-and-features]]).

## [[sec:id10122-bus-what-was-checked]] What was checked, and what was not

The specifications of PCI Express and virtio are not on this machine. What the facts rest on:

* **Linux headers** (`/usr/include/linux/pci_regs.h`, `virtio_pci.h`, `virtio_config.h`, `virtio_ring.h`, `virtio_blk.h`, `virtio_ids.h`): configuration-space header offsets and the command, status and header-type bits; base-address register fields and the all-ones sizing rule; capability-list fields; the MSI-X record, table entry, mask and size fields; link speed and width codes; the virtio vendor-specific capability layout and `cfg_type` values; the common configuration field order (offsets computed from it); status bits; feature bits 28, 29, 32, 33 and 36; the descriptor, available ring and used ring, their flags and alignments; the virtio-blk header, request types and status values; the device types.
* **QEMU sources** (`<work>/qemu-src`): vendor ID 0x1AF4 and device-ID base 0x1040; the ECAM shifts (`pcie_host.h`); the doorbell decoding (`virtio_pci_notify_write`); MSI-X entry layout and mask handling; the BAR sizing mask; the tree vocabulary of `docs/pcie.txt`.
* **2.11BSD** (`<work>/unixtree/2.11BSD/sys`): the RK11 register structure and bits (`pdpuba/rkreg.h`), `rkstart` (`pdpuba/rk.c`), `rkprobe` (`autoconfig/rkauto.c`), the RK11 at `0o177400` (`pdpstand/rk.c`), its vector `0o220` at level 5 and vector 4 as the bus error (`pdp/scb.s`), `br4` to `br7`, the UNIBUS map and `mapalloc` (`h/uba.h`, `pdp/machdep.c`), the console at `0o177560` and its `dlrbuf` (`pdp/cons.c`), `lpcs`/`lpdb` (`pdpuba/lp.c`), the soft Unibus map `sofub_alloc` and `sofub_relse` for 22-bit Q-bus machines (`pdp/machdep.c`), the `Q22` and `UNIBUS_MAP` options and the model lists (`doc/2.10/setup.2.10/a.t`), and the Q-bus devices named in `intro(4)` and `qe(4)`.
* **DEC handbooks** (bitsavers.org `pdf/dec/pdp11/handbooks/`, scans with a text layer, read in the PDF; cited by printed page): *PDP-11 Bus Handbook* 1979 (`PDP-11_Bus_Handbook_1979.pdf`, part 1 the Unibus, part 2 the LSI-11 bus: Unibus I/O page and 18-bit address p. 7, Unibus lines p. 21, the LSI-11 bus lines p. 97, daisy-chain grants pp. 97, 104-105, 115-116, cycles and addressing pp. 106-108, `BBS7` and the I/O page p. 107-108, parity pp. 113-114, interrupts pp. 117-122); *Micro/PDP-11 Handbook* 1983-84 (EB-24944-18: the term Qbus p. 11, the PDP-11/03 and 11/23 history p. 19, the Q22 backplane label p. 28, the extended bus pp. 247-248, cycles including `DATBI`/`DATBO` pp. 251-253, block mode pp. 263-267); *LSI-11 Processor Handbook* 1975-76 (the multiplexed lines and daisy-chained grants p. 1-3). The Computer History Wiki (gunkies.org) page on the QBUS was read as a pointer only and nothing here rests on it alone.
* **4.3BSD** (`unixtree/4.3BSD/usr/src/sys`): `nexus.h` (`NEX780`, `NEXSIZE`, the nexus types), `autoconf.c` (`probenexi`, `unifind`, `badaddr`), `ubareg.h` (`UMEM780`, `UBA_PURGE780`, `uba_brrvr`), `if_de.c` (the DEUNA ring ownership flags). V7 `m40.s` for `nofault`.
* **Unverified** (general knowledge): `MSYN`/`SSYN` and NPR priority above interrupts (the Unibus side; the Unibus grant passing and 18 address lines and 8 KB I/O page are checked, BH pp. 7, 18, 21); the locked `DATIP`/`DATO` as hardware; lane counts beyond x8; the kinds of TLP, posting and completions; the negotiation of width and speed; the dates and lineage of PCI and PCI Express; that an empty configuration position reads all ones on real hardware; PCI Express emulation of the interrupt pins; the way MSI varies its data; that writing 0 to `device_status` resets; the value the specification asks to be written to a doorbell (QEMU ignores it); that the specification asks for a barrier between publishing the available index and reading the used flags; the older virtio numbering; PCI Express hot-plug signalling; Amiga AutoConfig, NuBus, Thunderbolt; the cache behaviour of PDP-11 models; the architectures named in the commentaries as "modern comparables".
