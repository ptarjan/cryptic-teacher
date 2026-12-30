#!/bin/bash
# Is tools/puzzle_worker.sh the only thing that solves or annotates a puzzle,
# and is every cold solve made by the run that annotates it, its fill checked
# again before anything built on it ships?
#
# Paul's rule: we do not solve until we are hinting, and one turn does both. A
# solve run on its own pick spends a model on a grid the run may never
# annotate. The nightly and the burn differ only in which ids they work and how
# they pace it; the work itself
# is the worker's, so a second copy of the solve or annotate call anywhere is
# the place that rule would leak back in.
#
#     bash tests/test_puzzle_worker.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
. tests/_check.sh
check() { got_want_indented "$@"; }

# Code only: tests, prose and data may name the prompts freely.
code=$(git ls-files -- '*.sh' '*.py' '*.toml' '*.js' '*.mjs' '*.yml' '*.yaml' |
       grep -v '^tests/test_\|^puzzles/\|^clues_only/')

echo "the solve and annotate prompts are run from exactly one file"
# A model run on a prompt file is an --append-system-prompt-file naming it, or
# naming a variable that could hold it.
check "solve_prompt.md / annotate_prompt.md as a system prompt" \
  "$(grep -l -E -- '-system-prompt-file"?,? +"?(tools/(solve|annotate)_prompt\.md|\$)' $code | tr '\n' ' ')" \
  "tools/puzzle_worker.sh "
check "the cold-solve task" \
  "$(grep -l 'Solve the cryptic crossword' $code | tr '\n' ' ')" "tools/puzzle_worker.sh "

echo "a solve is asked for only by the run that annotates the puzzle"
check "nothing calls a solve-only run" \
  "$(grep -l 'worker_solve\|run_solve' $code | tr '\n' ' ')" ""
# The nightly: the loop's one worker_annotate takes the fill, which only an
# unsolved id in that loop sets, and worker_apply checks it after the run.
loop=$(awk '/^    for num in \$pending; do$/,/^    done$/' tools/daily_update.sh)
check "the nightly calls worker_annotate once, inside its loop, with the fill" \
  "$(grep -c '^[^#]*worker_annotate ' tools/daily_update.sh) $(grep -c 'worker_annotate .*"\$fill"$' <<<"$loop")" "1 1"
# shellcheck disable=SC2016  # the patterns match the literal text
check "the nightly sets a fill path only for an unsolved id" \
  "$(grep -c '^[^#]*fill="\${sidfile%.sid}\.fill"' tools/daily_update.sh) $(grep -A1 '\*" \$num "\*)' <<<"$loop" | grep -c 'fill="\${sidfile')" "1 1"
check "the nightly checks the fill once, after the run" \
  "$(grep -c '^[^#]*worker_apply ' tools/daily_update.sh) $(awk '/worker_annotate /{a=NR} /worker_apply /{p=NR} END{print (a && p && a < p)}' <<<"$loop")" "1 1"
# The burn: run_claude is the one caller of worker_annotate, and only
# pool_launch's annotate pool hands it a fill.
check "the burn calls worker_annotate only from run_claude, with the fill" \
  "$(grep -c '^[^#]*worker_annotate ' tools/prereset_backfill.sh) $(awk '/^run_claude\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c 'worker_annotate .*"\$fill"$')" "1 1"
launch=$(awk '/^pool_launch\(\) \{/,/^\}/' tools/prereset_backfill.sh)
# shellcheck disable=SC2016  # the patterns match the literal text
check "only the annotate pool gives a run a fill path" \
  "$(grep -c '^[^#]*fill="\$RUNS/\$id\.fill"$' tools/prereset_backfill.sh) $(grep -B3 'fill="\$RUNS' <<<"$launch" | grep -c 'WAVE_WHAT" = Annotate')" "1 1"
check "the burn checks the fill only through pool_apply_fill, which solve_applied and the run's own subshell call" \
  "$(grep -c '^[^#]*worker_apply ' tools/prereset_backfill.sh) $(awk '/^pool_apply_fill\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c 'worker_apply ') $(awk '/^solve_applied\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c 'pool_apply_fill ') $(awk '/^pool_launch\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c 'pool_apply_fill ')" "1 1 1 1"

# shellcheck disable=SC2016  # the patterns match the literal text
check "the burn offers and sets aside commits only in its sync's publish_commits" \
  "$(grep -c '^[^#]*push_puzzle_commit\.sh \(--set-aside \)\?"\$c"' tools/prereset_backfill.sh) $(awk '/^publish_commits\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c '^[^#]*push_puzzle_commit\.sh \(--set-aside \)\?"\$c"')" "2 2"

echo "what is done to one puzzle after its run is the worker's alone"
# Validating a puzzle, committing it, pushing it on its own, reopening its
# answers and discarding it are per-puzzle steps; a scheduler that grows its
# own copy is the nightly and the burn drifting apart again.
for f in tools/daily_update.sh tools/prereset_backfill.sh; do
  check "$f does not validate a puzzle itself" \
    "$(grep -c '^[^#]*tools/validate_annotations\.py "\$' "$f")" "0"
  check "$f does not apply a fill itself" "$(grep -c '^[^#]*python3 tools/apply_solution\.py' "$f")" "0"
  # Each script's own commits are its run's: the nightly's fetched puzzles
  # (committed and pushed as HEAD before anything annotates, its subject from
  # tools/commit_subject.py) and closing sweep, the burn's republish. Anything
  # else is a puzzle's. The burn's hourly sync publishes each local commit
  # origin lacks, whatever it holds, and hands one that conflicts back to
  # push_puzzle_commit.sh to keep (--set-aside, which commits and pushes
  # nothing); both only in publish_commits, below. (--sync-target only names the ref the
  # sync resets onto; it pushes nothing. --run is the unit's fallback when the
# rebase will not go: every commit origin lacks, not one puzzle.)
  check "$f does not commit or push one puzzle itself" \
    "$(grep '^[^#]*push_puzzle_commit\|^[^#]*git commit' "$f" | grep -vc "| python3 tools/commit_subject\.py \|Republish after \|push_puzzle_commit\.sh HEAD ||$\|! tools/push_puzzle_commit\.sh HEAD; }$\|^ *rc=0; tools/push_puzzle_commit\.sh \"\$c\" || rc=\$?$\|^ *if \[ \"\$rc\" = 3 \] \&\& tools/push_puzzle_commit\.sh --set-aside \"\$c\" \"\$1\"; then continue; fi$\|push_puzzle_commit\.sh --sync-target \|! tools/push_puzzle_commit\.sh --run; then$")" "0"
  check "$f does not reopen answers itself" "$(grep -c '^[^#]*tools/reopen_answers\.py' "$f")" "0"
  check "$f defines none of the worker's functions" \
    "$(grep -oE '^(worker_[a-z_]+|puzzle_spec|clues_spec|index_lock|index_unlock|discard_puzzle|stage_puzzle)\(\)' "$f" | tr '\n' ' ')" ""
  check "$f runs worker_finish once, so every puzzle it annotates is finished the same way" \
    "$(grep -c '^[^#]*worker_finish ' "$f")" "1"
  check "$f sources the worker" "$(grep -c '^\. "\$REPO/tools/puzzle_worker\.sh"$' "$f")" "1"
done
check "the nightly finishes a puzzle inside its annotation loop" \
  "$(grep -c 'worker_finish ' <<<"$loop")" "1"

