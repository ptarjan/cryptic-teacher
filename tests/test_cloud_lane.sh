#!/bin/bash
# The burn's cloud lane (tools/cloud_lane.sh), driven in a scratch repo with the real leases
# (tools/cloud_burn.py) and stubs for the model, the session's start and the applier:
#   - with no setting it does nothing, and no puzzle is lent out;
#   - the picked ids leave the queue and are sent; the launch and the bags pass over them;
#   - one the pool started before its lease stood is given back, never run twice;
#   - a result is landed as a run of the pool, judged by worker_apply's caller, and its lease ends after;
#   - one our checks refuse ends as not landed, and one whose puzzle changed meanwhile is dropped;
#   - one master has answered already is settled with no check, no record and no second run;
#   - a bag is landed as one bagged run, without the puzzle of it that changed meanwhile;
#   - a puzzle given back is next in the queue, once;
#   - with batches set only home's puzzles start here, whatever becomes of the cloud's, and every one with none;
#   - batches beyond the setting take up what the quota allows, whatever this machine's own width;
#   - what a GitHub runner published (tools/cloud_landings.py) is settled in the ledgers here.
#
#     bash tests/test_cloud_lane.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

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
cloud_burn.home_only = lambda pid: "a page image" if pid in open("$d/home").read().split() else None
cloud_burn.solves = lambda pid: True
cloud_burn.cold_held = lambda ids: set()
cloud_burn.apply_hints = lambda folder, pids: print("hints", folder.rpartition("/")[2], *pids, file=open("$d/calls", "a"))
cloud_burn.refused_at_home = lambda ids: set()
__import__("burn_facts").fetch = lambda: None   # the real ones know none of these puzzles
if sys.argv[1:2] == ["readings"]:   # the real one is in tests/test_cloud_hints.py
    def file_readings(folder, pids):
        got = [(p, open(f"{folder}/grants/{p}.json").read()) for p in pids if __import__("os").path.exists(f"{folder}/grants/{p}.json")]
        good = [p for p, text in got if text != "BAD"]
        for p in good:
            open(f"$d/repo/puzzles/$P/2000/{p}.json", "w").write('{"preambleGrants": []}\\n')
        return good, len(good) == len(got)
    cloud_burn.file_readings = file_readings
if sys.argv[1:2] == ["still-about"]:
    cloud_burn.REPO = __import__("pathlib").Path("$d/repo")
if sys.argv[1:2] == ["there"]:
    cloud_burn.REPO = __import__("pathlib").Path("$d/repo")
    if __import__("os").path.exists("$d/mends"):   # what cloud_burn.mend makes of it (tests/test_cloud_hints.py has the real one)
        def mend(folder, pid, said=open("$d/mends").read().strip()):
            if said != "waits":
                (folder / "mended").write_text("1 of 1")
                (folder / "kind").write_text("bag")
            return "waits" if said == "waits" else ""
        cloud_burn.mend = mend
sys.exit(cloud_burn.main(sys.argv[1:]))
EOF
cat >"$d/cloud_worker" <<EOF
#!/bin/bash
cp "\${@: -1}" "$d/brief"
exit \$(cat "$d/worker-rc")
EOF
chmod +x "$d/cloud_worker"; echo 0 >"$d/worker-rc"; : >"$d/home"
python3() {
  case "$1" in
    tools/cloud_burn.py) [ "$2" != home ] || [ ! -e "$d/home-fails" ] || return 1
      command python3 "$d/cloud_burn.py" "${@:2}" || return
      [ "$2" != pick ] || [ ! -e "$d/late" ] || echo "0123 solve" >"$RUNS/$(<"$d/late").sid" ;;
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
pool_live() { echo "${LIVE:-0}"; }
session_exists() { [ "$1" = here ]; }   # tools/claude_session.sh
discard_puzzle() { echo "discard $1" >>"$d/calls"; }
pool_forget() { :; }
pool_apply_fill() { echo "applied $1 by $(cat "$RUNS/$1.by") $(cat "$RUNS/$1.fill") $(cat "tools/_ann_$1.json")" >>"$d/calls"; return "$(cat "$d/apply-rc")"; }
pool_ask_looks() { echo "$1" >>"$d/looked"; }   # the second look's calls, made before the run ends
echo 0 >"$d/apply-rc"
settle_bg() { local n; for n in $(seq 100); do compgen -G "$CLOUD_DIR/$1" >/dev/null && return 0; sleep 0.1; done; return 1; }
eval "real_$(declare -f cloud_ask)"
cloud_ask() { :; }   # whose the puzzles are is asked in the last part alone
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
check "with no setting nothing is picked" "" "$CLOUD_FILLING$(ls "$CLOUD_DIR")"

