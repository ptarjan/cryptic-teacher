# shellcheck shell=bash
# One puzzle's model work: annotate it, solving it cold first in that same turn
# when it has no key, and check, commit and push what the run left. Sourced by
# the nightly (tools/daily_update.sh) and the burn (tools/prereset_backfill.sh),
# which differ only in which ids they pick, when, how many at once and how they
# pace themselves. This is the only file that runs a model on
# tools/solve_prompt.md or tools/annotate_prompt.md, and
# tests/test_puzzle_worker.sh holds it to that.
#
# A cold solve runs only inside the turn that annotates the same puzzle, never
# as a pick of its own: working an answer out and explaining how it was worked
# out are the same reasoning, so one turn does both. The run applies its own
# fill to have a grid to annotate; worker_apply then checks that fill again
# from the committed puzzle, and nothing built on a fill it refuses ships.
#
# The caller sets WORKER_MODEL, WORKER_EFFORT, WORKER_JOB (its name in alerts)
# and WORKER_WRAP (a command prefix such as "nice -n 19" or "timeout 90m", or
# empty), has CLAUDE_HEADLESS and alert() defined and tools/claude_session.sh
# sourced, and runs from the repo root. It may define on_fix_run, called
# with 1 and 0 around a validation-fix run. It may set WORKER_ASKED, the file the
# second look's calls were made into ahead of worker_finish (second_look.py --ask).
#
# A bag is one conversation that annotates the missing clues of several tail
# puzzles at once (tools/prereset_plan.py bag_of): the caller names its puzzles,
# one per line, in <job dir>/<leader>.bag beside the leader's sid file. The
# leader's id names the conversation, its sid file, its log and its note; every
# per-puzzle step below (set aside, put back, failed, finish) runs once per
# puzzle still listed there, each puzzle validated on its own and all that
# validated committed together as one "Annotate N puzzles: ..." commit
# (worker_commit_batch: a commit per puzzle floods origin), and a puzzle that fails costs only itself: it is left out of the
# batch. worker_bag_ids lists them.
#
# What stays the caller's is only scheduling: which ids, when, how many at
# once, the usage gates, and what to do with an id after each step's verdict.
#
# A conversation is named by a sid file: "<session id>", or "<session id> solve"
# for one that began with a cold solve, which has no web on any of its turns.
# Every turn sends tools/annotate_prompt.md as its system prompt, so a resume's
# cached prefix always matches.

# The bag's batch: the ids _worker_finish queued instead of committing (while
# WORKER_BATCH_ON is set), and what each needs settled once committed.
WORKER_BATCH_ON=""
WORKER_BATCH_IDS=()
declare -gA WORKER_BATCH_POST=()
# id -> the reprint partners worker_carry gave answers to, committed with it.
declare -gA WORKER_CARRIED=()

# Checks of one puzzle that run back to back are run ahead in one Python start (tools/check_chain.py), their
# results left in the folder WORKER_CHAIN names. worker_check is each one's call site: the same command, with
# the status and output the chain has for exactly it, else run now.
WORKER_CHAIN=""
worker_chain() {   # fill|finish args...
  worker_chain_end
  [ -f tools/check_chain.py ] || return 0
  WORKER_CHAIN=$(mktemp -d "${TMPDIR:-/tmp}/cryptic-chain.XXXXXX") || { WORKER_CHAIN=""; return 0; }
  python3 tools/check_chain.py "$1" "$WORKER_CHAIN" "${@:2}" || true
}
worker_chain_end() { [ -z "$WORKER_CHAIN" ] || rm -rf "$WORKER_CHAIN"; WORKER_CHAIN=""; }
worker_check() {   # step tools/x.py args...
  local r="$WORKER_CHAIN/$1" rc
  shift
  if [ -z "$WORKER_CHAIN" ] || [ ! -f "$r.rc" ] || [ "$(<"$r.argv")" != "$*" ]; then
    python3 "$@"
    return
  fi
  [ ! -s "$r.out" ] || cat "$r.out"
  [ ! -s "$r.err" ] || cat "$r.err" >&2
  rc=$(<"$r.rc")
  rm -f "$r".{rc,argv,out,err}
  return "$rc"
}

worker_sid() { local sid _; [ -s "$1" ] && read -r sid _ <"$1" && printf '%s\n' "$sid"; }
worker_kind() { local _ kind=""; [ -s "$1" ] && read -r _ kind _ <"$1"; printf '%s\n' "$kind"; }

# --- interrupted runs ----------------------------------------------------------
# A run can be stopped from outside (a restart, its unit's time limit) with its
# conversation on disk and its edits in a tree the next start resets. So every
# conversation's sid file lives beside the checkout all trees share,
# .ct-runs/<job>/<id>.sid, with <id>.tree (the tree it runs in) and <id>.fill
# (a cold solve's fill). Not in the git dir: the run writes its fill there
# itself, and Claude Code refuses any write under .git as a sensitive file. It is forgotten when the puzzle's fate is settled
# (worker_finish, a rejected solve, a dropped run); one still there when its id
# is next launched is an interrupted run, and that launch resumes it
# (worker_put_back). A record a day old is dropped instead: its tree has moved on.
worker_runs_root() {   # [tree] -> where every job's records live
  local g
  g="$(git ${1:+-C "$1"} rev-parse --path-format=absolute --git-common-dir)" &&
    printf '%s\n' "$(dirname "$g")/.ct-runs"
}
# The turn limit of a run: 200 for a cold solve; a bag's own (tools/bag_turns.py, from its clue
# count, written beside its sid file as <id>.turns by the pool); 80 otherwise.
worker_max_turns() {   # kind sidfile
  local n
  [ "$1" = solve ] && { echo 200; return; }
  n=$(cat "${2%.sid}.turns" 2>/dev/null)
  case "$n" in ''|*[!0-9]*) echo 80 ;; *) echo "$n" ;; esac
}
worker_runs() {   # job -> its record directory, made if missing
  local d
  d="$(worker_runs_root)/$1" && mkdir -p "$d" && printf '%s\n' "$d"
}
worker_forget() {   # sidfile
  local rec="${1%.sid}"
  [ ! -s "$rec.fill" ] || python3 tools/kept_fill.py stash "${rec##*/}" --fill "$rec.fill" --seen "$rec.clues" || true
  rm -rf "$rec.sid" "$rec.tree" "$rec.fill" "$rec.aside" "$rec.mended" "$rec.bag" "$rec.turns" "$rec.deferred" "$rec.clues"
}
# Whether sid file $1's record holds a finished fill that worker_apply could not
# check because the media disk was away (it returned 4): the fill is applied
# again, with its .model/.effort, before the puzzle is given a model call.
worker_fill_deferred() {   # sidfile
  [ -e "${1%.sid}.deferred" ] && [ -s "${1%.sid}.fill" ]
}
# The puzzles conversation $1 (a sid file) is working: the ones its bag still
# lists, or just its own id when it is not a bag.
worker_bag_ids() {   # sidfile
  local rec="${1%.sid}"
  if [ -s "$rec.bag" ]; then cat "$rec.bag"; else basename "$rec"; fi
}
# The task for a bag of puzzles (tools/annotate_bag_prompt.md): $1 its bag file, one id a line.
worker_bag_task() {   # bagfile
  local task ids
  task=$(<tools/annotate_bag_prompt.md)
  ids=$(tr '\n' ' ' <"$1")
  task="${task//@FIRST@/$(head -n1 "$1")}"
  printf '%s' "${task//@IDS@/${ids% }}"
}
# Take puzzle $2 off conversation $1's bag once its fate is settled; the bag file
# goes with its last puzzle.
worker_bag_drop() {   # sidfile id
  local bag="${1%.sid}.bag" rest
  [ -s "$bag" ] || return 0
  rest=$(grep -vxF -- "$2" "$bag")
  if [ -n "$rest" ]; then printf '%s\n' "$rest" >"$bag"; else rm -f "$bag"; fi
}
# Copy $1 over $2 by a rename, never by writing into $2: a puzzle file may be one inode with
# other checkouts' copies (tools/link_tree.py), and is then read-only. The copy is writable.
worker_put_file() {   # src dest
  local part; part="$(dirname "$2")/.$(basename "$2").$$.part"
  cp -p "$1" "$part" && chmod u+w "$part" && mv -f "$part" "$2" && return 0
  rm -f "$part"
  return 1
}
worker_stale() { [ -n "$(find "$1" -mmin +1440 2>/dev/null)" ]; }

# Copy what an interrupted run left in tree $1 beside its record (sid file $2)
# before anything resets that tree: its puzzle's files as the tree has them
# (edited, new, or a promoted clues-only file deleted), its annotation files,
# its tables of source corrections, and the commit those are edits of.
# Read-only on the tree, and once per record.
worker_set_aside() {   # tree sidfile
  local tree="$1" rec="${2%.sid}" id p
  local -a specs=() names=()
  [ -e "$rec.aside" ] && return 0
  for id in $(worker_bag_ids "$2"); do
    specs+=("$(puzzle_spec "$id")" "$(clues_spec "$id")")
    names+=("tools/_ann_$id.json" "tools/_puzzle_$id.json")
  done
  if ! { mkdir -p "$rec.aside/files" "$rec.aside/rows" &&
         git -C "$tree" rev-parse HEAD >"$rec.aside/base"; }; then
    rm -rf "$rec.aside"
    return 1
  fi
  while IFS= read -r p; do
    [ -f "$tree/$p" ] || continue
    mkdir -p "$rec.aside/files/$(dirname "$p")" && cp -p "$tree/$p" "$rec.aside/files/$p"
  done < <(git -C "$tree" ls-files -m -o --exclude-standard -- "${specs[@]}"
           cd "$tree" && ls "${names[@]}" 2>/dev/null)
  git -C "$tree" ls-files -d -- "${specs[@]}" >"$rec.aside/deleted"
  while IFS= read -r p; do
    git -C "$tree" diff --quiet HEAD -- "$p" && continue
    mkdir -p "$rec.aside/rows/$(dirname "$p")" && cp -p "$tree/$p" "$rec.aside/rows/$p"
  done < <(cd "$tree" && python3 tools/own_rows.py files)
}