echo "one run solves and annotates; the script then checks the fill"
# Driven with a fake claude and fake git and python3, so it spends nothing and
# touches no puzzle: what is checked is which calls the worker makes.
stub=$(mktemp -d)
trap 'rm -rf "$stub" tools/_ann_pw-test-$$.json tools/_puzzle_pw-test-$$.json' EXIT
cat >"$stub/claude" <<'STUB'
#!/bin/bash
printf '%s\n' "$*" >>"$CALLS"
# A run whose tool was refused a file on the media disk (downloads._say_refused).
[ -z "${REFUSE:-}" ] || echo "deferred: permission denied on the media disk (/m/a.pdf) -- STOP NOW: x" >>"$CT_MEDIA_REFUSED_LOG"
# Everything after `-p <task>`, one argument per line, for the prefix check.
[ -n "${PREFIX:-}" ] && printf '%s\n' "${@:3}" >"$PREFIX"
# The puzzle the run's hook may check behind it (annotate_check.hook).
[ -n "${PREFIX:-}" ] && printf '%s' "${CT_AUTO_CHECK-unset}" >"$PREFIX.auto"
# A run that solved: its fill is where its task said.
fill=$(sed -n 's/.*writing your fill to \([^;]*\);.*/\1/p' <<<"$*")
[ -n "$fill" ] && [ -n "${WRITE_FILL:-}" ] && echo '{"1-across": {"answer": "X", "definition": "x"}}' >"$fill"
echo "done"
STUB
chmod +x "$stub/claude"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
flow() (   # mode: accepted | denied | refused | nofill | nohints | traceback | badhints | mend-nofill | mend-nodef | mend-noans | mend-twice | mend-hints
  PATH="$stub:$PATH" CALLS="$stub/calls" EVENTS="$stub/events"
  export CALLS
  : >"$CALLS"; : >"$EVENTS"
  case "$1" in nofill|mend-nofill) ;; *) export WRITE_FILL=1 ;; esac
  # shellcheck disable=SC2034  # read by the sourced worker
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . tools/puzzle_worker.sh
  session_id() { echo sid-1; }
  session_exists() { false; }
  git() { echo "git $*" >>"$EVENTS"; }
  alert() { echo "alert $*" >>"$EVENTS"; }
  discard_puzzle() { echo "discard $1" >>"$EVENTS"; }
  python3() {
    echo "python3 $*" >>"$EVENTS"
    case "$1" in
      tools/apply_solution.py)
        [ "$MODE" = deferred ] && { echo "deferred: media disk not mounted (/Volumes/Media)"; return 75; }
        [ "$MODE" = denied ] && { echo "deferred: permission denied on the media disk (/m/a.pdf) -- STOP NOW: x"; return 75; }
        [ "$MODE" = answered ] && { echo "$2 already has published solutions — refusing to overwrite"; return 1; }
        [ "$MODE" = refused ] && { echo "REJECTED — 1 problem(s), nothing written:"; echo "  1-across: crossing disagrees"; return 1; }
        # azed-2578 and listener-4 as the burn's check printed them (12-03, 10-09)
        [ "$MODE" = mend-noans ] && { echo "REJECTED — 3 problem(s), nothing written:"; echo "  27-down: no answer given"; echo "  31-down: 'HYA' is 3 letters, grid wants 4"; echo "  27-down: no definition given"; return 1; }
        case "$MODE" in mend-nodef|mend-twice) echo "REJECTED — 1 problem(s), nothing written:"; echo "  1-across: no definition given"; return 1 ;; esac
        echo "wrote 1 solutions" ;;
      tools/annotate_check.py)
        echo "session $CLAUDE_CODE_SESSION_ID" >>"$EVENTS"
        [ "$MODE" = nohints ] && { echo "annotate_check $2: STOPPED — the annotations were not applied"; return 2; }
        [ "$MODE" = mend-hints ] && { printf 'apply_annotations: x.json: refused to write, fix these in the _ann file:\n  6-down quotes Deadly\n  ERROR: 17A: no annotation.\nannotate_check %s: STOPPED\n' "$2"; return 2; }
        [ "$MODE" = badhints ] && { printf '  ERROR: 14A: no annotation.\nannotate_check %s: STOPPED\n' "$2"; return 2; }
        # book-27016 (12-07): apply_annotations died in a traceback, so no line of its own opened with its name
        [ "$MODE" = traceback ] && { printf 'Traceback (most recent call last):\n  File "tools/apply_annotations.py", line 453, in mend_clues\n    raise ValueError(x)\nValueError: %s 9-across: new clue text breaks its annotation\n\nwhat the validator says about the same annotations:\n  warn: puzzle: 11 cryptic definitions\n\nannotate_check %s: STOPPED\n' "$2" "$2"; return 2; } ;;
      tools/failed_inputs.py) echo "recorded" ;;
    esac
    return 0
  }
  MODE="$1"
  id="pw-test-$$" fill="$stub/fill" sidfile="$stub/sid"
  : >"tools/_ann_$id.json"
  worker_annotate "$id" "$stub/log" "$sidfile" "Annotate it from tools/_puzzle_$id.json." "" "$fill"
  echo "rc=$?"
  echo "calls=$(wc -l <"$CALLS" | tr -d ' ')"
  echo "sid=$(cat "$sidfile")"
  note=""
  case "$MODE" in mend-*) session_exists() { true; }; note="$stub/note"; rm -f "$note" ;; esac
  [ "$MODE" = mend-twice ] && touch "$sidfile.mended"
  worker_apply "$id" "$fill" "$stub/log" "$stub/verdict" "$sidfile" "$note"
  echo "applied=$?"
  echo "note=$(head -1 "$stub/note" 2>/dev/null | cut -c1-40)"
  echo "ann=$([ -e "tools/_ann_$id.json" ] && echo kept || echo gone)"
  echo "fill=$([ -s "$fill" ] && echo kept || echo gone)"
  # (this sid file has no .sid suffix, so its marker is beside it as <sidfile>.deferred)
  echo "deferred=$([ -e "$sidfile.deferred" ] && echo yes || echo no)"
)
got() { sed -n "s/^$1=//p" <<<"$out"; }

out=$(flow accepted)
argv=$(cat "$stub/calls") events=$(cat "$stub/events")
check "one claude call does both" "$(got calls)" "1"
check "its task sends it to the solve method, then the annotation" \
  "$(grep -c 'Read tools/solve_prompt.md.*this task: Annotate it' <<<"$argv")" "1"
check "on the annotation's system prompt" \
  "$(sed -n 's/.*--append-system-prompt-file \([^ ]*\).*/\1/p' <<<"$argv")" "tools/annotate_prompt.md"
check "with no web, since it solves" \
  "$(grep -o -- '--allowedTools [^ ]*' <<<"$argv" | grep -c 'WebSearch\|WebFetch')" "0"
check "its conversation is marked as a solve's" "$(got sid)" "sid-1 solve"
check "the fill is applied from the committed puzzle, then the hints put back" \
  "$(grep -o 'git checkout\|tools/apply_solution.py [^ ]* --fill\|tools/solve_misses.py keep-log\|tools/annotate_check.py' <<<"$events" | tr '\n' '|')" \
  "git checkout|tools/apply_solution.py pw-test-$$ --fill|tools/solve_misses.py keep-log|tools/annotate_check.py|"
check "as the run's own session, where their author is read" "$(grep -c '^session sid-1$' <<<"$events")" "1"
check "and accepted" "$(got applied)" "0"
check "with nothing recorded or discarded" "$(grep -c 'failed_inputs\|^discard' <<<"$events")" "0"

out=$(flow answered)
events=$(cat "$stub/events")
check "a fill for a puzzle answered meanwhile is rejected" "$(got applied)" "1"
check "and is no verdict on the puzzle" "$(grep -c 'failed_inputs' <<<"$events")" "0"

out=$(flow refused)
events=$(cat "$stub/events")
check "a refused fill is rejected" "$(got applied)" "1"
check "and recorded in the solve ledger as judged, with the applier's reason" \
  "$(grep -c 'failed_inputs.py record solve pw-test-[0-9]* --judged --reason 1-across: crossing disagrees' <<<"$events")" "1"
check "its puzzle and rows discarded" "$(grep -c '^discard pw-test' <<<"$events")" "1"
check "its hints never applied" "$(grep -c 'tools/annotate_check.py' <<<"$events")" "0"
check "and its annotation file gone, so no later run builds on it" "$(got ann)" "gone"

out=$(flow deferred)
events=$(cat "$stub/events")
check "a fill the applier could not check for the media disk is deferred" "$(got applied)" "4"
check "its fill is kept, for the next launch to apply" "$(got fill)" "kept"
check "marked as deferred, so the next launch applies it before a model call" "$(got deferred)" "yes"
check "its annotation file is kept" "$(got ann)" "kept"
check "nothing is recorded, discarded or alerted" "$(grep -c 'failed_inputs\|^discard\|^alert' <<<"$events")" "0"
check "and its hints are not put back yet" "$(grep -c 'tools/annotate_check.py' <<<"$events")" "0"
out=$(flow accepted)
check "an applied fill is not marked deferred" "$(got deferred)" "no"
out=$(flow denied)
events=$(cat "$stub/events")
check "a fill the applier was refused a file for is deferred the same way" "$(got applied)|$(got fill)|$(got deferred)" "4|kept|yes"
check "and is no verdict on the puzzle" "$(grep -c 'failed_inputs\|^discard' <<<"$events")" "0"
out=$(REFUSE=1 flow accepted)
check "a refusal inside the session reaches the run's log" \
  "$(grep -c '^deferred: permission denied on the media disk (/m/a.pdf)' "$stub/log")" "1"