# --- a batch goes out ----------------------------------------------------------
echo "1 2" >"$CLOUD_DIR/batches"
echo "$P-3" >"$d/late"   # the pool starts it before its lease stands
sent() { local n; for n in $(seq 200); do compgen -G "$CLOUD_DIR/pick-*.done" >/dev/null && return 0; sleep 0.1; done; return 1; }
cloud_tick 0
sent   # and no turn of the pool since: its shell stands still in a reload's sync for minutes
check "a batch is picked and sent with no turn of the pool" 1 "$(log_of sent "$P-2")"
check "past the launches now due, and without what the pool had started" "$P-2" "$(ls "$CLOUD_DIR/lease" | xargs)"
check "the brief names only that one" "yes no" \
  "$(grep -q "opus medium $P-2\$" "$d/brief" && echo yes) $(grep -q "$P-3" "$d/brief" && echo yes || echo no)"
rm -f "$d/late" "$RUNS/$P-3.sid"
cloud_leased "$P-2"; check "the launch passes over a leased puzzle" 0 $?
queue=(done "$P-1" "$P-2" "$P-4") at=2
cloud_tick 0
check "the queue keeps the rest" "$P-4" "${queue[*]:$at}"
check "after a batch was sent the next pick need not wait" 0 "$CLOUD_PICK_US"
CLOUD_HOME=(["$P-2"]=1 ["$P-4"]=1)
check "a bag does not take it" "$P-4" "$(printf '%s\n' "$P-2" "$P-4" | cloud_unleased)"
CLOUD_HOME=()
check "a re-plan is told of it" "$P-2" "$(cloud_ids)"
cloud_tick 0
check "no second batch over the setting" "" "$CLOUD_FILLING"
check "the width log's line" 1 "$(cloud_tick 0 | grep -c '^--- cloud: 1 of 1 batches out, 1 puzzles there')"
POOL_RUNS=() CLOUD_SKIPPED=()

