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
# The verdicts on finished runs tools/puzzle_worker.sh acted on (worker_ask, WORKER_VERDICT_LOG), in order: not the
# facts it was sent to find out first (ask:FACT), nor another table's (apply:VERDICT).
verdicts_in() { awk '$1 !~ /:/ {print $1}' "$1" 2>/dev/null | xargs; }   # log
decided() { check "the verdicts were: $2" "$(verdicts_in "$1")" "$2"; }   # log verdicts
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
