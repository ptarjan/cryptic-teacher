#!/bin/bash
# The burn's cloud lane (tools/cloud_lane.sh), driven in a scratch repo with the real leases
# (tools/cloud_burn.py) and stubs for the model, the session's start and the applier:
#   - with no setting it does nothing, and no puzzle is lent out;
#   - the picked ids leave the queue and are sent; the launch and the bags pass over them;
#   - one the pool started before its lease stood is given back, never run twice;
#   - a result is landed as a run of the pool, judged by worker_apply's caller, and its lease ends after;
#   - one our checks refuse ends as not landed, and one whose puzzle changed meanwhile is dropped;
#   - a bag is landed as one bagged run, without the puzzle of it that changed meanwhile;
#   - a puzzle given back is next in the queue, once.
#
#     bash tests/test_cloud_lane.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fails=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi; }

d="$(mktemp -d)"
P="lanetest$$"   # a series of its own: the run files are in /tmp
trap 'rm -rf "$d" /tmp/ct-prereset-'"$P"'-*' EXIT
mkdir -p "$d/repo/puzzles/$P/2000" "$d/repo/tools" "$d/runs"
cd "$d/repo" || exit 1
git init -q -b master . && git config user.name t && git config user.email t@example.com
for n in 1 2 3 4 5 6 7 8 9; do echo '{}' >"puzzles/$P/2000/$P-$n.json"; done
git add -A && git commit -qm puzzles
save() { git commit -qam "$1"; }

# The commands the lane starts, by the names it uses.
cat >"$d/cloud_burn.py" <<EOF
import sys
sys.path.insert(0, "$REPO/tools")
import cloud_burn
cloud_burn.home_only = lambda pid: None
cloud_burn.solves = lambda pid: True
cloud_burn.cold_held = lambda ids: set()
cloud_burn.apply_hints = lambda folder, pids: print("hints", folder.rpartition("/")[2], *pids, file=open("$d/calls", "a"))
cloud_burn.refused_at_home = lambda ids: set()
sys.exit(cloud_burn.main(sys.argv[1:]))
EOF
cat >"$d/cloud_worker" <<EOF
#!/bin/bash
cp "\${@: -1}" "$d/brief"
exit \$(cat "$d/worker-rc")
EOF
chmod +x "$d/cloud_worker"; echo 0 >"$d/worker-rc"
python3() {
  case "$1" in
    tools/cloud_burn.py) command python3 "$d/cloud_burn.py" "${@:2}" ;;
    tools/own_rows.py) echo "graft $3" >>"$d/calls" ;;
    *) command python3 "$@" ;;
  esac
}
tools/low_cpu.sh() { "$@"; }
export CT_CLOUD_WORKER="$d/cloud_worker" CT_MAIN_CHECKOUT="$d/repo"
CT_CLOUD_DIR="$d/cloud"; export CT_CLOUD_DIR
. "$REPO/tools/puzzle_worker.sh"
. "$REPO/tools/cloud_lane.sh"
CLOUD_PICK_SECS=0 CLOUD_POLL_SECS=999999 CLOUD_SAY_SECS=0
CLOUD_POLL_US=${EPOCHREALTIME/[.,]/}   # no batch is asked of origin here (tests/test_cloud_burn.py does)
RUNS="$d/runs" DRY_RUN=0 WAVE_WHAT=Annotate wide=1 at=1 ANNOTATE_EFFORT=medium
declare -A POOL_RUNS=() POOL_SOLVING=() POOL_CLOUD=()
queue=(done "$P-1" "$P-2" "$P-3" "$P-4")
burn_model() { echo opus; }
pool_mark() { :; }
discard_puzzle() { echo "discard $1" >>"$d/calls"; }
pool_apply_fill() { echo "applied $1 by $(cat "$RUNS/$1.by") $(cat "$RUNS/$1.fill") $(cat "tools/_ann_$1.json")" >>"$d/calls"; return "$(cat "$d/apply-rc")"; }
pool_ask_looks() { echo "$1" >>"$d/looked"; }   # the second look's calls, made before the run ends
echo 0 >"$d/apply-rc"
settle_bg() { local n; for n in $(seq 100); do compgen -G "$CLOUD_DIR/$1" >/dev/null && return 0; sleep 0.1; done; return 1; }
log_of() { grep -c "\"event\": \"$1\".*\"$2\"" "$CLOUD_DIR/log.jsonl" 2>/dev/null; }
result() {   # id rc: a result home, its lease held
  command python3 - "$REPO/tools" "$1" "$2" "$(git rev-parse HEAD)" <<'EOF'
import sys, time
sys.path.insert(0, sys.argv[1])
import cloud_burn as cb
pid, rc, base = sys.argv[2:]
with cb.locked():
    cb._take(pid, "batch-r", time.time() + 99)
cb.store({"ids": [pid], "solve": True}, {"rc": rc.encode(), "sid": b"01234567-89ab-cdef-0123-456789abcdef\n", "by": b"claude-opus-5-6\n", "model": b"opus\n",
               "effort": b"high\n", "base": base.encode(), "log": b"its last words\n", "fill.json": b"FILL", "ann.json": b"ANN"})
EOF
}

