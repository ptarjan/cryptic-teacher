#!/bin/bash
# Does a tick of the nightly go on when its look for answerless puzzles stalls?
#
#     bash tests/test_solve_pick.sh
#
# solve_pick is read out of tools/daily_update.sh and run beside a stub planner.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
cd "$t" || exit 1
mkdir tools
echo 'print("s-9")' >tools/failed_inputs.py
eval "$(sed -n '/^solve_pick() {/,/^}/p' "$REPO/tools/daily_update.sh")"
SOLVE_MAX=5 burn_up=""

echo 'import sys; print("s-1 s-2" if sys.argv[1:] == ["--nightly-pick", "solve", "5", "s-9"] else sys.argv)' >tools/prereset_plan.py
check "the pick is the planner's" "s-1 s-2" "$(solve_pick 2>&1)"
burn_up=1
check "while the burn runs nothing is looked for" "" "$(solve_pick 2>&1)"
burn_up=""

echo 'import signal; signal.pause()' >tools/prereset_plan.py
check "a stalled one is stopped, and the tick goes on with none" " 0" "$(SOLVE_PICK_SECS=1 solve_pick 2>/dev/null) $?"
check "and says so" 1 "$(SOLVE_PICK_SECS=1 solve_pick 2>&1 | grep -c 'the next tick looks again')"

exit $((fails > 0))