out=$(flow nohints)
events=$(cat "$stub/events")
check "hints that did not land reject the solve" "$(got applied)" "2"
check "its puzzle and rows discarded, so no fill ships without them" "$(grep -c '^discard pw-test' <<<"$events")" "1"
check "said out loud" "$(grep -c '^alert test solved pw-test-[0-9]* but could not put its hints back' <<<"$events")" "1"
check "with nothing recorded against the fill" "$(grep -c 'failed_inputs' <<<"$events")" "0"

out=$(flow traceback)
events=$(cat "$stub/events")
check "hints lost to a traceback reject the solve" "$(got applied)" "2"
check "and the alert names the exception, not only the validator's preview" \
  "$(grep -c '^ValueError: pw-test-[0-9]* 9-across: new clue text breaks its annotation' <<<"$events")" "1"
check "without the traceback's frames" "$(grep -c 'File "tools/apply_annotations.py"' <<<"$events")" "0"

out=$(flow badhints)
events=$(cat "$stub/events")
check "hints the validator refused reject the solve" "$(got applied)" "2"
check "and are recorded against the puzzle as judged, with the error" \
  "$(grep -c 'failed_inputs.py record annotate pw-test-[0-9]* --judged --reason   ERROR: 14A: no annotation.' <<<"$events")" "1"

out=$(flow nofill)
events=$(cat "$stub/events")
check "a run that wrote no fill is rejected" "$(got applied)" "1"
check "recorded unjudged, for the ledger to tell a lockout from a verdict" \
  "$(grep -c 'failed_inputs.py record solve pw-test-[0-9]* --reason done' <<<"$events")" "1"
check "without asking the applier" "$(grep -c 'apply_solution' <<<"$events")" "0"

echo "a mendable refusal resumes the conversation once instead of discarding it"
out=$(flow mend-nofill)
events=$(cat "$stub/events")
check "a run that wrote no fill is sent back to write one" "$(got applied)" "3"
check "with a note saying so" "$(got note)" "You stopped without writing your fill to"
check "nothing recorded" "$(grep -c 'failed_inputs' <<<"$events")" "0"
check "its annotation file kept for the resume" "$(got ann)" "kept"
out=$(flow mend-nodef)
events=$(cat "$stub/events")
check "a fill short only of definitions is sent back" "$(got applied)" "3"
check "with a note naming them" "$(grep -c '^  1-across: no definition given$' "$stub/note")" "1"
check "nothing recorded against it" "$(grep -c 'failed_inputs' <<<"$events")" "0"
out=$(flow mend-noans)
events=$(cat "$stub/events")
check "a fill short of answers or a letter is sent back" "$(got applied)" "3"
check "with a note naming the entry left out" "$(grep -c '^  27-down: no answer given$' "$stub/note")" "1"
check "and the one counted wrong" "$(grep -c "^  31-down: 'HYA' is 3 letters, grid wants 4$" "$stub/note")" "1"
check "nothing recorded against it" "$(grep -c 'failed_inputs' <<<"$events")" "0"
out=$(flow refused)
check "a crossing that disagrees is still recorded, not resumed" "$(got applied)" "1"
out=$(flow mend-twice)
events=$(cat "$stub/events")
check "a second refusal of the same conversation is recorded as before" "$(got applied)" "1"
check "in the solve ledger, judged" "$(grep -c 'failed_inputs.py record solve pw-test-[0-9]* --judged --reason 1-across: no definition given' <<<"$events")" "1"
check "with no new note" "$(got note)" ""
out=$(flow mend-hints)
events=$(cat "$stub/events")
check "hints that did not land on an accepted fill go back once" "$(got applied)" "3"
check "with a note quoting apply_annotations' refusal" "$(grep -c '^apply_annotations: x.json: refused to write' "$stub/note")" "1"
check "and telling it to apply its fill again" "$(grep -c 'Apply your fill again with python3 tools/apply_solution.py' "$stub/note")" "1"
check "nothing recorded or alerted" "$(grep -c 'failed_inputs\|^alert' <<<"$events")" "0"
check "its annotation file kept for the resume" "$(got ann)" "kept"

echo "a clue list no grid can hold is recorded, not solved"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
imp() (   # bad | ok
  # shellcheck disable=SC2034  # read by the sourced worker
  WORKER_JOB="test"
  . tools/puzzle_worker.sh
  : >"$stub/events"
  python3() {
    echo "python3 $*" >>"$stub/events"
    [ "$1 $MODE" = "tools/clues_only.py bad" ] && { echo "pw-imp: no grid can hold this clue list: its down lengths do not pair off"; return 1; }
    return 0
  }
  MODE="$1"
  worker_implausible pw-imp >/dev/null
  echo "rc=$?"
)
out=$(imp bad)
check "an implausible list is not launched" "$(got rc)" "0"
check "and is recorded in the solve ledger, judged" \
  "$(grep -c 'failed_inputs.py record solve pw-imp --judged --reason pw-imp: no grid can hold' "$stub/events")" "1"
out=$(imp ok)
check "a plausible one is launched" "$(got rc)" "1"
check "with nothing recorded" "$(grep -c 'failed_inputs' "$stub/events")" "0"

echo "a run stops the moment its check is clean"
check "the clean report and the preamble hold tell it to stop" "$(grep -c '^        print(STOP_NOW)$' tools/annotate_check.py)" "2"
check "and both prompts say no summary after a clean check" \
  "$(grep -l 'no summary' tools/annotate_prompt.md tools/solve_prompt.md | wc -l | tr -d ' ')" "2"
check "the solve prompt keeps the fill on disk, guesses flagged" \
  "$(grep -c '"guess": true' tools/solve_prompt.md)" "1"

echo "every run sends the same cached prefix; only the task differs"
# The system prompt, tool definitions and skill/agent listings come from these
# flags, so a flag that varied by puzzle or by kind of run would make every
# run write its own cache. --session-id, --allowedTools and --max-turns are
# not in the prompt and are masked.
prefix_args() (   # id fill
  PATH="$stub:$PATH" CALLS="$stub/calls" PREFIX="$stub/prefix"
  export CALLS PREFIX
  # shellcheck disable=SC2034  # read by the sourced worker
  CLAUDE_HEADLESS=(--strict-mcp-config) WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . tools/puzzle_worker.sh
  session_id() { echo sid-x; }
  session_here() { false; }
  worker_annotate "$1" "$stub/log" "$stub/sid-$1" "Annotate $1." "" "$2" >/dev/null
  awk 'm { m = 0; print "<masked>"; next }
       /^--(session-id|allowedTools|max-turns)$/ { m = 1 } { print }' "$PREFIX"
)
keyed=$(prefix_args times-1 "")
keyed_auto=$(cat "$stub/prefix.auto")
solve=$(prefix_args guardian-2 "$stub/fill2")
check "a keyed run and a cold solve of another puzzle send identical prompt flags" \
  "$([ -n "$keyed" ] && [ "$keyed" = "$solve" ] && echo same || diff <(echo "$keyed") <(echo "$solve"))" "same"

check "a run of one puzzle ends at its clean check" \
  "$(grep -A1 -x -- --settings <<<"$keyed" | tail -1)" "tools/annotate_run_settings.json"