bag_result() {   # rc log id...: a bag's result home, its last puzzle withdrawn
  command python3 - "$REPO/tools" "$(git rev-parse HEAD)" "$@" <<'EOF'
import sys, time
sys.path.insert(0, sys.argv[1])
import cloud_burn as cb
base, rc, log, *ids = sys.argv[2:]
with cb.locked():
    for pid in ids:
        cb._take(pid, "batch-r", time.time() + 99)
        cb._write_lease(pid, "batch-r", time.time() + 99, ids[0])
cb.store({"ids": ids, "solve": False}, {"rc": rc.encode(), "sid": b"01234567-89ab-cdef-0123-456789abcdef\n",
         "by": b"claude-opus-5-6\n", "model": b"opus\n", "effort": b"high\n", "base": base.encode(), "log": log.encode(),
         f"withdrawn/{ids[-1]}.txt": b"cannot be done"})
EOF
}

# --- off -----------------------------------------------------------------------
cloud_tick 0
check "with no state folder a turn makes none" no "$([ -e "$CLOUD_DIR" ] && echo yes || echo no)"
cloud_leased "$P-1"; check "nothing is lent out" 1 $?
check "a bag sees the whole queue" "a b" "$(printf 'a\nb\n' | cloud_unleased | xargs)"
mkdir -p "$CLOUD_DIR"
cloud_tick 0
check "with no setting nothing is picked" "" "$CLOUD_PICKING$(ls "$CLOUD_DIR")"

# --- a batch goes out ----------------------------------------------------------
echo "1 2" >"$CLOUD_DIR/batches"
cloud_tick 0
settle_bg 'pick-*.done'
check "the pick starts past the launches now due" "$P-2 $P-3" "$(ls "$CLOUD_DIR/lease" | xargs)"
cloud_leased "$P-2"; check "the launch passes over a leased puzzle" 0 $?
queue=(done "$P-1" "$P-2" "$P-4") at=3   # the launch passed over 2, and had started 3 before its lease stood
POOL_RUNS[1]="$P-3"
queue=(done "$P-1" "$P-2" "$P-4")
cloud_tick 0
for _ in $(seq 100); do [ -s "$d/brief" ] && grep -q '"sent"' "$CLOUD_DIR/log.jsonl" 2>/dev/null && break; sleep 0.1; done
check "what the pool had started is given back, the other sent" "$P-2" "$(ls "$CLOUD_DIR/lease" | xargs)"
check "the brief names only that one" "yes no" \
  "$(grep -q "opus medium $P-2\$" "$d/brief" && echo yes) $(grep -q "$P-3" "$d/brief" && echo yes || echo no)"
check "the queue keeps the rest" "$P-4" "${queue[*]:$at}"
check "after a batch was sent the next pick need not wait" 0 "$CLOUD_PICK_US"
check "a bag does not take it" "$P-4" "$(printf '%s\n' "$P-2" "$P-4" | cloud_unleased)"
check "a re-plan is told of it" "$P-2" "$(cloud_ids)"
cloud_tick 0
check "no second batch over the setting" "" "$CLOUD_PICKING"
check "the width log's line" 1 "$(cloud_tick 0 | grep -c '^--- cloud: 1 of 1 batches out, 1 puzzles there')"
POOL_RUNS=() CLOUD_SKIPPED=()
echo 0 >"$CLOUD_DIR/batches"

