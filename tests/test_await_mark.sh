#!/bin/bash
# Does worker_await_preamble report a puzzle held only when its committed file holds the mark?
#
#     bash tests/test_await_mark.sh
#
# The function is read out of tools/puzzle_worker.sh into a scratch repo.
# 1. The mark is new: it is committed, and nothing is parked.
# 2. HEAD holds the mark already (a sibling run's): success, nothing parked.
# 3. The marking succeeds and changes nothing, and HEAD holds no mark: the
#    puzzle is parked on its inputs with an alert. Unparked, it is picked and
#    paid for again on every pass.
# 4. The marking itself fails: parked the same way.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/puzzle_worker.sh"
block="$(sed -n '/^worker_await_preamble() {/,/^}/p' "$SCRIPT")"
if [ -z "$block" ]; then echo "FAIL tools/puzzle_worker.sh no longer defines worker_await_preamble()"; exit 1; fi
eval "$block"
fails=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else
  echo "FAIL $1"$'\n'"    expected: $3"$'\n'"    got:      $2"; fails=$((fails + 1)); fi; }

ALERTS="" PARKED="" DISCARDED="" LOCKED=0 MARK=write
alert() { ALERTS="$ALERTS$*"$'\n'; }
index_lock() { LOCKED=$((LOCKED + 1)); }
index_unlock() { LOCKED=$((LOCKED - 1)); }
discard_puzzle() { DISCARDED="$DISCARDED$1 "; }
puzzle_spec() { printf '%s.json' "$1"; }
puzzle_specs() { local -n _specs="$2"; _specs=("$1.json"); }
worker_commit() { local msg="$1"; shift; git commit -q -m "$msg" -- "$@"; index_unlock; }
python3() {
  case "$1 $MARK" in
    "tools/await_preamble.py write") printf '{\n "awaitsPreamble": true\n}\n' >"$2.json" ;;
    "tools/await_preamble.py nothing") echo "await_preamble: $2 awaits its preamble" ;;
    "tools/await_preamble.py refuse") echo "await_preamble: $2 holds a themeClue already"; return 1 ;;
    "tools/failed_inputs.py "*) PARKED="$PARKED$2 $3 $4 " ;;
  esac
}
# shellcheck disable=SC2034  # read by the function under test
WORKER_JOB="test burn"
tree="$(mktemp -d)"
cd "$tree" || exit 1
git init -q
git config user.name "await mark test"
git config user.email "await-mark-test@example.invalid"
for id in p-1 p-2; do printf '{\n "id": "%s"\n}\n' "$id" >"$id.json"; done
git add . && git commit -q -m base

run() { ALERTS="" PARKED="" DISCARDED=""; worker_await_preamble "$1" "1A 2D" >"$tree/out"; }

run p-1
check "a new mark is committed" "$(git show HEAD:p-1.json | grep -c awaitsPreamble) $PARKED$ALERTS" "1 "
run p-1
check "a mark HEAD holds already is success" "$(grep -c 'marked already' "$tree/out") $PARKED$ALERTS" "1 "

MARK=nothing
run p-2
check "a mark that did not stick is parked" "$PARKED" "record annotate p-2 "
check "and is not reported as held" "$(grep -c 'awaits its preamble' "$tree/out")" 0
check "and says why" "$(grep -c 'holds no mark' <<<"$ALERTS")" 1
MARK=refuse
run p-2
check "a refused mark is parked" "$PARKED" "record annotate p-2 "
check "the index lock is let go every time" "$LOCKED" 0

cd / || exit 1
rm -rf "$tree"
[ "$fails" = 0 ] && echo "await mark: all checks passed" || { echo "$fails failed"; exit 1; }