# One start fills the setting; a stop is heard between two batches; what the pool runs is given back when it hears.
rm -f "$CLOUD_DIR"/batch/* "$CLOUD_DIR"/lease/*
echo "2 1" >"$CLOUD_DIR/batches"
queue=(done "$P-41" "$P-42" "$P-43") at=1 wide=0 WIDE_PACE=3 CLOUD_PICK_US=0
for n in 41 42 43; do echo '{}' >"puzzles/$P/2000/$P-$n.json"; done
cloud_tick 0 >/dev/null; sent
check "one start sends as many batches as are wanted" "$P-41 $P-42" "$(ls "$CLOUD_DIR/lease" | xargs)"
POOL_RUNS[1]="$P-42"
cloud_tick 0 >/dev/null
check "they leave the queue at the pool's next turn" "$P-43" "${queue[*]:$at}"
check "one the pool had started by then is given back" "$P-41" "$(ls "$CLOUD_DIR/lease" | xargs)"
POOL_RUNS=() CLOUD_SKIPPED=()
rm -f "$CLOUD_DIR"/batch/* "$CLOUD_DIR"/lease/* "$CLOUD_DIR"/pick-*
CLOUD_FILLING=batch-s CLOUD_FILL_PID=$$; : >"$CLOUD_DIR/pick-batch-s.go"
cloud_tick 1 >/dev/null
check "a stopping pool lets no further batch go" no "$([ -e "$CLOUD_DIR/pick-batch-s.go" ] && echo yes || echo no)"
echo "$P-43" >"$CLOUD_DIR/pick-batch-s.in"
cloud_fill batch-s "$CLOUD_DIR/pick-batch-s" opus
check "and none goes" "" "$(ls "$CLOUD_DIR/lease")"
# One that does not start ends the filler; what is behind it is not kept.
rm -f "$CLOUD_DIR"/pick-*; echo 1 >"$d/worker-rc"; cp "$CLOUD_DIR/log.jsonl" "$d/log.kept"
printf '%s\n' "$P-41" "$P-43" >"$CLOUD_DIR/pick-batch-u.in"; : >"$CLOUD_DIR/pick-batch-u.go"
CLOUD_SENDS=1 cloud_fill batch-u "$CLOUD_DIR/pick-batch-u" opus >/dev/null
check "a batch that does not start ends it, all given back" "" "$(ls "$CLOUD_DIR"/lease "$CLOUD_DIR"/batch | grep "$P\|batch-u")$(compgen -G "$CLOUD_DIR/pick-batch-u.sent-*")"
echo 0 >"$d/worker-rc"; mv "$d/log.kept" "$CLOUD_DIR/log.jsonl"   # nothing is picked for a while after such a one
CLOUD_FILLING="" CLOUD_FILL_PID="" wide=1 WIDE_PACE=""
rm -f "$CLOUD_DIR"/pick-* puzzles/"$P"/2000/"$P"-4[123].json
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

# --- held as its clues alone -----------------------------------------------------
mkdir -p "clues_only/$P" && echo '{}' >"clues_only/$P/$P-16.json" && echo '{}' >"clues_only/$P/$P-17.json"
git add -A && git commit -qm "two held as their clues"
echo 0 >"$d/apply-rc"
queue=(done "$P-4") at=1
: >"$d/calls"
result "$P-16" 0; cloud_tick 0 >/dev/null; wait "${!POOL_RUNS[@]}"
check "one held as its clues alone has its fill applied as a solve" 1 "$(grep -c "^applied $P-16 " "$d/calls")"
git rm -q "clues_only/$P/$P-16.json"; echo '{"hints": 1}' >"puzzles/$P/2000/$P-16.json"; git add -A; save "Annotate $P-16"
POOL_RUNS=(); cloud_tick 0 >/dev/null
check "and is landed once it is filed with its grid" "1 0" "$(log_of landed "$P-16") $(log_of not-landed "$P-16")"
result "$P-17" 0
echo '{"new": 1}' >"clues_only/$P/$P-17.json"; save "its clues read again"
cloud_tick 0 >/dev/null
check "one whose clues were read again meanwhile is dropped and queued" " $P-17 $P-4" "${POOL_RUNS[*]} ${queue[*]:$at}"

# --- a preamble read there ---------------------------------------------------------
eval "real_$(declare -f worker_commit)"
worker_commit() { git commit -qm "$1"; index_unlock; echo "commit $1" >>"$d/calls"; }
reads() { mkdir -p "$CLOUD_DIR/in/$1/grants" && printf '%s' "$2" >"$CLOUD_DIR/in/$1/grants/$1.json"; }
for n in 18 19 20; do echo '{}' >"puzzles/$P/2000/$P-$n.json"; done
git add -A && git commit -qm "three unread"
queue=(done "$P-4") at=1
result "$P-18" 0; reads "$P-18" "[]"; : >"$d/calls"
cloud_tick 0 >/dev/null; wait "${!POOL_RUNS[@]}"
check "its reading is committed before its fill is applied" "commit Read the preamble of $P-18 graft $P-18 applied $P-18" \
  "$(cut -d' ' -f1-6 "$d/calls" | sed 's/ by .*//' | xargs)"
# The burn was stopped here: the next one lands the rest, though the file is no longer as the run read it.
sed -i '1s/^[0-9]*/1/' "$CLOUD_DIR/in/$P-18/landing"; POOL_RUNS=(); : >"$d/calls"
cloud_tick 0 >/dev/null; wait "${!POOL_RUNS[@]}"
check "a landing stopped after the reading goes on" 1 "$(grep -c "^applied $P-18 " "$d/calls")"
POOL_RUNS=(); cloud_tick 0 >/dev/null
check "the reading alone does not count as landed" "0 1" "$(log_of landed "$P-18") $(log_of not-landed "$P-18")"
result "$P-19" 0; reads "$P-19" BAD; : >"$d/calls"
cloud_tick 0 >/dev/null; wait "${!POOL_RUNS[@]}"; rc=$?
check "a refused reading lands nothing of its result" "1 1 " "$rc $(cat "/tmp/ct-prereset-$P-19.rc") $(cat "$d/calls")"
POOL_RUNS=(); cloud_tick 0 >/dev/null
result "$P-20" 0; reads "$P-20" "[]"
echo '{"preambleGrants": [1]}' >"puzzles/$P/2000/$P-20.json"; save "read at home meanwhile"
cloud_tick 0 >/dev/null; wait "${!POOL_RUNS[@]}"
check "a puzzle whose preamble was read meanwhile is landed all the same" "$P-20" "${POOL_RUNS[*]}"
POOL_RUNS=(); cloud_tick 0 >/dev/null
eval "$(declare -f real_worker_commit | sed '1s/real_//')"