check "and has the file it Writes checked for it: the launcher names its puzzle" "$keyed_auto" "times-1"
prefix_args guardian-2 "$stub/fill2" >/dev/null
check "and so has a cold solve: its answers are applied before it writes the hints" "$(cat "$stub/prefix.auto")" "guardian-2"
printf 'times-1\ntimes-2\n' >"$stub/sid-times-1.bag"
check "a bag does not: it has a next puzzle" "$(prefix_args times-1 "" | grep -cx -- --settings)" "0"
check "and its file is no puzzle's" "$(cat "$stub/prefix.auto")" ""
rm -f "$stub/sid-times-1.bag"
# The hook reads the whole tool event on stdin and speaks only of the line annotate_check prints.
ends=$(python3 -c 'import json; print(json.load(open("tools/annotate_run_settings.json"))["hooks"]["PostToolUse"][0]["hooks"][0]["command"])')
line=$(python3 -c 'import sys; sys.path.insert(0, "tools"); import annotate_check as a; print(a.RUN_COMPLETE % "times-1")')
check "the hook stops the run on annotate_check's last line" \
  "$(echo "{\"tool_response\":{\"stdout\":\"ok\\n$line\"}}" | bash -c "$ends" | python3 -c 'import json,sys; print(json.load(sys.stdin)["continue"])')" "False"
check "and says nothing after any other command" "$(echo '{"tool_response":{"stdout":"1 error"}}' | bash -c "$ends")" ""

echo "what a run reads first is in its task, so it spends no turn on it"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
task_of() (   # id fill task
  # shellcheck disable=SC2034  # read by the sourced worker
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . tools/puzzle_worker.sh
  session_id() { echo sid-x; }
  session_here() { false; }
  python3() { [ "$1" = tools/solve_packet.py ] && printf '%s' "$PACKET"; return 0; }
  export TASK_OUT="$stub/task"
  printf '#!/bin/bash\nprintf "%%s" "$2" >"$TASK_OUT"\n' >"$stub/bin/claude"; chmod +x "$stub/bin/claude"
  PATH="$stub/bin:$PATH"
  worker_annotate "$1" "$stub/log" "$stub/sid-$1" "$3" "" "$2" >/dev/null
  cat "$stub/task"
)
mkdir -p "$stub/bin"
view="tools/_puzzle_pw-test-$$.json"
echo '{"entries": ["1-across | - | BETA | letter"]}' >"$view"
out=$(task_of "pw-test-$$" "" "Annotate it from $view.")
check "a keyed run's task holds its view" "$(grep -c 'BETA | letter' <<<"$out")" "1"
check "and says not to Read it" "$(grep -c "^$view in full, so do not Read it:" <<<"$out")" "1"
check "a task naming no view is sent as it is" "$(task_of "pw-test-$$" "" "Fix it.")" "Fix it."
rm -f "$view"
check "so is one whose view is missing" "$(task_of "pw-test-$$" "" "Annotate it from $view.")" "Annotate it from $view."
PACKET="1-across  1A (4) Second letter"
out=$(task_of "pw-test-$$" "$stub/fill" "Annotate it.")
check "a solve's task holds the clues" "$(grep -c '^1-across  1A (4) Second letter' <<<"$out")" "1"
check "and the method" "$(grep -c '^# Solving a puzzle that has no published answers' <<<"$out")" "1"
check "with no order to read it" "$(grep -c 'Read tools/solve_prompt.md' <<<"$out")" "0"
check "naming where the fill goes" "$(grep -c "writing your fill to $stub/fill;" <<<"$out")" "1"

check "the tool list is fixed by --tools" "$(grep -c -- '^--tools$' <<<"$keyed")" "1"

echo "a git add refused by another command's index.lock is tried again"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
stage_with() (   # how many adds are refused before one goes through
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . tools/puzzle_worker.sh
  n=0
  git() { case "$1" in add) n=$((n + 1)); [ "$n" -gt "$REFUSE" ];; *) return 0;; esac; }
  python3() { return 0; }
  sleep() { :; }
  REFUSE="$1"
  stage_puzzle pw-test-$$ && echo "staged after $n" || echo "refused after $n"
)
check "two refusals, then staged" "$(stage_with 2)" "staged after 3"
check "a lock that never clears still fails, after five tries" "$(stage_with 99)" "refused after 5"

echo "a git commit refused by another command's index.lock is tried again"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
commit_with() (   # refusals before one goes through; why
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . tools/puzzle_worker.sh
  # worker_commit runs git commit inside $( ), so the count lives in a file
  tries=$(mktemp)
  git() { case "$1" in commit) echo x >>"$tries"; [ "$(wc -l <"$tries")" -gt "$REFUSE" ] && return 0
    echo "fatal: Unable to create '.git/$WHY': File exists."; return 128;; *) return 0;; esac; }
  python3() { return 0; }
  sleep() { :; }
  alert() { :; }
  index_unlock() { :; }
  REFUSE="$1" WHY="$2"
  # worker_commit pushes through tools/push_puzzle_commit.sh by path: a stub
  # one, or the real one would push whatever this checkout's HEAD holds
  stub=$(mktemp -d); mkdir "$stub/tools"; printf 'exit 0\n' >"$stub/tools/push_puzzle_commit.sh"
  chmod +x "$stub/tools/push_puzzle_commit.sh"; cd "$stub" || exit
  worker_commit "Annotate pw-test" x >/dev/null && r=committed || r=refused
  echo "$r after $(wc -l <"$tries")"; rm -rf "$tries" "$stub"
)
check "two lock refusals, then committed" "$(commit_with 2 index.lock)" "committed after 3"
check "a lock that never clears still fails, after five tries" "$(commit_with 99 index.lock)" "refused after 5"
check "any other refusal is not retried" "$(commit_with 99 HEAD.lock)" "refused after 1"

echo "an index.lock left by a killed git is cleared, one still fresh is waited on"
# shellcheck disable=SC2329  # called through the sourced worker
stale_lock() (   # age of the lock in minutes; prints whether it is still there after
  repo=$(mktemp -d)
  trap 'rm -rf "$repo"' EXIT
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . "$PWD/tools/puzzle_worker.sh"
  cd "$repo" || exit 1
  git init -q .
  touch -d "$1 minutes ago" .git/index.lock
  CT_LOCK_WAIT_SECS=2 clear_stale_index_lock 2>/dev/null
  [ -e .git/index.lock ] && echo kept || echo cleared
)
check "a ten-minute-old empty lock is removed" "$(stale_lock 10)" "cleared"
check "a lock a git may still hold is left alone" "$(stale_lock 0)" "kept"
# A lock past ten seconds is stale as soon as no git is alive in the tree
# (10-17 12:27:36: four more puzzles failed inside the two minutes).
# shellcheck disable=SC2329  # called through the sourced worker
stale_secs() (   # age in seconds, "live" to keep a git alive in the tree; prints kept/cleared
  repo=$(mktemp -d)
  trap 'rm -rf "$repo"; [ -n "${gp:-}" ] && kill "$gp" 2>/dev/null' EXIT
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . "$PWD/tools/puzzle_worker.sh"
  cd "$repo" || exit 1
  git init -q .
  touch -d "$1 seconds ago" .git/index.lock
  if [ "$2" = live ]; then
    # a process whose name is "git", working in the repo, as a live git is.
    # A script, not a copy of sleep: ubuntu-26.04's sleep is the uutils
    # multicall binary, which named "git" exits at once instead of sleeping.
    mkdir "$repo/bin"
    printf '#!/bin/sh\nsleep "$1" & c=$!\ntrap '"'"'kill $c; exit'"'"' TERM\nwait\n' >"$repo/bin/git"
    chmod +x "$repo/bin/git"
    ( cd "$repo" && exec "$repo/bin/git" 20 ) &
    gp=$!
    sleep 0.3
  fi
  CT_LOCK_WAIT_SECS=2 clear_stale_index_lock 2>/dev/null
  [ -e .git/index.lock ] && echo kept || echo cleared
)
check "a 30-second-old lock with no git alive in the tree is removed at once" "$(stale_secs 30 none)" "cleared"
check "a 5-second-old lock is left alone" "$(stale_secs 5 none)" "kept"
check "a 30-second-old lock with a git alive in the tree is left alone" "$(stale_secs 30 live)" "kept"

