#!/bin/bash
# Does the pre-reset backfill's rolling pool schedule the way it claims?
#
#     bash tests/test_prereset_pool.sh
#
# run_pool and its helpers are read out of tools/prereset_backfill.sh rather
# than copied, with run_claude replaced by a stub that logs when it started and
# ended, and everything that touches git, the meters or the network stubbed out.
# No verdict rests on how fast the machine is: a fake run lasts until the pool
# has nothing left to do but wait for one (release_one), and every other step
# waits for the event before it. The one time limit is the watchdog's.
# Checked off that log:
#   - at no launch are more runs in flight than the width at that moment;
#   - a freed slot is refilled while other runs are still going;
#   - launches are at least POOL_LAUNCH_GAP apart;
#   - every id is handled exactly once, the failing one through the failure path;
#   - a width change at a checkpoint takes effect, growing and shrinking;
#   - at width 0 nothing starts, and the pool naps and resumes when it grows;
#   - the tree is synced mid-pool with runs still in flight, and the pool
#     keeps starting runs after it rather than draining for it;
#   - each checkpoint is handed the average in flight, measured;
#   - a puzzle without all its answers is solved and annotated by one run, its
#     fill applied again from the committed puzzle before it is committed;
#   - a puzzle held clues-only commits its clues-only file's removal with the
#     grid its solve filed;
#   - a sync that brings new shell code re-execs the pool onto it, the runs in
#     flight adopted and committed by the new code, none lost or run twice;
#   - finished runs are landed in the background, at most POOL_LANES at once, the
#     oldest first, runs starting meanwhile and the tree moving under none of them;
#   - a landing that was killed is landed once more, then its conversation resumed.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/prereset_backfill.sh"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

tree="$(mktemp -d)"
# Fail fast, not at the CI job's 30-minute cut: a pool that never finishes
# (a stub bypassed, a loop that does not end) is killed here with a verdict.
# The sleep holds no output: killing this subshell at exit leaves it running, and one
# holding the runner's pipe keeps the script "running" until it ends (420 s in CI).
( sleep "${POOL_TEST_SECS:-420}" >/dev/null 2>&1; echo "FAIL the pool test did not finish in ${POOL_TEST_SECS:-420}s (hung: a fake run is waiting for something the pool never did); the last events:"; tail -n 30 "$tree/events"; kill -TERM $$ ) &
WATCHDOG=$!
trap 'kill $WATCHDOG 2>/dev/null; rm -rf "$tree" /tmp/ct-prereset-pooltest-$$-*' EXIT
EVENTS="$tree/events"
RUNS="$tree/runs"; mkdir -p "$RUNS"   # the run session records; none left by a restart
resumed=" "
WIDTH_FILE="$tree/width"

export POOL_LAUNCH_GAP=0.1
POOL_CHECK_SECS=0   # a checkpoint after every run, so a width change lands at once
POOL_SYNC_SECS=0    # and a mid-pool sync whenever no landing is under way
RELOAD_ASKED=0      # the script sets it at its top level; reload_due reads it
EXHAUSTED=99        # the script exports it at its top level; pool_topup_room compares the weekly meter to it
RESET_AT=0 LANDING_FILE="$tree/landing"   # the script sets them at its top level; weekly_read records the landing in them
eval "$(grep -E '^(declare -A )?POOL_[A-Z_]+=' "$SCRIPT")"
POOL_PSI_FILE=/dev/null     # the machine's own memory pressure is not the test's
declare -A LAUNCH_CHECK=() LAUNCH_PATH=()   # the launch's answers and the read of them; the script declares them at top level
LAUNCH_SIG="" AHEAD_PID="" AHEAD_F="" AHEAD_TOLD=""
REFUSED_WHY=""
COLD_STATE_FILE=""
pool_held_sig() { echo "sig-${HOLD_SIG:-0}"; }   # the signature of the hold's files: a git and a stat call, set by the test
declare -A SHAPE_RULE_OF=()  # pool_what reads the rule that listed a puzzle; the script declares it at top level
declare -A FILL_DEFERRED=()  # pool_fill_kept keeps the ids whose fill waits for the media disk; the script declares it
FILL_RETRY_SECS=1800
ROUND_LAUNCHED=0           # pool_launch counts into it; the script sets it at top level
NAP_SAID=0 SHAPE_SWEPT=0 BURN_ROUND=1 annotate_stopped=0   # the script sets these at top level; run_pool and REEXEC_VARS read them
ledger_tick() { :; }        # the sync's cost-ledger tick; run_pool calls it
for fn in queue_save pool_what bag_rule pool_live pool_mark pool_launch pool_reap pool_drain pool_interval_start pool_checkpoint run_pool \
          pool_replan pool_read_changed pool_plan_age pool_plan_cut pool_plan_key pool_plan_due pool_kill_tree pool_topup pool_topup_room weekly_read pool_finished pool_lane_free pool_adopted_done \
          pool_forget pool_held_tick pool_checks_of pool_path pool_refused pool_refuse \
          pool_session pool_over pool_rc pool_turn_limited pool_land pool_land_job pool_landed pool_sync_due commit_puzzle \
          needs_solve solve_applied pool_apply_fill pool_fill_kept resumed_first reload_due pool_reload_waits pool_ask_looks pool_nap \
          set_width pool_say_closed hand_next pool_room pool_waits \
          pool_ahead_going pool_ahead_drop pool_ahead_over pool_checks_current pool_release_tails pool_has pool_join; do
  block="$(sed -n "/^$fn() {/,/^}/p" "$SCRIPT")"
  if [ -z "$block" ]; then echo "FAIL tools/prereset_backfill.sh no longer defines $fn()"; exit 1; fi
  eval "$block"
