	.text
	nop
	; a name in double quotes is a symbol whatever it looks like (f64, r5, sp, a system register); in a data directive a quoted name that an operator follows is an expression, not a string
"f64" = 5
"r5" = 3
"sp" = 4
"ptbr" = 20
	.data
	.quad "f64"+4
	.quad "f64"-1
	.long "f64" * 2
	.quad "r5", "sp" + 1, "ptbr" ^ 1
	.byte "ab", "c"