# Every record of any job that ran in tree $1, set aside: called before the
# tree is reset (tools/nightly_worktree.sh). Stale records are dropped here.
worker_set_aside_tree() {   # tree
  local runs sid
  runs="$(worker_runs_root "$1")"
  [ -d "$runs" ] || return 0
  for sid in "$runs"/*/*.sid; do
    [ -f "$sid" ] || continue
    if worker_stale "$sid"; then worker_forget "$sid"; continue; fi
    [ "$(cat "${sid%.sid}.tree" 2>/dev/null)" = "$1" ] || continue
    worker_set_aside "$1" "$sid" ||
      echo "could not set aside $(basename "${sid%.sid}")'s interrupted run in $1" >&2
  done
  # What a forgotten record left (an aside, a fill) goes a day after it.
  find "$runs" -mindepth 2 -maxdepth 2 ! -name '*.sid' -mmin +2880 -exec rm -rf {} + 2>/dev/null
  return 0
}

# Before id $1 is launched: when its record (sid file $4) is still there, the
# last run on it was interrupted, and this launch resumes that conversation.
# Its set-aside files come back into this tree only when HEAD holds the
# puzzle's files as the commit they are edits of did: master has not touched
# the puzzle since. Then worker_failed's rule decides what is kept. Writes the
# note to resume with to $3; 0 when there is one, 1 when the id starts fresh.
worker_put_back() {   # id what notefile sidfile
  local id="$1" what="$2" notefile="$3" sidfile="$4" rec="${4%.sid}" sid tree p moved="" m
  [ -s "$sidfile" ] || return 1
  sid=$(worker_sid "$sidfile")
  if worker_stale "$sidfile" || ! session_exists "$sid"; then
    worker_forget "$sidfile"
    return 1
  fi
  tree=$(cat "$rec.tree" 2>/dev/null)
  [ -n "$tree" ] && [ "$tree" != "$(pwd -P)" ] && [ -d "$tree" ] && worker_set_aside "$tree" "$sidfile"
  if [ -d "$rec.aside" ]; then
    local -a specs=()
    for m in $(worker_bag_ids "$sidfile"); do specs+=("$(puzzle_spec "$m")" "$(clues_spec "$m")"); done
    if git diff --quiet "$(cat "$rec.aside/base")" HEAD -- "${specs[@]}" 2>/dev/null; then
      for m in $(worker_bag_ids "$sidfile"); do restore_puzzle "$m"; done
      while IFS= read -r p; do
        mkdir -p "$(dirname "$p")" && worker_put_file "$rec.aside/files/$p" "$p"
      done < <(cd "$rec.aside/files" && find . -type f | sed 's|^\./||')
      while IFS= read -r p; do rm -f "$p"; done <"$rec.aside/deleted"
      for m in $(worker_bag_ids "$sidfile"); do python3 tools/own_rows.py graft "$m" "$rec.aside/rows"; done
    else
      moved=1
    fi
    rm -rf "$rec.aside"
  fi
  echo "  [$id] resuming its interrupted conversation"
  worker_failed "$id" "$what" "$notefile" "$sidfile" \
    "were stopped from outside (the job restarted or hit its time limit)" "$moved"
  return 0
}

# Before a cold solve of id $1 is paid for: a clues-only puzzle whose clue list
# no grid can hold (tools/clues_only.py implausible: an OCR'd light lost or
# doubled) can only end "no single grid holds these answers", after the whole
# solve (grid-search failures were 4.5% of the burn's spend). So it
# is recorded against its inputs instead of run. 0 when it was recorded and
# must not be launched.
worker_implausible() {   # id
  local why
  why=$(python3 tools/clues_only.py implausible "$1") && return 1
  [ -n "$why" ] || return 1
  echo "  [$1] not solving: $why"
  python3 tools/failed_inputs.py record solve "$1" --judged --reason "$why" >/dev/null || true
  return 0
}

# Before an annotate session for id $1 is paid for: a puzzle whose clue text
# belongs to another puzzle than its answers (tools/clue_answer_fit.py: each such
# file costs a session before it withdraws with "every
# clue is from a different puzzle") is recorded against its inputs instead of
# run. The refusal needs the clues to show a NEIGHBOUR's answers (showing
# few of their own would park old puzzles whose clues fit). The reason names
# clue_answer_fit.py, so a fix to it releases the record; --judged, and it also
# releases itself when the puzzle's file is refetched. 0 when it was recorded and must not be launched.
worker_misfiled() {   # id
  local why
  why=$(python3 tools/clue_answer_fit.py check "$1") && return 1
  [ -n "$why" ] || return 1
  echo "  [$1] not annotating: $why"
  python3 tools/failed_inputs.py record annotate "$1" --judged --reason "$why" >/dev/null || true
  return 0
}

# Before an annotate session for id $1 is paid for: a scan-read puzzle whose grid is not half-turn
# symmetric (a white cell read as black at an edge, so a light is short; such a run
# withdraws with "the stored grid is wrong") is recorded against its inputs, held for #cryptic-desktop's
# scan fix (tools/grid_halfturn.py). --judged: the correction of the grid (tools/grid_halfturn.py mend,
# or the reread) changes the puzzle's hash and releases it. 0 when it was recorded and must not be launched.
worker_gridcut() {   # id
  local why
  why=$(python3 tools/grid_halfturn.py check "$1") && return 1
  [ -n "$why" ] || return 1
  echo "  [$1] not annotating: $why"
  python3 tools/failed_inputs.py record annotate "$1" --judged --reason "$why" >/dev/null || true
  return 0
}

# Before an annotate session for id $1 is paid for: a Gale Telegraph or Sunday Telegraph file whose
# stored clue list is the Quick's (the page prints the Quick beside the cryptic; tools/quick_set_held.py asks
# file_archive_org_puzzles.concise_gale of the stored clues, no id list) is recorded against its inputs, held for
# #cryptic-desktop's reread. --judged: the corrected clues change the puzzle's hash and release it.
# 0 when it was recorded and must not be launched.
worker_quickset() {   # id
  local why
  why=$(python3 tools/quick_set_held.py check "$1") && return 1
  [ -n "$why" ] || return 1
  echo "  [$1] not annotating: $why"
  python3 tools/failed_inputs.py record annotate "$1" --judged --reason "$why" >/dev/null || true
  return 0
}

# Read what the preambles of these puzzles let their clues leave out, where none
# is read yet (tools/read_preamble.py: a model run of its own), and commit that
# before the hint run starts: a hint run may not change what is committed, so it
# never grants itself an exception. Non-zero when a reading could not be had or
# committed; its puzzle then waits for the next run, rather than be withdrawn
# for a rule its preamble lifts.
worker_read_preambles() {   # ids...
  local read rc=0
  read=$(python3 tools/read_preamble.py --model "$WORKER_MODEL" --effort "$WORKER_EFFORT" "$@") || rc=1
  [ -n "$read" ] || return "$rc"
  # shellcheck disable=SC2086  # one id per word
  worker_commit_readings $read || rc=1
  return "$rc"
}
# Commit the readings just written to these puzzles' files. Non-zero, with the files put back, when it could not be done.
worker_commit_readings() { worker_commit_files "Read the preamble of" "$@"; }   # ids...
# The same for the answers their blog posts give, just written (cloud_burn.py posts).
worker_commit_posts() { worker_commit_files "File the blog's answers to" "$@"; }   # ids...
worker_commit_files() {   # what ids...
  local what="$1"
  shift
  local id rc=0 subject="$what $1"
  local -a specs all=()
  for id in "$@"; do
    puzzle_specs "$id" specs
    all+=("${specs[@]}")
  done
  index_lock
  if ! git add -A -- "${all[@]}"; then
    git reset -q -- "${all[@]}"
    index_unlock
    rc=1
  else
    if [ $# -gt 1 ]; then subject="$what $# puzzles" WORKER_COMMIT_BODY="$(printf '%s' "$*" | fold -s -w 72)"; fi
    worker_commit "$subject" "${all[@]}" || rc=1
  fi
  [ "$rc" = 0 ] || for id in "$@"; do restore_puzzle "$id"; done
  return "$rc"
}

# The task $1 with the file it has the run read first put after it: every session
# spent a whole model turn on that one Read. The file is the first of $2... the task
# names; with none, or one too long for an argument (Linux takes 128 KB), the task as it was.
worker_with_view() {   # task file...
  local task="$1" view
  shift
  for view in "$@"; do
    [[ "$task" == *"$view"* ]] && [ -s "$view" ] && [ "$(wc -c <"$view")" -lt 90000 ] || continue
    task="${task/Read $view once:/$view is given in full below:}"
    printf '%s\n\n%s in full, so do not Read it:\n\n%s\n' "$task" "$view" "$(<"$view")"
    return
  done
  printf '%s\n' "$task"
}

# Annotate $1, transcript to $2, in the conversation sid file $3 names.
#   $4 the task, worded for a fresh run
#   $5 a note to resume with instead (a retry after a cut-off), or empty
#   $6 for a puzzle with no key: the path the run writes its cold solve's fill
#      to, which worker_apply checks once the run is over
# With a note, a live conversation is resumed with it; anything else starts
# fresh. Web lookup belongs to the annotation of a keyed puzzle and nothing
# else: a clue nobody can parse ships with no teaching ladder, so a solvers'
# blog is worth a fetch as a last resort (tools/annotate_check.py discloses it
# only once every clue but the last few is done, never up front), but a solve
# that reads the answers measures nothing.
# Returns the CLI's exit status (124 when a timeout WORKER_WRAP fired).
worker_annotate() {   # id log sidfile task [note] [fill]
  local id="$1" log="$2" sidfile="$3" prompt="$4" note="${5:-}" fill="${6:-}"
  local sid="" kind="" auto="" sess=() ends=() tools="Read,Write,Edit,Bash(python3 *),Bash(node *)" bag m how packet
  [ -s "$sidfile" ] && read -r sid kind _ <"$sidfile"
  if [ -n "$note" ] && session_here "$sid"; then
    sess=(--resume "$sid")
    prompt="$note"
    touch "$sidfile"
  else
    bag=$id
    [ -s "${sidfile%.sid}.bag" ] && bag=$(cat "${sidfile%.sid}.bag")
    worker_forget "$sidfile"
    [ "$bag" = "$id" ] || printf '%s\n' "$bag" >"${sidfile%.sid}.bag"
    # A run of one puzzle ends at its clean check, with no turn to say so (annotate_check.RUN_COMPLETE):
    # a hook, which is no part of the cached prefix. A bag goes on to its next puzzle, and a resumed
    # conversation may have been sent back for something that check does not see.
    [ "$bag" != "$id" ] || ends=(--settings "$(dirname "${BASH_SOURCE[0]}")/annotate_run_settings.json")
    # The same settings check the file the run Writes, for a keyed puzzle (annotate_check.hook):
    # the run's turn for the check is gone. A cold solve too: its answers are applied before it
    # writes the hints, and the hook leaves a puzzle still without them alone.
    [ "$bag" != "$id" ] || auto=$id
    kind=""
    # The blog post is fetched by code, so a stuck run reads it instead of searching
    # (tools/blog_prefetch.py: one lookup, short timeout, a miss is remembered, never fails).
    [ -n "$fill" ] || timeout 60 python3 tools/blog_prefetch.py "$id" >>"$log" 2>&1 || true
    # A fresh conversation has withdrawn nothing (worker_withdrawn).
    for m in $bag; do rm -f "tools/_withdrawn_$m.txt" "tools/_withdrawn_$m.grant"; done
    if [ -n "$fill" ]; then
      kind=solve
      rm -f "$fill"
      # The method and the clues go in the task: fetching them took each solve two turns.
      how="Read tools/solve_prompt.md and follow it exactly"
      packet=$(python3 tools/solve_packet.py "$id" 2>/dev/null) || packet=""
      if [ -n "$packet" ] && [ "${#packet}" -lt 60000 ]; then
        how="Follow the solve method below exactly"
        packet=$'\n\n'"The solve method (tools/solve_prompt.md):"$'\n\n'"$(<tools/solve_prompt.md)"$'\n\n'"The output of tools/solve_packet.py $id (to see a clue or a crossing again, run it again: a search of puzzles/ is refused):"$'\n\n'"$packet"
      else
        packet=""
      fi
      if worker_kept_fill "$id" && cp "${CT_MAIN_CHECKOUT:-.}/.failed_fills/$id.json" "$fill"; then
        packet+=$'\n\n'"An earlier run already solved this and then withdrew or was refused; its fill is at $fill. Do not solve it again: check it with tools/apply_solution.py, mend only what that refuses or what does not parse, then go on to the annotations. This replaces the cold pass."
      fi
      prompt="Solve the cryptic crossword $id cold first: its answers have not all been published, so there is no key. $how, writing your fill to $fill; WebSearch and WebFetch are refused in this run, and the puzzle file the task names does not exist until the solve is applied: call neither, and do not Read it before then. It ends by handing you this task: $prompt$packet"
    else
      prompt=$(worker_with_view "$prompt" "tools/_bag_${bag%%[[:space:]]*}.txt" "tools/_puzzle_$id.json")
    fi
    if sid=$(session_id); then
      sess=(--session-id "$sid")
      echo "$sid${kind:+ $kind}" >"$sidfile"
      pwd -P >"${sidfile%.sid}.tree"
      # The clues this solve begins on: a fill it leaves answers those (tools/kept_fill.py mark).
      [ -z "$fill" ] || python3 tools/kept_fill.py digest "$id" >"${sidfile%.sid}.clues" 2>/dev/null || true
    fi
  fi
  [ "$kind" = solve ] || tools="$tools,WebSearch,WebFetch"
  # --tools and --disable-slash-commands fix the cached prefix (system prompt,
  # tool definitions, skill and agent listings) to the same bytes for every
  # puzzle and both kinds of run, and drop the tools, skills and agents these
  # runs never use. --allowedTools, not --tools, decides what a run may call.
  # A new conversation starts from the hints an earlier one was paid for.
  local m
  [ "${sess[0]:-}" != --session-id ] || for m in $bag; do
    [ -e "${CT_MAIN_CHECKOUT:-.}/.failed_fills/$m.reuse" ] && python3 tools/kept_fill.py hints "$m" "tools/_ann_$m.json" || continue
    prompt+=$'\n\n'"An earlier run already wrote hints for $m, and they are at tools/_ann_$m.json (this overrides any instruction that the file does not exist yet). Do not write them again: Read it, run python3 tools/annotate_check.py $m, and mend only what it refuses and the clues it says are missing."
  done
  claude_warm "$WORKER_MODEL" "$WORKER_EFFORT"
  # shellcheck disable=SC2086 # $WORKER_WRAP is a command and its arguments, or nothing
  # CT_TASK_PUZZLE: tools/puzzle_paths.py resolve_puzzle reads it, so a bare
  # number the run types that two papers share still means this puzzle.
  rm -f "$log.refused"
  CT_MEDIA_REFUSED_LOG="$log.refused" CT_TASK_PUZZLE="$id" CT_AUTO_CHECK="$auto" "$(dirname "${BASH_SOURCE[0]}")/low_cpu.sh" $WORKER_WRAP claude -p "$prompt" "${sess[@]}" "${CLAUDE_HEADLESS[@]}" \
    --append-system-prompt-file tools/annotate_prompt.md \
    --exclude-dynamic-system-prompt-sections \
    --tools Read,Write,Edit,Bash,WebSearch,WebFetch \
    --disable-slash-commands \
    "${ends[@]}" \
    --model "$WORKER_MODEL" \
    --effort "$WORKER_EFFORT" \
    --allowedTools "$tools" \
    --max-turns "$(worker_max_turns "$kind" "$sidfile")" >"$log" 2>&1
  local rc=$?
  # A file the media disk refused the session (downloads._say_refused): the run's log keeps only
  # its last words, so the line joins it, where _worker_finish and the failure ledger read it.
  [ ! -s "$log.refused" ] || head -n 1 "$log.refused" >>"$log"
  rm -f "$log.refused"
  return "$rc"
}

# The one line that says why output $1 failed, for logs and the solve ledger.
# An applier verdict (tools/apply_solution.py: "REJECTED — N problem(s)" over
# an indented list) gives its FIRST problem and how many more: the list puts
# answers before definitions, so its last line reads "no definition given" for
# a solve that left much of the grid unanswered. Anything else gives its
# last non-blank line.
# last non-blank line, as before.
#
# The lines of a check's output (annotate_check, apply_annotations) that say what stopped a
# write, for an alert: each apply_annotations refusal (its header and the errors listed under
# it, up to six, to the blank line), and the last line of each Python traceback, which names
# no apply_annotations line (a ValueError out of mend_clues would otherwise show
# only the validator's preview, and nobody could tell what had refused the hints).
worker_refusal_lines() {   # file
  awk '
    /^apply_annotations/ { on = 1; n = 0 }
    /^Traceback / { tb = 1; last = ""; next }
    tb && NF && !/^[ \t]/ { last = $0; next }
    tb && !NF { if (last != "") print last; tb = 0; last = ""; next }
    tb { next }
    on && NF { if (n++ < 6) print; next }
    { on = 0 }
    END { if (tb && last != "") print last }' "$1"
}

worker_verdict_line() {   # file
  awk '
    /^REJECTED — [0-9]+ problem|^[^ ]+: REJECTED, held clues-only/ && !hdr { hdr = 1; if (match($0, /[0-9]+ problem/)) n = substr($0, RSTART, RLENGTH) + 0; next }
    hdr && /^  [^ ]/ { c++; if (first == "") { first = $0; sub(/^ +/, "", first) } }
    NF { last = $0 }
    END {
      if (first == "") { print last; exit }
      if (!n) n = c
      print first (n > 1 ? " (and " n - 1 " more)" : "")
    }' "$1"
}

# A puzzle held as its clues alone (tools/clues_only.py) has no clue numbers, and a preamble's
# grants name clues by number, so worker_read_preambles cannot read its preamble before the run: the
# reading waits for the grid the run's own solve gives. The run that solves it cold and then finds a
# clue its preamble leaves undefined has nothing to grant it with (the hint run never grants itself
# an exception) and withdraws, naming the preamble. Its solve was good: file the fill ($2, the
# applier's own check), read the preamble of the puzzle it makes (tools/read_preamble.py), and commit
# both, as worker_read_preambles does, so the next run hints a puzzle that has its grants. 0 when it
# did; 1, with the puzzle put back, when it is not that case or any step failed, and the caller
# withdraws as for any run. $3 is the run's reason, $4 the verdict file.
worker_file_unread() {   # id fill why verdict
  local id="$1" fill="$2" why="$3" verdict="$4"
  [ -s "$fill" ] && [[ "$why" == *[Pp]reamble* ]] || return 1
  # The run's own apply promoted the clues-only file: HEAD's is what says it was held so.
  discard_puzzle "$id"
  python3 tools/clues_only.py unread "$id" >/dev/null || return 1
  # --no-reindex: the index is the caller's to rebuild when its run ends.
  python3 tools/apply_solution.py "$id" --fill "$fill" --model "$WORKER_MODEL" --effort "${WORKER_EFFORT:-}" --no-reindex >"$verdict" 2>&1 || {
    discard_puzzle "$id"
    return 1
  }
  worker_read_filed "$id" "$verdict" "the run withdrew its hints: $why"
}

# The tail of worker_file_unread, for a puzzle whose solve the applier has just filed in the tree with its
# preamble unread: read the preamble (tools/read_preamble.py) and commit the puzzle with the reading. The
# applier files a clues-only fill that leaves a definition blank for that preamble to supply (its
# UNREAD_NOTE line), and worker_apply comes here for it as well, without a withdrawn run. 0 when committed;
# 1, with the puzzle put back, when a step failed. $3 says why, for the verdict file $2.
worker_read_filed() {   # id verdict why
  local id="$1" verdict="$2" why="$3" read
  local -a specs
  read=$(python3 tools/read_preamble.py --model "$WORKER_MODEL" --effort "${WORKER_EFFORT:-medium}" "$id" 2>>"$verdict")
  if [ -z "$read" ]; then
    discard_puzzle "$id"
    return 1
  fi
  puzzle_specs "$id" specs
  index_lock
  if ! stage_puzzle "$id"; then
    index_unlock
    discard_puzzle "$id"
    return 1
  fi
  if ! worker_commit "File $id: its solve, and its preamble read" "${specs[@]}"; then
    discard_puzzle "$id"
    return 1
  fi
  rm -f "tools/_ann_$id.json" "tools/_puzzle_$id.json" "tools/_withdrawn_$id.txt" "tools/_withdrawn_$id.grant"
  echo "filed solved, preamble read, hints at the next run — $why" >>"$verdict"
}

# Check the cold solve a finished run (transcript $3) wrote to $2, from the
# puzzle as committed: its file, and a clues-only file the run's own apply
# promoted, go back to HEAD; tools/apply_solution.py writes the fill in only if
# it passes; and the annotations the run wrote (tools/_ann_<id>.json) are put
# back on top by tools/annotate_check.py. So what ships is a fill the applier
# accepted with the hints built on it. The verdict goes to $4; $5 is the run's
# sid file. 0 when the fill and its hints went in. Otherwise the puzzle, its
# rows and the run's annotation files are discarded, and the return is 4, nothing
# discarded or recorded, when the media disk is away: the fill is kept for the
# next launch (worker_fill_deferred). The return is 5, with the fill filed and
# committed and nothing recorded or discarded, when the run withdrew over a
# preamble nobody had read (worker_file_unread), or when the applier filed a
# clues-only fill that left definitions blank for such a preamble (worker_read_filed). The return is 2 when
# the hints did not land (alerted, and recorded against the puzzle's inputs
# when the validator refused them); for a refused fill the solve ledger
# (tools/failed_inputs.py) records the rejection so the puzzle is not tried
# again on the same inputs, and the return is 1 — or 2 when the ledger refused
# the entry as transient (a lockout, the network).
#
# With $6, a resume-note path, two refusals of the fill (worker_mendable) and
# hints that did not land on an accepted one (worker_mend_hints) are mended
# rather than thrown away, once per conversation: returns 3 with the note
# written and the conversation, its fill and its annotations kept, for the
# caller to resume it.
#
# tools/worker_verdict.py's APPLY table decides which of these it is.
worker_apply() {   # id fill log verdict sidfile [notefile]
  local id="$1" fill="$2" log="$3" verdict="$4" sidfile="$5" notefile="${6:-}" rc="" error why reason
  local -A WORKER_FACTS=([unseen]=" unread filed hints hints_mended mended ")
  local WORKER_VERDICT WORKER_SAID WORKER_LOUD
  # A run that took its work back has neither its fill nor its hints applied.
  if why=$(worker_withdrawn "$id" "$log"); then WORKER_FACTS[withdrawn]="$why"; else worker_apply_fill; fi
  while [ -z "$rc" ]; do
    worker_ask apply
    case "$WORKER_VERDICT" in
      ask:unread) ! worker_file_unread "$id" "$fill" "$why" "$verdict" || WORKER_FACTS[unread]=1 ;;
      withdraw)
        worker_withdraw "$id" "$why" "$fill"
        echo "withdrawn by the run — $why" >"$verdict"
        rc=2 ;;
      keep)
        # The fill (and its .model/.effort), the conversation and the annotation file stay (worker_fill_deferred).
        # A file the disk refused this account (downloads.REFUSED_LINE) was alerted there.
        echo "  [$id] $WORKER_SAID: $(worker_verdict_line "$verdict" | cut -c1-200)"
        : >"${sidfile%.sid}.deferred"
        rc=4 ;;
      ask:filed)
        worker_chain_end
        ! worker_read_filed "$id" "$verdict" "its fill left definitions for the preamble to supply" || WORKER_FACTS[filed]=1 ;;
      filed) rc=5 ;;
      withdraw-unread)
        worker_withdraw "$id" "$WORKER_SAID" "$fill"
        echo "withdrawn: its preamble could not be read" >"$verdict"
        rc=2 ;;
      ask:hints) worker_apply_hints ;;
      land) rc=0 ;;
      ask:hints_mended)
        discard_puzzle "$id"
        ! worker_mend_hints "$id" "$fill" "$verdict" "$sidfile" "$notefile" || WORKER_FACTS[hints_mended]=1 ;;
      refuse-hints | lose-hints)
        worker_stash "$id"
        rm -f "tools/_ann_$id.json" "tools/_puzzle_$id.json"
        # apply_annotations' own refusal first: the lines after it are the
        # validator's preview, which may not name what stopped the write.
        # The refusal's own lines (the errors listed under its header, up to the
        # blank line) are what stopped the write; the tail is the validator's
        # advisory preview, which alone made cryptic-21452's alert read as if
        # warnings had refused it.
        alert "$WORKER_JOB solved $id but could not put its hints back on the fill, so none of it is filed; $(worker_kept_words "$id"):"$'\n'"\`\`\`"$'\n'"$( { worker_refusal_lines "$verdict"; grep -v '^[[:space:]]*$' "$verdict" | tail -2; } | cut -c1-200)"$'\n'"\`\`\`"
        if [ "$WORKER_VERDICT" = refuse-hints ]; then
          error=$(grep -E '^  ERROR' "$verdict" | head -1)
          python3 tools/failed_inputs.py record annotate "$id" --judged --reason "$error" || true
        fi
        rc=2 ;;
      ask:mended)
        if worker_mendable "$id" "$fill" "$verdict" "$sidfile" "$notefile"; then
          WORKER_FACTS[mended]=1
          discard_puzzle "$id"
        fi ;;
      resume) rc=3 ;;
      no-fill)
        worker_drop_solve
        # The run's real cause (timeout, quota, refusal, turns), read from its output by tools/solve_feedback.py; its
        # last line of chatter is often just "GUESS: none". A transient cause matches failed_inputs.TRANSIENT, so the
        # record refuses it.
        reason=$(python3 tools/solve_feedback.py why-no-fill "$log" 2>/dev/null)
        python3 tools/failed_inputs.py record solve "$id" --reason "${reason:-$(worker_verdict_line "$log")}" && rc=1 || rc=2 ;;
      answered) worker_drop_solve; rc=1 ;;
      refuse | refuse-grid)
        worker_drop_solve
        [ "$WORKER_VERDICT" = refuse ] || worker_mark_fill "$id" "$fill"
        python3 tools/failed_inputs.py record solve "$id" --judged --reason "$(worker_verdict_line "$verdict")" && rc=1 || rc=2 ;;
      *) # The puzzle is put back, and the fill and its conversation kept for the next launch, as for the media disk.
        worker_chain_end
        worker_no_verdict "$id"
        : >"${sidfile%.sid}.deferred"
        rc=4 ;;
    esac
  done
  return "$rc"
}
# Its steps, which share its variables. The fill, checked and written in from the puzzle as committed.
worker_apply_fill() {
  local rc=0
  restore_puzzle "$id"
  if [ ! -s "$fill" ]; then
    echo "the run finished without writing a fill to $fill at all" >"$verdict"
    WORKER_FACTS[no_fill]=1
    return
  fi
  # --no-reindex: the index is the caller's to rebuild when its run ends.
  worker_chain fill "$id" "$fill" "$WORKER_MODEL" "${WORKER_EFFORT:-}" "$log" "$(worker_sid "$sidfile")" ${WORKER_BY:+--by "$WORKER_BY"}
  worker_check apply tools/apply_solution.py "$id" --fill "$fill" --model "$WORKER_MODEL" --effort "${WORKER_EFFORT:-}" --no-reindex >"$verdict" 2>&1 || rc=$?
  WORKER_FACTS[applied]="$rc" WORKER_FACTS[said]="$(tr -d '\0' <"$verdict")"
  [ "$rc" -eq 0 ] || { worker_chain_end; return; }
  rm -f "${CT_MAIN_CHECKOUT:-.}/.failed_fills/$id.reuse"
  # The solver's own account outlives the run, for the miss diagnosis to
  # read when the paper's key grades it.
  worker_check keep-log tools/solve_misses.py keep-log "$id" "$log"
}
# The hints are the run's, so they land as its session's: that is where apply_annotations reads their author.
# WORKER_BY: the author's exact model id, for a run whose session is on another machine (tools/cloud_lane.sh).
worker_apply_hints() {
  local rc=0
  CLAUDE_CODE_SESSION_ID="$(worker_sid "$sidfile")" worker_check by tools/annotate_check.py "$id" ${WORKER_BY:+--by "$WORKER_BY"} >>"$verdict" 2>&1 || rc=$?
  worker_chain_end
  WORKER_FACTS[hints]="$rc" WORKER_FACTS[said]="$(tr -d '\0' <"$verdict")"
}
# Nothing of the solve ships. The refused fill outlives the run beside its ledger record, for a later
# audit of what the solver answered (.failed_fills/<id>.json, gitignored).
worker_drop_solve() {
  discard_puzzle "$id"
  rm -f "tools/_ann_$id.json" "tools/_puzzle_$id.json" "${CT_MAIN_CHECKOUT:-.}/.failed_fills/$id.reuse"
  worker_keep_fill "$id" "$fill"
  # The next solve starts from it, and pays only for what the check refuses.
  [ ! -s "$fill" ] || python3 tools/kept_fill.py mark "$id" "${fill%.fill}.clues" || true
}

# Whether a refused cold solve (verdict $3) is worth resuming instead of
# discarding, and if so the note to resume it with, written to $5. Two
# discarding, and if so the note to resume it with, written to $5. Two
# refusals waste a whole solve over a few minutes' work:
#   - no fill at all (2.2% of the burn's spend): the run stopped without
#     writing one, so the next solve started from nothing;
#   - a fill refused only for entries it left out or counted wrong (a
#     definition 1.7% of the burn's spend, then an answer):
#     the rest placed, a field or an answer short.
# Once per conversation (the .mended mark beside its sid file), and only for a
# conversation that still exists to resume: a second refusal is recorded as
# before. 0 when the note was written.
worker_mendable() {   # id fill verdict sidfile notefile
  local id="$1" fill="$2" verdict="$3" sidfile="$4" notefile="$5" mark="${4%.sid}.mended" probs defs note
  [ -n "$notefile" ] && [ ! -e "$mark" ] || return 1
  declare -F session_exists >/dev/null && session_exists "$(worker_sid "$sidfile")" || return 1
  if [ ! -s "$fill" ]; then
    note="You stopped without writing your fill to $fill, so everything you worked out would be thrown away. Write it now with the Write tool: your best answer and definition for every entry, adding \"guess\": true to any entry you are unsure of. Then run python3 tools/apply_solution.py $id --fill $fill --check-only, fix what it reports, and carry on as tools/solve_prompt.md says. If the check still cannot pass, leave the fill written and stop. Do not commit."
  else
    # Every problem is one the fill itself can mend: an entry left out (its
    # answer, its definition) or an answer of the wrong length. The check lists
    # them all, so the resume names them and the run answers just those. A
    # crossing that disagrees, a printed answer changed or a blog key in the
    # way are the solve's own faults and are recorded as before.
    # A grid the answers do not make (no single grid holds them; the answers
    # fill no way of the printed grid): tools/solve_feedback.py names the clue
    # that lacks an answer, the wrong lengths, the crossings that disagree.
    note=$(python3 tools/solve_feedback.py mend "$id" "$fill" "$verdict" 2>/dev/null)
    if [ -z "$note" ]; then
    probs=$(grep -E '^  [^ ]' "$verdict")
    [ -n "$probs" ] || return 1
    grep -qvE '^  ([0-9]+-(across|down): (no answer given|no definition given|.+ is [0-9]+ letters, (grid wants|its clue counts) [0-9]+)|\.\.\. and [0-9]+ more)$' <<<"$probs" && return 1
    note="The check refused your fill in $fill only for these entries, which it leaves out or gets the wrong length:"$'\n'"$probs"$'\n'"The rest is placed. For each named entry write its answer (the length the grid wants) and its definition, copied verbatim from its clue: a best fit marked \"guess\": true when you are unsure, since a fill that omits an entry is refused and nothing ships. Run python3 tools/apply_solution.py $id --fill $fill --check-only until it passes. Then carry on as tools/solve_prompt.md says: apply the fill, make the copy you annotate, finish the annotation, and run python3 tools/annotate_check.py $id until it reports clean. Do not commit."
    fi
  fi
  touch "$mark"
  printf '%s\n' "$note" >"$notefile"
  echo "  [$id] $(worker_verdict_line "$verdict" | cut -c1-120) — resuming its conversation once to mend it"
  return 0
}

# Whether hints that did not land on an accepted fill (annotate_check STOPPED,
# verdict $3) go back to their conversation instead of being thrown away with
# the fill: usually one clue's fault, and a fresh run buys the whole solve and
# every other hint again. Once per conversation, sharing
# worker_mendable's mark. 0 when the note was written to $5.
worker_mend_hints() {   # id fill verdict sidfile notefile
  local id="$1" fill="$2" verdict="$3" sidfile="$4" notefile="$5" mark="${4%.sid}.mended"
  [ -n "$notefile" ] && [ ! -e "$mark" ] || return 1
  declare -F session_exists >/dev/null && session_exists "$(worker_sid "$sidfile")" || return 1
  touch "$mark"
  printf '%s\n%s\n\n%s\n' "Your fill passed the check, but your annotations did not land on it, so nothing has been written:" \
    "$(grep -v '^[[:space:]]*$' "$verdict" | grep -v '^annotate_check ' | tail -20 | cut -c1-400)" \
    "The puzzle file is back as committed, and the clue corrections you filed (printedClue rows) went back with it: give each again as a printedClue in tools/_ann_$id.json. Apply your fill again with python3 tools/apply_solution.py $id --fill $fill --no-reindex, fix what is listed above in tools/_ann_$id.json (leave null only a clue you cannot parse), and run python3 tools/annotate_check.py $id until it reports clean. Do not commit." >"$notefile"
  echo "  [$id] its hints did not land on the fill — resuming its conversation once to mend them"
  return 0
}

# --- after the model: validate, commit and push one puzzle ---------------------
# Both schedulers publish each puzzle as it is finished, by its own commit,
# pushed straight to origin/master by tools/push_puzzle_commit.sh without
# touching the tree, so a puzzle reaches the site without waiting for the rest
# of the run. The caller's end-of-run sync rebases the tree, which drops those
# commits as already upstream. WORKER_JOB names the caller in alerts.

# One puzzle's file as a git pathspec: puzzles/<series>/<year>/<id>.json in
# whichever year folder, so a write that moved it to another year is staged or
# undone as both halves of the rename.
# The series folder is the id's part before its last "-" (series.parse_id,
# puzzle_paths.series_folder), so it is spelled out: a `*` there matches
# each of the ~66k untracked puzzles/<id>/ shim folders too, and `ls-files -o`,
# ~0.02 s. A bare-number id keeps the wildcard.
# ~0.02 s (10-15). A bare-number id keeps the wildcard.
puzzle_spec() {
  case $1 in
    *-*) printf 'puzzles/%s/*/%s.json' "${1%-*}" "$1" ;;
    *) printf 'puzzles/*/*/%s.json' "$1" ;;
  esac
}
# A puzzle held as its clues alone, as a git pathspec (tools/clues_only.py).
clues_spec() { printf 'clues_only/*/%s.json' "$1"; }
# One puzzle's pathspecs into the array named $2: its file, and its clues-only
# file while git tracks one, which the apply that promotes it deletes.
# The Canberra reprints a filing of these puzzles folded into them (puzzle_write.held_reprint_folds),
# to go in the same commit. Python only when a Canberra file is gone at all.
folded_specs() {   # id...
  [ -n "$(git ls-files --deleted -- 'puzzles/canberra')" ] || return 0
  python3 tools/link_canberra_reprints.py --folded "$@"
}
puzzle_specs() {   # id array-name
  local -n _specs="$2"
  _specs=("$(puzzle_spec "$1")")
  [ -n "$(git ls-files -- "$(clues_spec "$1")")" ] && _specs+=("$(clues_spec "$1")")
  local c
  for c in ${WORKER_CARRIED[$1]:-}; do _specs+=("$(puzzle_spec "$c")"); done
  while IFS= read -r c; do _specs+=("$c"); done < <(folded_specs "$1")
  return 0
}
# puzzle_specs for several puzzles, all of them into the array named $1, from one git call.
puzzles_specs() {   # array-name id...
  local -n _all="$1"
  local id c
  local -a clues=()
  shift
  _all=()
  [ $# -gt 0 ] || return 0
  for id in "$@"; do
    _all+=("$(puzzle_spec "$id")")
    clues+=("$(clues_spec "$id")")
    for c in ${WORKER_CARRIED[$id]:-}; do _all+=("$(puzzle_spec "$c")"); done
  done
  while IFS= read -r c; do _all+=("$c"); done < <(git ls-files -- "${clues[@]}")
  while IFS= read -r c; do _all+=("$c"); done < <(folded_specs "$@")
  return 0
}
# Give the reprint partners of these puzzles their answers in the same step
# (tools/carry_reprint_answers.py, the one implementation): the file the burn
# is about to commit and its partner's go in one commit (puzzle_specs). Never
# fails: a carry that errors leaves the puzzle's own commit as it was, and a
# partner it wrote is put back by discard_carried if that commit does not happen.
#
# A book puzzle's answers are also read against its book's printed key
# (tools/book_keys.py --puzzle, a book that prints its key as a typeset list): the puzzle
# itself when the key completes it, and the book's other puzzles this solve settles (a
# puzzle that shared the grid with this one and could not be told from it until this one
# had answers). Only answers that agree with what a puzzle holds are written here; a
# model fill the key corrects waits for tools/book_keys.py --write, whose commit carries
# the row in tools/data/blind_misses.json this one does not.
worker_carry() {   # id...
  local out id c from
  local -A mine=()
  for id in "$@"; do WORKER_CARRIED[$id]="" mine[$id]=1; done
  if ! out=$(python3 tools/carry_reprint_answers.py --write "$@" 2>/dev/null); then
    out=""
    # One that errors costs only its own partner.
    [ $# -eq 1 ] || for id in "$@"; do out+=$'\n'$(python3 tools/carry_reprint_answers.py --write "$id" 2>/dev/null) || true; done
  fi
  for id in "$@"; do
    case "$id" in
      book-*) out+=$'\n'$(python3 tools/book_keys.py --puzzle "$id" 2>/dev/null) || true ;;
    esac
  done
  # A partner that is one of these puzzles is in the commit as it is, and is no carry to put back.
  while read -r c from; do
    [ -z "${mine[$c]:-}" ] || continue
    mine[$c]=1
    [ -n "${WORKER_CARRIED[$from]+x}" ] || from=$1
    WORKER_CARRIED[$from]+="${WORKER_CARRIED[$from]:+ }$c"
    echo "  [$from] carried its answers to $c" >&2
  done < <(awk '$2 == "<-" { print $1, $3 }' <<<"$out" | sort -u)
  return 0
}
# Put back the partners worker_carry wrote for $1, so none is left dirty.
discard_carried() {   # id
  local c
  for c in ${WORKER_CARRIED[$1]:-}; do restore_puzzle "$c"; done
  WORKER_CARRIED[$1]=""
}
# Put one puzzle's file, and a clues-only file promoted from it, back as HEAD
# has them, including a copy written to a new folder.
restore_puzzle() {
  under_index_lock git checkout -- "$(puzzle_spec "$1")" 2>/dev/null
  git clean -qf -- "$(puzzle_spec "$1")"
  [ -n "$(git ls-files -- "$(clues_spec "$1")")" ] && under_index_lock git checkout -- "$(clues_spec "$1")"
  return 0
}
# The burn's runs share one index. Unlocked, one run's `git add` dies on
# index.lock while a sibling commits, and a commit takes whatever its siblings
# have staged. So each stages, commits and names its commit under this lock,
# and pushes that commit by name rather than HEAD. fd 8: fd 9 is the tree's
# lease (tools/nightly_worktree.sh), held for the whole run.
index_lock() { exec 8>"$(git rev-parse --git-path ct-index.lock)"; flock 8; }
index_unlock() { flock -u 8; exec 8>&-; }
# "$@" with no other run's commit step beside it: the burn lands several finished runs at once
# (tools/prereset_backfill.sh pool_land), and their checks run side by side, but the carry to a reprint
# partner, the commit and its push are one run's at a time, in the order of the commits. fd 5: the push
# starts a flusher that outlives it, so worker_commit closes it there.
worker_in_turn() {   # command...
  local rc lock
  lock=$(git rev-parse --git-path ct-commit-turn.lock 2>/dev/null) || lock=""
  [ -n "$lock" ] || { "$@"; return; }   # no lock path (a stubbed git): just run it
  exec 5>"$lock"
  flock 5
  "$@"; rc=$?
  exec 5>&-
  return "$rc"
}
# One git command that rewrites the index (a checkout, a reset --keep, which on
# this tree's index run for seconds) taken in turn with the runs' stage and
# commit. Unlocked, the sync's tree-wide checkout held index.lock long enough to
# fail a sibling's stage on all five tries. For callers NOT holding ct-index.lock: it waits on a
# fresh fd, 7, and goes ahead after five minutes rather than deadlock.
under_index_lock() {
  local lock
  lock=$(git rev-parse --git-path ct-index.lock 2>/dev/null) || lock=""
  [ -n "$lock" ] || { "$@"; return; }   # no lock path (a stubbed git): just run it
  ( exec 7>"$lock" && flock -w 300 7; "$@" )   # not exec: "$@" may be a shell function (a test's git stub)
}
# Copy what a run wrote for puzzle $1 to $SALVAGE_ROOT/<id>/<UTC time>/ before
# a discard throws it away: tools/_ann_<id>.json, tools/_puzzle_<id>.json, the
# puzzle file as the run left it (puzzle.json), its cold-solve fill (fill.json)
# and its session id (session), which is where the hints' author is read.
# tools/salvaged.sh lists and restores them. A copy identical to the id's
# newest is dropped; any older than 14 days is pruned. Never fails the discard.
SALVAGE_ROOT="${SALVAGE_ROOT:-$HOME/.cache/cryptic-teacher/salvage}"
WORKER_STARTED="${WORKER_STARTED:-$(date -u +%Y-%m-%dT%H:%M:%SZ)}"   # the refusal log's lines from this run on
worker_salvage() {
  local id="$1" dir last p runs
  dir="$SALVAGE_ROOT/$id/$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$dir" || return 0
  for p in "tools/_ann_$id.json" "tools/_puzzle_$id.json"; do
    [ -s "$p" ] && cp -p "$p" "$dir/"
  done
  p=$(git ls-files -m -o --exclude-standard -- "$(puzzle_spec "$id")" 2>/dev/null | head -1)
  [ -n "$p" ] && [ -s "$p" ] && cp -p "$p" "$dir/puzzle.json"
  runs=$(worker_runs_root 2>/dev/null)
  # The session id is kept even when the run wrote nothing else: a run that exits cleanly with no
  # annotation leaves no other trace, and its transcript is the only way to say why.
  for p in "$runs"/*/"$id.sid"; do [ -s "$p" ] && worker_sid "$p" >"$dir/session"; done
  if [ -n "$(ls -A "$dir")" ]; then
    for p in "$runs"/*/"$id.fill"; do [ -s "$p" ] && cp -p "$p" "$dir/fill.json"; done
  fi
  last=$(find "$SALVAGE_ROOT/$id" -mindepth 1 -maxdepth 1 -type d ! -path "$dir" | sort | tail -1)
  if [ -z "$(ls -A "$dir")" ] || { [ -n "$last" ] && diff -rq "$last" "$dir" >/dev/null 2>&1; }; then
    rm -rf "$dir"
  fi
  find "$SALVAGE_ROOT" -mindepth 2 -maxdepth 2 -type d -mtime +14 -exec rm -rf {} + 2>/dev/null
  find "$SALVAGE_ROOT" -mindepth 1 -maxdepth 1 -type d -empty -delete 2>/dev/null
  return 0
}
# The fill and hints the runs on puzzle $1 wrote, about to be dropped, go to .failed_fills where its
# file does not hold them, and the next run starts from them (tools/kept_fill.py stash).
worker_stash() {   # id
  local p runs fill=""
  runs=$(worker_runs_root 2>/dev/null)
  for p in "$runs"/*/"$1.fill"; do [ -s "$p" ] && fill=$p; done
  [ -n "$fill" ] || [ -s "tools/_ann_$1.json" ] || return 0
  python3 tools/kept_fill.py stash "$1" --fill "$fill" --ann "tools/_ann_$1.json" --seen "${fill%.fill}.clues" || true
}
# Undo a run's edits to one puzzle (restore_puzzle) and its rows of the
# source-correction tables (tools/data/source_*_wrong.json, source_rows.py):
# back as HEAD has them, then any SOURCE_CLUE_WRONG row left for a clue the
# reverted file does not show. What the run wrote is salvaged first.
discard_puzzle() {
  worker_salvage "$1"
  restore_puzzle "$1"
  discard_carried "$1"
  worker_stash "$1"
  { python3 tools/own_rows.py revert "$1" && python3 tools/discard_clue_rows.py "$1"; } ||
    alert "$WORKER_JOB could not put back $1's rows of tools/source_rows.py after discarding it; the sweep at the end of the run may carry rows its file does not show."
}
# Wait out a held index.lock, and take over one nobody holds. The rule for a
# stale one, and why, are in tools/index_lock.sh,
# which tools/nightly_worktree.sh shares. Nothing else ever clears it, and every
# stage and commit after it fails the same way. Callers hold ct-index.lock,
# so no sibling run's git is the one waited on. Without a lock path (a stubbed
# git) it only sleeps.
. "$(dirname "${BASH_SOURCE[0]}")/index_lock.sh"
clear_stale_index_lock() {
  local lock waited=0
  lock=$(git rev-parse --git-path index.lock 2>/dev/null) || lock=""
  [ -n "$lock" ] || { sleep 2; return 0; }
  while [ -e "$lock" ]; do
    if index_lock_stale "$lock"; then
      echo "worker: clearing an index.lock from $(date -r "$lock" '+%H:%M:%S') with no live git behind it" >&2
      rm -f "$lock"
      return 0
    fi
    [ "$waited" -lt "${CT_LOCK_WAIT_SECS:-130}" ] || return 0
    sleep 2
    waited=$((waited + 2))
  done
}
# Drop each puzzle's source_clue_wrong rows its file does not show or that
# correct nothing, before they are staged: CI's tests/test_source_answer_wrong.py
# refuses them after the commit landed.
drop_bad_clue_rows() {   # id...
  python3 tools/discard_clue_rows.py "$@" >&2 || true
}
# Stage one puzzle for its commit: its pathspecs (puzzle_specs), and its rows
# of source_rows.py with no sibling's (tools/own_rows.py). On failure nothing
# is left staged, so the next puzzle's commit cannot carry this one.
stage_puzzle() {
  local -a spec
  local try
  puzzle_specs "$1" spec
  drop_bad_clue_rows "$1"
  # ct-index.lock orders the burn's own runs, but any other git command in
  # this tree (a status, a sync) holds index.lock for a moment, so a refused
  # add is tried again before the run is given up.
  for try in 1 2 3 4 5; do
    # shellcheck disable=SC2046  # one id per line
    git add -A -- "${spec[@]}" && python3 tools/own_rows.py stage "$1" $(folded_specs "$1" | sed 's|.*/||; s|\.json$||') && return 0
    # shellcheck disable=SC2046  # one path per line, none with a space
    git reset -q -- "${spec[@]}" $(python3 tools/own_rows.py paths)
    [ "$try" -lt 5 ] && clear_stale_index_lock
  done
  return 1
}
# stage_puzzle for several puzzles at once (one commit): every one's pathspecs,
# then their rows in one own_rows call, which chains them onto HEAD's file.
stage_puzzles() {   # id...
  local -a all
  local try
  drop_bad_clue_rows "$@"
  puzzles_specs all "$@"
  for try in 1 2 3 4 5; do
    # shellcheck disable=SC2046  # one id per line
    git add -A -- "${all[@]}" && python3 tools/own_rows.py stage "$@" $(folded_specs "$@" | sed 's|.*/||; s|\.json$||') && return 0
    # shellcheck disable=SC2046  # one path per line, none with a space
    git reset -q -- "${all[@]}" $(python3 tools/own_rows.py paths)
    [ "$try" -lt 5 ] && clear_stale_index_lock
  done
  return 1
}

# Commit what is staged as "$1" under the index lock and push it. $2.. are the
# pathspecs to unstage if the commit is refused. 0 when committed.
worker_commit() {   # subject paths...
  local subject="$1" out sha try ok=0 rc=0 sigs=0
  local -A WORKER_FACTS   # not those of the run being finished
  local WORKER_VERDICT="" WORKER_SAID="" WORKER_LOUD=""
  local body="${WORKER_COMMIT_BODY:-}"   # set by worker_commit_batch: the ids
  WORKER_COMMIT_BODY=
  shift
  # A status or sync elsewhere in this tree holds index.lock for a moment, as
  # stage_puzzle's add knows; refused once, the staged puzzle used to ride in
  # the next run's commit under that run's name. Only a held lock and a
  # killed git are tried again (tools/worker_verdict.py COMMIT), with ct-index.lock held throughout.
  # The commit names its pathspecs (git's --only form), so whatever else is
  # staged in the shared index, a sibling's file that a git outside
  # ct-index.lock put there, is never
  # in this commit.
  # `-- <paths>` takes the WORKING-TREE content of those paths, and the
  # shared correction tables (tools/data/*.json) hold every sibling session's
  # rows there, so puzzle B's rows landed in puzzle A's commit. The commit now
  # comes from the index alone: stage_puzzle(s) put the puzzle files in it
  # and own_rows.py stage put exactly the ids' rows in it (hash-object and
  # update-index, never git add of the whole table). Callers hold ct-index.lock,
  # which is what keeps a sibling's staging out of this index meanwhile.
  # A staged blob over the size limit and not allowlisted is unstaged, not committed
  # (tools/check_file_sizes.py says which and why on stderr).
  # A puzzle file staged that this commit does not name is not this commit's:
  # a file origin deleted or renamed that a tree held on disk (a sync around an
  # in-flight run keeps such a file) and an unrelated add put back rode in an
  # annotation commit and re-added ftcryptic-2420 and book-22150. It is
  # unstaged, left on disk, and said on stderr.
  local -a stray=()
  mapfile -t stray < <(comm -23 \
    <(git diff --cached --name-only --no-renames -- puzzles clues_only | sort) \
    <(git diff --cached --name-only --no-renames -- "$@" | sort))
  if [ "${#stray[@]}" -gt 0 ]; then
    echo "worker: not committing ${#stray[@]} staged puzzle file(s) outside $subject: ${stray[*]:0:5}" >&2
    git reset -q -- "${stray[@]}" >&2
  fi
  # Said to the room too: otherwise commits go out without their correction rows, unnoticed.
  local big=0
  python3 tools/check_file_sizes.py --staged --unstage >&2 || big=$?
  [ "$big" != 1 ] ||
    alert "$WORKER_JOB: a data file is over the size limit, so puzzle commits go out without their rows of it (check_file_sizes in the log names it). For a correction table's shard, lower tools/sharded_table.py PART; commit the rows the job's tree still holds."
  for try in 1 2 3 4 5; do
    out=$(git commit -q -m "$(printf '%s\n\n%s%s' "$subject" "${body:+$body$'\n\n'}" "$(python3 tools/provenance.py trailer)")" 2>&1) && { ok=1; break; }
    rc=$?
    WORKER_FACTS=([exit]="$rc" [said]="$out" [try]="$try" [killed]="$sigs" [unseen]=" ")
    worker_ask commit
    case "$WORKER_VERDICT" in
      again)
        sigs=$((sigs + 1))
        echo "git commit killed by SIG$(kill -l "$((rc - 128))") (exit $rc); try $((sigs + 1)) of 3 in ${SIGNAL_RETRY_WAIT:-2}s" >&2
        sleep "${SIGNAL_RETRY_WAIT:-2}" ;;
      wait) clear_stale_index_lock ;;
      refuse) break ;;
      *) out+=" (not tried again: $WORKER_SAID)"; break ;;
    esac
  done
  if [ "$ok" = 0 ]; then
    # -q hides "nothing to commit", so a refusal can arrive with no words at all
    # (an alert would end at its colon). Say what is known.
    [ -n "$out" ] || out="git commit exited $rc and said nothing; status of $*: $(git --no-optional-locks status --porcelain -- "$@" 2>&1 | tr '\n' ' ')"
    # push_puzzle_commit.sh would find HEAD already on origin and exit 0, so a
    # refused commit has to stop here or the log says "committed".
    git reset -q -- "$@"
    index_unlock
    alert "$WORKER_JOB could not commit $subject, so it does not reach the site until this is fixed: $(printf '%s' "$out" | tail -5)"
    return 1
  fi
  sha=$(git rev-parse HEAD)
  index_unlock
  # One alert text per job, so a GitHub outage that refuses every push
  # wakes the room once, not once per puzzle; the subject goes to the log.
  # One that conflicts is set aside, which tells the room which puzzle.
  rc=0
  tools/push_puzzle_commit.sh "$sha" 5>&- || rc=$?
  if [ "$rc" = 3 ] && tools/push_puzzle_commit.sh --set-aside "$sha" 5>&-; then rc=0; fi
  [ "$rc" = 0 ] || {
    echo "$subject is not pushed yet"
    alert "$WORKER_JOB committed puzzles it could not push — the site will not show them until the run's closing sync pushes them."
  }
  return 0
}