# --- answered on master already -------------------------------------------------
echo '{"entries": [{"solution": "A"}]}' >"puzzles/$P/2000/$P-10.json"; git add -A && git commit -qm "answered"
result "$P-10" 0
git rev-parse HEAD >"$CLOUD_DIR/master"
queue=(done "$P-4") at=1 POOL_RUNS=()
: >"$d/calls"
cloud_tick 0 >/dev/null
check "one master has answered is not landed, judged or queued" "  $P-4" "${POOL_RUNS[*]} $(cat "$d/calls") ${queue[*]:$at}"
[ -e "$CLOUD_DIR/lease/$P-10" ] || [ -e "$CLOUD_DIR/in/$P-10" ]; check "its lease and result are gone" 1 $?
check "and no failure is counted" "0 1" "$(log_of not-landed "$P-10") $(log_of moved "$P-10")"

# --- answered by another source, its hints still good ----------------------------
echo waits >"$d/mends"
result "$P-10" 0
: >"$d/calls"; queue=(done "$P-4") at=1 POOL_RUNS=()
cloud_tick 0 >/dev/null
check "hints whose answers this tree has not yet wait, still leased, nothing queued" "  $P-4 yes" \
  "${POOL_RUNS[*]} $(cat "$d/calls") ${queue[*]:$at} $([ -e "$CLOUD_DIR/lease/$P-10" ] && [ -e "$CLOUD_DIR/in/$P-10" ] && echo yes)"
echo mends >"$d/mends"
cloud_tick 0 >/dev/null
check "and are not looked at again before the tree moves" "" "${POOL_RUNS[*]}"
git commit -q --allow-empty -m "the tree moves"
said=$(cloud_tick 0; echo "run ${POOL_RUNS[*]}"; wait)
check "then its hints are landed as a bag's, the fill left out" "hints $P-10 $P-10" "$(cat "$d/calls")"
check "as a run of the pool" "run $P-10" "$(tail -n 1 <<<"$said")"
check "and the log says why" 1 "$(grep -c "answered by another source while the cloud had it: 1 of 1" <<<"$said")"
rm -rf "$d/mends" "$CLOUD_DIR/master" "$CLOUD_DIR/in/$P-10" "$CLOUD_DIR/lease/$P-10"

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
printf '%s\n' "$P-1" "$P-3" "$P-3" "$P-99" >"$CLOUD_DIR/freed"
echo "$P-99" >"$CLOUD_DIR/again"
cloud_tick 0 >/dev/null
check "given back means next, once, and not when still queued" "$P-3 $P-99 $P-4 $P-1" "${queue[*]:$at}"
check "it is the cloud's again, whatever sent it back" "no no" "${CLOUD_HOME[$P-3]:-no} ${CLOUD_HOME[$P-99]:-no}"
queue=(done "$P-3" "$P-4" "$P-1")

# --- a pick that was killed ----------------------------------------------------------
sleep 0 & CLOUD_FILL_PID=$! CLOUD_FILLING=batch-k; wait "$CLOUD_FILL_PID"
cloud_picked; check "is not waited for" "" "$CLOUD_FILLING"
# Killed only once it is a program of its own: before that it is a copy of this shell, and runs its EXIT trap.
mkfifo "$d/up"
bash -c 'echo up >"$1"; exec sleep 60' _ "$d/up" & CLOUD_FILL_PID=$! CLOUD_FILLING=batch-k
read -r _ <"$d/up"
cloud_picked; check "one at work is" batch-k "$CLOUD_FILLING"
# One of another code or another day's queue is told to end, and not waited for.
: >"$CLOUD_DIR/pick-batch-k.go"
touch -d "@$(($(date +%s) - 2 * CLOUD_FILL_SECS - 60))" "$CLOUD_DIR/pick-batch-k.in"
cloud_picked >/dev/null; check "one far past its time is not" "" "$CLOUD_FILLING$(ls "$CLOUD_DIR" | grep '^pick-')"
kill "$CLOUD_FILL_PID"; wait "$CLOUD_FILL_PID" 2>/dev/null