echo "index-rewriting git commands outside the runs' stage and commit take their turn"
# genius-177 (stage) and sundaytimes-5154 (commit) were refused index.lock by the
# sync's tree-wide checkout and a sibling's discard, neither under ct-index.lock.
# shellcheck disable=SC2329  # called through the sourced worker
lock_turn() (   # prints "ran after release" when the command waited for the holder
  repo=$(mktemp -d)
  trap 'rm -rf "$repo"' EXIT
  CLAUDE_HEADLESS=() WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
  . "$PWD/tools/puzzle_worker.sh"
  cd "$repo" || exit 1
  git init -q .
  ( exec 8>"$(git rev-parse --git-path ct-index.lock)"; flock 8; sleep 2; touch released ) &
  sleep 0.5
  under_index_lock sh -c '[ -e released ] && echo "ran after release" || echo "ran while held"'
  wait
)
check "under_index_lock waits for a holder of ct-index.lock" "$(lock_turn)" "ran after release"
check "the sync's tree-wide checkout and reset are taken in turn" \
  "$(grep -c 'under_index_lock git checkout -q -- "\${_mod\[@\]}"\|flock -w 300 7 && {$' tools/prereset_backfill.sh)" "2"
check "no git status in the worker or burn takes an optional index lock" \
  "$(grep -c '^[^#]*git status --porcelain' tools/puzzle_worker.sh tools/prereset_backfill.sh | tr '\n' ' ')" \
  "tools/puzzle_worker.sh:0 tools/prereset_backfill.sh:0 "

echo "a discard salvages what the run wrote, and tools/salvaged.sh restores it"
salvage_flow() (
  repo=$(mktemp -d)
  trap 'rm -rf "$repo"' EXIT
  cp tools/puzzle_worker.sh tools/index_lock.sh tools/salvaged.sh "$repo/" 2>/dev/null
  cd "$repo" || exit 1
  mkdir -p tools puzzles/pw/2020 .ct-runs/job && mv puzzle_worker.sh index_lock.sh salvaged.sh tools/
  git init -q . && git config user.email t@t && git config user.name t
  echo '{}' >puzzles/pw/2020/pw-salv.json && git add puzzles && git commit -qm base
  printf '.ct-runs/\ntools/_*\n' >.gitignore
  echo '{"run": 1}' >puzzles/pw/2020/pw-salv.json
  echo '{"1-across": {"x": 1}}' >tools/_ann_pw-salv.json
  echo 'sid-9 solve' >.ct-runs/job/pw-salv.sid
  # shellcheck disable=SC2034  # read by the sourced worker
  WORKER_JOB=test SALVAGE_ROOT="$repo/salvage"
  . tools/puzzle_worker.sh
  mkdir -p salvage/pw-salv/20200101T000000Z && touch -t 202001010000 salvage/pw-salv/20200101T000000Z
  worker_salvage pw-salv
  worker_salvage pw-salv
  d=$(find salvage/pw-salv -mindepth 1 -maxdepth 1 -type d)
  printf 'dirs=%s\nfiles=%s\nsession=%s\n' "$(wc -l <<<"$d" | tr -d ' ')" "$(ls "$d" | tr '\n' ' ')" "$(cat "$d/session")"
  rm tools/_ann_pw-salv.json
  out=$(SALVAGE_ROOT="$repo/salvage" bash tools/salvaged.sh pw-salv --restore)
  printf 'restored=%s\nland=%s\n' "$(cat tools/_ann_pw-salv.json)" "$(tail -1 <<<"$out")"
  SALVAGE_ROOT="$repo/salvage" bash tools/salvaged.sh pw-salv --restore >/dev/null; echo "again=$?"
)
out=$(salvage_flow)
check "one copy per distinct state, the 14-day-old one pruned, with the run's files and session" \
  "$(got dirs) $(got files)$(got session)" "1 _ann_pw-salv.json puzzle.json session sid-9"
check "restored into tools/ for annotate_check, landing as the run's session" \
  "$(got restored) | $(got land)" '{"1-across": {"x": 1}} | land it: CLAUDE_CODE_SESSION_ID=sid-9 python3 tools/annotate_check.py pw-salv'
check "never over a live run's _ann file" "$(got again)" "1"

echo "a run wrong only in blank clues ships the hints that validated (nation-3405, 10-12)"
# What counts as only blank is the table's: tests/test_worker_verdict.py.
check "worker_finish records it so the hole is not bought again" \
  "$(grep -c 'record annotate "\$1" --judged --reason "\$4"' tools/puzzle_worker.sh)" "1"
check "worker_finish drops only the failing clues (drop_failed_clues.py), then validates what is left as blanks" \
  "$(grep -c 'python3 tools/drop_failed_clues.py "\$id"' tools/puzzle_worker.sh)" "1"

echo "a refused fill is reported by its first problem, not its last (genius-41, 10-13)"
verdict_line() ( . tools/puzzle_worker.sh; printf '%s\n' "$1" >"$stub/verdict"; worker_verdict_line "$stub/verdict"; )
check "answers missing: the line says so, not 'no definition given'" \
  "$(verdict_line $'genius-41: 28 entries, 12 answers given, 20 crossing cells\nREJECTED — 4 problem(s), nothing written:\n  1-down: no answer given\n  5-across: no answer given\n  1-down: no definition given\n  5-across: no definition given\n')" \
  "1-down: no answer given (and 3 more)"
check "one problem: no count" \
  "$(verdict_line $'x: 28 entries\nREJECTED — 1 problem(s), nothing written:\n  2-down: no definition given')" \
  "2-down: no definition given"
check "a clues-only refusal, counted from its list" \
  "$(verdict_line $'x: REJECTED, held clues-only, nothing written:\n  no single grid holds these answers\n  3-across: no answer given')" \
  "no single grid holds these answers (and 1 more)"
check "anything else (a RefusedWrite, a CLI log): its last line, as before" \
  "$(verdict_line $'Traceback\nthe model said the check REJECTED it\n  quoted\npuzzle_integrity.RefusedWrite: refusing to write x: SETTER\n\n')" \
  "puzzle_integrity.RefusedWrite: refusing to write x: SETTER"
check "the burn's log, the ledger and the mend note all use it" \
  "$(grep -c 'worker_verdict_line "\$verdict"' tools/prereset_backfill.sh) $(grep -c 'worker_verdict_line "\$said"\|worker_verdict_line "\$verdict"' tools/puzzle_worker.sh)" "2 3"

echo "a finished puzzle's scratch in tools/ is deleted, nobody else's"
check "worker_finish cleans up after the puzzle" \
  "$(awk '/^worker_finish\(\) \{/,/^\}/' tools/puzzle_worker.sh | grep -c '^ *worker_clean "\$1"$')" "1"
check "the burn's drop and checkpoint clean up too" \
  "$(awk '/^drop_failed\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c 'worker_clean "\$m"') $(awk '/^pool_checkpoint\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c '^ *worker_sweep_scratch$')" "1 1"
scratch=$(mktemp -d)
worker=$PWD/tools/puzzle_worker.sh
(
  cd "$scratch" && mkdir tools && git init -q . || exit 1
  . "$worker"
  for f in _ann_cryptic-301.json _puzzle_cryptic-301.json _fill_cryptic-301.json \
           _withdrawn_cryptic-301.txt _ann_cryptic-30111.json _puzzle_cryptic-30111.json \
           _peek3.py _w2.json _tracked_old.py _peek_new.py _ann_old-1.json; do
    echo x >"tools/$f"
  done
  git add -f tools/_tracked_old.py
  touch -d '-7 hours' tools/_peek3.py tools/_w2.json tools/_tracked_old.py tools/_ann_old-1.json
  worker_clean cryptic-301
  worker_sweep_scratch
  ls tools | tr '\n' ' '
) >"$scratch.out" 2>&1
check "worker_clean takes the id's files, worker_sweep_scratch the old unnamed ones" \
  "$(cat "$scratch.out")" \
  "_ann_cryptic-30111.json _ann_old-1.json _peek_new.py _puzzle_cryptic-30111.json _tracked_old.py "
rm -rf "$scratch" "$scratch.out"

