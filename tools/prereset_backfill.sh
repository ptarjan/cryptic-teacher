#!/bin/bash
# Spend the weekly usage window on backfills: the week to EXHAUSTED before its reset.
#
# Why this exists, separately from daily_update.sh: unspent quota does not roll
# over. daily_update.sh deliberately refuses to annotate above
# ANNOTATE_MAX_WEEKLY_PCT because a crossword backlog is never worth being
# rate-limited for real work; this job is the other half and runs with NO usage
# gate. It keeps as many runs in flight as spends the paced meter evenly to EXHAUSTED a margin before
# its reset (tools/prereset_plan.py --width): the weekly one. That holds from
# the moment it starts until the week resets: a rolling pool, where a finished
# run's slot is refilled at once.
#
# The only stops are the meters and the reset itself:
#   - the weekly meter at EXHAUSTED: the run stops (the owner resets it);
#   - the weekly reset: the run stops five minutes short of it rather than spend
#     the next week's quota, and the next hourly fire starts the new week.
#
# What it backfills, in priority order (the planner, tools/prereset_plan.py,
# sets the queue; explicit hand requests in tools/data/burn_requests.json come
# first, then the recent tier below, then the rest as listed):
#   0. Recent tier, owner 10-20: "puzzles newer than a year should go first".
#      Queued puzzles dated within 365 days of today: never-annotated ones
#      first, newest date first, then that tier's redo/backlog work, newest
#      first. Everything older keeps the order below behind it.
#   1. Un-annotated puzzles, NEWEST FIRST BY DATE, across every series at once.
#      A solver arriving today is looking at this week's puzzles, so this week's
#      puzzles are the ones worth spending on, whoever printed them.
#   2. Every field in tools/annotation_backlog.json, each named by its key
#      path — explanation.definitionFit, the one-sentence "why does the answer
#      mean the definition"; indicators.note, "why is THAT word the
#      indicator"; indicators.for, which of the clue's types each indicator
#      signals; features; explanation.surface. New puzzles are
#      required to carry these; the file is the list of puzzles annotated
#      before each rule existed, and draining one tightens the rule on it
#      forever. The fields are read from the file, so this job needs no edit
#      when the next rule lands.
#
# A failed run is read off the meters, never off the CLI's words: past
# EXHAUSTED weekly the job stops, and below it the run failed for reasons of
# its own, so that puzzle is dropped and the queue carries on. See after_wave.
#
# Install: household-plugins/cryptic-prereset/plugin.toml, every five minutes,
# and that is the only schedule this job has; a fire that finds a run going is
# a no-op (the tree lease in nightly_worktree.sh), and a fire that finds none
# is the restart of a burn that died, so a death costs five minutes. On a Mac it would have to be launchctl instead,
# never as well — see daily_update.sh's header.

set -uo pipefail
# A closed pipe must never end the burn. Its output goes through a tee into
# tools/burn_log.py; on 11-08 04:30 a deploy took that pipeline down first and
# the burn's next echo died of SIGPIPE ("plugin cryptic-prereset: exited -13"),
# skipping the EXIT trap. Trapped, a broken write is an error message instead,
# and log_pipe_check reopens the pipeline. A trapped signal is reset to the
# default in every program this shell starts, so their pipes behave as before.
LOG_PIPE_LOST=0
trap 'LOG_PIPE_LOST=1' PIPE
# Two logs in the main checkout. .prereset.debug.log gets everything the burn and its fires
# print (the planner reads its meter lines); .prereset.log is the human one, written from
# the same stream by tools/burn_log.py: a line per puzzle and a status line. A fire's own
# lines (watchdog, "holds its tree") are debug too, so they go there from the first byte.
exec 3>&1   # the fire's own stdout, for the one line a fire says to the human log
HUMAN_LOG="" DEBUG_LOG=""
if [ "${DRY_RUN:-0}" != 1 ]; then
  _main="${CT_MAIN_CHECKOUT:-$(cd "$(dirname "$0")/.." && pwd)}"
  HUMAN_LOG="$_main/.prereset.log" DEBUG_LOG="$_main/.prereset.debug.log"
  # First start of the split: the old combined log is the debug log's first chapter
  # (a burn that re-execs onto this code keeps writing to that same file, renamed).
  [ -e "$DEBUG_LOG" ] || { [ ! -s "$HUMAN_LOG" ] || mv "$HUMAN_LOG" "$DEBUG_LOG"; }
  if [ -z "${CT_PRERESET_STATE:-}" ]; then
    # Rotation: one generation kept.
    [ "$(stat -c %s "$DEBUG_LOG" 2>/dev/null || echo 0)" -lt 20000000 ] || mv -f "$DEBUG_LOG" "$DEBUG_LOG.1"
    exec >>"$DEBUG_LOG" 2>&1
  fi
fi
# The whole burn yields to the bridge: its checks and syncs as well as its runs.
# A setsid'd job is its own autogroup, which the CPU is shared between by the
# group's nice: renice alone only ranks it inside the group, so lower both.
/app/tools/deprioritize.sh -q 19 $$ 2>/dev/null || renice -n 19 $$ >/dev/null
# The pool reaps whichever run finishes first with `wait -n -p`, which is bash 5.1.
if (( BASH_VERSINFO[0] * 100 + BASH_VERSINFO[1] < 501 )); then
  echo "ERROR: tools/prereset_backfill.sh needs bash 5.1+ for wait -n -p; this is $BASH_VERSION"
  exit 1
fi
# Paused while the batch hold exists (tools/batch_hold.py: a corpus-wide
# rewrite such as a schema migration, or the machine's owner asking for the
# batch work to stop for a window; the nightly's heavy units honour the same
# file): a fire exits here, before its worktree salvages and pushes anything,
# and a running burn treats it as its deadline (past_deadline): no new run
# starts, the ones in flight finish and land, and it exits.
#     touch ~/.cryptic-teacher/prereset.pause     # hold
#     rm ~/.cryptic-teacher/prereset.pause        # release (the next :05 fire starts the burn)
PRERESET_PAUSE="$(python3 "$(dirname "$0")/batch_hold.py" path)" || exit 1
if [ -z "${CT_PRERESET_STATE:-}" ] && [ -e "$PRERESET_PAUSE" ]; then
  echo "pre-reset backfill paused ($PRERESET_PAUSE exists, since $(date -r "$PRERESET_PAUSE" '+%F %H:%M')) — not starting"
  # Said once per pause in the human log too (fd 3 is the fire's own stdout), not every fire.
  if [ ! -e "$PRERESET_PAUSE.said" ] || [ "$PRERESET_PAUSE" -nt "$PRERESET_PAUSE.said" ]; then
    echo "$(TZ=America/Edmonton date +%H:%M) ── paused by hand: pre-reset backfill is not starting while $PRERESET_PAUSE exists" >&3
    : >"$PRERESET_PAUSE.said"
  fi
  exit 0
fi
# The usage hold (tools/batch_hold.py usage "<date time>"): the same, until the
# epoch second in the file, whatever the week's usage reads or however it was reset.
USAGE_HOLD="$(dirname "$PRERESET_PAUSE")/usage.hold"
usage_held() {
  local until
  [ -s "$USAGE_HOLD" ] && read -r until <"$USAGE_HOLD" && [ "$(date +%s)" -lt "$until" ]
}
if [ -z "${CT_PRERESET_STATE:-}" ] && usage_held; then
  held_line="held to save usage until $(TZ=America/Edmonton date -d "@$(cat "$USAGE_HOLD")" '+%F %H:%M') ($USAGE_HOLD)"
  echo "pre-reset backfill $held_line — not starting"
  if [ ! -e "$USAGE_HOLD.said" ] || [ "$USAGE_HOLD" -nt "$USAGE_HOLD.said" ]; then
    echo "$(TZ=America/Edmonton date +%H:%M) ── $held_line: pre-reset backfill is not starting" >&3
    : >"$USAGE_HOLD.said"
  fi
  exit 0
fi
# Every fire looks first at a burn that is alive but stuck, or dead with orphans
# still holding its tree lease (tools/prereset_watch.sh), ahead of the lease
# below, which would only say "holds its tree" and leave either one. It logs
# and alerts, and frees the lease of a dead burn so this fire restarts it.
[ -z "${CT_PRERESET_STATE:-}" ] && [ "${DRY_RUN:-0}" != 1 ] && [ -z "${CT_NO_PRERESET_WATCH:-}" ] &&
  "$(dirname "$0")/low_cpu.sh" bash "$(dirname "$0")/prereset_watch.sh"
# A checkout of its own, so days of unmetered annotation cannot collide with
# the nightly's units or with somebody editing the repo. See tools/nightly_worktree.sh.
# A commit a dropped run could not push yet is pushed by the next start.
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_SALVAGE_PATHS=""
# It rebuilds the generated files itself (--reindex below, before anything
# reads them), so the worktree does not build them first.
# shellcheck disable=SC2034
CT_GENERATED=none
. "$(dirname "$0")/nightly_worktree.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
# Set when this process is the burn re-execing itself onto new shell code
# (reexec_self): the file holding the pool's state, beside the run log.
REEXEC_STATE="${CT_PRERESET_STATE:-}"
unset CT_PRERESET_STATE
. "$REPO/tools/claude_path.sh"
# Without this the CLI reads the legacy un-suffixed keychain entry, which a
# file-based /login leaves empty, and every run dies on "Failed to
# authenticate: OAuth session expired and could not be refreshed". See the longer
# note in daily_update.sh.
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
# The runs' grid searches (tools/reconstruct_grid.py) go to the desktop, not this
# host's cores (tools/ocr_remote.py; OCR_REMOTE= keeps them here).
export OCR_REMOTE="${OCR_REMOTE-$(python3 "$(dirname "$0")/desktop_hosts.py" remote)}"

# claude-auth.sh is deliberately not sourced: the CLI finds its own stored
# login under CLAUDE_CONFIG_DIR, and that file's env token would override the
# stored one with a credential that cannot refresh.
. "$REPO/tools/alert.sh"

# session_id / session_exists — the resume mechanism run_claude below is built on.
. "$REPO/tools/claude_session.sh"
# worker_annotate / worker_apply / worker_finish — one puzzle's model work and
# what is done with it, the same code the nightly (tools/daily_update.sh)
# runs; this script only picks and paces the ids.
. "$REPO/tools/puzzle_worker.sh"
# cloud_tick / cloud_leased — puzzles of the queue lent to cloud sessions, off until its setting says otherwise.
. "$REPO/tools/cloud_lane.sh"
# Each run's sid file and fill, kept where a restart and the tree's reset leave
# them (worker_runs), so a run the restart stopped resumes.
RUNS="$(worker_runs prereset_backfill)" || exit 1
rm -f "$RUNS/.width_said"  # a new process says its width once

# This run's own output, so the exit trap can report any failure line nobody
# wrote an alert for. See alert_run_failures in alert.sh.
# Spelled out rather than `mktemp -t cryptic-prereset`: -t takes a bare prefix on macOS
# but a template that must contain X's on GNU, so the one spelling cannot mean
# the same thing on both. Every mktemp below is written this way.
# A re-exec keeps the log and the tee its output already goes to.
# The human-log filter (tools/burn_log.py) reads the same stream; the old one ends with its pipe.
# tee -p (GNU) keeps writing the files when the filter's pipe closes, rather than
# dying of it and taking the burn's stdout with it; the filter is restarted when
# it crashes, and ends only on a clean EOF. TEE_PID is what log_pipe_check watches.
TEE_P=""
tee -p </dev/null >/dev/null 2>&1 && TEE_P="-p"
TEE_PID=""
# The filter loop below respawns burn_log.py whenever it dies, so a re-exec that
# only starts a new loop leaves the old one alive beside it: two filters, each
# reading git. The loop records its pid in "$RUN_LOG.filter.pid"; the next
# tee_split (a re-exec, or a reopened pipe) stops that loop first, then its
# child. The old tee is not touched, so nothing the burn writes meets a SIGPIPE
# (tee -p carries on writing the files with its filter gone).
stop_old_filter() {
  local f="$RUN_LOG.filter.pid" old kid
  [ -s "$f" ] || return 0
  old=$(cat "$f" 2>/dev/null)
  rm -f "$f"
  case $old in ''|*[!0-9]*) return 0 ;; esac
  [ "$old" != "$$" ] && [ "$old" != "${BASHPID:-}" ] || return 0
  kill -0 "$old" 2>/dev/null || return 0
  kid=$(ps -o pid= --ppid "$old" 2>/dev/null)
  kill "$old" 2>/dev/null
  # shellcheck disable=SC2086  # pids, one word each
  [ -z "$kid" ] || kill $kid 2>/dev/null
  return 0
}
tee_split() {
  if [ -n "$DEBUG_LOG" ]; then
    export BURN_SPLIT=1
    stop_old_filter
    export FILTER_PIDFILE="$RUN_LOG.filter.pid"
    exec > >(tee $TEE_P -a "$RUN_LOG" "$DEBUG_LOG" >(
      echo "$BASHPID" >"$FILTER_PIDFILE"
      while :; do
        python3 "$REPO/tools/burn_log.py" "$HUMAN_LOG" "$REPO" && break
        rc=$?
        echo "$(date '+%F %H:%M') burn_log.py exited $rc; restarting it" >>"$DEBUG_LOG"; sleep 5
      done) >/dev/null) 2>&1
  else
    exec > >(tee $TEE_P -a "$RUN_LOG") 2>&1
  fi
  TEE_PID=$!
  # Every tee stays up after a re-exec or reopen (runs in flight still write to
  # its pipe), so each is recorded, and the EXIT trap ends them all.
  echo "$TEE_PID" >>"$RUN_LOG.tee.pids"
  LOG_PIPE_LOST=0
}
# EXIT: end the logging children: every tee (the pipes made by process
# substitution), the filter loop and its burn_log.py. Nothing may outlive the burn.
stop_log_children() {
  local f="$RUN_LOG.tee.pids" p
  stop_old_filter
  if [ -s "$f" ]; then
    while read -r p; do
      case $p in ''|*[!0-9]*) continue ;; esac
      [ "$p" != "$$" ] || continue
      kill "$p" 2>/dev/null
    done <"$f"
  fi
  rm -f "$f"
  return 0
}
# Reopens the log pipeline when a write hit a closed pipe or its tee is gone
# (killed, or crashed): the burn and its runs carry on, and only the lines in
# between are lost. Called at every turn of the pool's loop.
log_pipe_check() {
  local st
  st=$(ps -o stat= -p "${TEE_PID:-0}" 2>/dev/null)
  [ "$LOG_PIPE_LOST" = 0 ] && [ -n "$st" ] && [[ $st != Z* ]] && return 0
  tee_split
  echo "=== $(date '+%F %H:%M') the log pipe was closed under the burn (tee ${st:-gone}); reopened it, the burn carries on ==="
}
if [ -n "$REEXEC_STATE" ]; then
  RUN_LOG="${REEXEC_STATE%.state}"
  # Every re-exec starts the filter afresh, so a new tools/burn_log.py takes effect at once.
  tee_split
else
  RUN_LOG="$(mktemp "${TMPDIR:-/tmp}/cryptic-prereset.XXXXXX")"
  tee_split
fi
# The puzzles this run's commits settled, one id a line (puzzle_worker.sh
# worker_settle): what the closing --tighten records. It lives beside the log so
# a re-exec keeps it.
export WORKER_COMMITTED_IDS="$RUN_LOG.committed"

# Kept in step with daily_update.sh — Opus, benchmarked against Fable on 30078
# (docs/APP.md). Matching quality at a third the cost matters more here than
# anywhere: a cheaper annotator is straightforwardly more puzzles per reset.
ANNOTATE_MODEL="${ANNOTATE_MODEL:-opus}"
MODEL="$ANNOTATE_MODEL"
ANNOTATE_EFFORT="${ANNOTATE_EFFORT:-medium}"  # see daily_update.sh
# Niced, with everything it runs: the pool shares this machine with the bridge.
WORKER_MODEL="$MODEL" WORKER_EFFORT="$ANNOTATE_EFFORT" WORKER_WRAP="nice -n 19"
# While the rush is armed (tools/prereset_plan.py auto_rush: two or more manual resets
# free, so the week's quota is to be spent flat out), each run is RUSH_MODEL's, Fable.
# Rushing, memory is what binds (250 MB a run whatever the model), and an Opus run moves the
# meter only ~0.3 pts per run-hour, so on 11-17 the burn sat at width 1 with ~15 points of the
# week headed for expiry. Fable took the same wall time as Opus on the 30078 benchmark at
# ~3x the cost (docs/APP.md), so it spends ~3x the quota per MB, and it is the annotator
# Opus is graded against. Paced (no rush), each point is scarce, so runs stay ANNOTATE_MODEL.
# Empty RUSH_MODEL turns this off. The choice is made at each launch and kept in
# $RUNS/<id>.model for the fill's provenance (solve_applied).
# 11-18: Paul, "And you can go back to opus". Opus/high was the best A/B arm ($0.45 a
# puzzle, 100% pass), so RUSH_MODEL is opus and RUSH_AB defaults to 0 (no Fable arms):
# every run is Opus. The Fable text above is why it was once the default.
# Later 11-18, Paul: "Why opus high effort and not medium?" No rush run at opus/medium had
# been logged, so RUSH_AB defaults to 1 again with tools/ab_arm.py ARMS opus/medium vs
# opus/high; tools/ab_report.py compares them.
RUSH_MODEL="${RUSH_MODEL-opus}"
# Rushing, a run at higher effort spends more of the expiring week for the same
# 250 MB of memory, and thinks harder over the parse.
RUSH_EFFORT="${RUSH_EFFORT-high}"
burn_model() {
  local until
  until=$(cat "${CT_MAIN_CHECKOUT:-$REPO}/.prereset.rush" 2>/dev/null)
  case "$until" in ''|*[!0-9]*) echo "$MODEL"; return ;; esac
  if [ -n "$RUSH_MODEL" ] && [ "$until" -gt "$(date +%s)" ]; then
    echo "$RUSH_MODEL"
  else
    echo "$MODEL"
  fi
}
WORKER_JOB="pre-reset backfill"
# Runs to keep in flight, asked at every pool checkpoint with the width now:
# what spends the paced meter (weekly) to EXHAUSTED by its reset,
# capped by free memory and CPU (tools/prereset_plan.py, which logs its inputs). If it prints no
# width the current one stands. At 0 (the bridge alone will spend what the
# week has left, or the machine has no room) nothing new starts, and once the
# runs in flight are done the pool naps a checkpoint interval and asks again.
# POOL_SPAN_RUNS is the runs in flight on average over the interval just ended
# (after_wave's "at width"): the planner divides the burn's CPU over that span
# by it, since by the time the re-plan is done most of those runs have exited
# and the few still alive would each look like the whole burn's CPU.
# Prints that width, and after it the runs the quota allows wherever they are, when the planner knows (set_width).
wave_width() {
  local w pace err said="${RUNS:-/tmp}/.width_said" key wline
  err=$(mktemp)
  weekly_read >/dev/null   # the pacing loop lives on this call: keep the landing current
  w=$(CT_SPAN_RUNS="${POOL_SPAN_RUNS:-}" python3 tools/prereset_plan.py --may-pause --width ${wide:-} 2>"$err")
  # One line when the width or its caps change, not at every checkpoint.
  # The width line is the planner's LAST stderr line: a throttled meter read (HTTP 429) puts
  # "note:" lines before it, and reading only the first line dropped it from the log for as
  # long as the reads were throttled (12-04 20:20: the status stayed at "waiting: nothing may
  # start right now · usage pace" while 40 bags ran).
  wline=$(grep -m1 '^width ' "$err")
  key=${wline%% · *}
  # Printed when the width changes (its caps move with the load every minute). stderr: this
  # function's stdout IS the width.
  # The width, and the rush decision (prereset_plan.rush_choice: rushing, or pacing
  # to the natural reset, with the manual resets left), which can change alone.
  local said_key
  said_key="${key%% (*}$(grep -o 'reset plan [^,)]*' <<<"$key")"
  if [ -n "$key" ] && [ "$said_key" != "$(cat "$said" 2>/dev/null)" ]; then
    printf '%s\n' "$said_key" >"$said"
    printf '%s · %s in flight · %s committed last hour\n' "$key" "${#POOL_RUNS[@]}" \
      "$(git log --since='1 hour ago' --format=%s 2>/dev/null | grep -c '^Annotate')" >&2
    sed -n 's/^[^·]*· /  why: /p' <<<"$wline" >&2
  fi
  grep -v '^width ' "$err" >&2
  rm -f "$err"
  read -r w pace <<<"$w"
  case "$w" in
    ''|*[!0-9]*) echo "width: the planner gave no width; keeping ${wide:-14}" >&2; echo "${wide:-14}" ;;
    *) echo "$w${pace:+ $pace}" ;;
  esac
}
# The widths now: `wide`, the runs to keep here, and WIDE_PACE, those the quota allows wherever they are. This
# machine's own limits (its hours, its disk, its memory) are in the first alone, so the cloud lane goes by the
# second (cloud_open) and stops only for what the quota says. One the planner cannot tell stands as it was.
WIDE_PACE=""
set_width() {
  local pace
  read -r wide pace <<<"$(wave_width)"
  [ -z "$pace" ] || WIDE_PACE=$pace
}
# Above this the weekly window really is gone and a failing run means it. The
# meter sits at 99 when the week is spent, which is also what the reset ping
# fires on, so the burn spends right up to it.
#
# The CLI's own words do not distinguish them. With pay-as-you-go set to $0 it
# says "You've hit your monthly spend limit" for BOTH — there is no dollar cap
# involved, only a plan limit with no paid overflow to fall through to. So which
# limit was hit is read off the seven-day number here, never off the message.
export EXHAUSTED="${EXHAUSTED:-99}"
# DRY_RUN=1 walks the whole job — queue order, the pool, deadline —
# without calling claude, touching git or rebuilding anything. This job spends
# ungated inference in parallel and cannot be rehearsed any other way.
DRY_RUN="${DRY_RUN:-0}"

if [ -n "$REEXEC_STATE" ]; then
  echo "=== pre-reset backfill re-execed onto $(git rev-parse --short HEAD) $(date '+%Y-%m-%d %H:%M') ==="
else
  echo "=== cryptic-teacher pre-reset backfill $(date '+%Y-%m-%d %H:%M') ==="
fi

# RESET_AT from $resets_in at epoch $1. For some minutes after the turnover the meter can still
# read as the old window's (12-09 05:04: 77%, "resets in -0.1h"), which put the deadline in the past
# and stopped the burn once its startup was done. A reset already past is a fresh week, as
# prereset_plan.paced_need takes it: the next one is a week on, and OLD_WINDOW=1 says the percent
# read with it is the old window's, so it neither ends the start as spent nor is the new landing.
OLD_WINDOW=0
roll_reset() {
  OLD_WINDOW=0
  RESET_AT=$(awk -v n="$1" -v h="$resets_in" 'BEGIN{printf "%d", n + h * 3600}')
  [ "$RESET_AT" -le "$1" ] || return 0
  OLD_WINDOW=1
  RESET_AT=$(( RESET_AT + 7 * 86400 ))
  resets_in=$(awk -v h="$resets_in" 'BEGIN{printf "%.1f", h + 168}')
}

# One at a time. This runs for days, so an hourly fire and a hand run overlap
# easily — and two copies would double the width and race each other's commits
# in the one git index. mkdir is the atomic part.
LOCK="$REPO/.prereset.lock"
# The holder writes its pid inside it, because the directory alone cannot say
# whether it belongs to a live run or to one the machine killed: the EXIT trap
# that removes it does not get to run when the container goes down. So a lock
# whose pid names no live backfill, or that carries no pid at all, is taken
# over rather than deferred to. The
# pid is matched against the command line and not merely tested for existence,
# because pids are reused and a restart hands them out again from the bottom.
lock_is_dead() {
  local pid
  pid=$(cat "$LOCK/pid" 2>/dev/null) || return 0
  [ -n "$pid" ] || return 0
  ps -o command= -p "$pid" 2>/dev/null | grep prereset_backfill >/dev/null || return 0
  return 1
}
# A re-exec is the same process, so the lock it took is its own already.
if [ -n "$REEXEC_STATE" ]; then
  [ "$(cat "$LOCK/pid" 2>/dev/null)" = "$$" ] || {
    alert "the pre-reset backfill re-execed onto new code and found its lock no longer names it (pid $$) — stopping; the runs it had in flight resume at the next start."
    exit 1
  }
elif ! mkdir "$LOCK" 2>/dev/null; then
  if lock_is_dead; then
    # A lock older than the container is the expected leftover of a restart
    # and needs nobody; one taken since means a run died here, which does.
    if [ ! -e /proc/1 ] || [ "$LOCK" -nt /proc/1 ]; then
      alert "a pre-reset backfill lock from $(date -r "$LOCK" '+%H:%M') has no live process behind it — the run that took it was killed rather than stopped, with no container restart since. Taking the lock over."
    else
      echo "taking over a lock from $(date -r "$LOCK" '+%H:%M'), left by the container restart"
    fi
    rm -f "$LOCK/pid"
    rmdir "$LOCK" 2>/dev/null
  fi
  if ! mkdir "$LOCK" 2>/dev/null; then
    echo "another pre-reset backfill is running (started $(date -r "$LOCK" '+%H:%M')) — leaving it alone"
    exit 0
  fi
fi
echo "$$" > "$LOCK/pid"
# bash skips the EXIT trap when a signal kills it, which strands the lock; so a
# signal is turned into an ordinary exit and the trap below runs for it too.
# USR1 is the hot reload (tools/hot_reload.py), not a stop: see reload_burn. HUP
# asks the same, but a burn started under track-job/deprioritize has SIGHUP
# ignored (SigIgn 0x7), and a non-interactive bash cannot trap a signal that was
# ignored when it started, so HUP did nothing there (10-23): USR1 is never ignored.
RELOAD_ASKED=0
WATCH_PID=""
trap 'RELOAD_ASKED=1' USR1 HUP
trap 'exit 130' INT
trap 'exit 143' TERM
trap '[ -z "$WATCH_PID" ] || kill "$WATCH_PID" 2>/dev/null; rm -f "$LOCK/pid"; rmdir "$LOCK" 2>/dev/null; sleep 1; alert_run_failures "$RUN_LOG"; stop_log_children; rm -f "$RUN_LOG" "$RUN_LOG.committed"' EXIT
# A resume note is written for a retry in the same process, about the tree as it
# was then. A run this start finds still recorded in $RUNS was stopped by the
# restart, and its note is written afresh at its launch (worker_put_back), about
# the tree as it is now.
#
# Everything from here to the pool is the start's alone: a re-exec carries the
# deadline and the meters' reads in its state, and keeps its resume notes.
if [ -z "$REEXEC_STATE" ]; then
rm -f /tmp/ct-prereset-*.resume