done
# The shell code never moves here; the re-exec is checked at the end.
shell_sum() { :; }
SHELL_SUM=""
# How long a fake run lasts, on events alone. With GATE=1 a run ends only when the
# pool's shell lets it (release_one), one at a time, the oldest first, and only
# when the pool has launched all it can: it is at its width or its queue is out,
# and no landing is under way. So a freed slot is always refilled while the others
# are still going, and a wider pool always fills, however slow the machine.
# GATE=0: a run ends at once.
GATE=1 RELEASED="" ORDER=()
# What every wait below goes on for: until the watchdog's limit, so nothing outlives it.
in_time() { [ -d "$tree" ] && [ "$SECONDS" -lt "${POOL_TEST_SECS:-420}" ]; }
release_one() {
  local p
  [ "$GATE" = 1 ] && [ ${#POOL_LANDING[@]} -eq 0 ] || return 0
  [ "${at:-0}" -ge "${#queue[@]}" ] || [ "$(pool_live)" -ge "${wide:-999}" ] || return 0
  [ -z "$RELEASED" ] || [ -z "${POOL_RUNS[$RELEASED]:-}" ] || ! pool_session "$RELEASED" || return 0
  for p in "${ORDER[@]}"; do
    [ -n "${POOL_RUNS[$p]:-}" ] && [ -z "${POOL_LANDING[$p]:-}" ] && pool_session "$p" || continue
    : >"$tree/release.${POOL_RUNS[$p]}"; RELEASED=$p
    return 0
  done
}
# The pool waits in pool_reap, and tops up with pool_topup while it re-plans: the two places runs are let go.
eval "real_$(declare -f pool_reap)"
pool_reap() { release_one; real_pool_reap; }
# A launch returns once its run has logged its start, so the log has the pool's order.
eval "real_$(declare -f pool_launch)"
pool_launch() {
  local rc
  rm -f "$tree/started.$1"
  real_pool_launch "$@"; rc=$?
  [ "$rc" = 0 ] || return "$rc"
  ORDER+=("$!")
  until [ -e "$tree/started.$1" ] || ! kill -0 "$!" 2>/dev/null; do sleep 0.02; done
  echo "launched $POOL_LAUNCHED_US" >>"$EVENTS"
}
# A case that calls pool_launch itself has the launch's answers read first: until they are in, a launch is "not now" (2).
checks_in() { until pool_checks_of "$1" || ! in_time; do sleep 0.05; done; }
eval "real_$(declare -f pool_topup)"
pool_topup() {
  real_pool_topup
  release_one
  # A planner the test hangs is given its deadline once what it was hung for has happened: a run started
  # under it (PLAN_HANG), or its early order written (PLAN_EARLY). The pool's own check then stops it.
  if [ -n "${PLAN_HANG:-}" ] && [ "$ROUND_LAUNCHED" -gt "$PLAN_FROM" ]; then POOL_PLAN_SECS=0; fi
  if [ -n "${PLAN_EARLY:-}" ] && [ -e "$tree/plan-early" ]; then POOL_PLAN_SECS=0; fi
}
eval "real_$(declare -f pool_read_changed)"
pool_read_changed() { :; }   # it outlives its caller, this test's folder too: called by itself below
eval "real_$(declare -f pool_replan)"
pool_replan() {
  local POOL_PLAN_SECS=$POOL_PLAN_SECS PLAN_FROM=$ROUND_LAUNCHED   # local: a deadline given above is this plan's alone
  rm -f "$tree/plan-early"
  real_pool_replan
}
# Until no process has this argument list: a stopped planner's sleep goes when its signal lands.
gone() {
  local n
  for (( n = 0; n < 600; n++ )); do ps -eo args= | grep "[s]leep $1" > /dev/null || break; sleep 0.1; done
  ps -eo args= | grep -c "[s]leep $1"
}
# The per-puzzle worker the script sources; its model calls are stubbed below.
. "$(dirname "$SCRIPT")/puzzle_worker.sh"
# The cloud lane, off: nothing is lent out (tests/test_cloud_lane.sh runs it).
CT_CLOUD_DIR="$tree/no-cloud" . "$(dirname "$SCRIPT")/cloud_lane.sh"

now() { echo "$EPOCHREALTIME"; }
FAIL_ID="pooltest-$$-5"
run_claude() {
  echo "start $1 $(now)" >>"$EVENTS"
  [ -n "${3:-}" ] && { echo "solve $1" >>"$EVENTS"; echo '{}' >"$3"; }
  : >"$tree/started.$1"
  if [ "$GATE" = 1 ]; then
    until [ -e "$tree/release.$1" ]; do in_time || return 1; sleep 0.05; done
    rm -f "$tree/release.$1"
  fi
  echo "end $1 $(now)" >>"$EVENTS"
  echo "done $1" >"/tmp/ct-prereset-$1.txt"
  [ "$1" != "$FAIL_ID" ]
}
UNSOLVED_ID="pooltest-$$-3"
HELD_ID="pooltest-$$-held"
git() {
  [ "$1" = rev-parse ] && { echo "$tree/${*: -1}"; return; }
  # only HELD_ID is tracked under clues_only/
  [ "$1" = ls-files ] && { case "${*: -1}" in clues_only/*/"$HELD_ID".json) echo "${*: -1}" ;; esac; return; }
  [ "$1" = add ] && echo "staged ${*:3}" >>"$EVENTS"
  echo "git $1 ${*: -1}" >>"$EVENTS"
}
# The script runs its helpers as tools/low_cpu.sh CMD...; low_cpu.sh execs the
# real command, which would bypass the python3 stub below and spawn a real
# (niced, so slow on a loaded runner) python per launch. Run the stubs instead.
tools/low_cpu.sh() { "$@"; }
# pool_replan runs the planner as `timeout -k 5 N python3 ...`; the real timeout
# binary cannot see the python3 function below and would run the real planner
# (slow, and never the stub's events). Drop its arguments, run the command here.
timeout() { while [ "${1#-}" != "$1" ]; do [ "$1" = -k ] && shift; shift; done; shift; "$@"; }
pool_bag() { :; }   # bagging reads the queue through tools/clue_bag.py; not under test here
worker_sweep_scratch() { :; }
tools/push_puzzle_commit.sh() { echo "push" >>"$EVENTS"; }
discard_puzzle() { echo "discard $1" >>"$EVENTS"; }
MODEL=opus WORKER_MODEL=opus
handled=0
# Width 2 to start; 4 after the fourth run is handled. The later steps go by
# runs STARTED, read off the event log, not by runs handled: a pool refills its
# slots before it commits, so on a loaded runner the whole queue could be
# launched before the tenth commit, and a width dropped then would have no
# run left to start at it.
handle() {
  echo "$1 $2" >>"$EVENTS"
  handled=$((handled + 1))
  [ "$handled" = 4 ] && echo 4 >"$WIDTH_FILE"
  return 0
}
# What a landing does in its own subshell, and what the pool's shell makes of its outcome.
finish_puzzle() { WORKER_BAG_AGAIN="" WORKER_BAG_REQUEUE=""; }
finished_puzzle() { handle ok "$1"; }
handle_failed_run() { handle fail "$1"; }
echo 2 >"$WIDTH_FILE"
# At the first checkpoint that finds ten runs started, the width goes to 1: the
# last read at 4 saw at most nine started and launches at most four more, so
# runs are still queued. At the first checkpoint that finds a run started at 1,
# it goes to 0 and stays there until nothing is in flight (every run started is
# handled): that read is the one where the pool naps; the read after the nap
# gives 1 again. The width only changes at checkpoints, so a run launched at
# the stale width is in flight at the first 0.
wave_width() {  # runs in a $(...) subshell: the schedule's state is kept in files
  local w s h one; w=$(cat "$WIDTH_FILE")
  s=$(grep -c '^start ' "$EVENTS" 2>/dev/null); h=$(grep -cE '^(ok|fail) ' "$EVENTS" 2>/dev/null)
  s=${s:-0} h=${h:-0}
  if [ "$w" = 4 ] && [ "$s" -ge 10 ]; then
    w=1; echo 1 >"$WIDTH_FILE"; echo "$s" >"$WIDTH_FILE.one"
  elif [ "$w" = 1 ] && [ -e "$WIDTH_FILE.one" ] && [ ! -e "$WIDTH_FILE.zeroed" ] && [ "$s" -gt "$(cat "$WIDTH_FILE.one")" ]; then
    w=0; echo 0 >"$WIDTH_FILE"; : >"$WIDTH_FILE.zeroed"
  fi
  if [ "$w" = 0 ] && [ "$s" = "$h" ]; then
    if [ -e "$WIDTH_FILE.napped" ]; then w=1; echo 1 >"$WIDTH_FILE"; else : >"$WIDTH_FILE.napped"; fi
  fi
  echo "width $w $(now)" >>"$EVENTS"; echo "$w"
}
after_wave() { echo "after failed=$4 avg=$3 hours=$2 pool=$5" >>"$EVENTS"; return 0; }
sync_wave() { echo "sync inflight=${#POOL_RUNS[@]}" >>"$EVENTS"; }
past_deadline() { false; }
whole_set_turn() { :; }   # the host's turn is had at once
pool_pressed() { false; }   # the machine's own memory pressure is not the test's
alert() { echo "ALERT $*" >>"$EVENTS"; }
python3() {
  case "$1" in
    # A real file: pool_launch skips an id whose puzzle file is gone.
    tools/puzzle_paths.py) mkdir -p "$tree/puzzles/x/2026"; : >>"$tree/puzzles/x/2026/$2.json"
      echo "$tree/puzzles/x/2026/$2.json" ;;
    tools/weekly_usage.py) echo "${METER_PCT:-10}" ;;
    tools/prereset_plan.py)
      case "$2" in
        --replan) local f=$3 id
          if [ -e "$f.held" ] && [ -n "${BACKLOG_FN:-}" ]; then
            for id in $("$BACKLOG_FN"); do grep -qxF "$id" "$f.held" || echo "$id"; done >"$f.new"
          fi
          python3 tools/prereset_plan.py --waiting <"$f.in" >"$f.wait"
          cat "$f.in" "$f.new" | grep -vxFf "$f.wait" >"$f.in2"; mv "$f.in2" "$f.in"
          echo "replan deadline=${CT_DEADLINE:-} now=$(date +%s)" >>"$EVENTS"
          # PLAN_UNTIL_START: a slow re-plan, slow by an event: once runs are under
          # way it works until the pool has started one more, or has none left to
          # start (the first re-plan comes before any width is read and answers at
          # once). A pool that starts nothing while it re-plans holds it until
          # the watchdog calls the run hung.
          if [ -n "${PLAN_UNTIL_START:-}" ] && grep -q '^start ' "$EVENTS"; then
            seen=$(grep -c '^start ' "$EVENTS")
            until [ "$(grep -c '^start ' "$EVENTS")" -gt "$seen" ] || [ "$seen" -ge "${#queue[@]}" ]; do
              in_time || break; sleep 0.05; done
          fi
          # PLAN_UNTIL_FILE: it works until that file is there.
          [ -z "${PLAN_UNTIL_FILE:-}" ] || until [ -e "$PLAN_UNTIL_FILE" ] || ! in_time; do sleep 0.05; done
          # PLAN_HANG: a planner that hangs once the pool has a run under way (the
          # first re-plan comes before any width is read and starts nothing). Its
          # sleep is for a length no run waits out, so the verdict never rests on
          # how long it lasts: only the pool's own stop ends it.
          [ -z "${PLAN_HANG:-}" ] || ! grep -q '^start ' "$EVENTS" || sleep "$PLAN_HANG"
          # PLAN_EARLY: once a run is under way the planner has its first order (here reversed), hands it
          # over as prereset_plan.replan does, and hangs.
          if [ -n "${PLAN_EARLY:-}" ] && grep -q '^start ' "$EVENTS"; then
            tac "$f.in" >"$f.early"; : >"$tree/plan-early"; sleep "$PLAN_EARLY"
          fi
          # PLAN_UNTIL_REFILL: a re-plan with runs under way works until the pool
          # has started a run after FAIL_ID failed, so that failure is reaped,
          # and its slot refilled, while this planner still runs. A pool that
          # never refills holds it until the watchdog calls the run hung.
          if [ -n "${PLAN_UNTIL_REFILL:-}" ] && grep -q '^start ' "$EVENTS"; then
            until awk -v id="$FAIL_ID" '$1 == "fail" && $2 == id { f = 1 } f && $1 == "start" { s = 1 }
                                        END { exit !s }' "$EVENTS"; do sleep 0.05; done
          fi
          case "${PLAN_REVERSE:-}" in
            '') cat "$f.in" ;;
            dedup) tac "$f.in" | awk '!seen[$0]++' ;;   # each id once, as the planner lists them
            drop) tac "$f.in" | sed 1d ;;               # an id lost: the order is not taken
            *) tac "$f.in" ;;
          esac >"$f.out" ;;
        --read-changed) echo "read-changed" >>"$EVENTS"; until [ -e "$tree/read-on" ] || ! in_time; do sleep 0.05; done; : >"$3" ;;
        # the hold: HELD_IDS are the ids the burn starts no cold solve of (ids on stdin, those held printed)
        --waiting) local hid; while read -r hid; do case " ${HELD_IDS:-} " in *" $hid "*) echo "$hid" ;; esac; done ;;
        --cold-held) case " ${HELD_IDS:-} " in *" $3 "*) true ;; *) false ;; esac ;;
        *) [ "$2" = --unsolved ] && [ "$3" = "$UNSOLVED_ID" ] ;;
      esac ;;
    tools/failed_inputs.py) : ;;
    */worker_verdict.py) command python3 "$@" ;;   # the real table: the timeout above brings it here
    tools/burn_pool.py) command python3 "$REPO/$1" "${@:2}" ;;   # the real one
    # `running daily annotate:<id>`: the nightly's unit for DAILY_HELD holds its lock
    tools/unit_queue.py) [ "$2 $3 $4" = "running daily annotate:${DAILY_HELD:-none}" ] ;;
    tools/apply_solution.py) echo "applied $2 $*" >>"$EVENTS"
      [ "${APPLY_RC:-0}" = 75 ] && echo "deferred: media disk not mounted (/Volumes/Media)"
      return "${APPLY_RC:-0}" ;;
    tools/provenance.py) echo "Trailer: x" ;;
    tools/solve_misses.py) [ "$2" = keep-log ] ;;
    tools/annotate_check.py)
      [ "$2" != --nothing-due ] || return "${NOTHING_DUE_RC:-1}"   # 0: it is done
      if [ "$2" = --view ]; then   # one call for a bag: an event per id
        shift 2; for id in "$@"; do echo "hints $id" >>"$EVENTS"; done; return 0
      fi
      echo "hints $2" >>"$EVENTS" ;;
    tools/own_rows.py | tools/kept_fill.py) : ;;
    tools/launch_checks.py) return 1 ;;   # the window is not read here: the single-id tools below answer
    # The second look's calls, made as a run ends: for LOOK_ID one that waits until another puzzle has landed.
    tools/second_look.py) [ "$2" = --ask ] || return 1
      echo "look ${*:4}" >>"$EVENTS"
      [ "$4" != "${LOOK_ID:-}" ] || until grep -q "^ok " "$EVENTS"; do sleep 0.05; done ;;
    tools/clues_only.py) return 1 ;;   # implausible: no clue list here is
    tools/solutions_wanted.py) return 0 ;;   # --held-until: none is held from everything
    *) echo "unexpected python3 $*" >&2; return 1 ;;
  esac
}
DRY_RUN=0 requeued=" " wide=""

# Three sections that share nothing but what stands above: mostly waits, so each on a runner of its own.
. "$REPO/tests/_slices.sh"
parts 3
WAVE_WHAT=Annotate   # run_pool sets it in its subshell only; what is called outside one reads it
out="" handled=0

# Both halves of the re-plan cases (parts 1 and 3) use these.
replan_pool() {  # replan_pool <tag>: run a reordering pool of 8, re-planning at each checkpoint
  : >"$EVENTS"
  POOL_SYNC_SECS=0 POOL_REPLANNED_US=0 handled=0
  echo 2 >"$WIDTH_FILE"
  rm -f "$WIDTH_FILE.one" "$WIDTH_FILE.zeroed" "$WIDTH_FILE.napped"
  queue=(); for i in $(seq 1 "${POOL_N:-8}"); do queue+=("pooltest-$$-$1$i"); done
  [ -z "${QUEUE_DUP:-}" ] || queue+=("pooltest-$$-$1$QUEUE_DUP")
  at=0
  out=$(run_pool "Annotate" "Annotate @ in @PATH@" 1 2>&1)
}
replan_verdict() {  # starts while a plan ran, launches over the width, ids not handled once
  printf '%s\n' "$out" | awk '/^--- re-planning/ { inplan = 1 } /^--- pool of/ { inplan = 0 }
       / started/ && inplan { during++ } END { print (during > 0) }' | tr '\n' ' '
  awk '$1 == "width" { w = $2 }
       $1 == "start" { inflight++; if (inflight > w) over++; s[$2]++ }
       $1 == "end" { inflight-- }
       $1 == "ok" || $1 == "fail" { h[$2]++ }
       END { bad = 0; for (i in s) if (s[i] != 1) bad++; for (i in h) if (h[i] != 1) bad++
             print over + 0, length(h), bad }' "$EVENTS"
}

if part 0; then
ids=()
for i in $(seq 1 16); do ids+=("pooltest-$$-$i"); done
queue=("${ids[@]}") at=0
out=$(run_pool "Annotate" "Annotate @ in @PATH@" 0 2>&1)
rc=$?
[ "$rc" = 0 ] || { echo "--- run_pool output, last lines"; tail -n 15 <<<"$out"; }
check "run_pool returns 0 with nothing stopping it" 0 $rc