echo "a bag: several puzzles in one conversation, each finished and failed on its own"
# The per-puzzle steps are stubbed, so what is checked is the bag's own logic:
# which puzzles each step visits, and that one failing leaves the others alone.
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
bagflow() (   # mode: finish | cutoff | failed
  # shellcheck disable=SC2034  # read by the sourced worker
  WORKER_JOB=test
  . tools/puzzle_worker.sh
  runs=$(mktemp -d); trap 'rm -rf "$runs"' EXIT
  sid="$runs/pw-a.sid"
  echo "sid-9" >"$sid"; printf 'pw-a\npw-b\npw-c\npw-d\n' >"$runs/pw-a.bag"
  : >"$runs/log"; : >"$runs/events"
  worker_clean() { echo "clean $1" >>"$runs/events"; }
  _worker_finish() {
    echo "finish $1 $(basename "$4")" >>"$runs/events"
    case "$MODE:$1" in *:pw-b) return 1 ;; finish:pw-c) return 2 ;; cutoff:pw-c) return 3 ;; esac
    return 0
  }
  _worker_failed_one() {
    echo "failed $1 $(basename "$4")" >>"$runs/events"
    [ "$1" = pw-b ] && { echo "note for $1" >"$3"; return 1; }   # discarded: a note, edits not kept
    [ "$1" = pw-c ] && { rm -f "$3"; return 1; }   # withdrew: no note
    echo "note for $1" >"$3"; return 0
  }
  MODE="$1"
  case "$MODE" in
    failed)
      worker_failed pw-a Annotate "$runs/note" "$sid"; echo "rc=$?"
      echo "bag=$(tr '\n' ' ' <"$runs/pw-a.bag")"
      echo "note=$(grep -c '^\[pw-[abd]\]' "$runs/note") $(head -1 "$runs/note" | cut -c1-30)" ;;
    *)
      worker_finish_bag pw-a Annotate "$sid" "$runs/log"; echo "rc=$?"
      echo "again=$WORKER_BAG_AGAIN"
      echo "left=$(cat "$runs/pw-a.bag" 2>/dev/null | tr "\n" " ")"
      echo "sid=$([ -e "$sid" ] && echo kept || echo forgotten)" ;;
  esac
  echo "cleaned=$(grep -c '^clean' "$runs/events")"
  echo "cleanedlate=$(awk '/^finish/ && seen {bad=1} /^clean pw-a$/ {seen=1} END {print bad ? "no" : "yes"}' "$runs/events")"
  echo "visited=$(grep -E '^(finish|failed)' "$runs/events" | awk '{print $2}' | tr '\n' ' ')"
  echo "logs=$(grep '^finish' "$runs/events" | awk '{print $3}' | sort -u | wc -l | tr -d ' ')"
)
out=$(bagflow finish)
check "every puzzle of the bag is finished, each on its own log" "$(got visited)$(got logs)" "pw-a pw-b pw-c pw-d 4"
check "one that fails (pw-b) does not stop the rest" "$(got rc)" "0"
check "the leader's files, the bag's among them, outlast every member's fix run" \
  "$(got cleaned) $(got cleanedlate)" "4 yes"
check "one reopened to be solved again is handed back" "$(got again)" "pw-c"
check "and when all are done the conversation is forgotten" "$(got sid) $(got left)" "forgotten "
out=$(bagflow cutoff)
check "a cut-off fix run stops the bag with 3" "$(got rc)" "3"
check "leaving that puzzle and the ones after it on the bag, the conversation kept" \
  "$(got left)|$(got sid)" "pw-c pw-d |kept"
check "the puzzles before it are cleaned, the leader's files kept with the conversation" "$(got cleaned)" "1"
out=$(bagflow failed)
check "a stopped bag asks each puzzle what to keep" "$(got visited)" "pw-a pw-b pw-c pw-d "
check "the ones that kept edits are kept (0), the others are not" "$(got rc)" "0"
check "the withdrawn puzzle leaves the bag, the discarded one stays to be redone" "$(got bag)" "pw-a pw-b pw-d "
check "one note for the one conversation, a section for each" "$(got note)" "3 This session holds several puz"

echo "a bag's puzzles that validate go in one commit (10-17: one commit per puzzle flooded origin)"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
batchflow() (   # mode: finish | cutoff
  # shellcheck disable=SC2034  # read by the sourced worker
  WORKER_JOB=test
  . tools/puzzle_worker.sh
  runs=$(mktemp -d); trap 'rm -rf "$runs"' EXIT
  sid="$runs/pw-a.sid"
  echo "sid-9" >"$sid"; printf 'pw-a\npw-b\npw-c\npw-d\n' >"$runs/pw-a.bag"
  : >"$runs/log"
  worker_clean() { :; }
  _worker_finish() {   # a, c and d validate (queued, not committed); b fails; nochange: d changed nothing
    if [ "$MODE" = turnlimit ]; then   # a changed, b mid-edit (put back), c untouched, d withdrew
      case "$1" in pw-b) WORKER_RETURNED=1; return 1 ;; pw-c) return 0 ;; pw-d) return 1 ;; esac
    fi
    case "$1" in pw-b) return 1 ;; pw-c) [ "$MODE" = cutoff ] && return 3 ;; esac
    [ "$MODE:$1" = nochange:pw-d ] && return 0
    [ -n "$WORKER_BATCH_ON" ] && WORKER_BATCH_IDS+=("$1")
    return 0
  }
  worker_commit_batch() { echo "commit $1 ${WORKER_BATCH_IDS[*]}"; WORKER_BATCH_IDS=(); }
  MODE="$1"
  [ "$MODE" = turnlimit ] && WORKER_TURN_LIMIT=1
  worker_mark_alone() {   # alone: the bag answered neither pw-b nor pw-d
    [ "$MODE" != turnlimit ] || echo "asked $*" >&2
    [ "$MODE" = alone ] || return 0
    for m in "$@"; do case "$m" in pw-b|pw-d) echo "$m" ;; esac; done | paste -sd' ' -
  }
  worker_finish_bag pw-a Annotate "$sid" "$runs/log" 2>"$runs/err"; echo "rc=$?"
  echo "again=$WORKER_BAG_AGAIN"
  echo "asked=$(grep '^asked' "$runs/err")"
  echo "left=$(cat "$runs/pw-a.bag" 2>/dev/null | tr '\n' ' ')"
  echo "requeue=$WORKER_BAG_REQUEUE"
)
out=$(batchflow finish)
check "the puzzles that validated are committed once, together; the failed one is left out" \
  "$(grep -c '^commit' <<<"$out") $(grep '^commit' <<<"$out")" "1 commit Annotate pw-a pw-c pw-d"
check "and all leave the bag" "$(got left)" ""
check "every member is counted in the bag's closing line" \
  "$(grep '^  \[pw-a\] bag of' <<<"$out")" "  [pw-a] bag of 4: 3 changed, 0 produced no change, 1 not shipped, 0 to solve again"
out=$(batchflow alone)
check "a member whose light sent back the bag did not answer is committed with its mark, a failed one too" \
  "$(grep '^commit' <<<"$out")" "commit Annotate pw-a pw-b pw-c pw-d"
check "and both go to a solve of their own next" "$(got again)" "pw-b pw-d"
out=$(batchflow nochange)
check "a member that changed nothing is counted, not silently dropped" \
  "$(grep '^commit' <<<"$out")|$(grep '^  \[pw-a\] bag of' <<<"$out")" \
  "commit Annotate pw-a pw-c|  [pw-a] bag of 4: 2 changed, 1 produced no change, 1 not shipped, 0 to solve again"
out=$(batchflow turnlimit)
check "a bag that hit its turn limit ships what it finished and hands back the untouched and the mid-edit one" \
  "$(grep '^commit' <<<"$out")|$(got requeue)" "commit Annotate pw-a|pw-b pw-c"
check "none of its lights is called unanswered but those of a puzzle that failed" "$(got asked)" "asked pw-d"
check "and says so in one line, not one per puzzle" \
  "$(grep -c 'turn limit' <<<"$out")|$(grep '^  \[pw-a\] bag hit' <<<"$out")" \
  "1|  [pw-a] bag hit its turn limit after 2 of 4 puzzles; 2 untouched go back in the queue (1 changed, 0 kept ours, 2 not shipped)"
check "a bag's turn limit comes from its .turns file, 80 without one, 200 for a solve" \
  "$(echo 52 >"$stub/x.turns"; (. tools/puzzle_worker.sh; worker_max_turns annotate "$stub/x.sid"; worker_max_turns annotate "$stub/none.sid"; worker_max_turns solve "$stub/x.sid") | tr '\n' ' ')" "52 80 200 "
out=$(batchflow cutoff)
check "a cut-off bag commits what validated so far, keeping the cut-off puzzle bagged" \
  "$(grep '^commit' <<<"$out")|$(got rc)|$(got left)" "commit Annotate pw-a|3|pw-c pw-d "