# Blank the model answers ($3...) an annotation found no parse for, and commit
# and push that, so the puzzle is solved again; the run's hints for every other
# clue go in with it when they validate (tools/reopen_answers.py --ran, off the
# run's file copied to $2). The run's view and annotation file go, so the
# retry's view is written afresh and scoped to the clues still lacking a hint
# (annotate_check.to_write). Non-zero, with the file put back, when any step
# fails; the puzzle is then parked like any other.
# The answers kept off the run's file include a misread printed answer the run
# corrected, which the write refuses without its source_answer_wrong row
# (ORAN for OBAN), and a hint explains the clue as the run
# corrected it, which the check refuses without its source_clue_wrong row, or the
# setter's slip it filed; without those rows a reopened puzzle loses every hint; the discard before this took the rows out, so they are put back from
# $2.rows (worker_rows_aside) and committed with the file. A row whose entry does
# not change in the commit stays out of it (own_rows.py), and stage_puzzle drops a
# clue row the file does not show.
# WORKER_REOPEN_WHY is why they go back, for the commit and the log.
worker_reopen() {   # id run-file-copy entry...
  local id="$1" ran="$2" out kept said why="${WORKER_REOPEN_WHY:-no parse was found for these model answers}"
  shift 2
  for kept in source_answer_wrong source_clue_wrong setter_error.json; do
    [ -e "$ran.rows/tools/data/$kept" ] || continue
    mkdir -p "$ran.rows/kept/tools/data" && cp -rp "$ran.rows/tools/data/$kept" "$ran.rows/kept/tools/data/"
  done
  [ ! -d "$ran.rows/kept" ] || python3 tools/own_rows.py graft "$id" "$ran.rows/kept"
  rm -f "tools/_ann_$id.json" "tools/_puzzle_$id.json"
  if ! out=$(python3 tools/reopen_answers.py "$id" --ran "$ran" "$@" 2>&1); then
    alert "$WORKER_JOB could not reopen $id's unparsed model answers ($*), so ${WORKER_REOPEN_FALLBACK:-it is parked instead}: $(printf '%s' "$out" | tail -3)"
    discard_puzzle "$id"
    return 1
  fi
  said=$(tail -n 1 <<<"$out") said="${said#"reopen_answers: $id: "}"   # its own line, which says how many hints were kept: $out is used again below
  # The scan of a clue the run corrected is asked to be read again, as when a run ships: once the row is
  # committed no later run counts as having filed it.
  python3 tools/annotate_check.py --reread "$id" || true
  local specs
  puzzle_specs "$id" specs
  index_lock
  if ! out=$(stage_puzzle "$id" 2>&1); then
    index_unlock
    alert "$WORKER_JOB could not stage reopening $id ($*), so ${WORKER_REOPEN_FALLBACK:-it is parked instead}: $(printf '%s' "$out" | tail -5)"
    discard_puzzle "$id"
    return 1
  fi
  worker_commit "Reopen $id $*"$'\n\n'"Sent back to be solved again, once: $why. The hints that validated stay." \
    "${specs[@]}" $(python3 tools/own_rows.py paths) || { discard_puzzle "$id"; return 1; }
  echo "  [$id] its solve is committed but for $*, sent back once: $why${said:+ ($said)}"
}

