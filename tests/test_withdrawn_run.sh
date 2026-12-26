#!/bin/bash
# Does a run that takes back its own work ship none of it? genius-268 (10-13)
# rejected its own run and asked for a `git checkout` its permissions refused;
# the second validation passed the file it had meant to revert, and its 29
# hints and guessed fills were committed as "Annotate genius-268". A run now
# withdraws with `annotate_check.py <ID> --withdraw`, and the harness
# (worker_withdrawn / worker_withdraw in tools/puzzle_worker.sh) puts the
# puzzle back itself.
#
#     bash tests/test_withdrawn_run.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
. tests/_check.sh
check() { got_want_indented "$@"; }

. tools/puzzle_worker.sh
CLAUDE_HEADLESS=()
WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
id=zz-withdraw-test
d=$(mktemp -d)
trap 'rm -rf "$d"; rm -f "tools/_withdrawn_$id.txt" "tools/_ann_$id.json"' EXIT
calls="$d/calls"
WORKER_VERDICT_LOG="$d/verdicts"
alert() { echo "ALERT $*" >>"$calls"; }
# Every step that would touch the tree or the index is recorded instead.
discard_puzzle() { echo "DISCARD $1" >>"$calls"; }
stage_puzzle() { echo "STAGE $1" >>"$calls"; }
worker_commit() { echo "COMMIT $1" >>"$calls"; }
worker_reopen() { echo "REOPEN $1" >>"$calls"; }
index_lock() { :; }
restore_puzzle() { echo "RESTORE $1" >>"$calls"; }
VALID=0 UNREAD=0 APPLY=0 READ=1 DEFER=0   # the exit of `clues_only.py unread` (0: held clues-only), of the applier, whether a reading was made, and whether the applier left definitions for it
python3() {
  echo "python3 $*" >>"$calls"
  case "$1" in
    tools/clues_only.py) [ "$2" = unread ] && return "$UNREAD" ;;
    tools/apply_solution.py)
      [ "$DEFER" = 1 ] && echo "left to the preamble's reading: 5-across, 6-across (no definition given; the preamble no one has read may supply it)"
      return "$APPLY" ;;
    tools/downloads.py) return 1 ;;   # --away: the share serves
    tools/read_preamble.py) [ "$READ" = 1 ] && echo "${*: -1}"; return 0 ;;
    tools/validate_annotations.py) [ "$VALID" -ne 0 ] && echo "  ERROR 1-across: stub"; return "$VALID" ;;
    tools/puzzle_paths.py) echo "puzzles/x/2025/$2.json" ;;
  esac
  return 0
}
reset() { : >"$calls"; rm -f "tools/_withdrawn_$id.txt"; echo '{}' >"tools/_ann_$id.json"; }

echo "genius-268's own last words (no marker) are a withdrawal"
reset
cat >"$d/out" <<'EOF'
- The first check run copied those 29 annotations into `puzzles/genius/2025/genius-268.json`. The solve prompt says to annotate nothing in this case, so I tried `git checkout` to remove them, but it needed approval I couldn't get here. Running `git checkout -- puzzles/genius/2025/genius-268.json` and re-applying the fill would leave the fill only.

GUESS: 9A ASSAILER; LIKELY: 3D SHATTERED, 13A TEAR, 8D GRIMACE, 26A TERM; all others CONFIDENT
EOF
_worker_finish "$id" Annotate "$d/$id.sid" "$d/out" >"$d/said"
check "worker_finish discards it (1)" "$?" 1
check "nothing staged or committed, though it validates" "$(grep -c '^STAGE\|^COMMIT' "$calls")" 0
check "the puzzle is put back" "$(grep -c "^DISCARD $id" "$calls")" 1
check "its annotation file goes" "$([ -e "tools/_ann_$id.json" ] && echo kept || echo gone)" gone
check "recorded against its inputs" "$(grep -c "failed_inputs.py record annotate $id --judged" "$calls")" 1
check "the log says why" "$(grep -c 'withdrew its own work.*git revert' "$d/said")" 1

