#!/bin/bash
# Every check: the syntax tests, the assembler and linker tests, the encoding checks, the manual, the simulator, timing, relaxation and flag tests, QEMU, the LLVM back end.
#
# A failure of ANY sub-check fails this script (exit status 1), and the last line says so.  Before errata 244 it did not: several checks were piped into `tail`, `grep -c`
# or `head`, which gave the pipeline the status of the filter (`relax: 58 run, 2 failed` exited 0), and one printed its own `ok` whatever happened.  Now each check
# (1) runs with its whole output saved and its own exit status is read, (2) is read again by its summary line, which must be there and must say what the baseline says:
# zero failures and at least the baseline number of runs (a check that ran fewer tests than before fails, so a check that quietly stops finding its tests is caught), and
# (3) may not print a line that begins with FAIL, DIFF or BAD.  The summary lines are printed as before; a failing check prints the end of its output and the rest still run.
# A check that needs a sibling tool that may be absent (QEMU, the LLVM back end) says `skipped` out loud, and the last line names what was skipped.
#
#   tools/check-all.sh       all checks, in order; HBNF and HBNF_TEMPLATES as in tools/build-as64.sh
#   last line:  check-all: ok (N checks)      or      check-all: FAILED (K of N checks: name name ...)      (exit status 0 or 1)
#
# `set -o pipefail` is on, and no check is in a pipeline whose status is not read.  When a baseline grows (a new test), raise the number here.
set -u -o pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
n=0; nfail=0; failed=; skipped=
PY=python3

# run NAME CMD... : run one check with its output saved in $out, read its exit status; sets $bad (empty: so far well)
run() {
	cur=$1; shift
	n=$((n + 1))
	out=$T/$n.out
	"$@" > "$out" 2>&1
	rc=$?
	bad=
	[ $rc = 0 ] || bad="exit status $rc"
	# no check may print a failure line and still be called ok
	if grep -Eq '^(FAIL|DIFF|BAD|FATAL)[ :]' "$out"; then bad="${bad:+$bad; }it printed: $(grep -E -m1 '^(FAIL|DIFF|BAD|FATAL)[ :]' "$out" | cut -c1-160)"; fi
}

# expect REGEX [GROUP MIN [ZEROGROUP]] : a line of the output must match the extended regex; the number in its group GROUP must be at least MIN (a count of runs: not fewer
# than the baseline) and the number in ZEROGROUP must be 0 (a count of failures).  The regex is anchored at the start of the line and its groups are written (...)
expect() {
	local re=$1 gmin=${2:-} min=${3:-} gzero=${4:-} line v
	line=$(grep -E -m1 -- "$re" "$out") || { bad="${bad:+$bad; }no line like '$re' in the output"; return; }
	if [ -n "$gmin" ]; then
		v=$(printf '%s\n' "$line" | sed -E -n "s/$re.*\$/\\$gmin/p" | head -n 1)
		if ! [ "$v" -ge "$min" ] 2> /dev/null; then bad="${bad:+$bad; }'$line': ${v:-no number} is less than the baseline $min"; fi
	fi
	if [ -n "$gzero" ]; then
		v=$(printf '%s\n' "$line" | sed -E -n "s/$re.*\$/\\$gzero/p" | head -n 1)
		[ "$v" = 0 ] || bad="${bad:+$bad; }'$line': ${v:-no number} failures, not 0"
	fi
}
# at least MIN lines of the output match the regex
expect_count() {
	local c
	c=$(grep -Ec -- "$1" "$out")
	[ "$c" -ge "$2" ] || bad="${bad:+$bad; }$c lines like '$1', the baseline is $2"
}
# the verdict: print the output (all of it, or the last N lines, or none), or the failure and the end of the output
report() {
	if [ -n "$bad" ]; then
		nfail=$((nfail + 1)); failed="$failed '$cur'"
		echo "check-all: FAIL $cur: $bad"
		tail -n 15 "$out" | sed 's/^/    | /'
		return
	fi
	case $1 in
	0) ;;
	all) cat "$out";;
	*) tail -n "$1" "$out";;
	esac
}

run "syntax tests" tools/check-asmsyntax.sh
expect_count '^ok' 67
report 0; [ -z "$bad" ] && echo "$(grep -c '^ok' "$out") syntax tests ok"