# Copy the source-correction tables the tree has changed to $1, before a discard.
worker_rows_aside() {   # dir
  local p
  while IFS= read -r p; do
    [ -n "$p" ] || continue
    [ -f "$p" ] && mkdir -p "$1/$(dirname "$p")" && cp -p "$p" "$1/$p"
  done < <(python3 tools/own_rows.py files)
}

# Send the lights the blind second look flagged ($2...) back to be solved again,
# as a failed validation sends its unparsed ones (worker_reopen). The file the run
# left, and its rows of the source-correction tables, are kept aside: worker_reopen
# discards the puzzle first, and when the reopen fails the puzzle ships as the run
# left it (the second look never holds a puzzle), so both are put back. 0 when
# reopened, 1 when not.
worker_look_reopen() {   # id entry...
  local id="$1" sfile sran srows
  shift
  sran="$(mktemp "${TMPDIR:-/tmp}/cryptic-second.XXXXXX")"
  srows="$sran.rows"
  sfile=$(python3 tools/puzzle_paths.py "$id")
  cp "$sfile" "$sran"
  worker_rows_aside "$srows"
  discard_puzzle "$id"
  if WORKER_REOPEN_FALLBACK="it ships as it was" WORKER_REOPEN_WHY="the blind second look doubts these answers" worker_reopen "$id" "$sran" "$@"; then
    rm -rf "$sran" "$srows"
    return 0
  fi
  worker_put_file "$sran" "$sfile"
  [ -d "$srows" ] && { python3 tools/own_rows.py graft "$id" "$srows" || true; }
  rm -rf "$sran" "$srows"
  return 1
}

