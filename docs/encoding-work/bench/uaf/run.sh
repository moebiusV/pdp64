#!/bin/sh
# run.sh TRACEDIR OUTFILE: the retirement model over the 18 traces for each K, mode (drained slab pages) and lmode (large regions kept per class)
# (needs retire built: gcc -O2 -o retire retire.c)
T=$1; O=$2; : > $O
for t in $T/tr-*; do for k in 0 1 2 3 4 7 12; do for m in 0 1; do for l in 0 1; do
  [ $k = 0 ] && [ $m = 1 ] && continue
  [ $l = 1 ] && [ $m = 0 ] && continue
  echo "$t $k $m $l"; done; done; done; done | xargs -P 12 -L1 sh -c './retire $0 $1 $2 $3 | sed "s|^|$(basename $0) L=$3 |"' >> $O
sort -o $O $O
