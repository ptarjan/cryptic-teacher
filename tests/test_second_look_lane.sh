#!/bin/bash
# The second look's side lane (tools/prereset_backfill.sh look_tick, look_flush,
# look_drain), driven for real with stub jobs: nothing launches without the switch
# file; flagged lights to solve again are queued before the picker's bags; a look job
# is a BAG of puzzles (one call), counted once however many puzzles it holds; at
# most LOOK_WIDTH jobs run at once; finished looks are committed LOOK_BATCH puzzles
# at a time (one worker_commit_looks call); a failed bag marks every puzzle in it so
# none is picked again, yet counts as ONE failed call for the three-failures rest;
# an old-style job (one puzzle, one pid) running when the code arrives is adopted;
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
# PICKED: the picker's bags, one a line, ids separated by spaces.
FLAGGED="" PICKED="" PICK_RC=0
python3() {
  case "$1 $2" in
    "tools/second_look.py --switch") echo "$switch" ;;
    "tools/resolve_flagged.py --ids") echo "$FLAGGED" ;;
    "tools/prereset_plan.py --second-look") echo "second-look picker asked, bags=$3 $4 skipping: ${*:5}" >>"$calls"
      [ "$PICK_RC" -eq 0 ] || return "$PICK_RC"
      # a bag with an id already given out (it is looked at now) or marked is not given again
      local line w skip=0; while IFS= read -r line; do
        [ -n "$line" ] || continue
        skip=0
        for w in $line; do
          case " ${*:5} " in *" $w "*) skip=1 ;; esac
          grep -qxF "$w" "$d/given" 2>/dev/null && skip=1
        done
        [ "$skip" = 1 ] && continue
        echo "$line"
        for w in $line; do echo "$w" >>"$d/given"; done
      done <<<"$PICKED" ;;
  esac
  return 0
}
# A lane job: records its kind and ids, holds its .run markers (one pid for the bag)
# until wait_idle lets it go (a timed hold lost the race on a slow runner), then ends as a look does (.done each) or, for a bag with an id starting
# "bad", as a failed call (the first puzzle's .fail holds 3, the others 3b).
worker_lane_job() {
  local ids="$1" kind="$2" dir="$3" id first=1
  echo "JOB $kind:$ids" >>"$calls"
  for id in ${ids//,/ }; do echo "$BASHPID" >"$dir/$id.run"; done
  echo started >>"$d/up"
  while [ -e "$d/hold" ]; do sleep 0.05; done
  for id in ${ids//,/ }; do
    case "$ids" in
      *bad*) if [ "$first" = 1 ]; then echo 3 >"$dir/$id.fail"; first=0; else echo 3b >"$dir/$id.fail"; fi ;;
      *) [ "$kind" = resolve ] || : >"$dir/$id.done" ;;
    esac
    rm -f "$dir/$id.run"
  done
}
jobs_started() { grep -c '^JOB' "$calls"; }
# At least $1 jobs have been launched so far and each has written its markers.
wait_up() { local i; for i in $(seq 1 300); do [ "$(grep -c . "$d/up" 2>/dev/null)" -ge "$1" ] 2>/dev/null && return 0; sleep 0.1; done; return 1; }
wait_idle() {
  local i rc=1
  rm -f "$d/hold"
  for i in $(seq 1 300); do [ "$(look_live)" -eq 0 ] && { rc=0; break; }; sleep 0.1; done
  : >"$d/hold"
  return "$rc"
}
: >"$d/hold"

echo "without the switch file nothing is asked or launched"
PICKED=$'a b\nc d'
look_tick >/dev/null
wait_idle
check "no job, no picker call" "$(jobs_started) $(grep -c 'picker asked' "$calls")" "0 0"

echo "dry run does nothing even with the switch"
: >"$switch"
DRY_RUN=1 look_tick >/dev/null
check "no job" "$(jobs_started)" 0
DRY_RUN=0

echo "with the switch: flagged re-solves first, then bags, at most LOOK_WIDTH jobs at once"
FLAGGED="r1" PICKED=$'a b\nc d e\nbad1 bad2'
look_tick >/dev/null
wait_up 2
check "the first two jobs are the re-solve, then the first bag" \
  "$(grep '^JOB' "$calls" | tr '\n' ' ')" "JOB resolve:r1 JOB look:a,b "