# A puzzle the nightly has running (its unit's lock is held) is not bought a
# second time by the burn: no run, nothing in flight, and the line says why.
DAILY_HELD="pooltest-$$-held"
checks_in "$DAILY_HELD"
held_out=$(pool_launch "$DAILY_HELD" 2>&1); held_rc=$?
check "pool_launch skips a puzzle the nightly is annotating" 1 $held_rc
check "that skip starts no run" 0 ${#POOL_RUNS[@]}
case "$held_out" in *"the nightly is annotating it now"*) check "the skip says why" 1 1 ;; *) check "the skip says why" 1 0 ;; esac
unset DAILY_HELD

# One verdict per property, computed from the event log in time order.
verdicts=$(awk -v gap="$POOL_LAUNCH_GAP" -v n="${#ids[@]}" '
  $1 == "width" { w = $2; if (w + 0 > maxw) maxw = w }
  $1 == "start" {
    inflight++; starts++
    if (inflight > w) over++
    if (inflight > peak[w]) peak[w] = inflight
    # runs still going that started before the latest end: a wave scheduler
    # never launches while any of those are in flight
    if (older > 0) refilled_while_busy++
    started[$2]++
  }
  # the pool shell stamp of each launch, taken after its fork: the next fork comes a gap later at least
  $1 == "launched" {
    if (last != "" && $2 - last < int(gap * 1000000)) close_launch++
    last = $2; launches++
  }
  $1 == "end" { inflight--; older = inflight }
  $1 == "ok" || $1 == "fail" { handled[$2]++; kind[$1]++ }
  $1 == "solve" { solved[$2] = 1 }
  $1 == "sync" && $2 != "inflight=0" { inflight_sync++; synced = 1 }
  $1 == "start" && synced { started_after_sync++ }
  $1 == "sync" { syncs++ }
  $1 == "after" && $2 == "failed=1" { failure_checkpoints++ }
  $1 == "after" {
    split($3, a, "="); avg = a[2]
    # runs in flight may reach twice the width: a finished run waiting to be landed holds no session
    if (avg !~ /^[0-9]+\.[0-9][0-9]$/ || avg + 0 > 2 * maxw) bad_avg++
    if (avg + 0 > 1) concurrent++
  }
  END {
    for (id in handled) if (handled[id] != 1) twice++
    for (id in started) if (started[id] != 1) twice++
    print "over=" over + 0
    print "refilled=" (refilled_while_busy > 0)
    print "spacing=" close_launch + (launches != starts)
    print "handled=" length(handled) " ok=" kind["ok"] + 0 " fail=" kind["fail"] + 0 " twice=" twice + 0
    print "peak4=" peak[4] + 0 " peak1=" peak[1] + 0
    print "syncs=" (syncs >= 2) " inflight=" (inflight_sync > 0) " started_after=" (started_after_sync > 0)
    print "failure_checkpoint=" failure_checkpoints + 0
    print "avg=" bad_avg + 0 " concurrent=" (concurrent > 0)
  }' "$EVENTS")
get() { printf '%s\n' "$verdicts" | grep "^$1=" | cut -d= -f2-; }

check "never more runs in flight at a launch than the width then" 0 "$(get over)"
check "a freed slot is refilled while other runs are still going" 1 "$(get refilled)"
check "launches are at least POOL_LAUNCH_GAP apart" 0 "$(get spacing)"
check "every id handled exactly once, one through the failure path" \
  "16 ok=15 fail=1 twice=0" "$(get handled)"
check "the width growing to 4 fills four slots" 4 "$(get peak4 | cut -d' ' -f1)"
check "the width shrinking to 1 runs one at a time" "peak1=1" "$(get peak4 | cut -d' ' -f2)"
check "the tree is synced mid-pool with runs in flight, and runs still start after it" \
  "1 inflight=1 started_after=1" "$(get syncs)"
check "a failed run is judged at a checkpoint of its own" 1 "$(get failure_checkpoint)"
check "each checkpoint logs a measured average in flight, within twice the width" \
  "0 concurrent=1" "$(get avg)"
check "at width 0 the pool says why it is paused, with nothing in flight" 1 \
  "$(printf '%s\n' "$out" | grep -cm1 '^--- paused: ')"
check "the pool logs its width for the planner" 1 \
  "$(printf '%s\n' "$out" | grep -cm1 '^--- pool of [0-9][0-9]*: ')"
# One run solves and annotates; its fill is applied again from the committed
# puzzle, without a reindex, with its hints put back on top, and only then is
# the puzzle finished and committed, once.
check "an answerless puzzle is solved and annotated by one run, its fill checked, then committed" \
  "start solve end git-checkout applied --no-reindex hints ok" \
  "$(awk -v id="$UNSOLVED_ID" '
      ($1 == "start" || $1 == "end" || $1 == "solve") && $2 == id { printf "%s ", $1 }
      $1 == "git" && $2 == "checkout" && index($3, id) { printf "git-checkout " }
      $1 == "applied" && $2 == id { printf "applied %s ", $NF }
      $1 == "hints" && $2 == id { printf "hints " }
      ($1 == "ok" || $1 == "fail") && $2 == id { printf "%s", $1 }' "$EVENTS")"
check "the run is logged as solving it first" "1" \
  "$(printf '%s\n' "$out" | grep -c "\[$UNSOLVED_ID\] started, solving it first")"
# A clues-only puzzle's commit carries the grid its solve filed and the
# clues-only file that solve removed.
: >"$EVENTS"
stage_puzzle "$HELD_ID"
check "a clues-only solve stages its grid and its clues-only file's removal" \
  "staged -- puzzles/${HELD_ID%-*}/*/$HELD_ID.json clues_only/*/$HELD_ID.json" \
  "$(grep '^staged' "$EVENTS")"

# A finished fill kept because the media disk was away (worker_apply's 4) is applied at the
# next launch of its puzzle, before any model call; while the disk is still away it is kept
# and asked about once, not at every re-plan.
KEPT="pooltest-$$-kept"
mkdir -p "$tree/tools"
keep_fill() {
  echo "sid-kept solve" >"$RUNS/$KEPT.sid"; echo '{}' >"$RUNS/$KEPT.fill"; : >"$RUNS/$KEPT.deferred"
  echo opus >"$RUNS/$KEPT.model"; echo medium >"$RUNS/$KEPT.effort"   # kept with the fill (run_claude wrote them)
  echo '{}' >"$tree/tools/_ann_$KEPT.json"
  : >"$EVENTS"
}
launch_kept() { WAVE_WHAT=Annotate; pushd "$tree" >/dev/null; checks_in "$KEPT"; pool_launch "$KEPT" >/dev/null 2>&1; popd >/dev/null; }
keep_fill
launch_kept
check "a kept fill is applied, its hints put back and the puzzle committed, with no run" \
  "applied hints ok" \
  "$(awk -v id="$KEPT" '$1 == "applied" && $2 == id { printf "applied " } $1 == "hints" && $2 == id { printf "hints " }
                       $1 == "ok" && $2 == id { printf "ok" } $1 == "start" && $2 == id { printf "START" }' "$EVENTS")"
check "and its fill is gone once applied" "gone" "$([ -e "$RUNS/$KEPT.fill" ] && echo kept || echo gone)"
keep_fill
APPLY_RC=75
launch_kept
check "with the disk still away it is tried, kept and marked, with no run and nothing committed" \
  "applied kept deferred" \
  "$(awk -v id="$KEPT" '$1 == "applied" && $2 == id { printf "applied " } ($1 == "ok" || $1 == "start") && $2 == id { printf "WRONG" }' "$EVENTS")$([ -s "$RUNS/$KEPT.fill" ] && echo kept) $([ -e "$RUNS/$KEPT.deferred" ] && echo deferred)"
launch_kept
check "and is not tried again within the retry window" "1" "$(grep -c "^applied $KEPT" "$EVENTS")"
APPLY_RC=0
rm -f "$RUNS/$KEPT".* "$tree/tools/_ann_$KEPT.json"
fi  # part

if part 1; then
# The re-plan blocks the shell for minutes on a loaded machine, so a reordering
# pool re-plans once per POOL_SYNC_SECS, not at each checkpoint.
: >"$EVENTS"
POOL_SYNC_SECS=3600 POOL_REPLANNED_US=0
echo 2 >"$WIDTH_FILE"
handled=0
queue=(); for i in $(seq 1 6); do queue+=("pooltest-$$-r$i"); done
at=0
out=$(run_pool "Annotate" "Annotate @ in @PATH@" 1 2>&1)
check "a reordering pool re-plans once per sync interval, not per checkpoint" \
  "1 checkpoints=1" \
  "$(grep -c '^replan' "$EVENTS") checkpoints=$(( $(grep -c '^after' "$EVENTS") > 1 ))"
grep -q '^ALERT' "$EVENTS" && { echo "FAIL alert raised: $(grep '^ALERT' "$EVENTS")"; fails=$((fails + 1)); }

# A slow re-plan runs in the background: runs go on starting at the width in
# force while it works, never past it, and its order (here reversed) is taken
# for what is still unlaunched when it lands.
PLAN_UNTIL_START=1 PLAN_REVERSE=1 POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 replan_pool s
check "a slow re-plan: runs start while it works, within the width, each id once" \
  "1 0 8 0" "$(replan_verdict)"
check "the background re-plan's order is the one launched" "pooltest-$$-s8" \
  "$(awk '$1 == "start" { print $2 }' "$EVENTS" | sed -n 1p)"
# A queue holding an id twice (10-16: 40 nation puzzles both filed and held
# clues-only) gets its order back with each id once: that order is taken, and
# the id runs once. An order that loses an id is not taken, and says why.
PLAN_REVERSE=dedup QUEUE_DUP=3 POOL_PLAN_SECS=600 replan_pool d
check "a re-plan listing a twice-queued id once is taken, and the id runs once" \
  "pooltest-$$-d3 1 1" \
  "$(awk '$1 == "start" { print $2 }' "$EVENTS" | sed -n 1p) $(grep -c "^start pooltest-$$-d3 " "$EVENTS") $(printf '%s\n' "$out" | grep -cm1 '^--- re-plan done in [0-9]*s (planner [0-9?]*s): order taken')"
PLAN_REVERSE=drop POOL_PLAN_SECS=600 replan_pool m
check "a re-plan that loses an id is discarded, with the id named, and the order kept" \
  "1 pooltest-$$-m1" \
  "$(printf '%s\n' "$out" | grep -cm1 "but discarded.*1 ids in went missing (pooltest-$$-m8)") $(awk '$1 == "start" { print $2 }' "$EVENTS" | sed -n 1p)"
# The planner gets a soft deadline (CT_DEADLINE) at 70% of POOL_PLAN_SECS, so a
# cold row cache stops short of the kill with its rows stored
# (prereset_plan.best_effort).
before=$(date +%s)
PLAN_REVERSE=1 POOL_PLAN_SECS=60 replan_pool t
# 42s after the plan began: no sooner than 42s from before the pool, no later than 42s from the planner's own clock.
check "the re-plan's planner runs under a deadline 42s out of 60" 1 \
  "$(awk -v b="$before" '$1 == "replan" { sub("deadline=", "", $2); sub("now=", "", $3); print ($2 - b >= 42 && $2 - $3 <= 42); exit }' "$EVENTS")"
# A run that fails mid re-plan failed on its own puzzle: the pool goes on filling
# its slots (10-15 it sank from 7 runs to 2 through one re-plan). The first
# re-plan starts nothing (no width read yet); with a sync interval of 0 the
# second begins at the checkpoint after the first run ends, with f3 just
# launched, and lasts until a run starts after f3's failure: the failure always
# lands inside it.
starts_after_fail() {  # runs started after $1 failed, before the next width read
  awk -v id="$1" '$1 == "fail" && $2 == id { f = 1; next } f && $1 == "width" { exit }
       f && $1 == "start" { n++ } END { print n + 0 }' "$EVENTS"
}
PLAN_UNTIL_REFILL=1 FAIL_ID="pooltest-$$-f3" POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 replan_pool f
check "a failure mid re-plan: the pool keeps filling its slots" 1 \
  "$(( $(starts_after_fail "pooltest-$$-f3") > 0 ))"
fi  # part

if part 3; then
# A re-plan that hangs is killed at POOL_PLAN_SECS (cut to nothing once a run has
# started under it, so one always has), everything under it too, and the queue
# keeps its order.
# The hang has a length of its own (1000.<pid>s): a survivor holds this test's
# output open until the watchdog calls the run hung, so the pass is the pool's
# stop, not a stopwatch, and no process of that length is left afterwards.
HANG="1000.$$"
PLAN_HANG=$HANG POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 replan_pool h
check "a hung re-plan is stopped at its deadline, its sleep killed with it" 0 "$(gone "$HANG")"
check "after a hung re-plan the pool goes on, within the width, each id once" \
  "1 0 8 0" "$(replan_verdict)"
check "a stopped re-plan is logged and leaves the order as it was" \
  "1 pooltest-$$-h1 pooltest-$$-h2 pooltest-$$-h3" \
  "$(printf '%s\n' "$out" | grep -cm1 '^--- re-plan still running after') $(awk '$1 == "start" { print $2 }' "$EVENTS" | head -3 | tr '\n' ' ' | sed 's/ $//')"
grep -q '^ALERT' "$EVENTS" && { echo "FAIL alert raised: $(grep '^ALERT' "$EVENTS")"; fails=$((fails + 1)); }
# Stopped at the limit with its order worked out but for the indicator cover: that order is taken.
early_replan() {
  queue=(a1 a2 a3) at=0
  echo "start x 0" >"$EVENTS"
  RELOAD_ASKED=0 POOL_PLANNED=0 PLAN_EARLY="3000.$$" POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 pool_replan
  echo "queue=${queue[*]}"
}
early=$(early_replan 2>/dev/null)
check "a planner stopped after working its order out: the order is taken" "1 queue=a3 a2 a1" \
  "$(printf '%s\n' "$early" | grep -c '^--- re-plan done in [0-9]*s (planner [0-9?]*s): order taken') $(printf '%s\n' "$early" | grep '^queue=')"
# An order that is ready is taken before the next finished run is seen to: the stub's reap lasts
# until the order is there, and there is always one more finished run.
ready_replan() {
  queue=(a1 a2 a3) at=0
  pool_topup() { :; }
  pool_finished() { echo 1; }
  cloud_tick() { echo "cloud turn"; : >"$tree/cloud-turn"; }   # the planner works until there has been one
  pool_reap() { echo reaped; until [ -e "$f.done" ]; do sleep 0.05; done; sleep 0.1; }   # f: pool_replan's own
  rm -f "$tree/cloud-turn"
  RELOAD_ASKED=0 POOL_PLANNED=0 PLAN_REVERSE=1 PLAN_UNTIL_FILE="$tree/cloud-turn" POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 pool_replan
  echo "queue=${queue[*]}"
}
ready=$(ready_replan 2>/dev/null)
check "an order that is ready is taken before another finished run is seen to" "1 queue=a3 a2 a1" \
  "$(( $(printf '%s\n' "$ready" | grep -c '^reaped') <= 1 )) $(printf '%s\n' "$ready" | grep '^queue=')"
check "the cloud's results are seen to while a re-plan runs" 1 "$(( $(printf '%s\n' "$ready" | grep -c '^cloud turn') > 0 ))"
# A reload asked (USR1/HUP) does not wait for a planner that has left an order: that one is taken, the planner and all
# under it is stopped, and the plan is due again at once. Cut twice running, the next waits its turn.
cut_replan() {
  queue=(a1 a2 a3) at=0
  echo "start x 0" >"$EVENTS"
  rm -f "$tree/plan-early"
  RELOAD_ASKED=0 POOL_HOLD=0 POOL_REPLANNED_US=7 POOL_REPLAN_CUT=$1
  pool_topup() { :; }   # not the one that ends a hung planner's time
  cloud_tick() { [ ! -e "$tree/plan-early" ] || RELOAD_ASKED=1; }   # asked once the planner is under way
  POOL_PLANNED=0 PLAN_EARLY="4000.$$" POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 pool_replan
  local due=no; reload_due && due=yes
  echo "queue=${queue[*]} reload=$due since=$POOL_REPLANNED_US cut=$POOL_REPLAN_CUT"
}
check "a reload asked mid re-plan stops it: the order it left is taken, the reload is due, and so is the plan" \
  "queue=a3 a2 a1 reload=yes since=0 cut=1" "$(cut_replan 0 2>/dev/null | grep '^queue=')"
check "a second plan cut running is not made again at once" \
  "queue=a3 a2 a1 reload=yes since=7 cut=0" "$(POOL_PLAN_KEPT=0; cut_replan 1 2>/dev/null | grep '^queue=')"
check "and the planner it stopped is gone" 0 "$(gone "4000.$$")"
# While another pass has the host's turn no planner runs and none is timed out: past POOL_PLAN_QUEUE_SECS the queue
# keeps its order and the plan is due again at once.
turnless() {
  queue=(a1 a2 a3) at=0
  : >"$EVENTS"
  RELOAD_ASKED=0 POOL_HOLD=0 POOL_REPLANNED_US=7
  whole_set_turn() { sleep "5000.$$"; }
  pool_topup() { echo topup >>"$EVENTS"; }
  cloud_tick() { :; }
  wide=4 POOL_PLANNED=0 POOL_PLAN_SECS=0 POOL_PLAN_QUEUE_SECS=1 POOL_PLAN_POLL=0.1 pool_replan
  echo "queue=${queue[*]} since=$POOL_REPLANNED_US planned=$(grep -c '^replan' "$EVENTS") topped=$(( $(grep -c '^topup' "$EVENTS") > 1 ))"
}
check "a re-plan whose turn does not come is put off, the pool topped up meanwhile" \
  "queue=a1 a2 a3 since=0 planned=0 topped=1" "$(turnless 2>/dev/null | grep '^queue=')"
check "and it waits no more" 0 "$(gone "5000.$$")"
# A reload asked while the plan waits for that turn ends the wait. No plan was cut: the next is due at once and keeps the
# time it is owed as the one after a cut plan (12-27: waits used it up, and the plan fell back to its hourly turn).
turnless_cut() {
  queue=(a1 a2 a3) at=0
  : >"$EVENTS"
  RELOAD_ASKED=1 POOL_HOLD=0 POOL_REPLANNED_US=7 POOL_REPLAN_CUT=$1
  whole_set_turn() { sleep "6000.$$"; }
  pool_topup() { :; }
  cloud_tick() { :; }
  wide=4 POOL_PLANNED=0 POOL_PLAN_SECS=600 POOL_PLAN_QUEUE_SECS=600 POOL_PLAN_GRACE=1 POOL_PLAN_KEPT=300 POOL_PLAN_POLL=0.1 pool_replan
  echo "queue=${queue[*]} since=$POOL_REPLANNED_US cut=$POOL_REPLAN_CUT"
}
check "a re-plan stopped as it waits for its turn is due again as it was" \
  "queue=a1 a2 a3 since=0 cut=0 queue=a1 a2 a3 since=0 cut=1" \
  "$(echo "$(turnless_cut 0 2>/dev/null | grep '^queue=') $(turnless_cut 1 2>/dev/null | grep '^queue=')")"
check "and it too waits no more" 0 "$(gone "6000.$$")"
# With the runner's file old and the runner lately heard from (burn_facts.waits), nothing is read here: no plan, due again.
unfed() {
  queue=(a1 a2 a3) at=0
  : >"$EVENTS"
  python3() { [ "$1 $2" = "tools/burn_facts.py waits" ]; }
  POOL_REPLAN_DUE=0  # on its own line: set for the call alone, what the call makes of it is lost
  wide=4 POOL_PLANNED=0 pool_replan
  echo "queue=${queue[*]} due=$POOL_REPLAN_DUE planned=$(grep -c '^replan' "$EVENTS")"
}
check "a re-plan waits for the runner's next file" "queue=a1 a2 a3 due=1 planned=0" "$(unfed 2>/dev/null | grep '^queue=')"
grace() { local f="$tree/no-such-plan"; pool_plan_cut "$1" && echo "$1 cut" || echo "$1 kept"; }
check "with no order left yet it is given POOL_PLAN_GRACE seconds, and all it needs when no reload is asked" \
  "29 kept 30 cut 500 kept" \
  "$(POOL_HOLD=0 POOL_PLAN_GRACE=30 POOL_REPLAN_CUT=0; RELOAD_ASKED=1; echo "$(grace 29) $(grace 30) $(RELOAD_ASKED=0; grace 500)")"
check "the plan after one that was cut has its time: only a whole one brings new ids in" "299 kept 300 cut" \
  "$(echo 1 >"$tree/no-such-plan.began"; POOL_HOLD=0 POOL_PLAN_GRACE=30 POOL_PLAN_KEPT=300 POOL_REPLAN_CUT=1 RELOAD_ASKED=1; echo "$(grace 299) $(grace 300)")"
# While a reload waits for a landing no re-plan starts (it would let more landings start), and one waits for nothing else.
waits() { pool_reload_waits && echo wait || echo plan; }
check "a re-plan waits for a reload that waits for a landing" "wait plan plan plan" \
  "$(POOL_HOLD=0 RELOAD_ASKED=1; POOL_LANDING=([1]=run); a=$(waits); b=$(POOL_LANDING=(); waits); c=$(RELOAD_ASKED=0; waits); d=$(POOL_HOLD=1; waits); echo "$a $b $c $d")"
# The changed puzzles are read beside the pool by a process that is no child of it, one at a time: no reload waits for it
# or stops it.
changed_read() {
  local POOL_READ_GAP=900
  rm -f "$RUNS/.rows_joined" "$RUNS/.rows_read" "$tree/read-on"
  : >"$EVENTS"
  real_pool_read_changed
  until grep -q '^read-changed' "$EVENTS" || ! in_time; do sleep 0.05; done
  real_pool_read_changed   # the first still reads
  sleep 0.3
  echo "readers=$(grep -c '^read-changed' "$EVENTS") children=$(jobs -p | grep -c .) joined=$([ -e "$RUNS/.rows_joined" ] && echo early)"
  : >"$tree/read-on"
  until [ -e "$RUNS/.rows_joined" ] || ! in_time; do sleep 0.05; done
  [ -e "$RUNS/.rows_joined" ] && echo "joined at its end"
}
check "changed puzzles are read by one process at a time, no child of the pool" \
  "readers=1 children=0 joined= joined at its end" "$(changed_read 2>/dev/null | tr '\n' ' ' | sed 's/ $//')"
rm -f "$RUNS/.rows_joined" "$RUNS/.rows.lock"
join_changed() {
  queue=(a0 a1 a2) at=1 POOL_REORDER=1
  POOL_RUNS=([1]=r1)
  printf '%s\n' n1 a2 r1 b2 n2 >"$RUNS/.joining"
  printf '%s\n' b1 b2 >"$RUNS/b1.bag"
  pool_join >/dev/null; pool_join
  rm -f "$RUNS/b1.bag"
  echo "${queue[*]}"
}
check "what it found joins the queue once, less what the pool has, a bag's ids too" "a0 a1 a2 n1 n2" "$(join_changed)"
# An order that is whole when the reload is asked is taken as it is.
reload_replan() {
  queue=(a1 a2 a3) at=0 POOL_PLAN_KEY=""
  RELOAD_ASKED=1 POOL_HOLD=0   # asked and still standing after the plan: not on the call, where it would end with it
  POOL_PLANNED=0 PLAN_REVERSE=1 POOL_PLAN_SECS=600 POOL_PLAN_POLL=0.1 pool_replan
  local due=no; reload_due && due=yes
  echo "queue=${queue[*]} busy=${POOL_PLAN_BUSY:-} due=$due kept=$([ "$POOL_PLAN_KEY" = "$(pool_plan_key)" ] && echo yes)"
}
resumed_plan=$(reload_replan 2>/dev/null)
check "a reload asked as the order is made: the order is taken, then the reload is due" \
  "queue=a3 a2 a1 busy= due=yes kept=yes" "$(printf '%s\n' "$resumed_plan" | grep '^queue=')"
# After the reload the re-plan is due only when what decides the order moved.
plan_keys() (
  unset -f git   # the key is git's blob ids: the pool's stub lists none
  repo="$tree/keyrepo"; mkdir -p "$repo/tools/data"; cd "$repo" || exit
  git init -q .
  save() { git add -A && git -c user.email=t@t -c user.name=t commit -qm x; }
  echo 1 >tools/prereset_plan.py; echo '[]' >tools/data/burn_requests.json; echo 1 >tools/other.py; save
  due() { POOL_REPLAN_DUE=0; pool_plan_due; printf '%s=%s ' "$1" "$POOL_REPLAN_DUE"; POOL_PLAN_KEY=$(pool_plan_key); }
  POOL_PLAN_KEY=$(pool_plan_key)
  due same
  echo 2 >tools/other.py; save; due other
  echo '["x"]' >tools/data/burn_requests.json; save; due request
  echo 2 >tools/prereset_plan.py; save; due planner
)
check "unchanged planner inputs make no re-plan due; a hand request or a changed planner does" \
  "same=0 other=0 request=1 planner=1 " "$(plan_keys)"
# The re-read backlog re-admits an id this run already finished once it is
# due again (10-14: quiptic-71/166/230/321, repaired after their runs failed,
# waited for the next burn), and adds one filed since. An id still queued or in
# flight is never added twice. The stub lists r1 once it has been handled, as
# --backlog does for a puzzle repaired after its run failed, and only once, as
# the ledger or the annotation then holds it out.
readmit_backlog() {
  # This runs in the re-plan's subshell, which holds the pool's state as it was at
  # the fork, while the pool goes on committing: a finished run still in that
  # state's POOL_RUNS is held, and the event log may already show it handled.
  # Listing it then spends the one listing on an id the plan drops as in flight
  # (12-03: three red runs). It is listed once the fork's state has it out.
  case " ${POOL_RUNS[*]} " in *" pooltest-$$-r1 "*) return 0 ;; esac
  grep -qE "^(ok|fail) pooltest-$$-r1( |$)" "$EVENTS" || return 0
  [ -e "$EVENTS.readmitted" ] && return 0
  : >"$EVENTS.readmitted"
  # r5 is listed while it is queued or in flight, not once it is handled: the
  # real backlog does not hold a puzzle whose annotation is committed. Slots are
  # refilled before the commit, so r5 may already have run by now.
  grep -qE "^(ok|fail) pooltest-$$-r5( |$)" "$EVENTS" && { echo "pooltest-$$-r1 pooltest-$$-rnew"; return; }
  echo "pooltest-$$-r1 pooltest-$$-rnew pooltest-$$-r5"
}
rm -f "$EVENTS.readmitted"
# 16 ids, so the pool is still running at a re-plan after r1 is handled however the runner is loaded.
POOL_N=16 BACKLOG_FN=readmit_backlog POOL_PLAN_SECS=600 replan_pool r
check "a re-plan re-admits a finished id due again and adds a new one; a queued id starts once" \
  "2 1 1" \
  "$(awk -v p="pooltest-$$-r" '$1 == "start" { s[$2]++ } END { print s[p "1"] + 0, s[p "new"] + 0, s[p "5"] + 0 }' "$EVENTS")"
