#!/bin/bash
# _worker_finish (tools/puzzle_worker.sh) run down each of its ways out: the facts it finds are the ones that
# happened, tools/worker_verdict.py gives the verdict on them, and what the shell then does is that verdict's action to
# the end (its status, and what it put back, sent back, recorded, committed and alerted, in order). A Python that
# crashes, hangs or says a word the shell does not know, at any of the times it is asked, ships nothing and leaves the
# puzzle due. The table itself: tests/test_worker_verdict.py.
#
#     bash tests/test_worker_verdict.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
. tests/_check.sh
check() { got_want_indented "$@"; }
. tools/puzzle_worker.sh
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
# shellcheck disable=SC2034  # read by the sourced worker
WORKER_JOB=test WORKER_STARTED=0
calls="$d/calls"

# Every step that would touch the tree, the index or a model is recorded instead.
note() { printf '%s\n' "$*" | sed 's/cryptic-[a-z]*\.[A-Za-z0-9]*/TMP/g' >>"$calls"; }
alert() { note "ALERT $*"; }
# The puzzle's file as it stands: "" as the run left it, " less its clues" once the failing ones were dropped.
stands() { [ "$(cat "$d/p.json")" = '{}' ] || echo " less its clues"; }
discard_puzzle() { note "DISCARD $1$(stands)"; }
worker_salvage() { note "SALVAGE $1"; }
worker_withdraw() { note "WITHDRAW $*"; }
worker_await_preamble() { note "AWAIT $*"; }
worker_rows_aside() { :; }
worker_commit_soon() { note "COMMIT $*"; return "$COMMIT_RC"; }
worker_reopen() { note "REOPEN $1 ${*:3}"; [ -n "$REOPEN_OK" ]; }
worker_look_reopen() { note "LOOK-REOPEN $*"; [ -n "$LOOK_OK" ]; }
worker_withdrawn() { [ -n "$WITHDRAWN" ] && echo "$WITHDRAWN"; }
session_exists() { [ -n "$SESSION" ]; }
no_fix_here() { [ -n "$CLOUDS" ]; }   # tools/cloud_lane.sh
worker_annotate() { note "FIXRUN"; echo "$FIX_SAID" >"$2"; WITHDRAWN="$FIX_WITHDREW"; return "$FIX_RC"; }
git() {
  case "$*" in
    *"status --porcelain"*) [ -z "$CHANGED" ] || echo " M p.json" ;;
    *rev-parse*) echo "$d/.git" ;;
  esac
}
validated() {   # the puzzle's next validation: LOOK1, LOOK2 or LOOK3
  local n
  n=$(($(cat "$d/looks") + 1))
  echo "$n" >"$d/looks"
  n="LOOK$n"
  [ "${!n}" = ok ] || { printf '%s\n' "${!n}"; return 1; }
}
python3() {
  local wants
  note "python3 $*"
  case "$1 ${2:-} ${3:-}" in
    "tools/validate_annotations.py --deploy "*) [ -n "$DEPLOYS" ] ;;
    "tools/validate_annotations.py "*) validated ;;
    "tools/downloads.py --away "*) [ -n "$AWAY" ] ;;
    "tools/puzzle_paths.py "*) echo "$d/p.json" ;;
    "tools/await_preamble.py "*) wants="WANTS$(cat "$d/looks")"; echo "${!wants}" ;;
    "tools/reopen_answers.py "*) echo "$REOPEN" ;;
    "tools/drop_failed_clues.py "*) echo '{"dropped": 1}' >"$d/p.json"; echo "$DROPS" ;;
    "tools/discard_alert.py judge "*) note "JUDGE$(stands)"; echo "$JUDGE" ;;
    "tools/second_look.py "*) echo "flagged: $LOOK" ;;
    "tools/blog_compare.py --unshipped "*) echo "$BLOG_KEPT" ;;
    "tools/shape_queue.py --unshipped "*|"tools/shape_queue.py --mark-tried "*) echo "$ROWS" ;;
    "tools/annotate_check.py --reread "*) return 1 ;;
  esac
}

