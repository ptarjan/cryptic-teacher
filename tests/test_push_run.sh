#!/bin/bash
# When a daily unit cannot rebase, does everything that merges still land, does a dropped copy wait for the credit
# that did not, and does the unit say it is unfinished?
#
# 12-27: the canberra-reprints unit's 21 originals conflicted on one clue. Only its last commit was pushed, it ended
# rc=0, and the salvage then published the six drops without the commit that credited them: their hints were gone.
#
#     bash tests/test_push_run.sh
#
# unit_publish is READ OUT of tools/daily_update.sh, so the thing under test is the thing that runs.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
. "$ROOT/tests/_check.sh"
check() { got_want "$@"; }

export PUSH_BATCH_SECS=0 PUSH_BATCH_FLUSHER=0
unset PUSH_NOW
fn=$(awk '/^unit_publish\(\) \{$/,/^\}$/' "$ROOT/tools/daily_update.sh")
[ -n "$fn" ] || { echo "FAIL: unit_publish is no longer where this test reads it from"; exit 1; }
tmp="$(mktemp -d)"
trap '[ -n "${KEEP_TMP:-}" ] && echo "kept $tmp" || rm -rf "$tmp"' EXIT
cd "$tmp" || exit 1
ident() { git config user.email nobody@example.com; git config user.name test; }
T=puzzles/times/1969 C=puzzles/canberra/1970
puzzle() {  # puzzle <path> <clue> [<credited canberra number>]
  local credit=""
  [ -n "${3:-}" ] && credit="{\"series\": \"canberra\", \"number\": $3}"
  printf '{\n"id": "%s",\n"source": {"reprintedIn": [%s]},\n\n\n\n"clue": "%s"\n}\n' "$(basename "$1" .json)" "$credit" "$2" >"$1"
}
git init -q --bare -b master origin.git
git clone -q origin.git seed 2>/dev/null && cd seed && ident || exit 1
mkdir -p tools/data "$T" "$C"
cp "$ROOT/tools/push_puzzle_commit.sh" "$ROOT/tools/index_lock.sh" "$ROOT/tools/push_store.sh" "$ROOT/tools/same_history.sh" "$ROOT/tools/clobber_guard.py" "$ROOT/tools/gitio.py" \
  "$ROOT/tools/drop_credit.py" "$ROOT/tools/already_landed.py" "$ROOT/tools/reapply_annotation.py" "$ROOT/tools/resolve_promotion_conflict.py" \
  "$ROOT/tools/json_merge.py" "$ROOT/tools/puzzle_schema.py" "$ROOT/tools/yield_cpu.sh" tools/
cp "$ROOT/tools/data/puzzle.schema.json" tools/data/
for n in 1 2; do puzzle "$T/times-$n.json" "clue $n"; puzzle "$C/canberra-70010$n.json" "copy $n"; done
puzzle "$T/times-3.json" "clue 3"
git add -A && git commit -qm base && git push -q origin master
cd ..

# run <name>: a unit's tree with its three commits (one batch of credits, two drops), and master moved on times-1.
run() {
  git --git-dir=origin.git update-ref refs/heads/master "$(git --git-dir=seed/.git rev-parse master)"
  rm -rf "$1" other && git clone -q origin.git "$1" && git clone -q origin.git other || exit 1
  (cd other && ident && puzzle "$T/times-1.json" "clue one, re-read" && git commit -qam "Re-read times-1" && git push -q origin master)
  cd "$1" && ident || exit 1
  puzzle "$T/times-1.json" "clue one, from the copy" 700101
  puzzle "$T/times-2.json" "clue 2" 700102
  puzzle "$T/times-3.json" "clue three"
  git commit -qam "Update 3 puzzles"
  git rm -q "$C/canberra-700101.json" && git commit -qm "Drop canberra-700101"
  git rm -q "$C/canberra-700102.json" && git commit -qm "Drop canberra-700102"
}
on_master() { git show "origin/master:$1" 2>/dev/null; }
landed() {  # landed <label>
  git fetch -q origin master
  check "$1: the puzzles beside the conflict land" \
    "$(on_master $T/times-2.json | grep -c '"number": 700102') $(on_master $T/times-3.json | grep -c 'clue three')" "1 1"
  check "$1: the conflicted puzzle stays master's" "$(on_master $T/times-1.json | grep -c 'clue one, re-read')" "1"
  check "$1: the drop whose credit landed goes" "$(on_master $C/canberra-700102.json | grep -c .)" "0"
  check "$1: the drop whose credit was conflicted waits" "$(on_master $C/canberra-700101.json | grep -c 'copy 1')" "1"
  check "$1: no conflict marker on master" "$(git grep -c '^<<<<<<< ' origin/master -- puzzles | wc -l | tr -d ' ')" "0"
}

eval "$fn"
push_race_retry() { "$1"; }
push_or_raced() { git push -q origin HEAD:master; }
rebuild_generated_conflicts() { return 1; }
alert() { echo "ALERT: $*"; }

run unit
unit_publish canberra-reprints >../unit.log 2>&1
check "the unit is unfinished" "$?" "1"
check "and says so" "$(grep -c '^unit canberra-reprints unfinished' ../unit.log)" "1"
check "no rebase left running" "$(git status --porcelain --untracked-files=no)" ""
check "no marker left in the tree" "$(grep -rl '^<<<<<<< ' puzzles | wc -l | tr -d ' ')" "0"
landed unit
# The next tree reset salvages what is still unpublished, commit by commit: the drop is held there too.
tools/push_puzzle_commit.sh HEAD~1 >../again.log 2>&1
check "pushing the held drop again is a conflict" "$?" "3"
git fetch -q origin master
check "and it stays" "$(on_master $C/canberra-700101.json | grep -c 'copy 1')" "1"
cd ..

# The same while the commits wait in a batch: the credit is replayed without times-1, so its drop never joins.
run batch
date +%s >"$(git rev-parse --git-common-dir)/push_batch.last"
PUSH_BATCH_SECS=300 tools/push_puzzle_commit.sh --run >../batch.log 2>&1
check "batch: --run reports what it left out" "$?" "3"
PUSH_NOW=1 tools/push_puzzle_commit.sh --flush >>../batch.log 2>&1
landed batch
cd ..

# A clean run is a finished one.
run clean
git fetch -q origin master && git reset -q --hard origin/master
puzzle "$T/times-3.json" "clue three" && git commit -qam "Update times-3"
unit_publish canberra-reprints >../clean.log 2>&1
check "a unit whose push lands ends clean" "$?" "0"
cd ..

[ "$fails" -eq 0 ] || { tail -30 "$tmp/unit.log" "$tmp/batch.log"; echo "push run: $fails check(s) failed"; exit 1; }
echo "push run: all checks passed"
