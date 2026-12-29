#!/bin/bash
# Does tools/unit_queue.py run a queue as small units? A fake queue's tick
# starts each due unit detached and returns at once; a unit that runs past its
# limit is killed and recorded as 124 and alerted; a failure waits out its
# retry; a unit that ended well is not due again until its cadence; `cls`
# caps how many of a kind run at once; a running unit is never started twice;
# `after` holds a unit back while what it names is due or running; `trigger`
# makes one due when what it names ended well since; one that reports backlog
# left (backlog_left) runs again at the next tick, despite its cadence. Then a queue with tree
# slots: each unit runs in its own worktree (tools/nightly_worktree.sh, CT_JOB),
# two units in two trees at once, and a third waits for a tree.
#
#     bash tests/test_unit_queue.sh
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
# A unit still dying, or a git it started (whose command line may not name $tmp), can
# write into the tree while rm walks it: try again, and never fail the test over it.
cleanup() {
  for _ in 1 2 3 4 5; do
    pkill -KILL -f "$tmp/" 2>/dev/null || true
    rm -rf "$tmp" 2>/dev/null && return 0
    sleep 0.5
  done
  return 0
}
trap cleanup EXIT
export UNIT_QUEUE_STATE="$tmp/state" UNIT_QUEUE_PATH="$tmp/q" CT_MAIN_CHECKOUT="$tmp/main"
export UNIT_QUEUE_ALERT="$tmp/q/alert.sh"
# No household memory gate, except in the section that fakes one.
export CT_HOUSEHOLD_DIR="$tmp/no-household"
mkdir -p "$tmp/q" "$tmp/main"
cat >"$tmp/q/alert.sh" <<'SH'
#!/bin/sh
echo "$1" >>"$(dirname "$0")/alerts"
SH
chmod +x "$tmp/q/alert.sh"
cat >"$tmp/q/fake_units.py" <<'PY'
import os
from unit_queue import Unit
LOG = "fake.log"
LIMITS = {"one": 1}
D = os.path.dirname(__file__)
def sh(key, cmd, **kw):
    return Unit(key=key, argv=["sh", "-c", cmd], **kw)
def plan(ledger, now):
    return [
        sh("ok", f"echo ran $(nice) >>{D}/ok.runs", timeout=30, every=3600),
        sh("fail", "echo boom; exit 2", timeout=30, every=60),
        sh("slow", "sleep 30", timeout=2, every=3600),
        sh("a", f"echo a >>{D}/one.runs; sleep 8", timeout=30, cls="one"),
        sh("b", f"echo b >>{D}/one.runs; sleep 1", timeout=30, cls="one"),
        sh("late", f"echo late >>{D}/late.runs", timeout=30, after=("ok",), trigger=("ok",)),
        sh("drain", f"[ -e {D}/drain.runs ] || : >\"$UNIT_MORE\"; echo run >>{D}/drain.runs",
           timeout=30, every=3600),
    ]
PY
# This host's own load must not gate the ticks under test: a CI shard runs
# smoke tests beside this one and can leave under a unit's 600 MB free.
printf 'MemAvailable:   67108864 kB\n' >"$tmp/meminfo"
printf 'some avg10=0.00 avg60=0.00 avg300=0.00 total=0\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=0\n' >"$tmp/psi"
export CT_LOAD_PER_CORE=1e9 CT_MEM_FLOOR=1 CT_BURN_STATE="$tmp/no-burn" CT_MEMINFO="$tmp/meminfo" CT_PSI_PATH="$tmp/psi"
q() { python3 tools/unit_queue.py "$@"; }
UNIT_MORE="$tmp/more" python3 -c 'import sys; sys.path.insert(0, "tools"); import unit_queue; unit_queue.backlog_left()'
[ -e "$tmp/more" ] || { echo "FAIL: backlog_left() did not mark \$UNIT_MORE"; exit 1; }
fail() { echo "FAIL: $*"; echo "--- log:"; cat "$tmp/main/fake.log" 2>/dev/null; exit 1; }
ended() { python3 - "$1" <<'PY'
import sys
sys.path.insert(0, "tools")
import unit_queue as u
u.LOAD_READER = lambda: 0.0  # this host's load must not gate the tests' starts
e = u.Ledger("fake").last_end.get(sys.argv[1])
print("" if e is None else e["rc"])
PY
}
wait_end() {  # wait_end <key> <rc>
  for _ in $(seq 200); do [ "$(ended "$1")" = "$2" ] && return 0; sleep 0.2; done
  fail "$1 did not end with rc $2 (got '$(ended "$1")')"
}