echo "a sound bag is checked in one process; any other answer leaves each puzzle to its own check"
# shellcheck disable=SC2329,SC2034  # its stubs are called by the sourced worker, which reads its variables
bagcheck() (   # what validate|loss that fails for the bag, or none
  WORKER_JOB=test
  . tools/puzzle_worker.sh
  runs=$(mktemp -d); trap 'rm -rf "$runs"' EXIT
  printf 'pw-a\npw-b\npw-c\n' >"$runs/pw-a.bag"; echo sid-9 >"$runs/pw-a.sid"; : >"$runs/log"
  worker_withdrawn() { [ "$1" = pw-c ]; }
  python3() {
    echo "$(basename "$1") ${*:2}" >>"$runs/calls"
    case "$2:$1:$BAD" in pw-a:*validate*:validate|pw-a:*loss*:loss) return 1 ;; esac
  }
  BAD="$2"
  worker_check_bag "$1" "$runs/pw-a.sid" "$runs/log" >/dev/null
  echo "calls=$(tr '\n' ';' <"$runs/calls" 2>/dev/null)"
  echo "valid=$(printf '%s\n' "${!WORKER_BAG_VALID[@]}" | sort | xargs) whole=$(printf '%s\n' "${!WORKER_BAG_WHOLE[@]}" | sort | xargs)"
  # the next run landed by this shell, a puzzle on its own: the bag's yes is not its answer
  rm "$runs/pw-a.bag"
  _worker_finish() { echo "later=${#WORKER_BAG_VALID[@]}${#WORKER_BAG_WHOLE[@]}"; }
  worker_clean() { :; }
  worker_finish pw-a Annotate "$runs/pw-a.sid" "$runs/log"
)
out=$(bagcheck Annotate none)
check "one validator and one loss check for all, the withdrawn one left out" "$(got calls)" \
  "put_back_filed.py pw-a pw-b;validate_annotations.py pw-a pw-b;check_annotation_loss.py pw-a pw-b;"
check "each is then answered for" "$(got valid)" "pw-a pw-b whole=pw-a pw-b"
check "a later run of the same puzzle is asked again" "$(got later)" "00"
out=$(bagcheck Annotate validate)
check "one bad puzzle: none is answered for, each is validated by itself" "$(got valid)" " whole="
out=$(bagcheck Annotate loss)
check "one that lost a clue: each is asked for its own loss line" "$(got valid)" "pw-a pw-b whole="
out=$(bagcheck "Backfill features for" none)
check "a features bag, written to before its check, is asked nothing here" "$(got calls)$(got valid)" " whole="
check "_worker_finish skips its check only for a puzzle the bag's answered for" \
  "$(grep -c '\[ -n "\${WORKER_BAG_VALID\[\$id\]:-}" \] || worker_check validate tools/validate_annotations.py "\$id"' tools/puzzle_worker.sh)" "1"

echo "landings side by side commit one at a time"
# shellcheck disable=SC2329,SC2030,SC2031  # its functions are called through worker_in_turn
in_turn() (
  repo=$(mktemp -d); trap 'rm -rf "$repo"' EXIT
  . "$PWD/tools/puzzle_worker.sh"
  cd "$repo" && git init -q . || exit 1
  one() { echo "in $1" >>log; sleep 0.3; echo "out $1" >>log; return "$1"; }
  for i in 1 2 3; do ( worker_in_turn one "$i"; echo "$?" >>rcs ) & done
  wait
  awk '$1 == "in" { n++; if (n > 1) bad = 1 } $1 == "out" { n-- } END { print bad ? "together" : "in turn" }' log
  sort rcs | xargs
  # one whose holder is killed is free again
  ( worker_in_turn eval 'exec sleep 30' ) & held=$!
  sleep 0.3; kill -9 "$held"; wait "$held" 2>/dev/null
  worker_in_turn echo free
)
check "in turn, each with its own status, and a killed one's turn passes on" "$(in_turn 2>/dev/null | xargs)" "in turn 1 2 3 free"

echo "those that wait for the turn at the same time go in one commit"
# shellcheck disable=SC2329,SC2030,SC2031  # its functions are called through worker_commit_soon
soon() (   # yes when the shared commit is refused
  repo=$(mktemp -d); trap 'rm -rf "$repo"' EXIT
  . "$PWD/tools/puzzle_worker.sh"
  cd "$repo" && git init -q . || exit 1
  refused="$1"
  alert() { echo "alert" >>log; }
  worker_commit_batch() { local i; [ -z "$refused" ] || { alert no; return 1; }
    for i in "${WORKER_BATCH_IDS[@]}"; do echo "$i ${WORKER_BATCH_POST[$i]}"; done | LC_ALL=C sort | tr '\n' ',' | sed "s/^/batch $1: /; s/,$/;/" >>log; }
  worker_commit_one() { echo "one $1 $2 ($3 $4 $5);" >>log.one; [ "$1" != bad ]; }
  turn() { : >held; until [ -e go ]; do sleep 0.05; done; }
  worker_in_turn turn & until [ -e held ]; do sleep 0.05; done
  w=.git/ct-commit-waiting; mkdir "$w"; printf '99999999\nAnnotate\n||\n' >"$w/dead.wait"
  ( worker_commit_soon a Annotate "" "" ""; echo "a $?" >>rcs ) >/dev/null &
  ( worker_commit_soon b Annotate p parked "its reason"; echo "b $?" >>rcs ) >/dev/null &
  ( worker_commit_soon bad Annotate "" "" ""; echo "bad $?" >>rcs ) >/dev/null &
  ( worker_commit_soon other "Backfill x for" "" "" ""; echo "other $?" >>rcs ) >/dev/null &
  until [ "$(ls "$w" | grep -c wait)" = 5 ]; do sleep 0.05; done
  : >go; wait
  { cat log 2>/dev/null; LC_ALL=C sort log.one; LC_ALL=C sort rcs; ls "$w"; } | xargs
)
check "one commit for all of a kind, each with its own note, none for one whose landing is gone" "$(soon "" 2>/dev/null)" \
  "batch Annotate: a ||,b p|parked|its reason,bad ||;one other Backfill x for ( ); a 0 b 0 bad 0 other 0"
check "refused, each has its own commit and its own outcome, and nobody is alerted" "$(soon yes 2>/dev/null)" \
  "one a Annotate ( ); one b Annotate (p parked its reason); one bad Annotate ( ); one other Backfill x for ( ); a 0 b 0 bad 1 other 0"