# Commit puzzle $1's file as it stands in the tree (what a second look wrote into
# it) under subject $2 and body $3; put it back when staging or the commit fails.
worker_commit_look() {   # id subject body
  local id="$1" out
  local -a specs
  puzzle_specs "$id" specs
  [ -n "$(git --no-optional-locks status --porcelain -- "${specs[@]}")" ] || return 0
  index_lock
  if ! out=$(git add -A -- "${specs[@]}" 2>&1); then
    git reset -q -- "${specs[@]}"
    index_unlock
    alert "$WORKER_JOB could not stage '$2', so $id is put back: $(printf '%s' "$out" | tail -3)"
    discard_puzzle "$id"
    return 1
  fi
  worker_commit "$2"$'\n\n'"$3" "${specs[@]}" || { discard_puzzle "$id"; return 1; }
}

# The files of puzzles $1... as the lane's looks left them, in ONE commit (one commit
# is one push: a commit a puzzle at the lane's pace would flood origin and CI). Only
# the ones a look changed go in; on a failed stage or commit they are put back.
worker_commit_looks() {   # id...
  local out id
  local -a ids=() specs=() one
  for id in "$@"; do
    puzzle_specs "$id" one
    [ -n "$(git --no-optional-locks status --porcelain -- "${one[@]}")" ] && { ids+=("$id"); specs+=("${one[@]}"); }
  done
  [ "${#ids[@]}" -gt 0 ] || return 0
  index_lock
  if ! out=$(git add -A -- "${specs[@]}" 2>&1); then
    git reset -q -- "${specs[@]}"
    index_unlock
    alert "$WORKER_JOB could not stage the second looks at ${ids[*]}, so they are put back: $(printf '%s' "$out" | tail -3)"
    for id in "${ids[@]}"; do discard_puzzle "$id"; done
    return 1
  fi
  WORKER_COMMIT_BODY="$(printf '%s' "${ids[*]}" | fold -s -w 72)"
  worker_commit "Second look at ${#ids[@]} puzzles" "${specs[@]}" || { for id in "${ids[@]}"; do discard_puzzle "$id"; done; return 1; }
}

# One lane job (prereset_backfill.sh look_tick), a child of the burn, markers in
# directory $3: `<id>.run` holds its pid while it works. $1 is one puzzle id, or for a
# look a bag of ids, comma-separated (one call looks at them all, second_look.py ID ID
# ... --sweep). Kind $2 is `look`
# (the blind second look of published puzzles; their files stay published, the look
# only records `looked` and flags) or `resolve` (solve the flagged lights again with
# the answers in place, worker_resolve_flagged, which commits its own). A look ends
# with `$1.done` when the file changed, for the batch commit (worker_commit_looks);
# any job that did not do its work ends with `$1.fail`, so the lane does not pick
# it again this burn. Exit 0, or 3 when the call failed (a spent window looks
# like this), or 4 when nothing was recorded or the file was not clean.
worker_lane_job() {   # id[,id...] kind markerdir
  local ids="$1" kind="$2" dir="$3" rc=0 id first=""
  local -a one clean=()
  # A look job is a bag of puzzles ($1 comma-separated): ONE call looks at all of them,
  # each puzzle with its own markers. A failed call is one failure: only the first
  # puzzle's .fail holds `3` (what the lane's three-failures rest counts), the others `3b`.
  for id in ${ids//,/ }; do echo "$BASHPID" >"$dir/$id.run"; done
  for id in ${ids//,/ }; do
    puzzle_specs "$id" one
    if [ -n "$(git --no-optional-locks status --porcelain -- "${one[@]}")" ]; then
      echo 4 >"$dir/$id.fail"   # another run has its file
      rm -f "$dir/$id.run"
      rc=4
    else
      clean+=("$id")
    fi
  done
  if [ "${#clean[@]}" -gt 0 ] && [ "$kind" = resolve ]; then
    worker_resolve_flagged "${clean[0]}" || { echo 4 >"$dir/${clean[0]}.fail"; rc=4; }
    rm -f "$dir/${clean[0]}.run"
  elif [ "${#clean[@]}" -gt 0 ]; then
    local call=0
    python3 tools/second_look.py "${clean[@]}" --sweep >/dev/null 2>&1 || call=$?
    for id in "${clean[@]}"; do
      puzzle_specs "$id" one
      if [ "$call" -ne 0 ]; then
        [ -n "$first" ] && echo 3b >"$dir/$id.fail" || echo "$call" >"$dir/$id.fail"
        first=1 rc=$call
      elif [ -n "$(git --no-optional-locks status --porcelain -- "${one[@]}")" ]; then
        : >"$dir/$id.done"
      else
        echo 4 >"$dir/$id.fail"   # nothing recorded for it (its replies missing)
        [ "$rc" -ne 0 ] || rc=4
      fi
      rm -f "$dir/$id.run"
    done
  fi
  return "$rc"
}

# Solve again the lights the second look flagged on the published puzzle $1, its
# answers left in place (tools/resolve_flagged.py): the lights are blanked in the
# working tree only and the burn's own solve-and-annotate run (worker_annotate,
# worker_apply) does the work, its packet showing those lights open with neutral
# words. What is committed is HEAD's file with a new answer and its new hint only
# where they hold (agree with every crossing, validate); every other light keeps
# its answer and hint, and every flagged light is settled, so none is asked
# twice. A run cut off or refused settles them kept; the media disk away leaves
# them pending. The puzzle is never committed with a blank light.
worker_resolve_flagged() {   # id
  local id="$1" runs sidfile fill log verdict lights rc moved=""
  worker_read_preambles "$id" || return 1
  runs=$(worker_runs second_look) || return 1
  sidfile="$runs/$id.sid" fill="$runs/$id.fill"
  log="$(mktemp "${TMPDIR:-/tmp}/cryptic-resolve.XXXXXX")"
  verdict="$(mktemp "${TMPDIR:-/tmp}/cryptic-resolve.XXXXXX")"
  lights=$(python3 tools/resolve_flagged.py begin "$id" 2>/dev/null) || { rm -f "$log" "$verdict"; return 1; }
  [ -n "$lights" ] || { rm -f "$log" "$verdict"; return 0; }
  echo "  [$id] second look: solving $lights again, the answers left in place"
  worker_annotate "$id" "$log" "$sidfile" "Annotate the cryptic crossword $id in this repo, whose clues and answers are in tools/_puzzle_$id.json. Your annotations go in tools/_ann_<ID>.json, which does not exist yet: create it with Write, do not Read it first. Follow tools/annotate_prompt.md exactly (it is your system prompt's appendix; do not open the file), including running 'python3 tools/annotate_check.py <ID>' until it reports clean. Do not commit — the calling script commits." "" "$fill"
  rc=$?
  if [ "$rc" -ne 0 ]; then   # cut off: nothing of it ships, the lights stay flagged for another try
    discard_puzzle "$id"
    worker_forget "$sidfile"
    rm -f "$log" "$verdict"
    return 1
  fi
  worker_apply "$id" "$fill" "$log" "$verdict" "$sidfile"
  rc=$?
  case $rc in
    0) moved=$(python3 tools/resolve_flagged.py merge "$id" 2>/dev/null) || { discard_puzzle "$id"; rc=9; } ;;
    4|5) discard_puzzle "$id"; worker_forget "$sidfile"; rm -f "$log" "$verdict"; return 1 ;;   # the disk is away, or a preamble: pending
    *) moved=$(python3 tools/resolve_flagged.py keep "$id" 2>/dev/null) || { discard_puzzle "$id"; rc=9; } ;;   # worker_apply put HEAD's file back
  esac
  # A changed light goes to the reprint partners that hold the old answer, in the same commit.
  if [ "$rc" -eq 0 ]; then
    WORKER_CARRIED[$id]="$(python3 tools/resolve_flagged.py carry "$id" 2>/dev/null)" || WORKER_CARRIED[$id]=""
    [ -z "${WORKER_CARRIED[$id]}" ] || echo "  [$id] second look: corrections carried to ${WORKER_CARRIED[$id]}" >&2
  fi
  if [ "$rc" -ne 9 ]; then
    worker_commit_look "$id" "Second look: solved $id's flagged lights again" "Answers left in place; a new answer only where it fits every crossing and its hint validates (solutions.looked). $moved"
  fi
  discard_puzzle "$id"   # its rows and the run's leftovers go; the commit holds what ships
  rm -f "tools/_ann_$id.json" "tools/_puzzle_$id.json" "$log" "$verdict"
  worker_forget "$sidfile"
  echo "  [$id] second look: ${moved:-nothing settled}"
  [ "$rc" -ne 9 ]
}

# The blind second look at puzzles already published (tools/second_look.py ID
# --sweep). The burn runs it as a side lane (prereset_backfill.sh look_tick); this is
# its last stage, a short serial pass after every queue, for what the lane left. Off unless the
# file `second_look.py --switch` names exists (checked again before each puzzle,
# so removing it stops the sweep). Candidates are the planner's: cold-solved,
# annotated, with definition lights not yet looked at. A published puzzle keeps
# its answers: what the second solver made of each light goes in the file
# (solutions.looked, flags included) and is committed, nothing is blanked, since a
# blank light unpublishes the puzzle. A call that fails leaves the puzzle as it
# was. At most $1 puzzles a call (CT_SECOND_LOOK_SWEEP_MAX, 30). Then the
# flagged lights of published puzzles, this sweep's and the live hook's on
# re-annotated ones (the second look's log), are solved again
# (worker_resolve_flagged), at most CT_SECOND_LOOK_RESOLVE_MAX (10) puzzles.
worker_second_look_sweep() {   # [max]
  local switch max="${1:-${CT_SECOND_LOOK_SWEEP_MAX:-30}}" id bag n=0 r=0
  switch=$(python3 tools/second_look.py --switch 2>/dev/null) || return 0
  [ -n "$switch" ] && [ -e "$switch" ] || return 0
  echo "=== second look at published puzzles $(date '+%H:%M') ==="
  # Bags of about 41 lights, one call each; one bag a ten puzzles of $max, rounded up.
  while read -r bag; do
    [ -n "$bag" ] || continue
    [ -e "$switch" ] || { echo "second look sweep: its switch is gone, stopping"; break; }
    if declare -F past_deadline >/dev/null && past_deadline; then echo "second look sweep: past the deadline, stopping"; break; fi
    # shellcheck disable=SC2086  # ids, one word each
    python3 tools/second_look.py $bag --sweep >/dev/null 2>&1 || true
    for id in $bag; do
      worker_commit_look "$id" "Second look $id" "A blind second solve of its cryptic and double definitions, from the clue and crossings alone; its answers stand and the flags are recorded (solutions.looked)." && n=$((n + 1))
    done
  done < <(python3 tools/prereset_plan.py --second-look $(( (max + 9) / 10 )) --bags)
  echo "second look sweep: $n puzzles looked at"
  for id in $(python3 tools/resolve_flagged.py --ids "${CT_SECOND_LOOK_RESOLVE_MAX:-10}" 2>/dev/null); do
    [ -e "$switch" ] || { echo "second look sweep: its switch is gone, stopping"; break; }
    if declare -F past_deadline >/dev/null && past_deadline; then echo "second look sweep: past the deadline, stopping"; break; fi
    worker_resolve_flagged "$id" && r=$((r + 1))
  done
  echo "second look sweep: $r puzzles' flagged lights solved again"
}

# What failed in validation log $1: its ERROR lines, or, when a validator that
# failed printed none (it died before checking, e.g. an import that exits), the
# last of what it did print, so no failure goes unsaid.
worker_validate_errors() {   # vlog
  if grep -qE '^  ERROR' "$1"; then
    grep -E '^  ERROR' "$1"
  else
    printf '  ERROR: validate_annotations.py failed without naming a clue; its output ends: %s\n' \
      "$(grep -v '^[[:space:]]*$' "$1" | tail -3 | tr '\n' ' ' | cut -c1-400)"
    [ -s "$1" ] || printf '  ERROR: (it printed nothing at all)\n'
  fi
}

# Mark $1, discarded, as awaiting the preamble its entries $2 need
# (tools/await_preamble.py), and commit and push that, so neither picker sends
# it again until a preamble is filed. When any step fails, or the mark is not in
# the file afterwards, it is parked on its inputs instead (tools/failed_inputs.py):
# a puzzle neither held nor parked is picked and paid for again on every pass.
worker_await_preamble() {   # id entries
  local id="$1" out
  local -a specs
  if out=$(python3 tools/await_preamble.py "$id" 2>&1); then
    puzzle_specs "$id" specs
    index_lock
    if out=$(git add -A -- "${specs[@]}" 2>&1); then
      if git diff --cached --quiet -- "${specs[@]}"; then
        # Already marked: a sibling run of the same puzzle, picked before the
        # mark landed, committed it first.
        # Only the committed file's own mark says so.
        if git grep -q --cached '"awaitsPreamble": true' -- "$(puzzle_spec "$id")"; then
          index_unlock
          echo "  [$id] awaits its preamble ($2), marked already"
          return 0
        fi
        index_unlock
        out="marking it changed nothing, and its committed file holds no mark"
      elif worker_commit "Await the preamble for $id"$'\n\n'"Its annotation left $2 to a preamble the puzzle does not hold, and failed on nothing else." \
        "${specs[@]}"; then
        echo "  [$id] awaits its preamble ($2)"
        return 0
      fi
    else
      git reset -q -- "${specs[@]}"
      index_unlock
    fi
    discard_puzzle "$id"
  fi
  alert "$WORKER_JOB could not mark $id as awaiting its preamble ($2), so it is parked on its inputs instead: $(printf '%s' "$out" | tail -3)"
  python3 tools/failed_inputs.py record annotate "$id" --judged \
    --reason "definedByPreamble ($2), but the puzzle could not be marked as awaiting its preamble" || true
}

# A run the API refused outright ("safeguards flagged this message",
# [reasoning_extraction]) is not a limit and not a bad puzzle: the conversation
# itself is what is flagged, so resuming it flags again at once, every run, for
# good. Its session, resume
# note, edits and fill are forgotten, so the next launch starts a fresh
# conversation, and the caller must not treat it as a lockout to requeue and
# resume. A fresh conversation (no resume note: the run was not a resume) that is
# flagged a second time on the same puzzle is recorded as a failed input
# instead of looping. The resume note's wording was checked and is not the
# trigger: toughie-3351 was flagged on resume and ran clean fresh.
# 0 when $4's output holds the refusal and it was dealt with; 1 otherwise.
worker_flagged() {   # id notefile sidfile output [resumed]
  # $5 is 1 when the run was a resume. Callers that delete the note before the
  # run starts must say so here: the note file alone cannot be trusted.
  local id="$1" notefile="$2" sidfile="$3" out="$4" flags="${3%.sid}.flags" n resumed=""
  grep -q "safeguards flagged this message" "$out" 2>/dev/null || return 1
  { [ "${5:-}" = 1 ] || [ -s "$notefile" ]; } && resumed=1
  local m
  for m in $(worker_bag_ids "$sidfile"); do discard_puzzle "$m"; done
  worker_forget "$sidfile"
  rm -f "$notefile"
  if [ -n "$resumed" ]; then
    echo "  [$id] the API flagged its resumed conversation (safeguards) — session forgotten, the next run starts fresh"
    return 0
  fi
  n=$(( $(cat "$flags" 2>/dev/null || echo 0) + 1 ))
  if [ "$n" -ge 2 ]; then
    rm -f "$flags"
    echo "  [$id] the API flagged a fresh conversation twice (safeguards) — recorded as a failed input"
    python3 tools/failed_inputs.py record annotate "$id" --judged \
      --reason "the API's safeguards flagged two fresh conversations on this puzzle ([reasoning_extraction])" || true
  else
    echo "$n" >"$flags"
    echo "  [$id] the API flagged a fresh conversation (safeguards, $n of 2) — session forgotten, the next run starts fresh"
  fi
  return 0
}

# Whether the run on puzzle $1 took back its own work, printing why; $2 is its
# output, the CLI's final message. A run that cannot pass the check honestly
# is told to annotate nothing (tools/solve_prompt.md), but every check it ran
# has already applied its tools/_ann_<id>.json to the puzzle file, and its
# permissions refuse git. So it runs `annotate_check.py <id> --withdraw`,
# which leaves tools/_withdrawn_<id>.txt, and the harness puts the file back
# (worker_withdraw). A run whose last words ask for a git command to undo its
# edits is taken at its word the same way, or a run that rejected its own work and
# was refused `git checkout` would have its hints and guessed fills committed.
# Lowercase only, so an answer in a
# confidence line (RESET, RESTORED) is not read as a request.
worker_withdrawn() {   # id [output]
  local marker="tools/_withdrawn_$1.txt" asked
  if [ -e "$marker" ]; then
    echo "it ran annotate_check.py --withdraw: $(grep -v '^[[:space:]]*$' "$marker" | tr "\n" " " | cut -c1-2000)"
    return 0
  fi
  [ -n "${2:-}" ] && [ -s "$2" ] || return 1
  asked=$(grep -E -m1 '\bgit (checkout|restore|reset|stash|clean)\b' "$2") || return 1
  echo "its last words asked for a git revert: $(printf '%s' "$asked" | sed 's/^[[:space:]]*//' | cut -c1-2000)"
}