rm -f "$EVENTS.readmitted"
fi  # part

if part 2; then
POOL_SYNC_SECS=1 POOL_REPLANNED_US=0
# Cold solves are held (12-10): ~3,000 held ids sat in the queue and the launch skipped them one python
# start at a time. They leave the queue in one go when the hold's signature changes (pool_held_tick),
# a skip is no launch, and no held id is ever started.
held_wait() { until ! kill -0 "$POOL_HELD_PID" 2>/dev/null; do sleep 0.05; done; }
queue=(hq1 hn1 hq2 hn2 hq3 hn3) at=1 POOL_HELD_SIG="" POOL_HELD_PID="" POOL_HELD_CHECK_US=0 POOL_HELD_SECS=0
HELD_IDS="hq1 hq2 hq3" HOLD_SIG=1
held_say=$(pool_held_tick; held_wait 2>/dev/null; pool_held_tick; echo "queue=${queue[*]}")
check "the held ids leave the queue in one go, what was launched already stays" "queue=hq1 hn1 hn2 hn3" \
  "$(grep '^queue=' <<<"$held_say")"
check "and the line says how many" 1 "$(grep -c 'the hold or its release list changed: 2 of 5 queued ids dropped at once' <<<"$held_say")"
queue=(hq1 hn1 hq2 hn2) at=0 POOL_HELD_SIG=sig-1 HOLD_SIG=1
pool_held_tick
check "an unchanged hold is not asked again" "queue=hq1 hn1 hq2 hn2 pid=" "queue=${queue[*]} pid=$POOL_HELD_PID"
POOL_HELD_SIG=sig-1 POOL_HELD_PID="" HOLD_SIG=2; echo "{}" >"$RUNS/hq2.fill"; echo "sid1 solve" >"$RUNS/hq1.sid"
held_say=$(pool_held_tick; held_wait 2>/dev/null; pool_held_tick; echo "queue=${queue[*]}")
check "a finished fill, or a conversation begun with a solve, is not dropped" "queue=hq1 hn1 hq2 hn2" \
  "$(grep '^queue=' <<<"$held_say")"
