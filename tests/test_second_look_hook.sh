#!/bin/bash
# The second look's hook in _worker_finish (tools/puzzle_worker.sh), driven for
# real: a puzzle that validates has its definition lights looked at once
# (tools/second_look.py); a flagged light goes to worker_reopen and the puzzle
# is solved again (return 2); a failed call, or a failed reopen, ships the puzzle
# as it was; nothing flagged ships it untouched. The sweep stays off without its
# switch file.
#
#     bash tests/test_second_look_hook.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
fails=0
check() { if [ "$2" = "$3" ]; then echo "  ok: $1"; else
  echo "  FAIL: $1"$'\n'"    expected: $3"$'\n'"    got:      $2"; fails=$((fails + 1)); fi; }

. tools/puzzle_worker.sh
CLAUDE_HEADLESS=()
WORKER_MODEL=opus WORKER_EFFORT=medium WORKER_WRAP="" WORKER_JOB=test
id=zz-look-test
d=$(mktemp -d)
trap 'rm -rf "$d"; rm -f "tools/_ann_$id.json"' EXIT
calls="$d/calls"
alert() { echo "ALERT $*" >>"$calls"; }
# Every step that would touch the tree or the index is recorded instead.
discard_puzzle() { echo "DISCARD $1" >>"$calls"; }
index_lock() { :; }
index_unlock() { :; }
worker_commit() { echo "COMMIT $1" >>"$calls"; }
stage_puzzle() { echo "STAGE $1" >>"$calls"; }
worker_carry() { :; }
worker_settle() { :; }
eval "real_$(declare -f worker_reopen)"
REOPEN=0   # worker_reopen's exit
worker_reopen() { echo "REOPEN $*" >>"$calls"; echo "FALLBACK ${WORKER_REOPEN_FALLBACK:-}" >>"$calls"; return "$REOPEN"; }
git() { case "$*" in *"status --porcelain"*) echo " M puzzles/zz/2025/$id.json" ;; esac; return 0; }
echo '{"a": 1}' >"$d/ship.json"
FLAGGED="" LOOK=0   # what second_look.py prints after "flagged: ", and its exit
python3() {
  echo "python3 $*" >>"$calls"
  case "$1" in
    tools/second_look.py) [ "$LOOK" -ne 0 ] && return "$LOOK"; echo "flagged: $FLAGGED"; return 0 ;;
    tools/puzzle_paths.py) echo "$d/ship.json" ;;
    tools/own_rows.py) return 0 ;;
    tools/check_annotation_loss.py) echo "ok" ;;
  esac
  return 0
}
reset() { : >"$calls"; echo '{"a": 1}' >"$d/ship.json"; WORKER_BATCH_IDS=(); WORKER_BATCH_ON=1; REOPEN=0; LOOK=0; FLAGGED=""; }
out="$d/out"; echo "all CONFIDENT" >"$out"

echo "a flagged light is reopened and the puzzle is solved again"
reset
FLAGGED="12-across 16-across"
_worker_finish "$id" Annotate "$d/$id.sid" "$out" >"$d/said"
check "worker_finish returns 2" "$?" 2
check "the flagged lights, and only they, are reopened" "$(grep -c "^REOPEN $id .* 12-across 16-across$" "$calls")" 1
check "the puzzle was put back before the reopen" "$(grep -c "^DISCARD $id" "$calls")" 1
check "it is not queued for commit as finished" "${#WORKER_BATCH_IDS[@]}" 0
check "no alert, nothing failed" "$(grep -c '^ALERT' "$calls")" 0

echo "the looked-at puzzle is looked at after validation, once"
check "second_look ran once" "$(grep -c '^python3 tools/second_look.py' "$calls")" 1
check "after the validator" \
  "$(grep -n '^python3 tools/validate_annotations.py\|^python3 tools/second_look.py' "$calls" | cut -d: -f2 | cut -d' ' -f2 | tr '\n' ' ')" \
  "tools/validate_annotations.py tools/second_look.py "

echo "the calls made ahead of the landing are named to the look"
check "none named, none passed" "$(grep '^python3 tools/second_look.py' "$calls")" "python3 tools/second_look.py $id"
reset
WORKER_ASKED="$d/asked"
_worker_finish "$id" Annotate "$d/$id.sid" "$out" >"$d/said"
check "the look is given the file" "$(grep '^python3 tools/second_look.py' "$calls")" "python3 tools/second_look.py $id --asked $d/asked"
unset WORKER_ASKED