# Keep the run's fill $2 for puzzle $1 beside its ledger record, for a later
# audit or a re-apply (.failed_fills/<id>.json, gitignored): a fill refused
# or a run withdrawn must not lose what the solver answered (times-3300's 27
# good answers were only recoverable from the transcript).
worker_keep_fill() {   # id fill
  [ -s "${2:-}" ] || return 0
  mkdir -p "${CT_MAIN_CHECKOUT:-.}/.failed_fills" &&
    cp "$2" "${CT_MAIN_CHECKOUT:-.}/.failed_fills/$1.json" || true
}

# Whether puzzle $1 holds a withdrawn run's fill: the next solve starts from it
# (worker_annotate), so a solve already paid for is not bought again. Only while
# the clues and grid are those it answered (tools/kept_fill.py).
worker_kept_fill() {   # id
  [ -e "${CT_MAIN_CHECKOUT:-.}/.failed_fills/$1.reuse" ] && python3 tools/kept_fill.py ok "$1"
}
# What became of a refused run's work on $1, for its log line: tools/burn_log.py reads these words (KEPT_WORDS).
worker_kept_words() {   # id
  if worker_kept_fill "$1"; then echo "kept for the next run"; else echo "nothing of it kept"; fi
}
# Mark the kept fill of puzzle $1 for that, $2 the run's fill file.
worker_mark_fill() {   # id fill
  python3 tools/kept_fill.py mark "$1" "${2%.fill}.clues" || true
}

# Undo everything a withdrawn run wrote for puzzle $1 ($2: why, from
# worker_withdrawn): the puzzle file and its rows go back as committed
# (discard_puzzle, which salvages them first) and its annotation file goes, so
# nothing it took back reaches a commit, a reopen or a resume. It is recorded
# against the puzzle's inputs: the run said it cannot do this honestly, so the
# same work is not bought again until its clues change or its key is filed.
worker_withdraw() {   # id why [fill]
  local kept=""
  worker_keep_fill "$1" "${3:-}"
  if [ -s "${3:-}" ]; then
    worker_mark_fill "$1" "$3"
    kept=" (its fill is kept at .failed_fills/$1.json, and the next solve starts from it)"
  fi
  discard_puzzle "$1"
  rm -f "tools/_ann_$1.json" "tools/_withdrawn_$1.txt"
  python3 tools/failed_inputs.py record annotate "$1" --judged --withdrawn \
    --reason "the run withdrew its own work: $2$kept" || true
  # The record is made against the puzzle as it was, so a grant added now is a changed input and the
  # puzzle is due again by itself. Said in other words than a withdrawal: nobody has to triage it.
  local reread=0
  worker_reread_preamble "$1" "$2" || reread=$?
  case "$reread" in
    0) echo "  [$1] its run lacked a grant the preamble gives: read again and granted, so it is queued again$kept — $2" ;;
    75)
      # No reading was had, so nothing was judged: not parked. The ask is kept, and read before its next run.
      python3 tools/failed_inputs.py clear annotate "$1" --auto || true
      echo "  [$1] its preamble could not be read again yet: it is queued, and read before its next run$kept — $2" ;;
    *) echo "  [$1] the run withdrew its own work, $(worker_kept_words "$1") — $2" ;;
  esac
}

# A run that withdrew naming the grant it lacked (annotate_check.py --withdraw --grant, $2: its reason)
# has the preamble read once more (tools/read_preamble.py --missing: the reader decides, not the run) and
# a grant it adds committed. 0 when committed; 75 when the model call failed (the claim is kept, and read before
# the next run); 1 for no such claim, no new grant, or a failed step.
worker_reread_preamble() {   # id why
  local id="$1" asked="tools/_withdrawn_$1.grant" read rc=0
  local -a specs
  [ -s "$asked" ] || return 1
  read=$(python3 tools/read_preamble.py --model "$WORKER_MODEL" --effort "${WORKER_EFFORT:-medium}" --missing "$asked" --why "$2" "$id") || rc=$?
  rm -f "$asked"
  [ "$rc" != 75 ] || return 75
  [ -n "$read" ] || return 1
  puzzle_specs "$id" specs
  index_lock
  if ! stage_puzzle "$id"; then
    index_unlock
    restore_puzzle "$id"
    return 1
  fi
  worker_commit "Read the preamble of $id again" "${specs[@]}" || { restore_puzzle "$id"; return 1; }
}

# A run that failed or was stopped. One cut off by a lockout usually leaves
# real work behind: some clues annotated, the rest untouched. That file fails
# validation (its blank clues), so validation cannot be the test: throwing it
# away means paying for those clues again, so any file that still parses is
# kept. Only a half-written one, the run died mid-write, is put back. Either way
# the conversation (sid file $4) is resumed by the retry, since its reasoning is
# the expensive part: the note written to $3 says what it finds on disk.
# $5 says how it was stopped; $6 set means master changed the puzzle meanwhile,
# so nothing it wrote to the puzzle came back. 0 when its edits were kept.
worker_failed() {   # id what notefile sidfile [how] [moved]
  local m tmp kept=1 note=""
  if [ ! -s "${4%.sid}.bag" ]; then _worker_failed_one "$@"; return; fi
  # A bag: each puzzle still listed is judged on its own, and the notes go to
  # the one conversation as one note.
  tmp=$(mktemp "${TMPDIR:-/tmp}/cryptic-bagnote.XXXXXX")
  for m in $(worker_bag_ids "$4"); do
    : >"$tmp"
    if _worker_failed_one "$m" "$2" "$tmp" "$(dirname "$4")/$m.sid" "${5:-}" "${6:-}"; then kept=0; fi
    if [ -s "$tmp" ]; then note="${note:+$note$'\n\n'}[$m] $(cat "$tmp")"; else worker_bag_drop "$4" "$m"; fi
  done
  rm -f "$tmp"
  if [ -n "$note" ]; then
    printf '%s\n' "This session holds several puzzles; for each one:"$'\n'"$note" >"$3"
  else
    rm -f "$3"
    worker_forget "$4"
  fi
  return $kept
}
_worker_failed_one() {   # id what notefile sidfile [how] [moved]
  local id="$1" what="$2" how="${5:-were cut off by a usage limit, which has since cleared}" seen intact="" why
  # A run that withdrew is not resumed into the edits it took back.
  if why=$(worker_withdrawn "$id"); then
    worker_withdraw "$id" "$why" "${4%.sid}.fill"
    rm -f "$3"
    worker_forget "$4"
    return 1
  fi
  # What the retry is told to look at: the annotate run's copy, never the
  # puzzle itself, which names the blog.
  seen=$(python3 tools/puzzle_paths.py "$id")
  [ "$what" = Annotate ] && seen="tools/_puzzle_$id.json"
  if [ -z "${6:-}" ] && [ -n "$(git --no-optional-locks status --porcelain -- "$(puzzle_spec "$id")")" ] &&
     python3 -c 'import glob,json,sys; [json.load(open(f)) for f in glob.glob(sys.argv[1])]' "$(puzzle_spec "$id")" >/dev/null 2>&1; then
    echo "  [$id] run stopped — keeping what it finished, the file still parses"
    printf '%s\n' "You $how. Your edits to $seen are exactly as you left them. Pick up where you stopped, finish the task you were given, and run python3 tools/annotate_check.py $id until it reports clean. Do not commit." >"$3"
    return 0
  fi
  echo "  [$id] run stopped — discarding its changes to the puzzle, keeping its conversation"
  discard_puzzle "$id"
  [ -s "tools/_ann_$id.json" ] && intact="tools/_ann_$id.json"
  [ -s "${4%.sid}.fill" ] && intact="${intact:+$intact and }${4%.sid}.fill"
  printf '%s\n' "You $how. The puzzle file is now as committed on master${6:+, which changed it while you were stopped, so read it again first}; any edits you had made to it are gone.${intact:+ $intact is as you left it.} What you worked out is still above: redo from it whatever is missing rather than working it out again, finish the task you were given, and run python3 tools/annotate_check.py $id until it reports clean. Do not commit." >"$3"
  return 1
}

# Validate, commit and push the puzzle a finished run ($3, $4: its sid file
# and log) left; $2 is the commit's verb ("Annotate", or a field
# backfill's). Returns 0 when it was committed or there was nothing to commit,
# 2 when its unparsed model answers were reopened to be solved again, 1 when
# it was discarded.
#
# A validation failure goes back to the conversation that wrote it once before
# anything is thrown away: a puzzle is twenty-odd clues of solving and the
# failure is usually one of them, and a fresh run would buy all of it again.
# A second failure means the run cannot see what is wrong, and repeating that
# is the waste this avoids. Only this puzzle is validated: a whole-tree run
# would fail for a sibling still mid-write.
worker_finish() {   # id what sidfile log
  if [ -s "${3%.sid}.bag" ]; then worker_finish_bag "$@"; return; fi
  WORKER_BAG_VALID=() WORKER_BAG_WHOLE=()   # an earlier bag's answers are about its own puzzles
  _worker_finish "$@"
  local rc=$?
  worker_chain_end
  # 3 (only with WORKER_KEEP_CUTOFF_FIX set): the fix run was cut off (a limit, a crash) and the file still fails, so
  # the conversation and its scratch are kept for the caller to resume.
  [ "$rc" -eq 3 ] && return 3
  worker_forget "$3"
  worker_clean "$1"
  return $rc
}