# --- a result is landed --------------------------------------------------------
result "$P-5" 0
cloud_tick 1
check "a stopping pool lands nothing" "" "${POOL_RUNS[*]}"
cloud_tick 0
pid=${!POOL_RUNS[*]}
check "a result is a solving run of the pool" "$P-5 1" "${POOL_RUNS[*]} ${POOL_SOLVING[$pid]}"
check "marked as the cloud's: no session of this machine's width" 1 "${POOL_CLOUD[$pid]}"
wait "$pid"; rc=$?
check "it ends as the cloud's run did, the fill applied" "0 0 0" "$rc $(cat "/tmp/ct-prereset-$P-5.rc" "/tmp/ct-prereset-$P-5.apply" | xargs)"
check "with its author, fill, hints and rows" "graft $P-5 applied $P-5 by claude-opus-5-6 FILL ANN" "$(xargs <"$d/calls")"
check "its second look's calls are made in the same run" "$P-5" "$(cat "$d/looked")"
check "and the records a local solve leaves" "solve high its last words" \
  "$(worker_kind "$RUNS/$P-5.sid") $(cat "$RUNS/$P-5.effort") $(cat "/tmp/ct-prereset-$P-5.txt")"
cloud_tick 0
check "it is landed once" 1 "$(grep -c applied "$d/calls")"
cloud_leased "$P-5"; check "it is held while the pool has it" 0 $?
echo '{"hints": 1}' >"puzzles/$P/2000/$P-5.json"; save "Annotate $P-5"
POOL_RUNS=()
cloud_tick 0
cloud_leased "$P-5"; check "once committed its lease ends" 1 $?
check "and it counts as landed" 1 "$(log_of landed "$P-5")"

# --- one our checks refuse, one that failed -------------------------------------
echo 1 >"$d/apply-rc"
result "$P-6" 0; cloud_tick 0; wait "${!POOL_RUNS[@]}"; POOL_RUNS=()
check "the applier's refusal reaches the pool" 1 "$(cat "/tmp/ct-prereset-$P-6.apply")"
check "a refused fill has no second look" "$P-5" "$(cat "$d/looked")"
cloud_leased "$P-6"; check "a refused one is free at once" 1 $?
check "and counts as not landed" "1 0" "$(log_of not-landed "$P-6") $(log_of '^landed' "$P-6")"
result "$P-7" 1; : >"$d/calls"; cloud_tick 0; wait "${!POOL_RUNS[@]}"; rc=$?; POOL_RUNS=()
check "a run that failed there fails here, nothing applied" "1 " "$rc $(cat "$d/calls")"
cloud_tick 0

# --- the puzzle changed meanwhile -----------------------------------------------
result "$P-8" 0
echo '{"new": 1}' >"puzzles/$P/2000/$P-8.json"; save "mended"
queue=(done "$P-4") at=1
cloud_tick 0 >/dev/null
check "a result on another puzzle than ours is dropped, the puzzle queued" " $P-8 $P-4" "${POOL_RUNS[*]} ${queue[*]:$at}"
[ -e "$CLOUD_DIR/lease/$P-8" ]; check "and free" 1 $?

# --- one an earlier burn was landing ----------------------------------------------
echo 0 >"$d/apply-rc"
result "$P-9" 0; printf '1 %s\n%s %s\n' "$P-9" "$P-9" "$(cloud_blob "$P-9")" >"$CLOUD_DIR/in/$P-9/landing"
: >"$d/calls"
cloud_tick 0 >/dev/null
check "what it had half written is put back first" "discard $P-9" "$(head -n 1 "$d/calls")"
check "a landing a stopped burn left is done again" "$P-9" "${POOL_RUNS[*]}"
wait "${!POOL_RUNS[@]}"; POOL_RUNS=(); cloud_tick 0

