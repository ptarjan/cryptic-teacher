#!/bin/bash
# Temporary, on this working branch alone: does the marks test go red when a rule is broken?
cd "$(dirname "$0")/.."; R=$PWD
broke() {
  T=$(mktemp -d); for f in $(ls -A | grep -vE '^(tools|tests)$'); do ln -s "$R/$f" $T/$f; done
  cp -r tools tests $T; cd $T; cp $2 $T/before; sed -i "$1" "$2"
  cmp -s $2 $T/before && echo "NOT BROKEN: $3"
  if python3 tests/test_browser_marks.py > out.log 2>&1; then echo "GREEN: $3, $(grep -c . out.log) lines"
  else echo "RED: $3, $(grep -c FAIL out.log) failed"; grep FAIL out.log | head -2; tail -1 out.log; fi
  cd $R
}
broke 's/^$//' tools/provenance.py "nothing changed"
broke 's/r = 0 if b and f else 2 if b else 3 if f else 4/r = 0/' tools/validate_link.py "ranking dropped"
broke 's/key=lambda f: (f\[0\] == "link", -len(f\[1\]), f\[3\])/key=lambda f: f[3]/' tools/validate_link.py "longest first dropped"
broke 's/if len(want) < 3 or bare(gives) != want or got == want:/if len(want) < 3 or got == want:/' tools/fetch_puzzle.py "note on any block"
broke 's/the other {ours}/another {ours}/' tools/provenance.py "sentence reworded"
exit 1