# worker_finish for a bag: each puzzle the bag still lists is validated and
# committed on its own, as a single run's would be, and one that fails costs
# only itself. Returns 0 when every puzzle was dealt with; the ids among them
# whose unparsed answers were reopened to be solved again (_worker_finish's 2)
# are left in WORKER_BAG_AGAIN. Returns 3 as _worker_finish does for a cut-off
# fix run, with that puzzle and those after it still on the bag and the
# conversation kept. Each puzzle gets its own copy of the log, so one's fix run
# does not overwrite another's.
#
# Every member is counted in one closing line, "[leader] bag of N: K changed,
# J produced no change, F not shipped, R to solve again", so a member that
# changed nothing is a number in the log and not only an absence from the commit.
worker_finish_bag() {   # leader what sidfile log
  local what="$2" sidfile="$3" log="$4" m rc before changed=0 same=0 lost=0 again=0 kept=0
  local -a seen=()
  WORKER_REREAD=()
  WORKER_BAG_AGAIN=""
  WORKER_BAG_REQUEUE=""
  WORKER_BATCH_IDS=()
  WORKER_BATCH_ON=1
  local total=0
  total=$(worker_bag_ids "$sidfile" | wc -w)
  # The members whose light sent back the bag did not answer: marked for a solve of their own, which is next.
  # Before the checks, so that a puzzle with nothing but the mark is a changed one and is committed. Not of a
  # bag cut short by its turn limit: those were not looked at, and stay a bag's.
  local alone=""
  if [ "$what" = Annotate ] && [ -z "${WORKER_TURN_LIMIT:-}" ]; then
    # shellcheck disable=SC2046 # a list of ids
    alone=$(worker_mark_alone $(for id in $(worker_bag_ids "$sidfile"); do worker_withdrawn "$id" "$log" >/dev/null || echo "$id"; done))
  fi
  worker_check_bag "$what" "$sidfile" "$log"
  for m in $(worker_bag_ids "$sidfile"); do
    cp "$log" "$log.$m" 2>/dev/null || : >"$log.$m"
    before=${#WORKER_BATCH_IDS[@]}
    WORKER_RETURNED=""
    _worker_finish "$m" "$what" "$sidfile" "$log.$m"
    rc=$?
    [ "$rc" -eq 1 ] && [ -n "$WORKER_RETURNED" ] && WORKER_BAG_REQUEUE="${WORKER_BAG_REQUEUE:+$WORKER_BAG_REQUEUE }$m"
    # Its file was put back, and the mark with it: made again, or the next bag would take it. The mark also
    # changes the inputs a failure is on record for, so the record does not keep it from its solve.
    if [ "$rc" -eq 1 ] && [ -z "$WORKER_RETURNED" ] && [ "$what" = Annotate ] && [ -n "$(worker_mark_alone "$m")" ]; then
      alone="$alone $m"
      WORKER_BATCH_IDS+=("$m")
      WORKER_BATCH_POST[$m]="||"
    fi
    [ "$rc" -eq 2 ] || [[ " $alone " != *" $m "* ]] || WORKER_BAG_AGAIN="${WORKER_BAG_AGAIN:+$WORKER_BAG_AGAIN }$m"
    rm -f "$log.$m"
    if [ "$rc" -eq 3 ]; then
      for m in "${seen[@]}"; do [ "$m" = "$1" ] || worker_clean "$m"; done
      # Cut off: what validated so far is committed now, the rest stays bagged.
      WORKER_BATCH_ON=""
      worker_reread_bag
      worker_in_turn worker_commit_batch "$what"
      worker_bag_drop_all "$sidfile" "${seen[@]}"
      echo "  [$1] bag cut off at $m's fix run (it and the rest kept to resume); before it: $changed changed, $same produced no change, $lost not shipped, $again to solve again"
      return 3
    fi
    case $rc in
      0) if [ "${#WORKER_BATCH_IDS[@]}" -gt "$before" ] && [ -z "${WORKER_ROWS_ONLY:-}" ]; then changed=$((changed + 1))
         elif [ -n "${WORKER_BLOG_KEPT:-}" ]; then kept=$((kept + 1))  # a re-check that only filed "ours stands" (b3d2c43d498) is work, not no-change
         else same=$((same + 1)); [ -n "${WORKER_TURN_LIMIT:-}" ] && WORKER_BAG_REQUEUE="${WORKER_BAG_REQUEUE:+$WORKER_BAG_REQUEUE }$m"; fi ;;
      2) again=$((again + 1)); WORKER_BAG_AGAIN="${WORKER_BAG_AGAIN:+$WORKER_BAG_AGAIN }$m" ;;
      *) lost=$((lost + 1)) ;;
    esac
    seen+=("$m")
  done
  WORKER_BATCH_ON=""
  worker_reread_bag
  worker_in_turn worker_commit_batch "$what"
  worker_bag_drop_all "$sidfile" "${seen[@]}"
  worker_forget "$sidfile"
  # Only now: the bag's own files are named after its leader, and a later member's fix run reads them.
  for m in "${seen[@]}"; do worker_clean "$m"; done
  [[ " ${seen[*]} " == *" $1 "* ]] || worker_clean "$1"
  if [ -n "${WORKER_TURN_LIMIT:-}" ]; then
    local back=0
    [ -n "$WORKER_BAG_REQUEUE" ] && back=$(wc -w <<<"$WORKER_BAG_REQUEUE")
    echo "  [$1] bag hit its turn limit after $((total - back)) of $total puzzles; $back untouched go back in the queue ($changed changed, $kept kept ours, $lost not shipped)"
    return 0
  fi
  echo "  [$1] bag of ${#seen[@]}: $changed changed$([ "$kept" -gt 0 ] && echo ", $kept kept ours"), $same produced no change, $lost not shipped, $again to solve again"
  return 0
}
# Mark each of the puzzles $@ that has a light a bag was to answer and did not, and name those (--alone).
worker_mark_alone() {
  [ $# -eq 0 ] || python3 tools/reopen_answers.py --alone "$@" 2>/dev/null || true
}
# The two checks a sound bag passes whole, asked of all its puzzles in one process each: every python start
# reads the corpus tables again, and a bag of 20 would pay it 20 times a check (1 s and more a puzzle).
# The same check of the same files, so a yes for all of them is a yes for each, and _worker_finish does not
# ask again (WORKER_BAG_VALID, WORKER_BAG_WHOLE). Any other answer says nothing here: each puzzle is then
# checked by itself, as a puzzle that is no bag's is, and its own errors go to its own fix run. A withdrawn
# puzzle is not asked about: it does not ship. Not for `features`: its puzzles are written to first.
declare -gA WORKER_BAG_VALID=() WORKER_BAG_WHOLE=()
worker_check_bag() {   # what sidfile log
  local m out
  local -a ids=()
  WORKER_BAG_VALID=() WORKER_BAG_WHOLE=()
  [ "$1" != "Backfill features for" ] || return 0
  for m in $(worker_bag_ids "$2"); do worker_withdrawn "$m" "$3" >/dev/null || ids+=("$m"); done
  [ ${#ids[@]} -gt 1 ] || return 0
  python3 tools/put_back_filed.py "${ids[@]}" || true
  VALIDATE_JOBS=1 python3 tools/validate_annotations.py "${ids[@]}" >/dev/null 2>&1 || return 0
  for m in "${ids[@]}"; do WORKER_BAG_VALID[$m]=1; done
  out=$(python3 tools/check_annotation_loss.py "${ids[@]}" 2>&1) || return 0
  for m in "${ids[@]}"; do WORKER_BAG_WHOLE[$m]=1; done
  echo "$out"
}
# The puzzles _worker_finish left for one annotate_check.py --reread, before their commit: the check reads
# what HEAD does not hold yet.
WORKER_REREAD=()
worker_reread_bag() {
  [ ${#WORKER_REREAD[@]} -eq 0 ] || python3 tools/annotate_check.py --reread "${WORKER_REREAD[@]}" || true
  WORKER_REREAD=()
}
# Take each id off the bag: dealt with, committed (or left in the tree for the
# uncommitted-puzzle sweep) once the batch's one commit has been tried.
worker_bag_drop_all() {   # sidfile id...
  local sidfile="$1" m
  shift
  for m in "$@"; do worker_bag_drop "$sidfile" "$m"; done
}

# Delete the scratch a finished puzzle left in tools/: its payloads
# (_ann_<id>.json, _puzzle_<id>.json) and whatever else the run named after it
# (_fill_<id>.json, _patch_<id>.json, _withdrawn_<id>.txt...). Done with once
# the puzzle is committed or discarded; a discard has salvaged them already
# (worker_salvage). "_<id>." so cryptic-301 never matches cryptic-30111's.
# Without this they wait for the sweep at the very end of a run, which a
# burn that re-execs and gets stopped rarely reaches.
worker_clean() {   # id
  rm -f tools/_*_"$1".*
}

# Delete the unnamed scratch scripts and dumps runs write in tools/ (_peek3.py,
# _w2.json) once older than $1 minutes (default 360): no run reads another's,
# and a run that old has finished. The per-puzzle payloads are worker_clean's,
# since a run resumed after a nap still needs its own. Never a tracked file.
worker_sweep_scratch() {   # [minutes]
  local p
  find tools -maxdepth 1 -type f -name '_*' ! -name '_ann_*' ! -name '_puzzle_*' \
    ! -name '_withdrawn_*' -mmin +"${1:-360}" 2>/dev/null |
    while IFS= read -r p; do
      git ls-files --error-unmatch -- "$p" >/dev/null 2>&1 || rm -f -- "$p"
    done
  return 0
}

# --- the verdict on a finished run -------------------------------------------------
# tools/worker_verdict.py is the table that decides what becomes of a run. The shell finds its facts out, noted in
# WORKER_FACTS (that file's docstring names each one), and does what the verdict says.
declare -gA WORKER_FACTS=()
WORKER_VERDICT="" WORKER_SAID="" WORKER_LOUD=""
WORKER_TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
worker_seen() { WORKER_FACTS[unseen]="${WORKER_FACTS[unseen]/ $1 / }"; }   # fact: looked at, unasked
worker_fact_log() {   # fact validation-log: the lines of it the rules read
  { WORKER_FACTS[$1]=$(grep -aE '^  ERROR|^[^ ].*: [0-9]+/[0-9]+ annotated' "$2" | tr -d '\0'); } 2>/dev/null
  return 0
}
# The table's answer to WORKER_FACTS: its verdict, what to say of it, and whether that is an alert too. None of a
# Python that crashes, hangs (WORKER_VERDICT_WAIT seconds, and one more to kill it) or is missing: what it died of
# goes to the log, and WORKER_VERDICT is then empty, which no caller takes for leave to ship. A fact is asked for
# once and counts as looked at whatever comes of it, and a run is sent back to be fixed once: a table that says either
# again has given no verdict, or this would go round, and pay, for ever.
worker_ask() {   # [table]
  local out rc=0 k facts=""
  WORKER_VERDICT="" WORKER_SAID="" WORKER_LOUD=""
  out=$(for k in "${!WORKER_FACTS[@]}"; do printf '%s\0%s\0' "$k" "${WORKER_FACTS[$k]}"; done |
    timeout -k 1 "${WORKER_VERDICT_WAIT:-30}" python3 "$WORKER_TOOLS/worker_verdict.py" "${1:-finish}") || rc=$?
  if [ "$rc" -eq 0 ]; then
    { read -r WORKER_VERDICT; read -r WORKER_SAID; read -r WORKER_LOUD; } <<<"$out"
  else
    WORKER_SAID="tools/worker_verdict.py ended with exit $rc"
  fi
  case "$WORKER_VERDICT:${WORKER_FACTS[fixed]:-} ${WORKER_FACTS[unseen]}" in
    fix:1*) WORKER_VERDICT="" WORKER_SAID="a second fix run" ;;
    ask:*" ${WORKER_VERDICT#ask:} "*) worker_seen "${WORKER_VERDICT#ask:}" ;;
    ask:*) WORKER_SAID="$WORKER_VERDICT, which was looked at" WORKER_VERDICT="" ;;
  esac
  # For the tests: every verdict, with the facts it was given.
  [ -n "${WORKER_VERDICT_LOG:-}" ] || return 0
  for k in $(printf '%s\n' "${!WORKER_FACTS[@]}" | LC_ALL=C sort); do
    [ "$k" = unseen ] || facts+="$k=${WORKER_FACTS[$k]//$'\n'/ / }; "
  done
  printf '%s {%s} %s\n' "${1:+$1:}${WORKER_VERDICT:-none}" "${facts%; }" "$WORKER_SAID" >>"$WORKER_VERDICT_LOG"
}
# No verdict, or one this shell does not know: nothing ships, and the puzzle goes back as committed and stays due.
# discard_puzzle keeps what the run wrote (worker_salvage; tools/salvaged.sh restores it).
worker_no_verdict() {   # id
  echo "  [$1] NO VERDICT on its finished run (${WORKER_VERDICT:-none}: $WORKER_SAID) — nothing ships, what it wrote is salvaged, it stays due"
  # One text for the job, so a table that is broken wakes the room once and not once a puzzle.
  alert "$WORKER_JOB has no verdict from tools/worker_verdict.py on a finished run, so nothing of it ships: what it wrote is kept (tools/salvaged.sh) and the puzzle stays due. The log says why, at NO VERDICT."
  discard_puzzle "$1"
  WORKER_RETURNED=1
}

# The steps of _worker_finish, whose variables they share: id, what, sidfile, log, vlog (the log of the validation
# the verdict is about), judged and nochange.

# Validate what the run left. A puzzle that passes goes straight on to its second look: that is always next.
worker_look_first() {
  # A features backfill that left a hinted clue without the block has said "nothing to flag" for it: the
  # empty block is written here in code (tools/empty_features.py), so the clue leaves the list instead of
  # being asked again (independent-12429 22A, five paid runs). Before the check, so the file is validated.
  [ "$what" != "Backfill features for" ] || [ -n "${WORKER_TURN_LIMIT:-}" ] ||
    python3 tools/empty_features.py "$id" >/dev/null 2>&1 || true
  # What is filed apart from the hints and the run changed has one right value: it goes back, before the check.
  python3 tools/put_back_filed.py "$id" || true
  vlog="$(mktemp "${TMPDIR:-/tmp}/cryptic-validate.XXXXXX")"
  # A puzzle that validates goes straight on to the checks below, so they are run in one start (tools/check_chain.py);
  # a bag's member whose bag already passed the two of them it would share has the second look alone left.
  if [ -z "${WORKER_BATCH_ON:-}" ] || [ -z "${WORKER_BAG_WHOLE[$id]:-}" ]; then
    worker_chain finish "$id" ${WORKER_ASKED:+--asked "$WORKER_ASKED"} \
      ${WORKER_BAG_VALID[$id]:+--no-validate} ${WORKER_BAG_WHOLE[$id]:+--no-loss} ${WORKER_BATCH_ON:+--no-reread}
  fi
  if [ -n "${WORKER_BAG_VALID[$id]:-}" ] || worker_check validate tools/validate_annotations.py "$id" >"$vlog" 2>&1; then
    WORKER_FACTS[first]=ok
    worker_look_second
    return
  fi
  worker_chain_end
  WORKER_FACTS[first]=failed
  worker_fact_log log "$vlog"
  ! grep -qE '^deferred: (media disk not mounted|permission denied on the media disk)' "$vlog" || WORKER_FACTS[deferred]=1
  worker_which wants tools/await_preamble.py
}
worker_which() {   # fact tool: the entries the tool names
  local out
  out=$(python3 "$2" "$id" --which) || out=""
  [ -z "$out" ] || WORKER_FACTS[$1]="$out"
}
# Hand the errors back to the conversation that wrote them, once, and validate what is on disk after it: even a fix
# run the limit cuts off may have landed its edit.
worker_fix() {
  local fix file fix_rc=0 why
  if declare -F no_fix_here >/dev/null && no_fix_here "$id" "$sidfile"; then
    echo "  [$id] did not validate, and its conversation is in the cloud: no run mends it here"
    WORKER_FACTS[fixed]=1 WORKER_FACTS[fix_rc]=0 WORKER_FACTS[second]=failed
    worker_fact_log log2 "$vlog"
    judged=alert
    return
  fi
  echo "  [$id] did not validate — handing the errors back rather than discarding the puzzle"
  file=$(python3 tools/puzzle_paths.py "$id")
  fix=$(printf '%s\n\n%s\n\n%s\n' "$file does not validate:" "$(worker_validate_errors "$vlog")" \
    "Fix those clues in $file and nothing else, following tools/annotate_prompt.md, then run python3 tools/annotate_check.py $id until it reports clean. Do not commit. If they cannot be fixed honestly, run python3 tools/annotate_check.py $id --withdraw \"<why>\" instead and stop: the puzzle file is put back for you.")
  declare -F on_fix_run >/dev/null && on_fix_run 1
  worker_annotate "$id" "$log" "$sidfile" "$fix" "$fix" || fix_rc=$?
  declare -F on_fix_run >/dev/null && on_fix_run 0
  WORKER_FACTS[fixed]=1 WORKER_FACTS[fix_rc]="$fix_rc"
  # The fix run may take the work back instead (the validator can pass what the run asked to revert).
  if why=$(worker_withdrawn "$id" "$log"); then WORKER_FACTS[withdrawn]="$why"; return; fi
  if python3 tools/validate_annotations.py "$id" >"$vlog" 2>&1; then
    WORKER_FACTS[second]=ok
    worker_look_second
    return
  fi
  tail -5 "$vlog"
  WORKER_FACTS[second]=failed
  worker_fact_log log2 "$vlog"
  judged=alert
  [ -z "${WORKER_KEEP_CUTOFF_FIX:-}" ] || WORKER_FACTS[keep_cutoff]=1
  ! grep -q "safeguards flagged this message" "$log" 2>/dev/null || WORKER_FACTS[api_refused]=1
  if [ "$fix_rc" -ne 0 ] && session_exists "$(worker_sid "$sidfile")"; then WORKER_FACTS[session]=1; fi
}
# Put the answers the run could not parse back to be solved again, the other clues keeping the hints it wrote for
# them (tools/reopen_answers.py). A puzzle solved in this same run has no committed solve, so the run's answers are
# copied aside before the discard and reopened from there.
worker_put_back_answers() {
  local ran="$vlog.ran.json"
  cp "$(python3 tools/puzzle_paths.py "$id")" "$ran"
  worker_rows_aside "$ran.rows"
  discard_puzzle "$id"
  # shellcheck disable=SC2086 # a list of entry ids
  ! worker_reopen "$id" "$ran" ${WORKER_FACTS[reopen]} || WORKER_FACTS[reopened]=1
}
# Drop the hints of the clues that still fail (tools/drop_failed_clues.py) and validate the rest. The first time, the
# dropped clues are simply due again (annotate_check.to_write), so the planner sends them later as a scoped tail; the
# puzzle's second such failure parks it on its inputs like any other (discard_alert's count, shared with a discard).
worker_drop() {
  local dropped
  cp "$(python3 tools/puzzle_paths.py "$id")" "$vlog.file"
  if ! dropped=$(python3 tools/drop_failed_clues.py "$id" 2>/dev/null) || [ -z "$dropped" ]; then
    worker_undrop
    return
  fi
  WORKER_FACTS[drops]="$dropped"
  worker_seen deploys
  WORKER_FACTS[unseen]+="deploys "   # asked again, of the file as it is now
  python3 tools/validate_annotations.py "$id" >"$vlog.dropped" 2>&1 || true
  worker_fact_log log3 "$vlog.dropped"
}
# The run's file as it was before that, for a discard to salvage.
worker_undrop() { worker_put_file "$vlog.file" "$(python3 tools/puzzle_paths.py "$id")"; rm -f "$vlog.file"; }
# Whether anyone can act on a discard (tools/discard_alert.py): a puzzle that awaits a preamble is parked silently; a
# first discard is retried by the next pick, unparked and unannounced; a second is a ledger line unless its error class
# is new.
worker_judge() {
  judged=$(python3 tools/discard_alert.py judge "$id" "$vlog" --dir "$(worker_runs_root)/discards" 2>/dev/null) || judged=alert
  WORKER_FACTS[judge]="$judged"
}
worker_say_partial() {
  echo "  [$id] $WORKER_SAID"
  [ -z "$WORKER_LOUD" ] || alert "$what $id shipped without ${WORKER_FACTS[drops]}, which failed twice, so that puzzle is parked on them: $(grep -E '^  ERROR' "$vlog" | head -1 | cut -c1-200)"
}
# A cold solve's cryptic and double definitions get one blind second solve
# (tools/second_look.py: clue and crossings only, never our answer). A light
# it flags goes the reopen route once, and the re-solve decides afresh, so a
# right answer stands and ships. The call failing, or the reopen failing, never
# holds the puzzle: it ships as it was. Each light is looked at once
# (solutions.looked, in the file); the log is .second_look.jsonl.
worker_look_second() {
  local flagged
  flagged=$(worker_check look tools/second_look.py "$id" ${WORKER_ASKED:+--asked "$WORKER_ASKED"} 2>/dev/null | sed -n 's/^flagged: //p') || flagged=""
  worker_seen look
  if [ -n "$flagged" ]; then WORKER_FACTS[look]="$flagged"; else worker_look_last; fi   # no light to decide about
}
# The last checks of a file that is to ship, and whether there is anything to commit.
worker_look_last() {
  local loss kept=0
  # Solved-but-short is not a failure: the nulled clues ship as "answers only".
  # Say so, once, per puzzle.
  if [ -z "${WORKER_BAG_WHOLE[$id]:-}" ]; then
    loss=$(worker_check loss tools/check_annotation_loss.py "$id" 2>&1) || [ -n "${WORKER_FACTS[drops]:-}" ] ||
      alert "$WORKER_JOB left clues blank — $loss. They ship with no teaching ladder."
    echo "$loss"
  fi
  # A printedClue this run filed on an OCR'd puzzle asks its scan to be read
  # again, so the OCR learns what the annotator mended.
  if [ -n "${WORKER_BATCH_ON:-}" ]; then WORKER_REREAD+=("$id")   # with the rest of its bag (worker_reread_bag)
  else worker_check reread tools/annotate_check.py --reread "$id" || true; fi
  worker_chain_end
  worker_seen unchanged
  [ -z "$(git --no-optional-locks status --porcelain -- "$(puzzle_spec "$id")")" ] || return 0
  WORKER_FACTS[unchanged]=1
  # A blog re-check that filed "ours stands" (blog_compare.py --keep) wrote tools/data/blog_disagree/ (a shard)
  # and left the puzzle's file alone: that is the work, not a wasted run, and its rows are committed.
  case "$what" in "Re-check against its blog"*) kept=$(python3 tools/blog_compare.py --unshipped "$id" 2>/dev/null || echo 0) ;; esac
  [ "${kept:-0}" -gt 0 ] || return 0
  echo "$what $id kept ours on $kept clues"
  WORKER_FACTS[blog_kept]="$kept"
  WORKER_BLOG_KEPT=1
}
# A clean run that changed nothing: why, and whether it has queue rows to ship all the same.
worker_look_rows() {
  local refused op=--unshipped
  echo "$what $id produced no change"
  # A redo of a puzzle with no unhinted clue that kept every old hint is not a run that wrote
  # nothing: the checker refused each new parse (or the hint came out as it was). It says so, and
  # names annotate_check.py so the record is due by itself when the checker changes (failed_inputs
  # code_version). Its _ann file is salvaged first: worker_clean deletes it, and it is the only
  # trace of what the model wrote.
  if [ "$what" = Annotate ]; then
    nochange="the run exited cleanly but wrote no annotation"
    worker_salvage "$id"
    if [ "$(python3 tools/annotate_check.py --unhinted "$id" 2>/dev/null)" = 0 ]; then
      # Which clue the checker refused, and by which rule (apply_annotations' refusal log, this
      # process's lines only); a clue with no refusal came out as it was.
      refused=$(python3 tools/annotate_check.py --refused "$id" "$WORKER_STARTED" 2>/dev/null)
      nochange="annotate_check.py: the redo kept every old hint, the puzzle has no unhinted clue"
      if [ -n "$refused" ]; then
        nochange="$nochange; refused: $refused"
      else
        nochange="$nochange: no refusal was logged, each clue was given null or the hint it had"
      fi
    fi
  fi
  # A shape-rule backfill that left the file as it was has declined every clue it was shown;
  # no _ann key was filed for them, so apply's done() never marked them tried and the rule
  # queues the puzzle again. Marked now, and the rows committed like any queue-only change (worker_commit_batch).
  # Committed whenever the puzzle's rows differ from HEAD, not only when --mark-tried
  # marked one: apply's done() may have marked them during the run, and then nothing
  # else ships them.
  # An Annotate run that kept every queued clue's old hint (the checker refused each fix) marks
  # those rows tried too, so they count toward MAX_TRIES instead of going back to the model
  # untried whenever the puzzle's inputs change. Its commit then records the failure rather than clearing it.
  case "$what" in "Backfill wordplay."*) op=--mark-tried ;; esac
  [ "$what" = Annotate ] && python3 tools/shape_queue.py --mark-tried "$id" >/dev/null 2>&1
  if [ "$(python3 tools/shape_queue.py "$op" "$id" 2>/dev/null || echo 0)" -gt 0 ]; then
    WORKER_FACTS[rows]=1
    # Every hint kept and nothing refused is an answer, and the rows carry it (tried, tries): that redo is
    # finished, not a failure. The ledger holds what no row records.
    case "$nochange" in *"no refusal was logged"*) nochange="" ;; esac
  fi
}
# That run on record, so that it is not bought again: only once the verdict is in, as without one the puzzle stays due.
worker_record_no_change() {
  local field
  # A clean exit is not evidence of hints: a run can finish its turns having
  # written nothing, and the validator is happy with a file with nothing in
  # it to be wrong. So it is recorded like any other lost run.
  [ -z "$nochange" ] || python3 tools/failed_inputs.py record annotate "$id" --judged --reason "$nochange"
  # A field backfill's answer "nothing to change" is recorded against the puzzle and the rules, so the
  # field's list does not offer the puzzle again until one of them changes (tools/asked_nothing.py),
  # or the same paid run is bought at every burn start.
  # Not a run that stopped at its turn limit: that one never answered.
  case "$what" in
    "Backfill wordplay."*) ;;
    "Backfill "*" for")
      field="${what#Backfill }"
      [ -n "${WORKER_TURN_LIMIT:-}" ] || python3 tools/asked_nothing.py record "${field% for}" "$id" >/dev/null 2>&1 || true ;;
  esac
}
# Commit a puzzle that is to ship. $pending is the failure that stays on record though it does, and a "p" says that
# clues were dropped (worker_settle).
worker_ship() {
  local partial="${WORKER_FACTS[drops]:+p}" pending="$nochange"
  [ -n "$pending" ] || [ "${WORKER_FACTS[second]:-}" != failed ] || pending=$(grep -E '^  ERROR' "$vlog" | head -1 | cut -c1-200)
  # -A, so a file that changed year folders goes in as a rename rather than as
  # a new copy beside the old one, and a cold solve's promoted clues-only file
  # goes in as its deletion. Its rows of source_rows.py go with it, and only
  # its own: a corrected clue is valid only beside its SOURCE_CLUE_WRONG row,
  # and siblings still in flight file theirs into the same file.
  # A bag's finish (WORKER_BATCH_ON set) only queues the puzzle: worker_finish_bag
  # commits everything that validated in one commit (worker_commit_batch).
  if [ -n "${WORKER_BATCH_ON:-}" ]; then
    WORKER_BATCH_IDS+=("$id")
    WORKER_BATCH_POST[$id]="$partial|$judged|$pending"
    return 0
  fi
  worker_commit_soon "$id" "$what" "$partial" "$judged" "$pending"
}
_worker_finish() {   # id what sidfile log
  local id="$1" what="$2" sidfile="$3" log="$4" vlog="" judged="" nochange="" rc="" why
  WORKER_ROWS_ONLY=""   # set below when a run that changed nothing still has queue rows to commit
  WORKER_BLOG_KEPT=""   # set when a blog re-check only filed "ours stands" (its rows ship, the puzzle's file does not change)
  WORKER_FACTS=([what]="$what" [unseen]=" reopen reopened wants deploys drops undrop judge judge_left look look_reopened unchanged rows ")
  [ -z "${WORKER_TURN_LIMIT:-}" ] || WORKER_FACTS[turn_limit]=1
  # A run that took its work back ships none of it, however it validates.
  if why=$(worker_withdrawn "$id" "$log"); then
    WORKER_FACTS[withdrawn]="$why"
  # The media share is away and the run left the puzzle's file as it was: annotate_check, apply or the
  # blog cross-check met the outage (deferred, 75, "STOP NOW" to the session) and nothing was saved.
  # That says nothing about the puzzle: no record, no alert, it stays due and is retried once the share
  # serves. The session's _ann file is salvaged (worker_salvage) but not applied later without a new run.
  # So too a file the media disk refused this account (worker_annotate's line in the log, alerted
  # by downloads.py): a disk that is there and serving, so --away says no.
  elif [ -z "$(git --no-optional-locks status --porcelain -- "$(puzzle_spec "$id")")" ] && WORKER_FACTS[untouched]=1 &&
     { { grep -q '^deferred: permission denied on the media disk (' "$log" 2>/dev/null && WORKER_FACTS[disk_refused]=1; } ||
       { python3 tools/downloads.py --away >/dev/null 2>&1 && WORKER_FACTS[disk_away]=1; }; }; then
    :   # nothing it left is worth a check
  else
    worker_look_first
  fi
  while [ -z "$rc" ]; do
    worker_ask
    case "$WORKER_VERDICT" in
      withdraw) worker_withdraw "$id" "${WORKER_FACTS[withdrawn]}" "${sidfile%.sid}.fill"; rc=1 ;;
      put-back)
        echo "  [$id] $WORKER_SAID"
        [ -z "$WORKER_LOUD" ] ||
          alert "$what $id: validate_annotations.py failed before checking it, so its file was put back and it stays due:"$'\n'"\`\`\`"$'\n'"$(worker_validate_errors "$vlog" | head -5)"$'\n'"\`\`\`"
        discard_puzzle "$id"
        WORKER_RETURNED=1 rc=1 ;;
      await-preamble) discard_puzzle "$id"; worker_await_preamble "$id" "${WORKER_FACTS[wants]}"; rc=1 ;;
      fix) worker_fix ;;
      resume) echo "  [$id] $WORKER_SAID"; rc=3 ;;
      reopen) rc=2 ;;
      retry) echo "  [$id] $WORKER_SAID"; discard_puzzle "$id"; rc=1 ;;
      park)
        # The work is thrown away and the puzzle stays unannotated until its inputs change, which only a person mending
        # the clue or answer does, so this is said out loud. Quoting the failure line verbatim marks it claimed for alert.sh.
        [ -z "$WORKER_LOUD" ] || alert "$what $id was discarded — it did not validate, so that puzzle stays unannotated:"$'\n'"VALIDATION FAILED after $what $id — discarding that puzzle's changes"$'\n'"\`\`\`"$'\n'"$(worker_validate_errors "$vlog" | head -5)"$'\n'"\`\`\`"
        # Recorded against the puzzle's inputs: this run finished and was rejected,
        # the one failure that says something about the grid. A misread clue on an
        # OCR'd puzzle is the scan's to read again instead (annotate_check.py
        # --reread; once per reading of its clues).
        python3 tools/annotate_check.py --reread "$id" ||
          python3 tools/failed_inputs.py record annotate "$id" --judged \
            --reason "$(worker_validate_errors "$vlog" | head -1)" || true
        discard_puzzle "$id"
        rc=1 ;;
      ship-rows)
        WORKER_ROWS_ONLY=1
        [ -n "$WORKER_BLOG_KEPT" ] || worker_record_no_change
        worker_ship; rc=$? ;;
      no-change) worker_record_no_change; rc=0 ;;
      ship | ship-partial) worker_ship; rc=$? ;;
      ask:reopen) worker_which reopen tools/reopen_answers.py ;;
      ask:reopened) worker_put_back_answers ;;
      ask:wants) worker_which wants tools/await_preamble.py ;;
      ask:deploys)
        ! python3 tools/validate_annotations.py --deploy "$(python3 tools/puzzle_paths.py "$id")" >/dev/null 2>&1 || WORKER_FACTS[deploys]=1 ;;
      ask:drops) worker_drop ;;
      ask:undrop) worker_undrop ;;
      ask:judge) worker_judge ;;
      ask:judge_left) worker_say_partial; mv "$vlog.dropped" "$vlog"; worker_judge ;;
      ask:look) worker_say_partial; worker_look_second ;;
      ask:look_reopened)
        # shellcheck disable=SC2086 # a list of entry ids
        ! worker_look_reopen "$id" ${WORKER_FACTS[look]} || WORKER_FACTS[look_reopened]=1 ;;
      ask:unchanged) worker_look_last ;;
      ask:rows) worker_look_rows ;;
      *) [ ! -e "$vlog.file" ] || worker_undrop
         worker_no_verdict "$id"; rc=1 ;;
    esac
  done
  [ -z "$vlog" ] || rm -rf "$vlog" "$vlog".*
  return "$rc"
}