t0=$(date +%s)
out=$(q tick fake)
[ $(($(date +%s) - t0)) -le 5 ] || fail "the tick waited for its units"
grep -q "start ok" <<<"$out" || fail "ok was not started: $out"
grep -q "start a" <<<"$out" || fail "a was not started: $out"
grep -q "start b" <<<"$out" && fail "b started beside a although cls one allows one: $out"
grep -q "start late" <<<"$out" && fail "late started while ok, which it is after, was due: $out"
wait_end ok 0
grep -qx "ran 19" "$tmp/q/ok.runs" || fail "a unit did not run at nice 19: $(cat "$tmp/q/ok.runs")"
wait_end fail 2
wait_end drain 0
wait_end slow 124
grep -q "slow" "$tmp/q/alerts" || fail "the overrun was not alerted"
grep -q "^\[fail\] boom" "$tmp/main/fake.log" || fail "a unit's output is not in the log under its key"

out=$(q tick fake)
grep -qE "start (ok|fail|slow)" <<<"$out" && fail "a unit ran again before its cadence or retry: $out"
grep -q "start a" <<<"$out" && fail "a was started twice: $out"
grep -q "start b" <<<"$out" && fail "b started while a holds cls one: $out"
grep -q "start late" <<<"$out" || fail "late was not started once ok ended well: $out"
grep -q "start drain (backlog left)" <<<"$out" || fail "drain left backlog but was not started again: $out"
wait_end a 0
wait_end late 0
out=$(q tick fake)
grep -q "start b" <<<"$out" || fail "b was not started once a ended: $out"
grep -q "start late" <<<"$out" && fail "late ran again with no new ok: $out"
wait_end b 0
for _ in $(seq 200); do [ "$(wc -l <"$tmp/q/drain.runs")" = 2 ] && break; sleep 0.2; done
wait_end drain 0
out=$(q tick fake)
grep -q "start drain" <<<"$out" && fail "drain ran again with its backlog done: $out"
[ "$(wc -l <"$tmp/q/drain.runs")" = 2 ] || fail "drain ran $(wc -l <"$tmp/q/drain.runs") times, not twice"
[ "$(wc -l <"$tmp/q/ok.runs")" = 1 ] || fail "ok ran $(wc -l <"$tmp/q/ok.runs") times"
st=$(q status fake)
grep -q "fail .*1 failures in a row" <<<"$st" || fail "status does not show the failure: $st"
# The batch hold (tools/batch_hold.py): a queue's HOLD_CLS units start nothing
# while the file exists, say so once, and the others still start.
cat >"$tmp/q/held_units.py" <<'PY'
import os
from unit_queue import Unit
LOG = "held.log"
LIMITS = {}
HOLD_CLS = ("heavy",)
D = os.path.dirname(__file__)
def plan(ledger, now):
    return [Unit(key=k, argv=["sh", "-c", f"echo {k} >>{D}/held.runs"], timeout=30, cls=c, every=3600)
            for k, c in (("big", "heavy"), ("small", ""))]