echo "the sanctioned route: annotate_check.py --withdraw leaves the marker"
reset
out=$(command python3 tools/annotate_check.py genius-268 --withdraw "9A, 13A and 26A beat me" 2>&1)
check "it exits 0 and says the file is put back" "$? $(grep -c 'put back as committed' <<<"$out")" "0 1"
check "the marker holds the reason" "$(cat tools/_withdrawn_genius-268.txt 2>/dev/null)" "9A, 13A and 26A beat me"
rm -f tools/_withdrawn_genius-268.txt
echo "a long reason is kept whole, not cut at 200 characters"
long=$(printf 'word%.0s ' $(seq 1 150))end
echo "$long" >"tools/_withdrawn_$id.txt"
check "worker_withdrawn keeps the whole marker line" "$(worker_withdrawn "$id" | grep -c 'word end *$')" 1
rm -f "tools/_withdrawn_$id.txt"
echo "a reason" >"tools/_withdrawn_$id.txt"
echo "all CONFIDENT" >"$d/out"
_worker_finish "$id" Annotate "$d/$id.sid" "$d/out" >"$d/said"
check "a marked run is discarded, not committed" "$? $(grep -c '^COMMIT' "$calls")" "1 0"
check "the marker is consumed" "$([ -e "tools/_withdrawn_$id.txt" ] && echo kept || echo gone)" gone

echo "a fix run that withdraws ships nothing either"
reset
VALID=1
worker_annotate() { echo "FIXRUN" >>"$calls"; echo "fix" >"tools/_withdrawn_$1.txt"; echo "LIKELY: 3D X" >"$2"; }
echo "all CONFIDENT" >"$d/out"
_worker_finish "$id" Annotate "$d/$id.sid" "$d/out" >"$d/said"
check "discarded after the fix run, never reopened or committed" \
  "$? $(grep -c '^FIXRUN' "$calls") $(grep -c '^COMMIT\|^REOPEN\|^STAGE' "$calls")" "1 1 0"
# shellcheck disable=SC2016  # the pattern matches the literal text
check "the fix prompt names the sanctioned route" \
  "$(grep -c 'annotate_check.py \$id --withdraw' tools/puzzle_worker.sh)" 1
VALID=0

echo "a withdrawn solve has neither its fill nor its hints applied"
reset
echo "why" >"tools/_withdrawn_$id.txt"
echo '{}' >"$d/fill"
worker_apply "$id" "$d/fill" "$d/out" "$d/verdict" "$d/$id.sid" >/dev/null
check "worker_apply returns 2 (no alert in the nightly)" "$?" 2
check "the applier never runs" "$(grep -c 'apply_solution.py' "$calls")" 0

echo "a withdrawn run keeps its fill beside the ledger (times-3300 lost 27 good answers)"
export CT_MAIN_CHECKOUT="$d/main"
mkdir -p "$d/main"
kept="$d/main/.failed_fills/$id.json"
reset
echo "why" >"tools/_withdrawn_$id.txt"
echo '{"1-across": {"answer": "LAWN"}}' >"$d/fill"
worker_apply "$id" "$d/fill" "$d/out" "$d/verdict" "$d/$id.sid" >/dev/null
check "worker_apply: the fill is kept" "$(cat "$kept" 2>/dev/null)" "$(cat "$d/fill")"
rm -rf "$d/main/.failed_fills"
reset
echo "why" >"tools/_withdrawn_$id.txt"
cp "$d/fill" "$d/$id.fill"
echo "all CONFIDENT" >"$d/out"
_worker_finish "$id" Annotate "$d/$id.sid" "$d/out" >/dev/null
check "worker_finish: the fill beside the sid file is kept" "$(cat "$kept" 2>/dev/null)" "$(cat "$d/fill")"
rm -rf "$d/main/.failed_fills"
reset
echo "why" >"tools/_withdrawn_$id.txt"
echo "note" >"$d/note"
worker_failed "$id" Annotate "$d/note" "$d/$id.sid"
check "worker_failed: the fill is kept" "$(cat "$kept" 2>/dev/null)" "$(cat "$d/fill")"
rm -f "$d/$id.fill"
rm -rf "$d/main/.failed_fills"
reset
echo "why" >"tools/_withdrawn_$id.txt"
worker_apply "$id" "$d/nofill" "$d/out" "$d/verdict" "$d/$id.sid" >/dev/null
check "no fill written: nothing to keep, no error" "$([ -e "$kept" ] && echo kept || echo none)" none
unset CT_MAIN_CHECKOUT

