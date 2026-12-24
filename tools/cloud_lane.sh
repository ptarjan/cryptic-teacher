# shellcheck shell=bash
# The pre-reset burn's cloud lane: cold solves of the Annotate queue lent to Claude Code cloud sessions, and
# their results landed here. Sourced by tools/prereset_backfill.sh, whose queue, pool and records it uses;
# the leases, the choice of puzzles, the sending and the fetching are tools/cloud_burn.py's (its docstring
# says how a puzzle is held by one side at a time, and what the setting is).
#
# Everything that changes the queue happens in the burn's one serial shell, in cloud_tick, at run_pool's
# loop top. The slow parts run beside it: the pick, the send, the fetch.
#
# A result is landed as a run of the pool whose model call is already over (cloud_land): the shell writes the
# records a local solve would have left and starts the subshell that applies the fill (pool_apply_fill), so
# pool_reap commits it, or records its failure, through the lines a local run goes through.
#
# With no setting and nothing out, every function here returns at once.
CLOUD_DIR="${CT_CLOUD_DIR:-${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}/cloud}"
CLOUD_POLL_SECS="${CLOUD_POLL_SECS:-60}"     # how often the batches' branches are looked at
CLOUD_PICK_SECS="${CLOUD_PICK_SECS:-300}"    # the least time between two picks
CLOUD_SAY_SECS="${CLOUD_SAY_SECS:-300}"      # how often the line for the width log is printed
CLOUD_LAND_MAX="${CLOUD_LAND_MAX:-4}"        # results applied at once: python for ~10 s each, no model
CLOUD_POLL_US=0 CLOUD_PICK_US=0 CLOUD_SAY_US=0
CLOUD_POLL_PID=""
CLOUD_PICKING=""              # the batch whose pick runs beside the pool
declare -A CLOUD_SKIPPED=()   # ids the launch passed over because they were lent out, since the last pick

# The ids lent out, one per line: a re-plan does not queue them again (pool_replan).
cloud_ids() { [ ! -d "$CLOUD_DIR/lease" ] || ls "$CLOUD_DIR/lease"; }

# stdin without the ids lent out: what a bag may take (pool_bag).
cloud_unleased() {
  if [ -d "$CLOUD_DIR/lease" ]; then grep -vxFf <(cloud_ids) || true; else cat; fi
}

cloud_running() {   # id: 0 while a run of the pool has it
  local held
  for held in ${POOL_RUNS[@]+"${POOL_RUNS[@]}"}; do [ "$held" != "$1" ] || return 0; done
  return 1
}

# Whether puzzle $1 is lent out, asked at every launch: a stat for all but those. A result of it that has been
# landed or judged is settled first, so a puzzle that is to be solved again next is not passed over.
cloud_leased() {   # id
  [ -e "$CLOUD_DIR/lease/$1" ] || return 1
  if [ -s "$CLOUD_DIR/in/$1/landing" ] && ! cloud_running "$1"; then cloud_settle "$1"; fi
  python3 tools/cloud_burn.py leased "$1"
  [ $? -ne 3 ] || return 1   # any other failure to say so leaves it lent out: never two runs
  CLOUD_SKIPPED[$1]=1
}

# The committed state of puzzle $1's file, as its blob.
cloud_blob() { git ls-files -s -- "$(puzzle_spec "$1")" | cut -d' ' -f2; }

# The result of puzzle $1 is no longer a run of the pool: landed when its file was committed anew.
# One a stopped burn was landing, its file as it was, is landed again by this one.
cloud_settle() {   # id
  local by was
  read -r by was <"$CLOUD_DIR/in/$1/landing" || return 0
  if [ "$(cloud_blob "$1")" != "$was" ]; then
    python3 tools/cloud_burn.py settle "$1" landed
  elif [ "$by" = "$$" ]; then
    python3 tools/cloud_burn.py settle "$1" not-landed
  else
    rm -f "$CLOUD_DIR/in/$1/landing"
  fi
}