PY
export CT_PRERESET_PAUSE="$tmp/hold/prereset.pause"
mkdir -p "$tmp/hold" && touch "$CT_PRERESET_PAUSE"
out=$(q tick held)
grep -q "start small" <<<"$out" || fail "a cheap unit did not start under the hold: $out"
grep -q "start big" <<<"$out" && fail "a heavy unit started under the hold: $out"
grep -q "batch hold since" <<<"$out" || fail "the hold was not announced: $out"
out=$(q tick held)
grep -q "batch hold since" <<<"$out" && fail "the hold was announced twice: $out"
rm "$CT_PRERESET_PAUSE"
out=$(q tick held)
grep -q "start big" <<<"$out" || fail "a heavy unit did not start once the hold was gone: $out"
# The usage hold (the burn's alone) sets a future date and stops no unit here.
rm -f "$tmp/q/held.runs"
python3 tools/batch_hold.py usage "2099-01-01 00:00" >/dev/null || fail "the usage hold was not set"
[ "$(cat "$tmp/hold/usage.hold")" -gt 4070900000 ] || fail "the usage hold does not run to its date"
python3 tools/batch_hold.py usage "2020-01-01 00:00" 2>/dev/null && fail "a past usage hold was accepted"
out=$(UNIT_QUEUE_STATE="$tmp/usage-state" q tick held)
grep -q "start big" <<<"$out" || fail "the usage hold stopped a daily unit: $out"
unset CT_PRERESET_PAUSE
# Outside the machine's hours (small_footprint_hours) what the queue names waits, and the line says how much.
echo 'waits_for_hours = lambda unit: unit.cls == "heavy"' >>"$tmp/q/held_units.py"
shut="$(TZ=America/Edmonton date -d '+2 hours' +%H:%M)-$(TZ=America/Edmonton date -d '+4 hours' +%H:%M)"
out=$(CT_SMALL_FOOTPRINT=1 CT_SMALL_FOOTPRINT_HOURS="$shut" UNIT_QUEUE_STATE="$tmp/hours-state" q tick held)
grep -q "start small" <<<"$out" || fail "a cheap unit did not start outside the hours: $out"
grep -q "start big" <<<"$out" && fail "a heavy unit started outside the hours: $out"
grep -q "1 due waiting for this machine's hours" <<<"$out" || fail "the held unit was not said: $out"
out=$(CT_SMALL_FOOTPRINT=1 CT_SMALL_FOOTPRINT_HOURS="00:00-24:00" UNIT_QUEUE_STATE="$tmp/hours-state" q tick held)
grep -q "start big" <<<"$out" || fail "a heavy unit did not start in the hours: $out"
# The household's memory gate (job_after.py space): a long unit waits for it in
# its own process, before its clock; a short one does not.
mkdir -p "$tmp/household/tools"
cat >"$tmp/household/tools/job_after.py" <<'PY'
import os, sys, time
assert sys.argv[1:] == ["space"]
free = os.environ["FAKE_FREE"]
if not os.path.exists(free):
    print("queued behind this room's other work: test", file=sys.stderr, flush=True)
    while not os.path.exists(free):
        time.sleep(0.2)
PY
cat >"$tmp/q/mem_units.py" <<'PY'
import os
from unit_queue import SHORT_UNIT, Unit
LOG = "mem.log"
LIMITS = {"one": 1}
HOLD_CLS = ("one",)
D = os.path.dirname(__file__)
def plan(ledger, now):
    return [Unit(key=k, argv=["sh", "-c", f"echo $CT_UNIT_DEADLINE >>{D}/{k}.runs"], timeout=t, cls=c, every=3600)
            for k, t, c in (("long", SHORT_UNIT + 1, "one"), ("long2", SHORT_UNIT + 1, "one"), ("short", 30, ""))]
PY
export CT_HOUSEHOLD_DIR="$tmp/household" FAKE_FREE="$tmp/free" CT_PRERESET_PAUSE="$tmp/hold/prereset.pause"
# The pid of `long` while it waits for memory, else nothing.
waiting_pid() { python3 -c 'import sys; sys.path.insert(0, "tools"); import unit_queue as u; print(u.Ledger("mem").waiting_units().get("long", {}).get("pid", ""))'; }
wait_waiting() {
  for _ in $(seq 200); do pid=$(waiting_pid); [ -n "$pid" ] && return 0; sleep 0.2; done
  cat "$tmp/main/mem.log"; fail "long never waited for memory"
}
wait_gone() {  # the unit's lock is free again
  for _ in $(seq 200); do q running mem long || return 0; sleep 0.2; done
  cat "$tmp/main/mem.log"; fail "long still holds its lock"
}
rows() { grep -c "\"key\": \"long\", \"event\": \"$1\"" "$UNIT_QUEUE_STATE/mem.jsonl" || true; }
out=$(q tick mem)
grep -q "start long " <<<"$out" && grep -q "start short" <<<"$out" || fail "long and short were not started: $out"
grep -q "start long2" <<<"$out" && fail "long2 started beside long although cls one allows one: $out"
wait_waiting
for _ in $(seq 200); do [ -s "$tmp/q/short.runs" ] && break; sleep 0.2; done
[ -s "$tmp/q/short.runs" ] || fail "a short unit waited for memory"
[ ! -e "$tmp/q/long.runs" ] && [ "$(rows start)" = 0 ] || fail "long started while memory was short"
grep -q "long .*waiting for memory" <<<"$(q status mem)" || fail "status does not show the wait"
out=$(q tick mem)
grep -q "start long" <<<"$out" && fail "a unit was started while one of its class waits: $out"
grep -q "1 waiting for memory (long)" <<<"$out" || fail "the waiting unit was not said: $out"
python3 -c 'import sys; sys.path.insert(0, "tools"); import unit_queue as u; sys.exit(u.Ledger("mem").started_since("long", 0) != 1)' \
  || fail "a waiting unit is missing from the queue's budget count"