# The run is bounded by the weekly reset, which is a timestamp the usage API
# hands over on request — never a time of day guessed at. Exit 3 (a reset rolled
# forward from the last one seen, because the API has not re-stamped it yet) is
# still the right bound: the week is a fixed length.
resets_in=$(python3 tools/weekly_usage.py --resets-in)
if [ -z "$resets_in" ]; then
  alert "pre-reset backfill can't read when the weekly window resets, so it can't bound the run. Skipped — see .prereset.debug.log. Nothing is being backfilled until this reads again."
  exit 1
fi
roll_reset "$(date +%s)"
fi

# What the week actually landed at, said once, after it is too late to change —
# because otherwise nobody ever finds out. A run that dies or stalls ends the
# same way as one that spent everything: a meter that reads 0% and no
# evidence it ever read anything else. LANDING_OK is the point below which the
# leftovers were worth having.
LANDING_FILE=".prereset_landing"
LANDING_OK="${LANDING_OK:-90}"
# New puzzles or answers on origin/master since the backlog was last read: commits that touch puzzles/
# (or the cold-release rules, tools/solutions_wanted.py and tools/data/cold_hold.tsv: they free puzzles to solve)
# other than the hinting's own. work_read marks where the reading stood ($RUNS/.work_seen: the sha; its
# mtime is when), so it outlives a re-exec and the burn's end. 12-10 09:41-09:52: 200 puzzles filed at
# 09:44 waited while the burn, with every slot free, sat in the blog re-check; and a burn that had
# ended rested 30 minutes whatever arrived.
WORK_SEEN="$RUNS/.work_seen"
WORK_POLL_SECS=120       # how often origin is asked
WORK_MIN_SECS=600        # the backlog (40 s of planning) is not read again within this long
WORK_CHECK_US=0
work_read() { [ "$DRY_RUN" = 1 ] || git rev-parse origin/master >"$WORK_SEEN" 2>/dev/null || true; }
new_work() {
  local since
  since=$(cat "$WORK_SEEN" 2>/dev/null) && [ -n "$since" ] || return 1
  git fetch -q origin master 2>/dev/null || return 1
  [ -n "$(git log -n 500 --format=%s "$since..origin/master" -- puzzles tools/solutions_wanted.py tools/data/cold_hold.tsv 2>/dev/null |
    grep -vE '^(Annotate|Backfill|Re-check against) ')" ]
}
pool_new_work_due() {
  local now=${EPOCHREALTIME/[.,]/}
  [ "$DRY_RUN" != 1 ] && [ -s "$WORK_SEEN" ] || return 1
  [ $(( now - WORK_CHECK_US )) -ge $(( WORK_POLL_SECS * 1000000 )) ] || return 1
  WORK_CHECK_US=$now
  [ $(( now / 1000000 - $(stat -c %Y "$WORK_SEEN" 2>/dev/null || echo 0) )) -ge "$WORK_MIN_SECS" ] || return 1
  past_deadline && return 1
  new_work
}
# The one place the weekly meter is read: prints the percent and records it as
# the landing, so the file holds the last reading taken before the reset by
# whatever path took it (a pool checkpoint, the pacing loop, the deadline exit),
# not only the one at the end of a wave. Fails, writing nothing, on an unread meter.
weekly_read() {
  local w
  w=$(python3 tools/weekly_usage.py 2>/dev/null) || return 1
  [ -n "$w" ] || return 1
  # Within one window the meter only rises, so the landing is the highest
  # reading for this RESET_AT. A lower one is never recorded; that covers the
  # last 2 min before the reset and after it, when the new week's 0% can leak in.
  local old_w="" old_d=""
  { read -r old_w old_d < "$LANDING_FILE"; } 2>/dev/null || true
  if [ "$old_d" != "$RESET_AT" ] || awk -v w="$w" -v o="${old_w:-0}" 'BEGIN{exit !(w >= o)}'; then
    echo "$w $RESET_AT" > "$LANDING_FILE"
  fi
  echo "$w"
}
if [ -z "$REEXEC_STATE" ] && [ -f "$LANDING_FILE" ]; then
  read -r landed deadline < "$LANDING_FILE"
  if [ "$(date +%s)" -ge "${deadline:-0}" ]; then
    rm -f "$LANDING_FILE"
    echo "the weekly window turned over with the meter at ${landed}%"
    awk -v l="${landed:-100}" -v ok="$LANDING_OK" 'BEGIN{exit !(l < ok)}' &&
      alert "the weekly window turned over with the meter at ${landed}% — $(awk -v l="$landed" 'BEGIN{printf "%d", 100 - l}')% of the week expired unspent. The backfill stopped or stalled before the reset; .prereset.log has the meters at every pool checkpoint."
  fi
fi

# A spent week has nothing to buy, and everything below — the archive fetch,
# the republish, the smoke test — is not worth running hourly for nothing.
if [ -z "$REEXEC_STATE" ]; then
weekly_now=""
[ "$OLD_WINDOW" = 1 ] || weekly_now=$(weekly_read)
# Not a death: this fire ends, and the plugin's next one, five minutes on, asks
# the meter again, so the burn starts by itself the minute the week (or a manual
# reset) gives it room. A fire is the waiting here, and it survives what a
# sleeping process would not: a deploy, a restart, an OOM kill. It is said in the
# human log (fd 3, the plugin's log) on the first spent fire and then hourly, so
# the log shows the burn waiting rather than dead (11-08: 14 silent hours read as
# "the burn died").
SPENT_SAID="$RUNS/.spent_said"
if [ -n "$weekly_now" ] && awk -v n="$weekly_now" -v e="$EXHAUSTED" 'BEGIN{exit !(n >= e)}'; then
  echo "weekly window is spent (${weekly_now}%) — nothing to do until it resets in ${resets_in}h"
  if [ "$DRY_RUN" != 1 ] && [ $(( $(date +%s) - $(cat "$SPENT_SAID" 2>/dev/null || echo 0) )) -ge 3600 ]; then
    printf '%s ── paused: weekly %s%% used, resets in %.0fh · checking again every 5 minutes, starts by itself when there is room\n' \
      "$(TZ=America/Edmonton date +%H:%M)" "$weekly_now" "$resets_in" >&3
    date +%s >"$SPENT_SAID"
  fi
  exit 0
fi
rm -f "$SPENT_SAID"
# A burn whose round launched nothing (the queue held nothing to buy: cold solves are held, so the
# queue can be a handful of puzzles) ended "done" and left this stamp; the plugin's fires then rest
# for IDLE_REST_SECS instead of redoing the whole start (index, archive extend, backlog, republish)
# every five minutes for nothing, unless puzzles or answers have landed since (new_work): then it
# starts at once. Said once an hour in the human log, like a spent week.
IDLE_UNTIL="$RUNS/.idle_until" IDLE_SAID="$RUNS/.idle_said" IDLE_REST_SECS="${IDLE_REST_SECS:-1800}"
if [ -z "$REEXEC_STATE" ] && [ "$DRY_RUN" != 1 ] && [ "$(date +%s)" -lt "$(cat "$IDLE_UNTIL" 2>/dev/null || echo 0)" ] && ! new_work; then
  echo "the last round launched nothing (an empty queue): resting until $(date -d "@$(cat "$IDLE_UNTIL")" '+%H:%M')"
  if [ $(( $(date +%s) - $(cat "$IDLE_SAID" 2>/dev/null || echo 0) )) -ge 3600 ]; then
    printf '%s ── resting: nothing in the queue to annotate (cold solves are held) · starts within 5 minutes of new puzzles or answers\n' \
      "$(TZ=America/Edmonton date +%H:%M)" >&3
    date +%s >"$IDLE_SAID"
  fi
  exit 0
fi
rm -f "$IDLE_UNTIL"
echo "weekly window at ${weekly_now:-?}%, resets in ${resets_in}h — spending until then"

# The burn's lane in its room's status, for as long as this process lives. The
# hourly plugin launch is not a track-job.sh --run, so it registers itself here,
# past the lock and the spent-week exit: a fire that found a burn running, or
# a week with nothing left, never gets this far (each would end its lane in a
# minute and wake the room every five). A
# re-exec is the same pid, already registered.
TRACK_JOB="${TRACK_JOB:-$(python3 "$REPO/tools/local_config.py" household_dir)/tools/track-job.sh}"
PRERESET_LOG="${PRERESET_LOG:-}"
PRERESET_LOG="${PRERESET_LOG/#\~/$HOME}"  # the plugin's env is not ~-expanded
if [ -n "${HOUSEHOLD_ROOM:-}" ] && [ -x "$TRACK_JOB" ]; then
  # --quiet: an empty queue ends a burn many times a day; its alarms and the plugin cover a death
  "$TRACK_JOB" --quiet --brief ${PRERESET_LOG:+--log "$PRERESET_LOG"} "$HOUSEHOLD_ROOM" "$$" "Hint burn" \
    "python3 '$REPO/tools/burn_log.py' --progress '$RUN_LOG'" >/dev/null 2>&1 \
    || echo "track-job.sh failed (rc=$?); the burn runs without a status lane"
fi

# Stop five minutes short of the turnover: past it we would be spending the NEW
# week's quota on this run's queue. An epoch second, not an "HH:MM" string.
STOP_AT=$(( RESET_AT - 300 ))
# Formatted in python rather than with `date -r`: -r reads an epoch second on
# macOS and a FILE's mtime on GNU, so the one spelling means two different
# things and this argument is an epoch second. (The -r above it is a directory,
# which both agree on.)
echo "deadline $(python3 -c "import sys,time; print(time.strftime('%a %H:%M', time.localtime(int(sys.argv[1]))))" "$STOP_AT")"
fi
past_deadline() {
  [ "$(date +%s)" -ge "$STOP_AT" ] || [ -e "$PRERESET_PAUSE" ] || usage_held
}
# WAVE_FAILED_IDS is the runs that failed since the last pool checkpoint;
# WAVE_WHAT the commit message prefix of the pool running now.
WAVE_FAILED_IDS=()
WAVE_WHAT=""
requeued=" "
# Put the queued ids whose runs a restart stopped (a record left in $RUNS) at
# the front of queue[at..], and keep them there through the re-plan: their
# conversations are already paid for.
resumed=" "
resumed_first() {
  local id first=() rest=()
  for id in "${queue[@]:$at}"; do
    if [ -s "$RUNS/$id.sid" ]; then first+=("$id"); resumed="$resumed$id "; else rest+=("$id"); fi
  done
  [ ${#first[@]} -eq 0 ] && return 0
  echo "resuming first, stopped by the restart: ${first[*]}"
  queue=("${queue[@]:0:$at}" "${first[@]}" ${rest[@]+"${rest[@]}"})
}

# Run one claude task against the repo. Returns non-zero if the run failed.
#
# Its output goes to a file named after the puzzle rather than to the log, because
# several of these run at once and interleaved transcripts belong to nobody.
# The caller prints the tail of each one as it reaps it, in order.
#
# Every run is given a session id up front so that a retry can RESUME it rather
# than start over. A run the limit cut off had already read the puzzle, worked
# out the wordplay and written half the answers down; a fresh -p throws that
# thinking away and buys it a second time. Resuming replays the transcript and
# carries on from the reasoning already paid for. The session lives in
# $RUNS/<id>.sid.
#
# With a third argument the puzzle has no key, and the run solves it cold first,
# writing its fill there (tools/puzzle_worker.sh); it writes the copy it
# annotates itself, once that fill is in.
run_claude() {
  local tag="$1" prompt="$2" fill="${3:-}" log resume_at note="" m
  log="/tmp/ct-prereset-$1.txt"
  resume_at="/tmp/ct-prereset-$1.resume"
  # run_claude runs in its own background subshell (pool_launch), so this sets this run's model only.
  WORKER_MODEL=$(burn_model)
  if [ -n "$RUSH_MODEL" ] && [ "$WORKER_MODEL" = "$RUSH_MODEL" ]; then
    # Rushing: the run's arm (model, effort) is drawn from tools/ab_arm.py, seeded by the
    # puzzle id, so the spend is an A/B (tools/ab_report.py). RUSH_AB=0 keeps the fixed pair.
    if [ "${RUSH_AB-1}" != 0 ] && arm=$(python3 tools/ab_arm.py "$tag" 2>/dev/null) && [ -n "$arm" ]; then
      WORKER_MODEL="${arm% *}"; WORKER_EFFORT="${arm#* }"
    elif [ -n "$RUSH_EFFORT" ]; then
      WORKER_EFFORT="$RUSH_EFFORT"
    fi
  fi
  rm -f "$RUNS/$tag.by"   # this run's session is here to say who wrote its hints
  echo "$WORKER_MODEL" 2>/dev/null >"$RUNS/$tag.model" || true
  echo "$WORKER_EFFORT" 2>/dev/null >"$RUNS/$tag.effort" || true
  if [ "$DRY_RUN" = 1 ]; then
    echo "would spend one $WORKER_MODEL run on $tag" >"$log"
    sleep 1
    return 0
  fi
  m=$(worker_bag_ids "$RUNS/$tag.sid")
  # shellcheck disable=SC2086  # one id per word
  worker_read_preambles ${m:-$tag} >"$log" 2>&1 || return 1
  # The note is deleted below, so the fact of the resume is kept in a marker
  # for handle_failed_run -> worker_flagged.
  rm -f "/tmp/ct-prereset-$tag.resumed"
  [ -s "$resume_at" ] && { note=$(cat "$resume_at"); : >"/tmp/ct-prereset-$tag.resumed"; }
  rm -f "$resume_at"
  # The annotate prompt names this copy, which leaves out the solutions detail:
  # that names the blog, which annotate_check.py discloses only once the run is stuck.
  # One call per bag, not per member: each python start reloads the corpus.
  [ -n "$fill" ] || {
    m=$(worker_bag_ids "$RUNS/$tag.sid")
    # shellcheck disable=SC2086
    [ -z "$m" ] || "$(dirname "$0")/low_cpu.sh" python3 tools/annotate_check.py --view $m >/dev/null 2>&1
  }
  # A bag has one combined view too (tools/annotate_bag.py), the file its prompt names.
  if [ -z "$fill" ] && [ -s "$RUNS/$tag.bag" ]; then
    python3 tools/annotate_bag.py view $(worker_bag_ids "$RUNS/$tag.sid") >/dev/null
  fi
  worker_annotate "$tag" "$log" "$RUNS/$tag.sid" "$prompt" "$note" "$fill"
  local rc=$?
  # Running out of window is how this job is SUPPOSED to end, so a plain failure
  # stays quiet. A broken login is a different animal: it fails identically, at
  # the same point, every night, and looks like the normal ending, so it is
  # alerted on its own.
  if [ $rc -ne 0 ] && grep -qi "Failed to authenticate\|Not logged in" "$log"; then
    alert "pre-reset backfill cannot authenticate — the CLI needs a fresh /login. Nothing has been backfilled since this started."
  fi
  return $rc
}

# Whether pool_launch should have the run solve the puzzle before annotating it.
needs_solve() { python3 tools/prereset_plan.py --unsolved "$1"; }

declare -A FILL_DEFERRED=()  # id -> $SECONDS when its fill's check was deferred (media disk away)
FILL_RETRY_SECS="${FILL_RETRY_SECS:-1800}"
# Before a model call for id $1: a finished fill kept by a deferral (worker_apply's 4) is applied
# and its puzzle committed, with no run. 0 when the id is handled here (applied, refused, or still
# deferred, in which case it waits FILL_RETRY_SECS); 1 when it needs a launch as usual. Needs its
# annotation file in this tree: without it the conversation is resumed to write it again.
pool_fill_kept() {
  local id="$1" at_s="${FILL_DEFERRED[$id]:-}"
  [ "$WAVE_WHAT" = Annotate ] && [ "$DRY_RUN" != 1 ] && worker_fill_deferred "$RUNS/$id.sid" || return 1
  if [ -n "$at_s" ] && [ $((SECONDS - at_s)) -lt "$FILL_RETRY_SECS" ]; then
    echo "  [$id] skipped: its finished fill waits for the media disk"
    return 0
  fi
  [ -s "tools/_ann_$id.json" ] || return 1
  rm -f "$RUNS/$id.deferred"
  echo "  [$id] applying its kept fill, no model call"
  if solve_applied "$id"; then commit_puzzle "$id" "$(pool_what "$id")"; fi
  return 0
}

# A finished solving run: tools/puzzle_worker.sh checks its fill again from the
# committed puzzle and puts the run's annotations back on it. A rejected one
# ships nothing and is recorded in the solve ledger, which keeps it out of the
# queue until its inputs change.
pool_apply_fill() {   # id -> worker_apply's status for the run's finished fill
  local id="$1"
  # The fill is the model's that ran it (run_claude's choice), not the shell's default.
  WORKER_BY="$(cat "$RUNS/$id.by" 2>/dev/null)" \
  WORKER_EFFORT="$(cat "$RUNS/$id.effort" 2>/dev/null || echo "$ANNOTATE_EFFORT")" \
  WORKER_MODEL="$(cat "$RUNS/$id.model" 2>/dev/null || echo "$MODEL")" \
    worker_apply "$id" "$RUNS/$id.fill" "/tmp/ct-prereset-$id.txt" "/tmp/ct-prereset-$id.verdict" "$RUNS/$id.sid" "/tmp/ct-prereset-$id.resume"
}
solve_applied() {
  local id="$1" fill="$RUNS/$1.fill" verdict="/tmp/ct-prereset-$1.verdict"
  if [ "$DRY_RUN" = 1 ]; then
    echo "  [$id] would apply the fill"
  else
    # The run's own subshell applied it when it ended (pool_launch), off this serial shell, and left
    # worker_apply's status in a file; a run an older shell started, or one that failed, is applied here.
    local ar applied="/tmp/ct-prereset-$id.apply"
    if [ -s "$applied" ]; then
      ar=$(<"$applied"); rm -f "$applied"
    else
      pool_apply_fill "$id"; ar=$?
    fi
    case $ar in
      0) ;;
      3) # Mendable (worker_mendable): resumed next, its note and fill kept.
         rm -f "$verdict"
         queue=("${queue[@]:0:$at}" "$id" "${queue[@]:$at}")
         return 1 ;;
      4) # The media disk is away: the fill, its conversation and its annotation file are kept,
         # nothing is recorded, and pool_launch applies the fill before any model call, but not
         # again for FILL_RETRY_SECS, so an outage is not asked about at every re-plan.
         FILL_DEFERRED[$id]=$SECONDS
         rm -f "$verdict"
         return 1 ;;
      5) # The run withdrew over a preamble nobody had read (a clues-only puzzle has no clue numbers
         # to read it by before the solve): the fill is filed and committed with the preamble read, and
         # the next plan queues the hints. Nothing is recorded; its conversation is over.
         echo "  [$id] $(worker_verdict_line "$verdict" | cut -c1-200)"
         rm -f "$verdict"
         worker_forget "$RUNS/$id.sid"
         return 1 ;;
      *) echo "  [$id] solve rejected, nothing it wrote ships: $(worker_verdict_line "$verdict" | cut -c1-200)"
         rm -f "$verdict"
         worker_forget "$RUNS/$id.sid"
         return 1 ;;
    esac
  fi
  rm -f "$fill" "$verdict"
}

# A landing's validation-fix run is a claude session, so it holds a slot while it runs (pool_live, pool_mark):
# a landing says so in a file, as it is not this shell; pool_fill_kept's commit is.
on_fix_run() {   # 1 as it starts, 0 as it ends
  if [ -n "$POOL_LANDER" ]; then
    if [ "$1" = 1 ]; then : >"/tmp/ct-prereset-$POOL_LANDER.land.fix"; else rm -f "/tmp/ct-prereset-$POOL_LANDER.land.fix"; fi
    return 0
  fi
  pool_mark
  POOL_FIXING="$1"
}
# A bag that ran out of turns.
pool_turn_limited() {   # id
  [ -s "$RUNS/$1.bag" ] && grep -q "Reached max turns" "/tmp/ct-prereset-$1.txt" 2>/dev/null
}

# A run that failed. One cut off by a lockout usually leaves real work behind:
# some clues annotated, the rest untouched, and that file still validates.
# Throwing it away means paying for those clues again. Only a half-written one —
# the run died mid-edit — is worth nothing and goes back.
#
# A kept file leaves a note for the retry, which resumes this same conversation
# (see run_claude), so the note only says what changed while it was stopped. A
# discarded one starts a fresh session: its conversation describes edits that
# are no longer on disk.
#   $1 the puzzle id  $2 the commit message prefix
# Non-zero when it is no failure of the wave, or is not judged yet (pool_landed does).
handle_failed_run() {
  tail -5 "/tmp/ct-prereset-$1.txt" 2>/dev/null | sed "s/^/  [$1] failed: /"
  # The API refusing the conversation itself is no lockout: forgotten, and not
  # a wave failure.
  worker_flagged "$1" "/tmp/ct-prereset-$1.resume" "$RUNS/$1.sid" "/tmp/ct-prereset-$1.txt" \
    "$([ -e "/tmp/ct-prereset-$1.resumed" ] && echo 1)" && return 1
  # A bag that ran out of turns is not a lockout: what it finished ships, the rest goes back
  # in the queue for a fresh bag (worker_finish_bag), never resumed into this conversation.
  if pool_turn_limited "$1"; then
    pool_land "$1" "$2" turn
    return 1
  fi
  worker_failed "$1" "$2" "/tmp/ct-prereset-$1.resume" "$RUNS/$1.sid" || true
}

# --- the rolling pool ----------------------------------------------------------
# Up to $wide claude runs in flight over queue[at..]. Whenever one finishes it is
# landed, or noted for a retry, and the next queued id starts, so no slot waits on
# the slowest run. A finished run is landed (checked, committed, pushed: finish_puzzle)
# in a background subshell of its own (pool_land), at most POOL_LANES at once, the
# oldest finished first, so this shell goes on starting runs. The checks of
# different runs go side by side; their commits take turns (worker_in_turn), and every
# step on the git index holds its lock, because a second process staging its own file
# mid-commit swallows it into ours. The queue and the failures are this shell's alone:
# a landing hands its outcome back in a file (pool_landed).
#
# The tree moves (sync_wave) and this shell re-execs only while no landing is under way
# (POOL_LAND_HOLD, run_pool): a landing reads one state of the tree's code and puzzles
# from its checks to its commit, and none is left behind by an exec. Runs that finish
# meanwhile keep their .rc file, which is what the shell after an exec reads.
#
# Launches are POOL_LAUNCH_GAP seconds apart, so the runs' setup and validators
# do not all hit the CPU in the same second. 0.2s: at 5s, with ~4s of clue_bag work per
# launch, a launch took ~9s and held in-flight at ~14 runs (12-03) at load 12 of 24 cores.
POOL_LAUNCH_GAP_US=$(awk -v s="${POOL_LAUNCH_GAP:-0.2}" 'BEGIN{printf "%d", s * 1000000}')
# A checkpoint (pool_checkpoint) logs the meters, judges failures, re-reads the
# width and re-plans the queue. It runs this often, and at once after any failed
# run, so a lockout stops the refilling within one run.
POOL_CHECK_SECS="${POOL_CHECK_SECS:-300}"
# This often the tree is synced with origin (sync_wave), runs still in flight.
POOL_SYNC_SECS="${POOL_SYNC_SECS:-3600}"
# The longest the tree may go without reaching origin/master (sync_wave). Past
# it, what will not publish is parked under refs/prereset-parked/ and the tree
# moves anyway, so a stale copy of a gate cannot hold the burn on old code for
# hours (10-13: 05:05-08:35, 16 annotations held by a check master had fixed).
SYNC_STALL_SECS="${SYNC_STALL_SECS:-7200}"
SYNC_OK_US=${EPOCHREALTIME/[.,]/}  # when the tree last reached origin/master
SYNC_BEHIND=0                      # syncs in a row that left the tree behind
SYNC_BEHIND_MAX="${SYNC_BEHIND_MAX:-3}"  # past this many, sync_wave prints an ALERT line
NAP_SAID=0             # the "paused" line was logged for this stretch of width 0
NAP_WHY=               # the reason that line gave
declare -A POOL_RUNS=()  # pid -> puzzle id, every run in flight
declare -A POOL_SOLVING=()  # pid -> 1 for each of those that solves its puzzle first
declare -A POOL_ADOPTED=()  # pid -> 1 for each of those the shell before a re-exec started
POOL_RUN_US=0            # run-microseconds in flight since the checkpoint
POOL_MARK_US=0           # when POOL_RUN_US was last brought up to date
POOL_STARTED_US=0        # when the interval since the last checkpoint began
POOL_SYNCED_US=${EPOCHREALTIME/[.,]/}
POOL_LAUNCHED_US=0
POOL_PSI_SINCE_US=0      # when the launch first held for memory pressure, this stretch (pool_launch)
POOL_PSI_FILE=/proc/pressure/memory
POOL_DONE=0             # runs finished since the checkpoint
POOL_FIXING=0            # 1 while a fix run of commit_puzzle, in this shell, holds it
# The one limit on per-puzzle check chains at home: landings and the applying of cloud results (cloud_tick) share
# it. One python each at a time (up to ~400 MB), ~25 s, so this is about the cores they may take. A new default
# is taken at the re-exec of a reload.
POOL_LANES="${CT_CHECK_LANES:-2}"
declare -A POOL_LANDING=()  # pid -> "run" or "turn" (a bag out of turns), with " again" for a second try: each of POOL_RUNS that lands a finished run
declare -A POOL_CLOUD=()  # pid -> 1 for each of POOL_RUNS that files what a cloud session wrote (cloud_land): python, no session here
POOL_WAITING=()           # tails held back until more gather or nothing else is queued (pool_hold_tails)
declare -A POOL_ENDED=()  # pid -> 1 for each of POOL_RUNS whose end pool_mark has counted
POOL_LAND_HOLD=0         # 1 while the tree waits to move: no landing starts
POOL_LANDER=""           # in a landing: the id its run goes by
POOL_NEW_WORK=0          # 1 when new work landed and the tree waits to move for it
POOL_REPLANNED_US=0      # when the queue was last re-read and re-ordered
POOL_REPLAN_DUE=0        # 1 after a reload that moved what decides the order (pool_plan_due): due again sooner
POOL_PLAN_KEY=""         # pool_plan_key of the last order taken
POOL_REPLAN_MIN_SECS="${POOL_REPLAN_MIN_SECS:-600}"  # but not within this long of the last start
POOL_POLL_SECS=5         # how often pool_reap looks for an adopted run's end, and for a lane or slot a run gave up without ending
POOL_TURN_SECS=10        # the longest it waits before run_pool's loop has its turn: what comes home from the cloud, a held launch
POOL_FOOT_SHORT=0        # 1 while the disk's floor holds the width at 0, "closed" outside this machine's hours (footprint_hold)
POOL_FOOT_HAND=0         # the hand requests that may run at once then
POOL_NAP=""              # the sleep it waits that out with
POOL_RESUMING=0          # 1 when run_pool picks up a pool a re-exec carried over
POOL_YIELD=0             # 1 when a tail pool stopped for the main queue (pool_yield_due)
POOL_YIELD_PCT=""        # the weekly reading that gave the room
POOL_YIELD_CHECK_US=0    # when pool_yield_due last read the meter
POOL_YIELD_SECS=120

