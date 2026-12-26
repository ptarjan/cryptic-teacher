# The shell tests' pass/fail helpers, as tests/_check.py has them for Python. Source this and name the one that suits:
#
#     . "$REPO/tests/_check.sh"
#     check() { want_got "$@"; }
#     check "a thing holds" expected "$(thing)"
#     exit $((fails > 0))
#
# `fails` counts the calls that failed. A name is the order of the two values after the label.
# shellcheck shell=bash
fails=0
# The shadow verdict of tools/puzzle_worker.sh (worker_shadow), logged to file $1: every decision the shell made there,
# in order, was $2, and tools/worker_verdict.py said the same of each.
export WORKER_VERDICT_LOG="${WORKER_VERDICT_LOG:-/dev/null}"   # never the checkout's own log
shadow_agrees() {   # log verdicts
  check "the shell decided: $2" "$(awk '{sub("shell=", "", $5); print $5}' "$1" | xargs)" "$2"
  check "and the shadow verdict is the same each time" "$(awk '$3 != "same"' "$1")" ""
}
want_got() {
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi
}
got_want() {
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1"$'\n'"       want $3"$'\n'"       got  $2"; fails=$((fails + 1)); fi
}
got_want_indented() {
  if [ "$2" = "$3" ]; then echo "  ok: $1"; else
    echo "  FAIL: $1"$'\n'"    expected: $3"$'\n'"    got:      $2"; fails=$((fails + 1)); fi
}
