# shellcheck shell=bash
# The pre-reset burn's cloud lane: puzzles of the Annotate queue lent to Claude Code cloud sessions, and
# their results landed here. Sourced by tools/prereset_backfill.sh, whose queue, pool and records it uses;
# the leases, the choice of puzzles, the sending and the fetching are tools/cloud_burn.py's (its docstring
# says how a puzzle is held by one side at a time, and what the setting is).
#
# Everything that changes the queue happens in the burn's one serial shell, in cloud_tick, at run_pool's
# loop top. The slow parts run beside it: the pick, the send, the fetch.
#
# A result is landed as a run of the pool whose model call is already over (cloud_land): the shell writes the
# records a local run would have left, a bag's list of puzzles among them, and starts the subshell that applies
# the fill (pool_apply_fill), or the hints on answers already held (cloud_burn.py hints), so pool_reap commits
# it, or records its failure, through the lines a local run goes through (worker_finish, worker_finish_bag).
#
# With no setting and nothing out, every function here returns at once.
CLOUD_DIR="${CT_CLOUD_DIR:-${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}/cloud}"
CLOUD_POLL_SECS="${CLOUD_POLL_SECS:-60}"     # how often the batches' branches are looked at
CLOUD_PICK_SECS="${CLOUD_PICK_SECS:-300}"    # the least time to the next pick after one that sent nothing
CLOUD_SAY_SECS="${CLOUD_SAY_SECS:-300}"      # how often the line for the width log is printed
CLOUD_LAND_MAX="${CLOUD_LAND_MAX:-4}"        # results applied at once: python for ~30 s and ~400 MB a puzzle, no model
CLOUD_HOLD_MAX="${CLOUD_HOLD_MAX:-24}"       # results the pool holds in all: applied, or waiting for a lane
CLOUD_LOOK_MAX="${CLOUD_LOOK_MAX:-32}"       # and at their second look, a call that can wait minutes for its start; past
                                             # them only results that bring its reply are taken (cloud_run.sh)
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
  local lead=""
  [ -e "$CLOUD_DIR/lease/$1" ] || return 1
  read -r _ _ lead <"$CLOUD_DIR/lease/$1"
  cloud_landed "${lead:-$1}"
  python3 tools/cloud_burn.py leased "$1"
  [ $? -ne 3 ] || return 1   # any other failure to say so leaves it lent out: never two runs
  CLOUD_SKIPPED[$1]=1
}

# The committed state of puzzle $1's file, as its blob.
cloud_blob() { git ls-files -s -- "$(puzzle_spec "$1")" | cut -d' ' -f2; }

# Settle the result in/$1 when the pool has finished landing it. 1 while the pool still has it. Its `landing` file
# is "<the shell's pid> <the id its run goes by>", then "<id> <blob>" for each puzzle that was being landed.
cloud_landed() {   # the id the result came under
  local by run
  [ -s "$CLOUD_DIR/in/$1/landing" ] || return 0
  read -r by run <"$CLOUD_DIR/in/$1/landing"
  ! cloud_running "$run" || return 1
  cloud_settle "$1" "$by"
  return 0
}

