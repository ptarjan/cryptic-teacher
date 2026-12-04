#!/bin/bash
# Does a tail pool of the pre-reset backfill give way to the main queue once a spent week has room?
#
#     bash tests/test_prereset_yield.sh
#
# Annotate ends on a spent weekly window (annotate_stopped=1) and the burn then runs its tail
# pools (field and shape backfills, the blog re-check). After a manual reset the tail used to
# finish first, 40 minutes of width 1 with the main queue (redo tails first) waiting behind it
# (12-04 21:15). pool_yield_due is read out of tools/prereset_backfill.sh with the meter stubbed:
# it says yes only when the phase is a tail, the deadline is ahead and the reading is under
# EXHAUSTED; the wiring in run_pool and the main loop is checked by what the script says.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/prereset_backfill.sh"
fails=0
check() {  # check <what> <expected> <got>
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi
}

eval "$(grep -E '^POOL_YIELD[A-Z_]*=' "$SCRIPT" | sed 's/ *#.*//')"
EXHAUSTED=99
reads=0 METER=4 DEADLINE=0
weekly_read() { reads=$((reads + 1)); [ "$METER" = fail ] && return 1; echo "$METER"; }
past_deadline() { [ "$DEADLINE" = 1 ]; }
block="$(sed -n '/^pool_yield_due() {/,/^}/p' "$SCRIPT")"
[ -n "$block" ] || { echo "FAIL tools/prereset_backfill.sh no longer defines pool_yield_due()"; exit 1; }
eval "$block"

ask() {  # ask <phase>: pool_yield_due's answer as yes/no, a minute past the last read
  POOL_PHASE="$1" POOL_YIELD_CHECK_US=0
  if pool_yield_due; then echo yes; else echo no; fi
}

check "a tail pool yields when the week has room" yes "$(POOL_PHASE=blog-recheck; ask blog-recheck)"
POOL_PHASE=blog-recheck POOL_YIELD_CHECK_US=0; pool_yield_due; check "and says the reading" 4 "$POOL_YIELD_PCT"
check "a field pool yields too" yes "$(ask explanation.surface)"
check "a shape pool yields too" yes "$(ask wordplay.linkVocab)"

reads=0
check "Annotate itself never yields" no "$(ask annotate)"
check "nor before a phase is set" no "$(ask '')"
check "and neither reads the meter" 0 "$reads"

METER=100
check "a window still spent does not yield" no "$(ask blog-recheck)"
METER=99
check "the spent bar is EXHAUSTED itself" no "$(ask blog-recheck)"
METER=fail
check "an unread meter does not yield" no "$(ask blog-recheck)"
METER=4 DEADLINE=1
check "a pause or the deadline does not yield" no "$(ask blog-recheck)"
DEADLINE=0

reads=0 POOL_PHASE=blog-recheck POOL_YIELD_CHECK_US=${EPOCHREALTIME/[.,]/}
pool_yield_due && r=yes || r=no
check "the meter is not read again within POOL_YIELD_SECS" "no 0" "$r $reads"

# The wiring: run_pool stops and holds when it yields; the callers keep that out of burn_stopped;
# the main loop clears annotate_stopped, and the round counts as busy.
run_pool_text="$(sed -n '/^run_pool() {/,/^}/p' "$SCRIPT")"
check "run_pool yields only after Annotate stopped" 1 \
  "$(grep -c 'annotate_stopped:-0}" = 1 \] && pool_yield_due' <<<"$run_pool_text")"
check "run_pool stops and holds the pool on a yield" 1 \
  "$(grep -A3 'POOL_YIELD=1$' <<<"$run_pool_text" | grep -c 'POOL_HOLD=1')"
check "the field and blog pools do not count a yield as the burn stopping" 2 \
  "$(grep -c '\[ "\$POOL_YIELD" = 1 \] || burn_stopped=1' "$SCRIPT")"
check "the blog re-check does not start on a yield" 1 \
  "$(grep -c '"\$burn_stopped" = 0 \] && \[ "\$POOL_YIELD" = 0 \]' "$SCRIPT")"
check "the next round clears a yield and annotate_stopped" 1 \
  "$(grep -c 'POOL_YIELD=0 annotate_stopped=0 ROUND_LAUNCHED=1' "$SCRIPT")"

[ "$fails" = 0 ] && echo "all ok" || { echo "$fails failed"; exit 1; }