# --- whose a puzzle is ----------------------------------------------------------------
cloud_ask() { real_cloud_ask; }
wide=0   # no pick beside it: the pool may start no run
heard() {   # one a turn began is over: it reads the record, so before the record changes
  if [ -n "$CLOUD_ASKING" ]; then wait "$CLOUD_ASK_PID"; cloud_answered >/dev/null; fi
}
answer() {   # asked now and heard
  heard
  cloud_ask; wait "$CLOUD_ASK_PID"
  cloud_answered >"$d/said"; said=$(<"$d/said")
}
next() { cloud_next; echo "$? ${queue[*]:$at}"; }
queue=(done "$P-31" "$P-32" "$P-33" "$P-34" "$P-35") at=1
printf '%s\n' "$P-33" "$P-35" >"$d/home"
check "with the setting at 0 any puzzle starts here" "0 $P-31 $P-32 $P-33 $P-34 $P-35" "$(next)"
echo "1 2" >"$CLOUD_DIR/batches"
check "none does before it is known whose they are" "2 $P-31 $P-32 $P-33 $P-34 $P-35" "$(next)"
cloud_open; check "at width 0 the lane sends nothing while the quota says none" 1 "$?"
WIDE_PACE=3; cloud_open; check "and sends when it is this machine alone that starts none" 0 "$?"; WIDE_PACE=""
CLOUD_ASK_US=0; cloud_tick 0 >/dev/null
check "a turn asks" yes "${CLOUD_ASKING:+yes}"
wait "$CLOUD_ASK_PID"; cloud_tick 0 >"$d/said"; said=$(grep "starts here" "$d/said")
check "the log says it once" "--- only what the cloud cannot take starts here (2 for home) ---" "$said"
answer; check "and not again" "" "$said"
cloud_next
check "home's come to the front, each part in its order" "$P-33 $P-35 $P-31 $P-32 $P-34" "${queue[*]:$at}"
CLOUD_HOME[$P-33]=whole
cloud_next
check "one that shares a session goes ahead of one that takes its own" "$P-35 $P-33 $P-31 $P-32 $P-34" "${queue[*]:$at}"
CLOUD_HOME[$P-33]=1 queue=("${queue[@]:0:$at}" "$P-33" "$P-35" "$P-31" "$P-32" "$P-34")
check "a bag here takes only home's" "$P-35" "$(printf '%s\n' "$P-31" "$P-35" | cloud_unleased)"
at=3
check "the rest waits, and stays queued" "1 $P-31 $P-32 $P-34" "$(next)"
check "the pool's line says so" " (0 for home)" "$(cloud_share)"
( CLOUD_HOME[$P-31]=waits CLOUD_HOME[$P-32]=1
  check "one still to be made ready is not home's to start" " (1 for home, 1 being prepared)" "$(cloud_share)"
  check "and stands with what waits" "0 $P-32 $P-31 $P-34" "$(next)"
  [ "$fails" -eq 0 ] ) || fails=$((fails + 1))
( WIDE_PACE=3; cloud_starved ); check "with some queued for the cloud it is not starved" 1 "$?"
( queue=(done "$P-33" "$P-35") at=1 WIDE_PACE=3; cloud_starved ); check "with home's alone it is" 0 "$?"
( queue=(done "$P-33" "$P-35") at=1; cloud_starved ); check "not while the quota lets it take none" 1 "$?"
echo "0123 solve" >"$RUNS/$P-34.sid"
check "a conversation begun here goes on here" "0 $P-34 $P-31 $P-32" "$(next)"
rm -f "$RUNS/$P-34.sid"
echo "$P-1" >"$CLOUD_DIR/freed"; cloud_tick 0 >/dev/null
check "one the cloud gave back waits for it" "1 $P-1 $P-31 $P-32 $P-34" "$(next)"
check "and it is asked again whose they are" yes "${CLOUD_ASKING:+yes}"
heard
queue=(done "$P-31" "$P-32") at=1
command python3 "$d/cloud_burn.py" pick-failed batch-x
answer
check "a cloud that starts no batch leaves home nothing more" "1 $P-31 $P-32" "$(next)"
echo '{"at": 1, "event": "sent", "batch": "batch-y", "id": "x-1"}' >>"$CLOUD_DIR/log.jsonl"
CLOUD_HOME[$P-32]=1
: >"$d/home-fails"; answer
check "an answer that fails leaves what was known" "0 $P-32 $P-31" "$(next)"
check "and is said" "--- it could not be told whose the puzzles are: as last told (1 for home) ---" "$said"
rm -f "$d/home-fails"; answer
queue=(done "$P-31" "$P-32") at=1
( CLOUD_GATE=0 CLOUD_HOME=(); check "an older shell's word that home takes everything is none" "2 $P-31 $P-32" "$(next)"; [ "$fails" -eq 0 ] ) || fails=$((fails + 1))

