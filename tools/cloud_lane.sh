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
# While batches are set, a run starts here only on a puzzle that is home's (cloud_next, asked before every launch, and
# cloud_only at it). Which those are tools/cloud_burn.py says for the whole queue in one python start beside the pool
# (cloud_ask); the queue keeps every puzzle, home's moved to the front of it. What fails in the cloud, or on the way
# there or back, is the cloud's again. Batches beyond the setting take up what the quota allows (cloud_width).
# One that waits for code alone, answers to file or page pictures to cut, is nobody's until that is done (cloud_ready).
#
# With `cloud_burn.py land cloud` a GitHub runner checks and publishes the results first (tools/cloud_publish.sh),
# and only those it leaves come through cloud_land.
#
# With no setting and nothing out, every function here returns at once.
CLOUD_DIR="${CT_CLOUD_DIR:-${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}/cloud}"
CLOUD_POLL_SECS="${CLOUD_POLL_SECS:-60}"     # how often the batches' branches are looked at
CLOUD_PICK_SECS="${CLOUD_PICK_SECS:-300}"    # the least time to the next pick after one that sent nothing
CLOUD_FILL_SECS="${CLOUD_FILL_SECS:-1800}"   # how long one filler goes on before the next takes over; past twice that it is not waited for
CLOUD_SENDS="${CLOUD_SENDS:-3}"              # batches of one pick that are sent side by side
CLOUD_SAY_SECS="${CLOUD_SAY_SECS:-300}"      # how often the line for the width log is printed
CLOUD_LAND_MAX="${CLOUD_LAND_MAX:-1}"        # results applied at once, within the burn's one limit on check chains (POOL_LANES)
CLOUD_HOLD_MAX="${CLOUD_HOLD_MAX:-24}"       # results the pool holds in all: applied, or waiting for a lane
CLOUD_LOOK_MAX="${CLOUD_LOOK_MAX:-32}"       # and at their second look, a call that can wait minutes for its start; past
                                             # them only results that bring its reply are taken (cloud_run.sh)
CLOUD_ASK_SECS="${CLOUD_ASK_SECS:-300}"      # how often it is asked again whose the queue's puzzles are
CLOUD_POLL_US=0 CLOUD_PICK_US=0 CLOUD_SAY_US=0 CLOUD_ASK_US=0
CLOUD_POLL_PID=""
CLOUD_READY_SECS="${CLOUD_READY_SECS:-60}"   # how often the queue is looked through for what cloud_ready can make ready
CLOUD_READY_US=0 CLOUD_POSTS_PID="" CLOUD_CUT_PID=""
CLOUD_FILLING="" CLOUD_FILL_PID=""   # what picks and sends beside the pool, a re-exec of its shell included
declare -A CLOUD_SKIPPED=()   # ids the launch passed over because they were lent out, since the last pick
CLOUD_GATE=""                 # 1: it is known which puzzles are home's; "" (0 from an older shell): not yet
CLOUD_ASKING="" CLOUD_ASK_PID=""   # the files' prefix of the answer being worked out, and who does
CLOUD_SAID=""                 # what the log last said of it
declare -A CLOUD_HOME=()      # the queue's puzzles that are home's, by the last answer, each with cloud_burn.py KINDS' word
declare -A CLOUD_BACK=()      # not used: an older shell's, which a re-exec may hand over or take back
CLOUD_RUN_WIDTH=""            # the runs a batch has at once (cloud_burn.py RUN_WIDTH)
CLOUD_MOST="" CLOUD_SIZE=""   # batches out at most, as times the setting (MOST_TIMES), and puzzles a batch by default

# How many batches are to be out, into CLOUD_WANT: the setting's, and with it those of cloud_width.
cloud_want() {
  local more=0
  CLOUD_WANT=0
  [ ! -s "$CLOUD_DIR/batches" ] || read -r CLOUD_WANT _ <"$CLOUD_DIR/batches"
  case "$CLOUD_WANT" in ''|*[!0-9]*) CLOUD_WANT=0 ;; esac
  [ "$CLOUD_WANT" -gt 0 ] && [ -s "$CLOUD_DIR/extra" ] || return 0
  read -r more <"$CLOUD_DIR/extra"
  case "$more" in ''|*[!0-9]*) ;; *) CLOUD_WANT=$((CLOUD_WANT + more)) ;; esac
}

