#!/bin/bash
# CI only, never landed: worker_apply and worker_commit as they were (tests/old_worker.txt) beside those that ask the
# table, on every way out of tests/test_worker_apply.sh, on random mixes of its facts, and for worker_commit on every
# order in which git can be refused, killed and let through in five tries.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir "$t/tools"; cp tests/old_worker.txt "$t/tools/old_worker.sh"; cp tools/index_lock.sh tools/worker_verdict.py "$t/tools/"
awk '/^echo "each way out/{exit} {print}' tests/test_worker_apply.sh | sed "s#^cd .*#cd '$PWD' || exit 1#" >"$t/h.sh"
cat >>"$t/h.sh" <<'EOP'
pick() { local -a o=("$@"); printf -v "$v" '%s' "${o[RANDOM % ${#o[@]}]}"; }
RANDOM=$SEED
for ((i = 0; i < COUNT; i++)); do
  if [ "$SEED" = 0 ]; then [ "$i" -lt "${#names[@]}" ] || break; a="${args[$i]}"
  else
    set --
    for v in FILL WITHDRAWN UNREAD_OK READ_OK MEND_OK APPLY APPLY_RC HINTS HINTS_RC CAUSE RECORD_RC; do
      case $v in
        FILL) pick 1 1 1 1 "" ;;
        WITHDRAWN) pick "" "" "" "" "beaten" "the preamble" ;;
        APPLY) pick "wrote 2" "wrote 2" "$UNREAD" "$CROSS" "$NOGRID" "x: the answers fit no single grid" "x already has published solutions" "deferred: x" "" "  ERROR: 1A: y" ;;
        APPLY_RC) pick 0 0 0 1 1 2 75 124 ;;
        HINTS) pick "" "$BLANK" "$REFUSAL" "Traceback (most recent call last):"$'\n  x\nValueError: z' ;;
        HINTS_RC) pick 0 1 2 2 2 127 ;;
        CAUSE) pick "" "run timed out" ;;
        RECORD_RC) pick 0 0 3 ;;
        *) pick "" "" 1 ;;
      esac
      set -- "$@" "$v=${!v}"
    done
    a=$(printf '%q ' "$@")
  fi
  echo "## $i $a"
  eval "apply $a" | sed "s#D/$id#D/zz#g; s#$d/$id#D/zz#g"
  sed "s#$id#zz#g; s#$d#D#g" "$d/said"
done
EOP
cat >"$t/c.sh" <<'EOP'
set -uo pipefail
. "$WORKER_SH"
c=$(mktemp -d); trap 'rm -rf "$c"' EXIT
mkdir "$c/tools"; printf '#!/bin/sh\necho "PUSH $1"\n' >"$c/tools/push_puzzle_commit.sh"; chmod +x "$c/tools/push_puzzle_commit.sh"; cd "$c" || exit 1
WORKER_JOB=test SIGNAL_RETRY_WAIT=0
alert() { echo "ALERT $*"; }
index_unlock() { echo UNLOCK; }
clear_stale_index_lock() { echo CLEAR; }
python3() { [ "$1" != tools/provenance.py ] || echo "Made-by: x"; }
git() {
  local turn
  case "$1 ${2:-}" in
    "commit "*) turn=$(head -n 1 turns); sed -i 1d turns; echo "commit $turn" >>calls
      case "$turn" in lock) echo "fatal: '.git/index.lock': File exists."; return 128 ;; lock1) echo "index.lock"; return 1 ;;
        kill) return 135 ;; term) echo "index.lock"; return 143 ;; no) echo "a hook said no"; return 1 ;; quiet) return 1 ;; esac ;;
    "rev-parse "*) echo sha ;;
    "reset "*) echo "reset $*" >>calls ;;
    "--no-optional-locks "*) echo "M  x" ;;
  esac
}
go() { printf '%s\n' "$@" >turns; : >calls; echo "## $*"; worker_commit "Annotate x" x 2>&1; echo "rc=$?"; cat calls; }
walk() {   # turns so far
  local s
  for s in ok no quiet; do go "$@" "$s"; done
  [ $# -lt 4 ] || { for s in lock kill; do go "$@" "$s"; done; return; }
  for s in lock kill; do walk "$@" "$s"; done
}
walk
go lock1 term lock1 ok; go term term term ok; go lock1 lock1 lock1 lock1 lock1 ok
EOP
fails=0
run() { WORKER_SH="$t/tools/old_worker.sh" SEED=$1 COUNT=$2 bash "$t/h.sh" >"$t/old.$1" 2>&1 & WORKER_SH=tools/puzzle_worker.sh SEED=$1 COUNT=$2 bash "$t/h.sh" >"$t/new.$1" 2>&1 & }
run 0 999
for s in 21 22 23; do run $s 150; done
WORKER_SH="$t/tools/old_worker.sh" bash "$t/c.sh" >"$t/old.commit" 2>&1 &
WORKER_SH="$PWD/tools/puzzle_worker.sh" bash "$t/c.sh" >"$t/new.commit" 2>&1 &
wait
for s in 0 21 22 23 commit; do
  if diff "$t/old.$s" "$t/new.$s" >"$t/diff"; then echo "ok   seed $s: $(grep -c '^## ' "$t/new.$s") cases the same, statuses $(grep -hE '^(rc=)?[0-9]$' "$t/new.$s" | sort | uniq -c | awk '{print $2 " x" $1}' | paste -sd,)"
  else echo "FAIL seed $s"; head -50 "$t/diff"; fails=1; fi
done
exit $fails
