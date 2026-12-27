#!/bin/bash
# handle_failed_run (tools/prereset_backfill.sh): what is done with each kind of run that failed, and whether it counts
# as a failure of the wave (its status, 0). The rules are tools/worker_verdict.py's FAILED table.
#
#     bash tests/test_failed_run.sh
# shellcheck disable=SC2329  # the stubs are called by the function under test
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
. tests/_check.sh
check() { got_want_indented "$@"; }
. tools/puzzle_worker.sh
for fn in handle_failed_run pool_turn_limited; do
  block="$(sed -n "/^$fn() {/,/^}/p" "${BURN_SH:-tools/prereset_backfill.sh}")"
  [ -n "$block" ] || { echo "FAIL tools/prereset_backfill.sh no longer defines $fn()"; exit 1; }
  eval "$block"
done
RUNS=$(mktemp -d)
id=failed-$$ run="/tmp/ct-prereset-failed-$$"
trap 'rm -rf "$RUNS" "$run".*' EXIT
worker_flagged() { grep -q "safeguards flagged" "$4" 2>/dev/null || return 1; echo "FORGET $1 resumed=${5:-}"; }
worker_failed() { echo "KEEP $*"; return 1; }
pool_land() { echo "LAND $*"; }
failed() {   # text bag? resumed? -> its steps and status
  rm -f "$run".* "$RUNS/$id".*
  [ -z "$1" ] || printf '%s\n' "$1" >"$run.txt"
  [ -z "$2" ] || echo "$id" >"$RUNS/$id.bag"
  [ -z "$3" ] || : >"$run.resumed"
  { handle_failed_run "$id" Annotate 2>/dev/null; echo "$?"; } | grep -v ' failed: ' | sed "s#$RUNS#R#g; s#$run#T#g; s#$id#ID#g" | paste -sd'|'
}
KEEP="KEEP ID Annotate T.resume R/ID.sid"
FLAG="API Error: safeguards flagged this message" TURNS="Error: Reached max turns (52)"
check "cut off by a limit: its conversation is kept, a failure of the wave" "$(failed "usage limit" "" "")" "$KEEP|0"
check "one that left no word is the same" "$(failed "" "" "")" "$KEEP|0"
check "the API refused its conversation: forgotten, no failure of the wave" "$(failed "$FLAG" "" "")" "FORGET ID resumed=|1"
check "and it was a resumed one" "$(failed "$FLAG" "" 1)" "FORGET ID resumed=1|1"
check "a bag out of turns is landed, and judged after it" "$(failed "$TURNS" 1 "")" "LAND ID Annotate turn|1"
check "a single run out of turns is resumed" "$(failed "$TURNS" "" "")" "$KEEP|0"
check "a bag the API refused is forgotten, whatever its turns" "$(failed "$TURNS"$'\n'"$FLAG" 1 "")" "FORGET ID resumed=|1"
check "a bag cut off by a limit is resumed" "$(failed "usage limit" 1 "")" "$KEEP|0"
check "its last words are logged" "$(printf 'a\nb\n' >"$run.txt"; handle_failed_run "$id" Annotate | grep -c "^  \[$id\] failed: [ab]$")" 2
WORKER_TOOLS="$RUNS/none"
check "no verdict: taken for cut off, and said" \
  "$(failed "$TURNS" 1 "" | sed 's/ (none: .*) / /')" "  [ID] NO VERDICT on its failed run — taken for cut off, its conversation kept to resume|$KEEP|0"

[ "$fails" = 0 ] && echo "failed run: all checks passed" || echo "failed run: $fails FAILED"
exit $((fails > 0))