# The result in/$1 is no longer a run of the pool: each of its puzzles is landed when its file was committed anew.
# Those a stopped burn ($2 is not this shell) was landing, their files as they were, are landed again by this one.
cloud_settle() {   # the id the result came under, the pid of the shell that landed it
  local id was landed=() rest=()
  while read -r id was; do
    if [ "$(cloud_blob "$id")" != "$was" ]; then landed+=("$id"); else rest+=("$id"); fi
  done < <(tail -n +2 "$CLOUD_DIR/in/$1/landing")
  # A list a stop cut short names none: that result is landed again too.
  [ "$2" = "$$" ] && [ $((${#landed[@]} + ${#rest[@]})) -gt 0 ] || rm -f "$CLOUD_DIR/in/$1/landing"
  [ ${#landed[@]} -eq 0 ] || python3 tools/cloud_burn.py settle landed "${landed[@]}"
  [ ${#rest[@]} -gt 0 ] || return 0
  if [ "$2" = "$$" ]; then
    python3 tools/cloud_burn.py settle not-landed "${rest[@]}"
  else
    for id in "${rest[@]}"; do discard_puzzle "$id"; done   # what the stopped one had half written
  fi
}

# Land the result in/$1. A puzzle of it that master changed since the run read it: the result is about another
# puzzle, so its part goes and the puzzle is the queue's again. The rest are landed as one run of the pool, a
# bag's under the first of them.
cloud_land() {   # the id the result came under
  local in="$CLOUD_DIR/in/$1" kind id ids=() moved=() keep=() specs=() rec run part changed
  [ -s "$in/ids" ] || echo "$1" >"$in/ids"
  mapfile -t ids <"$in/ids"
  kind=$(cat "$in/kind" 2>/dev/null || echo solve)
  for id in "${ids[@]}"; do specs+=("$(puzzle_spec "$id")"); done
  if changed=$(git diff --name-only "$(<"$in/base")" HEAD -- "${specs[@]}" 2>/dev/null); then
    for id in "${ids[@]}"; do
      case "$changed" in *"/$id.json"*) moved+=("$id") ;; *) keep+=("$id") ;; esac
    done
  else
    moved=("${ids[@]}")
  fi
  if [ ${#moved[@]} -gt 0 ]; then
    echo "  [${moved[*]}] changed while the cloud had it: that result is dropped, the puzzle is queued again"
    python3 tools/cloud_burn.py settle moved "${moved[@]}"
    queue=("${queue[@]:0:$at}" "${moved[@]}" "${queue[@]:$at}")
    [ ${#keep[@]} -gt 0 ] || return 0
  fi
  id="${keep[0]}" rec="$RUNS/${keep[0]}" run="/tmp/ct-prereset-${keep[0]}"
  worker_forget "$rec.sid"
  rm -f "$run".{txt,rc,apply,verdict,resume,resumed,look,asked}
  for part in "${keep[@]}"; do rm -f "tools/_ann_$part.json" "tools/_withdrawn_$part.txt" "tools/_withdrawn_$part.grant"; done
  for part in model effort by; do
    rm -f "$rec.$part"
    [ ! -s "$in/$part" ] || cp "$in/$part" "$rec.$part"
  done
  # The second look's calls the cloud session made itself: pool_ask_looks makes only what is not among them.
  [ ! -s "$in/asked" ] || cp "$in/asked" "$run.asked"
  if [ -e "$in/log" ]; then cp "$in/log" "$run.txt"; else : >"$run.txt"; fi
  if [ "$kind" = solve ]; then
    if [ -s "$in/fill.json" ]; then cp "$in/fill.json" "$rec.fill"; fi
    if [ -s "$in/ann.json" ]; then cp "$in/ann.json" "tools/_ann_$id.json"; fi
    for part in txt grant; do
      [ ! -e "$in/withdrawn.$part" ] || cp "$in/withdrawn.$part" "tools/_withdrawn_$id.$part"
    done
    printf '%s solve\n' "$(<"$in/sid")" >"$rec.sid"
  else
    for id in "${keep[@]}"; do
      for part in txt grant; do
        [ ! -e "$in/withdrawn/$id.$part" ] || cp "$in/withdrawn/$id.$part" "tools/_withdrawn_$id.$part"
      done
    done
    id="${keep[0]}"
    [ "$kind" != bag ] || printf '%s\n' "${keep[@]}" >"$rec.bag"
    cat "$in/sid" >"$rec.sid"
  fi
  { echo "$$ $id"; for part in "${keep[@]}"; do echo "$part $(cloud_blob "$part")"; done; } >"$in/landing"
  pool_mark
  { rc=$(<"$in/rc")
    if [ "$kind" = solve ]; then
      if [ "$rc" -eq 0 ]; then
        python3 tools/own_rows.py graft "$id" "$in/rows"
        pool_apply_fill "$id"; applied=$?; echo "$applied" >"$run.apply"
        [ "$applied" -ne 0 ] || pool_ask_looks "$id"
      fi
    # A bag stopped by its turn limit ships what it finished (handle_failed_run), as at home.
    elif [ "$rc" -eq 0 ] || { [ "$kind" = bag ] && grep -q "Reached max turns" "$run.txt"; }; then
      python3 tools/cloud_burn.py hints "$in" "${keep[@]}"
      pool_ask_looks "$id"
    fi
    echo "$rc" >"$run.rc"; exit "$rc"; } &
  [ "$kind" != solve ] || POOL_SOLVING[$!]=1
  POOL_RUNS[$!]="$id"
  POOL_CLOUD[$!]=1
  case "$kind" in
    solve) echo "  [$id] landing what the cloud solved" ;;
    *) echo "  [${keep[*]}] landing the hints the cloud wrote" ;;
  esac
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

# Start a pick for a new batch beside the pool, off the queue past the launches now due: all of it, as the
# pick skips for nothing what an earlier one ruled out.
cloud_pick() {
  local batch
  batch="$(date +%m%d-%H%M%S)-$RANDOM"
  rm -f "$CLOUD_DIR"/pick-*   # what a pick left whose burn was re-execed: its leases run out by themselves
  printf '%s\n' "${queue[@]:$((at + wide))}" >"$CLOUD_DIR/pick-$batch.in"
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
  CLOUD_PICK_US=0   # there was work to send: a setting not yet filled gets its next batch at once
  ( CT_CLOUD_MODEL="$(burn_model)" CT_CLOUD_EFFORT="$ANNOTATE_EFFORT" \
      python3 tools/cloud_burn.py send "$batch" "${send[@]}" ) 9>&- &
}

# One turn of the lane. $1 is 1 when the pool is stopping: what has ended is settled, nothing new starts.
cloud_tick() {   # stop
  local now=${EPOCHREALTIME/[.,]/} want=0 busy=0 held=0 looks=0 dir line out run
  local -a home
  [ -d "$CLOUD_DIR" ] && [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 0
  for dir in "$CLOUD_DIR"/in/*/; do
    dir="${dir%/}"
    cloud_landed "${dir##*/}" && continue
    # Past its apply once it is at its second look, has ended, or is being landed.
    read -r _ run <"$dir/landing"
    run="/tmp/ct-prereset-$run"
    [ ! -e "$run.look" ] || { looks=$((looks + 1)); continue; }
    held=$((held + 1))
    [ -e "$run.rc" ] || [ -e "$run.land.base" ] || busy=$((busy + 1))
  done
  [ "${1:-0}" = 0 ] || return 0
  cloud_requeue
  mapfile -t home < <(ls -tr "$CLOUD_DIR"/in/*/base 2>/dev/null)   # the longest home first
  for dir in "${home[@]%/base}"; do
    [ "$busy" -lt "$CLOUD_LAND_MAX" ] && [ "$held" -lt "$CLOUD_HOLD_MAX" ] || break
    [ -s "$dir/base" ] && [ ! -e "$dir/landing" ] || continue
    [ "$looks" -lt "$CLOUD_LOOK_MAX" ] || [ -e "$dir/asked" ] || continue
    cloud_land "${dir##*/}"
    busy=$((busy + 1)) held=$((held + 1))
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