echo "a withdrawal naming a missing grant has the preamble read again (listener-1149, 12-23)"
grant_run() {   # reading-made
  reset
  echo "41 clues are homophones" >"tools/_withdrawn_$id.txt"
  echo '{"grants": ["homophone"], "clues": []}' >"tools/_withdrawn_$id.grant"
  READ=$1
  worker_withdraw "$id" "41 clues are homophones" >"$d/said"
  READ=1
}
grant_run 1
check "recorded first, then read, staged and committed" \
  "$(grep -o 'failed_inputs.py record\|read_preamble.py\|^STAGE\|^COMMIT' "$calls" | tr '\n' ' ')" \
  "failed_inputs.py record read_preamble.py STAGE COMMIT "
check "the reader gets the claim and the reason" \
  "$(grep -c -- "--missing tools/_withdrawn_$id.grant --why 41 clues are homophones $id\$" "$calls")" 1
check "not said as a withdrawal to triage" "$(grep -c 'withdrew its own work' "$d/said") $(grep -c 'queued again' "$d/said")" "0 1"
grant_run 0
check "no new grant: nothing committed, held as any withdrawal" \
  "$(grep -c '^COMMIT\|^STAGE' "$calls") $(grep -c 'withdrew its own work' "$d/said")" "0 1"
check "the claim is consumed" "$([ -e "tools/_withdrawn_$id.grant" ] && echo kept || echo gone)" gone
command python3 tools/annotate_check.py genius-268 --withdraw "puns" --grant homophone --clues 7-down,across >/dev/null 2>&1
check "the CLI keeps the claim beside the reason" \
  "$(cat tools/_withdrawn_genius-268.grant) / $(cat tools/_withdrawn_genius-268.txt)" \
  '{"grants": ["homophone"], "clues": ["7-down", "across"]} / puns'
rm -f tools/_withdrawn_genius-268.txt tools/_withdrawn_genius-268.grant
command python3 tools/annotate_check.py genius-268 --withdraw "puns" --grant pun >/dev/null 2>&1
check "an unknown grant is refused and nothing is withdrawn" \
  "$? $([ -e tools/_withdrawn_genius-268.txt ] && echo withdrawn || echo not)" "2 not"

echo "a clues-only solve withdrawn over its unread preamble keeps its fill (book-4025, 12-06)"
unread_run() {   # why
  reset
  echo "$1" >"tools/_withdrawn_$id.txt"
  echo '{"across": [{"answer": "LISBON"}]}' >"$d/fill"
  worker_apply "$id" "$d/fill" "$d/out" "$d/verdict" "$d/$id.sid" >/dev/null
}
unread_run "preambleGrants is unread: the preamble says 5 across has no definition"
check "worker_apply returns 5, nothing recorded" "$? $(grep -c 'failed_inputs.py record' "$calls")" "5 0"
check "the fill is applied, then the preamble read, then committed, in that order" \
  "$(grep -o 'apply_solution.py\|read_preamble.py\|^STAGE\|^COMMIT' "$calls" | tr '\n' ' ')" \
  "apply_solution.py read_preamble.py STAGE COMMIT "
check "the fill is the one applied" "$(grep -c "apply_solution.py $id --fill $d/fill " "$calls")" 1
check "the reading is of the id, by a run of its own" "$(grep -c "read_preamble.py .* $id\$" "$calls")" 1
check "the commit names the puzzle" "$(grep -c "^COMMIT File $id: its solve, and its preamble read" "$calls")" 1
check "the marker and annotation file go" \
  "$([ -e "tools/_withdrawn_$id.txt" ] || [ -e "tools/_ann_$id.json" ] && echo kept || echo gone)" gone
echo "not that case: another reason, a puzzle not held clues-only, a fill the applier refuses, no reading"
unread_run "9A, 13A and 26A beat me"
check "another reason is withdrawn as ever" "$? $(grep -c 'apply_solution.py' "$calls")" "2 0"
UNREAD=1
unread_run "preambleGrants is unread"
check "a puzzle not held clues-only is withdrawn as ever" \
  "$? $(grep -c 'apply_solution.py' "$calls") $(grep -c 'failed_inputs.py record annotate' "$calls")" "2 0 1"
