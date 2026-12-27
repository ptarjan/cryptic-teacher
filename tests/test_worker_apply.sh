#!/bin/bash
# worker_apply (tools/puzzle_worker.sh) run down each of its ways out, a finished solve's fill and hints put on the
# committed puzzle: its status, what it put back, sent back, kept, recorded and alerted, in order, and what is left on
# disk for the next run. The steps themselves (the applier, the reading, the resume notes) are stubs here;
# tests/test_puzzle_worker.sh and tests/test_withdrawn_run.sh run them.
#
#     bash tests/test_worker_apply.sh
# shellcheck disable=SC2329  # the stubs are called by the sourced worker
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
. tests/_check.sh
check() { got_want_indented "$@"; }
. "${WORKER_SH:-tools/puzzle_worker.sh}"
d=$(mktemp -d)
id=zz-apply-$$
trap 'rm -rf "$d"; rm -f tools/_*_"$id".json' EXIT
export CT_MAIN_CHECKOUT="$d/main"
mkdir -p "$d/main/.failed_fills"
# shellcheck disable=SC2034  # read by the sourced worker
WORKER_JOB=test WORKER_MODEL=opus WORKER_EFFORT=medium
steps="$d/steps"

note() { printf '%s\n' "$*" | sed "s/ $id//g; s#$d#D#g; s/ *$//" >>"$steps"; }
alert() { note "ALERT $(head -n 1 <<<"$*" | sed 's/,.*//')" "$(sed -n '3,$p' <<<"$*" | grep -v '```' | paste -sd'|')"; }
restore_puzzle() { note RESTORE; }
discard_puzzle() { note DISCARD; }
worker_withdrawn() { [ -n "$WITHDRAWN" ] && echo "$WITHDRAWN"; }
worker_withdraw() { note "WITHDRAW $2"; }
worker_file_unread() { note "FILE-UNREAD $3"; [ -n "$UNREAD_OK" ]; }
worker_read_filed() { note "READ-FILED $3"; [ -n "$READ_OK" ]; }
worker_mendable() { note MENDABLE; [ -n "$MEND_OK" ]; }
worker_mend_hints() { note MEND-HINTS; [ -n "$MEND_OK" ]; }
worker_keep_fill() { note KEEP-FILL; }
worker_mark_fill() { note MARK-FILL; }
python3() {
  case "$1 ${2:-}" in
    "tools/apply_solution.py "*) note "APPLY ${*:3}"; [ -z "$APPLY" ] || printf '%s\n' "$APPLY"; return "$APPLY_RC" ;;
    "tools/annotate_check.py "*) note "HINTS ${*:3}"; [ -z "$HINTS" ] || printf '%s\n' "$HINTS"; return "$HINTS_RC" ;;
    "tools/solve_misses.py keep-log") note KEEP-LOG ;;
    "tools/solve_feedback.py why-no-fill") echo "$CAUSE" ;;
    "tools/failed_inputs.py record") note "RECORD ${*:3}"; return "$RECORD_RC" ;;
  esac
}
# The defaults are a fill the applier takes, whose hints land.
# shellcheck disable=SC2034  # read by the stubs above
apply() {   # NAME=value... -> its status, its steps, what the verdict file ends with and what is left on disk
  (
    FILL=1 WITHDRAWN="" UNREAD_OK="" READ_OK="" MEND_OK="" APPLY="wrote 2 solutions" APPLY_RC=0 HINTS="" HINTS_RC=0 CAUSE="" RECORD_RC=0
    [ $# -eq 0 ] || local -- "$@"
    : >"$steps"
    rm -f "$d/$id".*
    [ -z "$FILL" ] || echo '{"1-across": "X"}' >"$d/$id.fill"
    echo sid-1 >"$d/$id.sid"; echo "GUESS: none" >"$d/log"; : >"$d/verdict"
    : >"tools/_ann_$id.json"; : >"tools/_puzzle_$id.json"; : >"$d/main/.failed_fills/$id.reuse"
    worker_apply "$id" "$d/$id.fill" "$d/log" "$d/verdict" "$d/$id.sid" "$d/note" >"$d/said" 2>&1
    echo "$?"
  )
  cat "$steps"
  echo "verdict: $(tail -n 1 "$d/verdict")"
  echo "left:$([ -e "tools/_ann_$id.json" ] && echo " ann")$([ -e "tools/_puzzle_$id.json" ] && echo " view")$(
    [ -e "$d/main/.failed_fills/$id.reuse" ] && echo " reuse")$([ -e "$d/$id.deferred" ] && echo " deferred")"
}
did() { paste -sd';' | sed 's/;/; /g'; }