# --- a bag ---------------------------------------------------------------------------
for n in 11 12 13 14 15; do echo '{}' >"puzzles/$P/2000/$P-$n.json"; done
git add -A && git commit -qm "more puzzles"
queue=(done "$P-4") at=1
bag_result 0 "all done" "$P-11" "$P-12" "$P-13"
echo '{"new": 1}' >"puzzles/$P/2000/$P-11.json"; save "mended"
: >"$d/calls"
cloud_tick 0 >/dev/null
check "the bag's changed puzzle is queued, the rest one run under the next" "$P-12 $P-11 $P-4" "${POOL_RUNS[*]} ${queue[*]:$at}"
check "a run of hints solves nothing" "" "${POOL_SOLVING[${!POOL_RUNS[*]}]:-}"
wait "${!POOL_RUNS[@]}"
check "its hints are put on what is left of it, no fill" "hints $P-11 $P-12 $P-13" "$(cat "$d/calls")"
check "the pool finishes it as a bag" "$P-12 $P-13" "$(worker_bag_ids "$RUNS/$P-12.sid" | xargs)"
check "with its withdrawal" "cannot be done" "$(cat "tools/_withdrawn_$P-13.txt")"
cloud_leased "$P-13"; check "a member is held while the pool has the bag" 0 $?
cloud_leased "$P-11"; check "the changed one is free" 1 $?
echo '{"hints": 1}' >"puzzles/$P/2000/$P-12.json"; save "Annotate $P-12"
POOL_RUNS=()
cloud_leased "$P-13"; check "one that did not ship is free with the bag" 1 $?
check "each is counted by itself" "1 1 1" "$(log_of landed "$P-12") $(log_of not-landed "$P-13") $(log_of moved "$P-11")"
check "and the result is gone" no "$([ -e "$CLOUD_DIR/in/$P-11" ] && echo yes || echo no)"
: >"$d/calls"
bag_result 1 "Error: Reached max turns (50)" "$P-14" "$P-15"
cloud_tick 0 >/dev/null; wait "${!POOL_RUNS[@]}"
check "a bag at its turn limit ships what it finished, its status kept" "1 hints $P-14 $P-14 $P-15" "$(cat "/tmp/ct-prereset-$P-14.rc") $(cat "$d/calls")"
POOL_RUNS=(); cloud_tick 0

# --- how many at once --------------------------------------------------------------
for n in 21 22 23; do echo '{}' >"puzzles/$P/2000/$P-$n.json"; done
git add -A && git commit -qm "three more"
for n in 21 22 23; do result "$P-$n" 0; done
touch -d "-3 min" "$CLOUD_DIR/in/$P-22/base"; touch -d "-2 min" "$CLOUD_DIR/in/$P-23/base"
CLOUD_LAND_MAX=1 CLOUD_HOLD_MAX=2 CLOUD_LOOK_MAX=2
pool_apply_fill() { until [ -e "$d/go" ]; do sleep 0.05; done; }
cloud_tick 0 >/dev/null; cloud_tick 0 >/dev/null
check "one is applied at a time, the longest home first" "$P-22" "${POOL_RUNS[*]}"
: >"/tmp/ct-prereset-$P-22.look"
cloud_tick 0 >/dev/null
check "one at its second look leaves its place to the next" "$P-22 $P-23" "$(printf '%s\n' "${POOL_RUNS[@]}" | sort | xargs)"
: >"/tmp/ct-prereset-$P-23.look"
cloud_tick 0 >/dev/null
check "but only so many wait for its call" 2 "${#POOL_RUNS[@]}"
echo '[]' >"$CLOUD_DIR/in/$P-21/asked"; : >"/tmp/ct-prereset-$P-21.asked"
cloud_tick 0 >/dev/null
check "one that brings its reply goes past them, the reply with it" "3 []" "${#POOL_RUNS[@]} $(cat "/tmp/ct-prereset-$P-21.asked")"
: >"$d/go"; wait "${!POOL_RUNS[@]}"; POOL_RUNS=(); CLOUD_LAND_MAX=0
rm -f "/tmp/ct-prereset-$P-22.look" "/tmp/ct-prereset-$P-23.look"; cloud_tick 0 >/dev/null

# --- given back --------------------------------------------------------------------
queue=(done "$P-4" "$P-1") at=1
printf '%s\n' "$P-1" "$P-3" "$P-3" >"$CLOUD_DIR/freed"
cloud_tick 0 >/dev/null
check "given back means next, once, and not when still queued" "$P-3 $P-4 $P-1" "${queue[*]:$at}"

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