# The gate's own line in the log says the runner is inside its wait.
for _ in $(seq 200); do grep -q "\[long\] queued behind" "$tmp/main/mem.log" && break; sleep 0.2; done
# A TERM while it waits ends it with no start or end row, and it is due again.
kill -TERM "$pid"
wait_gone
[ "$(rows start)$(rows end)" = 00 ] || fail "a unit stopped while waiting left a start or end row"
grep -q "^.* \[long\] stopped while waiting for memory" "$tmp/main/mem.log" || fail "the stop was not logged"
out=$(q tick mem)
grep -q "start long " <<<"$out" || fail "a unit stopped while waiting was not due again: $out"
wait_waiting
# A batch hold that begins during the wait still holds it.
mkdir -p "$tmp/hold" && touch "$CT_PRERESET_PAUSE" "$FAKE_FREE"
wait_gone
[ ! -e "$tmp/q/long.runs" ] || fail "a unit started under a batch hold that began while it waited"
rm "$CT_PRERESET_PAUSE" "$FAKE_FREE"
# The wait counts against neither the start row's time nor the soft deadline.
out=$(q tick mem)
grep -q "start long " <<<"$out" || fail "long was not started once the hold was gone: $out"
wait_waiting
sleep 2
freed=$(date +%s)
touch "$FAKE_FREE"
for _ in $(seq 200); do [ "$(rows end)" = 1 ] && break; sleep 0.2; done
python3 - "$UNIT_QUEUE_STATE/mem.jsonl" "$tmp/q/long.runs" "$freed" <<'PY' || fail "the wait was counted against the unit's clock"
import json, sys
sys.path.insert(0, "tools")
import budget, unit_queue
start = [r for r in map(json.loads, open(sys.argv[1])) if r["key"] == "long" and r["event"] == "start"][0]
freed = int(sys.argv[3])
assert start["at"] >= freed, (start["at"], freed)
assert int(open(sys.argv[2]).read()) >= freed + budget.SHARE * (unit_queue.SHORT_UNIT + 1) - 1
PY
unset CT_PRERESET_PAUSE FAKE_FREE
export CT_HOUSEHOLD_DIR="$tmp/no-household"
# Tree slots, in a scratch repo: the units run tools/nightly_worktree.sh as
# the real ones do.
export HOME="$tmp/home" CT_WORKTREE_ROOT="$tmp/trees" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
mkdir -p "$HOME"
git config --global init.defaultBranch master
git init -q --bare "$tmp/origin.git"
git clone -q "$tmp/origin.git" "$tmp/repo" 2>/dev/null
mkdir -p "$tmp/repo/tools"
cp tools/nightly_worktree.sh tools/index_lock.sh tools/same_history.sh tools/unstage_unparsable.sh tools/commit_puzzles.sh tools/drop_clues_only_twin.py tools/commit_subject.py tools/renamed_ids.py tools/gitlog_cache.py tools/gitio.py tools/unit_queue.py tools/footprint.py tools/local_config.py tools/mem_gate.py tools/unit_more.py tools/batch_hold.py tools/json_merge.py tools/puzzle_schema.py "$tmp/repo/tools/"
mkdir -p "$tmp/repo/tools/data" && cp tools/data/puzzle.schema.json "$tmp/repo/tools/data/"
echo 'alert() { echo "$*" >>"$HOME/alerts"; }' >"$tmp/repo/tools/alert.sh"
cat >"$tmp/repo/tools/slotjob.sh" <<'SH'
#!/bin/bash
CT_GENERATED=none
. "$(dirname "$0")/../tools/nightly_worktree.sh"
cd "$(dirname "$0")/.." || exit 1
echo "in $(basename "$PWD") main $(basename "$CT_MAIN_CHECKOUT") job $(printenv CT_JOB || echo unset)"
sleep 2
SH
git -C "$tmp/repo" add -A && git -C "$tmp/repo" commit -qm init && git -C "$tmp/repo" push -q origin master 2>/dev/null
cat >"$tmp/q/slots_units.py" <<'PY'
import os
from unit_queue import Unit
LOG = "slots.log"
LIMITS = {}
SLOTS = 2
TREE = "slot"
TOOLS_SLOTS = 1
TOOLS_TREE = "small"
def unit(key, **kw):
    job = os.path.join(os.environ["CT_MAIN_CHECKOUT"], "tools", "slotjob.sh")
    return Unit(key=key, argv=["bash", job], timeout=60, **kw)
def plan(ledger, now):
    return [unit(k, light=k == "u4", tools_only=k == "u4") for k in ("u1", "u2", "u3", "u4")]