# The runs the quota allows wherever they are (WIDE_PACE) that neither run here nor are in the setting's batches, as
# batches more: in the file `extra`, which the filler and cloud_burn.py's status read too. The width here is no part of
# it: this machine's memory and cores say nothing of the cloud's. All that are out stay within CLOUD_MOST times the
# setting, and no more are asked for than what is queued for the cloud fills.
cloud_width() {
  local id base=0 size="" runs ready=0 room more=0 was=0
  [ ! -s "$CLOUD_DIR/extra" ] || read -r was <"$CLOUD_DIR/extra"
  if [ "$CLOUD_GATE" = 1 ] && cloud_open; then
    [ -n "$CLOUD_MOST" ] || read -r CLOUD_RUN_WIDTH CLOUD_MOST CLOUD_SIZE <<<"$(python3 tools/cloud_burn.py sizes)"
    read -r base size _ <"$CLOUD_DIR/batches"
    runs=$((${WIDE_PACE:-0} - $(pool_live)))
    [ "$runs" -le 0 ] || more=$(((runs + CLOUD_RUN_WIDTH - 1) / CLOUD_RUN_WIDTH - base))
    [ "$more" -le $((base * (CLOUD_MOST - 1))) ] || more=$((base * (CLOUD_MOST - 1)))
    if [ "$more" -gt 0 ]; then
      for id in "${queue[@]:$at}"; do [ -n "${CLOUD_HOME[$id]:-}" ] || ready=$((ready + 1)); done
      size=${size:-$CLOUD_SIZE}
      room=$(($(cloud_out) + (ready + size - 1) / size - base))
      [ "$more" -le "$room" ] || more=$room
    fi
    [ "$more" -gt 0 ] || more=0
  fi
  [ "$more" = "$was" ] || { echo "$more" >"$CLOUD_DIR/.extra" && mv "$CLOUD_DIR/.extra" "$CLOUD_DIR/extra"; }
}

