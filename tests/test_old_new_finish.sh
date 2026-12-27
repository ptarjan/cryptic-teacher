#!/bin/bash
# CI only, never landed: _worker_finish as it was (tests/old_worker.txt) beside the one that acts on the table, on every
# way out of tests/test_worker_verdict.sh and on random mixes of the same facts. What is said and every step but the
# questions' order must be the same.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir "$t/tools"; cp tests/old_worker.txt "$t/tools/old_worker.sh"; cp tools/index_lock.sh tools/worker_verdict.py "$t/tools/"
awk '/^echo "each way out/{exit} {print}' tests/test_worker_verdict.sh |
  sed "s#^cd .*#cd '$PWD' || exit 1#; s#^\. tools/puzzle_worker.sh#. \"\$WORKER_SH\"#" >"$t/h.sh"
cat >>"$t/h.sh" <<'EOP'
export WORKER_VERDICT_LOG=/dev/null
BOTH="$BLANK"$'\n  ERROR: 9A: block gives II'
pick() { local -a o=("$@"); printf -v "$v" '%s' "${o[RANDOM % ${#o[@]}]}"; }
RANDOM=$SEED
n=$COUNT
for ((i = 0; i < n; i++)); do
  if [ "$SEED" = 0 ]; then [ "$i" -lt "${#names[@]}" ] || break; a="${args[$i]}"
  else
    set --
    for v in LOOK1 LOOK2 LOOK3 WANTS1 WANTS2 WITHDRAWN FIX_WITHDREW FIX_RC CHANGED AWAY REOPEN REOPEN_OK DROPS DEPLOYS JUDGE LOOK LOOK_OK ROWS \
             BLOG_KEPT SESSION SAID FIX_SAID WHAT WORKER_KEEP_CUTOFF_FIX WORKER_TURN_LIMIT WORKER_BATCH_ON COMMIT_RC; do
      case $v in
        LOOK1) pick ok "$BAD" "$BAD" "$BAD" "$BLANK" "Traceback: x" "deferred: media disk not mounted (/m)" ;;
        LOOK2) pick ok "$BAD" "$BAD" "$BLANK" "$BLANK" "$BOTH" "Traceback: y" ;;
        LOOK3) pick ok "$BAD" "$BLANK" "$BLANK" ;;
        WANTS1|WITHDRAWN|FIX_WITHDREW|AWAY) pick "" "" "" "" "" "" "" "1D" ;;
        WANTS2) pick "" "" "" "4D 5D" ;;
        FIX_RC) pick 0 0 1 124 ;;
        CHANGED|DEPLOYS) pick 1 1 "" ;;
        REOPEN) pick "" "" "5-down" "5-down 7-across" ;;
        DROPS) pick "" 5-down ;;
        JUDGE) pick retry silent ledger alert ;;
        LOOK) pick "" "" "12-across" ;;
        ROWS|BLOG_KEPT) pick 0 0 2 ;;
        SAID) pick "all CONFIDENT" "all CONFIDENT" "deferred: permission denied on the media disk (/m/a)" ;;
        FIX_SAID) pick "" "" "safeguards flagged this message" ;;
        WHAT) pick Annotate Annotate Annotate "Backfill indicators for" "Backfill wordplay.anaStandIn for" "Backfill features for" "Re-check against its blog:" ;;
        WORKER_TURN_LIMIT) pick "" "" "" 1 ;;
        COMMIT_RC) pick 0 0 1 ;;
        *) pick "" 1 ;;
      esac
      set -- "$@" "$v=${!v}"
    done
    a=$(printf '%q ' "$@")
  fi
  echo "## $i $a"
  eval "finish $a" | sed "s#$d#D#g; s#TMP[^ ]*#TMP#g" |
    grep -v '^python3 tools/puzzle_paths.py\|^python3 tools/shape_queue.py\|^python3 tools/reopen_answers.py\|^python3 tools/validate_annotations.py --deploy'
done
EOP
fails=0
run() { WORKER_SH="$t/tools/old_worker.sh" SEED=$1 COUNT=$2 bash "$t/h.sh" >"$t/old.$1" 2>&1 & WORKER_SH=tools/puzzle_worker.sh SEED=$1 COUNT=$2 bash "$t/h.sh" >"$t/new.$1" 2>&1 & }
run 0 999
for s in 11 14 15 16; do run $s 110; done
wait
for s in 0 11 14 15 16; do
  if diff "$t/old.$s" "$t/new.$s" >"$t/diff"; then echo "ok   seed $s: $(grep -c '^## ' "$t/new.$s") cases the same, $(grep -h '^rc=' "$t/new.$s" | sort | uniq -c | sort -rn | awk '{print $2 " " $3 " x" $1}' | cut -c1-40 | paste -sd, | cut -c1-300)"
  else echo "FAIL seed $s"; head -60 "$t/diff"; fails=1; fi
done
exit $fails