UNREAD=0 APPLY=1
unread_run "preambleGrants is unread"
check "a fill the applier refuses is withdrawn" \
  "$? $(grep -c 'read_preamble.py' "$calls") $(grep -c 'failed_inputs.py record annotate' "$calls")" "2 0 1"
APPLY=0 READ=0
unread_run "preambleGrants is unread"
check "no reading: withdrawn, nothing committed" \
  "$? $(grep -c '^COMMIT' "$calls") $(grep -c 'failed_inputs.py record annotate' "$calls")" "2 0 1"
READ=1

echo "a clues-only fill that leaves a definition blank for an unread preamble is filed, then read (book-4025, 12-05)"
blank_run() {   # no withdrawn marker: the run finished, and the applier filed the fill with blanks left for the reading
  reset
  echo '{"across": [{"answer": "LISBON"}]}' >"$d/fill"
  worker_apply "$id" "$d/fill" "$d/out" "$d/verdict" "$d/$id.sid" >/dev/null
}
DEFER=1
blank_run
check "worker_apply returns 5, nothing recorded" "$? $(grep -c 'failed_inputs.py record' "$calls")" "5 0"
check "the fill is applied once, then the preamble read, then committed, in that order" \
  "$(grep -o 'apply_solution.py\|read_preamble.py\|^STAGE\|^COMMIT' "$calls" | tr '\n' ' ')" \
  "apply_solution.py read_preamble.py STAGE COMMIT "
check "the hints are not applied in this run" "$(grep -c 'annotate_check.py' "$calls")" 0
check "the commit names the puzzle" "$(grep -c "^COMMIT File $id: its solve, and its preamble read" "$calls")" 1
check "the annotation file goes" "$([ -e "tools/_ann_$id.json" ] && echo kept || echo gone)" gone
echo "not that case: an applier that left nothing blank, or a reading that could not be had"
DEFER=0
blank_run
check "a fill the applier filed whole goes on to its hints" \
  "$? $(grep -c 'read_preamble.py' "$calls") $(grep -c 'annotate_check.py' "$calls")" "0 0 1"
DEFER=1 READ=0
blank_run
check "no reading: withdrawn, nothing committed" \
  "$? $(grep -c '^COMMIT' "$calls") $(grep -c 'failed_inputs.py record annotate' "$calls")" "2 0 1"
DEFER=0 READ=1

echo "a stopped run that withdrew is not resumed into its edits"
reset
echo "why" >"tools/_withdrawn_$id.txt"
echo "note" >"$d/note"
worker_failed "$id" Annotate "$d/note" "$d/$id.sid"
check "discarded, no resume note" "$? $(grep -c "^DISCARD" "$calls") $([ -e "$d/note" ] && echo note || echo none)" "1 1 none"

echo "an ordinary run is not taken for a withdrawal"
rm -f "tools/_withdrawn_$id.txt"
echo "LIKELY: 3D RESET, 5A RESTORED, 7D CHECKOUT GIRL; all others CONFIDENT" >"$d/out"
worker_withdrawn "$id" "$d/out" >/dev/null
check "answers in a confidence line are not a git request" "$?" 1
worker_withdrawn "$id" >/dev/null
check "no marker, no output: not withdrawn" "$?" 1

echo "a fresh conversation clears a stale marker"
# shellcheck disable=SC2016  # the pattern matches the literal text
check "worker_annotate removes it before a new session" \
  "$(awk '/^worker_annotate\(\) \{/,/^\}/' tools/puzzle_worker.sh | grep -c 'rm -f "tools/_withdrawn_\$m.txt"')" 1