PY
export CT_MAIN_CHECKOUT="$tmp/repo"
out=$(q tick slots)
grep -q "start u1" <<<"$out" && grep -q "start u2" <<<"$out" || fail "two slots did not start two units: $out"
grep -q "start u3" <<<"$out" && fail "a third unit started with both trees taken: $out"
grep -q "start u4" <<<"$out" || fail "a unit of tools/ alone waited for a whole tree: $out"
log="$tmp/repo/slots.log"
# `running` is what the burn asks before buying a puzzle the nightly has in flight.
# The tick returns before the unit it spawned has taken its lock, so wait for that.
for _ in $(seq 50); do q running slots u1 && break; sleep 0.1; done
q running slots u1 || fail "running: a unit holding its lock was said not to run"
q running slots u3 && fail "running: a unit that never started was said to run"
for _ in $(seq 600); do [ "$(grep -c 'end: rc=0' "$log" 2>/dev/null)" = 3 ] && break; sleep 0.2; done
[ "$(grep -c 'end: rc=0' "$log")" = 3 ] || { cat "$log"; fail "the slot units did not all end well"; }
grep -q "in small-1 main repo" "$log" || fail "u4 did not run in the tree of tools/ alone"
python3 - "$UNIT_QUEUE_STATE/slots.jsonl" <<'PY' || fail "a unit's memory or setup time is not in its end row, or not what it is charged"
import json, sys
sys.path.insert(0, "tools")
import mem_gate, unit_queue as u
ends = [r for r in map(json.loads, open(sys.argv[1])) if r["event"] == "end"]
assert all(r["peak"] > 0 and "setup" in r for r in ends), ends
class L: rows = [{"key": "k", "event": "end", "peak": 100}, {"key": "k", "event": "end", "peak": 800}]
unit = lambda **kw: u.Unit(key="k", argv=[], timeout=1, **kw)
assert u.memory_need(unit(), L) == 1000 << 20
assert u.memory_need(unit(cls="claude"), L) == mem_gate.UNIT
assert u.memory_need(unit(cls="claude", light=True), L) == 1000 << 20   # it starts no model itself: its own size
L.rows = L.rows[:1]
assert (u.memory_need(unit(), L), u.memory_need(unit(light=True), L)) == (mem_gate.UNIT, 125 << 20)
PY
q running slots u1 && fail "running: a unit that ended was said to run"
# The nightly leaves a new arrival to the burn that already has a run on it
# (tools/daily_update.sh, burn_has_in_flight): its log with no .rc yet.
eval "$(sed -n '/^burn_has_in_flight() {/,/^}/p' tools/daily_update.sh)"
declare -F burn_has_in_flight >/dev/null || fail "tools/daily_update.sh no longer defines burn_has_in_flight()"
bid="uqtest-$$"
trap 'rm -f /tmp/ct-prereset-$bid.*; cleanup' EXIT
burn_has_in_flight "$bid" && fail "burn_has_in_flight: a puzzle the burn never ran was said to be in flight"
: >"/tmp/ct-prereset-$bid.txt"
burn_has_in_flight "$bid" || fail "burn_has_in_flight: a run with a log and no status was said not to be in flight"
echo 0 >"/tmp/ct-prereset-$bid.rc"
burn_has_in_flight "$bid" && fail "burn_has_in_flight: a finished run was said to be in flight"
trees=$(grep -o "in slot-[12] main repo job unset" "$log" | sort -u | wc -l || true)
[ "$trees" = 2 ] || { cat "$log"; fail "the two units did not run in trees slot-1 and slot-2, each with the main checkout's state and CT_JOB kept from their children"; }
out=$(q tick slots)
grep -q "start u3" <<<"$out" || fail "u3 did not start once a tree was free: $out"
for _ in $(seq 600); do [ "$(grep -c 'end: rc=0' "$log")" = 4 ] && break; sleep 0.2; done
# By hand, a unit runs in a slot tree with its rows, not in a tree named for the script.
out=$(q hand slots byhand)
grep -qE "in slot-[12] main repo job unset" <<<"$out" || fail "a hand start did not run in a slot tree: $out"
grep -q '"key": *"byhand", *"event": *"end"' "$UNIT_QUEUE_STATE/slots.jsonl" || fail "a hand start left no end row"
# With every tree's lease taken it says nothing ran, and does not exit 0.
rc=0
out=$(flock "$tmp/repo/.slot-1.tree.lock" flock "$tmp/repo/.slot-2.tree.lock" python3 tools/unit_queue.py hand slots nofree 2>&1) || rc=$?
[ "$rc" = 75 ] && grep -q "NOTHING RAN" <<<"$out" || fail "a hand start with every tree busy exited $rc: $out"
echo "unit_queue: ok"