# --- the launch's own look ---
only() { cloud_only "$1"; echo "$? $(ls "$RUNS" | grep -c "^$1[.]")"; }
CLOUD_HOME=(["$P-31"]=1 ["$P-32"]=refused ["$P-33"]=begun ["$P-34"]=begun)
echo "here solve" >"$RUNS/$P-33.sid"; echo "0123 solve" >"$RUNS/$P-34.sid"
check "at its launch home's own starts" "1 0" "$(only "$P-31")"
check "one that was here to be refused does not" "0 0" "$(only "$P-32")"
check "a conversation here goes on" "1 1" "$(only "$P-33")"
check "one that was the cloud's does not, and its record goes" "0 0" "$(only "$P-34")"
check "a bag takes none of those here to be refused" "$P-31" "$(printf '%s\n' "$P-31" "$P-32" | cloud_unleased)"
rm -f "$RUNS/$P-33.sid"
echo "0123 solve" >"$d/s"
no_fix_here x "$d/s"; check "no run here mends hints written in the cloud" 0 "$?"
echo "here solve" >"$d/s"; no_fix_here x "$d/s"; check "one written here is mended here" 1 "$?"

# --- what rests ---
CLOUD_ASKING="$d/ask" CLOUD_ASK_PID=1 queue=(done "$P-31" "$P-32" "$P-33") at=1
printf '%s\n' "own 0" "$P-32 resting" "$P-33" >"$d/ask.out"; echo 0 >"$d/ask.rc"
cloud_answered >/dev/null
check "one that rests leaves the queue" "$P-31 $P-33" "${queue[*]:$at}"

# --- the cloud's width ---
extra() { cloud_width; cat "$CLOUD_DIR/extra"; }
CLOUD_GATE=1 CLOUD_HOME=(["$P-33"]=1 ["$P-32"]=refused) queue=(done "$P-31" "$P-32" "$P-33") at=1
( cloud_out() { echo "${OUT:-0}"; }
  echo "2 1" >"$CLOUD_DIR/batches"; rm -f "$CLOUD_DIR/extra"
  CLOUD_HOME=(["$P-31"]=1) queue=(done "$P-31") at=1
  for n in {1..20}; do queue+=("x-$n"); done
  check "what the quota allows beyond the setting is batches more" 1 "$(wide=1 WIDE_PACE=18 LIVE=0 extra)"   # 3 batches of 6 runs
  cloud_want; check "which the lane counts" 3 "$CLOUD_WANT"
  check "a width of this machine's holds none of them back" 1 "$(wide=0 WIDE_PACE=18 LIVE=0 extra)"
  check "less what runs here" 0 "$(wide=9 WIDE_PACE=18 LIVE=6 extra)"
  check "at most twice the setting, however far behind" 2 "$(wide=1 WIDE_PACE=1396 LIVE=0 extra)"
  queue=(done "x-1" "x-2" "x-3") 
  check "no more than the queue fills" 1 "$(wide=1 WIDE_PACE=1396 LIVE=0 extra)"
  check "with those out counted" 2 "$(OUT=2 wide=1 WIDE_PACE=1396 LIVE=0 extra)"
  check "none while the quota allows no run" 0 "$(wide=0 WIDE_PACE=0 LIVE=0 extra)"
  check "nor before it is known what is home's" 0 "$(wide=1 WIDE_PACE=1396 LIVE=0 CLOUD_GATE="" extra)"
  [ "$fails" -eq 0 ] ) || fails=$((fails + 1))