# Whether pid $1 of POOL_RUNS is a claude session at work: a run that has not ended, or a landing at its fix run.
# A finished run waiting to be landed is none, nor one at its second look's calls (pool_ask_looks), nor is a
# landing's or a cloud result's python.
pool_session() {
  local f="/tmp/ct-prereset-${POOL_RUNS[$1]}"
  [ -z "${POOL_CLOUD[$1]:-}" ] || return 1
  if [ -n "${POOL_LANDING[$1]:-}" ]; then [ -e "$f.land.fix" ]; return; fi
  [ ! -s "$f.rc" ] && [ ! -e "$f.look" ] && kill -0 "$1" 2>/dev/null
}
# The last thing a run does: the second look's calls its landing will want (tools/second_look.py --ask), one short
# call a puzzle that has such clues. A call waits for its start behind the machine's other work, up to 5 minutes
# (12-24: 251 s), and made in the landing it kept a lane and the tree's moves waiting. Here it keeps neither, nor a
# slot (pool_session), and an exec adopts the run as any other. The landing judges the replies.
pool_ask_looks() {   # id
  local f="/tmp/ct-prereset-$1" ids
  : >"$f.look"
  mapfile -t ids < <(worker_bag_ids "$RUNS/$1.sid")
  python3 tools/second_look.py --ask "$f.asked" "${ids[@]}" >/dev/null 2>&1 || true
  rm -f "$f.look"
}
# How many sessions are running, which is what the width bounds.
pool_live() {
  local p n=0
  for p in "${!POOL_RUNS[@]}"; do pool_session "$p" && n=$((n + 1)); done
  echo "$n"
}

# Bring POOL_RUN_US up to now. Called before every change to the runs going, so
# the average in flight a checkpoint logs is the sessions that ran, measured, rather
# than the nominal width. A run that ended since the last call is counted for that stretch.
pool_mark() {
  local now=${EPOCHREALTIME/[.,]/} n=$POOL_FIXING p
  for p in "${!POOL_RUNS[@]}"; do
    if pool_session "$p"; then n=$((n + 1))
    elif [ -z "${POOL_LANDING[$p]:-}${POOL_CLOUD[$p]:-}${POOL_ENDED[$p]:-}" ]; then
      POOL_ENDED[$p]=1
      n=$((n + 1))
    fi
  done
  POOL_RUN_US=$(( POOL_RUN_US + n * (now - POOL_MARK_US) ))
  POOL_MARK_US=$now
}

# Whether $1 has nothing due (annotate_check --nothing-due), from one python
# start per window of the queue ahead rather than one per puzzle: each start
# reloads the corpus (~1.4 CPU-s). An id not yet answered fetches itself and
# the next 199 queued; the answers are kept in NOTHING_DUE for later launches.
declare -A NOTHING_DUE=()
pool_nothing_due() {
  local id="$1" k v
  if [ -z "${NOTHING_DUE[$id]:-}" ]; then
    while read -r k v; do NOTHING_DUE[$k]="$v"; done < <(
      printf '%s\n' "$id" "${queue[@]:$((at + 1)):199}" |
        tools/low_cpu.sh python3 tools/annotate_check.py --nothing-due-many)
  fi
  [ "${NOTHING_DUE[$id]:-0}" = 1 ]
}

# The launch's window answers are read beside this shell: the reads run at the lowest share of the CPU and the disk
# (low_cpu.sh), so on a busy machine one takes from 25 s to over two minutes, and this shell, waiting for it, landed
# nothing meanwhile (12-24: blocked in 26 of 29 samples, 23 finished runs in line for free lanes).
# pool_ahead NAME N ID CMD...: 0 when CMD's answer for a window with ID in it is in hand (AHEAD_WIN its ids, AHEAD_OUT
# the output, AHEAD_RC the status), 1 while it is being read, and the launch then asks again (pool_launch's 2). With
# nothing in flight there is nothing to keep waiting: it waits.
declare -A AHEAD_PID=() AHEAD_F=() AHEAD_TOLD=()
AHEAD_WIN=() AHEAD_OUT="" AHEAD_RC=1
pool_ahead() {
  local name="$1" n="$2" id="$3" f fresh=0
  shift 3
  while :; do
    if [ -z "${AHEAD_PID[$name]:-}" ]; then
      [ "$fresh" = 0 ] || return 1
      fresh=1
      f="${TMPDIR:-/tmp}/ct-prereset-ahead.$name.${EPOCHREALTIME/[.,]/}"   # its own: a re-exec may leave one behind, still read
      printf '%s\n' "$id" "${queue[@]:$((at + 1)):$((n - 1))}" >"$f.in"
      ( "$@" <"$f.in" >"$f.out" 2>/dev/null; echo "$?" >"$f.rc" ) 9>&- &
      AHEAD_PID[$name]=$! AHEAD_F[$name]=$f
    fi
    f="${AHEAD_F[$name]}"
    [ ${#POOL_RUNS[@]} -gt 0 ] || wait "${AHEAD_PID[$name]}" 2>/dev/null
    ! pool_ahead_going "$name" || return 1
    AHEAD_RC=1
    [ ! -s "$f.rc" ] || read -r AHEAD_RC <"$f.rc"
    mapfile -t AHEAD_WIN <"$f.in"
    AHEAD_OUT=$(<"$f.out")
    pool_ahead_drop "$name"
    # The queue moved on to an id this window did not have: read the one it is in.
    case " ${AHEAD_WIN[*]} " in *" $id "*) return 0 ;; esac
  done
}
pool_ahead_going() { [ ! -s "${AHEAD_F[$1]}.rc" ] && kill -0 "${AHEAD_PID[$1]}" 2>/dev/null; }   # name
# Forget window $1, read or not: what it was read from has changed.
pool_ahead_drop() {
  [ -n "${AHEAD_F[$1]:-}" ] || return 0
  rm -f "${AHEAD_F[$1]}".{in,out,rc}
  unset "AHEAD_PID[$1]" "AHEAD_F[$1]" "AHEAD_TOLD[$1]"
}
# 0, once a window, when it is in and the launch that waits for it can go on (pool_reap).
pool_ahead_over() {
  local name over=1
  for name in "${!AHEAD_PID[@]}"; do
    [ -z "${AHEAD_TOLD[$name]:-}" ] && ! pool_ahead_going "$name" || continue
    AHEAD_TOLD[$name]=1 over=0
  done
  return "$over"
}

# Whether the burn starts no cold solve of $1 now (the hold, prereset_plan.cold_held_many; 2: not known yet): one python
# start per window of the queue ahead, as pool_nothing_due, answers kept in COLD_HELD until the hold or
# its release list changes (pool_held_tick clears them). Same gate as the re-plan's drop, release included.
# A failed read asks the one id (--cold-held), which fails closed: a broken gate never starts a solve.
declare -A COLD_HELD=() COLD_HELD_AT=()
COLD_HELD_TTL=600   # a kept answer is asked again after this many seconds (a solve filed by any writer ends a hold)
pool_cold_held() {
  local id="$1" k
  # A held answer is kept for COLD_HELD_TTL only: a puzzle solved by the nightly, a hand fill or a pull after the
  # window was read stayed "held" for the whole run (12-16 times-2950: all 30 answers filed, skipped "no answers yet").
  [ "${COLD_HELD[$id]:-0}" != 1 ] || [ $(( EPOCHSECONDS - ${COLD_HELD_AT[$id]:-0} )) -lt "$COLD_HELD_TTL" ] || pool_cold_forget "$id"
  if [ -z "${COLD_HELD[$id]:-}" ]; then
    pool_ahead cold 400 "$id" tools/low_cpu.sh python3 tools/prereset_plan.py --cold-held-many || return 2
    if [ "$AHEAD_RC" = 0 ]; then
      for k in "${AHEAD_WIN[@]}"; do COLD_HELD[$k]=0; COLD_HELD_AT[$k]=$EPOCHSECONDS; done
      while read -r k; do [ -n "$k" ] && COLD_HELD[$k]=1; done <<<"$AHEAD_OUT"
    else
      python3 tools/prereset_plan.py --cold-held "$id" 2>/dev/null || return 1
      return 0
    fi
  fi
  [ "${COLD_HELD[$id]:-1}" = 1 ]
}

# A run that ends has changed its puzzle's answers (a cold solve filed them, a hand fill landed): the kept "held"
# answer for $1 is stale. Left in place it made the launch skip "no answers yet" a puzzle the run itself had
# solved and annotated (12-16 times-2950, times-2856), when its later reread made the withheld record stale and
# the planner rightly queued it again. The next launch asks again. So with whether it is a tail: no whole puzzle is,
# and one solved whole whose one doubted answer is sent back is one now, for a bag.
pool_cold_forget() {
  unset "COLD_HELD[$1]" "COLD_HELD_AT[$1]" "TAIL_OF[$1]"
}

# The commit prefix for $1: the pool's own, except in the shape sweep (shape_widen),
# where each puzzle is named by the rule that listed it, not by the rule whose
# pool happened to take the whole list, so "Backfill <rule> for" counts stay true.
pool_what() {
  local rule=""
  [ -n "${1:-}" ] && rule="${SHAPE_RULE_OF[$1]:-}"
  if [ -n "$rule" ] && [[ $WAVE_WHAT == "Backfill wordplay."* ]]; then
    echo "Backfill $rule for"
  else
    echo "$WAVE_WHAT"
  fi
}

# The read-only checks before a launch (tools/launch_checks.py), one python start per window of the queue
# ahead instead of ~6 per launch, answers kept until the next checkpoint clears them (pool_interval_start).
# LAUNCH_CHECK[id] holds the refusing checks as "kind<TAB>why" lines, or "!" when the window could not be
# read, and the single-id tools are asked instead, as before.
declare -A LAUNCH_CHECK=() LAUNCH_PATH=()
pool_checks_of() {   # id; 2 when they are not known yet
  local id="$1" k kind why
  [ -z "${LAUNCH_CHECK[$id]+x}" ] || return 0
  pool_ahead checks 60 "$id" tools/low_cpu.sh python3 tools/launch_checks.py || return 2
  if [ "$AHEAD_RC" = 0 ]; then
    for k in "${AHEAD_WIN[@]}"; do LAUNCH_CHECK[$k]=""; LAUNCH_PATH[$k]=""; done
    while IFS=$'\t' read -r k kind why; do
      [ -n "$k" ] || continue
      if [ "$kind" = path ]; then LAUNCH_PATH[$k]=$why; else LAUNCH_CHECK[$k]+="$kind"$'\t'"$why"$'\n'; fi
    done <<<"$AHEAD_OUT"
  else
    for k in "${AHEAD_WIN[@]}"; do LAUNCH_CHECK[$k]="!"; done
  fi
}
pool_path() {   # the puzzle's file, from the window (pool_checks_of must have run, outside this subshell)
  if [ "${LAUNCH_CHECK[$1]-!}" = "!" ]; then python3 tools/puzzle_paths.py "$1" 2>/dev/null
  else printf '%s' "${LAUNCH_PATH[$1]:-}"; fi
}
REFUSED_WHY=""
pool_refused() {   # id kind: 0 when that check refuses the id, its reason in REFUSED_WHY
  local id="$1" kind="$2" k why
  REFUSED_WHY=""
  if [ "${LAUNCH_CHECK[$id]-!}" = "!" ]; then
    case "$kind" in
      nightly) python3 tools/unit_queue.py running daily "annotate:$id" 2>/dev/null; return ;;   # 0: its lock is held
      implausible) REFUSED_WHY=$(python3 tools/clues_only.py implausible "$id") && return 1 ;;
      misfiled) REFUSED_WHY=$(python3 tools/clue_answer_fit.py check "$id") && return 1 ;;
      gridcut) REFUSED_WHY=$(python3 tools/grid_halfturn.py check "$id") && return 1 ;;
      quickset) REFUSED_WHY=$(python3 tools/quick_set_held.py check "$id") && return 1 ;;
      held) REFUSED_WHY=$(python3 tools/solutions_wanted.py --held-until "$id") && return 1 ;;
    esac
    [ -n "$REFUSED_WHY" ]
    return
  fi
  while IFS=$'\t' read -r k why; do
    [ "$k" = "$kind" ] && { REFUSED_WHY=$why; return 0; }
  done <<<"${LAUNCH_CHECK[$id]}"
  return 1
}
pool_refuse() {   # id kind: 0 when refused and recorded against its inputs (the worker_implausible way)
  local id="$1" kind="$2" ledger=annotate verb=annotating
  pool_refused "$id" "$kind" && [ -n "$REFUSED_WHY" ] || return 1
  [ "$kind" != implausible ] || { ledger=solve; verb=solving; }
  echo "  [$id] not $verb: $REFUSED_WHY"
  python3 tools/failed_inputs.py record "$ledger" "$id" --judged --reason "$REFUSED_WHY" >/dev/null || true
}