names=() wants=() args=()
way() {   # name what-it-did NAME=value...
  names+=("$1"); wants+=("$2")
  shift 2
  if [ $# -eq 0 ]; then args+=(""); else args+=("$(printf '%q ' "$@")"); fi
}
APPLIED="RESTORE; APPLY --fill D/zz.fill --model opus --effort medium --no-reindex"
UNREAD=$'wrote 2 solutions\nleft to the preamble\'s reading: 5-across'
BLANK=$'  ERROR: 14A: no annotation.\nannotate_check: STOPPED'
REFUSAL=$'apply_annotations: x.json: refused to write\n  6-down quotes Deadly\n\nannotate_check: STOPPED'
CROSS=$'REJECTED — 2 problem(s), nothing written:\n  1-across: crossing disagrees\n  2-down: no answer given'
NOGRID=$'REJECTED — 1 problem(s), nothing written:\n  no single grid holds these answers'
way "its hints land" \
  "0; $APPLIED; KEEP-LOG; HINTS; verdict: wrote 2 solutions; left: ann view"
way "hints that landed with errors are the finish's to judge" \
  "0; $APPLIED; KEEP-LOG; HINTS; verdict:   ERROR: 5D: x; left: ann view" HINTS="  ERROR: 5D: x" HINTS_RC=1
way "it withdrew" \
  "2; FILE-UNREAD beaten; WITHDRAW beaten; verdict: withdrawn by the run — beaten; left: ann view reuse" WITHDRAWN=beaten
way "it withdrew over a preamble no one had read" \
  "5; FILE-UNREAD the preamble; verdict: ; left: ann view reuse" WITHDRAWN="the preamble" UNREAD_OK=1
way "the media disk did not serve the check" \
  "4; $APPLIED; verdict: deferred: media disk not mounted; left: ann view reuse deferred" APPLY="deferred: media disk not mounted" APPLY_RC=75
way "definitions left to a preamble, which is read" \
  "5; $APPLIED; KEEP-LOG; READ-FILED its fill left definitions for the preamble to supply; verdict: left to the preamble's reading: 5-across; left: ann view" \
  APPLY="$UNREAD" READ_OK=1
way "and one that cannot be read" \
  "2; $APPLIED; KEEP-LOG; READ-FILED its fill left definitions for the preamble to supply; WITHDRAW its fill left definitions blank for a preamble that could not be read; verdict: withdrawn: its preamble could not be read; left: ann view" \
  APPLY="$UNREAD"
way "hints that did not land go back once" \
  "3; $APPLIED; KEEP-LOG; HINTS; DISCARD; MEND-HINTS; verdict: annotate_check: STOPPED; left: ann view" HINTS="$REFUSAL" HINTS_RC=2 MEND_OK=1
way "or are lost, which is no verdict on the puzzle" \
  "2; $APPLIED; KEEP-LOG; HINTS; DISCARD; MEND-HINTS; ALERT test solved but could not put its hints back on the fill apply_annotations: x.json: refused to write|  6-down quotes Deadly|  6-down quotes Deadly|annotate_check: STOPPED; verdict: annotate_check: STOPPED; left:" \
  HINTS="$REFUSAL" HINTS_RC=2
way "unless the validator refused them" \
  "2; $APPLIED; KEEP-LOG; HINTS; DISCARD; MEND-HINTS; ALERT test solved but could not put its hints back on the fill   ERROR: 14A: no annotation.|annotate_check: STOPPED; RECORD annotate --judged --reason   ERROR: 14A: no annotation.; verdict: annotate_check: STOPPED; left:" \
  HINTS="$BLANK" HINTS_RC=2
way "a refused fill" \
  "1; $APPLIED; MENDABLE; DISCARD; KEEP-FILL; RECORD solve --judged --reason 1-across: crossing disagrees (and 1 more); verdict:   2-down: no answer given; left:" \
  APPLY="$CROSS" APPLY_RC=1
way "the ledger will not have it" \
  "2; $APPLIED; MENDABLE; DISCARD; KEEP-FILL; RECORD solve --judged --reason 1-across: crossing disagrees (and 1 more); verdict:   2-down: no answer given; left:" \
  APPLY="$CROSS" APPLY_RC=1 RECORD_RC=3
way "a refused fill the run can mend" \
  "3; $APPLIED; MENDABLE; DISCARD; verdict:   2-down: no answer given; left: ann view reuse" APPLY="$CROSS" APPLY_RC=1 MEND_OK=1
way "answers no grid holds are mended the next time" \
  "1; $APPLIED; MENDABLE; DISCARD; KEEP-FILL; MARK-FILL; RECORD solve --judged --reason no single grid holds these answers; verdict:   no single grid holds these answers; left:" \
  APPLY="$NOGRID" APPLY_RC=1
way "so too against a printed grid" \
  "1; $APPLIED; MENDABLE; DISCARD; KEEP-FILL; MARK-FILL; RECORD solve --judged --reason zz: the answers fit no single grid; verdict: zz: the answers fit no single grid; left:" \
  APPLY="zz: the answers fit no single grid" APPLY_RC=1
way "a puzzle answered meanwhile" \
  "1; $APPLIED; MENDABLE; DISCARD; KEEP-FILL; verdict: zz already has published solutions — refusing to overwrite; left:" \
  APPLY="zz already has published solutions — refusing to overwrite" APPLY_RC=1
way "no fill" \
  "1; RESTORE; MENDABLE; DISCARD; KEEP-FILL; RECORD solve --reason GUESS: none; verdict: the run finished without writing a fill to D/zz.fill at all; left:" FILL=""
way "no fill, and the cause is known" \
  "1; RESTORE; MENDABLE; DISCARD; KEEP-FILL; RECORD solve --reason run timed out; verdict: the run finished without writing a fill to D/zz.fill at all; left:" FILL="" CAUSE="run timed out"
way "which the ledger takes for a passing one" \
  "2; RESTORE; MENDABLE; DISCARD; KEEP-FILL; RECORD solve --reason usage limit; verdict: the run finished without writing a fill to D/zz.fill at all; left:" FILL="" CAUSE="usage limit" RECORD_RC=3
way "no fill, and the run can still write it" \
  "3; RESTORE; MENDABLE; DISCARD; verdict: the run finished without writing a fill to D/zz.fill at all; left: ann view reuse" FILL="" MEND_OK=1

echo "each way out: what it did"
for i in "${!names[@]}"; do
  check "${names[$i]}" "$(eval "apply ${args[$i]}" | sed "s#D/$id#D/zz#g; s#$d/$id#D/zz#g" | did)" "${wants[$i]}"
done

echo "no verdict: the puzzle is put back, and the fill and its conversation wait for the next launch"
WORKER_TOOLS="$d/none"
KEPT="ALERT test has no verdict from tools/worker_verdict.py on a finished run; DISCARD; verdict: "
check "of a run that withdrew" "$(apply WITHDRAWN=beaten | did)" "4; ${KEPT}; left: ann view reuse deferred"
check "of a fill the applier took: no hint is put on it" "$(apply | sed "s#D/$id#D/zz#g" | did)" \
  "4; $APPLIED; KEEP-LOG; ${KEPT}wrote 2 solutions; left: ann view deferred"
check "of a refused one: nothing is recorded" "$(apply APPLY="$CROSS" APPLY_RC=1 | sed "s#D/$id#D/zz#g" | did)" \
  "4; $APPLIED; ${KEPT}  2-down: no answer given; left: ann view reuse deferred"
check "the log says so" "$(grep -c 'NO VERDICT' "$d/said")" 1
check "and the fill is there" "$([ -s "$d/$id.fill" ] && [ -s "$d/$id.sid" ] && echo kept)" kept

[ "$fails" = 0 ] && echo "worker apply: all checks passed" || echo "worker apply: $fails FAILED"
exit $((fails > 0))