echo "the reopening puts back the rows the kept hints rest on"
reset
mkdir -p "$d/ran.rows/tools/data/source_clue_wrong"
for f in source_clue_wrong/zz.json setter_error.json blog_disagree.json; do echo '{}' >"$d/ran.rows/tools/data/$f"; done
( puzzle_specs() { eval "$2=(x)"; }; WORKER_REOPEN_WHY="the look doubts it" real_worker_reopen "$id" "$d/ran" 12-across >"$d/said" )
check "the log says which light went back and why" 1 "$(grep -c "\[$id\] its solve is committed but for 12-across, sent back once: the look doubts it" "$d/said")"
check "the clues it corrected and the slips it filed" \
  "$(cd "$d/ran.rows/kept/tools/data" && find . -type f | sort | tr '\n' ' ')" "./setter_error.json ./source_clue_wrong/zz.json "
check "before the file is judged" \
  "$(grep 'own_rows.py graft\|reopen_answers.py' "$calls" | cut -d' ' -f2 | tr '\n' ' ')" "tools/own_rows.py tools/reopen_answers.py "
check "and the misread scan is asked for before the commit" \
  "$(grep 'annotate_check.py --reread\|^STAGE\|^COMMIT' "$calls" | cut -d' ' -f1-3 | tr '\n' '|')" \
  "python3 tools/annotate_check.py --reread|STAGE $id|COMMIT Reopen $id|"
rm -rf "$d/ran.rows"

echo "a failed call ships the puzzle"
reset
LOOK=1
_worker_finish "$id" Annotate "$d/$id.sid" "$out" >"$d/said"
check "worker_finish returns 0" "$?" 0
check "queued to commit, nothing reopened or discarded" \
  "${#WORKER_BATCH_IDS[@]} $(grep -c '^REOPEN\|^DISCARD' "$calls")" "1 0"
check "no alert" "$(grep -c '^ALERT' "$calls")" 0

echo "nothing flagged ships it untouched"
reset
_worker_finish "$id" Annotate "$d/$id.sid" "$out" >"$d/said"
check "returns 0, queued, nothing reopened" "$? ${#WORKER_BATCH_IDS[@]} $(grep -c '^REOPEN\|^DISCARD' "$calls")" "0 1 0"

echo "a reopen that fails ships the puzzle as the run left it"
reset
FLAGGED="12-across"
echo '{"run": "left this"}' >"$d/ship.json"
REOPEN=1
worker_reopen() { echo "REOPEN $*" >>"$calls"; echo "FALLBACK ${WORKER_REOPEN_FALLBACK:-}" >>"$calls"; echo '{"changed": "by discard"}' >"$d/ship.json"; return "$REOPEN"; }
_worker_finish "$id" Annotate "$d/$id.sid" "$out" >"$d/said"
check "worker_finish returns 0, queued" "$? ${#WORKER_BATCH_IDS[@]}" "0 1"
check "the run's file is put back" "$(cat "$d/ship.json")" '{"run": "left this"}'
check "the alert says it ships, not that it is parked" "$(grep -c '^FALLBACK it ships as it was' "$calls")" 1

echo "the sweep is off without its switch file"
reset
export CT_WORKTREE_ROOT="$d/none"
python3() { echo "python3 $*" >>"$calls"; case "$2" in --switch) echo "$d/none/second-look.sweep" ;; --second-look) echo "a b" ;; esac; return 0; }
worker_second_look_sweep >"$d/said"
check "it looks at nothing" "$(grep -c 'second_look.py [a-z]\|--second-look' "$calls")" 0
mkdir -p "$d/none"; : >"$d/none/second-look.sweep"
worker_second_look_sweep >"$d/said"
check "with the switch it asks the planner for bags and looks at a bag in one call, swept" \
  "$(grep -c '^python3 tools/prereset_plan.py --second-look [0-9]* --bags' "$calls") $(grep -c '^python3 tools/second_look.py a b --sweep$' "$calls")" "1 1"