BAD=$'zz-1: 3/4 annotated — FAIL\n  warn: 1A: dull\n  ERROR: 5D: block gives II'
BLANK=$'zz-1: 3/4 annotated — FAIL\n  ERROR: 5D: no annotation. Every clue'
# The defaults are a sound run that wrote hints.
# shellcheck disable=SC2034,SC2030  # read by the worker and the stubs above
finish() {   # NAME=value... -> its status, what it said and every step it took
  (
    LOOK1=ok LOOK2=ok LOOK3=ok WANTS1="" WANTS2="" WITHDRAWN="" FIX_WITHDREW="" FIX_SAID="" FIX_RC=0 CHANGED=1
    AWAY="" REOPEN="" REOPEN_OK="" DROPS="" DEPLOYS=1 JUDGE=alert LOOK="" LOOK_OK="" ROWS=0 BLOG_KEPT=0 SESSION="" CLOUDS=""
    SAID="all CONFIDENT" WHAT=Annotate COMMIT_RC=0 WORKER_KEEP_CUTOFF_FIX="" WORKER_TURN_LIMIT="" WORKER_RETURNED=""
    [ $# -eq 0 ] || local -- "$@"
    : >"$calls"; echo 0 >"$d/looks"; echo '{}' >"$d/p.json"; echo "$SAID" >"$d/log"; echo sid >"$d/zz-1.sid"
    _worker_finish zz-1 "$WHAT" "$d/zz-1.sid" "$d/log" >"$d/said" 2>&1
    echo "rc=$? returned=$WORKER_RETURNED rows=$WORKER_ROWS_ONLY queued=${WORKER_BATCH_IDS[*]}|${WORKER_BATCH_POST[zz-1]:-}"
  )
  sed 's/cryptic-[a-z]*\.[A-Za-z0-9]*/TMP/g' "$d/said"
  cat "$calls"
}
# What the last way did, from its status to its last act: every step but the questions asked.
acts() {
  {
    sed -n 's/^rc=\([0-9]*\) returned=\(1*\) .*queued=\(.*\)/\1\2 \3/; s/ |$//; T; s/^\([023]\) /\1 queued /; s/^11$/1 stays-due/; p; q' "$1"
    sed -n 's/^python3 tools\/failed_inputs.py record annotate zz-1 --judged --reason */RECORD /
      s/^python3 tools\/asked_nothing.py record \(.*\) zz-1/ASKED \1/
      /^\(ALERT\|FIXRUN\|JUDGE\|DISCARD\|SALVAGE\|WITHDRAW\|AWAIT\|REOPEN\|LOOK-REOPEN\|COMMIT\|RECORD\|ASKED\)/{
        s/ zz-1//; s#/tmp/[^ ]*/#D/#; /^ALERT/s/\( —\|,\).*//; s/ *$//; p; }' "$1"
  } | paste -sd';' | sed 's/;/; /g'
}

names=() wants_verdicts=() wants_facts=() wants_acts=() args=()
way() {   # name verdicts facts acts NAME=value...
  names+=("$1"); wants_verdicts+=("$2"); wants_facts+=("$3"); wants_acts+=("$4")
  shift 4
  if [ $# -eq 0 ]; then args+=(""); else args+=("$(printf '%q ' "$@")"); fi
}
#   the way out, its verdicts
#   the facts of its last line
#   what it did
way "a sound run" "ship" \
  "first=ok; what=Annotate" \
  "0; COMMIT Annotate"
way "it withdrew" "withdraw" \
  "withdrawn=beaten" \
  "1; WITHDRAW beaten D/zz-1.fill" WITHDRAWN=beaten
way "the disk refused a file" "put-back" \
  "disk_refused=1; untouched=1" \
  "1 stays-due; DISCARD" CHANGED="" SAID="deferred: permission denied on the media disk (/m/a)"
way "the disk is away" "put-back" \
  "disk_away=1; untouched=1" \
  "1 stays-due; DISCARD" CHANGED="" AWAY=1
way "it lacks a preamble" "await-preamble" \
  "wants=1D 4D" \
  "1; DISCARD; AWAIT 1D 4D" LOOK1="$BAD" WANTS1="1D 4D"
way "a bag's turn limit" "put-back" \
  "turn_limit=1" \
  "1 stays-due; DISCARD" LOOK1="$BAD" WORKER_TURN_LIMIT=1
way "the validator died" "put-back" \
  "first=failed; log=; what=Annotate" \
  "1 stays-due; ALERT Annotate: validate_annotations.py failed before checking it; DISCARD" LOOK1="Traceback: boom"
way "the fix run mends it" "fix ship" \
  "first=failed; fix_rc=0; fixed=1; log=zz-1: 3/4 annotated — FAIL /   ERROR: 5D: block gives II; second=ok" \
  "0; FIXRUN; COMMIT Annotate" LOOK1="$BAD"
way "the fix run withdraws" "fix withdraw" \
  "withdrawn=cannot" \
  "1; FIXRUN; WITHDRAW cannot D/zz-1.fill" LOOK1="$BAD" FIX_WITHDREW=cannot
way "the fix run is cut off" "fix resume" \
  "keep_cutoff=1; log=zz-1" \
  "3; FIXRUN" LOOK1="$BAD" LOOK2="$BAD" FIX_RC=1 WORKER_KEEP_CUTOFF_FIX=1 SESSION=1
way "cut off, nothing to resume" "fix park" \
  "fix_rc=1; fixed=1; judge=alert; keep_cutoff=1" \
  "1; FIXRUN; JUDGE; ALERT Annotate was discarded; RECORD ERROR: 5D: block gives II; DISCARD" LOOK1="$BAD" LOOK2="$BAD" FIX_RC=1 WORKER_KEEP_CUTOFF_FIX=1
way "cut off by the API's refusal" "fix park" \
  "api_refused=1" \
  "1; FIXRUN; JUDGE; ALERT Annotate was discarded; RECORD ERROR: 5D: block gives II; DISCARD" LOOK1="$BAD" LOOK2="$BAD" FIX_RC=1 WORKER_KEEP_CUTOFF_FIX=1 SESSION=1 FIX_SAID="safeguards flagged this message"
way "an answer goes back" "fix reopen" \
  "reopen=5-down; reopened=1" \
  "2; FIXRUN; DISCARD; REOPEN 5-down" LOOK1="$BAD" LOOK2="$BAD" REOPEN=5-down REOPEN_OK=1
way "it could not go back" "fix park" \
  "reopen=5-down; second=failed" \
  "1; FIXRUN; DISCARD; REOPEN 5-down; JUDGE; ALERT Annotate was discarded; RECORD ERROR: 5D: no annotation. Every clue; DISCARD" LOOK1="$BAD" LOOK2="$BLANK" REOPEN=5-down
way "a preamble lacking at the end" "fix await-preamble" \
  "wants=1D" \
  "1; FIXRUN; DISCARD; AWAIT 1D" LOOK1="$BAD" LOOK2="$BAD" WANTS2=1D
way "only blanks fail" "fix ship-partial" \
  "deploys=1" \
  "0; FIXRUN; COMMIT Annotate  alert   ERROR: 5D: no annotation. Every clue" LOOK1="$BAD" LOOK2="$BLANK"
way "blanks the deploy refuses" "fix park" \
  "log2=zz-1: 3/4 annotated — FAIL /   ERROR: 5D: no annotation. Every clue; second=failed" \
  "1; FIXRUN; JUDGE; ALERT Annotate was discarded; RECORD ERROR: 5D: no annotation. Every clue; DISCARD" LOOK1="$BAD" LOOK2="$BLANK" DEPLOYS=""
way "the failing clues dropped" "fix ship-partial" \
  "drops=5-down; first=failed; fix_rc=0; fixed=1; judge=retry" \
  "0; FIXRUN; JUDGE less its clues; COMMIT Annotate p retry   ERROR: 5D: block gives II" LOOK1="$BAD" LOOK2="$BAD" LOOK3="$BLANK" DROPS=5-down JUDGE=retry
way "hints from the cloud: no run mends them here" "fix ship-partial" \
  "drops=5-down; first=failed; fix_rc=0; fixed=1; judge=retry" \
  "0; JUDGE less its clues; COMMIT Annotate p retry   ERROR: 5D: block gives II" LOOK1="$BAD" LOOK2="$BLANK" DROPS=5-down JUDGE=retry CLOUDS=1
way "dropped, still failing" "fix park" \
  "drops=5-down" \
  "1; FIXRUN; JUDGE; ALERT Annotate was discarded; RECORD ERROR: 5D: block gives II; DISCARD" LOOK1="$BAD" LOOK2="$BAD" LOOK3="$BAD" DROPS=5-down
way "the first discard" "fix retry" \
  "judge=retry" \
  "1; FIXRUN; JUDGE; DISCARD" LOOK1="$BAD" LOOK2="$BAD" JUDGE=retry
way "the second" "fix park" \
  "judge=ledger" \
  "1; FIXRUN; JUDGE; RECORD ERROR: 5D: block gives II; DISCARD" LOOK1="$BAD" LOOK2="$BAD" JUDGE=ledger
way "the second look sends one back" "reopen" \
  "look=12-across; look_reopened=1" \
  "2; LOOK-REOPEN 12-across" LOOK=12-across LOOK_OK=1
way "which fails, so it ships" "ship" \
  "look=12-across; what=Annotate" \
  "0; LOOK-REOPEN 12-across; COMMIT Annotate" LOOK=12-across
way "nothing changed" "no-change" \
  "unchanged=1; untouched=1" \
  "0; SALVAGE; RECORD the run exited cleanly but wrote no annotation" CHANGED=""
way "only its rows changed" "ship-rows" \
  "rows=1; unchanged=1" \
  "0; SALVAGE; RECORD the run exited cleanly but wrote no annotation; COMMIT Annotate   the run exited cleanly but wrote no annotation" CHANGED="" ROWS=2
way "ours stands against the blog" "ship-rows" \
  "blog_kept=3" \
  "0; COMMIT Re-check against its blog:" CHANGED="" BLOG_KEPT=3 WHAT="Re-check against its blog:"
way "dropped back to what it was" "fix no-change" \
  "unchanged=1" \
  "0; FIXRUN; JUDGE less its clues; ALERT Annotate shipped without 5-down; SALVAGE; RECORD the run exited cleanly but wrote no annotation" LOOK1="$BAD" LOOK2="$BAD" LOOK3="$BLANK" DROPS=5-down CHANGED=""
way "a bag's member" "ship" \
  "first=ok" \
  "0 queued zz-1|||" WORKER_BATCH_ON=1
way "its commit is refused" "ship" \
  "first=ok" \
  "1; COMMIT Annotate" COMMIT_RC=1
way "a deferred file is no alert" "put-back" \
  "first=failed; log=; what=Annotate" \
  "1 stays-due; DISCARD" LOOK1="deferred: media disk not mounted (/m)"
way "blanks the deploy refuses of a file with clues dropped" "fix park" \
  "drops=5-down" \
  "1; FIXRUN; JUDGE; ALERT Annotate was discarded; RECORD ERROR: 5D: block gives II; DISCARD" LOOK1="$BAD" LOOK2="$BAD" LOOK3="$BLANK" DROPS=5-down DEPLOYS=""
way "the failing clues dropped, a second time" "fix ship-partial" \
  "judge=alert" \
  "0; FIXRUN; JUDGE less its clues; ALERT Annotate shipped without 5-down; COMMIT Annotate p alert   ERROR: 5D: block gives II" LOOK1="$BAD" LOOK2="$BAD" LOOK3="$BLANK" DROPS=5-down
way "clues dropped though the validator named none" "fix park" \
  "drops=5-down; first=failed; fix_rc=0; fixed=1; judge=ledger" \
  "1; FIXRUN; JUDGE less its clues; JUDGE less its clues; RECORD ERROR: 5D: no annotation. Every clue; DISCARD less its clues" LOOK1="$BAD" LOOK2="Traceback: boom" LOOK3="$BLANK" DROPS=5-down JUDGE=ledger
way "one no rerun can mend" "fix park" \
  "judge=silent" \
  "1; FIXRUN; JUDGE; RECORD ERROR: 5D: block gives II; DISCARD" LOOK1="$BAD" LOOK2="$BAD" JUDGE=silent
way "the second look sends one of a partial back" "fix reopen" \
  "look_reopened=1" \
  "2; FIXRUN; LOOK-REOPEN 12-across" LOOK1="$BAD" LOOK2="$BLANK" LOOK=12-across LOOK_OK=1
way "a partial with only its rows changed" "fix ship-rows" \
  "rows=1; second=failed; unchanged=1" \
  "0; FIXRUN; SALVAGE; RECORD the run exited cleanly but wrote no annotation; COMMIT Annotate  alert the run exited cleanly but wrote no annotation" LOOK1="$BAD" LOOK2="$BLANK" CHANGED="" ROWS=1
way "a bag's member put back" "put-back" \
  "turn_limit=1" \
  "1 stays-due; DISCARD" LOOK1="$BAD" WORKER_TURN_LIMIT=1 WORKER_BATCH_ON=1
way "a bag's member, partial" "fix ship-partial" \
  "drops=5-down" \
  "0 queued zz-1|p|retry|  ERROR: 5D: block gives II; FIXRUN; JUDGE less its clues" LOOK1="$BAD" LOOK2="$BAD" LOOK3="$BLANK" DROPS=5-down JUDGE=retry WORKER_BATCH_ON=1
way "a bag's member with only its rows changed" "ship-rows" \
  "rows=1; unchanged=1" \
  "0 queued zz-1|||the run exited cleanly but wrote no annotation; SALVAGE; RECORD the run exited cleanly but wrote no annotation" CHANGED="" ROWS=1 WORKER_BATCH_ON=1
way "a field's backfill that changed nothing" "no-change" \
  "what=Backfill indicators for" \
  "0; ASKED indicators" CHANGED="" WHAT="Backfill indicators for"
way "so too at its turn limit, which is no answer" "no-change" \
  "turn_limit=1" \
  "0" CHANGED="" WHAT="Backfill indicators for" WORKER_TURN_LIMIT=1
way "a shape rule's backfill that changed nothing" "ship-rows" \
  "rows=1; unchanged=1" \
  "0; COMMIT Backfill wordplay.anaStandIn for" CHANGED="" WHAT="Backfill wordplay.anaStandIn for" ROWS=1

echo "each way out: its verdicts, what it did, and the facts"
export WORKER_VERDICT_LOG="$d/verdicts"
asks=()   # how often each way asks the table
for i in "${!names[@]}"; do
  rm -f "$d/verdicts"
  eval "finish ${args[$i]}" >"$d/plain.$i"
  echo " ${names[$i]}"
  asks+=("$(wc -l <"$d/verdicts")")
  decided "$d/verdicts" "${wants_verdicts[$i]}"
  last=$(tail -n 1 "$d/verdicts")
  check "what it did" "$(acts "$d/plain.$i")" "${wants_acts[$i]}"
  check "its facts" "$([[ "$last" == *"${wants_facts[$i]}"* ]] && echo there || echo "$last")" there
done
check "between them they reach every verdict of the table" \
  "$(tr ' ' '\n' <<<"${wants_verdicts[*]}" | LC_ALL=C sort -u | xargs)" \
  "$(command python3 -c 'import sys; sys.path.insert(0, "tools"); import worker_verdict as v; print(*sorted({r[0] for r in v.TABLE if ":" not in r[0]}))')"
check "a sound run asks the table once" "${asks[0]}" 1

echo "no verdict: nothing ships, the puzzle goes back and stays due"
mkdir "$d/bin"
real=$(type -P python3)
plant() {   # the shell text the verdict's Python runs instead, the $FAIL_AT'th time it is asked
  # shellcheck disable=SC2016  # the planted script's own variables
  printf '#!/bin/bash\ncase "$1" in *worker_verdict.py)\n  echo x >>%q; [ "$(wc -l <%q)" -ne "$FAIL_AT" ] || { %s; } ;;\nesac\nexec %q "$@"\n' \
    "$d/asked" "$d/asked" "$1" "$real" >"$d/bin/python3"
  chmod +x "$d/bin/python3"
}
# Up to where it has no verdict the way is as it was; then an alert and the puzzle put back, whole, and no more.
no_verdict() {   # way n: the n'th time that way asks
  local did want="${wants_acts[$1]}"
  : >"$d/asked"; rm -f "$d/verdicts"
  FAIL_AT="$2" PATH="$d/bin:$PATH" eval "finish ${args[$1]}" >"$d/planted"
  did=$(acts "$d/planted")
  did="${did#1 stays-due; }"
  case "$did" in *"ALERT test has no verdict from tools/worker_verdict.py on a finished run; DISCARD") ;; *) echo "${names[$1]} at $2: $did"; return ;; esac
  did="${did%ALERT test has no verdict*}"
  want="${want#*; }; "
  [ "${want#"$did"}" != "$want" ] || [ -z "$did" ] || echo "${names[$1]} at $2: not its own steps before: $did"
  case "$did" in *COMMIT*|*RECORD*|*ASKED*|*WITHDRAW*|*AWAIT*) echo "${names[$1]} at $2: too late: $did" ;; esac
  grep -q '^rc=1 returned=1 rows= queued=|$' "$d/planted" || echo "${names[$1]} at $2: $(head -n 1 "$d/planted")"
  grep -q 'NO VERDICT' "$d/planted" || echo "${names[$1]} at $2: not said in the log"
}
export FAIL_AT
plant 'echo "RuntimeError: boom" >&2; exit 1'
bad=""
for i in "${!names[@]}"; do
  for ((n = 1; n <= asks[i]; n++)); do bad+=$(no_verdict "$i" "$n"); done