# Land the result of puzzle $1. Master changed the puzzle since the run read it: the result is about another
# puzzle, so it goes and the puzzle is the queue's again.
cloud_land() {   # id
  local id="$1" in="$CLOUD_DIR/in/$1" rec="$RUNS/$1" run="/tmp/ct-prereset-$1" part
  if ! git diff --quiet "$(<"$in/base")" HEAD -- "$(puzzle_spec "$id")" 2>/dev/null; then
    echo "  [$id] changed while the cloud solved it: that result is dropped, the puzzle is queued again"
    python3 tools/cloud_burn.py settle "$id" moved
    queue=("${queue[@]:0:$at}" "$id" "${queue[@]:$at}")
    return 0
  fi
  worker_forget "$rec.sid"
  rm -f "$run".{txt,rc,apply,verdict,resume,resumed} "tools/_ann_$id.json" "tools/_withdrawn_$id.txt" "tools/_withdrawn_$id.grant"
  for part in model effort by; do
    rm -f "$rec.$part"
    [ ! -s "$in/$part" ] || cp "$in/$part" "$rec.$part"
  done
  if [ -s "$in/fill.json" ]; then cp "$in/fill.json" "$rec.fill"; fi
  if [ -s "$in/ann.json" ]; then cp "$in/ann.json" "tools/_ann_$id.json"; fi
  for part in txt grant; do
    [ ! -e "$in/withdrawn.$part" ] || cp "$in/withdrawn.$part" "tools/_withdrawn_$id.$part"
  done
  if [ -e "$in/log" ]; then cp "$in/log" "$run.txt"; else : >"$run.txt"; fi
  printf '%s solve\n' "$(<"$in/sid")" >"$rec.sid"
  printf '%s %s\n' "$$" "$(cloud_blob "$id")" >"$in/landing"
  pool_mark
  { rc=$(<"$in/rc")
    if [ "$rc" -eq 0 ]; then
      python3 tools/own_rows.py graft "$id" "$in/rows"
      pool_apply_fill "$id"; echo "$?" >"$run.apply"
    fi
    echo "$rc" >"$run.rc"; exit "$rc"; } &
  POOL_SOLVING[$!]=1
  POOL_RUNS[$!]="$id"
  echo "  [$id] landing what the cloud solved"
}