echo "the next solve starts from a withdrawn run's kept fill (genius-185, 12-21), and the cold hold lets it"
export CT_MAIN_CHECKOUT="$d/reuse"
mkdir -p "$d/reuse" "$d/bin" "$d/runs"
# A numbered id with a puzzle file in a scratch corpus: the mark is a digest of its clues.
rm -f "tools/_ann_$id.json"
id=zzwithdraw-1
mkdir -p "$d/puzzles/zzwithdraw/2025"
clue_file() {   # clue text
  printf '{"entries": [{"number": 1, "direction": "across", "clue": {"text": "%s"}}]}' "$1" \
    >"$d/puzzles/zzwithdraw/2025/$id.json"
}
clue_file "Grass"
scratch='import sys; sys.path.insert(0, "tools"); import pathlib, puzzle_paths; puzzle_paths.PUZZLE_DIR = pathlib.Path(sys.argv.pop(1))'
eval "$(declare -f python3 | sed '1s/python3/stub_python3/')"
python3() {
  [ "$1" = tools/kept_fill.py ] || { stub_python3 "$@"; return; }
  shift
  command python3 -c "$scratch"$'\n''import kept_fill; sys.exit(kept_fill.main(sys.argv[1:]))' "$d/puzzles" "$@"
}
reset
fill_text='{"1-across": {"answer": "LAWN"}}'
echo "$fill_text" >"$d/fill"
other=zz-unsolved-test
printf '%s\t9999-01-01\ttheir solutions are being looked for\n' "$id" "$other" >"$d/hold.tsv"
hold() {   # which of the two listed ones the hold keeps waiting, then whether the launch's last look holds the kept one
  CT_HOLD_FILE="$d/hold.tsv" command python3 -c "$scratch"$'\n''import prereset_plan as p
rows = [{"id": i, "hasSolutions": False} for i in sys.argv[1:]]
p.unsolved = lambda pid: True   # no file is filed under either id: both lack answers
print(" ".join(sorted(p.cold_hold(rows))), p.cold_held_id(sys.argv[1]))' "$d/puzzles" "$id" "$other" 2>/dev/null
}
check "before any withdrawal both are held" "$(hold)" "$other $id True"
worker_withdraw "$id" "the grid cannot be stored" "$d/fill" >/dev/null
check "the ledger reason names the kept copy" "$(grep -c "record annotate $id .*\.failed_fills/$id\.json" "$calls")" 1
check "the hold no longer keeps it" "$(hold)" "$other False"
cat >"$d/bin/claude" <<EOF
#!/bin/sh
printf '%s\n' "\$*" >"$d/argv"
cat "$d/runs/$id.fill" >"$d/seen" 2>/dev/null
EOF
chmod +x "$d/bin/claude"
solve_run() {   # a fresh solving conversation, by the real worker_annotate (the one above is a stub)
  rm -f "$d/argv" "$d/seen"
  (
    PATH="$d/bin:$PATH"
    . tools/puzzle_worker.sh
    . tools/claude_session.sh
    CLAUDE_HEADLESS=()
    claude_warm() { :; }
    session_id() { echo sid-1; }
    worker_annotate "$id" "$d/log" "$d/runs/$id.sid" "Annotate the cryptic crossword $id." "" "$d/runs/$id.fill"
  )
}
solve_run
check "the run finds the kept fill where it writes its own" "$(cat "$d/seen" 2>/dev/null)" "$fill_text"
check "and is told not to solve it again" "$(grep -c 'Do not solve it again' "$d/argv")" 1
clue_file "Meadow"
solve_run
check "a corrected clue starts the run afresh and keeps the fill file" \
  "$(grep -c 'Do not solve it again' "$d/argv") $([ -s "$d/seen" ] && echo seeded || echo blank) $(cat "$d/reuse/.failed_fills/$id.json")" \
  "0 blank $fill_text"
check "and the hold keeps it again" "$(hold)" "$other $id True"
clue_file "Grass"
rm -f "$d/reuse/.failed_fills/$id.reuse"
solve_run
check "a fill kept for audit alone (a refused one) is not reused" \
  "$(grep -c 'Do not solve it again' "$d/argv") $([ -s "$d/seen" ] && echo seeded || echo blank)" "0 blank"
unset CT_MAIN_CHECKOUT

echo "the shadow verdict on every run above"
shadow_agrees "$d/verdicts" "withdraw withdraw fix withdraw withdraw"

[ "$fails" = 0 ] && echo "withdrawn run: all checks passed" || echo "withdrawn run: $fails FAILED"
exit $((fails > 0))
