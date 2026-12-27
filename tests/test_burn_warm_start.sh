#!/bin/bash
# Does a burn that restarts take the queue its last run kept, instead of reading the corpus first?
#
#     bash tests/test_burn_warm_start.sh
#
# queue_save, queue_warm and pool_interval_start are read out of tools/prereset_backfill.sh and run beside stubs.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
cd "$t" || exit 1
mkdir -p tools puzzles runs
printf 'print("s-3")\nprint("s-4")\n' >tools/failed_inputs.py
echo '{}' >puzzles/index.json
for fn in queue_save queue_warm pool_interval_start; do
  eval "$(sed -n "/^$fn() {/,/^}/p" "$REPO/tools/prereset_backfill.sh")"
done
RUNS="$t/runs" DRY_RUN=0 WAVE_WHAT=Annotate
declare -A POOL_RUNS=([11]=s-1) LAUNCH_CHECK=() LAUNCH_PATH=()   # the script declares these at top level
AHEAD_PID="" AHEAD_F="" AHEAD_TOLD=""

queue=(s-0 s-1 s-2 s-3 s-4 s-5) at=2
queue_save
check "what is in flight and what is queued are kept, each once" "s-1 s-2 s-3 s-4 s-5" "$(tr '\n' ' ' <runs/.queue | sed 's/ $//')"
queue=() at=9 POOL_WARM=0
queue_warm; rc=$?
check "a restart takes them, less what failed since" "0 1 0 s-1 s-2 s-5" "$rc $POOL_WARM $at ${queue[*]}"
WAVE_WHAT=fields queue=(x-1) at=0; queue_save
check "another phase's list is not kept over it" "5" "$(grep -c . runs/.queue)"
WAVE_WHAT=Annotate

touch -d '4 hours ago' runs/.queue
queue_warm; check "an old one is not taken" 1 $?
touch runs/.queue; touch -d '2 days ago' puzzles/index.json
queue_warm; check "nor one with an index over a day old" 1 $?
touch puzzles/index.json; rm runs/.queue
queue_warm; check "nor one that is not there" 1 $?

# The first turn: the width is read before the re-plan, which reads the backlog too (POOL_PLANNED=1).
said=""
set_width() { said="$said width"; wide=2; }
pool_replan() { said="$said plan:$POOL_PLANNED"; }
pool_read_changed() { said="$said read"; }
weekly_read() { :; }
pool_mark() { :; }
pool_live() { echo 0; }
cloud_share() { :; }
turn() {
  POOL_MARK_US=0 said="" wide="" queue=(s-1 s-2) at=0 POOL_REORDER=1 POOL_REPLANNED_US=${2:-0} POOL_SYNC_SECS=600 POOL_REPLAN_DUE=0
  POOL_REPLAN_MIN_SECS=1 POOL_PLANNED=0 POOL_FOOT_SHORT=0 POOL_WARM=$1
  pool_interval_start >/dev/null
}
turn 1; check "a kept queue starts runs beside its re-plan" " width plan:1 read width" "$said"
turn 0; check "a queue just read is ordered first, as ever" " plan:0 read width" "$said"
# Within the hour a plan is due only once the reader of changed puzzles has one for it, and then once.
lately=$(( ${EPOCHREALTIME/[.,]/} - 5000000 ))
turn 0 "$lately"; check "none is due within the hour" " width" "$said"
: >runs/.rows_joined
turn 0 "$lately"; check "but where a changed puzzle may join" " plan:0 read width" "$said"
turn 0 "$lately"; check "and once for it" " width" "$said"

exit $((fails > 0))