pool_launch() {
  local id="$1" prompt wait_us fill="" pfile
  [ "$DRY_RUN" != 1 ] && cloud_leased "$id" && { echo "  [$id] skipped: a cloud session has it"; return 1; }
  # A queued id whose file is gone from this tree (renamed or unfiled since the plan was read): no run, no alert.
  # The reads the launch wants are all begun before any is waited for (2: not in hand yet, asked again next turn).
  local cold=1 tail=0
  if [ "$WAVE_WHAT" = Annotate ] && [ "$DRY_RUN" != 1 ]; then
    if [ ! -s "$RUNS/$id.fill" ] && [ "$(worker_kind "$RUNS/$id.sid")" != solve ]; then pool_cold_held "$id"; cold=$?; fi
    [ -s "$RUNS/$id.sid" ] || { pool_is_tail "$id"; tail=$?; }
  fi
  pool_checks_of "$id" || return 2
  [ "$cold" != 2 ] && [ "$tail" != 2 ] || return 2
  # Held from everything (the `all` lines of tools/data/cold_hold.tsv): no new conversation, in any phase; one
  # under way or a finished fill finishes. The window's answer is the day the hold ends.
  [ ! -s "$RUNS/$id.sid" ] && [ ! -s "$RUNS/$id.fill" ] && [ ! -s "/tmp/ct-prereset-$id.resume" ] &&
    pool_refused "$id" held && [[ $(printf '%(%F)T' -1) < $REFUSED_WHY ]] &&
    { echo "  [$id] skipped: held until $REFUSED_WHY (tools/data/cold_hold.tsv)"; return 1; }
  pfile=$(pool_path "$id")
  [ -f "$pfile" ] || { echo "  [$id] no puzzle file in this tree (renamed or unfiled), skipped"; return 1; }
  # A clues-only file (clues_only/) is a puzzle only to the Annotate pool, which solves it first (needs_solve);
  # the field backfills' prompts edit annotated clues in @PATH@, which it has none of.
  case "$pfile" in */clues_only/*|clues_only/*)
    [ "$WAVE_WHAT" = Annotate ] || { echo "  [$id] held as clues alone, no puzzle file to backfill, skipped"; return 1; } ;;
  esac
  # Cold solves are held (owner 12-10, prereset_plan.cold_hold): no run STARTS a solve of a puzzle
  # without all its answers unless it is a hand request or the release rule lets it go. A conversation
  # that began with a solve and a finished fill finish. First of the checks, and answered from a window
  # (pool_cold_held): a held id costs no process, and pool_held_tick drops them from the queue at once.
  [ "$cold" = 0 ] &&
    { echo "  [$id] skipped: no answers yet, so its solution is awaited (cold solves are held)"; return 1; }
  # The nightly's own unit for this puzzle is running (its lock is held): it
  # buys the annotation, so the burn does not buy it a second time (12-05
  # timesjumbo-445, annotated by both at once). The daily skips the burn's
  # in-flight puzzles the same way (daily_update.sh, burn_has_in_flight).
  [ "$DRY_RUN" != 1 ] && pool_refused "$id" nightly &&
    { echo "  [$id] skipped: the nightly is annotating it now"; return 1; }
  # A clue list no grid can hold is recorded, not solved (worker_implausible);
  # a conversation already under way is left to finish.
  [ "$WAVE_WHAT" = Annotate ] && [ ! -s "$RUNS/$id.sid" ] && [ "$DRY_RUN" != 1 ] &&
    pool_refuse "$id" implausible && return 1
  # Clues from another puzzle than the grid's answers: recorded for a refetch, no session.
  [ "$WAVE_WHAT" = Annotate ] && [ ! -s "$RUNS/$id.sid" ] && [ "$DRY_RUN" != 1 ] &&
    pool_refuse "$id" misfiled && return 1
  # A puzzle already hinted whole, with nothing missing and nothing on the
  # shape list (a stale queue entry: the plan was read before its rows were
  # pruned), would be rewritten whole by annotate_check.to_write's None. Skip.
  [ "$WAVE_WHAT" = Annotate ] && [ ! -s "$RUNS/$id.sid" ] && [ ! -s "/tmp/ct-prereset-$id.resume" ] &&
    [ "$DRY_RUN" != 1 ] && pool_nothing_due "$id" &&
    { echo "  [$id] skipped: already fully hinted and nothing is due on it"; return 1; }
  # A scan-read grid that is not half-turn symmetric: recorded and held for the scan fix, no session.
  [ "$WAVE_WHAT" = Annotate ] && [ ! -s "$RUNS/$id.sid" ] && [ "$DRY_RUN" != 1 ] &&
    pool_refuse "$id" gridcut && return 1
  # A Gale Telegraph page's Quick clue list filed as the cryptic's: recorded and held for the reread, no session.
  [ "$WAVE_WHAT" = Annotate ] && [ ! -s "$RUNS/$id.sid" ] && [ "$DRY_RUN" != 1 ] &&
    pool_refuse "$id" quickset && return 1
  # A finished fill the media disk's absence kept (worker_apply's 4) is applied now, before any model call.
  pool_fill_kept "$id" && return 1
  # Memory pressure gate: while the machine is refaulting file cache (PSI some
  # avg10 above 1) a new run only deepens it, so hold the launch. Bounded, so
  # a stuck reading cannot stall the burn: worker count is untouched, launches
  # are just spaced out while it hurts.
  # The hold is a status, not a wait (2: nothing was launched, the caller goes on with its turn and asks again
  # at the next), so minutes of it keep neither finished work nor the cloud's results waiting (12-24: 44 of
  # them, while this shell slept here). The bound counts from the first hold, across those returns.
  if awk -v max="${POOL_PSI_HOLD:-1}" '/^some/ { split($2, a, "="); hot = a[2] > max } END { exit !hot }' "$POOL_PSI_FILE" 2>/dev/null; then
    [ "$POOL_PSI_SINCE_US" != 0 ] || POOL_PSI_SINCE_US=${EPOCHREALTIME/[.,]/}
    [ $(( (${EPOCHREALTIME/[.,]/} - POOL_PSI_SINCE_US) / 1000000 )) -ge "${POOL_PSI_MAX_SECS:-300}" ] || return 2
  else
    POOL_PSI_SINCE_US=0
  fi
  # A run whose filing compares the answers with the blog posts cached on the media disk
  # (apply_solution's last check, and annotate_check's own, every annotate run of a blog series)
  # is not bought while the disk is missing: the run could not file it, and nothing is saved
  # without that comparison (12-14: four sessions polled the share and were parked). Not recorded: a later plan
  # queues it again once the disk is back. Puzzles that do not read the posts carry on.
  [ "$WAVE_WHAT" = Annotate ] && [ "$DRY_RUN" != 1 ] && [ ! -s "$RUNS/$id.fill" ] &&
    python3 tools/prereset_plan.py --media-held "$id" 2>/dev/null &&
    { echo "  [$id] skipped: its filing compares the answers with blog posts on the media disk, which is away"; return 1; }
  POOL_PSI_SINCE_US=0   # a launch is made: the next hold counts from its own start
  wait_us=$(( POOL_LAUNCHED_US + POOL_LAUNCH_GAP_US - ${EPOCHREALTIME/[.,]/} ))
  [ "$wait_us" -gt 0 ] && sleep "$(printf '%d.%06d' $((wait_us / 1000000)) $((wait_us % 1000000)))"
  local again=""
  # A run the restart stopped: its files back, and the note to resume it with.
  [ -s "/tmp/ct-prereset-$id.resume" ] ||
    worker_put_back "$id" "$(pool_what "$id")" "/tmp/ct-prereset-$id.resume" "$RUNS/$id.sid" >/dev/null
  [ -s "/tmp/ct-prereset-$id.resume" ] && again=", picking up its cut-off conversation"
  pool_bag "$id"
  case $? in
    0) ;;
    3) return 1 ;;   # waits for more tails (pool_hold_tails)
    *) echo "  [$id] skipped: no clue due on it ($(bag_rule "$id")): it awaits its preamble, or its listed clues have no published text"; return 1 ;;
  esac
  pool_mark
  # A conversation that began with a cold solve keeps its fill, and has it
  # checked, however much of the grid its edits filled in.
  # A bag's hints give the answers its puzzles lack (clue_bag.py takes only a light sent back to be solved
  # again); such a puzzle on its own is solved like any other.
  if [ "$WAVE_WHAT" = Annotate ] && [ ! -s "$RUNS/$id.bag" ] &&
     { [ "$(worker_kind "$RUNS/$id.sid")" = solve ] || needs_solve "$id"; }; then
    again="$again, solving it first"
    fill="$RUNS/$id.fill"
  fi
  prompt="${POOL_TMPL//@RULE@/$(bag_rule "$id")}"
  prompt="${prompt//@PATH@/$pfile}"
  prompt="${prompt//@/$id}"
  [ -s "$RUNS/$id.bag" ] && prompt=$(bag_prompt "$RUNS/$id.bag" "$id")
  # The run leaves its status in a file too, for a shell that re-execed while
  # it ran and so cannot wait for it (pool_reap).
  rm -f "/tmp/ct-prereset-$id".{rc,apply,look,asked}
  # A solving run applies its own fill when it ends (worker_apply: the applier's check, ~10 s and more
  # of python, with the second look inside it), here in its own subshell and not in the pool's
  # shell; its git steps hold the index lock (restore_puzzle, worker_withdraw). The status goes in a
  # file, written before the .rc one, and solve_applied acts on it: the queue and the ledgers stay with
  # the pool's shell. A run that failed is not applied (handle_failed_run keeps its fill as it did).
  { run_claude "$id" "$prompt" "$fill"; rc=$?
    if [ "$rc" -eq 0 ] && [ "$DRY_RUN" != 1 ]; then
      applied=0
      [ -z "$fill" ] || { pool_apply_fill "$id"; applied=$?; echo "$applied" >"/tmp/ct-prereset-$id.apply"; }
      [ "$applied" -ne 0 ] || pool_ask_looks "$id"
    fi
    echo "$rc" >"/tmp/ct-prereset-$id.rc"; exit "$rc"; } &
  [ -n "$fill" ] && POOL_SOLVING[$!]=1
  POOL_RUNS[$!]="$id"
  POOL_LAUNCHED_US=${EPOCHREALTIME/[.,]/}
  ROUND_LAUNCHED=$((ROUND_LAUNCHED + 1))
  echo "  [$id] started$again"
}

# The task for a bag (tools/annotate_bag_prompt.md): the ids in bag file $1.
# A shape-rule backfill's bag (pool_bags) is the same session over hinted
# puzzles: the clues its view lists are each puzzle's `flagged` hints, so the
# prompt says first what the per-puzzle backfill prompt says (the field loop
# below): a re-parse of those hints only, nothing else touched.
bag_prompt() {
  local tmpl rule
  tmpl=$(worker_bag_task "$1")
  rule=$(bag_rule "${2:-}")
  if [ "$rule" = blog ]; then
    tmpl="These crosswords are already annotated, and their hints are fine except the clues the bag's view lists under \`blogFlagged\`: for each, the blog the puzzle is written up on marks a definition, type or building blocks that disagree with our hint (shown beside it under \`ourAnnotations\`). For each listed clue solve it fresh from the clue and answer. If the blog is right, write the corrected annotation (the definition, type or blocks, and every hint and walkthrough line that depends on them, in the same voice). If ours is right, do not rewrite it: list it under \"_keep\" with one sentence why ours stands. The blog can be wrong; never copy its wording. Change nothing else in any puzzle. $tmpl"
  elif [ -n "$(bag_field)" ]; then
    tmpl="These crosswords are already annotated, and their hints are fine except that each clue the bag's view lists under \`fieldMissing\` lacks the field \`$rule\`: ${FIELD_WHAT}. Write each listed clue's hint on file again (shown under \`ourAnnotations\`) with that field added: ADDITIVE, so keep its definition, type, wordplay tree, blocks and every other note exactly as they are, and change nothing else in any puzzle. docs/STYLE.md sets the voice. $tmpl"
  elif [ "$rule" != annotate ]; then
    tmpl="These crosswords are already annotated, and their hints are fine except the ones the bag's view lists: each listed clue's hint on file has a wordplay tree that breaks a shape rule (a validator check, not a field to add; this pool drains \`$rule\`, and the bag takes other rules' clues too), and its puzzle's \`flagged\` line in the view names the fault. Redo only those: write a new annotation for each listed clue whose tree has none of those faults (new prose on the same tree is refused), keeping every clue word the old one explained, and change nothing else in any puzzle. $tmpl"
  fi
  printf '%s' "$tmpl"
}

# What a bag of the pool running now works on, as burn_log.py names it: "annotate",
# or the backfill's shape rule (wordplay.<rule>); with a puzzle id $1, that
# puzzle's own rule in the shape sweep (pool_what).
bag_rule() {
  local what rule
  what=$(pool_what "${1:-}")
  [ "$what" = "Re-check against its blog:" ] && { echo blog; return; }
  rule="${what#Backfill }"
  [ "$rule" = "$what" ] && { echo annotate; return; }
  echo "${rule% for}"
}

# Whether the pool running now bags its tails: Annotate, and the shape-rule
# backfills, whose puzzles are hinted with a clue or two on the shape redo list
# (290 puzzles / 317 clues for wordplay.anagramCharade, 11-03): one session each
# paid ~28k tokens of fixed cost for ~3.5k of work. A field backfill (a note or
# a sentence added in place to every clue) is not a tail's work and runs alone.
# The fields a bag backfills, one clue at a time (the validator warns clue by clue what it lacks:
# annotate_check.field_due). Not messages: its warning is the puzzle's (a preamble device), which a
# session must see whole. Not spelling.unsaid, wordplay.unchecked (never backfilled), nor the derived
# indicators.for and assembly.anagrams.
BAG_FIELDS=" explanation.definitionFit indicators.note blocks.note features explanation.surface "
# The field of the pool running now when it bags, else nothing.
bag_field() {
  local f="${WAVE_WHAT#Backfill }"
  f="${f% for}"
  [ "$f" != "$WAVE_WHAT" ] && [[ $BAG_FIELDS == *" $f "* ]] && echo "$f"
  return 0
}
pool_bags() {
  [ "$DRY_RUN" != 1 ] || return 1
  [ "$WAVE_WHAT" = Annotate ] && return 0
  [ -n "$(bag_field)" ] && return 0
  # The blog re-check: 1-3 clues a puzzle, ~7.3k tokens a clue alone (11-03), bagged like a tail.
  [ "$WAVE_WHAT" = "Re-check against its blog:" ] && return 0
  case "$WAVE_WHAT" in "Backfill wordplay.unchecked for") return 1 ;; "Backfill wordplay."*) return 0 ;; esac
  return 1
}

# Decide whether launching $1 takes other puzzles with it (tools/clue_bag.py):
# a tail puzzle (a few clues missing) shares one session with the next tails in
# the queue, ~30 clues in all, because a session's fixed cost is paid per
# session. The bag is named in $RUNS/<id>.bag, which the worker reads, and its
# other puzzles leave the queue, so nothing launches them again. A conversation
# already under way keeps the bag it began with. Only the pools pool_bags names bag.
# The log line "[id] bag of N puzzles, M clues: <rule>" is burn_log.py's ▶ line.
# Whether $1 is a tail by the index (clue_bag.py --tails), from one python start per window of
# 400 queued ids rather than one per launch: a leader that is no tail bags nothing (bag_of
# returns just [leader]), so the Annotate launcher need not start clue_bag.py (~3 s, serial,
# at every launch: 12-03 it held in-flight at ~14 runs) to learn that. 2 when it is not known yet.
declare -A TAIL_OF=()
pool_is_tail() {
  local id="$1" k
  if [ -z "${TAIL_OF[$id]:-}" ]; then
    pool_ahead tails 400 "$id" tools/low_cpu.sh python3 tools/clue_bag.py --tails || return 2
    # A failed read is a tail's: clue_bag.py decides, and the next puzzle's launch asks again.
    [ "$AHEAD_RC" = 0 ] || { TAIL_OF[$id]=1; return 0; }
    for k in "${AHEAD_WIN[@]}"; do TAIL_OF[$k]=0; done
    while read -r k; do [ -n "$k" ] && TAIL_OF[$k]=1; done <<<"$AHEAD_OUT"
  fi
  [ "${TAIL_OF[$id]:-1}" = 1 ]
}
pool_bag() {
  local id="$1" m ids due="" size held=0
  pool_bags || return 0
  if [ ! -s "$RUNS/$id.sid" ]; then
    rm -f "$RUNS/$id.bag"
    [ -s "/tmp/ct-prereset-$id.resume" ] && return 0
    [ "$(bag_rule)" != annotate ] || pool_is_tail "$id" || return 0
    # A shape-rule bag fills from every listed puzzle, not just this rule's queue (clue_bag.py --any-listed).
    local any=()
    # A shape bag shrinks to the free slots, this one among them: a bag of 30
    # clues when the whole list left is 30 holds one slot while the rest idle
    # (11-03 11:33-11:49, one bag of 30 puzzles at width 14). Not Annotate's: its
    # whole puzzles fill the other slots.
    local free=$(( ${wide:-1} - $(pool_live) ))
    [ "$free" -ge 1 ] || free=1
    # Annotate's holds a bag of a few clues back for more (--hold, exit 3); the tails waiting
    # come first among this leader's candidates.
    case "$(bag_rule)" in
      annotate) any=(--hold) ;;
      blog) any=(--blog --spread "$free") ;;
      "$(bag_field)") any=(--field --spread "$free") ;;
      *) any=(--any-listed --spread "$free") ;;
    esac
    ids=$(printf '%s\n' ${POOL_WAITING[@]+"${POOL_WAITING[@]}"} "${queue[@]:$((at + 1))}" | cloud_unleased |
      python3 tools/clue_bag.py --due ${any[@]+"${any[@]}"} "$RUNS" "$id") || held=$?
    if [ "$held" = 3 ]; then
      pool_hold_tails "$ids"
      return 3
    fi
    [ "$held" = 0 ] || return 0
    # One puzzle's tail on its own is still a bag for every kind but Annotate (a whole puzzle
    # is its own session's worth): the view, the one write and the one check cost far fewer turns
    # than a solo run reading, checking and editing the file (blog re-check, 11-03).
    [ "$(wc -l <<<"$ids")" -gt 1 ] || [ "$(bag_rule)" != annotate ] || return 0
    [ -n "$ids" ] || return 0
    due=$(awk '{n += $2} END {print n + 0}' <<<"$ids")
    # Nothing due on any of them (the leader awaits its preamble, or its listed clues have no
    # published text): a session would only park it again (11-03: nation-3403, listener-93).
    [ "$due" -gt 0 ] || [ "$(bag_rule)" = annotate ] || return 1
    awk '{print $1}' <<<"$ids" >"$RUNS/$id.bag"
    # Every bag gets the same turn budget from its clue count (tools/bag_turns.py).
    python3 tools/bag_turns.py "$due" >"$RUNS/$id.turns"
  fi
  [ -s "$RUNS/$id.bag" ] || return 0
  # The members are no longer queued, or waiting; this puzzle's own place at queue[at] stays.
  pool_unqueue "$RUNS/$id.bag"
  if [ ${#POOL_WAITING[@]} -gt 0 ]; then
    mapfile -t POOL_WAITING < <(printf '%s\n' "${POOL_WAITING[@]}" | grep -vxFf "$RUNS/$id.bag")
  fi
  size=$(( $(wc -l <"$RUNS/$id.bag") ))
  echo "  [$id] bag of $size puzzles${due:+, $due clues}: $(bag_rule "$id") — with: $(grep -vxF -- "$id" "$RUNS/$id.bag" | tr '\n' ' ')"
}

# Take the ids listed in file $1 out of the queue past queue[at]. One grep over the whole
# tail, never one per queued id: the queue holds ~50k ids and a fork each took 30 minutes
# per bag on a loaded box (10-17 06:49 to 07:20), during which the pool reaped and
# committed nothing.
pool_unqueue() {
  local rest=("${queue[@]:$((at + 1))}") kept=()
  [ ${#rest[@]} -eq 0 ] || mapfile -t kept < <(printf '%s\n' "${rest[@]}" | grep -vxFf "$1")
  queue=("${queue[@]:0:$((at + 1))}" ${kept[@]+"${kept[@]}"})
}

# A bag too small to be worth a session while whole puzzles are queued (clue_bag.py --hold),
# as its "<id> <clues>" lines: its puzzles leave the queue and wait in POOL_WAITING, so none
# of them asks again. The launch goes on to the next id; queue[at] is the leader's own.
pool_hold_tails() {
  local f id
  local -A have=()
  f=$(mktemp "${TMPDIR:-/tmp}/ct-prereset-wait.XXXXXX") || return 0
  awk '{print $1}' <<<"$1" >"$f"
  for id in ${POOL_WAITING[@]+"${POOL_WAITING[@]}"}; do have[$id]=1; done
  while read -r id; do
    [ -n "${have[$id]:-}" ] || POOL_WAITING+=("$id")
  done <"$f"
  pool_unqueue "$f"
  rm -f "$f"
  echo "  [${queue[$at]}] skipped: $(awk '{n += $2} END {print n + 0}' <<<"$1") clues on $(grep -c . <<<"$1") tails wait for more"
}

# With nothing else queued that may start here (cloud_next) there is no whole puzzle to wait behind: the waiting
# tails are queued again, and their bag launches whatever it holds. True when it queued any.
pool_release_tails() {
  [ ${#POOL_WAITING[@]} -gt 0 ] || return 1
  cloud_next
  [ $? = 1 ] || return 1
  echo "--- nothing else is queued: the ${#POOL_WAITING[@]} waiting tails run now ---"
  queue+=("${POOL_WAITING[@]}")
  POOL_WAITING=()
}

# Whether an adopted run has ended: its status file is written, or it is gone
# (or a zombie) without one, which pool_reap counts as a failure.
pool_adopted_done() {
  [ -s "/tmp/ct-prereset-${POOL_RUNS[$1]}.rc" ] && return 0
  kill -0 "$1" 2>/dev/null || return 0
  case "$(ps -o stat= -p "$1" 2>/dev/null)" in Z*) return 0 ;; esac
  return 1
}

# Whether pid $1 of POOL_RUNS has ended. A landing or a run says so in its last file; one without it was killed.
pool_over() {
  local f="/tmp/ct-prereset-${POOL_RUNS[$1]}"
  if [ -n "${POOL_ADOPTED[$1]:-}" ]; then pool_adopted_done "$1"; return; fi
  if [ -n "${POOL_LANDING[$1]:-}" ]; then f+=.land; else f+=.rc; fi
  [ -s "$f" ] || ! kill -0 "$1" 2>/dev/null
}
# The status run $1 left, into POOL_RC: 1 when it left none.
POOL_RC=""
pool_rc() {   # id
  POOL_RC=""
  [ ! -s "/tmp/ct-prereset-$1.rc" ] || read -r POOL_RC <"/tmp/ct-prereset-$1.rc"
  case "$POOL_RC" in ''|*[!0-9]*) POOL_RC=1 ;; esac
}
# Whether another landing may start its checks. One that waits for its turn to commit (on_commit_turn) holds no
# lane: with the lanes all in that line, the next ones' checks began only when the turn was over (12-24). Up to
# three times the lanes are under way in all.
pool_lane_free() {
  local p busy=0
  [ ${#POOL_LANDING[@]} -lt $((POOL_LANES * 3)) ] || return 1
  for p in "${!POOL_LANDING[@]}"; do [ -e "/tmp/ct-prereset-${POOL_RUNS[$p]}.land.turn" ] || busy=$((busy + 1)); done
  for p in "${!POOL_CLOUD[@]}"; do   # a cloud result still being applied
    [ -n "${POOL_LANDING[$p]:-}" ] || [ -e "/tmp/ct-prereset-${POOL_RUNS[$p]}.rc" ] || busy=$((busy + 1))
  done
  [ "$busy" -lt "$POOL_LANES" ]
}
on_commit_turn() { [ -z "$POOL_LANDER" ] || : >"/tmp/ct-prereset-$POOL_LANDER.land.turn"; }
# The next of POOL_RUNS pool_reap can do something about now: a landing that ended, a run that failed, or, with a
# lane free, the run that finished first. The others that finished wait where they are, their .rc file kept.
pool_finished() {
  local p id first="" first_rc
  for p in "${!POOL_RUNS[@]}"; do
    pool_over "$p" || continue
    [ -z "${POOL_LANDING[$p]:-}" ] || { echo "$p"; return; }
    id="${POOL_RUNS[$p]}"
    pool_rc "$id"
    [ "$POOL_RC" = 0 ] || pool_turn_limited "$id" || { echo "$p"; return; }
    [ "$POOL_LAND_HOLD" = 0 ] && pool_lane_free || continue
    [ -z "$first" ] || [ "/tmp/ct-prereset-$id.rc" -ot "$first_rc" ] || continue
    first=$p first_rc="/tmp/ct-prereset-$id.rc"
  done
  [ -z "$first" ] || echo "$first"
}

# Wait until something ends, and see to it: a finished run goes to its landing, a failed one is noted for a
# retry, a landing hands back what it did. Returns too when a session ended and no lane is free for it:
# its slot is; and after POOL_TURN_SECS, whatever ends or not: the loop has other work than what ends here.
pool_reap() {
  local pid id rc p before since=${EPOCHREALTIME/[.,]/}
  local -a mine
  before=$(pool_live)
  while :; do
    # What ended is found by looking, never by wait's word: bash forgets a child it has cleaned out of its
    # job table, and an adopted run is no child of this shell's to wait for.
    pid=$(pool_finished)
    [ -z "$pid" ] || break
    pool_mark
    [ "$(pool_live)" -ge "$before" ] || return
    reload_due && return
    ! pool_ahead_over || return
    [ $(( ${EPOCHREALTIME/[.,]/} - since )) -lt $(( POOL_TURN_SECS * 1000000 )) ] || return
    mine=()
    for p in "${!POOL_RUNS[@]}"; do
      [ -n "${POOL_ADOPTED[$p]:-}" ] || pool_over "$p" || mine+=("$p")
    done
    # Everything ended and waits for the tree to move: run_pool's.
    [ ${#mine[@]} -gt 0 ] || [ ${#POOL_ADOPTED[@]} -gt 0 ] || return
    # An adopted run's end is looked for every POOL_POLL_SECS, as is a run's step that is no end (its
    # session over, its second look to come): a sleep is waited for beside the rest.
    { [ -n "$POOL_NAP" ] && kill -0 "$POOL_NAP" 2>/dev/null; } || { sleep "$POOL_POLL_SECS" >/dev/null 2>&1 9>&- & POOL_NAP=$!; }
    mine+=("$POOL_NAP")
    for p in "${!AHEAD_PID[@]}"; do ! pool_ahead_going "$p" || mine+=("${AHEAD_PID[$p]}"); done
    wait -n -p pid "${mine[@]}" 2>/dev/null
    # No pid: a USR1 (or HUP) ended the wait, and reload_due sends it back to run_pool (reload_burn), or
    # one finished between the look and the wait, and the next look finds it.
    [ -n "${pid:-}" ] || reload_due || sleep 1
  done
  pool_mark
  id="${POOL_RUNS[$pid]}"
  if [ -n "${POOL_LANDING[$pid]:-}" ]; then pool_landed "$pid"; return; fi
  pool_rc "$id"
  rc=$POOL_RC
  unset "POOL_RUNS[$pid]" "POOL_ADOPTED[$pid]" "POOL_ENDED[$pid]" "POOL_CLOUD[$pid]"
  pool_cold_forget "$id"
  rm -f "/tmp/ct-prereset-$id.rc"
  POOL_DONE=$((POOL_DONE + 1))
  if [ -n "${POOL_SOLVING[$pid]:-}" ]; then
    unset "POOL_SOLVING[$pid]"
    # Cut off, most likely by a lockout, before its fill went in: requeued to
    # resume that conversation, its fill as it left it.
    if [ "$rc" -ne 0 ] && [ -z "$(git --no-optional-locks status --porcelain -- "$(puzzle_spec "$id")")" ]; then
      handle_failed_run "$id" "$(pool_what "$id")" && WAVE_FAILED_IDS+=("$id")
      return
    fi
    solve_applied "$id" || return
  fi
  if [ "$rc" -eq 0 ]; then
    # The run's closing words are a one-line sign-off (tools/annotate_prompt.md); the outcome
    # is the commit line of its landing, and a withdrawal or failure says its own reason.
    pool_land "$id" "$(pool_what "$id")" run
  else
    handle_failed_run "$id" "$(pool_what "$id")" && WAVE_FAILED_IDS+=("$id")
  fi
}

# Land finished run $1 in the background: an entry of POOL_RUNS until pool_landed has its outcome, so its puzzles
# count as in flight (a re-plan, the cloud lane, the cap of twice the width). What it says is kept for then, so
# the log's lines of one landing stay together.
pool_land() {   # id what mode (POOL_LANDING's words)
  local f="/tmp/ct-prereset-$1.land"
  if [ "$DRY_RUN" = 1 ]; then echo "  would commit $2 $1"; return 0; fi
  rm -f "$f" "$f".{out,fix,tmp,base,turn}
  git rev-parse HEAD >"$f.base"
  pool_mark
  ( pool_land_job "$@" ) >"$f.out" 2>&1 &
  POOL_RUNS[$!]="$1"
  POOL_LANDING[$!]="$3"
}
pool_land_job() {   # id what mode
  local f="/tmp/ct-prereset-$1.land" rc
  POOL_LANDER="$1"
  WORKER_TURN_LIMIT=""
  WORKER_ASKED="/tmp/ct-prereset-$1.asked"
  case "$3" in turn*) WORKER_TURN_LIMIT=1 ;; esac
  finish_puzzle "$1" "$2"; rc=$?
  # Whole or not there: without it the landing counts as killed.
  printf '%s\n' "$rc" "$WORKER_BAG_AGAIN" "$WORKER_BAG_REQUEUE" >"$f.tmp" && mv "$f.tmp" "$f"
}
# A landing that ended: its log lines, and what it asks of the queue. One that was killed is landed once more, less
# what it had committed (worker_land_rest); killed again, its conversation is resumed like a cut-off run's.
pool_landed() {   # pid
  local id="${POOL_RUNS[$1]}" mode="${POOL_LANDING[$1]}" what rc="" again="" requeue="" a base
  local f="/tmp/ct-prereset-$id.land"
  what=$(pool_what "$id")
  unset "POOL_RUNS[$1]" "POOL_LANDING[$1]"
  [ ! -s "$f.out" ] || cat "$f.out"
  if [ -s "$f" ]; then
    { read -r rc; read -r again; read -r requeue; } <"$f"
    rm -f "$f" "$f".{out,fix,tmp,base,turn} "/tmp/ct-prereset-$id.asked"
    for a in $again; do pool_cold_forget "$a"; done
    finished_puzzle "$id" "$what" "$rc" "$again" "$requeue"
    # A bag out of turns is a failure of the wave as well, judged now that what it finished is in.
    case "$mode" in turn*) [ "$rc" = 3 ] || WAVE_FAILED_IDS+=("$id") ;; esac
    return 0
  fi
  base=$(cat "$f.base" 2>/dev/null)
  rm -f "$f".{out,fix,tmp,base,turn}
  if ! worker_land_rest "$id" "$RUNS/$id.sid" "$base"; then
    echo "  [$id] its landing was stopped after its last commit"
  elif [ "${mode% again}" = "$mode" ]; then
    echo "  [$id] its landing was stopped part way: landing the rest again"
    pool_land "$id" "$what" "$mode again"
  else
    alert "the pre-reset backfill's landing of $id was stopped part way twice, so its conversation is resumed instead: see .prereset.debug.log."
    worker_failed "$id" "$what" "/tmp/ct-prereset-$id.resume" "$RUNS/$id.sid" "were stopped from outside" || true
    queue=("${queue[@]:0:$at}" "$id" "${queue[@]:$at}")
  fi
}

# Let every run in flight finish and land, then sync.
pool_drain() {
  POOL_HOLD=1
  POOL_LAND_HOLD=0
  while [ ${#POOL_RUNS[@]} -gt 0 ]; do pool_reap; done
  POOL_HOLD=0
  sync_wave
  POOL_SYNCED_US=${EPOCHREALTIME/[.,]/}
  ledger_tick
}

# What decides the queue's order, apart from the puzzles: the planner's ordering files, the hand
# requests, the hold list and the shell that applies the order. A reload makes the re-plan due early
# only when this moved; otherwise the queue, carried across it, keeps the order until the hourly
# re-plan, which is also when new puzzle data is read, reload or none. Deliberately not all the code
# the planner reaches: that is ~270 files, and nearly every reload touched one.
pool_plan_key() {
  local f files=()
  for f in prereset_plan.py indicator_cover.py solutions_wanted.py clue_bag.py failed_inputs.py shape_queue.py \
           showcase.py data/burn_requests.json data/cold_hold.tsv; do
    files+=("tools/$f")
  done
  { git --no-optional-locks ls-tree HEAD -- "${files[@]}" 2>/dev/null; declare -f pool_replan pool_plan_mismatch; } | cksum
}
pool_plan_due() { [ "$(pool_plan_key)" = "$POOL_PLAN_KEY" ] || POOL_REPLAN_DUE=1; }
# The re-plan, bounded. It reads the backlog again and re-sorts queue[at..] in
# a background subshell (which runs functions, as `timeout` cannot), while this
# shell keeps the pool topped up at the width already in force and lands what
# finishes. Past POOL_PLAN_SECS the subshell and everything under it are killed
# and the queue keeps its order: 10-14 17:23-17:38 a re-plan sat on
# .git/ct-rows.sqlite writes with swap full while nothing was launched, and the
# pool drained from 17 runs to 0. sqlite rolls a killed writer back.
POOL_PLAN_SECS="${POOL_PLAN_SECS:-600}"
POOL_PLAN_POLL="${POOL_PLAN_POLL:-1}"
pool_replan() {
  local f pid id t0 waited p why planner_s key
  local -A held=() pending=() placed=()
  local rest=()
  f=$(mktemp "${TMPDIR:-/tmp}/ct-prereset-plan.XXXXXX") || return
  POOL_LAND_HOLD=0  # the tree moves once this is over: what finishes meanwhile is landed
  # A USR1 waits (reload_due) for the plan to end: an exec now would orphan the planner, and a plan
  # killed for a reload was minutes of CPU thrown away and begun again (12-24: 15 of 26).
  POOL_PLAN_BUSY=1
  key=$(pool_plan_key)  # of the tree the planner reads: it does not move until the plan is over
  printf '%s\n' "${queue[@]:$at}" >"$f.in"
  : >"$f.new"
  t0=${EPOCHREALTIME/[.,]/}
  (
    # The planner's soft deadline (tools/budget.py), well inside the kill: a
    # cold row cache (new wordplay code, a grown corpus) is made a batch at a
    # time, each stored, and what it cannot finish by then the plan goes
    # without (prereset_plan.best_effort); the next re-plan resumes off the
    # stored rows rather than starting again.
    export CT_DEADLINE=$(( t0 / 1000000 + POOL_PLAN_SECS * 7 / 10 ))
    export CT_ROW_TIMES=1  # each row cache says how many rows it held and made (tools/row_cache.py)
    # The kill below is only looked at between this shell's loop turns, and a
    # turn can take minutes (a launch that waits out memory pressure). So the
    # planner's own python calls carry a hard timeout of what is left of the
    # budget, whatever this shell is doing; a timed-out planner exits 124 and its
    # output is discarded.
    plan_left() { local n=$(( POOL_PLAN_SECS - (${EPOCHREALTIME/[.,]/} - t0) / 1000000 )); echo $(( n > 1 ? n : 1 )); }
    unset UNIT_MORE
    # Seconds of each stage, said at the end: a re-plan over its limit then names the one that took it.
    local stages="" stage_us=$t0
    plan_stage() {
      local now=${EPOCHREALTIME/[.,]/}
      stages+="${stages:+, }$1 $(( (now - stage_us) / 1000000 ))s"; stage_us=$now
    }
    # A run lasts days: the backlog is read again, so a puzzle filed or made
    # eligible since the run started joins the queue. An id still queued or in
    # flight is not added again. One this run already finished is, when the
    # backlog holds it again: --backlog reads every file written since the
    # index (prereset_plan.fresh_rows), so a puzzle annotated here reads as
    # annotated and a failed one stays out through the ledger, until its
    # puzzle is repaired (10-14: quiptic-71/166/230/321, repaired after their
    # runs failed, waited for the next run).
    if [ "$POOL_PLANNED" = 1 ]; then
      for id in "${queue[@]:$at}" "${POOL_RUNS[@]}" $(cat "$RUNS"/*.bag 2>/dev/null) $(cloud_ids) ${POOL_WAITING[@]+"${POOL_WAITING[@]}"}; do held[$id]=1; done
      mapfile -t blocked < <(python3 tools/failed_inputs.py skipped annotate solve)
      plan_stage "failures on record"
      # Half of what is left at most: a slow backlog costs this re-plan its new ids, never the order.
      printf '%s\n' "${!held[@]}" >"$f.held"
      CT_PLAN_QUEUED="$f.held" CT_PLAN_HELD="$f.why" timeout -k 5 $(( $(plan_left) / 2 + 1 )) python3 tools/prereset_plan.py --backlog \
        "${blocked[0]:-}" "${blocked[1]:-}" >"$f.back" 2>/dev/null
      why=$?
      [ "$why" = 0 ] || echo "re-plan: the backlog read exited $why, so no new id joins this time" >&2
      # Every unhinted puzzle it left out, by the reason (prereset_plan.left_out).
      [ ! -s "$f.why" ] || cat "$f.why" >&2
      for id in $(cat "$f.back"); do
        [ -n "${held[$id]:-}" ] || { held[$id]=1; echo "$id"; }
      done >"$f.new"
      cat "$f.new" >>"$f.in"
      plan_stage backlog
    fi
    # Queued ids still waiting on a solution reread leave the queue here (they come back through --backlog once
    # their edition is read); the lockout's requeued/resumed runs and the hand requests stay. If the check fails,
    # nothing is dropped and the queue keeps what it had.
    if timeout -k 5 "$(plan_left)" python3 tools/prereset_plan.py --waiting "$requeued$resumed" <"$f.in" >"$f.wait" 2>/dev/null; then
      grep -vxFf "$f.wait" "$f.in" >"$f.in2" || true
      [ -s "$f.wait" ] && mv "$f.in2" "$f.in"
    else
      : >"$f.wait"
    fi
    rm -f "$f.in2"
    plan_stage "waiting on a reread"
    CT_PLAN_EARLY="$f.early" timeout -k 5 "$(plan_left)" \
      python3 tools/prereset_plan.py --cover-first "$requeued$resumed" <"$f.in" >"$f.out"
    echo "$?" >"$f.rc"
    plan_stage order
    echo "re-plan stages: $stages" >&2
    # The planner's own time, apart from what this shell did while it ran.
    echo $(( (${EPOCHREALTIME/[.,]/} - t0) / 1000000 )) >"$f.secs"
    touch "$f.done"
  ) &
  pid=$!
  echo "--- re-planning the queue in the background (up to ${POOL_PLAN_SECS}s), ${#POOL_RUNS[@]} in flight ---"
  pool_topup  # before the deadline check: a slow turn must not leave the free slots empty for the whole re-plan
  while kill -0 "$pid" 2>/dev/null; do
    waited=$(( (${EPOCHREALTIME/[.,]/} - t0) / 1000000 ))
    if [ "$waited" -ge "$POOL_PLAN_SECS" ]; then
      pool_kill_tree "$pid"
      echo "--- re-plan still running after ${waited}s: stopped, the queue keeps its order ---"
      break
    fi
    cloud_tick 0
    pool_topup
    # Not past the budget: the turn must come back round to the check above. Nor past an order that
    # is ready: the pool launches off the old one until it is taken.
    while [ ! -e "$f.done" ] && [ $(( (${EPOCHREALTIME/[.,]/} - t0) / 1000000 )) -lt "$POOL_PLAN_SECS" ] &&
          p=$(pool_finished) && [ -n "$p" ]; do pool_reap; done
    sleep "$POOL_PLAN_POLL"
  done
  wait "$pid" 2>/dev/null
  # A planner stopped at its limit, here or by its own timeout, may have worked the order out
  # already, all but the indicator cover (prereset_plan._early): that order is taken.
  if [ -s "$f.early" ] && [ "$(cat "$f.rc" 2>/dev/null)" != 0 ]; then
    mv "$f.early" "$f.out"
    echo 0 >"$f.rc"
    touch "$f.done"
    echo "--- the planner was stopped: its order from before the indicator cover is taken ---"
  fi
  if [ -e "$f.done" ]; then
    held=()
    for id in "${queue[@]:$at}" "${POOL_RUNS[@]}" $(cat "$RUNS"/*.bag 2>/dev/null) $(cloud_ids) ${POOL_WAITING[@]+"${POOL_WAITING[@]}"}; do held[$id]=1; done
    while read -r id; do
      [ -n "$id" ] && [ -z "${held[$id]:-}" ] && { held[$id]=1; queue+=("$id"); }
    done <"$f.new"
    # The order counts when it holds the same ids as went in, each once: a
    # queue can hold an id twice and the planner lists it once. It is cut to
    # what is still unlaunched (runs started meanwhile came off the front in
    # the old order), each id once, and anything else still queued keeps its
    # place after it. Any other outcome is logged with its reason.
    waited=$(( (${EPOCHREALTIME/[.,]/} - t0) / 1000000 ))
    planner_s=$(cat "$f.secs" 2>/dev/null || echo "?")
    why=$(pool_plan_mismatch "$f.in" "$f.out" "$(cat "$f.rc" 2>/dev/null)")
    if [ -z "$why" ]; then
      for id in "${queue[@]:$at}"; do pending[$id]=1; done
      while read -r id; do
        [ -n "$id" ] && [ -n "${pending[$id]:-}" ] && [ -z "${placed[$id]:-}" ] &&
          { placed[$id]=1; rest+=("$id"); }
      done <"$f.out"
      # Ids waiting on a reread are not put back after the order: they leave the queue.
      while read -r id; do [ -n "$id" ] && placed[$id]=1; done <"$f.wait"
      for id in "${queue[@]:$at}"; do
        [ -n "${placed[$id]:-}" ] || { placed[$id]=1; rest+=("$id"); }
      done
      queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"})
      POOL_PLAN_KEY=$key
      echo "--- re-plan done in ${waited}s (planner ${planner_s}s): order taken, $(grep -c . "$f.wait" 2>/dev/null || true) waiting on a reread left the queue, next ${queue[*]:$at:5} ---"
    else
      echo "--- re-plan done in ${waited}s (planner ${planner_s}s) but discarded, the queue keeps its order: $why ---"
    fi
    CLOUD_ASK_US=0   # whose the new ones are, a hand request among them, is asked at once
  fi
  rm -f "$f" "$f.in" "$f.wait" "$f.new" "$f.out" "$f.done" "$f.rc" "$f.secs" "$f.back" "$f.held" "$f.why" "$f.early" "$f.early.tmp"
  POOL_PLAN_BUSY=""
}
# The held ids leave the queue in one go when the hold or its release list changes (owner 12-10: the
# cold hold left ~3,000 held ids in the queue, which the launch skipped one at a time until the hourly
# re-plan). The signature is the
# release state file (solutions_wanted.refresh writes it) and the three files that hold the rules (the
# hold list tools/data/cold_hold.tsv among them); a start
# or a reload leaves it empty, so the first tick after either drops what the hold now keeps. The drop is
# the re-plan's own (`prereset_plan.py --waiting`), run in the background beside the pool; the lockout's
# requeued runs and the hand requests stay. The ids come back through --backlog when the hold lifts.
POOL_HELD_SIG=""         # the hold's signature the queue was last cleaned for
POOL_HELD_PID=""         # the background drop in flight
POOL_HELD_F=""           # its files' prefix
POOL_HELD_NEW_SIG=""     # the signature it was started for
POOL_HELD_CHECK_US=0     # when the signature was last read
POOL_HELD_SECS="${POOL_HELD_SECS:-20}"  # how often
COLD_STATE_FILE=""       # solutions_wanted.state_path(), read once
pool_held_sig() {
  [ -n "$COLD_STATE_FILE" ] || COLD_STATE_FILE=$(python3 -c 'import sys; sys.path.insert(0, "tools"); import solutions_wanted; print(solutions_wanted.state_path())' 2>/dev/null) || COLD_STATE_FILE=none
  printf '%s:%s' "$(stat -c %Y:%s "$COLD_STATE_FILE" 2>/dev/null)" \
    "$(git --no-optional-locks rev-parse HEAD:tools/solutions_wanted.py HEAD:tools/prereset_plan.py HEAD:tools/data/cold_hold.tsv 2>/dev/null | tr '\n' :)"
}
pool_held_tick() {
  [ "$DRY_RUN" = 1 ] && return 0
  local now=${EPOCHREALTIME/[.,]/} sig id n gone_n rest=() ok=0
  local -A gone=()
  if [ -n "$POOL_HELD_PID" ]; then
    kill -0 "$POOL_HELD_PID" 2>/dev/null && return 0
    wait "$POOL_HELD_PID" 2>/dev/null && [ -e "$POOL_HELD_F.done" ] && ok=1
    POOL_HELD_PID=""
    POOL_HELD_SIG=$POOL_HELD_NEW_SIG
    if [ "$ok" = 1 ]; then
      # A conversation that began with a solve, or a finished fill, still finishes (pool_launch's guard).
      while read -r id; do
        [ -n "$id" ] || continue
        [ -s "$RUNS/$id.fill" ] && continue
        [ -s "$RUNS/$id.sid" ] && [ "$(worker_kind "$RUNS/$id.sid")" = solve ] && continue
        gone[$id]=1
      done <"$POOL_HELD_F.out"
      if [ ${#gone[@]} -gt 0 ]; then
        n=$(( ${#queue[@]} - at ))
        for id in "${queue[@]:$at}"; do [ -n "${gone[$id]:-}" ] || rest+=("$id"); done
        queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"})
        gone_n=$(( n - ${#rest[@]} ))
        echo "--- the hold or its release list changed: $gone_n of $n queued ids dropped at once (held, or awaiting a reread), ${#rest[@]} left ---"
      fi
    else
      echo "--- the held ids could not be listed; the launch skips them one at a time until the next change ---"
    fi
    rm -f "$POOL_HELD_F" "$POOL_HELD_F.in" "$POOL_HELD_F.out" "$POOL_HELD_F.done"
    return 0
  fi
  [ "$at" -lt "${#queue[@]}" ] || return 0
  [ $(( now - POOL_HELD_CHECK_US )) -ge $(( POOL_HELD_SECS * 1000000 )) ] || return 0
  POOL_HELD_CHECK_US=$now
  sig=$(pool_held_sig)
  [ "$sig" != "$POOL_HELD_SIG" ] || return 0
  COLD_HELD=() COLD_HELD_AT=()   # the launch's window answers were for the old list
  LAUNCH_CHECK=() LAUNCH_PATH=()
  pool_ahead_drop cold
  POOL_HELD_F=$(mktemp "${TMPDIR:-/tmp}/ct-prereset-held.XXXXXX") || return 0
  POOL_HELD_NEW_SIG=$sig
  printf '%s\n' "${queue[@]:$at}" >"$POOL_HELD_F.in"
  ( timeout -k 5 "$POOL_PLAN_SECS" python3 tools/prereset_plan.py --waiting "$requeued$resumed" \
      <"$POOL_HELD_F.in" >"$POOL_HELD_F.out" 2>/dev/null && touch "$POOL_HELD_F.done" ) 9>&- &
  POOL_HELD_PID=$!
}
# Why a re-plan's output cannot replace the queue, or nothing when it can:
# the planner failed, or the ids out are not the ids in (each counted once).
pool_plan_mismatch() {
  local missing extra
  case "$3" in
    0) ;;
    '') echo "the planner left no exit status"; return ;;
    *) echo "the planner exited $3"; return ;;
  esac
  missing=$(comm -23 <(sort -u "$1") <(sort -u "$2"))
  extra=$(comm -13 <(sort -u "$1") <(sort -u "$2"))
  [ -z "$missing$extra" ] && return
  echo "$(printf '%s' "$missing" | grep -c .) ids in went missing (${missing:0:200}), $(printf '%s' "$extra" | grep -c .) not queued came out (${extra:0:200})" | tr '\n' ' '
}
# Kill a process and everything under it, the parent first so it starts nothing new.
pool_kill_tree() {
  local kids p n
  # Stopped first, and looked at only once it is: a process still running starts a child between the
  # list of its children and the TERM, and that child, an orphan after, is never found (a planner
  # abandoned just as it started its sleep left it for 2000s: run 50857234299). Its TERM waits for the CONT.
  kill -STOP "$1" 2>/dev/null
  for n in 1 2 3 4 5 6 7 8 9 10; do
    case "$(ps -o stat= -p "$1" 2>/dev/null)" in T*|"") break ;; esac
    sleep 0.05
  done
  kids=$(ps -o pid= --ppid "$1" 2>/dev/null)
  kill "$1" 2>/dev/null
  kill -CONT "$1" 2>/dev/null
  for p in $kids; do pool_kill_tree "$p"; done
  # A python under load can sit on the TERM (or a timeout wrapper wait on it):
  # 11-04 re-plans ran 855-1142s on a 600s limit. Whatever is left is killed.
  ( sleep 5; kill -KILL "$1" $kids 2>/dev/null ) >/dev/null 2>&1 &
}
# While a re-plan runs: free slots filled up to the width already in force.
# Not at the first plan (no width yet), past the deadline, or once a run failed
# this interval while the weekly meter is at EXHAUSTED: after_wave stops the
# run then. A failure below it is the puzzle's own, so the pool goes on. It used
# to stop at any failure, and a re-plan lasts up to POOL_PLAN_SECS: 10-15 the
# pool sank from 7 runs to 2 through one, at a planned width of 6-8.
pool_topup_room() {
  local w
  [ ${#WAVE_FAILED_IDS[@]} -eq 0 ] && return 0
  w=$(weekly_read) || return 1
  awk -v n="$w" -v e="$EXHAUSTED" 'BEGIN{exit !(n != "" && n < e)}'
}
# A tail pool (a field or shape backfill, the blog re-check) that Annotate's spent week
# left behind: whether the weekly meter has room again, i.e. whether the main queue
# (redo tails lead it, prereset_plan.py) should have the slots. Asked once a
# POOL_YIELD_SECS: a read is a request the bridge's sampler loses. An unread meter, the
# deadline or a pause answer no, so a window still spent behaves as it always did.
# Sets POOL_YIELD_PCT.
pool_yield_due() {
  local now=${EPOCHREALTIME/[.,]/} w
  [ -n "${POOL_PHASE:-}" ] && [ "$POOL_PHASE" != annotate ] || return 1
  [ $(( now - POOL_YIELD_CHECK_US )) -ge $(( POOL_YIELD_SECS * 1000000 )) ] || return 1
  POOL_YIELD_CHECK_US=$now
  past_deadline && return 1
  w=$(weekly_read) || return 1
  awk -v n="$w" -v e="$EXHAUSTED" 'BEGIN{exit !(n != "" && n < e)}' || return 1
  POOL_YIELD_PCT=$w
}
POOL_HOLD=0          # 1 while the pool drains or stops: nothing new starts
# Whether runs are in flight and every task stalls on memory (PSI full avg10 over
# mem_pressure.HOT_PSI): nothing new starts then, for as long as it lasts. pool_launch's own
# wait gives up after POOL_PSI_MAX_SECS and launched into a room that had stopped (12-04). With
# nothing in flight the pressure is not ours to end, and that bounded wait is all there is.
pool_pressed() {
  [ ${#POOL_RUNS[@]} -gt 0 ] &&
    awk -v max="${POOL_PSI_HOT:-10}" '/^full/ { split($2, a, "="); hot = a[2] > max } END { exit !hot }' /proc/pressure/memory 2>/dev/null
}
pool_topup() {
  [ "$POOL_HOLD" = 1 ] && return
  footprint_hold
  case "${wide:-}" in ''|*[!0-9]*) return ;; esac
  while pool_room &&
        pool_topup_room && ! past_deadline && ! pool_pressed; do
    pool_launch "${queue[$at]}"
    [ $? -ne 2 ] || break   # held for memory, or its reads are not in
    at=$((at + 1))
  done
}
# Start an interval: the meters it is measured from, the width to keep in
# flight, and (annotate pools) the queue re-planned so the indicator cover
# shrinks as annotations land.
pool_interval_start() {
  WAVE_FAILED_IDS=()
  LAUNCH_CHECK=() LAUNCH_PATH=()   # read again: a puzzle repaired since is no longer refused
  POOL_DONE=0
  # The order is tools/prereset_plan.py --cover-first's (head_of_queue), which
  # re-sorts the whole of queue[at..], so what the re-read appends takes its
  # date's place. Cut-off puzzles stay first. An order that does not hold the
  # ids sent, each once, leaves the queue as it was and logs why. A dry run
  # plans once. The re-plan takes
  # minutes on a loaded machine, so it runs at most once per POOL_SYNC_SECS,
  # not at every checkpoint, and bounded, the pool kept topped up meanwhile
  # (pool_replan).
  if [ "$POOL_REORDER" = 1 ] && [ "$at" -lt "${#queue[@]}" ] &&
     { [ $(( ${EPOCHREALTIME/[.,]/} - POOL_REPLANNED_US )) -ge $(( POOL_SYNC_SECS * 1000000 )) ] ||
       { [ "$POOL_REPLAN_DUE" = 1 ] &&
         [ $(( ${EPOCHREALTIME/[.,]/} - POOL_REPLANNED_US )) -ge $(( POOL_REPLAN_MIN_SECS * 1000000 )) ]; }; } &&
     { [ "$DRY_RUN" = 0 ] || [ "$POOL_PLANNED" = 0 ]; }; then
    POOL_REPLANNED_US=${EPOCHREALTIME/[.,]/}
    POOL_REPLAN_DUE=0
    pool_replan
    POOL_PLANNED=1
  fi
  # Read after the re-plan, which can take longer than a window has
  # left on a loaded machine: the width launched is the one for now.
  POOL_BEFORE=$(weekly_read || echo 0)
  set_width
  pool_mark
  POOL_RUN_US=0
  POOL_STARTED_US=$POOL_MARK_US
  echo "--- pool of $wide: ${#POOL_RUNS[@]} in flight ($(pool_live) running), $(( ${#queue[@]} - at )) queued$(cloud_share)${queue[$at]:+, next ${queue[*]:$at:3}} ---"
  [ "$POOL_FOOT_SHORT" != closed ] || pool_say_closed   # a line of the pool says the burn is at work
}

# End the interval: after_wave logs the meter and decides on its failures, and
# the next interval starts.
# Returns non-zero when the caller should stop.
pool_checkpoint() {
  local elapsed hours avg
  pool_mark
  elapsed=$(( POOL_MARK_US - POOL_STARTED_US ))
  hours=$(awk -v e="$elapsed" 'BEGIN{printf "%.3f", e / 3.6e9}')
  avg=$(awk -v r="$POOL_RUN_US" -v e="$elapsed" 'BEGIN{printf "%.2f", (e > 0 ? r / e : 0)}')
  after_wave "$POOL_BEFORE" "$hours" "$avg" "${#WAVE_FAILED_IDS[@]}" "$wide" ||
    return 1
  worker_sweep_scratch
  POOL_SPAN_RUNS=$avg
  pool_interval_start
  POOL_SPAN_RUNS=
}

# Run the pool over queue[at..] until it is spent.
#   $1   commit message prefix, e.g. "Annotate"
#   $2   the prompt, with every @ standing for the puzzle id and every
#        @PATH@ for its file (tools/puzzle_paths.py)
#   $3   1 to re-plan the queue's order at every checkpoint
# Returns non-zero when the run should stop: the deadline, or after_wave said so.
# Either way no new run starts and the ones in flight finish and are handled.
# Each burn checkpoint measures its own annotate cost (owner 10-20, "hill climb on the
# cost"): one ledger row for the window since the last, and the wake rule over the
# ledger (tools/annotate_ledger.py). Code only, no model call. Detached, niced and
# time-boxed so it can neither hold the pool nor fail the burn.
ledger_tick() {
  [ "$DRY_RUN" = 1 ] && return 0
  ( setsid nice -n 19 timeout 600 python3 "$REPO/tools/annotate_ledger.py" record \
      </dev/null >>"${CT_MAIN_CHECKOUT:-$REPO}/.prereset.debug.log" 2>&1 & ) 2>/dev/null || true
  # A new GitHub security alert wakes the room (owner 10-23); the script gates itself
  # to once an hour. Same detached, niced, time-boxed shape.
  ( setsid nice -n 19 timeout 120 python3 "$REPO/tools/security_alert_watch.py" \
      </dev/null >>"${CT_MAIN_CHECKOUT:-$REPO}/.prereset.debug.log" 2>&1 & ) 2>/dev/null || true
  # The OCR machine reads its re-read requests off the shared drive; also once an hour.
  ( setsid nice -n 19 timeout 120 python3 "$REPO/tools/share_reread_requests.py" \
      </dev/null >>"${CT_MAIN_CHECKOUT:-$REPO}/.prereset.debug.log" 2>&1 & ) 2>/dev/null || true
}

# --- the second look's side lane ----------------------------------------------
# The blind second look at PUBLISHED puzzles' definition lights (tools/second_look.py,
# memory cryptic-definition-second-look.md) runs alongside the main queue, not behind
# it: a backlog of many thousands never reaches a last stage. At most LOOK_WIDTH jobs
# (3) run at once as children of this shell, outside POOL_RUNS, so they take none of
# the annotate slots and change nothing of the queue's order. Each tick of run_pool's
# loop (look_tick) tops the lane up and commits the batch; nothing launches while
# the switch file (`second_look.py --switch`) is absent, the pool is stopping or
# past the deadline or paused, the planner's width is 0, the weekly meter is spent
# (the same EXHAUSTED the pool stops on), memory is pressed, or calls have been
# failing (a spent window shows as failed calls: the lane rests 15 min). A job is a
# look (a published puzzle keeps its answers, only `looked` and flags are written,
# worker_lane_job) or the re-solve of a flagged light with its answer in place
# (worker_resolve_flagged). Its state is files in $LOOK_DIR (.run pid, .done, .fail),
# so a re-exec adopts the jobs in flight with nothing carried. Looks are committed
# LOOK_BATCH at a time (worker_commit_looks: one commit, one push).
# A look job is a BAG: about 41 lights of several published puzzles, one `claude` call
# (the picker's --bags; one marker set a puzzle, all with the job's pid, so the picker
# never hands a puzzle out twice and look_live counts the bag once). A failed call is
# one failure for the three-failures rest, however many puzzles were in the bag.
LOOK_DIR="$RUNS/look"
mkdir -p "$LOOK_DIR"
[ -n "$REEXEC_STATE" ] || rm -f "$LOOK_DIR"/*   # a re-exec adopts its jobs; a start has none
LOOK_WIDTH="${CT_SECOND_LOOK_LANE:-3}"
LOOK_BATCH="${CT_SECOND_LOOK_BATCH:-20}"
LOOK_QUEUE=()        # the next jobs, "look:ID" or "resolve:ID"
LOOK_SWITCH=""       # second_look.py --switch, read once
LOOK_PAUSE_US=0      # no launch before this (failed calls, nothing left, no index)
LOOK_ROOM_US=0       # when the weekly meter was last read for the lane
LOOK_ROOM=0          # 1 while it has room
LOOK_RESOLVE_US=0    # when the flagged lights were last asked for
LOOK_LOOKED=0        # puzzles committed this burn
look_rest() { LOOK_PAUSE_US=$(( ${EPOCHREALTIME/[.,]/} + $1 * 1000000 )); }
# Running jobs: a .run file holds the pid of its child (empty just after the launch).
# A pid that is gone without the job ending (killed) is a failure.
# A bag job holds one .run a puzzle, all with its one pid: it counts once. An old-style
# job (one puzzle, one pid) is the same case, which is how a re-exec adopts either.
look_live() {
  local f p n=0
  local -A seen=()
  for f in "$LOOK_DIR"/*.run; do
    [ -e "$f" ] || continue
    p=$(cat "$f" 2>/dev/null)
    if [ -z "$p" ]; then
      [ -e "$f" ] && n=$((n + 1))   # just launched, its pid not yet written
    elif kill -0 "$p" 2>/dev/null && [[ "$(ps -o stat= -p "$p" 2>/dev/null)" != Z* ]]; then
      [ -n "${seen[$p]:-}" ] || n=$((n + 1))
      seen[$p]=1
    elif [ -e "$f" ]; then   # gone with its marker left: killed. One that ended took it away itself.
      echo 1 >"${f%.run}.fail"
      rm -f "$f"
    fi
  done
  echo "$n"
}
look_marked() {   # the ids with any marker, which the picker skips
  local f
  for f in "$LOOK_DIR"/*.run "$LOOK_DIR"/*.done "$LOOK_DIR"/*.fail; do
    [ -e "$f" ] && { f=${f##*/}; echo "${f%.*}"; }
  done | sort -u
}
# Commit the looks that are done: when LOOK_BATCH are waiting or one has waited 10 min
# (or $1 is force). Not a failure of the burn when it fails: the files are put back.
look_flush() {
  local f id force="${1:-}"
  local -a ids=()
  for f in "$LOOK_DIR"/*.done; do
    [ -e "$f" ] && { f=${f##*/}; ids+=("${f%.done}"); }
  done
  [ "${#ids[@]}" -gt 0 ] || return 0
  if [ "$force" != force ] && [ "${#ids[@]}" -lt "$LOOK_BATCH" ] &&
     [ -z "$(find "$LOOK_DIR" -name '*.done' -mmin +10 2>/dev/null | head -1)" ]; then
    return 0
  fi
  worker_commit_looks "${ids[@]}" || true
  for id in "${ids[@]}"; do rm -f "$LOOK_DIR/$id.done"; done
  LOOK_LOOKED=$((LOOK_LOOKED + ${#ids[@]}))
  echo "second look: ${#ids[@]} puzzles committed ($LOOK_LOOKED this burn, $(look_live) in flight)"
}
# Whether the lane may start another job now.
look_may_launch() {
  local now=${EPOCHREALTIME/[.,]/} w
  [ "$POOL_HOLD" = 0 ] && [ -e "$LOOK_SWITCH" ] || return 1
  [ "$now" -ge "$LOOK_PAUSE_US" ] || return 1
  case "${wide:-}" in ''|*[!0-9]*|0) return 1 ;; esac
  past_deadline && return 1
  pool_pressed && return 1
  # Calls failing: three failed in 10 min is a spent window or a dead login. Rest, and let
  # those puzzles be picked again after. A failed bag is ONE failed call: its first
  # puzzle's .fail holds `3`, the others' `3b` (not counted, but cleared with it).
  if [ "$(find "$LOOK_DIR" -name '*.fail' -mmin -10 -exec grep -l '^3$' {} + 2>/dev/null | wc -l)" -ge 3 ]; then
    echo "second look: three calls failed in 10 min (a spent window?): resting 15 min"
    find "$LOOK_DIR" -name '*.fail' -exec grep -l '^3' {} + 2>/dev/null | xargs -r rm -f
    look_rest 900
    return 1
  fi
  # The weekly meter, read at most every POOL_YIELD_SECS (a read is a request the sampler loses).
  if [ $(( now - LOOK_ROOM_US )) -ge $(( POOL_YIELD_SECS * 1000000 )) ]; then
    LOOK_ROOM_US=$now
    w=$(weekly_read) && awk -v n="$w" -v e="$EXHAUSTED" 'BEGIN{exit !(n != "" && n < e)}' && LOOK_ROOM=1 || LOOK_ROOM=0
  fi
  [ "$LOOK_ROOM" = 1 ]
}
# Fill the queue: flagged lights to solve again first (a few), then the picker's
# next puzzles. 1 when there is nothing to start (the lane rests).
look_refill() {
  local id now=${EPOCHREALTIME/[.,]/} marked picked
  marked=$(look_marked)
  if [ $(( now - LOOK_RESOLVE_US )) -ge $(( 600 * 1000000 )) ]; then
    LOOK_RESOLVE_US=$now
    for id in $(python3 tools/resolve_flagged.py --ids $(( 3 + $(wc -w <<<"$marked") )) 2>/dev/null); do
      grep -qxF "$id" <<<"$marked" || LOOK_QUEUE+=("resolve:$id")
    done
  fi
  if [ ${#LOOK_QUEUE[@]} -eq 0 ]; then
    # shellcheck disable=SC2086  # ids, one word each
    # One bag a line, about 41 lights of several puzzles: one job, one call.
    if ! picked=$(python3 tools/prereset_plan.py --second-look "$LOOK_WIDTH" --bags $marked); then
      alert "$WORKER_JOB: the second look's picker failed (its message is in the log above), so the lane rests an hour. Most likely there is no puzzles/index.json in this tree."
      look_rest 3600
      return 1
    fi
    while read -r bag; do
      [ -z "$bag" ] || LOOK_QUEUE+=("look:${bag// /,}")
    done <<<"$picked"
  fi
  # Nothing left to look at: the lane is free for every flagged puzzle, not three per ten minutes.
  if [ ${#LOOK_QUEUE[@]} -eq 0 ]; then
    for id in $(python3 tools/resolve_flagged.py --ids $(( 30 + $(wc -w <<<"$marked") )) 2>/dev/null); do
      grep -qxF "$id" <<<"$marked" || LOOK_QUEUE+=("resolve:$id")
    done
  fi
  [ ${#LOOK_QUEUE[@]} -gt 0 ] && return 0
  echo "second look: nothing left to look at or solve again; the lane rests an hour"
  look_rest 3600
  return 1
}
# One round of the lane, from run_pool's loop: commit what is done, then top up.
look_tick() {
  [ "$DRY_RUN" = 1 ] && return 0
  local job ids id
  look_flush
  [ -n "$LOOK_SWITCH" ] || LOOK_SWITCH=$(python3 tools/second_look.py --switch 2>/dev/null) || LOOK_SWITCH=""
  [ -n "$LOOK_SWITCH" ] && [ -e "$LOOK_SWITCH" ] || return 0
  while [ "$(look_live)" -lt "$LOOK_WIDTH" ] && look_may_launch; do
    [ ${#LOOK_QUEUE[@]} -gt 0 ] || look_refill || break
    job=${LOOK_QUEUE[0]}
    LOOK_QUEUE=("${LOOK_QUEUE[@]:1}")
    ids=${job#*:}   # a bag's puzzle ids, comma-separated; a re-solve's one id (a marker each)
    for id in ${ids//,/ }; do : >"$LOOK_DIR/$id.run"; done
    ( worker_lane_job "$ids" "${job%%:*}" "$LOOK_DIR" ) &   # it writes its pid into each .run
  done
}
# The burn is ending: the jobs in flight finish, their looks are committed. Before
# anything stages the whole tree (the republish), which would carry a half-done one.
look_drain() {
  [ "$DRY_RUN" = 1 ] && return 0
  LOOK_PAUSE_US=$(( ${EPOCHREALTIME/[.,]/} + 86400 * 1000000 ))
  while [ "$(look_live)" -gt 0 ]; do sleep 5; done
  look_flush force
}

# The wit flags asked again (tools/reflag.py): one low-priority process beside the pool, a few
# minutes' calls a launch, at most one launch a minute, while its switch file exists and the pool
# itself may launch. It writes only its own ledger, outside git, so there is nothing to
# commit or drain; its lock makes a launch while one runs (a re-exec) a no-op.
REFLAG_SWITCH=""     # reflag.py switch, read once
REFLAG_US=0          # when it was last launched
reflag_tick() {
  [ "$DRY_RUN" = 1 ] && return 0
  local now=${EPOCHREALTIME/[.,]/}
  [ $(( now - REFLAG_US )) -ge 60000000 ] || return 0
  REFLAG_US=$now
  [ -n "$REFLAG_SWITCH" ] || REFLAG_SWITCH=$(python3 tools/reflag.py switch 2>/dev/null) || REFLAG_SWITCH=""
  [ -n "$REFLAG_SWITCH" ] && [ -e "$REFLAG_SWITCH" ] && [ "$POOL_HOLD" = 0 ] || return 0
  case "${wide:-}" in ''|*[!0-9]*|0) return 0 ;; esac
  past_deadline && return 0
  pool_pressed && return 0
  python3 tools/reflag.py run --calls 40 --width "${FOOT_LANE:-${CT_REFLAG_WIDTH:-2}}" >/dev/null 2>&1 &
}

# A machine with a small footprint (tools/footprint.py) keeps no page images of a session that
# can no longer be resumed: a pass every 5 min, in the background. It does nothing when off.
TRIM_US=0
# Its ceiling on runs (tools/footprint.py; 0 while the disk is under the floor, and outside the machine's hours)
# holds `wide` between the planner's looks, and the side lanes run one each. Nothing changes when off.
FOOT_LANE=""
footprint_hold() {
  local cap="" why="" hand=""
  [ ! -f tools/footprint.py ] || read -r cap why hand < <(python3 tools/footprint.py burn 2>/dev/null)
  case "$cap" in
    ''|*[!0-9]*) FOOT_LANE=""; LOOK_WIDTH="${CT_SECOND_LOOK_LANE:-3}"; return 0 ;;
  esac
  FOOT_LANE=1 LOOK_WIDTH=1
  case "${wide:-}" in ''|*[!0-9]*) return 0 ;; esac
  # The floor's 0 is no planner's width, so it does not stand until the next checkpoint (12-24: a dip kept the
  # pool at 0 for 10 minutes, a re-plan among them): over the floor again, the width is asked for at once. So it is
  # when the hours open.
  if [ "$why" = closed ]; then
    POOL_FOOT_HAND=${hand:-1}
    if [ "$POOL_FOOT_SHORT" != closed ]; then POOL_FOOT_SHORT=closed; pool_say_closed; fi
  elif [ "$cap" = 0 ]; then
    [ "$POOL_FOOT_SHORT" = 1 ] || echo "--- the disk is under its free-space floor: no run starts until it is over it ---"
    POOL_FOOT_SHORT=1
  elif [ "$POOL_FOOT_SHORT" != 0 ]; then
    POOL_FOOT_SHORT=0
    set_width
    echo "--- pool of $wide: ${#POOL_RUNS[@]} in flight ($(pool_live) running), $(( ${#queue[@]} - at )) queued$(cloud_share) ---"
  fi
  [ "$wide" -le "$cap" ] || wide=$cap
}
# In the words of the nap at width 0, which the lane's status reads (tools/burn_log.py).
pool_say_closed() { echo "--- paused: outside this machine's hours, hand requests aside; the cloud lane goes on ---"; }
# Whether a hand request may start here now, outside the machine's hours: the first queued one is brought to
# queue[at]. The list is the planner's (prereset_plan.REQUESTS); what of it is done is not in the queue.
hand_next() {
  local id i
  local -A asked=()
  [ "$WAVE_WHAT" = Annotate ] && [ "${WIDE_PACE:-0}" -gt 0 ] || return 1
  while read -r id; do asked[$id]=1; done < <(grep -oE '"[^" ]+"' "${BURN_REQUESTS:-tools/data/burn_requests.json}" 2>/dev/null | tr -d '"')
  for (( i = at; i < ${#queue[@]}; i++ )); do
    id=${queue[$i]}
    [ -n "${asked[$id]:-}" ] && [ ! -e "$CLOUD_DIR/lease/$id" ] || continue
    [ "$i" = "$at" ] || queue=("${queue[@]:0:$at}" "$id" "${queue[@]:$at:$((i - at))}" "${queue[@]:$((i + 1))}")
    return 0
  done
  return 1
}
# Whether one run more may start here, queue[at] being the one. The width bounds the runs RUNNING: a finished run
# waiting for a landing lane, and a landing, hold no claude session, so they hold no slot. Up to twice the width may
# be held in all, so a long backlog of landings still stops the launching. What came home from the cloud is held to
# a number of its own (CLOUD_HOLD_MAX), so it never takes the place of a run here.
pool_room() {
  local most=$wide
  [ "$POOL_FOOT_SHORT" != closed ] || most=$POOL_FOOT_HAND
  [ $((${#POOL_RUNS[@]} - ${#POOL_CLOUD[@]})) -lt $((most * 2)) ] && [ "$(pool_live)" -lt "$most" ] || return 1
  if [ "$POOL_FOOT_SHORT" = closed ]; then hand_next; else cloud_next; fi
}
# Whether the pool goes on taking its turns with nothing in flight, not napping: what is queued waits for the cloud,
# or the width is 0 for this machine's sake alone (its hours; its disk or memory while the cloud lane may send).
pool_waits() {
  [ "$at" -lt "${#queue[@]}" ] || return 1
  if [ "$wide" -gt 0 ]; then ! cloud_next; else [ "$POOL_FOOT_SHORT" = closed ] || cloud_open; fi
}
trim_tick() {
  [ "$DRY_RUN" = 1 ] && return 0
  local now=${EPOCHREALTIME/[.,]/}
  [ $(( now - TRIM_US )) -ge 300000000 ] || return 0
  TRIM_US=$now
  [ ! -f tools/transcript_prune.py ] || nice -n 19 python3 tools/transcript_prune.py --finished </dev/null 9>&- &
}

# The nap at width 0, POOL_CHECK_SECS long, ended early by what the pool can go on with: a reload, a result
# home from the cloud, or the disk over its floor again. Not where the pool has turns to take (pool_waits).
pool_nap() {
  local until=$(( EPOCHSECONDS + POOL_CHECK_SECS )) dir
  while [ "$EPOCHSECONDS" -lt "$until" ]; do
    ! reload_due || return 0
    if [ "$WAVE_WHAT" = Annotate ] && [ "$DRY_RUN" != 1 ]; then
      for dir in "$CLOUD_DIR"/in/*/; do [ ! -s "$dir/base" ] || return 0; done
    fi
    [ "$POOL_FOOT_SHORT" = 0 ] || [ "$(python3 tools/footprint.py burn 2>/dev/null)" = 0 ] || return 0
    sleep "$POOL_TURN_SECS"
  done
}
pool_sync_due() {
  [ $(( ${EPOCHREALTIME/[.,]/} - POOL_SYNCED_US )) -ge $(( POOL_SYNC_SECS * 1000000 )) ]
}
run_pool() {
  local stop=0 yield_why n
  if [ "$POOL_RESUMING" = 1 ]; then
    # Re-execed mid-pool: the pool's state, its runs in flight among it, is the
    # shell's before the exec.
    POOL_RESUMING=0
  else
    WAVE_WHAT="$1" POOL_TMPL="$2" POOL_REORDER="${3:-0}" POOL_PLANNED=0 POOL_WAITING=()
    resumed_first
    pool_interval_start
  fi
  while :; do
    log_pipe_check
    if [ "$stop" = 0 ] && past_deadline; then
      if [ -e "$PRERESET_PAUSE" ]; then echo "paused ($PRERESET_PAUSE) — stopping"; elif usage_held; then echo "held to save usage ($USAGE_HOLD) — stopping"; else echo "deadline reached — stopping"; fi
      weekly_read >/dev/null
      stop=1
      POOL_HOLD=1
    fi
    # Annotate ended on a spent week and a reset has since given room: the runs in flight
    # finish, nothing new starts, and the caller goes back to the main queue, read again.
    # A tail pool gives way the same to puzzles or answers that landed since the backlog was read.
    yield_why=""
    if [ "$stop" = 0 ] && [ "${annotate_stopped:-0}" = 1 ] && pool_yield_due; then
      yield_why="weekly window has room again (${POOL_YIELD_PCT}%)"
    elif [ "$stop" = 0 ] && [ "${POOL_PHASE:-annotate}" != annotate ] && pool_new_work_due; then
      yield_why="new puzzles or answers landed"
    fi
    if [ -n "$yield_why" ]; then
      echo "$yield_why — finishing the ${#POOL_RUNS[@]} runs in flight, then back to the main queue"
      POOL_YIELD=1
      stop=1
      POOL_HOLD=1
    fi
    # The tree is to move, or this shell to re-exec: not under a landing. None starts until those under way
    # have ended, seconds for most; runs go on starting.
    POOL_LAND_HOLD=0
    if [ "$stop" = 0 ] && [ ${#POOL_LANDING[@]} -gt 0 ]; then
      if pool_sync_due || [ "$RELOAD_ASKED" = 1 ] || [ "$(shell_sum)" != "$SHELL_SUM" ]; then POOL_LAND_HOLD=1; fi
    elif [ "$stop" = 0 ]; then
      if pool_sync_due; then
        sync_wave
        POOL_SYNCED_US=${EPOCHREALTIME/[.,]/}
        ledger_tick
      fi
      [ "$RELOAD_ASKED" = 1 ] && reload_burn
      # A sync that brought new shell code.
      [ "$(shell_sum)" != "$SHELL_SUM" ] && reexec_self
    fi
    # The Annotate queue is empty with runs still in flight, and puzzles or answers have landed: the
    # free slots take them now, not once the last run ends and the tail phases have been through.
    if [ "$stop" = 0 ] && [ "${POOL_PHASE:-}" = annotate ] && [ "$at" -ge "${#queue[@]}" ] &&
       [ ${#POOL_RUNS[@]} -gt 0 ] && { [ "$POOL_NEW_WORK" = 1 ] || pool_new_work_due; }; then
      if [ ${#POOL_LANDING[@]} -gt 0 ]; then
        POOL_NEW_WORK=1 POOL_LAND_HOLD=1
      else
        POOL_NEW_WORK=0
        sync_wave
        POOL_SYNCED_US=${EPOCHREALTIME/[.,]/}
        work_read
        POOL_PLANNED=1 POOL_REPLANNED_US=$POOL_SYNCED_US
        pool_replan
      fi
    fi
    [ "$stop" != 0 ] || pool_release_tails
    cloud_tick "$stop"   # the cloud lane: its results landed, its batches topped up
    look_tick   # the second look's side lane: its batch committed, its jobs topped up
    reflag_tick   # the wit flags asked again
    trim_tick   # small footprint: finished sessions' page images cut
    footprint_hold
    [ "$stop" = 0 ] && pool_held_tick   # the held ids, off the queue in one go when the hold changes
    # What has ended is landed before anything is started: every free lane, not one a turn.
    for (( n = 0; n < POOL_LANES * 2; n++ )); do [ -n "$(pool_finished)" ] || break; pool_reap; done
    local launched=0 tried=0 launch_rc=0
    while [ "$stop" = 0 ] && pool_room && ! pool_pressed && ! reload_due; do
      # A reload asked (reload_due) is taken at the loop top: 12-10 a long run of skips never got there,
      # and the reload that would have dropped them waited for the skips to end.
      # A pause made during the fill (each launch can wait minutes) stops it here.
      [ "$tried" = 0 ] || ! past_deadline || break
      tried=$((tried + 1))
      # A skip is no launch: it starts nothing, so it neither fills a slot nor counts toward the 8
      # (12-10: with ~3,000 held ids in the queue, 294 skips and 8 starts in 7 minutes, each commit
      # waiting behind 8 skips and each skip a python start). What ended meanwhile is
      # seen to at once (pool_finished), then the loop goes on past the skips.
      pool_launch "${queue[$at]}"; launch_rc=$?
      [ "$launch_rc" -ne 2 ] || break   # held for memory, or its reads are not in: asked again next turn
      if [ "$launch_rc" -eq 0 ]; then
        launched=$((launched + 1))
        at=$((at + 1))
        # What has ended is seen to between launches, not after the pool is full: at a
        # width of 117 the fill took ~20 min (12-03: no commit for 8 min).
        [ "$launched" -lt 8 ] || [ -z "$(pool_finished)" ] || break
      else
        at=$((at + 1))
        [ -z "$(pool_finished)" ] || break
      fi
    done
    if [ ${#POOL_RUNS[@]} -gt 0 ]; then
      pool_reap
      [ "$stop" = 0 ] || continue
      [ ${#WAVE_FAILED_IDS[@]} -eq 0 ] &&
        [ $(( ${EPOCHREALTIME/[.,]/} - POOL_STARTED_US )) -lt $(( POOL_CHECK_SECS * 1000000 )) ] &&
        continue
    elif [ "$launch_rc" = 2 ]; then
      sleep "$POOL_TURN_SECS"   # held for memory with nothing in flight to wait for
      continue
    elif [ "$stop" = 0 ] && pool_waits; then
      # Nothing here to wait for. The turns go on, the cloud lane's among them, and the checkpoints.
      if [ $(( ${EPOCHREALTIME/[.,]/} - POOL_STARTED_US )) -lt $(( POOL_CHECK_SECS * 1000000 )) ]; then
        reload_due || sleep "$POOL_TURN_SECS"
        continue
      fi
    else
      # Nothing in flight and a reload asked (the launch loop above left for it): the loop top takes it.
      [ "$stop" != 0 ] || ! reload_due || continue
      # The last id queued was held back as a tail: the loop top queues the waiting ones.
      [ "$stop" != 0 ] || [ "$at" -lt "${#queue[@]}" ] || [ ${#POOL_WAITING[@]} -eq 0 ] || continue
      # Width 0 with nothing left to checkpoint: nap, then ask for the width again.
      if [ "$stop" = 0 ] && [ "$wide" = 0 ] && [ "$POOL_DONE" = 0 ] &&
         [ "$at" -lt "${#queue[@]}" ]; then
        nap_why=$(python3 tools/prereset_plan.py --why)
        [ "$NAP_SAID" = 1 ] && [ "$nap_why" = "$NAP_WHY" ] ||
          echo "--- paused: ${nap_why:-no run fits right now}; looks again every $(( POOL_CHECK_SECS / 60 )) min ---"
        NAP_SAID=1
        NAP_WHY=$nap_why
        pool_nap
        set_width
        if [ "$wide" != 0 ]; then
          NAP_SAID=0
          # The lane shows the last pool line: replace the stale nap line.
          echo "--- pool of $wide: ${#POOL_RUNS[@]} in flight ($(pool_live) running), $(( ${#queue[@]} - at )) queued$(cloud_share) ---"
        fi
        continue
      fi
      # Nothing in flight and nothing left to start: one last checkpoint for the
      # runs since the previous one.
      [ "$stop" = 0 ] && [ "$POOL_DONE" -gt 0 ] || break
    fi
    pool_checkpoint || { stop=1; POOL_HOLD=1; }
  done
  POOL_HOLD=0
  sync_wave
  POOL_SYNCED_US=${EPOCHREALTIME/[.,]/}
  ledger_tick
  return $stop
}

# --- re-exec onto new shell code ----------------------------------------------
# Bash keeps the functions it parsed at the start, so a sync that moves this
# tree's shell code (this script and what it sources) reaches the burn only
# when it re-execs: at run_pool's loop top, with no landing under way. The exec keeps the
# pid, so the lock, the tree's lease (fd 9), the log's tee and the runs in
# flight all stay; the new shell adopts the runs (POOL_ADOPTED), reading each
# one's end off its status file since it cannot wait for them, and goes on
# with the queue where the old one stopped. Nothing in flight is stopped or
# run again.
# tools/burn_log.py is here too: its filter only restarts on a re-exec, so a change to it
# alone moved the tree but left the old filter warning (11-12 23:40, a fixed false alert).
SHELL_FILES=("$REPO/tools/prereset_backfill.sh" "$REPO/tools/puzzle_worker.sh"
  "$REPO/tools/cloud_lane.sh" "$REPO/tools/claude_session.sh" "$REPO/tools/alert.sh" "$REPO/tools/claude_path.sh"
  "$REPO/tools/burn_log.py")
PRERESET_SELF="$REPO/tools/prereset_backfill.sh"
shell_sum() {
  cat "${SHELL_FILES[@]}" 2>/dev/null </dev/null | cksum
}
SHELL_SUM=$(shell_sum)
# The state the main sequence and run_pool carry across the exec.
REEXEC_VARS=(queue at requeued resumed WAVE_FAILED_IDS WAVE_WHAT POOL_TMPL
  POOL_REORDER POOL_PLANNED POOL_RUNS POOL_SOLVING POOL_CLOUD POOL_ENDED POOL_RUN_US POOL_MARK_US POOL_STARTED_US
  POOL_SYNCED_US SYNC_OK_US POOL_LAUNCHED_US POOL_DONE POOL_REPLANNED_US POOL_PLAN_KEY POOL_BEFORE POOL_FOOT_SHORT POOL_FOOT_HAND wide WIDE_PACE
  resets_in RESET_AT STOP_AT POOL_PHASE fields field_i burn_stopped
  SHAPE_RULE_OF SHAPE_SWEPT ROUND_LAUNCHED BURN_ROUND annotate_stopped POOL_WAITING
  CLOUD_PICKING CLOUD_PICK_PID CLOUD_SKIPPED CLOUD_GATE CLOUD_HOME CLOUD_BACK CLOUD_SAID)
reexec_self() {
  local state="$RUN_LOG.state" err
  # New code that does not parse would kill the burn with its runs in flight.
  if ! err=$(bash -n "$PRERESET_SELF" 2>&1); then
    alert "the pre-reset backfill's tree has shell code that does not parse, so it keeps running the old: $err"
    SHELL_SUM=$(shell_sum)
    return 1
  fi
  declare -p "${REEXEC_VARS[@]}" | sed 's/^declare -/declare -g -/' >"$state" || return 1
  echo "=== shell code moved: re-execing onto $(git rev-parse --short HEAD), adopting ${#POOL_RUNS[@]} runs in flight ==="
  export CT_PRERESET_STATE="$state"
  [ -z "$WATCH_PID" ] || kill "$WATCH_PID" 2>/dev/null  # the new shell starts its own
  [ -z "$POOL_HELD_PID" ] || { pool_kill_tree "$POOL_HELD_PID"; rm -f "$POOL_HELD_F" "$POOL_HELD_F.in" "$POOL_HELD_F.out" "$POOL_HELD_F.done"; POOL_HELD_PID=""; POOL_HELD_SIG=""; }  # the new shell drops the held ids afresh
  shopt -s execfail
  exec "$BASH" -c '. "$0"' "$PRERESET_SELF"
  shopt -u execfail
  unset CT_PRERESET_STATE
  rm -f "$state"
  reload_watch
  alert "the pre-reset backfill could not re-exec onto its new shell code, so it keeps running the old"
  SHELL_SUM=$(shell_sum)
}
# --- hot reload ----------------------------------------------------------------
# owner 10-18: "I hate wait queue cycles... kill hup them." Two triggers, as for
# tools/edition_queue.py (tools/hot_reload.py): `kill -USR1` this shell (the pid
# whose command line is `. "$0"`; HUP too, but track-job starts the burn with
# SIGHUP ignored, which bash cannot trap, so USR1 is the one that works), or the
# watcher below, which every CT_RELOAD_POLL (180s) sees origin/master's tools/
# code differ from the tree's and sends USR1. The burn does not wind down to be reloaded, because
# nothing needs it to: a run is a fresh process off the tree, and the tree
# reaches origin at once instead of at the next hourly sync_wave, and the shell
# code re-execs onto it, adopting the runs in flight. So a reload never stops a
# run, and never exits 75; a HUP during a nap or a re-plan waits for it to end.
# Whether run_pool's loop top has something to do for a USR1: it is where the tree may move, or, with landings
# under way, where it holds the next ones.
reload_due() {
  [ "$RELOAD_ASKED" = 1 ] && [ "$POOL_HOLD" = 0 ] && [ -z "${POOL_PLAN_BUSY:-}" ] &&
    { [ ${#POOL_LANDING[@]} -eq 0 ] || [ "$POOL_LAND_HOLD" = 0 ]; }
}
reload_burn() {
  RELOAD_ASKED=0
  echo "=== reload asked: moving the tree to origin/master, ${#POOL_RUNS[@]} runs in flight stay ==="
  sync_wave
  POOL_SYNCED_US=${EPOCHREALTIME/[.,]/}
  ledger_tick
  # The hold's rules and the queue's order may have moved with the tree: the held ids are dropped again
  # (pool_held_tick), and the queue re-planned if what decides its order moved (pool_plan_due).
  POOL_HELD_SIG=""
  pool_plan_due
  reload_watch
}
reload_watch() {  # one watcher at a time, firing once; reload_burn starts the next
  [ -z "$WATCH_PID" ] || kill "$WATCH_PID" 2>/dev/null
  WATCH_PID=""
  [ "$DRY_RUN" = 1 ] && return 0
  (
    while sleep "${CT_RELOAD_POLL:-180}"; do
      python3 "$REPO/tools/hot_reload.py" check "$REPO" >/dev/null 2>&1 || continue
      kill -USR1 $$
      exit 0
    done
  ) 9>&- &  # not the tree's lease (fd 9): a sleep outliving the burn would hold it
  WATCH_PID=$!
}
# In the new shell: the old one's state, every run in flight adopted.
reexec_load() {
  local p
  eval "$(cat "$1")" || return 1
  rm -f "$1"
  pool_plan_due   # onto new code: the held ids are dropped (POOL_HELD_SIG starts empty); re-planned only if the order's inputs moved
  for p in "${!POOL_RUNS[@]}"; do POOL_ADOPTED[$p]=1; done
  POOL_RESUMING=1
}

# One try at publishing every commit of this tree origin/master lacks, run
# through push_race_retry. Each goes by tools/push_puzzle_commit.sh, which
# replays it onto origin in memory, so the working tree is never touched and
# runs in flight cannot make it fail. A commit that will not replay is skipped
# when origin/master already holds its puzzle files byte for byte (published by
# another path: a hand rebuild, a sibling's merge); any other stops the attempt.
# A commit origin changed other fields of the same puzzle under is re-applied
# onto origin's file by push_puzzle_commit.sh (tools/reapply_annotation.py).
# Commits parked by a stalled sync (sync_wave) are tried first, every time,
# with this tree's current code; a ref is deleted once origin holds them all.
sync_attempt() {
  local ref
  git fetch -q origin master || return
  for ref in $(git for-each-ref --format='%(refname)' refs/prereset-parked/); do
    if publish_commits "$ref" all; then
      git update-ref -d "$ref"
      echo "sync: published the commits parked at ${ref#refs/}" >&2
    fi
  done
  publish_commits HEAD
}
# publish_commits <rev> [all]: push every commit of <rev> origin/master lacks,
# oldest first. Stops at the first that will not publish, or with `all` tries
# the rest and fails at the end.
#
# A batch commit ("Annotate N puzzles: ...") holds several puzzle files. It is
# dropped as already on origin only when EVERY one of its puzzle files matches
# origin's (git diff --quiet over all its paths); one that still differs keeps
# the commit, and push_puzzle_commit.sh publishes the others of it regardless
# of one conflicting (see partial_replay there), so nothing is lost.
#
# A commit the waiting batch holds already (--sync-target) is passed over: each sync offered all of
# them again, one fetch from GitHub each (12-09: 57 commits, 75 s with nothing launching, at each
# of 65 reloads and syncs). The last is still offered, so a batch whose flusher died gets another.
# A batch origin moved under names no sync target until the first offer has replayed it: asked again then.
publish_commits() {
  local c paths failed=0 list last held="" due=""
  list=$(git cherry origin/master "$1" | sed -n 's/^+ //p')
  last=$(tail -n 1 <<<"$list")
  for c in $list; do
    if [ -z "$held" ]; then
      held=$(tools/push_puzzle_commit.sh --sync-target 2>/dev/null) || held=""
      [ "$held" != "$(git rev-parse origin/master)" ] || held=""
      [ -z "$held" ] || due=" $(git cherry "$held" "$1" | sed -n 's/^+ //p' | tr '\n' ' ')"
    fi
    if [ -n "$held" ] && [ "$c" != "$last" ]; then
      case "$due" in *" $c "*) ;; *) continue ;; esac
    fi
    tools/push_puzzle_commit.sh "$c" && continue
    paths=$(git diff-tree --no-commit-id --name-only -r "$c" -- 'puzzles/*.json')
    if [ -n "$paths" ] && git diff --quiet origin/master "$c" -- $paths; then
      echo "sync: dropping $(git log -1 --format='%h %s' "$c") — origin/master already has its puzzle" >&2
      continue
    fi
    # A later commit of the same puzzle on <rev> that origin already holds
    # (a reopen, then the annotation after it, published as one) supersedes it.
    if [ -n "$paths" ] && git diff --quiet origin/master "$1" -- $paths; then
      echo "sync: dropping $(git log -1 --format='%h %s' "$c") — origin/master already has its puzzle as $1 leaves it" >&2
      continue
    fi
    echo "sync: $(git log -1 --format='%h %s' "$c") would not publish to origin/master (see above)" >&2
    [ "${2:-}" = all ] || return 1
    failed=1
  done
  return "$failed"
}

# Move this tree to origin/master once sync_attempt has published everything
# HEAD holds. reset --keep updates only the files that differ between HEAD and
# origin/master, keeps every local edit to the rest, and refuses as a whole,
# touching nothing, when a file it would update has local edits or an untracked
# file sits in its way: a run in flight writing a puzzle origin also changed.
# When it refuses, sync_tree_around_dirty moves HEAD anyway and brings every
# path but those local edits up to date, so one in-flight puzzle origin also
# changed never pins the tree (and the re-exec onto new code) behind. Prints
# git's refusal and returns non-zero only when that fails too.
# The target is origin/master plus the commits push_puzzle_commit.sh is holding
# for its next batched push (--sync-target), so a puzzle published but not yet
# pushed stays in the tree and is not picked up again.
sync_tree() {
  shelve_code_edits || return 1
  local lock out
  SYNC_ONTO=$(tools/push_puzzle_commit.sh --sync-target 2>/dev/null) || SYNC_ONTO=origin/master
  lock=$(git rev-parse --git-path ct-index.lock 2>/dev/null) || lock=""
  # Rewrites the index for seconds: in turn with the runs' stage and commit. The files too, so the move
  # holds the correction tables' lock (tools/sharded_table.py locked): a row a run filed between git's
  # look at a shard and its write would go. Not the merge after it, which takes that lock itself.
  if [ -z "$lock" ]; then
    out=$(git reset -q --keep "$SYNC_ONTO" 2>&1) && { merge_edited_data; return 0; }
  else
    out=$( ( exec 7>"$lock" && flock -w 300 7 && {
      ( [ ! -d tools/data ] || { exec 6<tools/data && flock -w 300 6; } || exit 1
        { git reset -q --keep "$SYNC_ONTO" 2>/dev/null || sync_tree_around_dirty; } 6<&- ) && merge_edited_data
    } ) 2>&1) && { [ -z "$out" ] || printf '%s\n' "$out"; return 0; }
  fi
  printf '%s\n' "$out"
  return 1
}

# The keyed data files the burn edits in its tree (the redo list's shards, the
# source-correction tables: merge=json-keys in .gitattributes) and ships with
# their puzzle's commit are dirty at nearly every sync, so reset --keep and
# sync_tree_around_dirty keep the tree's copy whole and the rows origin added
# never arrive (12-05: 49 live redo rows here, 443 on master). Once the tree has
# moved, each such file is merged per row with origin's, from the version both
# started from (tools/merge_held_rows.py): origin's additions and removals
# arrive, the tree's own edits stay, in the redo list only those of a puzzle whose
# file is still being written. Never fails the move.
merge_edited_data() {
  local p
  local -a edited=()
  while IFS= read -r p; do
    [ "$(git check-attr merge -- "$p" | sed 's/^.*: //')" = json-keys ] && edited+=("$p")
  done < <(git --no-optional-locks diff --name-only HEAD -- tools/data
    git --no-optional-locks ls-files --others --exclude-standard -- tools/data/shape_reannotate) # shards origin removed
  [ "${#edited[@]}" -eq 0 ] || python3 tools/merge_held_rows.py "${edited[@]}" || true
  return 0
}

# reset --keep's refusal, worked around: HEAD, the index and the files move to
# origin/master except the paths origin changed that also hold a local edit (an
# in-flight run's puzzle, an untracked file in the way). Those keep the file as
# it is on disk, over origin's version in the index, so the run's own commit
# lands on top of origin's. Runs with the index lock held.
sync_tree_around_dirty() {
  local tmp changed dirty hold gone keep
  tmp=$(mktemp -d) || return 1
  changed=$tmp/changed dirty=$tmp/dirty hold=$tmp/hold gone=$tmp/gone keep=$tmp/keep
  local onto=${SYNC_ONTO:-origin/master}
  git diff --name-only HEAD "$onto" | sort >"$changed"
  # Only paths origin changed can collide, so the untracked walk is limited to
  # them (the whole-tree `ls-files --others` read the entire checkout per sync).
  { git --no-optional-locks diff --name-only HEAD
    [ -s "$changed" ] && tr '\n' '\0' <"$changed" | xargs -0 git --no-optional-locks --literal-pathspecs ls-files --others --exclude-standard --
  } | sort -u >"$dirty"
  comm -12 "$changed" "$dirty" >"$hold"
  git diff --name-only --diff-filter=D HEAD "$onto" | sort | comm -23 - "$hold" >"$gone"
  comm -23 "$changed" "$hold" | comm -23 - "$gone" >"$keep"
  if git reset -q --soft "$onto" &&
    { [ ! -s "$changed" ] || git reset -q "$onto" --pathspec-from-file="$changed"; } &&
    { [ ! -s "$keep" ] || git checkout-index -f -q --stdin <"$keep"; } &&
    { [ ! -s "$gone" ] || xargs rm -f -- <"$gone"; }; then
    echo "sync: moved to origin/master around $(wc -l <"$hold") in-flight path(s) origin also changed: $(head -3 "$hold" | tr '\n' ' ')" >&2
    rm -rf "$tmp"
    return 0
  fi
  rm -rf "$tmp"
  return 1
}

# True when the working copy of JSON file $1 parses to what HEAD has.
json_unchanged() {
  git show "HEAD:$1" 2>/dev/null | python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1])) != json.load(sys.stdin))' "$1" 2>/dev/null
}

# A run authors its puzzle, the clues-only file its solve removes, and data
# under tools/data/; the worker commits only those (puzzle_worker.sh), so an
# edit a run made to tracked CODE (tools/*.py, say) is neither published nor
# put back. Left in the tree, it makes every sync_tree refuse once origin
# changes the same file, and the burn stops reaching origin (genius-263's
# tools/hidden_messages.py, 10-13). The burn does not publish code: the edit is
# saved as a patch under $PRERESET_SHELF for someone to land with tests, put
# back as HEAD has it, and said out loud. Only files origin/master changed are
# shelved, the ones reset --keep would refuse on. Fails, touching nothing, when
# the patch cannot be written.
shelve_code_edits() {
  local shelf="${PRERESET_SHELF:-$HOME/.cryptic-teacher/design/prereset-code-edits}"
  local -a code layout f
  # A JSON file a run rewrote in another layout (tools/annotation_backlog.json
  # compact, where git stores the json-keys clean layout) is not an edit: same
  # parsed content as HEAD, so it is put back silently, no patch, no alert.
  mapfile -t layout < <(git diff --name-only HEAD -- ':(glob)**/*.json' ':(exclude)puzzles/' ':(exclude)clues_only/' ':(exclude)tools/data/')
  for f in "${layout[@]}"; do
    [ -n "$f" ] && json_unchanged "$f" && under_index_lock git checkout -q HEAD -- "$f"
  done
  mapfile -t code < <(comm -12 \
    <(git diff --name-only HEAD origin/master -- . ':(exclude)puzzles/' ':(exclude)clues_only/' ':(exclude)tools/data/' | sort) \
    <(git diff --name-only HEAD -- . ':(exclude)puzzles/' ':(exclude)clues_only/' ':(exclude)tools/data/' | sort))
  [ ${#code[@]} -gt 0 ] || return 0
  local patch
  patch="$shelf/$(date +%Y%m%d-%H%M%S)-$(git rev-parse --short HEAD).patch"
  mkdir -p "$shelf" && git diff HEAD -- "${code[@]}" >"$patch" && [ -s "$patch" ] || {
    echo "sync: could not save the code edits ${code[*]} to $patch, so they stay and the move waits" >&2
    return 1
  }
  under_index_lock git checkout -q HEAD -- "${code[@]}"
  alert "pre-reset backfill: a run edited code it cannot publish (${code[*]}), which origin/master also changed, so the tree could not move. Saved to $patch and put back as HEAD has it; land it with tests if it is right — commits that need it stay parked until then."
}

# Every shared data file the runs wrote, committed and pushed the way a puzzle
# is, so safe with runs in flight: the corroboration ledger extend_archive.py's
# fetches write, for one. The directory, not a list, so the next such file is
# covered too. Left uncommitted, a ledger origin also moved would make every
# sync_tree refuse. Committed, the keyed ones merge per key on the way to origin
# (.gitattributes, tools/json_merge.py). Published at every checkpoint rather than at the
# republish, so the puzzles already pushed validate on master, and a burn that
# is killed does not lose them to nightly_worktree.sh's reset --hard.
# The source-correction tables are left out (tools/own_rows.py paths): their
# rows ship only in their own puzzle's commit, beside the clue they correct, and
# a run still in flight has filed rows its puzzle file does not hold yet.
#
# Derived tables origin's own jobs regenerate (OWNED_BY_ORIGIN) are left out too:
# a long-lived tree rebuilt them from the inputs it started with, and committing
# them reverted what origin pushed since (ac3108cc360 held 7 such files as of
# 12:31, clobber_guard refused it and every sync failed, 10-19). A run may write
# them for its own reading; they are never published from here. The blog facts
# are now the puzzles/*/*/*.blog sidecars (tools/blog_store.py), outside the
# tools/data/ that publish_shared_data adds, so they are never published here
# either; tools/data/blog_facts/ holds only inputs.sha256.
OWNED_BY_ORIGIN=(tools/data/blog_compare.json tools/data/blog_facts/ tools/data/lexicons/)
publish_shared_data() {
  [ "$DRY_RUN" = 1 ] && return 0
  # A sharded ledger's old one-file form (tools/sharded_table.py SHARDED) is
  # never published: a tree that synced across the split while a run had it
  # modified kept it as a stray, and this step re-added the 1.6 MB file
  # (cd05aba, 11-20). Every row of it is in the shards, so it is removed here.
  # The repair queue's one file (tools/shape_queue.py LEGACY) goes only once its
  # folder is there: before the data move it is still the live list.
  # source_answer_wrong's (12-07) was committed rows and all: a commit still editing it is folded into the
  # shards where it replays (tools/push_puzzle_commit.sh legacy_table_resolve).
  # A run in flight across the split filed rows in the stray that no commit holds: those move to the shards first.
  if [ -f tools/data/source_answer_wrong.json ] && [ -d tools/data/source_answer_wrong ]; then
    python3 tools/legacy_table.py --fold-stray source_answer_wrong || true
  fi
  rm -f tools/data/source_clue_wrong.json tools/data/blog_disagree.json tools/data/source_answer_wrong.json
  [ -d tools/data/shape_reannotate ] && rm -f tools/data/shape_reannotate.json
  # shellcheck disable=SC2046  # one path per line, none with a space
  set -- tools/data/ $(python3 tools/own_rows.py paths | sed 's/^/:(exclude)/') "${OWNED_BY_ORIGIN[@]/#/:(exclude)}"
  [ -n "$(git --no-optional-locks status --porcelain -- "$@")" ] || return 0
  index_lock
  if ! git add -A -- "$@"; then
    git reset -q -- "$@"
    index_unlock
    return 0
  fi
  worker_commit "Shared data from the pre-reset backfill" "$@" || true
}

# Publish what the per-puzzle pushes could not, and bring this tree up to
# origin/master, with runs in flight: nothing here touches a file a run writes.
# Planner and code changes reach the burn this way.
sync_wave() {
  [ "$DRY_RUN" = 1 ] && return 0
  publish_shared_data
  # Nothing generated is worth carrying: the republish step rewrites every one
  # of these files wholesale from the puzzle sources. A stale copy left modified
  # would make sync_tree refuse the first time origin rebuilt the same page.
  #
  # Exclusions, not a list of what to drop, for the reason the republish `add
  # -A` gives: a named list of generated paths is incomplete the day someone
  # adds a generated path. What is excluded is what a run authors, in flight or
  # kept after a cut-off: its puzzle, the clues-only file its solve removes, and
  # shared data under tools/, which publish_shared_data has just committed.
  # A tree-wide checkout holds index.lock for seconds, so a run staging then
  # failed on every retry (genius-177, 10-17): taken in turn with them.
  # Named from `diff --name-only` (fsmonitor-aware), not `checkout -- .`: that read the whole
  # 110k-file index and stat'd the tree on every wave, ~180 MB/min of disk reads.
  local _mod=()
  mapfile -d '' -t _mod < <(git --no-optional-locks diff --name-only -z -- . ':(exclude)puzzles/*.json' ':(exclude)clues_only/' ':(exclude)tools/')
  [ "${#_mod[@]}" -gt 0 ] && under_index_lock git checkout -q -- "${_mod[@]}"
  # The tables origin regenerates are not published from here (OWNED_BY_ORIGIN),
  # so a stale local rebuild is put back as HEAD has it. blog_compare.json stays:
  # the re-check phase reads its `due` list back and rewrites it when it starts.
  # The per-puzzle puzzles/*/*/*.blog sidecars are origin's too: the tree-wide
  # checkout above (it excludes only puzzles/*.json) puts them back as HEAD has them.
  under_index_lock git checkout -q -- tools/data/blog_facts/ tools/data/lexicons/
  # checkout only restores files git is tracking HERE. A generated page for a
  # puzzle this worktree's HEAD predates is untracked, and the moment origin
  # commits that same path, sync_tree refuses to write over it.
  # Only a path origin ADDS can collide, so the untracked walk (the whole-tree `git clean`
  # read the entire checkout per wave, ~20 MB/min) is limited to those, as sync_tree_around_dirty does.
  local _added _stray
  _added="$(mktemp)"
  git --no-optional-locks diff --name-only --diff-filter=A HEAD "${SYNC_ONTO:-origin/master}" |
    grep -vE '^(puzzles/.*[.]json$|clues_only/|tools/)' >"$_added"
  if [ -s "$_added" ]; then
    tr '\n' '\0' <"$_added" | xargs -0 git --no-optional-locks --literal-pathspecs ls-files --others --exclude-standard -- |
      while IFS= read -r _stray; do rm -f -- "$_stray"; done
  fi
  rm -f "$_added"
  local out ref stale_s=$(( (${EPOCHREALTIME/[.,]/} - SYNC_OK_US) / 1000000 ))
  if ! push_race_retry sync_attempt; then
    if [ "$stale_s" -lt "$SYNC_STALL_SECS" ]; then
      alert "pre-reset backfill could not push what its worktree holds onto origin/master, so it stays where it is and runs old code — see .prereset.debug.log."
      return 0
    fi
    # Bounded: past SYNC_STALL_SECS the unpublished commits are parked (kept,
    # and retried by every sync_attempt with the code the tree moves onto) and
    # the tree goes to origin/master, since staying is what keeps it stuck.
    ref="refs/prereset-parked/$(date +%Y%m%d-%H%M%S)"
    git update-ref "$ref" HEAD
    alert "pre-reset backfill has not reached origin/master for $(( stale_s / 60 )) min: parked its $(git cherry origin/master HEAD | grep -c '^+') unpublished commits at ${ref#refs/} (retried at every sync) and moved onto origin/master — see .prereset.debug.log."
  fi
  if out=$(sync_tree 2>&1); then
    SYNC_OK_US=${EPOCHREALTIME/[.,]/}
    SYNC_BEHIND=0
    [ -z "$out" ] || echo "$out"
    echo "sync: tree at $(git rev-parse --short HEAD), ${#POOL_RUNS[@]} runs in flight"
    return 0
  fi
  [ "$stale_s" -ge "$SYNC_STALL_SECS" ] &&
    alert "pre-reset backfill has not reached origin/master for $(( stale_s / 60 )) min (reset refused: $out) — see .prereset.debug.log."
  SYNC_BEHIND=$(( SYNC_BEHIND + 1 ))
  if [ "$SYNC_BEHIND" -ge "$SYNC_BEHIND_MAX" ]; then
    echo "ALERT: tree stuck at $(git rev-parse --short HEAD), $(git rev-list --count HEAD..origin/master) commits behind origin/master for $SYNC_BEHIND syncs in a row, so it runs old code: $out"
  fi
  # With runs in flight a refusal names a puzzle one of them is writing, and the
  # next sync, after it is committed, gets through. With none, nothing will
  # clear it by itself.
  if [ ${#POOL_RUNS[@]} -gt 0 ]; then
    echo "sync: tree stays at $(git rev-parse --short HEAD) until the next sync, ${#POOL_RUNS[@]} runs in flight: $out"
  else
    alert "pre-reset backfill could not move its worktree to origin/master, so it runs old code: $out"
  fi
}

# Record where a pool interval left the meters, and decide whether to go on.
#   $1 weekly percent at its start  $2 hours it took
#   $3 runs in flight on average over it, measured
#   $4 how many runs failed in it  $5 the pool's width at its end
# Returns non-zero when the caller should stop.
#
# The meter line is what tools/prereset_plan.py per_run_rate and slot_weight read.
after_wave() {
  local before="$1" hours="$2" avg="$3" failed="$4" pool="$5" now
  publish_shared_data
  now=$(weekly_read || echo "$before")
  echo "  weekly ${before}% -> ${now}% in ${hours}h at width ${avg} (pool of ${pool}, ended $(date +%s))"
  # Where the weekly meter stood, and when it turns over. The meter reads 0% the
  # instant it does, so a week that landed at 100% and one that landed at 54%
  # look identical the morning after; the landing report above reads this back
  # on the first fire after the reset and says the number out loud (weekly_read
  # records it).
  [ "${failed:-1}" -eq 0 ] && return 0
  # Only the seven-day number gets to end the run. awk -v, never string interpolation: an empty
  # reading spliced into the program is a syntax error, not a missing number.
  if awk -v n="$now" -v e="$EXHAUSTED" 'BEGIN{exit !(n >= e)}'; then
    echo "  weekly window is spent (${now}%) — stopping"
    return 1
  fi
  # Room on the weekly clock: the failure was the puzzle's own.
  drop_failed
  return 0
}

# Drop the puzzles that failed for reasons of their own. Resuming their
# conversations only replays the failure, so the session, the resume note and
# the half-done edit all go; the queue has already walked past them, so this run does not come
# back to them.
# A new annotation is also entered in tools/failed_inputs.py, which keeps it
# out of later runs until its inputs change — and which refuses the entry
# itself when the run's last words were a limit or the network.
drop_failed() {
  local id out rc m ids
  for id in ${WAVE_FAILED_IDS[@]+"${WAVE_FAILED_IDS[@]}"}; do
    ids=$(worker_bag_ids "$RUNS/$id.sid")
    echo "  [$id] failed with the weekly meter below ${EXHAUSTED}% — dropped for this run"
    rm -f "/tmp/ct-prereset-$id.resume"
    if [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ]; then
      # A failure that was ours or the network's (a crash, an API 5xx, a login
      # blip) says nothing about the puzzle, and its conversation is still good:
      # failed_inputs refuses it as transient (exit 3), and then the session is
      # KEPT, so the next start resumes it (worker_put_back) rather than buying
      # the puzzle again (10-12..16: 59 repeat starts were fresh conversations).
      out=$(python3 tools/failed_inputs.py record annotate "$id" --reason \
        "$(grep -v '^[[:space:]]*$' "/tmp/ct-prereset-$id.txt" | tail -8 | tr '\n' ' ')")
      rc=$?
      echo "$out" | sed 's/^/  /'
      if [ "$rc" -eq 3 ]; then
        echo "  [$id] transient failure — its conversation is kept to resume at the next start"
        for m in $ids; do discard_puzzle "$m"; done
        continue
      fi
    fi
    worker_forget "$RUNS/$id.sid"
    [ "$DRY_RUN" = 1 ] && continue
    for m in $ids; do
      discard_puzzle "$m"
      worker_clean "$m"
    done
  done
}

# Validate, commit and push what a finished run produced (tools/puzzle_worker.sh), in this shell. The pool's
# finished runs go through finish_puzzle in a landing and finished_puzzle in the pool's shell (pool_land).
commit_puzzle() {   # id what
  if [ "$DRY_RUN" = 1 ]; then echo "  would commit $2 $1"; return 0; fi
  finish_puzzle "$1" "$2"
  finished_puzzle "$1" "$2" "$?" "$WORKER_BAG_AGAIN" "$WORKER_BAG_REQUEUE"
}
finish_puzzle() {   # id what -> worker_finish's status, with WORKER_BAG_AGAIN and WORKER_BAG_REQUEUE
  WORKER_BAG_AGAIN="" WORKER_BAG_REQUEUE=""
  WORKER_KEEP_CUTOFF_FIX=1 worker_finish "$1" "$2" "$RUNS/$1.sid" "/tmp/ct-prereset-$1.txt"
}
# What that status asks of the queue. A puzzle whose unparsed model answers were reopened is solved again next.
finished_puzzle() {   # id what status again requeue
  local id="$1" what="$2" a
  case "$3" in
    0) # A bag's puzzles whose unparsed answers were reopened are solved again next.
       for a in $4; do
         queue=("${queue[@]:0:$at}" "$a" "${queue[@]:$at}")
         echo "  [$a] its lights sent back are solved next"
       done
       # A bag that hit its turn limit: the puzzles it never reached go back for a fresh bag.
       for a in $5; do
         queue=("${queue[@]:0:$at}" "$a" "${queue[@]:$at}")
       done
       return 0 ;;
    3) # Its validation-fix run was cut off: resumed, like any cut-off run.
       worker_failed "$id" "$what" "/tmp/ct-prereset-$id.resume" "$RUNS/$id.sid" || true
       WAVE_FAILED_IDS+=("$id")
       return 1 ;;
    2) queue=("${queue[@]:0:$at}" "$id" "${queue[@]:$at}")
       echo "  [$id] its lights sent back are solved next"
       return 1 ;;
    *) return 1 ;;
  esac
}

# The shape rules drain as one pool, not one pool each. Each rule's own list,
# less what the bags already took, held 0-7 puzzles (11-03 11:04-11:52: 18 rule
# pools, 8 empty), and the first launch's bag (clue_bag.py --any-listed, 30
# clues) took all of them, so each pool ran one bag at a time: 1.12 runs in
# flight on average against a width of 10.1, with 1,041 puzzles still listed
# across the rules. So the first shape rule's queue is every listed puzzle not
# already in flight, $1's own first, then each rule's in key order, and the
# rules after it this round find nothing left. Each puzzle keeps the rule that
# listed it for its commit line (SHAPE_RULE_OF, pool_what).
shape_widen() {
  local lead="$1" id rule n=0
  local -A have=()
  for id in "${queue[@]:$at}" "${POOL_RUNS[@]}" $(cat "$RUNS"/*.bag 2>/dev/null); do have[$id]=1; done
  while read -r id rule; do
    [ -n "$id" ] && [ -z "${have[$id]:-}" ] || continue
    have[$id]=1
    queue+=("$id")
    SHAPE_RULE_OF[$id]=$rule
    n=$((n + 1))
  done < <(python3 - "$lead" <<'PY'
import json, sys
sys.path.insert(0, "tools")
import shape_queue, clue_bag
lead = sys.argv[1]
listed = clue_bag.pickable_ids()  # not the puzzles awaiting a preamble
backlog = json.load(open("tools/annotation_backlog.json"))
rules = sorted((k for k in backlog if k.startswith("wordplay.") and k != "wordplay.unchecked"),
               key=lambda k: k != lead)
seen = set()
for rule in rules:
    for pid, _ in sorted(backlog[rule].items(), key=lambda kv: kv[1]):
        if pid in listed and pid not in seen:
            seen.add(pid)
            print(pid, rule)
# a puzzle listed only by a detector row (poolGap, nestedContainer, ...) is named by that row's rule,
# not by the lead's: 11-03 12:07 "wasted runs ... from wordplay.delSingle" were 10 such fill-ins
pend = shape_queue.pending()
for pid in sorted(listed - seen):
    why = pend[pid][min(pend[pid])]
    print(pid, "wordplay." + (why.split(":")[0].split(";")[0].strip() or lead.split(".", 1)[-1]))
PY
)
  SHAPE_SWEPT=1
  echo "  $lead: the whole shape list drains in this pool — $n more puzzles from the other rules, $(( ${#queue[@]} - at )) queued"
}

# The Annotate queue, as at the start: tools/prereset_plan.py's backlog().
read_annotate_backlog() {
  local annotate_blocked solve_blocked
  work_read
  echo "un-annotated backlog, newest first: ($(date '+%H:%M'), planning; progress lines follow)"
  { read -r annotate_blocked; read -r solve_blocked; } < <(python3 tools/failed_inputs.py skipped annotate solve)
  queue=($(python3 tools/prereset_plan.py --backlog "$annotate_blocked" "$solve_blocked"))
  at=0
}

if ! command -v claude >/dev/null 2>&1; then
  echo "ERROR: claude CLI not on PATH ($PATH) — nothing to do."
  exit 1
fi

POOL_PHASE="" fields=() field_i=0 burn_stopped=0 annotate_stopped=0
# The shape sweep (shape_widen) and the rounds (the loop below): a shell
# re-execed from code before them starts a round with them at these values.
declare -A SHAPE_RULE_OF=()
SHAPE_SWEPT=0 BURN_ROUND=1
ROUND_LAUNCHED=1  # a round counts as busy until one has launched nothing
if [ -n "$REEXEC_STATE" ]; then
  reexec_load "$REEXEC_STATE" || { alert "the pre-reset backfill re-execed but could not read its state $REEXEC_STATE — stopping; the runs it had in flight resume at the next start."; exit 1; }
  # The width and the queue now, so the human log's restart line comes with a full status.
  wave_width >/dev/null
  echo "--- pool of ${wide:-0}: ${#POOL_RUNS[@]} in flight ($(pool_live) running), $(( ${#queue[@]} - at )) queued$(cloud_share) ---"
  echo "adopted ${#POOL_ADOPTED[@]} runs in flight: ${POOL_RUNS[*]}"
fi
reload_watch
# The start's alone: a re-exec has runs in flight reading the index, and its
# queue already.
if [ -z "$REEXEC_STATE" ]; then
# Incremental: only the files changed since the index was written (a full
# reindex when it is missing). The final one below starts from the deploy's.
echo "pre-wave: bringing the index up to date ($(date '+%H:%M'))"
# A fresh machine has no index and --reindex-changed refuses a local full scan:
# fall back to the deploy's. Its stderr stays in the log.
if [ ! -f puzzles/index.json ] || ! python3 tools/fetch_puzzle.py --reindex-changed >/dev/null; then
  echo "pre-wave: --reindex-changed did not leave an index; trying --reindex-from-deploy"
  python3 tools/fetch_puzzle.py --reindex-from-deploy >/dev/null || echo "pre-wave: --reindex-from-deploy failed" >&2
fi

# Top the queue up from the archives before reading it. A window spent with
# nothing left to annotate wastes exactly as much as a window that stops early,
# and the papers publish four or five a day against a burn that clears far more,
# so the queue empties on its own. tools/extend_archive.py walks each paper
# backwards until the queue is as deep as what the burn annotated in the last
# seven days (and never empty).
#
# Here rather than when the queue runs dry: fetching mid-pool would race the
# reindex the running annotators read through.
#
# Never fatal. A paper being down is a smaller problem than not annotating.
# Through publish_fetched.sh, which commits and pushes what was fetched before
# any annotator starts: an untracked fetched file blocks the sync (sync_tree) the
# moment origin commits the same path.
echo "pre-wave: extending the archives ($(date '+%H:%M'))"
if [ "$DRY_RUN" = 1 ]; then
  python3 tools/extend_archive.py --dry-run || true
else
  tools/publish_fetched.sh python3 tools/extend_archive.py ||
    echo "archive extend failed or its puzzles could not be published — running on what is already on disk"
fi

# --- 1. un-annotated puzzles, and the answerless solved first ---------------
# The queue, its order and what it leaves out are tools/prereset_plan.py's
# backlog(). A puzzle without all its answers is solved cold by the run that
# annotates it (pool_launch): its clues are all a puzzle has to come with. A puzzle
# held as its clues alone is queued too; its solve files its grid.
read_annotate_backlog
fi

# Not "Guardian crossword": the queue spans every series. The puzzle file
# records its own series and publisher.
# The shape re-annotation tier (tools/shape_queue.py) redid puzzles that a field
# or blog backfill run had just been through (14 in 48h): those prompts say
# "change nothing else, do not rewrite existing hints", so the run left the
# clues the puzzle's view lists under `flagged` as they were, their rows stayed
# pending, and the tier bought the puzzle a second time. One run clears both:
# this sentence is the exception, appended to every prompt of that kind.
SHAPE_EXCEPTION=" One exception to that: if python3 tools/annotate_check.py --view @ writes tools/_puzzle_@.json with entries under \`flagged\`, those hints are already marked for a rewrite (a wrongly shaped wordplay tree): write a new annotation for each as the view says, in this same run, so the puzzle is not redone for them later."

ANNOTATE_PROMPT="Annotate the crossword @ in this repo, whose clues and answers are in tools/_puzzle_@.json. Your annotations go in tools/_ann_@.json, which does not exist yet: create it with Write, do not Read it first. Follow tools/annotate_prompt.md exactly (it is your system prompt's appendix; do not open the file), including its Check section, until the check reports clean. Do not commit — the calling script commits."

# The prompt's Reference section, restated from the code that enforces it. Same
# reason daily_update.sh does it: the run should not have to grep for a rule.
python3 "$REPO/tools/build_annotate_prompt.py"

# Rounds: Annotate, the field and shape backfills, the blog re-check, and then
# Annotate again while the deadline is ahead. A burn used to make one pass:
# 11-03 09:2x an Annotate pool that bailed on a bad width (37fb42e60bc, fixed in
# 3eb60373a36) left 35,142 puzzles queued, and the burn spent the rest of the
# week's window on backfill lists a bag or two long, never coming back to them.
while :; do
# Reordered at every checkpoint (pool_interval_start). A stop here still runs
# the backfills below, which stop at once if it was the deadline.
if [ "$POOL_PHASE" = "" ] || [ "$POOL_PHASE" = annotate ]; then
  POOL_PHASE=annotate
  if [ ${#queue[@]} -gt 0 ]; then run_pool "Annotate" "$ANNOTATE_PROMPT" 1 || annotate_stopped=1; fi
  # Read here, so a re-exec in the field backfills keeps the list it was
  # draining.
  fields=($(python3 -c 'import json;print(" ".join(k for k in json.load(open("tools/annotation_backlog.json")) if not k.startswith("_")))'))
  field_i=0
fi

# --- 2. grandfathered-field backfill ------------------------------------------
# Additive only: these puzzles are already annotated and their hints are fine,
# they just predate a field. Anything that rewrites an existing hint here is a
# bug, not an improvement.
#
# The list of fields is read from tools/annotation_backlog.json, so a rule added
# next month is drained by this job without anyone editing it. Fields drain in
# the file's key order, which is BACKLOG_MARKERS order in
# tools/validate_annotations.py (write_backlog writes them so).
for ((; field_i < ${#fields[@]}; field_i++)); do
  field=${fields[$field_i]}
  shape=0
  [[ $field == wordplay.* && $field != wordplay.unchecked ]] && shape=1
  # The shape sweep took every rule's puzzles this round (shape_widen).
  if [ "$shape" = 1 ] && [ "$SHAPE_SWEPT" = 1 ] && [ "$POOL_PHASE" != "$field" ]; then
    echo "($field: drained with the shape sweep this round)"
    continue
  fi
  # A field (not a shape rule) list is what tools/annotation_backlog.json held at
  # the start, re-read at the next start, not by the closing --tighten: a later round
  # would redo the puzzles the first one filled.
  if [ "$shape" = 0 ] && [ "$BURN_ROUND" -gt 1 ] && [ "$POOL_PHASE" != "$field" ]; then
    echo "($field: drained in round 1; its list is re-read at the next start)"
    continue
  fi
  # Smallest backlog first: with an unknown amount of quota left, finishing four
  # puzzles beats getting most of the way through one.
  nums=$(python3 -c 'import json,sys
d=json.load(open("tools/annotation_backlog.json")).get(sys.argv[1],{})
print(" ".join(n for n,_ in sorted(d.items(), key=lambda kv: kv[1])))' "$field")
  # A wordplay.<rule> key is a shape rule, not a field: a run can only redo the
  # clues tools/shape_queue.py still lists for the puzzle (its view's `flagged`).
  # A puzzle with none pending has nothing a run can do, and was bought anyway:
  # 20 of 27 such runs on 11-02..03 ended "produced no change", the model saying
  # there is no field to add. Kept on the backlog; the queue decides.
  if [[ $field == wordplay.* && $field != wordplay.unchecked && -n $nums ]]; then
    # shellcheck disable=SC2086  # $nums is a list of puzzle ids
    nums=$(python3 -c 'import sys; sys.path.insert(0, "tools"); import clue_bag
p = clue_bag.pickable_ids(); print(" ".join(n for n in sys.argv[1:] if n in p))' $nums)
  fi
  # A puzzle this field's run already answered "nothing to change", its puzzle and the rules unchanged since,
  # is not asked again (tools/asked_nothing.py): the list names it for as long as a clue lacks the field, and
  # the burn bought the same answer at every start (12-10: independent-12429, `features`, five runs).
  if [[ $field != wordplay.* && -n $nums ]]; then
    # shellcheck disable=SC2086  # $nums is a list of puzzle ids
    nums=$(python3 tools/asked_nothing.py filter "$field" $nums | tr '\n' ' ')
  fi
  echo "$field backlog: ${nums:-none}"
  name="\`$field\`"
  # CT_BACKFILL_FIELD: annotate_check.field_due, the clues a bag of this field's pool writes.
  unset CT_BACKFILL_FIELD; MSG_COST=""
  [[ $BAG_FIELDS == *" $field "* ]] && export CT_BACKFILL_FIELD=$field
  case "$field" in
    explanation.definitionFit) what="ONE sentence saying why the answer means the definition; it renders last in the walkthrough" ;;
    indicators.note) name="\`note\` on each indicator object (the \`indicators\` on the \`wordplay\` tree's ops and on \`definitions\`)"
      what="ONE sentence saying why THOSE words carry THAT instruction — never the generic sentence about what the device does, and never a word of the answer" ;;
    blocks.note) name="\`notes\` entry on each block (the \`[words]LETTERS\` leaf in \`wp\`)"
      what="ONE sentence saying why THOSE words give THOSE letters, keyed in \`notes\` by the leaf's words" ;;
    explanation.surface) what="ONE sentence, 25 words max, of the picture the clue pretends to paint — never its mechanics" ;;
    indicators.for) name="\`for\` on each indicator object"
      what="the one name from the clue's own \`type\` whose operation those words signal" ;;
    messages) MSG_COST=" Work from the output of python3 tools/annotate_check.py --view @ and the grammar in tools/annotate_prompt.md alone: do not Read the puzzle JSON (50 KB+), tools/hidden_messages.py, annotate_check.py, apply_annotations.py, annotation.py or wordplay.py, and do not read tools/ code to find out how a check works (84 turns of that cost 400k tokens on genius-211, 12-01). Only the clues the preamble's device touches change: write each in the _ann file with its hiddenLetter, plus the \"messages\" key, in one edit, then run annotate_check.py until clean. A bare letter the preamble supplies is a piece with no clue words (\`ins<in>(X, [two]I + T)\`: the T has no brackets); an extra letter is \`del(<part>, L)\` with no indicator. If the check still refuses after two edits, run python3 tools/annotate_check.py @ --withdraw \"<the check's own words>\" and stop: do not debug the tooling."
      name="\`hiddenLetter\` on each clue the preamble's hidden-letter device touches, and the puzzle's \`messages\` (the _ann file's \"messages\" key),"
      what="the letter the clue's wordplay adds, omits or misprints, and the phrase those letters spell, as tools/annotate_prompt.md describes; an omitted letter is written in the wordplay as the prompt's grammar says" ;;
    # indicators.for and assembly.anagrams are derived (the op names the type;
    # the evaluator works the shuffle out) and refused if written, so a puzzle
    # leaves those lists at the --tighten that follows the migration and is
    # never queued for them.
    # Unchecked steps are a re-parse, not an additive field: not backfilled
    # here (design/puzzle_format.md, step 8).
    # Spelling is display only (the grid holds letters): tools/fill_spellings.py
    # writes it where it is unambiguous, and the rest stays a warning. A model run
    # costs more than the field is worth.
    spelling.unsaid) echo "  not a backfill (tools/fill_spellings.py fills it); skipped"; continue ;;
    wordplay.unchecked) echo "  not a backfill (a re-parse of the step); skipped"; continue ;;
    assembly.anagrams) name="\`assembly.anagrams\` entry"
      what="{fodder, gives} for the clue's shuffle: every letter that goes in, and what it becomes" ;;
    *) what="the field as tools/annotate_prompt.md describes it" ;;
  esac
  FIELD_WHAT="$name, $what"
  prompt="In this repo, add the missing $name to every annotated clue in @PATH@ that lacks one. It is $what. tools/annotate_prompt.md (appended to your system prompt) and docs/STYLE.md set the voice, and read an existing puzzle that already has the field so yours match. This is ADDITIVE: change nothing else, do not rewrite existing hints, types, indicator texts or assembly. Run python3 tools/annotate_check.py @ until it reports clean. Do not commit — the calling script commits.$SHAPE_EXCEPTION$MSG_COST"
  # "Add the missing wordplay.anaStandIn" read as a field to add, and runs said
  # there was none and stopped (7 of 27 no-change runs had a clue listed).
  [[ $field == wordplay.* ]] &&
    prompt="In this repo, the annotated crossword @ (@PATH@) has hints whose wordplay tree breaks the shape rule \`@RULE@\` (a validator check, not a field to add). Run python3 tools/annotate_check.py --view @: the entries it lists under \`flagged\` in tools/_puzzle_@.json are the ones to redo. Write a new annotation for each as the view says, following tools/annotate_prompt.md (appended to your system prompt), and change nothing else. Run python3 tools/annotate_check.py @ until it reports clean. Do not commit — the calling script commits."
  # The field a re-exec came back into keeps its queue.
  if [ "$POOL_PHASE" != "$field" ]; then
    POOL_PHASE=$field
    queue=($nums)
    at=0
  elif [[ $field == wordplay.* && $field != wordplay.unchecked ]] && [ "$at" -lt ${#queue[@]} ]; then
    # ...but held to the same filter as $nums: a queue carried across re-execs from
    # before the filter (11-03 10:41: 176 of wordplay.anagramCharade's, none with a
    # clue on the shape list) is no tail to clue_bag.py, so every one of them ran
    # alone at ~18k tokens a clue. Kept: what the list holds, and a conversation
    # already under way (its sid file).
    mapfile -t kept < <(printf '%s\n' "${queue[@]:$at}" | python3 -c 'import sys, os; sys.path.insert(0, "tools"); import shape_queue, clue_bag
p = clue_bag.pickable_ids(); print("\n".join(n for n in sys.stdin.read().split() if n in p or os.path.exists(os.path.join(sys.argv[1], n + ".sid"))))' "$RUNS" | grep .)
    [ ${#kept[@]} -lt $(( ${#queue[@]} - at )) ] &&
      echo "$field: $(( ${#queue[@]} - at - ${#kept[@]} )) carried-over puzzles have no clue on the shape list — dropped from the queue"
    queue=("${queue[@]:0:$at}" ${kept[@]+"${kept[@]}"})
    # The prompt as this code words it (@RULE@ per puzzle), not as the pool began.
    POOL_TMPL=$prompt
  fi
  [ "$shape" = 1 ] && [ "$SHAPE_SWEPT" != 1 ] && shape_widen "$field"
  if [ ${#queue[@]} -gt 0 ]; then
    run_pool "Backfill $field for" "$prompt" || { [ "$POOL_YIELD" = 1 ] || burn_stopped=1; break; }
  fi
done

unset CT_BACKFILL_FIELD

# --- 3. re-check what the blogs read another way ------------------------------
# tools/blog_compare.py compares every annotated clue with what its blog marked
# (definition, type, blocks) and lists as `due` the puzzles with a disagreement
# nobody has looked at. A disagreement is a prompt to check, not an overwrite:
# the run fixes ours where the blog is right and files why ours stands where it
# is not (tools/data/blog_disagree/), which takes the clue off the list.
# Re-planned when the phase starts, so tonight's filed rows count. The comparison reads the whole
# corpus (9 minutes on 12-10, every slot empty), so a round repeats it only BLOG_EVERY_SECS after the
# last list was drained, and it is dropped when puzzles or answers land meanwhile.
BLOG_SWEPT="$RUNS/.blog_swept" BLOG_EVERY_SECS="${BLOG_EVERY_SECS:-21600}"
if [ "$POOL_PHASE" != blog-recheck ] &&
   [ $(( $(date +%s) - $(stat -c %Y "$BLOG_SWEPT" 2>/dev/null || echo 0) )) -lt "$BLOG_EVERY_SECS" ]; then
  echo "(blog re-check: its list was drained at $(date -r "$BLOG_SWEPT" '+%H:%M'); compared again every $(( BLOG_EVERY_SECS / 3600 )) h)"
elif [ "$burn_stopped" = 0 ] && [ "$POOL_YIELD" = 0 ] && ! past_deadline; then
  if [ "$POOL_PHASE" != blog-recheck ]; then
    POOL_PHASE=blog-recheck
    queue=() at=0
    python3 tools/blog_compare.py &
    blog_pid=$!
    while kill -0 "$blog_pid" 2>/dev/null; do
      pool_new_work_due && { POOL_YIELD=1; pool_kill_tree "$blog_pid"; break; }
      sleep 2
    done
    wait "$blog_pid" || [ "$POOL_YIELD" = 1 ] || echo "tools/blog_compare.py failed; re-checking last report's list"
    if [ "$POOL_YIELD" = 1 ]; then
      echo "new puzzles or answers landed — the blog comparison waits"
    else
      queue=($(python3 tools/blog_compare.py --due))
      echo "blog re-check backlog: ${#queue[@]} puzzles"
    fi
  fi
  export CT_BLOG_RECHECK=1   # tools/annotate_check.py blog_due: the blog's clues join a bag's view
  BLOG_PROMPT="In this repo, the annotated crossword @ (@PATH@) has clues whose definition, type or building blocks disagree with what its blog marked: run python3 tools/annotate_check.py @ and read the warnings naming the blog. For each such clue, solve it fresh from the clue and answer. If the blog is right, fix our annotation in @PATH@ (the definition, type or blocks, and every hint and walkthrough line that depends on them, in the same voice). If ours is right, run python3 tools/blog_compare.py --keep @ <entry id> <definition|type|blocks> \"<one sentence: why ours stands>\". The blog can be wrong; never copy its wording. Change nothing else. Run python3 tools/annotate_check.py @ until no blog warning is left and it reports clean. Do not commit — the calling script commits.$SHAPE_EXCEPTION"
  [ ${#queue[@]} -gt 0 ] && { run_pool "Re-check against its blog:" "$BLOG_PROMPT" || [ "$POOL_YIELD" = 1 ] || burn_stopped=1; }
  [ "$POOL_YIELD" = 1 ] || [ "$burn_stopped" = 1 ] || [ "$DRY_RUN" = 1 ] || touch "$BLOG_SWEPT"
fi

# --- 4. the next round ---------------------------------------------------------
# Back to Annotate, its backlog read again, while the deadline is ahead and
# nothing said stop. A round that launched nothing ends the burn: the backlog
# read again would launch nothing either.
[ "$DRY_RUN" = 1 ] && break
if [ "$POOL_YIELD" = 1 ] && ! past_deadline; then
  # A tail pool gave way to the main queue (pool_yield_due, pool_new_work_due): Annotate runs again, and the round
  # counts as busy so the burn does not end on a pool that launched nothing.
  POOL_YIELD=0 annotate_stopped=0 ROUND_LAUNCHED=1
  echo "=== the tail gave way: back to the main queue ==="
fi
[ "$burn_stopped" = 0 ] && [ "$annotate_stopped" = 0 ] && ! past_deadline || break
[ "$ROUND_LAUNCHED" -gt 0 ] || {
  echo "=== round $BURN_ROUND launched nothing: done ==="
  # the next fires rest (top of this script); named again here: a re-exec skipped that block
  [ "$DRY_RUN" = 1 ] || echo $(( $(date +%s) + ${IDLE_REST_SECS:-1800} )) >"$RUNS/.idle_until"
  break
}
BURN_ROUND=$((BURN_ROUND + 1))
ROUND_LAUNCHED=0
SHAPE_SWEPT=0
SHAPE_RULE_OF=()
unset CT_BLOG_RECHECK CT_BACKFILL_FIELD   # an Annotate bag takes no blog or field clue it was not sent
echo "=== round $BURN_ROUND: back to the un-annotated backlog ==="
read_annotate_backlog
POOL_PHASE=annotate
done

if [ "$DRY_RUN" = 1 ]; then
  echo "=== dry run — nothing spent, nothing built, nothing committed $(date '+%H:%M') ==="
  exit 0
fi

# The last stage, behind every queue above: the blind second look at published
# puzzles' definition lights. Off unless the file `tools/second_look.py --switch`
# names exists; a published puzzle keeps its answers (puzzle_worker.sh).
look_drain
worker_second_look_sweep || true

# Record what got drained. The allowance may only shrink — enforced in
# ratchet_backlog, not merely intended — so every puzzle finished here is a puzzle
# that can never quietly lose the field again. Not suppressed: a failure here
# means drained puzzles go unrecorded, so it is alerted.
#
# A puzzle still uncommitted here is one a lockout cut off and the run never got
# back to. Keeping it was worth a retry; publishing it is not — the republish
# below stages the whole tree, and it would go out as a puzzle whose teaching
# ladder stops halfway down. The next run's queue picks it up whole.
if [ -n "$(git --no-optional-locks status --porcelain -- puzzles/)" ]; then
  echo "dropping unfinished puzzles: $(git --no-optional-locks status --porcelain -- puzzles/ | awk '{print $2}' | tr '\n' ' ')"
  git checkout -- puzzles/
  git clean -qf -- 'puzzles/*/*/*.json'
fi
# Their rows of the source-correction tables go too: each puzzle's own commit
# carried its rows (own_rows.py stage), so any still uncommitted is from a run
# that never finished, whether or not it had touched its puzzle file yet.
mapfile -t row_paths < <(python3 tools/own_rows.py paths | grep -v shape_reannotate)  # not the redo list, which no puzzle owns
if [ "${#row_paths[@]}" -gt 0 ] &&
    [ -n "$(git --no-optional-locks status --porcelain -- "${row_paths[@]}")" ]; then
  echo "dropping unfinished puzzles' correction rows: $(git --no-optional-locks status --porcelain -- "${row_paths[@]}" | awk '{print $2}' | tr '\n' ' ')"
  git checkout -- "${row_paths[@]}"
  git clean -qf -- "${row_paths[@]}"
fi

# Its per-puzzle report lists every puzzle it checked, which would trim the
# run's own story out of the log; only the summary and a failure are kept.
tighten_summary() { grep -v -e " — OK$" -e " — skipped$" -e "^ *warn:" -e "^$" <<<"$tighten_out"; }
# Only the puzzles this run committed are checked, and only their allowances
# lowered (validate_annotations.py --tighten <ids>): the work follows what changed,
# not the corpus, so it is as quick at the weekly reset as at any other stop. A
# field the file has no list for yet is recorded by one full --tighten, run when
# the field is added (docs/STYLE.md), not by the burn.
mapfile -t committed < <(sort -u "$RUN_LOG.committed" 2>/dev/null)
if [ "${#committed[@]}" -eq 0 ]; then
  echo "nothing committed this run: no backlog allowance to record"
elif tighten_out=$(python3 tools/validate_annotations.py --tighten "${committed[@]}" 2>&1); then
  tighten_summary || true
else
  alert "the pre-reset backfill recorded what it drained except the puzzles named below, which fail validation and keep their old allowances (validate_annotations.py --tighten), so those can still silently lose their notes:
\`\`\`
$(tighten_summary | tail -12)
\`\`\`"
fi

# --- 3. republish -------------------------------------------------------------
# Unconditionally, even if nothing was annotated: this is cheap, deterministic
# and idempotent, and running it always means a run that landed one puzzle and a
# run that landed none leave the tree in the same shape. The index, the static
# pages and the ?v= stamps have to move together.
# Not a full --reindex: that re-makes all ~63k rows whenever the code a row
# reaches moved (~2000 CPU-s), and the deploy makes the same rows. This takes
# the deploy's index and re-makes only the puzzles changed since (this run's
# among them), else re-reads the files changed since the index; the job is
# already at nice 19 (deprioritize.sh at the top).
python3 tools/fetch_puzzle.py --reindex-from-deploy
# The glossary (abbreviations.js), the site pages and the smoke test are not
# run here: they are gitignored build output that nothing in this script reads,
# pages.yml builds the first two at deploy and tests.yml / nightly-smoke.yml run
# the smoke test, all on CI's cores rather than the home Mac's.
# The annotation payloads apply_annotations.py consumed, swept for the same
# reason daily_update.sh sweeps them: ignored is not the same as cleaned up.
rm -f "$REPO/tools/_ann_"*.json "$REPO/tools/_puzzle_"*.json "$REPO/tools/_bag_"* "$REPO/tools/_scan_"*.png

if [ -n "$(git --no-optional-locks status --porcelain)" ]; then
  # Everything, for the reason daily_update.sh gives at its own `add -A`: this
  # is a worktree of the job's own, and a named list is both incomplete and
  # fatal — git add aborts on a path that matches nothing, staging none of it.
  git add -A
  # Each puzzle it changed in a commit of its own (tools/commit_puzzles.sh), the
  # regenerated pages and tables in the one after.
  tools/commit_puzzles.sh "Republish after pre-reset backfill" ||
    alert "the pre-reset backfill could not commit its puzzles one by one; they ride in the republish commit"
  python3 tools/check_file_sizes.py --staged --unstage >&2  # a big unlisted blob is left behind, not committed
  git diff --cached --quiet ||
  git commit -q -m "$(printf 'Republish after pre-reset backfill\n\n%s' "$(python3 tools/provenance.py trailer)")"
  left=$(git --no-optional-locks status --porcelain | cut -c4- | tr '\n' ' ')
  [ -n "$left" ] && alert "the pre-reset backfill committed, and left these behind in its own worktree: $left"
  push_race_retry sync_attempt ||
    alert "pre-reset backfill could not push its republish commit — the built pages are committed locally only. See .prereset.debug.log."
fi

ledger_tick
echo "=== done $(date '+%H:%M') ==="