check "two in flight, not three: a bag of two puzzles counts once" "$(look_live)" 2
look_tick >/dev/null
check "a tick with the lane full launches nothing more" "$(jobs_started)" 2
wait_idle
check "r1 left no .done (a re-solve commits its own), a and b each have one" \
  "$(ls "$LOOK_DIR" | tr '\n' ' ')" "a.done b.done "

echo "the batch counts puzzles, not bags: two done looks are committed in one call"
look_tick >/dev/null
wait_up 3   # a bag whose pids are not yet written counts each puzzle, so the second bag may take another tick
look_tick >/dev/null
wait_up 4
check "one commit naming the puzzles of the bag; the next two bags are launched" \
  "$(grep '^COMMIT' "$calls") $(jobs_started)" "COMMIT a b 4"
check "the picker is asked for LOOK_WIDTH bags, skipping what is marked (the re-solve in flight)" \
  "$(grep 'picker asked' "$calls" | head -1)" "second-look picker asked, bags=2 --bags skipping: r1"
wait_idle
check "c d e done; a failed bag marks every puzzle: 3 on its first, 3b on the rest" \
  "$(for f in "$LOOK_DIR"/*; do echo "${f##*/}=$(head -c2 "$f" | tr -d '\n')"; done | tr '\n' ' ')" \
  "bad1.fail=3 bad2.fail=3b c.done= d.done= e.done= "
check "the picker skips every marked id, a failed bag's included" "$(look_marked | tr '\n' ' ')" "bad1 bad2 c d e "
check "a failed bag is one failed call" \
  "$(find "$LOOK_DIR" -name '*.fail' -exec grep -l '^3$' {} + | wc -l)" 1

echo "a job that ends between the read of its pid and the check of it is not a killed one"
echo 999999999 >"$LOOK_DIR/q1.run"
# the job ends (its .done written, its .run gone) just as its pid is looked up
kill() { if [ "$*" = "-0 999999999" ]; then : >"$LOOK_DIR/q1.done"; rm -f "$LOOK_DIR/q1.run"; return 1; fi; builtin kill "$@"; }
look_live >/dev/null
unset -f kill
check "done, with no failure marker" "$(cd "$LOOK_DIR" && echo q1.*)" "q1.done"
rm -f "$LOOK_DIR"/q1.*

echo "three failed bags in 10 minutes rest the lane, whatever their sizes"
: >"$calls"
for id in x1 y1 z1; do echo 3 >"$LOOK_DIR/$id.fail"; done
echo 3b >"$LOOK_DIR/x2.fail"
LOOK_PAUSE_US=0
look_may_launch >>"$calls"; rc=$?
check "refused, said so, and the failure markers (3 and 3b) are cleared" \
  "$rc $(grep -c 'three calls failed' "$calls") $(ls "$LOOK_DIR" | grep -c 'fail')" "1 1 0"
rm -f "$LOOK_DIR"/*.fail "$LOOK_DIR"/*.done
LOOK_PAUSE_US=0
echo 3 >"$LOOK_DIR/x1.fail"; echo 3b >"$LOOK_DIR/x2.fail"; echo 3b >"$LOOK_DIR/x3.fail"; echo 3 >"$LOOK_DIR/y1.fail"
look_may_launch >/dev/null; rc=$?
check "one failed bag of three puzzles and one failed single are two calls: not resting" "$rc" 0
rm -f "$LOOK_DIR"/*.fail

echo "an old-style job (one puzzle, its own pid) running at a re-exec is adopted: counted, skipped, ended"
sleep 30 & old=$!
echo "$old" >"$LOOK_DIR/old1.run"
check "it counts as one job in flight and its id is marked" "$(look_live) $(look_marked | tr '\n' ' ')" "1 old1 "
sleep 30 & two=$!
echo "$two" >"$LOOK_DIR/old2.run"; echo "$two" >"$LOOK_DIR/old3.run"
check "a bag's markers with one pid count once; the two jobs are the width" "$(look_live)" 2
kill "$old" "$two" 2>/dev/null; wait "$old" "$two" 2>/dev/null
check "killed jobs are failures for each puzzle, the markers gone" \
  "$(look_live) $(ls "$LOOK_DIR" | tr '\n' ' ')" "0 old1.fail old2.fail old3.fail "
rm -f "$LOOK_DIR"/*.fail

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
