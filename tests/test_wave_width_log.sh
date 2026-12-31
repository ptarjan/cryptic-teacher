#!/bin/bash
# Does the burn's width line reach the log when the planner's stderr starts with other lines?
#
#     bash tests/test_wave_width_log.sh
#
# A throttled meter read (HTTP 429) makes the planner print "note:" lines before its "width ..."
# line. wave_width once read only the first line, so the width line was never logged and
# tools/burn_log.py kept saying "waiting: nothing may start right now · usage pace" long after
# the pool was running (12-04 20:20 to 21:10). wave_width is read out of
# tools/prereset_backfill.sh, with the planner stubbed.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/prereset_backfill.sh"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

tree="$(mktemp -d)"
trap 'rm -rf "$tree"' EXIT
RUNS="$tree"
POOL_RUNS=()
wide=""
weekly_read() { :; }
git() { echo 0; }
export PLANNER_MODE=notes
python3() {
  case "$PLANNER_MODE" in
    notes)
      echo "note: quota read throttled, retrying in 0s" >&2
      echo "note: HTTP Error 429: Too Many Requests; using the weekly reading from 0.0h ago" >&2
      echo "width 9 (cap: memory 9, cpu —, load —, quota pace rush, reset plan rushing) · weekly 4% now; was 3" >&2
      echo 9 ;;
    bare) echo "width 5 (cap: memory 5, quota pace 5) · weekly 4% now; was 3" >&2; echo 5 ;;
    held) echo "width 3 (cap: memory 14, pressure 3, ceiling 3, quota pace rush) · was 1" >&2; echo 3 ;;
    lifted) echo "width 3 (cap: memory 12, ceiling 3, quota pace rush) · was 3" >&2; echo 3 ;;
    moved) echo "width 3 (cap: memory 9, ceiling 3, quota pace rush) · was 3" >&2; echo 3 ;;
    none) echo "Traceback: boom" >&2 ;;
  esac
}
eval "$(awk '/^wave_width\(\) \{/,/^}/' "$SCRIPT")"

out=$(wave_width 2>"$tree/err")
check "the width is the planner's number" 9 "$out"
check "a width line behind notes is logged" 1 "$(grep -c '^width 9 (cap: memory 9' "$tree/err")"
check "it comes with its in-flight count" 1 "$(grep -c '^width 9 .* · 0 in flight · 0 committed last hour' "$tree/err")"
check "and its why line" 1 "$(grep -c '^  why: weekly 4% now; was 3' "$tree/err")"
check "the notes still pass through" 2 "$(grep -c '^note: ' "$tree/err")"

out=$(wave_width 2>"$tree/err")
check "an unchanged width is not logged again" 0 "$(grep -c '^width ' "$tree/err")"

PLANNER_MODE=bare
out=$(wave_width 2>"$tree/err")
check "a width line alone is still logged" 1 "$(grep -c '^width 5 ' "$tree/err")"

PLANNER_MODE=held
out=$(wave_width 2>"$tree/err")
check "a cap that holds the width is logged" 1 "$(grep -c '^width 3 .*pressure 3, ceiling 3' "$tree/err")"
PLANNER_MODE=lifted
out=$(wave_width 2>"$tree/err")
check "and so is its lifting, at the same width" 1 "$(grep -c '^width 3 (cap: memory 12, ceiling 3' "$tree/err")"
PLANNER_MODE=moved
out=$(wave_width 2>"$tree/err")
check "a cap moving above the width is not" 0 "$(grep -c '^width ' "$tree/err")"

PLANNER_MODE=none wide=7
out=$(wave_width 2>"$tree/err")
check "a planner that prints no width keeps the current one" 7 "$out"
check "and says so" 1 "$(grep -c '^width: the planner gave no width; keeping 7' "$tree/err")"

[ "$fails" = 0 ] && echo "all ok" || { echo "$fails failed"; exit 1; }
