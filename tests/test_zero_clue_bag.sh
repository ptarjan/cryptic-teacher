#!/bin/bash
# A bag with no clue due never starts a session, and one of a few clues waits for more (pool_bag in
# tools/prereset_backfill.sh).
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/prereset_backfill.sh"
fails=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi; }

tree="$(mktemp -d)"; trap 'rm -rf "$tree"' EXIT
RUNS="$tree/runs"; mkdir -p "$RUNS"
DRY_RUN=0 WAVE_WHAT="Backfill wordplay.delSingle for" wide=1 at=0
POOL_WAITING=()
queue=(lead)
pool_live() { echo 0; }
declare -A SHAPE_RULE_OF=()
eval "$(sed -n '/^pool_what() {/,/^}/p;/^bag_rule() {/,/^}/p;/^bag_field() {/,/^}/p;/^pool_bags() {/,/^}/p;/^pool_bag() {/,/^}/p;/^pool_unqueue() {/,/^}/p;/^pool_hold_tails() {/,/^}/p;/^pool_release_tails() {/,/^}/p;/^pool_is_tail() {/,/^}/p' "$SCRIPT")"
CT_CLOUD_DIR="$tree/no-cloud" . "$REPO/tools/cloud_lane.sh"   # nothing is lent out: the queue passes through
# pool_is_tail asks tools/clue_bag.py --tails through tools/low_cpu.sh, which no stub here reaches:
# the window's answer is given, so the real function runs its cached branch and the index is not read.
declare -A TAIL_OF=([lead]=1)
BAG_FIELDS=" blocks.note "
ANSWER=""
# The stub reads its stdin like the real clue_bag.py: left unread, the printf feeding it dies of SIGPIPE
# when the stub exits first, pipefail fails the pipeline and pool_bag returns 0 (flaky on a loaded runner).
# It keeps what it was asked with and on, and answers with STATUS (3: the bag waits, clue_bag.HELD).
STATUS=0
python3() { case "$1" in tools/clue_bag.py) echo "$*" >"$tree/asked"; cat >"$tree/given"; printf '%s\n' "$ANSWER"; return "$STATUS" ;; *) echo 10 ;; esac; }

ANSWER="lead 0"; pool_bag lead; rc=$?
check "a bag of 0 clues due is refused" 1 "$rc"
check "and writes no bag file" "" "$(ls "$RUNS")"
ANSWER="lead 2"; pool_bag lead >/dev/null; rc=$?
check "a bag with clues due goes" 0 "$rc"
check "and is named in its bag file" "lead" "$(cat "$RUNS/lead.bag")"
rm -f "$RUNS"/*
WAVE_WHAT=Annotate ANSWER=$'lead 0\nnext 0'; pool_bag lead >/dev/null; rc=$?
check "Annotate's pool is not gated on a count (a whole puzzle is its own session)" 0 "$rc"
check "and a tail with no clue due still gets its bag" $'lead\nnext' "$(cat "$RUNS/lead.bag" 2>/dev/null)"
rm -f "$RUNS"/*
TAIL_OF[lead]=0; pool_bag lead >/dev/null; rc=$?
check "an Annotate leader that is no tail bags nothing" "" "$(ls "$RUNS")"

TAIL_OF=([lead]=1 [next]=1)
queue=(lead whole1 next whole2) STATUS=3 ANSWER=$'lead 1\nnext 1'
pool_bag lead >"$tree/out"; rc=$?
check "a held bag says so" 3 "$rc"
check "Annotate's asks with --hold" 1 "$(grep -c -- '--hold' "$tree/asked")"
check "writes no bag file" "" "$(ls "$RUNS")"
check "its tails wait" "lead next" "${POOL_WAITING[*]}"
check "and leave the queue ahead, the whole puzzles kept" "lead whole1 whole2" "${queue[*]}"
check "and the log says what waits" "  [lead] skipped: 2 clues on 2 tails wait for more" "$(cat "$tree/out")"
at=1; pool_release_tails >/dev/null; rc=$?
check "none is queued again while whole puzzles are" "1 lead whole1 whole2" "$rc ${queue[*]}"

eval "$(sed -n '/^pool_cold_forget() {/,/^}/p' "$SCRIPT")"
TAIL_OF[solved-1]=0; pool_cold_forget solved-1
check "a run that ends forgets that its puzzle was no tail: an answer sent back makes it one" "" "${TAIL_OF[solved-1]-}"

# The next tail leader is asked with the waiting ones first; a full bag takes them.
TAIL_OF[late]=1 queue=(lead late whole2) at=1 STATUS=0 ANSWER=$'late 9\nlead 5\nnext 5'
pool_bag late >/dev/null; rc=$?
check "enough tails gathered: the bag goes" 0 "$rc"
check "the waiting tails were its first candidates" "lead next whole2" "$(tr '\n' ' ' <"$tree/given" | sed 's/ $//')"
check "they are in its bag" $'late\nlead\nnext' "$(cat "$RUNS/late.bag")"
check "and wait no longer" 0 "${#POOL_WAITING[@]}"
rm -f "$RUNS"/*

POOL_WAITING=(lead next) queue=(whole1) at=1
pool_release_tails >/dev/null; rc=$?
check "with nothing else queued the waiting tails are queued again" "0 whole1 lead next" "$rc ${queue[*]}"
check "and none waits" 0 "${#POOL_WAITING[@]}"

WAVE_WHAT="Backfill wordplay.delSingle for" queue=(lead) at=0 ANSWER="lead 2"
pool_bag lead >/dev/null
check "a shape pool never holds" 0 "$(grep -c -- '--hold' "$tree/asked")"

[ "$fails" = 0 ] && echo "zero-clue bag: all checks passed" || echo "zero-clue bag: $fails FAILED"
exit $((fails > 0))
