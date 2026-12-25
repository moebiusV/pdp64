	.text
	mfsr r1, ptbr
	mtsr ptbr, r1
	mfsr r2, epc
	mtsr epc, r2
	mfsr r3, eva
	mfsr r4, ecause
	mfsr r5, usp
	mtsr usp, r5
	mtsr ssp, r6
	mfsr r7, epsw
	mtsr vbr, r8
	mfsr r9, mmuctl
	mtsr asid, r10
	mfsr r11, cpuid
	; a symbol that the program defines or declares with such a name is a symbol; the operand of mfsr and mtsr is still the register
ptbr:	mfsr r1, ptbr
	.data
epc = 5
vbr = 6
	.byte epc, vbr
	.globl usp
	.quad usp
	.quad "ptbr"