rm -f "$RUNS/hq2.fill" "$RUNS/hq1.sid"
# A reload asks for the drop and a re-plan again.
POOL_HELD_SIG=x POOL_REPLAN_DUE=0 RELOAD_ASKED=1 POOL_HOLD=0 POOL_PLAN_KEY=of-older-code
eval "$(sed -n '/^reload_burn() {/,/^}/p' "$SCRIPT")"
reload_watch() { :; }
reload_burn >/dev/null 2>&1
check "a reload empties the hold's signature, and moved ordering code makes the re-plan due" "|1" "$POOL_HELD_SIG|$POOL_REPLAN_DUE"
# The pool: 6 held ids ahead of and among 6 others, a width of 2. The held start nothing, the others each run once.
HOLD_SIG=3 HELD_IDS="" POOL_HELD_SIG="" POOL_HELD_PID="" POOL_HELD_CHECK_US=0 POOL_HELD_SECS=0
: >"$EVENTS"; handled=0
echo 2 >"$WIDTH_FILE"; rm -f "$WIDTH_FILE.one" "$WIDTH_FILE.zeroed" "$WIDTH_FILE.napped"
HELD_IDS=""; queue=(); for i in 1 2 3; do queue+=("pooltest-$$-hold$i"); HELD_IDS="$HELD_IDS pooltest-$$-hold$i"; done
for i in 1 2 3 4 5 6; do queue+=("pooltest-$$-n$i"); done
for i in 4 5 6; do queue+=("pooltest-$$-hold$i"); HELD_IDS="$HELD_IDS pooltest-$$-hold$i"; done
at=0
out=$(run_pool "Annotate" "Annotate @ in @PATH@" 0 2>&1)
check "held ids start no run; the others each start and commit once" "0 6 6" \
  "$(grep -c "^start pooltest-$$-hold" "$EVENTS") $(grep -c "^start pooltest-$$-n" "$EVENTS") $(grep -c "^ok pooltest-$$-n" "$EVENTS")"
HELD_IDS="" HOLD_SIG=0
# While the cloud takes work only home's puzzles start here (cloud_next), and a pool whose whole queue waits for the
# cloud goes on taking its turns. Not known at turn 1; two of six are home's from turn 2; every one is, three turns
# after those two have ended.
gated_pool() (
  CLOUD_DIR="$tree/gated" GATE=0 POOL_TURN_SECS=1 turns=0 over=0
  mkdir -p "$CLOUD_DIR"; echo "1 20" >"$CLOUD_DIR/batches"
  cloud_tick() {
    turns=$((turns + 1))
    [ "$turns" != 2 ] || { CLOUD_GATE=1 CLOUD_HOME=(["pooltest-$$-c2"]=1 ["pooltest-$$-c5"]=1); echo known >>"$EVENTS"; }
    [ "$(grep -c "^ok pooltest-$$-c[25]$" "$EVENTS")" -lt 2 ] || over=$((over + 1))
    [ "$over" != 3 ] || { echo 0 >"$CLOUD_DIR/batches"; echo all >>"$EVENTS"; }
  }
  : >"$EVENTS"
  queue=(); for i in 1 2 3 4 5 6; do queue+=("pooltest-$$-c$i"); done
  at=0
  run_pool "Annotate" "Annotate @ in @PATH@" 0
)
out=$(gated_pool 2>&1)
check "with the cloud at work the pool starts home's alone, waits, and takes the rest when it may" \
  "known c2 c5 all c1 c3 c4 c6" \
  "$(awk '$1 == "known" || $1 == "all" { print $1 } $1 == "start" { sub(/.*-/, "", $2); print $2 }' "$EVENTS" | xargs)"
# A kept "held" answer outlives the puzzle's solve: a finished run forgets it, so the launch asks again
# (12-16 times-2950: solved and annotated by a run, then queued again by a reread, skipped "no answers yet").
LAUNCH_CHECK=([pooltest-$$-stale]=$'cold\t\n')
pool_refused "pooltest-$$-stale" cold; stale_kept=$?
pool_forget "pooltest-$$-stale"
check "a kept held answer holds the id until its run ends, then the launch asks again" "0 none" \
  "$stale_kept ${LAUNCH_CHECK[pooltest-$$-stale]-none}"
check "pool_reap forgets what was known of the run that ended" "1" \
  "$(sed -n '/^pool_reap() {/,/^}/p' "$SCRIPT" | grep -c 'pool_forget "\$id"')"
# The answers stand until what judges them moves, and a failed read is the single-id tools', the hold's among them.
LAUNCH_SIG=s1 LAUNCH_CHECK=([a]=x)
pool_checks_current s1; kept="${LAUNCH_CHECK[a]-none}"; pool_checks_current s2
check "the launch's answers go when the hold's rules move, not before" "x none s2" "$kept ${LAUNCH_CHECK[a]-none} $LAUNCH_SIG"
LAUNCH_CHECK=([h1]=! [h2]=!) HELD_IDS=" h1 "
check "a window that could not be read: the hold is asked of the one id" "0 1" \
  "$(pool_refused h1 cold; a=$?; pool_refused h2 cold; echo "$a $?")"
LAUNCH_SIG="" LAUNCH_CHECK=() HELD_IDS=""

