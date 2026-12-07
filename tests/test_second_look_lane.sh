#!/bin/bash
# The second look's side lane (tools/prereset_backfill.sh look_tick, look_flush,
# look_drain), driven for real with stub jobs: nothing launches without the switch
# file; flagged lights to solve again are queued before the picker's puzzles; at
# most LOOK_WIDTH jobs run at once; finished looks are committed LOOK_BATCH at a
# time (one worker_commit_looks call); a failed job is marked and not picked again;
# look_drain waits for the jobs in flight and commits what is left, then launches
# nothing more.
#
#     bash tests/test_second_look_lane.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
fails=0
check() { if [ "$2" = "$3" ]; then echo "  ok: $1"; else
  echo "  FAIL: $1"$'\n'"    expected: $3"$'\n'"    got:      $2"; fails=$((fails + 1)); fi; }

SCRIPT=tools/prereset_backfill.sh
for fn in look_rest look_live look_marked look_flush look_may_launch look_refill look_tick look_drain; do
  block="$(sed -n "/^$fn() {/,/^}/p;/^$fn() {.*}\$/p" "$SCRIPT")"
  [ -n "$block" ] || { echo "  FAIL: $fn not found in $SCRIPT"; exit 1; }
  eval "$block"
done

d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
calls="$d/calls"; : >"$calls"
LOOK_DIR="$d/look"; mkdir -p "$LOOK_DIR"
export CT_WORKTREE_ROOT="$d"
switch="$d/second-look.sweep"
WORKER_JOB=test DRY_RUN=0 POOL_HOLD=0 wide=3 POOL_YIELD_SECS=60 EXHAUSTED=90
LOOK_WIDTH=2 LOOK_BATCH=2
LOOK_QUEUE=() LOOK_SWITCH="" LOOK_PAUSE_US=0 LOOK_ROOM_US=0 LOOK_ROOM=0 LOOK_RESOLVE_US=0 LOOK_LOOKED=0
alert() { echo "ALERT $*" >>"$calls"; }
past_deadline() { return 1; }
pool_pressed() { return 1; }
weekly_read() { echo 10; }
worker_commit_looks() { echo "COMMIT $*" >>"$calls"; }
FLAGGED="" PICKED="" PICK_RC=0
python3() {
  case "$1 $2" in
    "tools/second_look.py --switch") echo "$switch" ;;
    "tools/resolve_flagged.py --ids") echo "$FLAGGED" ;;
    "tools/prereset_plan.py --second-look") echo "second-look picker asked, skipping: ${*:4}" >>"$calls"
      [ "$PICK_RC" -eq 0 ] || return "$PICK_RC"
      # an id already given out (it is looked at now) or marked is not given again
      local w; for w in $PICKED; do
        case " ${*:4} " in *" $w "*) continue ;; esac
        grep -qxF "$w" "$d/given" 2>/dev/null && continue
        echo "$w"
      done | tee -a "$d/given" ;;
  esac
  return 0
}
# A lane job: records its kind, holds its .run marker a moment, then ends as a
# look does (.done) or, for ids starting with "bad", fails (.fail, exit 3).
worker_lane_job() {
  local id="$1" kind="$2" dir="$3"
  echo "JOB $kind:$id" >>"$calls"
  echo "$BASHPID" >"$dir/$id.run"
  sleep 0.3
  case "$id" in
    bad*) echo 3 >"$dir/$id.fail"; rm -f "$dir/$id.run"; return 3 ;;
  esac
  [ "$kind" = resolve ] || : >"$dir/$id.done"
  rm -f "$dir/$id.run"
}
jobs_started() { grep -c '^JOB' "$calls"; }
wait_idle() { local i; for i in $(seq 1 50); do [ "$(look_live)" -eq 0 ] && return 0; sleep 0.1; done; return 1; }

echo "without the switch file nothing is asked or launched"
PICKED="a b c"
look_tick >/dev/null
wait_idle
check "no job, no picker call" "$(jobs_started) $(grep -c 'picker asked' "$calls")" "0 0"

echo "dry run does nothing even with the switch"
: >"$switch"
DRY_RUN=1 look_tick >/dev/null
check "no job" "$(jobs_started)" 0
DRY_RUN=0

echo "with the switch: flagged re-solves first, then looks, at most LOOK_WIDTH at once"
FLAGGED="r1" PICKED="a b c bad1"
look_tick >/dev/null
check "the first two jobs are the re-solve, then the first look" \
  "$(grep '^JOB' "$calls" | tr '\n' ' ')" "JOB resolve:r1 JOB look:a "
check "two in flight, not three" "$(look_live)" 2
look_tick >/dev/null
check "a tick with the lane full launches nothing more" "$(jobs_started)" 2
wait_idle
check "r1 left no .done (a re-solve commits its own), a has one" "$(ls "$LOOK_DIR" | tr '\n' ' ')" "a.done "

echo "one look waiting is under the batch: not committed yet"
look_tick >/dev/null
check "no commit, and the next two are launched" "$(grep -c '^COMMIT' "$calls") $(jobs_started)" "0 4"
wait_idle
check "markers: a, b, c done" "$(ls "$LOOK_DIR" | tr '\n' ' ')" "a.done b.done c.done "

echo "a batch of LOOK_BATCH is committed in one call, its markers cleared"
look_tick >/dev/null
check "one commit naming the done looks" "$(grep '^COMMIT' "$calls")" "COMMIT a b c"
wait_idle
check "counted, markers gone but the failure stays so it is not picked again" \
  "$LOOK_LOOKED $(ls "$LOOK_DIR" | tr '\n' ' ')" "3 bad1.fail "
check "the picker skips every marked id" "$(look_marked | tr '\n' ' ')" "bad1 "
wait_idle

echo "look_drain commits the rest and launches nothing more"
: >"$calls"
: >"$LOOK_DIR/z.done"
LOOK_QUEUE=("look:q")
look_drain >/dev/null
check "forced out under the batch size, in one commit" "$(grep '^COMMIT' "$calls")" "COMMIT z"
check "after the drain the lane rests: nothing launched" \
  "$(look_tick >/dev/null; wait_idle; jobs_started)" 0

echo "a failing picker rests the lane and says why"
: >"$calls"
LOOK_QUEUE=() LOOK_PAUSE_US=0 FLAGGED="" PICK_RC=1
look_tick >/dev/null
check "one alert, no job" "$(grep -c '^ALERT' "$calls") $(jobs_started)" "1 0"

echo
[ "$fails" -eq 0 ] && echo ok || { echo "$fails FAILED"; exit 1; }