echo 0 >"$CLOUD_DIR/batches"; echo 3 >"$CLOUD_DIR/extra"
cloud_want; check "nor with the setting at 0" 0 "$CLOUD_WANT"
queue=(done "$P-31" "$P-32") at=1
check "then any puzzle starts here" "0 $P-31 $P-32" "$(next)"
cloud_only "$P-32"; check "at its launch too" 1 "$?"
wide=1
# --- the page pictures ---
( python3() {
    case "$2" in
      cut) cat >"$d/cut"; return "${CUT_RC:-0}" ;;
      posts) cat >"$d/posts"; echo "$P-31"; return "${POSTS_RC:-0}" ;;
    esac
  }
  worker_commit_posts() { echo "$*" >>"$d/filed"; }
  alert() { echo "$*" >>"$d/alerts"; }
  CLOUD_READY_US=0 CLOUD_POSTS_PID="" CLOUD_CUT_PID=""
  cloud_pick() { :; }
  CLOUD_RUN_WIDTH=8 CLOUD_MOST=2 CLOUD_SIZE=40   # else asked of the python3 above, which says nothing
  echo "1 2" >"$CLOUD_DIR/batches"; rm -f "$CLOUD_DIR/extra"
  cloud_tick 0 >/dev/null; wait "$CLOUD_POSTS_PID"
  check "with none lent nothing is cut" no "$([ -e "$d/cut" ] && echo yes || echo no)"
  check "the answers cached posts give are filed for what is queued" "$P-31 $P-32" "$(xargs <"$d/posts")"
  check "and committed" "$P-31" "$(cat "$d/filed")"
  CLOUD_READY_US=0
  echo all >"$CLOUD_DIR/pictures"
  cloud_tick 0 >/dev/null; wait "$CLOUD_POSTS_PID" "$CLOUD_CUT_PID"
  check "those of what is queued are cut beside the pool" "$P-31 $P-32" "$(xargs <"$d/cut")"
  check "all well, nothing is said" no "$([ -e "$d/alerts" ] && echo yes || echo no)"
  POSTS_RC=1 cloud_posts "$P-31"; CUT_RC=1 cloud_cut "$P-31"
  check "a step that fails is said" 2 "$(wc -l <"$d/alerts" | xargs)"
  rm "$d/posts" "$d/cut"; sleep 60 & CLOUD_CUT_PID=$!
  CLOUD_READY_US=0
  cloud_ready "$P-31"; wait "$CLOUD_POSTS_PID"
  check "a slow cut holds up no answers, and no second one starts" "yes no" \
    "$([ -e "$d/posts" ] && echo yes || echo no) $([ -e "$d/cut" ] && echo yes || echo no)"
  kill "$CLOUD_CUT_PID"
  [ "$fails" -eq 0 ] ) || fails=$((fails + 1))
rm -f "$CLOUD_DIR/pictures"; echo 0 >"$CLOUD_DIR/batches"; echo 3 >"$CLOUD_DIR/extra"
# --- published by a runner-----------------------------------------------------------
worker_settle_clean() { [ $# -eq 0 ] || echo "settled $*${WORKER_COMMITTED_IDS:+, noted}" >>"$d/calls"; }
: >"$d/calls"
printf '%s\n' "$P-7" "$P-9 reopened" "$P-8" >"$CLOUD_DIR/published"
WORKER_COMMITTED_IDS="$d/noted"
cloud_tick 1 >/dev/null; cloud_tick 0 >/dev/null
unset WORKER_COMMITTED_IDS
check "what a runner published is settled here, once, one sent back to be solved not noted as finished" \
  "settled $P-7 $P-8, noted"$'\n'"settled $P-9" "$(cat "$d/calls")"
echo "9999999999 landed" >"$CLOUD_DIR/lease/$P-42"
echo "9999999999 batch-z" >"$CLOUD_DIR/lease/$P-43"
queue=(done "$P-41" "$P-42" "$P-43") at=1
cloud_tick 0 >/dev/null
check "one a runner published leaves the queue, one a batch holds stays" "done $P-41 $P-43" "${queue[*]}"
queue=(done "$P-42") at=1
cloud_tick 0 >/dev/null
check "a queue of nothing else is emptied" "done" "${queue[*]}"
rm -f "$CLOUD_DIR/lease/$P-42" "$CLOUD_DIR/lease/$P-43"

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