# --- landings -------------------------------------------------------------------
# The pool with landings that take a while: a wave of runs ends at once, wider than the lanes. A landing lasts
# until three have been under way at once and a run has started since the first began; a sync comes due then.
lanes_pool() (
  finish_puzzle() {
    WORKER_BAG_AGAIN="" WORKER_BAG_REQUEUE=""
    echo "land $1" >>"$EVENTS"
    until awk '$1 == "land" { n++ } $1 == "start" && n { s = 1 } END { exit !(n >= 3 && s) }' "$EVENTS"; do
      in_time || break; sleep 0.05; done
    : >"$tree/lanes-full"
    echo "landed $1" >>"$EVENTS"
  }
  eval "real_$(declare -f pool_land)"
  pool_land() { real_pool_land "$@"; until grep -q "^land $1$" "$EVENTS"; do sleep 0.02; done; }   # logged before the next launch
  eval "clock_$(declare -f pool_sync_due)"
  pool_sync_due() { [ -e "$tree/lanes-full" ] && clock_pool_sync_due; }
  wave_width() { echo 5; }
  # after the first five, no launch until three landings are under way: so runs do start under them
  pool_pressed() { [ "$at" -ge 5 ] && [ "$(grep -c '^land ' "$EVENTS")" -lt 3 ]; }
  GATE=0 POOL_SYNC_SECS=0 POOL_LANES=3
  rm -f "$tree/lanes-full"
  : >"$EVENTS"
  queue=(); for i in $(seq 1 14); do queue+=("pooltest-$$-l$i"); done
  at=0
  run_pool "Annotate" "Annotate @ in @PATH@" 0
)
lanes_out=$(lanes_pool 2>&1)
lanes_got=$(awk '$1 == "land" { n++; l[$2]++; if (n > most) most = n } $1 == "landed" { n-- }
          $1 == "start" && n > 0 { during++ }
          $1 == "sync" { if (n > 0) under++; if ($2 != "inflight=0") mid++ }
          $1 == "ok" { ok[$2]++ }
          END { a = 0; for (i in l) if (l[i] == 1) a++; b = 0; for (i in ok) if (ok[i] == 1) b++
                print most, (during > 0), under + 0, (mid > 0), a, b }' "$EVENTS")
check "landings run side by side up to POOL_LANES, runs start meanwhile, the tree moves under none, each id lands once" \
  "3 1 0 1 14 14" "$lanes_got"
[ "$lanes_got" = "3 1 0 1 14 14" ] || { cat "$EVENTS"; printf '%s\n' "$lanes_out" | tail -n 15; }

# What pool_reap takes next, from the runs' last files alone (none of these pids is alive).
lane_pick() (
  POOL_RUNS=() POOL_LANDING=() POOL_ADOPTED=() POOL_CLOUD=() POOL_LANES=2 POOL_LAND_HOLD=0
  local n=0 id a b
  for id in old mid new; do
    n=$((n + 1)); POOL_RUNS[$((99999990 + n))]="pooltest-$$-$id"
    echo 0 >"/tmp/ct-prereset-pooltest-$$-$id.rc"
  done
  touch -d '3 hours ago' "/tmp/ct-prereset-pooltest-$$-old.rc"; touch -d '1 hour ago' "/tmp/ct-prereset-pooltest-$$-mid.rc"
  next() { local p; p=$(pool_finished); if [ -z "$p" ]; then echo none; else echo "${POOL_RUNS[$p]##*-}"; fi; }
  next
  sleep 600 >/dev/null & a=$!   # alive until killed below, however slow the machine
  POOL_RUNS[$a]="pooltest-$$-a" POOL_LANDING[$a]=run
  next
  sleep 600 >/dev/null & b=$!
  POOL_RUNS[$b]="pooltest-$$-b" POOL_LANDING[$b]=run
  next                                              # both lanes taken
  : >"/tmp/ct-prereset-pooltest-$$-b.land.turn"; next   # one waits to commit: its lane is free
  rm "/tmp/ct-prereset-pooltest-$$-b.land.turn"
  echo 1 >"/tmp/ct-prereset-pooltest-$$-new.rc"; next   # a failure needs no lane
  printf 'x\ny\n' >"$RUNS/pooltest-$$-new.bag"; echo "Error: Reached max turns (52)" >"/tmp/ct-prereset-pooltest-$$-new.txt"
  next                                              # a bag out of turns is landed, so it does
  echo 0 >"/tmp/ct-prereset-pooltest-$$-b.land"; next   # a landing that ended is seen to first
  unset "POOL_RUNS[$b]" "POOL_LANDING[$b]"; POOL_LAND_HOLD=1; next   # the tree waits to move
  kill "$a" "$b" 2>/dev/null
  rm -f "$RUNS/pooltest-$$-new.bag"
)
check "the oldest finished first, none past the lanes or while the tree waits to move, a failure at once, an ended landing before all" \
  "old old none old new none b none" "$(lane_pick 2>/dev/null | xargs)"

# The width counts sessions: a run going, and a landing only at its fix run; not a finished run in
# line or at its second look's calls, a landing's checks or a cloud result's.
eval "$(sed -n '/^on_fix_run() {/,/^}/p' "$SCRIPT")"
sessions() (
  POOL_RUNS=() POOL_LANDING=() POOL_CLOUD=() POOL_ADOPTED=() POOL_ENDED=() POOL_FIXING=0 POOL_LANDER=""
  local id pids=()
  for id in srun sland scloud sended slook; do
    sleep 600 >/dev/null & pids+=("$!")
    POOL_RUNS[$!]="pooltest-$$-$id"
  done
  POOL_LANDING[${pids[1]}]=run POOL_CLOUD[${pids[2]}]=1
  echo 0 >"/tmp/ct-prereset-pooltest-$$-sended.rc"
  : >"/tmp/ct-prereset-pooltest-$$-slook.look"
  pool_live
  ( POOL_LANDER="pooltest-$$-sland"; on_fix_run 1 ); pool_live
  ( POOL_LANDER="pooltest-$$-sland"; on_fix_run 0 ); pool_live
  # the average: a session that ended (one run over, one at its second look) counts for the stretch it ended in, then no more
  for id in 1 2; do
    POOL_RUN_US=0 POOL_MARK_US=$(( ${EPOCHREALTIME/[.,]/} - 10000000 )); pool_mark
    echo $(( (POOL_RUN_US + 5000000) / 10000000 ))
  done
  kill "${pids[@]}" 2>/dev/null
)
check "the width counts the sessions running" "1 2 1 3 1" "$(sessions 2>/dev/null | xargs)"

# --- what waits holds nothing up ----------------------------------------------------
# A run at its second look's calls keeps neither its slot nor a landing lane: with one of each, the next
# puzzle runs and lands while the first still waits for its call.
slow_look() (
  wave_width() { echo 1; }
  finish_puzzle() { WORKER_BAG_AGAIN="" WORKER_BAG_REQUEUE=""; echo "land $1 $WORKER_ASKED" >>"$EVENTS"; }
  LOOK_ID="pooltest-$$-w1" POOL_LANES=1 POOL_POLL_SECS=0.2 POOL_SYNC_SECS=3600
  : >"$EVENTS"; queue=("pooltest-$$-w1" "pooltest-$$-w2") at=0
  run_pool "Annotate" "Annotate @ in @PATH@" 0 >/dev/null 2>&1
  awk '$1 == "look" || $1 == "land" || $1 == "start" { sub(/.*-/, "", $2); printf "%s-%s ", $1, $2 }' "$EVENTS"
  grep -c "^land pooltest-$$-w1 /tmp/ct-prereset-pooltest-$$-w1.asked$" "$EVENTS"
)
check "a run waiting for its second look holds neither the slot nor the lane, and its landing is given the replies" \
  "start-w1 look-w1 start-w2 look-w2 land-w2 land-w1 1" "$(slow_look)"
# A launch whose window is being read says so at once, runs in flight or none; it goes on when the window is in, and
# reads anew for a puzzle the window does not have.
ahead() (
  local a b
  POOL_RUNS=() queue=(p1 $(seq -f 'q%g' 70) p3) at=0 POOL_LANDING=() POOL_ADOPTED=() POOL_CLOUD=() RELOAD_ASKED=0 POOL_TURN_SECS=600 POOL_POLL_SECS=0.2
  python3() {
    until [ -e "$tree/go" ]; do sleep 0.05; done
    awk '{ print $0 "\tpath\tP" } $0 == "p1" { print $0 "\tcold\t" }'
  }
  rm -f "$tree/go"
  pool_checks_of p1; a=$?
  pool_checks_of p1; echo "$a $?"
  : >"$tree/go"
  sleep 600 >/dev/null 2>&1 & b=$!; POOL_RUNS=([$b]="pooltest-$$-ahead")
  pool_reap; echo "$((SECONDS < 300))"   # back for the window, long before the run's end or the turn's
  pool_ahead_over; echo "told again $?"
  pool_checks_of p1; echo "$? ${#LAUNCH_CHECK[@]} $(pool_path q1)"
  pool_refused p1 cold; a=$?; pool_refused q1 cold; echo "cold $a $?"
  at=71; pool_checks_of p3; echo "moved on $?"
  until pool_ahead_over; do sleep 0.05; done
  LAUNCH_CHECK=()
  pool_checks_of p3; echo "$? ${!LAUNCH_CHECK[*]}"
  kill "$b"
)
check "a window is read beside the pool and never waited for" \
  "2 2 1 told again 1 0 60 P cold 0 1 moved on 2 0 p3" "$(SECONDS=0; ahead 2>/dev/null | xargs)"
# So the cloud lane has its turns with nothing in flight here, and the one read serves the launch when it is in.
idle_reads() (
  CLOUD_DIR="$tree/idle" GATE=0 POOL_TURN_SECS=1 POOL_CHECK_SECS=600 turns=0
  rm -f "$tree/go" "$tree/reads"
  eval "real_$(declare -f python3)"
  python3() {
    [ "$1" = tools/launch_checks.py ] || { real_python3 "$@"; return; }
    echo read >>"$tree/reads"; until [ -e "$tree/go" ]; do sleep 0.05; done; return 1
  }
  cloud_tick() { turns=$((turns + 1)); [ "$turns" != 3 ] || { echo turn3 >>"$EVENTS"; : >"$tree/go"; }; }
  : >"$EVENTS"; queue=("pooltest-$$-i1") at=0
  run_pool "Annotate" "Annotate @ in @PATH@" 0 >/dev/null 2>&1
  awk '$1 == "turn3" || $1 == "start" { print $1 }' "$EVENTS"; wc -l <"$tree/reads"
)
check "with nothing in flight the cloud lane has its turns while the launch's read goes on" "turn3 start 1" "$(idle_reads | xargs)"
# The loop has its turn though nothing ended.
idle_turn() (
  POOL_RUNS=() POOL_LANDING=() POOL_ADOPTED=() POOL_CLOUD=() POOL_TURN_SECS=1 POOL_POLL_SECS=0.2 RELOAD_ASKED=0
  local t0=$SECONDS a
  sleep 600 >/dev/null & a=$!
  POOL_RUNS[$a]="pooltest-$$-idle"
  pool_reap
  echo "${#POOL_RUNS[@]} $((SECONDS - t0 < 300))"
  kill "$a" 2>/dev/null
)
check "with nothing ending, pool_reap gives the loop its turn" "1 1" "$(idle_turn 2>/dev/null)"
# Memory pressure holds a launch without holding this shell, for POOL_PSI_MAX_SECS a launch.
held_launch() (
  local id="pooltest-$$-psi" t0=$SECONDS
  GATE=0
  queue=("$id") at=0 POOL_RUNS=() POOL_TMPL="Annotate @" POOL_PSI_FILE="$tree/psi" POOL_PSI_SINCE_US=0
  echo "some avg10=4.20 avg60=1.00 avg300=1.00 total=5" >"$POOL_PSI_FILE"
  checks_in "$id"
  pool_launch "$id" >/dev/null 2>&1; echo "held $? ${#POOL_RUNS[@]} $((POOL_PSI_SINCE_US > 0)) $((SECONDS - t0 < 150))"   # half the hold's bound
  POOL_PSI_SINCE_US=$(( ${EPOCHREALTIME/[.,]/} - 301 * 1000000 ))
  pool_launch "$id" >/dev/null 2>&1; echo "bound $? ${#POOL_RUNS[@]} $POOL_PSI_SINCE_US"
  pool_launch "$id" >/dev/null 2>&1; echo "next $?"
  echo "some avg10=0.90 avg60=1.00 avg300=1.00 total=5" >"$POOL_PSI_FILE"
  pool_launch "$id" >/dev/null 2>&1; echo "calm $? ${#POOL_RUNS[@]} $POOL_PSI_SINCE_US"
  wait "${!POOL_RUNS[@]}"
)
check "a launch held for memory comes back at once, one goes after the bound, all once it is calm" \
  "held 2 0 1 1|bound 0 1 0|next 2|calm 0 2 0" "$(held_launch 2>/dev/null | paste -sd'|')"
# The disk's floor holds the width at 0 and gives it back the moment it lifts, asked for afresh.
floor_width() (
  eval "$(sed -n '/^footprint_hold() {/,/^}/p' "$SCRIPT")"
  python3() { cat "$tree/floor"; }
  wave_width() { echo asked >>"$EVENTS"; echo 9; }
  cd "$REPO" || exit; : >"$EVENTS"
  wide=12 POOL_FOOT_SHORT=0 queue=(a) at=0 POOL_RUNS=()
  for f in 16 0 0 16 16 4; do echo "$f" >"$tree/floor"; footprint_hold >>"$tree/floor-said"; echo "$wide"; done
  grep -c asked "$EVENTS"; grep -c 'under its free-space floor' "$tree/floor-said"
)
check "the width under the disk's floor is 0, and is asked for once when it lifts" "12 0 0 9 9 4 1 1" "$(floor_width 2>/dev/null | xargs)"
# Outside the machine's hours the pool goes on taking its turns, the cloud lane's among them, and starts hand requests
# alone, those the quota has room for; when the hours open the width is asked for and the rest starts.
closed_pool() (   # the runs the quota allows, the batches the cloud's setting wants
  eval "$(sed -n '/^footprint_hold() {/,/^}/p' "$SCRIPT")"
  CLOUD_DIR="$tree/closed" BURN_REQUESTS="$tree/asked.json" GATE=0 POOL_TURN_SECS=1 POOL_CHECK_SECS=600 turns=0 WIDE_PACE=""
  mkdir -p "$CLOUD_DIR/lease"; echo "$2 20" >"$CLOUD_DIR/batches"
  : >"$CLOUD_DIR/lease/pooltest-$$-h5"
  echo "[\"pooltest-$$-h3\", \"pooltest-$$-h5\", \"pooltest-$$-none\"]" >"$BURN_REQUESTS"
  eval "stub_$(declare -f python3)"
  python3() {
    if [ "$1" != tools/footprint.py ]; then stub_python3 "$@"
    elif [ -e "$tree/open" ]; then echo 4
    else echo "0 closed 4"; fi
  }
  wave_width() { if [ -e "$tree/open" ]; then echo "4 $PACE"; else echo "0 $PACE"; fi; }
  cloud_tick() {
    turns=$((turns + 1))
    ! cloud_open || echo "may send" >>"$EVENTS"
    [ "$turns" != 5 ] || { rm -f "$CLOUD_DIR"/lease/*; : >"$tree/open"; echo open >>"$EVENTS"; }
  }
  pool_nap() { echo napped >>"$EVENTS"; : >"$tree/open"; }
  : >"$EVENTS"; rm -f "$tree/open"
  PACE="$1" POOL_FOOT_SHORT=0
  queue=(); for i in 1 2 3 4 5; do queue+=("pooltest-$$-h$i"); done
  at=0
  run_pool "Annotate" "Annotate @ in @PATH@" 0
)
closed_said() { awk '$1 == "open" || $1 == "napped" { print $1 } $1 == "start" { sub(/.*-/, "", $2); print $2 }' "$EVENTS" | xargs; }
out=$(closed_pool 4 0 2>&1)
check "outside the hours a hand request starts, but one lent out, and the rest when they open" "h3 open h1 h2 h4 h5" "$(closed_said)"
check "the log says why nothing starts, in the words of a pause" 1 "$(grep -c "^--- paused: outside this machine's hours" <<<"$out")"
out=$(closed_pool 0 0 2>&1)
check "with no room in the quota no hand request starts either" "open" "$(closed_said | cut -d' ' -f1)"
sends() (
  CLOUD_DIR="$tree/closed" DRY_RUN=0 WAVE_WHAT="${4:-Annotate}" wide="$1" WIDE_PACE="$2"
  echo "$3 20" >"$CLOUD_DIR/batches"; cloud_open; echo $?
)
check "the cloud lane sends by the quota, not by this machine's width; none without a setting or in another pool" \
  "0 0 1 1 1 1" "$(echo $(sends 0 3 7) $(sends 2 "" 7) $(sends 0 0 7) $(sends 0 "" 7) $(sends 0 3 0) $(sends 3 3 7 Backfill))"
# The planner's second word, and what stands when it has none.
two_widths() (
  wave_width() { echo "$SAID"; }
  WIDE_PACE=5; for SAID in "0 3" "2" "4 0"; do set_width; echo "$wide:$WIDE_PACE"; done
)
check "the quota's runs are read beside the width" "0:3 2:3 4:0" "$(two_widths | xargs)"
# The nap at width 0 ends for a result home from the cloud, or the floor lifted.
nap() (
  POOL_CHECK_SECS=600 POOL_TURN_SECS=1 CLOUD_DIR="$tree/nap" RELOAD_ASKED=0 POOL_FOOT_SHORT=1
  local t0=$SECONDS
  python3() { echo "$FLOOR"; }
  mkdir -p "$CLOUD_DIR/in"; pool_nap; echo $((SECONDS - t0 < 300))
)
check "the nap ends when the disk is over its floor" 1 "$(FLOOR=16 nap)"
mkdir -p "$tree/nap/in/x"; echo b >"$tree/nap/in/x/base"
check "and for a result home from the cloud" 1 "$(FLOOR=0 nap)"

# What a landing hands back reaches the queue of the pool's shell, and what it said the log in one piece.
eval "real_$(sed -n '/^finished_puzzle() {/,/^}/p' "$SCRIPT")"
outcome() (   # what the landing's worker_finish returns, [its mode]
  finished_puzzle() { real_finished_puzzle "$@"; }
  finish_puzzle() { echo "  checking $1"; echo "turns=${WORKER_TURN_LIMIT:-}" >&2; WORKER_BAG_AGAIN="a1" WORKER_BAG_REQUEUE="r1 r2"; return "$RC"; }
  worker_failed() { echo "resumes $1"; }
  POOL_RUNS=() POOL_LANDING=() WAVE_FAILED_IDS=() queue=(gone q1) at=1 RC="$1"
  pool_land "pooltest-$$-o" Annotate "${2:-run}"
  echo "busy=${#POOL_RUNS[@]}"
  while [ ${#POOL_RUNS[@]} -gt 0 ]; do pool_reap; done
  echo "queue=${queue[*]:1} failed=${WAVE_FAILED_IDS[*]:-} left=$(compgen -G "/tmp/ct-prereset-pooltest-$$-o.land*")"
)
check "a bag's reopened and unreached puzzles are next in the queue" \
  "busy=1|  checking pooltest-$$-o|turns=|  [a1] its lights sent back are solved next|queue=r2 r1 a1 q1 failed= left=" "$(outcome 0 | paste -sd'|')"
check "a landing whose fix run was cut off is a failure, its conversation kept to resume" \
  "resumes pooltest-$$-o|queue=q1 failed=pooltest-$$-o left=" "$(outcome 3 | tail -n 2 | paste -sd'|')"
check "a bag out of turns lands what it finished, and is judged a failure once it has" \
  "turns=1|queue=r2 r1 a1 q1 failed=pooltest-$$-o left=" "$(outcome 0 turn | grep '^turns\|^queue' | paste -sd'|')"

# A landing killed part way leaves no outcome.
killed() (   # how many of its tries are killed
  finish_puzzle() {
    echo "try" >>"$tree/tries"
    [ "$(wc -l <"$tree/tries")" -gt "$KILLS" ] || kill -9 "$BASHPID"
    WORKER_BAG_AGAIN="" WORKER_BAG_REQUEUE=""
  }
  worker_land_rest() { echo "rest ${1##*-} ${3##*/}" >>"$EVENTS"; return "${REST:-0}"; }
  worker_failed() { echo "resumes ${1##*-} $5" >>"$EVENTS"; }
  finished_puzzle() { echo "ok ${1##*-}" >>"$EVENTS"; }
  : >"$EVENTS"; : >"$tree/tries"
  POOL_RUNS=() POOL_LANDING=() WAVE_FAILED_IDS=() queue=(gone q1) at=1 KILLS="$1"
  pool_land "pooltest-$$-k" Annotate run
  while [ ${#POOL_RUNS[@]} -gt 0 ]; do pool_reap >/dev/null; done
  grep '^rest\|^ok\|^resumes' "$EVENTS"
  echo "tries=$(wc -l <"$tree/tries" | tr -d ' ') next=${queue[1]##*-}"
)
check "a landing that was killed is landed once more, less what it had committed" \
  "rest k HEAD|ok k|tries=2 next=q1" "$(killed 1 2>/dev/null | paste -sd'|')"
check "one killed after its last commit is done" "rest k HEAD|tries=1 next=q1" "$(REST=1 killed 1 2>/dev/null | paste -sd'|')"
check "killed twice, its conversation is resumed, next in the queue" \
  "rest k HEAD|rest k HEAD|resumes k were stopped from outside|tries=2 next=k" "$(killed 9 2>/dev/null | paste -sd'|')"

# A sync that brings new shell code: the pool re-execs itself onto it at its
# loop top, adopts the runs in flight, reaps them with the new code, and goes
# on with the queue. A harness of the pool's own functions stands in for the
# script, and its "sync" rewrites the harness, as a sync moving the tree does.
# Each step waits for the event before it, not for a time.
HARNESS="$tree/harness.sh"
REEXEC_EVENTS="$tree/reexec-events"
cat >"$HARNESS" <<'EOF'
set -uo pipefail
CODE=old
CT_CLOUD_DIR="$tree/no-cloud" . "$(dirname "$SCRIPT")/cloud_lane.sh"   # off; its state is carried over the exec
eval "$(grep -E '^(declare -A )?POOL_[A-Z_]+=' "$SCRIPT")"
declare -A LAUNCH_CHECK=() LAUNCH_PATH=()   # the launch's answers and the read of them; the script declares them at top level
LAUNCH_SIG="" AHEAD_PID="" AHEAD_F="" AHEAD_TOLD=""
REFUSED_WHY=""
POOL_PSI_FILE=/dev/null
pool_ask_looks() { :; }     # the second look's calls are tested above
pool_held_tick() { :; }     # the held ids' drop is tested above
tools/low_cpu.sh() { "$@"; }   # the python3 stub below, not a niced real one
for fn in queue_save pool_what bag_rule pool_live pool_mark pool_launch pool_reap pool_adopted_done pool_forget pool_checks_of pool_path pool_refused pool_refuse pool_interval_start \
          pool_session pool_over pool_rc pool_turn_limited pool_finished pool_lane_free pool_land pool_land_job pool_landed pool_sync_due \
          set_width pool_say_closed hand_next pool_room pool_waits \
          pool_checkpoint run_pool resumed_first shell_sum reexec_self reexec_load pool_plan_key pool_plan_due pool_topup pool_topup_room weekly_read reload_due pool_reload_waits pool_apply_fill \
          pool_ahead_going pool_ahead_drop pool_ahead_over pool_checks_current pool_release_tails pool_has pool_join; do
  block="$(sed -n "/^$fn() {/,/^}/p" "$SCRIPT")"
  [ -n "$block" ] || { echo "ALERT tools/prereset_backfill.sh no longer defines $fn()" >>"$EVENTS"; exit 1; }
  eval "$block"
done
eval "$(sed -n '/^REEXEC_VARS=(/,/)$/p' "$SCRIPT")"
# The old code goes into the exec with an answer and a read in hand.
pool_held_sig() { echo sig; }
eval "real_$(declare -f reexec_self)"
reexec_self() { LAUNCH_SIG=sig LAUNCH_CHECK[known]=known AHEAD_F="$tree/read" AHEAD_PID=$$; real_reexec_self; }
POOL_LAUNCH_GAP_US=100000 POOL_CHECK_SECS=600 POOL_SYNC_SECS=0 POOL_POLL_SECS=0.2   # a checkpoint has the window read again, a turn's wait
RELOAD_ASKED=0 WATCH_PID="" WIDE_PACE=""
declare -A SHAPE_RULE_OF=()
ROUND_LAUNCHED=0 NAP_SAID=0 SHAPE_SWEPT=0 BURN_ROUND=1 annotate_stopped=0   # top-level state REEXEC_VARS carries
ledger_tick() { :; }
[ -n "${CT_PRERESET_STATE:-}" ] || { CLOUD_FILLING=batch-p CLOUD_FILL_PID=$$; CLOUD_HOME=([x9]=1); }   # the old code has a pick at work, and knows what is home's
RUN_LOG="$tree/runlog" PRERESET_SELF="$0" SHELL_FILES=("$0") RUNS="$tree/runs" DRY_RUN=0
queue=($IDS) at=0 requeued=" " resumed=" " WAVE_FAILED_IDS=() wide=""
resets_in=1 RESET_AT=0 STOP_AT=0 POOL_PHASE=annotate fields=() field_i=0
SYNC_OK_US=${EPOCHREALTIME/[.,]/}  # set at the script's top level; reexec_self carries it
if [ -n "${CT_PRERESET_STATE:-}" ]; then
  st=$CT_PRERESET_STATE; unset CT_PRERESET_STATE
  reexec_load "$st"
  echo "adopted $$ ${POOL_RUNS[*]}" >>"$EVENTS"
  echo "picking $CLOUD_FILLING ${!CLOUD_HOME[*]}" >>"$EVENTS"; CLOUD_FILLING=""
  echo "kept ${LAUNCH_CHECK[known]:-} ${AHEAD_F##*/}" >>"$EVENTS"; pool_ahead_drop
fi
SHELL_SUM=$(shell_sum)
# Wait until a line of the events starts with $1. A pool that never gets there is the watchdog's.
until_event() {
  until grep -q "^$1" "$EVENTS"; do
    [ -d "$tree" ] && [ "$SECONDS" -lt "${POOL_TEST_SECS:-420}" ] || { echo "ALERT no event: $1" >>"$EVENTS"; return 1; }
    sleep 0.05
  done
}
# x1 ends once x2 and x3 have started; every other run outlasts the exec.
run_claude() {
  echo "start $1 $CODE" >>"$EVENTS"
  case "$1" in *-x1) until_event "start ${1%1}2 "; until_event "start ${1%1}3 " ;; *) until_event adopted ;; esac
  echo "end $1" >>"$EVENTS"
}
# A landing is logged before the pool goes on to the refill.
eval "real_$(declare -f pool_land)"
pool_land() { real_pool_land "$@"; case "$1" in *-x1) until_event "landing $1" ;; esac; }
# x1's landing lasts until its slot is refilled, so the sync comes due under it.
finish_puzzle() {
  WORKER_BAG_AGAIN="" WORKER_BAG_REQUEUE=""
  case "$1" in *-x1) echo "landing $1" >>"$EVENTS"; until_event "start ${1%1}4 " ;; esac
  echo "ok $1 $CODE $$" >>"$EVENTS"
}
# No sync before x1's landing: a run that has ended but is not landing yet is adopted like one still
# going, so whether x1 was among the adopted hung on the clock.
eval "clock_$(declare -f pool_sync_due)"
pool_sync_due() { grep -q '^landing' "$EVENTS" && clock_pool_sync_due; }
finished_puzzle() { :; }
handle_failed_run() { echo "fail $1 $CODE" >>"$EVENTS"; }
sync_wave() {
  echo "sync ${#POOL_RUNS[@]}" >>"$EVENTS"
  [ -e "$tree/moved" ] && return
  touch "$tree/moved"
  sed 's/^CODE=old$/CODE=new/' "$PRERESET_SELF" >"$PRERESET_SELF.new" && mv "$PRERESET_SELF.new" "$PRERESET_SELF"
}
after_wave() { return 0; }
wave_width() { echo 3; }
past_deadline() { false; }
whole_set_turn() { :; }   # the host's turn is had at once
pool_pressed() { false; }   # the machine's own memory pressure is not the test's
needs_solve() { false; }
pool_fill_kept() { return 1; }   # no kept fill here (tested above)
worker_put_back() { :; }
worker_kind() { echo; }
worker_implausible() { false; }
alert() { echo "ALERT $*" >>"$EVENTS"; }
pool_bag() { :; }
worker_sweep_scratch() { :; }
git() { echo abc1234; }
python3() {
  case "$1" in
    tools/puzzle_paths.py) mkdir -p "$tree/puzzles/x"; : >>"$tree/puzzles/x/$2.json"; echo "$tree/puzzles/x/$2.json" ;;
    tools/weekly_usage.py) echo 10 ;;
    tools/annotate_check.py) return 1 ;;   # --nothing-due: there is work
    tools/unit_queue.py) return 1 ;;   # the nightly is annotating none of these
    tools/launch_checks.py) return 1 ;;   # the window is not read here: the single-id tools answer
    tools/clues_only.py|tools/clue_answer_fit.py|tools/grid_halfturn.py|tools/quick_set_held.py|tools/solutions_wanted.py|tools/kept_fill.py) return 0 ;;   # no check refuses
    tools/prereset_plan.py) return 1 ;;   # --cold-held: it is not; --media-held: the media disk is there
    *) echo "ALERT unexpected python3 $*" >>"$EVENTS"; return 1 ;;
  esac
}
run_pool Annotate "Annotate @" 0
echo "finished $$ $CODE" >>"$EVENTS"
EOF
reexec_ids=""; for i in $(seq 1 6); do reexec_ids="$reexec_ids pooltest-$$-x$i"; done
mkdir -p "$tree/runs"
: >"$REEXEC_EVENTS"
EVENTS="$REEXEC_EVENTS" IDS="$reexec_ids" SCRIPT="$SCRIPT" tree="$tree" \
  bash "$HARNESS" >"$tree/reexec-out" 2>&1