# worker_commit_one's outcome for a puzzle, in one commit with the others that wait for the turn at the same time: a
# commit and its push are ten python and git starts whether they carry one puzzle or eight, ~15 s in turn, so one by
# one at most ~240 puzzles an hour land. Whoever has the turn commits all that wait (worker_commit_batch, as
# a bag's); each finds its own done when its turn comes. A commit that is refused is each one's own again.
WORKER_COMMIT_MOST=16
worker_commit_soon() {   # id what partial verdict pending
  local dir
  dir=$(git rev-parse --git-path ct-commit-waiting 2>/dev/null) && [ -n "$dir" ] && mkdir -p "$dir" 2>/dev/null ||
    { worker_in_turn worker_commit_one "$@"; return; }
  rm -f "$dir/$1.done"
  printf '%s\n%s\n%s\n' "$BASHPID" "$2" "$3|$4|${5//$'\n'/ }" >"$dir/$1.tmp"
  mv "$dir/$1.tmp" "$dir/$1.wait"
  if declare -F on_commit_turn >/dev/null; then on_commit_turn; fi
  # worker_carry reads the clue index for a book's puzzle: what was filed since is read into it here, before the turn.
  case "$1" in book-*) python3 tools/clue_index.py --refresh >/dev/null 2>&1 || true ;; esac
  worker_in_turn worker_commit_waiting "$dir" "$@"
}
worker_commit_waiting() {   # dir id what partial verdict pending
  local dir="$1" id="$2" f o pid what post
  local -a ids=("$2")
  shift
  [ ! -e "$dir/$id.done" ] || { rm -f "$dir/$id.done"; return 0; }
  rm -f "$dir/$id.wait"
  WORKER_BATCH_POST[$id]="$3|$4|${5//$'\n'/ }"
  while IFS= read -r f; do
    [ ${#ids[@]} -lt "$WORKER_COMMIT_MOST" ] || break
    { read -r pid && read -r what && read -r post; } <"$f" 2>/dev/null || continue
    # One whose landing was killed is landed again by its caller (worker_land_rest).
    kill -0 "$pid" 2>/dev/null || { rm -f "$f"; continue; }
    [ "$what" = "$2" ] || continue
    o="${f##*/}" o="${o%.wait}"
    ids+=("$o")
    WORKER_BATCH_POST[$o]="$post"
  done < <(ls -tr "$dir"/*.wait 2>/dev/null)
  # In a subshell: refused as a whole is no alert, as each is then tried by itself.
  if [ ${#ids[@]} -gt 1 ] && (
    alert() { echo "$*"; }
    WORKER_BATCH_IDS=("${ids[@]}")
    worker_commit_batch "$2" || exit
    for o in "${ids[@]:1}"; do : >"$dir/$o.done"; rm -f "$dir/$o.wait"; done
  ); then
    return 0
  fi
  worker_commit_one "$@"
}

# Commit, push and settle the one puzzle _worker_finish passed, with the reprint partners it gives answers to.
worker_commit_one() {   # id what partial verdict pending
  local id="$1" what="$2" out
  local -a spec
  worker_carry "$id"
  index_lock
  puzzle_specs "$id" spec
  if ! out=$(stage_puzzle "$id" 2>&1); then
    index_unlock
    discard_carried "$id"
    alert "$WORKER_JOB could not stage $id's rows of tools/source_rows.py, so $what $id is not committed: $(printf '%s' "$out" | tail -5)"
    return 1
  fi
  # shellcheck disable=SC2046  # one path per line, none with a space
  worker_commit "$what $id" "${spec[@]}" $(python3 tools/own_rows.py paths) || { discard_carried "$id"; return 1; }
  WORKER_CARRIED[$id]=""
  worker_settle "$id" "$3" "$4" "$5"
  echo "committed $what $id"
  return 0
}

# What a committed puzzle changes in the ledgers: parked on what is still
# failing, or cleared. $2 is "p" when clues were dropped to ship it.
worker_settle() {   # id partial verdict pending
  if [ -n "$2" ] && [ "$3" = retry ]; then
    : # Left unparked and unnoted: the dropped clues are due, and the next pick, their tail, is what --tighten records.
  elif [ -n "$4" ]; then
    worker_note_committed "$1"
    python3 tools/failed_inputs.py record annotate "$1" --judged --reason "$4" || true
  else
    worker_settle_clean "$1"
  fi
}
# The puzzles nothing is still failing on: cleared, in one call a ledger.
worker_settle_clean() {   # id...
  [ $# -gt 0 ] || return 0
  worker_note_committed "$@"
  python3 tools/failed_inputs.py clear annotate "$@" --auto >/dev/null
  python3 tools/discard_alert.py clear "$@" --dir "$(worker_runs_root)/discards" || true
}
# A job that records what it changed (the pre-reset burn's scoped --tighten)
# names a file here; every puzzle a commit settles is one line in it.
worker_note_committed() { [ -z "${WORKER_COMMITTED_IDS:-}" ] || printf '%s\n' "$@" >>"$WORKER_COMMITTED_IDS"; }

# A landing that was killed part way and is to be done again: the puzzles it had already committed (their
# file moved between commit $3, where HEAD stood when it began, and HEAD, and is as HEAD has it) are settled and
# leave the bag of sid file $2. Landed again, a file with nothing to commit would be recorded as a run that
# wrote nothing. 0 when something is left to land; 1 when all of it had landed, its records gone.
worker_land_rest() {   # id sidfile base
  local id left=0 moved
  local -a done=()
  for id in $(worker_bag_ids "$2"); do
    moved=0
    [ -z "$3" ] || git --no-optional-locks diff --quiet "$3" HEAD -- "$(puzzle_spec "$id")" || moved=$?
    if [ "$moved" = 1 ] &&
       [ -z "$(git --no-optional-locks status --porcelain -- "$(puzzle_spec "$id")")" ]; then
      done+=("$id")
    else
      left=$((left + 1))
    fi
  done
  worker_settle_clean "${done[@]}"
  for id in "${done[@]}"; do echo "  [$id] was committed before its landing was stopped"; done
  if [ "$left" -gt 0 ]; then
    worker_bag_drop_all "$2" "${done[@]}"
    return 0
  fi
  worker_forget "$2"
  for id in "${done[@]}"; do worker_clean "$id"; done
  return 1
}

# One commit for every puzzle a bag finished and queued in WORKER_BATCH_IDS:
# "Annotate 9 puzzles" with the ids in the body, or the plain "Annotate id" for one. Their
# files and their rows of the shared tables are staged together, under the
# index lock, so the commit is the whole batch or nothing; push_puzzle_commit.sh
# then publishes it as one (its conflict handling is per puzzle file). On a
# failed stage or commit the puzzles stay in the tree, uncommitted, as a single
# failed commit leaves one. Empties the queue either way.
worker_commit_batch() {   # what
  local what="$1" out id subject post
  local -a ids=("${WORKER_BATCH_IDS[@]}") specs clean=()
  WORKER_BATCH_IDS=()
  [ "${#ids[@]}" -gt 0 ] || return 0
  worker_carry "${ids[@]}"
  index_lock
  puzzles_specs specs "${ids[@]}"
  if ! out=$(stage_puzzles "${ids[@]}" 2>&1); then
    index_unlock
    for id in "${ids[@]}"; do discard_carried "$id"; done
    alert "$WORKER_JOB could not stage ${ids[*]}'s files or rows of tools/source_rows.py, so $what ${ids[*]} is not committed: $(printf '%s' "$out" | tail -5)"
    return 1
  fi
  # The subject names the puzzles whose file this commit changes: one whose
  # file is already as HEAD has it (a sibling's commit swept it in, or the run
  # changed nothing) is settled below all the same but not listed (164738e46f2
  # named 20 puzzles and changed only the queue file).
  local -a named=()
  local staged
  staged=$(git --no-optional-locks diff --cached --name-only --no-renames -- "${specs[@]}")
  for id in "${ids[@]}"; do
    for post in "$id" ${WORKER_CARRIED[$id]:-}; do
      case "$staged"$'\n' in *"/$post.json"$'\n'*) named+=("$id"); break ;; esac
    done
  done
  if [ "${#named[@]}" -eq 1 ]; then subject="$what ${named[0]}"
  elif [ "${#named[@]}" -eq 0 ]; then subject="$what: queue rows of ${#ids[@]} puzzles, no puzzle file changed"
  else
    # Git convention, the owner's choice: a short subject, the ids in the body.
    subject="$what ${#named[@]} puzzles"
    WORKER_COMMIT_BODY="$(printf '%s' "${named[*]}" | fold -s -w 72)"
  fi
  # shellcheck disable=SC2046  # one path per line, none with a space
  if ! worker_commit "$subject" "${specs[@]}" $(python3 tools/own_rows.py paths); then
    for id in "${ids[@]}"; do discard_carried "$id"; done
    return 1
  fi
  for id in "${ids[@]}"; do
    WORKER_CARRIED[$id]=""
    post="${WORKER_BATCH_POST[$id]}"
    if [ -z "${post%%|*}${post#*|*|}" ]; then clean+=("$id")
    else worker_settle "$id" "${post%%|*}" "$(cut -d'|' -f2 <<<"$post")" "${post#*|*|}"; fi
    echo "committed $what $id"
  done
  worker_settle_clean "${clean[@]}"
  return 0
}