run "as64 and assembler tests" tools/check-as64.sh
expect_count '^ok ' 335
report 0; [ -z "$bad" ] && echo "as64: $(grep -c '^ok ' "$out") assembler tests ok (hand-worked words, refusals with their message, equivalent spellings)"

run "reserved names" $PY tools/check-reserved.py
expect '^check-reserved: ([0-9]+) names tried, [0-9]+ of them quoted by the predicate, ([0-9]+) disagreements' 1 3000 2
report all

run "fpconst" $PY tools/check-fpconst.py
expect '^check-fpconst: ([0-9]+) constants with the exact bits, [0-9]+ refusals as the reference says, ([0-9]+) wrong' 1 11606 2
report all

run "roundtrip-dis" tools/check-roundtrip-dis.sh
expect '^roundtrip-dis: ([0-9]+) programs, ([0-9]+) reproduced from the disassembly; .* ([0-9]+) not assembled \(skipped\)' 1 185
progs=$(sed -n 's/^roundtrip-dis: \([0-9]*\) programs, \([0-9]*\) reproduced.*/\1 \2/p' "$out" | head -n 1)
[ -n "$progs" ] && [ "${progs% *}" = "${progs#* }" ] || bad="${bad:+$bad; }roundtrip: not every program was reproduced ($progs)"
# a source that no longer assembles is skipped by that check, and a skip is a hole: the number of skipped sources may not grow (3 on 2026-11-27)
sk=$(sed -n 's/.* \([0-9]*\) not assembled (skipped)$/\1/p' "$out" | head -n 1)
[ "${sk:-99}" -le 3 ] || bad="${bad:+$bad; }roundtrip: ${sk:-?} sources were skipped because they do not assemble, the baseline is 3"
report all

run "forms" tools/check-forms.sh
expect '^forms: ([0-9]+) runs, [0-9]+ of them with more than one encoding; ([0-9]+) differ' 1 309 2
report all

run "encoding" tools/check-enc.sh
expect '^pdp64: [0-9]+ forms, [0-9]+ leaves laid out as the model does; [0-9]+ vectors \([0-9]+ encodable\), ([0-9]+) mismatches; [0-9]+ decoder patterns, ([0-9]+) mismatches' 1 0 1
expect '^pdp64: ([0-9]+) format vectors, ([0-9]+) differ' 1 104 2
expect '^drift-enc: ([0-9]+) checked, ([0-9]+) differ' 1 621 2
report all

run "grammar encoding" tools/check-grammar-enc.sh
expect '^check-grammar-enc: ok'
expect '^hbdec pdp64: ([0-9]+) parcel sequences, [0-9]+ legal, ([0-9]+) disagreements' 1 262144 2
report all

run "facts" $PY tools/facts.py --check
expect '^facts: ok \(vec: ([0-9]+) bases, core: [0-9]+ bases\)' 1 62
expect '^facts: ok \(vec: [0-9]+ bases, core: ([0-9]+) bases\)' 1 248
report all
run "gen-vec-names" $PY tools/gen-vec-names.py --check
expect '^gen-vec-names: ok'
report all
run "gen-core-names" $PY tools/gen-core-names.py --check
expect '^gen-core-names: ok'
report all
run "vec-glance" $PY tools/vec-glance.py --check docs/encoding-work/vec-isa.md
expect '^vec-glance: .* is current'
report all

run "manual sources" $PY tools/check-manual-src.py
expect '^manual assembly: ok'
expect '^manual numbering: ok \(([0-9]+) names\)' 1 693
expect '^manual measurements: ok \(([0-9]+) keys cited of [0-9]+\)' 1 11
report all
run "lint-literal-numbers" $PY tools/lint-literal-numbers.py
expect '^lint-literal-numbers: 0 literal citations in'
report all
run "mkmanual --check" $PY tools/mkmanual.py --check
report all
run "mkbook --check" tools/mkbook.sh --check
# never skipped: the buildabook check is part of every manual change
if grep -Eiq 'skipp' "$out"; then bad="${bad:+$bad; }mkbook --check skipped something"; fi
expect '^All tokens resolved successfully'
expect '^Preflight: [0-9]+ outline entries matched, 0 entries without files, 0 unmatched files'
report all