check "a changed puzzle is committed on its own and nothing is reopened" \
  "$(grep -c '^COMMIT Second look' "$calls") $(grep -c '^REOPEN' "$calls")" "2 0"

echo "a published puzzle's flagged lights are solved again, its answers left in place"
worker_runs() { echo "$d"; }
BEGIN="12-across" ANNOTATE=0 APPLY=0 MERGE=0
python3() {
  echo "python3 $*" >>"$calls"
  case "$2" in
    begin) echo "$BEGIN" ;;
    merge) [ "$MERGE" -ne 0 ] && return 1; echo "changed: 12-across:AAA->BBB"; return 0 ;;
    keep) echo "changed: "; return 0 ;;
  esac
  return 0
}
worker_annotate() { echo "ANNOTATE $1 fill=${6:-}" >>"$calls"; return "$ANNOTATE"; }
worker_apply() { echo "APPLY $1" >>"$calls"; return "$APPLY"; }
reset; BEGIN="12-across" ANNOTATE=0 APPLY=0 MERGE=0
worker_resolve_flagged "$id" >"$d/said"
check "begin, the burn's solve run, apply, then merge" \
  "$(grep -c '^python3 tools/resolve_flagged.py begin' "$calls") $(grep -c '^ANNOTATE .* fill=.*fill$' "$calls") $(grep -c '^APPLY' "$calls") $(grep -c '^python3 tools/resolve_flagged.py merge' "$calls")" "1 1 1 1"
check "the merged file is committed, then the tree is put back to it" \
  "$(grep -c '^COMMIT Second look: solved' "$calls") $(grep -c "^DISCARD $id" "$calls")" "1 1"
m=$(grep -n '^python3 tools/resolve_flagged.py merge' "$calls" | cut -d: -f1); c=$(grep -n '^COMMIT' "$calls" | cut -d: -f1)
check "the blank is never committed: the commit comes after the merge" "$([ -n "$m" ] && [ -n "$c" ] && [ "$m" -lt "$c" ] && echo yes)" yes
reset; BEGIN="12-across" ANNOTATE=0 APPLY=0 MERGE=0; APPLY=1
worker_resolve_flagged "$id" >"$d/said"
check "a refused fill settles the lights kept and commits that, not a blank" \
  "$(grep -c '^python3 tools/resolve_flagged.py keep' "$calls") $(grep -c '^python3 tools/resolve_flagged.py merge' "$calls") $(grep -c '^COMMIT' "$calls")" "1 0 1"
reset; BEGIN="12-across" ANNOTATE=0 APPLY=0 MERGE=0; APPLY=4
worker_resolve_flagged "$id" >"$d/said"
check "the media disk away leaves them pending: nothing settled or committed" \
  "$(grep -c 'resolve_flagged.py \(keep\|merge\)' "$calls") $(grep -c '^COMMIT' "$calls") $(grep -c "^DISCARD $id" "$calls")" "0 0 1"
reset; BEGIN="12-across" ANNOTATE=0 APPLY=0 MERGE=0; ANNOTATE=1
worker_resolve_flagged "$id" >"$d/said"
check "a run cut off ships nothing, the puzzle is put back" \
  "$(grep -c '^APPLY' "$calls") $(grep -c '^COMMIT' "$calls") $(grep -c "^DISCARD $id" "$calls")" "0 0 1"
reset; BEGIN="12-across" ANNOTATE=0 APPLY=0 MERGE=0; MERGE=1
worker_resolve_flagged "$id" >"$d/said"
check "a merge that fails commits nothing" "$(grep -c '^COMMIT' "$calls")" 0
reset; BEGIN="" ANNOTATE=0 APPLY=0 MERGE=0
worker_resolve_flagged "$id" >"$d/said"
check "no pending light: no run is bought" "$(grep -c '^ANNOTATE' "$calls")" 0

echo "the burn calls the sweep last, and does not define it"
check "prereset_backfill.sh calls worker_second_look_sweep once" "$(grep -c '^worker_second_look_sweep' tools/prereset_backfill.sh)" 1
check "after the dry-run exit" \
  "$(awk '/dry run — nothing spent/{d=1} /^worker_second_look_sweep/{print d}' tools/prereset_backfill.sh)" 1

echo
[ "$fails" -eq 0 ] && echo ok || { echo "$fails FAILED"; exit 1; }