done
check "a crash, each time each way asks" "$bad" ""
no_verdict 0 1
check "the log says what it died of" "$(grep -c '^RuntimeError: boom$' "$d/planted")" 1
plant 'cat >/dev/null; echo ship-it; exit 0'
bad=""
for i in "${!names[@]}"; do bad+=$(no_verdict "$i" "${asks[$i]}"); done
check "a word it does not know, in place of the last answer of each way" "$bad" ""
# A sound run, one the fix run mends, one reopened, one with clues dropped.
for said in 'echo unknown' ':' 'echo ask:nothing'; do
  plant "cat >/dev/null; $said; exit 0"
  check "so too: $said" "$(no_verdict 0 1; no_verdict 7 2; no_verdict 12 4; no_verdict 17 8)" ""
done
plant 'cat >/dev/null; echo ask:look; exit 0'
check "nor is a fact asked for again" "$(no_verdict 0 1; no_verdict 7 2; no_verdict 17 8)" ""
plant 'cat >/dev/null; echo fix; exit 0'
check "and a second fix run is never made" "$(no_verdict 7 2; no_verdict 12 4; no_verdict 17 8)" ""
plant 'trap "" TERM; while :; do sleep 1; done'
export WORKER_VERDICT_WAIT=0.2
began=$SECONDS
check "a hang that ignores its first signal" "$(no_verdict 0 1; no_verdict 7 2; no_verdict 12 3; no_verdict 17 5)" ""
check "each was cut short" "$([ $((SECONDS - began)) -lt 40 ] && echo yes || echo "$((SECONDS - began)) s")" yes
unset WORKER_VERDICT_WAIT
rm -rf "${d:?}/bin"

[ "$fails" = 0 ] && echo "worker verdict: all checks passed" || echo "worker verdict: $fails FAILED"
exit $((fails > 0))