echo "a landing that was killed is landed again without what it had committed"
# shellcheck disable=SC2329,SC2030,SC2031  # its stubs are called by the sourced worker
land_rest() (   # the puzzles committed before the kill...
  repo=$(mktemp -d); trap 'rm -rf "$repo"' EXIT
  . "$PWD/tools/puzzle_worker.sh"
  cd "$repo" && mkdir p tools && git init -q . && git config user.email t@t && git config user.name t || exit 1
  puzzle_spec() { echo "p/$1.json"; }
  worker_settle_clean() { [ $# -eq 0 ] || echo "settled=$*"; }
  for p in pw-a pw-b pw-c; do echo old >"p/$p.json"; done
  git add p && git commit -qm base; base=$(git rev-parse HEAD)
  printf 'pw-a\npw-b\npw-c\n' >pw-a.bag; echo sid-9 >pw-a.sid
  for p in pw-a pw-b pw-c; do echo new >"p/$p.json"; done
  for p in "$@"; do git add "p/$p.json"; done
  [ $# -eq 0 ] || git commit -qm "Annotate $# puzzles"
  worker_land_rest pw-a pw-a.sid "${BASE-$base}" | grep '^settled'; echo "rc=${PIPESTATUS[0]}"
  echo "left=$(xargs <pw-a.bag 2>/dev/null)"
  echo "sid=$([ -e pw-a.sid ] && echo kept || echo gone)"
)
out=$(land_rest pw-a pw-c)
check "the committed ones are settled and leave the bag, the rest are landed" \
  "$(got settled)|$(got rc)|$(got left)|$(got sid)" "pw-a pw-c|0|pw-b|kept"
out=$(land_rest)
check "none committed: all of it is landed again" "$(got settled)|$(got rc)|$(got left)" "|0|pw-a pw-b pw-c"
out=$(land_rest pw-a pw-b pw-c)
check "all committed: nothing is left to land, and its records go" "$(got settled)|$(got rc)|$(got sid)" "pw-a pw-b pw-c|1|gone"
out=$(BASE="" land_rest pw-a)
check "with no commit to compare with, nothing is taken for committed" "$(got settled)|$(got left)" "|pw-a pw-b pw-c"

echo "the burn bags in the Annotate pool and the shape-rule backfills, and a bag's ids stay held"
check "pool_bag asks pool_bags first" \
  "$(awk '/^pool_bag\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c '^  pool_bags || return 0$')" "1"
BAG_FIELDS=$(sed -n 's/^BAG_FIELDS=\(.*\)$/\1/p' tools/prereset_backfill.sh | tr -d '"')  # bag_field reads it
declare -A SHAPE_RULE_OF=()  # pool_what reads it; the script declares it at top level
bagfns=$(awk '/^(pool_bags|pool_what|bag_rule|bag_field|bag_prompt)\(\) \{/,/^\}/' tools/prereset_backfill.sh
  awk '/^worker_bag_task\(\) \{/,/^\}/' tools/puzzle_worker.sh)
# shellcheck disable=SC2034  # read by the eval'd functions
bags_for() ( eval "$bagfns"; DRY_RUN="${2:-0}" WAVE_WHAT="$1"; pool_bags && echo yes || echo no )
check "which pools bag: Annotate, a shape rule, a bag field, the blog re-check; not wordplay.unchecked or a dry run" \
  "$(bags_for Annotate) $(bags_for 'Backfill wordplay.anagramCharade for') $(bags_for 'Backfill explanation.surface for') $(bags_for 'Backfill wordplay.unchecked for') $(bags_for 'Re-check against its blog:') $(bags_for Annotate 1)" \
  "yes yes yes no yes no"
# shellcheck disable=SC2034  # read by the eval'd functions
rule_for() ( eval "$bagfns"; WAVE_WHAT="$1"; bag_rule )
check "a bag names its rule" "$(rule_for Annotate) $(rule_for 'Backfill wordplay.anaStandIn for')" "annotate wordplay.anaStandIn"
bagp=$(mktemp); printf 'pw-a\npw-b\n' >"$bagp"
# shellcheck disable=SC2034  # read by the eval'd functions
prompt_for() ( eval "$bagfns"; WAVE_WHAT="$1"; bag_prompt "$bagp" )
p=$(prompt_for 'Backfill wordplay.anaStandIn for')
check "a backfill bag's prompt carries its rule and the additive limit, then the bag task for its ids" \
  "$(grep -c 'this pool drains `wordplay.anaStandIn`' <<<"$p") $(grep -c 'change nothing else in any puzzle' <<<"$p") $(grep -c 'in this one session: pw-a pw-b\.' <<<"$p") $(grep -c '_ann_bag_pw-a.json' <<<"$p")" "1 1 1 1"
check "an Annotate bag's prompt is the bag task alone" \
  "$(prompt_for Annotate | grep -c 'shape rule') $(prompt_for Annotate | cut -c1-24)" "0 Annotate these crossword"
rm -f "$bagp"
check "pool_launch bags before it starts the run" \
  "$(awk '/^pool_launch\(\) \{/,/^\}/' tools/prereset_backfill.sh | awk '/pool_bag "\$id"/{b=NR} /run_claude /{r=NR} END{print (b && r && b < r)}')" "1"
check "a re-plan, a pool refill and the shape sweep hold the ids in running bags, so none queues them again" \
  "$(grep -c 'cat "\$RUNS"/\*\.bag' tools/prereset_backfill.sh)" "3"
check "the re-plan, the reader of changed puzzles and what it found to join all ask pool_has, which reads the bags" "1 3" \
  "$(awk '/^pool_has\(\) \{/,/^\}/' tools/prereset_backfill.sh | grep -c 'cat "\$RUNS"/\*\.bag') $(grep -cE 'pool_has (>|\|)' tools/prereset_backfill.sh)"

echo "a run that changed nothing marks its queue rows tried (12-03: ~15% of annotate runs, rows never counted)"
# shellcheck disable=SC2329  # its stubs are called by the sourced worker
nochange() (   # what
  WORKER_VERDICT_LOG="$stub/verdicts"
  # shellcheck disable=SC2034  # read by the sourced worker
  WORKER_JOB=test
  . tools/puzzle_worker.sh
  ev=$(mktemp); trap 'rm -f "$ev"' EXIT
  worker_withdrawn() { return 1; }
  alert() { echo "alert $*" >>"$ev"; }
  puzzle_spec() { echo "puzzles/x/$1.json"; }
  worker_salvage() { echo "salvage $1" >>"$ev"; }
  git() { :; }   # status --porcelain prints nothing: the file is as committed
  python3() {
    echo "python3 $*" >>"$ev"
    [ "$1 $2" = "tools/downloads.py --away" ] && return "${AWAY:-1}"   # 0: the media share is away
    [ "$1 $2" = "tools/shape_queue.py --unshipped" ] && echo 2
    [ "$1 $2" = "tools/annotate_check.py --unhinted" ] && echo "${UNHINTED:-1}"
    return 0
  }
  WORKER_BATCH_ON=1
  _worker_finish pw-n "$1" "" "${LOG:-/dev/null}" >/dev/null
  echo "rc=$? returned=${WORKER_RETURNED:-}"
  echo "alerts=$(grep -c '^alert' "$ev")"
  echo "marked=$(grep -c '^python3 tools/shape_queue.py --mark-tried pw-n$' "$ev")"
  echo "salvaged=$(grep -c '^salvage pw-n$' "$ev")"
  echo "recorded=$(grep -c '^python3 tools/failed_inputs.py record annotate pw-n --judged --reason the run exited cleanly but wrote no annotation$' "$ev")"
  echo "post=${WORKER_BATCH_POST[pw-n]:-none}"
)
out=$(nochange Annotate)
check "an Annotate run that kept every old hint marks its rows tried, so they count toward MAX_TRIES" "$(got marked)" "1"
check "and its rows-only commit records the failure rather than clearing it" \
  "$(got post)" "||the run exited cleanly but wrote no annotation"
out=$(UNHINTED=0 nochange Annotate)
check "a redo that kept the old hints of a fully hinted puzzle is not recorded as having written nothing" \
  "$(got recorded)|$(got post)" "0|||annotate_check.py: the redo kept every old hint, the puzzle has no unhinted clue: no refusal was logged, each clue was given null or the hint it had"
check "it still marks its rows tried, and the ann file it wrote is salvaged before the clean-up" "$(got marked)|$(got salvaged)" "1|1"
out=$(nochange Annotate)
check "a puzzle with an unhinted clue is still recorded as a run that wrote nothing, its ann file salvaged" "$(got recorded)|$(got salvaged)" "1|1"
out=$(nochange "Backfill wordplay.anaStandIn for")
check "a backfill run marks its rows as before, and with no rows to ship it queues no commit" "$(got marked)|$(got post)" "1|none"

out=$(AWAY=0 nochange Annotate)
check "a run that changed nothing while the media share is away is deferred: no record, no alert, nothing marked tried" \
  "$(got rc)|$(got alerts)|$(got recorded)|$(got marked)|$(got post)" "1 returned=1|0|0|0|none"
check "and its ann file is salvaged, the puzzle left due" "$(got salvaged)" "1"
out=$(nochange Annotate)
check "with the share serving, the same run is a no-change as before" "$(got rc)" "0 returned="
echo "deferred: permission denied on the media disk (/m/a.pdf) -- STOP NOW: x" >"$stub/denied.log"
out=$(LOG="$stub/denied.log" nochange Annotate)
check "a run that changed nothing after the media disk refused it a file is deferred, nothing recorded or tried" \
  "$(got rc)|$(got recorded)|$(got marked)|$(got post)" "1 returned=1|0|0|none"
decided "$stub/verdicts" "ship-rows ship-rows ship-rows no-change put-back ship-rows put-back"

[ "$fails" = 0 ] && echo "puzzle worker: all checks passed" || echo "puzzle worker: $fails FAILED"
exit $((fails > 0))
