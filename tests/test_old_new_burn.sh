#!/bin/bash
# CI only, never landed: the re-plan's merge and handle_failed_run as they were (tests/old_burn.txt) beside those that
# ask Python, on random queues and on every mix of a failed run's facts.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
OLD=tests/old_burn.txt fails=0
eval "$(sed -n '/^pool_plan_mismatch() {/,/^}/p' "$OLD")"
# The old merge, its own lines, between its first and the one that keeps the key.
eval "old_merge() {
$(sed -n '/^  if \[ -e "\$f.done" \]; then$/,/^      POOL_PLAN_KEY=\$key$/p' "$OLD" | sed 1d | sed '$d')
    fi
}"
declare -f old_merge | grep -q 'placed' || { echo "FAIL the old merge was not found"; exit 1; }
RUNS="$t/runs"; mkdir "$RUNS"
cloud_ids() { echo $CLOUD; }
some() { local n=$1 i; for ((i = 0; i < n; i++)); do echo "p-$((RANDOM % 14))"; done; }   # with repeats
RANDOM=5 same=0 taken=0
declare -A POOL_RUNS=() held=() pending=() placed=()
t0=0
for ((c = 0; c < 400; c++)); do
  RANDOM=$((c * 7 + 5))
  f="$t/plan"; rm -f "$f".*
  n=$((RANDOM % 9)); queue=(); for ((i = 0; i < n; i++)); do queue+=("p-$((RANDOM % 14))"); done
  at=$((n ? RANDOM % (n + 1) : 0))
  { printf '%s\n' "${queue[@]:$at}"; [ $((RANDOM % 3)) -gt 0 ] || printf '%s\n' "${queue[@]:0:$at}"; } >"$f.in"
  n=$((RANDOM % 3)); RANDOM=$((c + 1000)); some $n | sort -u >"$f.new"; cat "$f.new" >>"$f.in"
  RANDOM=$((c + 2000)); some $((c % 3)) >"$f.wait"
  case $((c % 6)) in
    0) shuf "$f.in" | sed 1d >"$f.out" ;;
    1) { shuf "$f.in"; echo p-99; } >"$f.out" ;;
    2) shuf "$f.in" >"$f.out" ;;
    *) sort -Ru "$f.in" >"$f.out" ;;
  esac
  case $((c % 11)) in 0) echo 124 >"$f.rc" ;; 1) ;; *) echo 0 >"$f.rc" ;; esac
  POOL_RUNS=(); for ((i = 0; i < c % 3; i++)); do POOL_RUNS[$i]="p-$(((c + i * 5) % 14))"; done
  POOL_WAITING=(); [ $((c % 4)) -gt 0 ] || POOL_WAITING=("p-$((c % 14))")
  CLOUD=""; [ $((c % 5)) -gt 0 ] || CLOUD="p-$(((c + 3) % 14))"
  : >"$RUNS/a.bag"; [ $((c % 7)) -gt 0 ] || echo "p-$(((c + 9) % 14))" >"$RUNS/a.bag"
  if [ "$at" -lt "${#queue[@]}" ]; then printf '%s\n' "${queue[@]:$at}" >"$f.queue"; else echo >"$f.queue"; fi
  printf '%s\n' "${POOL_RUNS[@]}" $(cat "$RUNS"/*.bag) $(cloud_ids) "${POOL_WAITING[@]}" >"$f.going"
  mapfile -t new < <(python3 tools/burn_pool.py merge "$f")
  held=() pending=() placed=(); rest=() front="${queue[*]:0:$at}"
  old_merge
  old="${queue[*]:$at}"
  [ "${queue[*]:0:$at}" = "$front" ] || { echo "FAIL case $c: the front moved"; fails=1; }
  if [ "$old" = "${new[*]:1}" ] && [ "$(sed 's/ *$//' <<<"$why")" = "${new[0]}" ]; then same=$((same + 1)); [ -n "$why" ] || taken=$((taken + 1))
  else echo "FAIL case $c: old [$old] $why"; echo "     new [${new[*]:1}] ${new[0]}"; fails=$((fails + 1)); [ "$fails" -lt 5 ] || break; fi
done
echo "ok   merge: $same of $c random re-plans the same, $taken of them with the order taken"
BURN_SH="$OLD" bash tests/test_failed_run.sh | grep 'ok:' | grep -v 'no verdict' >"$t/old"
bash tests/test_failed_run.sh | grep 'ok:' | grep -v 'no verdict' >"$t/new"
if diff "$t/old" "$t/new" && [ "$(wc -l <"$t/new")" = 9 ]; then echo "ok   failed runs: $(wc -l <"$t/new") cases the same, old and new"; else echo "FAIL failed runs"; fails=1; fi
exit $((fails > 0))