run "pcc headers" tools/export-pcc-headers.sh --check
expect '^pcc headers: current'
report all

run "ld64" tools/check-ld64.sh
expect_count '^ok ' 7
report all
run "sim64" tools/check-sim64.sh
expect '^sim64: ([0-9]+) run, ([0-9]+) failed' 1 228 2
report all
run "timing" tools/check-timing.sh
expect '^timing: ([0-9]+) checks, ([0-9]+) failed' 1 44 2
report all
run "exec-enc" tools/check-exec-enc.sh
expect '^exectest-enc: ok'
report all

run "encopt" tools/encopt/check.sh
expect '^status optimal$'
expect '^small: identical to tests/small.expected'
expect '^committed: identical to tests/current.committed'
if grep -Eq 'skipped\)' "$out"; then bad="${bad:+$bad; }encopt skipped part of itself: $(grep -E -m1 'skipped\)' "$out" | cut -c1-120)"; fi
report 0
if [ -z "$bad" ]; then
	echo "encopt: random instances against brute force, small case, current statistics: ok"
	# a NOTE of that check is meant as a warning, not a failure (the grammar moved on since the snapshot of the committed selection): it is shown, not hidden
	grep -m1 '^NOTE:' "$out" | cut -c1-200 | sed 's/^/check-all: encopt, /'
fi

run "relax" tools/check-relax.sh
expect '^relax: ([0-9]+) run, ([0-9]+) failed' 1 60 2
report 1
run "relax mutants" tools/check-relax.sh --mutate
expect '^relax mutants: ([0-9]+) run, ([0-9]+) failed' 1 7 2
report 1

run "feedback" tools/feedback/test-feedback.sh
expect '^feedback tests ok'
report all

# QEMU needs qemu-system-pdp64 (qemu-pdp64/build.sh); without it the check is skipped out loud, and the last line says so
if [ -x "${PDP64_QEMU:-$(dirname "$PWD")/qemu-build/qemu-system-pdp64}" ]; then
	run "qemu" tools/check-qemu.sh
	expect '^qemu: ([0-9]+) run, ([0-9]+) failed, [0-9]+ skipped' 1 131 2
	report 1
else
	echo "check-qemu: skipped (no qemu-system-pdp64; see qemu-pdp64/README.md)"
	skipped="$skipped qemu"
fi

# the security corpus: the probes that find a hole are reported (not failed); the index must agree with what they find (docs/security-corpus.md)
run "security corpus" tools/check-sec.sh --check
expect '^sec-open: [0-9]+ found, [0-9]+ passed \(fixed\), ([0-9]+) broken' 1 0 1
expect '^check-sec: ([0-9]+) holes indexed, [0-9]+ probes found in the index' 1 84
expect '^check-sec: [0-9]+ holes indexed, ([0-9]+) probes found in the index' 1 30
report 0; [ -z "$bad" ] && tail -n 2 "$out"

# the LLVM back end: a sibling checkout with its generated tables and a built llc
LLVMD=${LLVM_PDP64:-$(dirname "$PWD")/llvm-pdp64}
LLCX=${LLC:-}
for c in "$(dirname "$PWD")/llvm-build-22/bin/llc" "$(dirname "$PWD")/llvm-build/bin/llc"; do
	[ -z "$LLCX" ] && [ -x "$c" ] && LLCX=$c
done
if [ -x "$LLVMD/check.sh" ] && [ -n "$LLCX" ] && [ -x "$LLCX" ]; then
	run "llvm tables" env LLVM_PDP64="$LLVMD" $PY tools/gen-llvm-td.py --check
	report all
	run "llvm" env LLC="$LLCX" "$LLVMD/check.sh" --no-c
	expect '^llvm tests: ([0-9]+) passed, ([0-9]+) failed' 1 90 2
	report 0; [ -z "$bad" ] && grep -E '^llvm tests:' "$out"
else
	echo "check-llvm: skipped (no ../llvm-pdp64/check.sh or no llc: set LLC=../llvm-build-22/bin/llc)"
	skipped="$skipped llvm"
fi

if [ $nfail -ne 0 ]; then
	echo "check-all: FAILED ($nfail of $n checks:$failed)"
	exit 1
fi
echo "check-all: ok ($n checks${skipped:+; skipped:$skipped})"