check "the re-exec ran the harness to its end, onto the new code" "new" \
  "$(awk '$1 == "finished" { print $3 }' "$REEXEC_EVENTS")"
# x1 ends first, and the sync that brings the new code waits for its landing while its slot is
# refilled (x4, by the old code), so three are in flight at the exec.
# The landing is a process of its own, so its first line may be written before the refill's or after.
check "the sync waits for the landing under way, and the old code refills its slot meanwhile" \
  "start pooltest-$$-x4 old;landing pooltest-$$-x1,ok pooltest-$$-x1 old,sync 3" \
  "$(awk '$1 == "start" && $2 ~ /-x4$/ { refill = $0; next } $1 == "landing" { on = 1 }
    on { landed = landed (landed == "" ? "" : ",") $1 " " $2 ($3 == "" ? "" : " " $3) }
    $1 == "sync" { print refill ";" landed; exit }' "$REEXEC_EVENTS")"
check "it adopted the three runs in flight" "3" \
  "$(awk '$1 == "adopted" { print NF - 2 }' "$REEXEC_EVENTS")"
check "and what the launch knew, with its read under way" "kept known read" "$(grep '^kept' "$REEXEC_EVENTS")"
check "and the cloud's pick under way, with what is home's" "picking batch-p x9" "$(grep '^picking' "$REEXEC_EVENTS")"
check "each id started once and committed once, none failed" "6 6 0" \
  "$(awk '$1 == "start" { s[$2]++ } $1 == "ok" { o[$2]++ } $1 == "fail" { f++ }
         END { n = 0; for (i in s) if (s[i] == 1) n++; m = 0; for (i in o) if (o[i] == 1) m++; print n, m, f + 0 }' "$REEXEC_EVENTS")"