# The ids a batch gave back go to the front of the queue, unless it has them already.
cloud_requeue() {
  local id back=() ids=()
  local -A have=()
  [ -s "$CLOUD_DIR/freed" ] || return 0
  ( flock 7 && mv "$CLOUD_DIR/freed" "$CLOUD_DIR/.freed" ) 7>>"$CLOUD_DIR/lock" || return 0
  mapfile -t ids <"$CLOUD_DIR/.freed"
  rm -f "$CLOUD_DIR/.freed"
  for id in "${queue[@]:$at}" ${POOL_RUNS[@]+"${POOL_RUNS[@]}"}; do have[$id]=1; done
  for id in "${ids[@]}"; do
    [ -n "$id" ] && [ -z "${have[$id]:-}" ] && [ ! -e "$CLOUD_DIR/lease/$id" ] || continue
    have[$id]=1
    back+=("$id")
  done
  [ ${#back[@]} -gt 0 ] || return 0
  queue=("${queue[@]:0:$at}" "${back[@]}" "${queue[@]:$at}")
  echo "  ${#back[@]} puzzles the cloud gave back are next in the queue"
}

# Start a pick for a new batch beside the pool, off the queue past the launches now due.
cloud_pick() {
  local batch
  batch="$(date +%m%d-%H%M%S)-$RANDOM"
  rm -f "$CLOUD_DIR"/pick-*   # what a pick left whose burn was re-execed: its leases run out by themselves
  printf '%s\n' "${queue[@]:$((at + wide)):1000}" >"$CLOUD_DIR/pick-$batch.in"
  ( CT_BURN_RUNS="$RUNS" tools/low_cpu.sh python3 tools/cloud_burn.py pick "$batch" \
      <"$CLOUD_DIR/pick-$batch.in" >"$CLOUD_DIR/pick-$batch.out"
    : >"$CLOUD_DIR/pick-$batch.done" ) 9>&- &
  CLOUD_PICKING=$batch
}

# A finished pick: the ids it leased leave the queue and are sent. One the pool started meanwhile, before its
# lease was there to see, is given back; one the launch passed over for a lease the pick then dropped is queued.
cloud_picked() {
  local batch="$CLOUD_PICKING" id ids=() rest=() send=() back=()
  local -A mine=()
  [ -n "$batch" ] && [ -e "$CLOUD_DIR/pick-$batch.done" ] || return 0
  CLOUD_PICKING=""
  mapfile -t ids <"$CLOUD_DIR/pick-$batch.out"
  rm -f "$CLOUD_DIR/pick-$batch".{in,out,done}
  for id in ${ids[@]+"${ids[@]}"}; do mine[$id]=no; done
  for id in "${queue[@]:$at}"; do
    if [ -n "${mine[$id]:-}" ]; then mine[$id]=yes; else rest+=("$id"); fi
  done
  for id in "${!CLOUD_SKIPPED[@]}"; do
    if [ -n "${mine[$id]:-}" ]; then mine[$id]=yes
    elif [ ! -e "$CLOUD_DIR/lease/$id" ]; then rest=("$id" ${rest[@]+"${rest[@]}"}); fi
  done
  CLOUD_SKIPPED=()
  for id in ${ids[@]+"${ids[@]}"}; do
    if [ "${mine[$id]}" = yes ] && ! cloud_running "$id"; then send+=("$id"); else back+=("$id"); fi
  done
  queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"})
  [ ${#back[@]} -eq 0 ] || python3 tools/cloud_burn.py free "$batch" "${back[@]}"
  [ ${#send[@]} -gt 0 ] || return 0
  ( CT_CLOUD_MODEL="$(burn_model)" CT_CLOUD_EFFORT="$ANNOTATE_EFFORT" \
      python3 tools/cloud_burn.py send "$batch" "${send[@]}" ) 9>&- &
}

# One turn of the lane. $1 is 1 when the pool is stopping: what has ended is settled, nothing new starts.
cloud_tick() {   # stop
  local now=${EPOCHREALTIME/[.,]/} want=0 busy=0 dir id line out
  [ -d "$CLOUD_DIR" ] && [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 0
  for dir in "$CLOUD_DIR"/in/*/; do
    [ -s "$dir/landing" ] || continue
    id=$(basename "$dir")
    if cloud_running "$id"; then busy=$((busy + 1)); else cloud_settle "$id"; fi
  done
  [ "${1:-0}" = 0 ] || return 0
  cloud_requeue
  for dir in "$CLOUD_DIR"/in/*/; do
    [ "$busy" -lt "$CLOUD_LAND_MAX" ] || break
    [ -s "$dir/base" ] && [ ! -e "$dir/landing" ] || continue
    cloud_land "$(basename "$dir")"
    busy=$((busy + 1))
  done
  cloud_picked
  [ ! -s "$CLOUD_DIR/batches" ] || read -r want _ <"$CLOUD_DIR/batches"
  case "$want" in ''|*[!0-9]*) want=0 ;; esac
  if compgen -G "$CLOUD_DIR/batch/*.json" >/dev/null && [ $((now - CLOUD_POLL_US)) -ge $((CLOUD_POLL_SECS * 1000000)) ] &&
     { [ -z "$CLOUD_POLL_PID" ] || ! kill -0 "$CLOUD_POLL_PID" 2>/dev/null; }; then
    CLOUD_POLL_US=$now
    ( tools/low_cpu.sh python3 tools/cloud_burn.py poll ) 9>&- &
    CLOUD_POLL_PID=$!
  fi
  if [ $((now - CLOUD_SAY_US)) -ge $((CLOUD_SAY_SECS * 1000000)) ]; then
    CLOUD_SAY_US=$now
    line=$(python3 tools/cloud_burn.py status)
    [ -z "$line" ] || echo "--- cloud: $line ---"
  fi
  # A new batch: under the setting, with none being picked, and only while the pool itself may start runs.
  [ "$want" -gt 0 ] && [ -z "$CLOUD_PICKING" ] && [ "${wide:-0}" -gt 0 ] &&
    [ $((now - CLOUD_PICK_US)) -ge $((CLOUD_PICK_SECS * 1000000)) ] || return 0
  out=$(cat "$CLOUD_DIR"/batch/*.json 2>/dev/null | grep -vc '"closed"')
  [ "$out" -lt "$want" ] || return 0
  CLOUD_PICK_US=$now
  cloud_pick
}