# Whether the lane may send new work: the setting wants batches out, and the quota allows runs. The width here may be 0
# for this machine's own sake (its hours, disk, memory), which is no reason to send none. A pause, a usage hold or a
# deadline stops the pool, and cloud_tick with it.
cloud_open() {
  [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 1
  cloud_want
  [ "$CLOUD_WANT" -gt 0 ] && { [ "${wide:-0}" -gt 0 ] || [ "${WIDE_PACE:-0}" -gt 0 ]; }
}

# Whether queue[at] is there and may start here: 0, and 1 when all that is queued waits for the cloud (or nothing
# is), 2 while that is not known. With the setting at 0 any may. Home's puzzles are brought to the front when queue[at] is none, or takes a session
# to itself: those that share one first, then the whole ones (CLOUD_HOME's "whole"), each in the order they stand. A
# conversation begun here, or a finished fill, goes on here whoever could take its puzzle.
cloud_next() {
  local id f mine=() whole=() rest=()
  local -A begun=()
  [ "$at" -lt "${#queue[@]}" ] || return 1
  [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 0
  cloud_want
  [ "$CLOUD_WANT" -gt 0 ] || return 0
  id="${queue[$at]}"
  case "${CLOUD_HOME[$id]:-}" in ''|whole|waits) ;; *) return 0 ;; esac
  for f in "$RUNS"/*.sid "$RUNS"/*.fill /tmp/ct-prereset-*.resume; do
    [ -s "$f" ] || continue
    f="${f##*/}" f="${f#ct-prereset-}"
    begun[${f%.*}]=1
  done
  [ -z "${begun[$id]:-}" ] || return 0
  for id in "${queue[@]:$at}"; do
    if [ -z "${begun[$id]:-}" ] && [ "${CLOUD_HOME[$id]:-}" = whole ]; then whole+=("$id")
    elif [ -z "${begun[$id]:-}" ] && [ "${CLOUD_HOME[$id]:-}" = waits ]; then rest+=("$id")
    elif [ -n "${CLOUD_HOME[$id]:-}${begun[$id]:-}" ]; then mine+=("$id"); else rest+=("$id"); fi
  done
  mine+=(${whole[@]+"${whole[@]}"})
  if [ ${#mine[@]} -eq 0 ]; then
    [ "$CLOUD_GATE" = 1 ] || return 2
    return 1
  fi
  queue=("${queue[@]:0:$at}" "${mine[@]}" ${rest[@]+"${rest[@]}"})
}

# At the launch of puzzle $1: whether the cloud can do it after all, so that no run starts here. One that was brought here
# for the launch's checks to refuse (KINDS' "refused") and that they let by; and one whose conversation is not on this
# machine (the cloud's own, one a day old, or one deleted). What that left is kept for the cloud's next run on it.
cloud_only() {   # id
  local sid="$RUNS/$1.sid"
  [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 1
  cloud_want
  [ "$CLOUD_WANT" -gt 0 ] || return 1
  case "${CLOUD_HOME[$1]:-}" in 1|whole) return 1 ;; esac
  if [ -s "$sid" ] && ! worker_stale "$sid" && session_exists "$(worker_sid "$sid")"; then return 1; fi
  worker_forget "$sid"
  rm -f "/tmp/ct-prereset-$1.resume"
  unset "CLOUD_HOME[$1]"
}

# Whether the hints of $1 that do not validate get no run here to mend them (puzzle_worker.sh worker_fix): they were
# written in the cloud, so it would start from nothing. Its failing clues are dropped, and are due again.
no_fix_here() {   # id sidfile
  cloud_want
  [ "$CLOUD_WANT" -gt 0 ] && [ -s "$2" ] && ! session_exists "$(worker_sid "$2")"
}

# Of the queue, what home may start, for the pool's line: " (N for home)" while the rest waits for the cloud.
cloud_share() {
  local id n=0 waits=0 say=""
  [ "$CLOUD_GATE" = 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 0
  for id in "${queue[@]:$at}"; do
    case "${CLOUD_HOME[$id]:-}" in
      1|whole|begun) n=$((n + 1)) ;;
      waits) waits=$((waits + 1)) ;;
    esac
  done
  [ "$waits" = 0 ] || say=", $waits being prepared"
  echo " ($n for home$say)"
}

# Whether the cloud may be sent work and nothing queued is for it: every puzzle that is left is home's. For the cloud
# the queue is empty then, however many wait here for this machine's own few runs.
cloud_starved() {
  local id
  [ "$CLOUD_GATE" = 1 ] && cloud_open || return 1
  for id in "${queue[@]:$at}"; do [ -n "${CLOUD_HOME[$id]:-}" ] || return 1; done
}

# Ask beside the pool whose the queue's puzzles are.
cloud_ask() {
  local f most=()
  rm -f "$CLOUD_DIR"/home-*   # what one left whose burn was re-execed
  f="$CLOUD_DIR/home-${EPOCHREALTIME/[.,]/}"
  printf '%s\n' "${queue[@]:$at}" >"$f.in"
  # With no answer yet nothing starts here, so the first goes ahead without the turn in the end. A later one waits.
  [ -n "$CLOUD_GATE" ] || most=(600)
  # By the runner's facts it reads a few files, and waits for nobody.
  ( python3 tools/burn_facts.py fresh || whole_set_turn "whose the queue's puzzles are" ${most[@]+"${most[@]}"}
    CT_BURN_RUNS="$RUNS" tools/low_cpu.sh python3 tools/cloud_burn.py home <"$f.in" >"$f.out"
    echo "$?" >"$f.rc" ) 9>&- &
  CLOUD_ASK_PID=$! CLOUD_ASKING=$f
}

# Its answer: what may start here from now on. One that failed changes nothing, and is asked again in its time.
# What rests (cloud_burn.py RESTING) leaves the queue: it would keep the pool from the work behind it for a day.
cloud_answered() {
  local f="$CLOUD_ASKING" id kind what="" word="" say rest=()
  [ -n "$f" ] || return 0
  if ! kill -0 "$CLOUD_ASK_PID" 2>/dev/null; then [ -s "$f.rc" ] || echo killed >"$f.rc"; fi
  [ -s "$f.rc" ] || return 0
  CLOUD_ASKING=""
  if [ "$(<"$f.rc")" = 0 ] && read -r what word <"$f.out" && [ "$what" = own ]; then
    CLOUD_GATE=1 CLOUD_HOME=()
    while read -r id kind; do CLOUD_HOME[$id]=${kind:-1}; done < <(tail -n +2 "$f.out")
    [ "$word" = 0 ] || CLOUD_ASK_US=0   # it had no time to read them all: asked again at once
    say="only what the cloud cannot take starts here"
    if grep -q ' resting$' "$f.out"; then
      for id in "${queue[@]:$at}"; do [ "${CLOUD_HOME[$id]:-}" = resting ] || rest+=("$id"); done
      queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"})
    fi
  elif [ "$what" = all ]; then
    say="home takes everything: $word"
  else
    say="it could not be told whose the puzzles are: as last told"
  fi
  rm -f "$f".{in,out,rc}
  [ "$say" = "$CLOUD_SAID" ] || echo "--- $say$(cloud_share) ---"
  CLOUD_SAID=$say
}

# The ids lent out, one per line: a re-plan does not queue them again (pool_replan).
cloud_ids() { [ ! -d "$CLOUD_DIR/lease" ] || ls "$CLOUD_DIR/lease"; }

# stdin without the ids lent out, and without those that wait for the cloud: what a bag may take (pool_bag).
cloud_unleased() {
  local id
  if [ -d "$CLOUD_DIR/lease" ]; then grep -vxFf <(cloud_ids) || true; else cat; fi |
    if cloud_want; [ "$CLOUD_WANT" -gt 0 ] && [ "$WAVE_WHAT" = Annotate ]; then
      grep -xFf <(for id in "${!CLOUD_HOME[@]}"; do case "${CLOUD_HOME[$id]}" in 1|whole) echo "$id" ;; esac; done) || true
    else cat; fi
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

# The committed state of puzzle $1's file, as its blob. The folder says where it is: git reads its whole index for that.
cloud_blob() {
  local f
  f=$(compgen -G "$(puzzle_spec "$1")" | head -n 1)
  [ -z "$f" ] || git rev-parse -q --verify "HEAD:$f" || true
}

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

# The result in $1, of kind $2, laid out as a run of the pool that has ended leaves its work: its records beside
# $RUNS/<first id>, its output beside /tmp/ct-prereset-<first id>, its annotations in tools/. $3... are its puzzles.
cloud_unpack() {   # in kind id...
  local in="$1" kind="$2" id part rec="$RUNS/$3" run="/tmp/ct-prereset-$3"
  local -a keep=("${@:3}")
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
    id="$3"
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
    [ "$kind" != bag ] || printf '%s\n' "${keep[@]}" >"$rec.bag"
    cat "$in/sid" >"$rec.sid"
  fi
}

# The preamble readings the session made before its hints (grants/ in $1), checked and committed as one made here is
# (worker_read_preambles), so that the hints after it cannot change it. 1 when one is refused or not committed: then
# no hint of the result is applied, as at home none is written.
cloud_readings() {   # in id...
  local in="$1" run="/tmp/ct-prereset-$2" read rc=0 part
  shift
  read=$(python3 tools/cloud_burn.py readings "$in" "$@" 2>>"$run.txt") || rc=1
  [ -n "$read" ] || return "$rc"
  # shellcheck disable=SC2086  # one id per word
  worker_commit_readings $read || return 1
  # What tells a landed puzzle (cloud_settle) is its file committed anew: from here on, by the hints.
  if [ -s "$in/landing" ]; then
    { head -n 1 "$in/landing"; for part in "$@"; do echo "$part $(cloud_blob "$part")"; done; } >"$in/.landing" &&
      mv "$in/.landing" "$in/landing"
  fi
  return "$rc"
}

# The result in $1 (cloud_unpack) put on its committed puzzles, and the second look's calls that are still wanted
# made. Leaves its exit status in the run's .rc, a solve's worker_apply status in its .apply.
cloud_apply() {   # in kind id...
  local in="$1" kind="$2" id="$3" run="/tmp/ct-prereset-$3" rc applied
  rc=$(<"$in/rc")
  if [ -d "$in/grants" ] && ! cloud_readings "$in" "${@:3}"; then
    echo 1 >"$run.rc"
    return 1
  fi
  if [ "$kind" = solve ]; then
    if [ "$rc" -eq 0 ]; then
      python3 tools/own_rows.py graft "$id" "$in/rows"
      pool_apply_fill "$id"; applied=$?; echo "$applied" >"$run.apply"
      [ "$applied" -ne 0 ] || pool_ask_looks "$id"
    fi
  # A bag stopped by its turn limit ships what it finished (handle_failed_run), as at home.
  elif [ "$rc" -eq 0 ] || { [ "$kind" = bag ] && grep -q "Reached max turns" "$run.txt"; }; then
    python3 tools/cloud_burn.py hints "$in" "${@:3}"
    pool_ask_looks "$id"
  fi
  echo "$rc" >"$run.rc"
  return "$rc"
}

# Puzzles a GitHub runner checked and published (tools/cloud_publish.sh; cloud_burn.py poll learns of them): what
# their commit changes in the ledgers here, as worker_finish does for one committed here.
cloud_published() {
  local id reopened
  local -a ids=() clean=() back=()
  if [ ! -s "$CLOUD_DIR/.published" ]; then   # there when a stop came before the last ones were settled
    [ -s "$CLOUD_DIR/published" ] || return 0
    ( flock 7 && mv "$CLOUD_DIR/published" "$CLOUD_DIR/.published" ) 7>>"$CLOUD_DIR/lock" || return 0
  fi
  while read -r id reopened; do
    ids+=("$id")
    if [ -n "$reopened" ]; then back+=("$id"); else clean+=("$id"); fi
  done <"$CLOUD_DIR/.published"
  worker_settle_clean ${clean[@]+"${clean[@]}"}
  # One sent back to be solved again is not finished: its next solve, not this, is what the closing --tighten records.
  WORKER_COMMITTED_IDS="" worker_settle_clean ${back[@]+"${back[@]}"}
  for id in "${ids[@]}"; do pool_forget "$id"; done
  rm -f "$CLOUD_DIR/.published"
  echo "  [${ids[*]}] checked and published in the cloud"
}

# What the cloud published leaves the queue while this tree still has the old file (cloud_burn.py LANDED). Neither
# home nor a batch may take it, so a queue of nothing else would wait for the hourly sync; emptied, the pool ends
# its round and syncs at once.
cloud_unqueue_landed() {
  local f batch id rest=()
  local -A gone=()
  [ "$at" -lt "${#queue[@]}" ] || return 0
  for f in "$CLOUD_DIR"/lease/*; do
    { read -r _ batch _ <"$f"; } 2>/dev/null && [ "$batch" = landed ] && gone[${f##*/}]=1
  done
  [ ${#gone[@]} -gt 0 ] || return 0
  for id in "${queue[@]:$at}"; do [ -n "${gone[$id]:-}" ] || rest+=("$id"); done
  queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"})
}

# Land the result in/$1, but for the puzzles master has already (cloud_burn.py there). A puzzle of it that master
# changed since the run read it: the result is about another puzzle, so its part goes and the puzzle is the queue's
# again. The rest are landed as one run of the pool, a bag's under the first of them.
cloud_land() {   # the id the result came under
  local in="$CLOUD_DIR/in/$1" kind id ids=() there=() moved=() keep=() specs=() part changed line
  local -A why=()
  [ -s "$in/ids" ] || echo "$1" >"$in/ids"
  mapfile -t ids <"$in/ids"
  kind=$(cat "$in/kind" 2>/dev/null || echo solve)
  # What master has answered or hinted already is settled here: not landed, not judged, not queued again.
  # But a solve whose puzzle another source answered has its hints landed (cloud_burn.mend): it is a bag from here
  # on, or waits for this tree to have those answers.
  rm -f "$in/waits"
  while read -r id line; do there+=("$id") why[$id]=$line
  done < <(python3 tools/cloud_burn.py there "$kind" "$(<"$in/base")" "${ids[@]}")
  if [ -e "$in/waits" ]; then
    echo "  [${ids[*]}] answered on master by another source: its hints wait for this tree to have the answers"
    return 0
  fi
  kind=$(cat "$in/kind" 2>/dev/null || echo solve)
  if [ ${#there[@]} -gt 0 ]; then
    for id in "${there[@]}"; do echo "  [$id] on master already, nothing of that result is landed: ${why[$id]}"; done
    for id in "${ids[@]}"; do [[ " ${there[*]} " == *" $id "* ]] || keep+=("$id"); done
    [ ${#keep[@]} -gt 0 ] || return 0
    ids=("${keep[@]}") keep=()
  fi
  # One held as its clues alone has its record to go by, until it is filed.
  for id in "${ids[@]}"; do specs+=("$(puzzle_spec "$id")" "$(clues_spec "$id")"); done
  if [ -e "$in/mended" ]; then
    echo "  [${ids[*]}] answered by another source while the cloud had it: $(<"$in/mended") of its hints explain those answers and are landed"
    keep=("${ids[@]}")
  elif changed=$(git diff --name-only "$(<"$in/base")" HEAD -- "${specs[@]}" 2>/dev/null); then
    for id in "${ids[@]}"; do
      # A reading of its preamble alone, this result's own (a landing that was stopped after it) or another's, moves no
      # clue, and another's hints move none that hints here are about.
      case "$changed" in
        *"/$id.json"*)
          if python3 tools/cloud_burn.py still-about "$in" "$id"; then keep+=("$id"); else moved+=("$id"); fi ;;
        *) keep+=("$id") ;;
      esac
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
  cloud_unpack "$in" "$kind" "${keep[@]}"
  id="${keep[0]}"
  { echo "$$ $id"; for part in "${keep[@]}"; do echo "$part $(cloud_blob "$part")"; done; } >"$in/landing"
  pool_mark
  cloud_apply "$in" "$kind" "${keep[@]}" &
  [ "$kind" != solve ] || POOL_SOLVING[$!]=1
  POOL_RUNS[$!]="$id"
  POOL_CLOUD[$!]=1
  case "$kind" in
    solve) echo "  [$id] landing what the cloud solved" ;;
    *) echo "  [${keep[*]}] landing the hints the cloud wrote" ;;
  esac
}

# The ids a batch gave back go to the front of the queue, unless it has them already: the next batch takes them.
cloud_requeue() {
  local id back=() ids=()
  local -A have=()
  [ -s "$CLOUD_DIR/freed" ] || return 0
  ( flock 7 && mv "$CLOUD_DIR/freed" "$CLOUD_DIR/.freed" ) 7>>"$CLOUD_DIR/lock" || return 0
  mapfile -t ids <"$CLOUD_DIR/.freed"
  rm -f "$CLOUD_DIR/.freed" "$CLOUD_DIR/again"   # the second is for a shell on older code
  for id in "${queue[@]:$at}" ${POOL_RUNS[@]+"${POOL_RUNS[@]}"}; do have[$id]=1; done
  for id in "${ids[@]}"; do
    [ -n "$id" ] && [ -z "${have[$id]:-}" ] && [ ! -e "$CLOUD_DIR/lease/$id" ] || continue
    have[$id]=1
    back+=("$id")
  done
  CLOUD_ASK_US=0   # one may have been sent often enough to rest
  [ ${#back[@]} -gt 0 ] || return 0
  queue=("${queue[@]:0:$at}" "${back[@]}" "${queue[@]:$at}")
  echo "  ${#back[@]} puzzles the cloud gave back are next in the queue"
}

# This host's one turn for a pass over most of the puzzle set (tools/whole_set.py), waited for and then held on
# descriptor 7 by the subshell that calls this and by what it runs: over when they end, however they end.
# With seconds given it goes ahead without the turn after so many, for a pass the pool stands still for.
whole_set_turn() {   # who [seconds]
  local slot
  slot=$(python3 tools/whole_set.py path 2>/dev/null) && [ -n "$slot" ] || return 0
  { exec 7<>"$slot"; } 2>/dev/null || return 0
  python3 tools/whole_set.py wait 7 "$@" || true
}

# How many batches are out.
cloud_out() { cat "$CLOUD_DIR"/batch/*.json 2>/dev/null | grep -vc '"closed"'; }

# Those of the ids on stdin that a run at home has begun: its launch looked for a lease before there was one.
cloud_begun() {
  local id
  while read -r id; do
    { [ -s "$RUNS/$id.sid" ] || cat "$RUNS"/*.bag 2>/dev/null | grep -qxF -- "$id"; } && echo "$id"
  done
}

# Fill the setting beside the pool: pick a batch and send it, till enough are out, one finds too few or one does not
# start. The pool's shell only starts this and hears of it (cloud_picked). It can stand still for minutes, in a
# reload's sync above all, and what waited for it then was not sent (2026-12-27: no batch in 90 minutes). A re-exec of
# the shell leaves this at work, on the code and the queue it began with, so it starts no pick after CLOUD_FILL_SECS:
# one went on for over two hours, a batch at a time, after the lane had learnt to fill five in one pick (2026-12-27).
# It ends after the batch at hand when the pool takes its `go` file away or is gone.
# The host's turn (whole_set_turn) is not asked for: a pick reads a few hundred puzzles, and ones over the whole
# set held it up for nine minutes. The queue it is given is the one past the launches now due (none of what waits for
# the cloud is): all of it, as the pick skips for nothing what an earlier one ruled out.
cloud_pick() {
  local name from=$((at + wide)) f
  [ "$CLOUD_GATE" != 1 ] || from=$at
  name="$(date +%m%d-%H%M%S)-$RANDOM"
  rm -f "$CLOUD_DIR"/pick-*   # what a pick left whose burn was stopped: its leases run out by themselves
  f="$CLOUD_DIR/pick-$name"
  printf '%s\n' "${queue[@]:$from}" >"$f.in"
  : >"$f.go"
  ( cloud_fill "$name" "$f" "$(burn_model)"
    : >"$f.done" ) 9>&- &
  CLOUD_FILL_PID=$! CLOUD_FILLING=$name
}

cloud_fill() {   # name file-prefix model: each batch's ids are in FILE.sent-BATCH once it is out
  local batch="$1" f="$2" n=0 back ids=() names=() going=() last=$((SECONDS + CLOUD_FILL_SECS))
  # The pool reads the disk only when nobody else does, which on a busy host is minutes for a second's work. This little is not left so.
  ! command -v ionice >/dev/null 2>&1 || ionice -c2 -n7 -p "$BASHPID" 2>/dev/null
  while [ ! -e "$f.unsent" ] && [ -e "$f.go" ] && kill -0 $$ 2>/dev/null && cloud_want && [ "$(cloud_out)" -lt "$CLOUD_WANT" ]; do
    [ "$n" = 0 ] || batch="$1-$n"
    n=$((n + 1))
    # All that are wanted out of one pick: each reads the ledgers and hundreds of puzzles.
    CT_BURN_RUNS="$RUNS" python3 tools/cloud_burn.py pick "$batch" $((CLOUD_WANT - $(cloud_out))) <"$f.in" >"$f.out" ||
      { python3 tools/cloud_burn.py pick-failed "$batch"; break; }
    mapfile -t names < <(cut -d' ' -f1 "$f.out" | uniq | grep .)
    [ ${#names[@]} -gt 0 ] || break
    for batch in "${names[@]}"; do
      sed -n "s/^$batch //p" "$f.out" >"$f.ids"
      back=$(cloud_begun <"$f.ids")
      # shellcheck disable=SC2086
      [ -z "$back" ] || python3 tools/cloud_burn.py free "$batch" $back
      mapfile -t ids < <(grep -vxFf <(printf '%s\n' "$back" | grep .) "$f.ids")
      [ ${#ids[@]} -gt 0 ] || continue
      # Side by side: one takes two to four minutes, nearly all of it waiting for the disk and for GitHub, while a
      # batch is home in twenty. The next pick is made while the last of these still go: waiting for them all between
      # picks, which take minutes too, left a third of the places empty.
      if [ ${#going[@]} -ge "$CLOUD_SENDS" ]; then wait "${going[0]}"; going=("${going[@]:1}"); fi
      # After one that is not sent, those behind it are given back too.
      if [ -e "$f.unsent" ] || ! { [ -e "$f.go" ] && kill -0 $$ 2>/dev/null; }; then
        : >"$f.unsent"
        python3 tools/cloud_burn.py free "$batch" "${ids[@]}"
        continue
      fi
      ( if CT_CLOUD_MODEL="$3" CT_CLOUD_EFFORT="$ANNOTATE_EFFORT" python3 tools/cloud_burn.py send "$batch" "${ids[@]}"; then
          printf '%s\n' "${ids[@]}" >"$f.new-$batch" && mv "$f.new-$batch" "$f.sent-$batch"
        else : >"$f.unsent"; fi ) &
      going+=("$!")
    done
    [ "$SECONDS" -lt "$last" ] || break
  done
  # The filler has ended (FILE.done) only once every batch is out: cloud_picked then clears its files.
  [ ${#going[@]} -eq 0 ] || wait "${going[@]}"
}

# What cloud_pick has sent leaves the queue, at every turn; one the pool started before its lease was there to see is
# given back. Once it has ended, one the launch passed over for a lease that was then dropped is queued.
cloud_picked() {
  local name="$CLOUD_FILLING" id sent rest=() ended=0
  local -A mine=()
  [ -n "$name" ] || return 0
  if [ -e "$CLOUD_DIR/pick-$name.done" ] || ! kill -0 "$CLOUD_FILL_PID" 2>/dev/null; then ended=1; fi   # killed: a batch not sent runs out
  for sent in "$CLOUD_DIR/pick-$name".sent-*; do
    [ -e "$sent" ] || continue
    while read -r id; do
      mine[$id]=1
      ! cloud_running "$id" || python3 tools/cloud_burn.py free "${sent##*.sent-}" "$id"
    done <"$sent"
    rm -f "$sent"
    CLOUD_PICK_US=0  # there was work to send: a setting not yet filled gets its next batch at once
  done
  if [ ${#mine[@]} -gt 0 ]; then
    for id in "${queue[@]:$at}"; do [ -n "${mine[$id]:-}" ] || rest+=("$id"); done
    queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"})
    for id in "${!mine[@]}"; do unset "CLOUD_SKIPPED[$id]"; done
  fi
  # One far past its time is on old code, or hangs. It finds its `go` gone and sends nothing more; what it had leased runs out.
  if [ "$ended" = 0 ] && [ $(($(date +%s) - $(stat -c %Y "$CLOUD_DIR/pick-$name.in" 2>/dev/null || date +%s))) -gt $((2 * CLOUD_FILL_SECS)) ]; then
    echo "cloud: the filler $name is at work for over $((2 * CLOUD_FILL_SECS / 60)) min: a new one takes over"
    ended=1
  fi
  [ "$ended" = 1 ] || return 0
  CLOUD_FILLING=""
  rm -f "$CLOUD_DIR/pick-$name".*
  rest=()
  for id in "${!CLOUD_SKIPPED[@]}"; do [ -e "$CLOUD_DIR/lease/$id" ] || rest+=("$id"); done
  CLOUD_SKIPPED=()
  queue=("${queue[@]:0:$at}" ${rest[@]+"${rest[@]}"} "${queue[@]:$at}")
  [ "$CLOUD_PICK_US" = 0 ] || CLOUD_ASK_US=0   # what it found the launch checks to refuse is home's to put on record
}

# Make the queue's puzzles ready that wait for code alone, beside the pool, so that a pick takes only what is ready.
# Nothing starts on them here meanwhile (cloud_burn.KINDS "waits"), so a step that fails is said; burn_log.py rings when
# none gets done. The two are beside each other, as they wait for different things: a cut for the media disk, for minutes.
cloud_ready() {   # queue ids...
  local now=${EPOCHREALTIME/./}
  [ $((now - CLOUD_READY_US)) -ge $((CLOUD_READY_SECS * 1000000)) ] || return 0
  CLOUD_READY_US=$now
  if [ -z "$CLOUD_POSTS_PID" ] || ! kill -0 "$CLOUD_POSTS_PID" 2>/dev/null; then
    ( cloud_posts "$@" ) 9>&- &
    CLOUD_POSTS_PID=$!
  fi
  if [ -s "$CLOUD_DIR/pictures" ] && { [ -z "$CLOUD_CUT_PID" ] || ! kill -0 "$CLOUD_CUT_PID" 2>/dev/null; }; then
    ( cloud_cut "$@" ) 9>&- &
    CLOUD_CUT_PID=$!
  fi
}

# File and commit the answers cached blog posts give that the runner did not file (tools/file_posts.sh).
cloud_posts() {   # queue ids...
  local ids rc=0
  ids=$(printf '%s\n' "$@" | CT_BURN_RUNS="$RUNS" python3 tools/cloud_burn.py posts) || rc=1
  # shellcheck disable=SC2086  # one id per word
  [ -z "$ids" ] || worker_in_turn worker_commit_posts $ids || rc=1
  [ "$rc" = 0 ] || alert "the cloud lane could not file the answers cached blog posts give, so those puzzles wait — see .prereset.debug.log."
}

# Cut the page pictures of those lent with them.
cloud_cut() {   # queue ids...
  printf '%s\n' "$@" | CT_BURN_RUNS="$RUNS" python3 tools/cloud_burn.py cut ||
    alert "the cloud lane could not cut page pictures, so those puzzles wait — see .prereset.debug.log."
}

# One turn of the lane. $1 is 1 when the pool is stopping: what has ended is settled, nothing new starts.
cloud_tick() {   # stop
  local now=${EPOCHREALTIME/[.,]/} busy=0 held=0 looks=0 landing=0 dir line run
  local -a home
  [ -d "$CLOUD_DIR" ] && [ "$DRY_RUN" != 1 ] && [ "$WAVE_WHAT" = Annotate ] || return 0
  if [ -n "$CLOUD_FILLING" ] && { [ "${1:-0}" != 0 ] || ! cloud_open; }; then rm -f "$CLOUD_DIR/pick-$CLOUD_FILLING.go"; fi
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
  cloud_published
  [ "${1:-0}" = 0 ] || return 0
  cloud_requeue
  cloud_unqueue_landed
  ! declare -p POOL_LANDING >/dev/null 2>&1 || landing=${#POOL_LANDING[@]}
  mapfile -t home < <(ls -tr "$CLOUD_DIR"/in/*/base 2>/dev/null)   # the longest home first
  for dir in "${home[@]%/base}"; do
    [ "$busy" -lt "$CLOUD_LAND_MAX" ] && [ $((busy + landing)) -lt "${POOL_LANES:-99}" ] && [ "$held" -lt "$CLOUD_HOLD_MAX" ] || break
    [ -s "$dir/base" ] && [ ! -e "$dir/landing" ] || continue
    [ ! -e "$dir/waits" ] || [ "$(<"$dir/waits")" != "$(git rev-parse HEAD)" ] || continue
    [ "$looks" -lt "$CLOUD_LOOK_MAX" ] || [ -e "$dir/asked" ] || continue
    cloud_land "${dir##*/}"
    busy=$((busy + 1)) held=$((held + 1))
  done
  cloud_picked
  cloud_answered
  cloud_want
  if [ "$CLOUD_WANT" = 0 ]; then
    [ -z "$CLOUD_GATE" ] || echo "--- the cloud's setting is 0: home takes everything ---"
    CLOUD_GATE="" CLOUD_SAID="" CLOUD_ASK_US=0
  elif [ -z "$CLOUD_ASKING" ] && [ $((now - CLOUD_ASK_US)) -ge $((CLOUD_ASK_SECS * 1000000)) ] && [ "$at" -lt "${#queue[@]}" ]; then
    CLOUD_ASK_US=$now
    cloud_ask
  fi
  if compgen -G "$CLOUD_DIR/batch/*.json" >/dev/null && [ $((now - CLOUD_POLL_US)) -ge $((CLOUD_POLL_SECS * 1000000)) ] &&
     { [ -z "$CLOUD_POLL_PID" ] || ! kill -0 "$CLOUD_POLL_PID" 2>/dev/null; }; then
    CLOUD_POLL_US=$now
    ( tools/low_cpu.sh python3 tools/cloud_burn.py poll ) 9>&- &
    CLOUD_POLL_PID=$!
  fi
  if [ "$CLOUD_WANT" != 0 ] && [ "$at" -lt "${#queue[@]}" ] && cloud_open; then cloud_ready "${queue[@]:$at}"; fi
  if [ $((now - CLOUD_SAY_US)) -ge $((CLOUD_SAY_SECS * 1000000)) ]; then
    CLOUD_SAY_US=$now
    line=$(python3 tools/cloud_burn.py status)
    [ -z "$line" ] || echo "--- cloud: $line ---"
  fi
  cloud_width
  # A new batch: under the setting, with none being picked, and only while the quota allows runs.
  cloud_open && [ -z "$CLOUD_FILLING" ] &&
    [ $((now - CLOUD_PICK_US)) -ge $((CLOUD_PICK_SECS * 1000000)) ] || return 0
  [ "$(cloud_out)" -lt "$CLOUD_WANT" ] || return 0
  CLOUD_PICK_US=$now
  cloud_pick
}