check "the adopted runs, started by the old code, are committed by the new" \
  "pooltest-$$-x2 pooltest-$$-x3 pooltest-$$-x4" \
  "$(awk '$1 == "start" && $3 == "old" { old[$2] = 1 } $1 == "ok" && $3 == "new" && old[$2] { print $2 }' "$REEXEC_EVENTS" | sort | tr '\n' ' ' | sed 's/ $//')"
check "one process throughout: the exec keeps the pid" 1 \
  "$(awk '$1 == "ok" || $1 == "adopted" || $1 == "finished" { print $1 == "ok" ? $4 : $2 }' "$REEXEC_EVENTS" | sort -u | wc -l | tr -d ' ')"
check "the state file is gone after the load" "" "$(ls "$tree"/runlog.state 2>/dev/null)"
if grep -q '^ALERT' "$REEXEC_EVENTS"; then
  echo "FAIL re-exec: $(grep '^ALERT' "$REEXEC_EVENTS")"; fails=$((fails + 1))
fi
[ "$fails" -gt 0 ] && { echo "--- re-exec events"; cat "$REEXEC_EVENTS"; echo "--- re-exec output"; cat "$tree/reexec-out"; }

# A burn started from a bridge session must not hand the bridge's claude
# variables to its runs: entrypoint sdk-py makes the usage tally skip their
# spend as bridge turns. tools/claude_path.sh drops them, and every script that
# runs claude -p sources it.
check "a run started with the bridge's env carries none of its claude variables" "" \
  "$(CLAUDE_CODE_ENTRYPOINT=sdk-py CLAUDECODE=1 CLAUDE_CODE_SESSION_ID=bridge CLAUDE_CONFIG_DIR=/keep \
     bash -c '. "$1/tools/claude_path.sh"; env' _ "$REPO" | grep -E '^(CLAUDECODE|CLAUDE_CODE_ENTRYPOINT|CLAUDE_CODE_SESSION_ID)=')"
check "CLAUDE_CONFIG_DIR, where the login lives, is kept" "CLAUDE_CONFIG_DIR=/keep" \
  "$(CLAUDE_CONFIG_DIR=/keep bash -c '. "$1/tools/claude_path.sh"; env' _ "$REPO" | grep '^CLAUDE_CONFIG_DIR=')"
check "every script that runs claude -p sources tools/claude_path.sh" "" \
  "$(cd "$REPO" && for f in $(grep -l 'claude -p' tools/*.sh | grep -v -e '/test_' -e '/puzzle_worker.sh$'); do
       grep -q 'claude_path.sh' "$f" || echo "$f"; done)"

# The landing is the highest reading for one deadline; the new week's 0% never replaces it.
RESET_AT=500; rm -f "$LANDING_FILE"
METER_PCT=95 weekly_read >/dev/null; METER_PCT=0 weekly_read >/dev/null
check "a lower reading for the same deadline does not replace the landing" "95 500" "$(cat "$LANDING_FILE")"
METER_PCT=97 weekly_read >/dev/null
check "a higher reading for the same deadline does" "97 500" "$(cat "$LANDING_FILE")"
RESET_AT=900; METER_PCT=3 weekly_read >/dev/null
check "a new deadline replaces the landing" "3 900" "$(cat "$LANDING_FILE")"
RESET_AT=0

# A start just after the turnover, the meter still reading as the old window's (12-09 05:04).
block="$(sed -n '/^roll_reset() {/,/^}/p' "$SCRIPT")"
[ -n "$block" ] || { echo "FAIL tools/prereset_backfill.sh no longer defines roll_reset()"; exit 1; }
eval "$block"
week=$(( 7 * 86400 ))
resets_in=-0.1; roll_reset 1000000
check "a reset already past is a fresh week" "$(( 1000000 - 360 + week )) 167.9 1" "$RESET_AT $resets_in $OLD_WINDOW"
resets_in=8.4; roll_reset 1000000
check "a reset ahead is the deadline as read" "$(( 1000000 + 30240 )) 8.4 0" "$RESET_AT $resets_in $OLD_WINDOW"
check "the spent-week exit reads no meter of the old window's" 1 \
  "$(grep -c '^\[ "$OLD_WINDOW" = 1 \] || weekly_now=$(weekly_read)$' "$SCRIPT")"
RESET_AT=0
fi  # part

if [ "$fails" -gt 0 ]; then
  echo "--- events"; cat "$EVENTS"; echo "--- output"; printf '%s\n' "$out"
  echo "$fails failed"; exit 1
fi
echo "all pool checks pass"
