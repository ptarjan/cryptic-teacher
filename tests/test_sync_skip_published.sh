#!/bin/bash
# The burn's sync (tools/prereset_backfill.sh sync_attempt + sync_tree), with
# runs in flight: publishing drops a commit whose puzzle origin/master already
# holds, and sets any other conflict aside and goes on; moving the tree brings origin's code in
# and keeps a run's uncommitted edit, going around it (code still moves) when
# origin changed the file that run is writing.
set -u
export PUSH_BATCH_SECS=0  # every push at once, not batched 5 min apart (tools/push_puzzle_commit.sh)
here=$(cd "$(dirname "$0")/../tools" && pwd)
REPO=${here%/tools}
. "$here/index_lock.sh"   # with_refs
eval "$(sed -n '/^sync_attempt() {/,/^}/p;/^publish_commits() {/,/^}/p;/^sync_tree() {/,/^}/p;/^json_unchanged() {/,/^}/p;/^shelve_code_edits() {/,/^}/p;/^sync_tree_around_dirty() {/,/^}/p;/^merge_edited_data() {/,/^}/p' "$here/prereset_backfill.sh")"
eval "$(sed -n '/^under_index_lock() {/,/^}/p' "$here/puzzle_worker.sh")"
alert() { echo "$*" >>"$t/alerts"; }
tools/push_puzzle_commit.sh() { bash "$here/push_puzzle_commit.sh" "$@" 2>/dev/null; }
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
export PRERESET_SHELF="$t/shelf"
export ALERT_ENV_FILE=/dev/null ALERT_STATE_DIR="$t/alert-state"   # the pusher's own alarms go nowhere
fail=0; check() { if eval "$2"; then echo "ok - $1"; else echo "FAIL - $1"; fail=1; fi; }
g() { git -c user.name=t -c user.email=t@t "$@"; }
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
git init -q --bare "$t/o.git"
g clone -q "$t/o.git" "$t/m" 2>/dev/null; cd "$t/m"
mkdir -p puzzles/x/1 tools; echo a > puzzles/x/1/p.json; echo a > puzzles/x/1/q.json
printf 'row0\n' > tools/t.py; echo v1 > tools/plan.py
g add -A; g commit -qm base; g push -q origin HEAD:master
g clone -q "$t/o.git" "$t/b"; cd "$t/b"; g checkout -q --detach

# A commit of the burn's whose puzzle origin already has, beside a side file
# that conflicts.
echo annotated > puzzles/x/1/p.json; printf 'row0\nrow1\n' > tools/t.py; g commit -qam burn
cd "$t/m"; echo annotated > puzzles/x/1/p.json; printf 'moved\n' > tools/t.py; echo v2 > tools/plan.py
g commit -qam master; g push -q origin HEAD:master
cd "$t/b"
# A run in flight writing q.json, which origin did not change.
echo inflight > puzzles/x/1/q.json
sync_attempt 2>/dev/null && sync_tree
check "published commit dropped, tree at origin/master" '[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ]'
check "origin's code change reached the tree" '[ "$(cat tools/plan.py)" = v2 ]'
check "the in-flight edit survives the sync" '[ "$(cat puzzles/x/1/q.json)" = inflight ]'

# A run in flight writing a file origin changed: the move refuses, touching nothing.
cd "$t/m"; g pull -q origin master 2>/dev/null; echo fixed > puzzles/x/1/q.json; echo v3 > tools/plan.py
g commit -qam fix; g push -q origin HEAD:master
cd "$t/b"; before=$(git rev-parse HEAD)
sync_attempt 2>/dev/null; rc=$?
check "nothing to publish succeeds" '[ "$rc" -eq 0 ]'
g reset -q --keep origin/master 2>/dev/null; rc=$?
check "plain reset --keep refuses over an in-flight file origin changed" '[ "$rc" -ne 0 ]'
sync_tree >"$t/out" 2>&1; rc=$?
check "the move still succeeds" '[ "$rc" -eq 0 ] && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ]'
check "origin's code reaches the tree despite the in-flight puzzle" '[ "$(cat tools/plan.py)" = v3 ]'
check "the run keeps its file, over origin's version" \
  '[ "$(cat puzzles/x/1/q.json)" = inflight ] && g diff --name-only HEAD | grep -qx puzzles/x/1/q.json'
check "the move names the path it went around" 'grep -q "puzzles/x/1/q.json" "$t/out"'
git checkout -q -- puzzles/x/1/q.json; sync_tree

# A run's NEW (untracked) puzzle that origin also adds: the move goes around it
# too, keeping the run's file (found by ls-files --others over the changed paths).
cd "$t/m"; g pull -q origin master 2>/dev/null; echo theirs > puzzles/x/1/n.json
g add puzzles/x/1/n.json; g commit -qm addn; g push -q origin HEAD:master
cd "$t/b"; echo inflight-new > puzzles/x/1/n.json
sync_tree >"$t/out" 2>&1; rc=$?
check "the move succeeds around an untracked file origin adds" '[ "$rc" -eq 0 ] && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ]'
check "the run keeps its untracked file" '[ "$(cat puzzles/x/1/n.json)" = inflight-new ]'
check "no unknown-option error" '! grep -qi "unknown option" "$t/out"'
git checkout -q -- puzzles/x/1/n.json; sync_tree

# A puzzle origin renamed, while the move goes around a run's file: the old file leaves the tree.
cd "$t/m"; g pull -q origin master 2>/dev/null; seq 40 > puzzles/x/1/old.json; g add -A; g commit -qm addold; g push -q origin HEAD:master
cd "$t/b"; g fetch -q; sync_tree
cd "$t/m"; g mv puzzles/x/1/old.json puzzles/x/1/new.json; echo theirs2 > puzzles/x/1/n.json; g commit -qam rename; g push -q origin HEAD:master
cd "$t/b"; echo inflight-2 > puzzles/x/1/n.json; g fetch -q; sync_tree >"$t/out" 2>&1
check "a renamed puzzle's old file does not stay behind" \
  '[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ] && grep -q "puzzles/x/1/n.json" "$t/out" && [ -e puzzles/x/1/new.json ] && [ ! -e puzzles/x/1/old.json ]'
git checkout -q -- puzzles/x/1/n.json; sync_tree

# An unpublished commit that conflicts is kept aside: the commit after it is published and the tree moves.
echo other > puzzles/x/1/p.json; printf 'mine\n' > tools/t.py; g commit -qam burn2; mine=$(git rev-parse HEAD)
echo after > puzzles/x/1/after.json; g add puzzles/x/1/after.json; g commit -qm burn3
cd "$t/m"; g pull -q origin master 2>/dev/null; echo theirs > puzzles/x/1/p.json; printf 'theirs\n' > tools/t.py
g commit -qam m2; g push -q origin HEAD:master
cd "$t/b"
sync_attempt 2>/dev/null && sync_tree 2>/dev/null; rc=$?
check "an unpublished conflict does not stop the sync" '[ "$rc" -eq 0 ] && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ]'
check "origin keeps its side and gets the commit after it" \
  '[ "$(git show origin/master:tools/t.py)" = theirs ] && [ "$(git show origin/master:puzzles/x/1/after.json)" = after ]'
check "the conflicting commit is kept" '[ "$(git rev-parse -q --verify "refs/push-batch/conflicts/$mine")" = "$mine" ]'
# A run's uncommitted edit to CODE origin also changed (genius-263's
# tools/hidden_messages.py, 10-13): the worker never commits code, so left in
# place it refuses every move. It is saved as a patch, put back, and alerted;
# a code edit origin did not touch, and a run's puzzle, are left alone.
g reset -q --hard origin/master
printf 'local fix\n' > tools/plan.py; printf 'local t\n' > tools/t.py; echo inflight2 > puzzles/x/1/q.json
cd "$t/m"; g pull -q origin master 2>/dev/null; echo v4 > tools/plan.py; g commit -qam v4; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master
sync_tree 2>/dev/null; rc=$?
check "a code edit origin changed no longer blocks the move" '[ "$rc" -eq 0 ] && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ]'
check "the tree takes origin's code" '[ "$(cat tools/plan.py)" = v4 ]'
check "the shelved edit is kept as a patch" 'grep -q "^+local fix" "$t"/shelf/*.patch'
check "and said out loud" 'grep -q "tools/plan.py" "$t/alerts"'
check "a code edit origin did not change stays" '[ "$(cat tools/t.py)" = "local t" ] && ! grep -q "local t" "$t"/shelf/*.patch'
check "the run's puzzle is untouched" '[ "$(cat puzzles/x/1/q.json)" = inflight2 ]'
# Nowhere to save it: nothing is put back and the move waits.
cd "$t/m"; g pull -q origin master 2>/dev/null; echo v5 > tools/plan.py; g commit -qam v5; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master; printf 'again\n' > tools/plan.py; before=$(git rev-parse HEAD)
PRERESET_SHELF=/dev/null/x sync_tree 2>/dev/null; rc=$?
check "an unsavable edit is kept and the move refused" '[ "$rc" -ne 0 ] && [ "$(cat tools/plan.py)" = again ] && [ "$(git rev-parse HEAD)" = "$before" ]'

# A JSON file rewritten in another layout (the compact backlog git stores
# indented) parses the same as HEAD: put back silently, no patch, no alert. A
# real change to JSON stays an edit.
git checkout -q -- tools/plan.py; rm -rf "$t/shelf" "$t/alerts"
printf '{\n "a": {"x": 1},\n "b": 2\n}\n' > tools/c.json; printf '{"k": 1}\n' > tools/d.json
cd "$t/m"; g pull -q origin master 2>/dev/null
printf '{\n "a": {"x": 1},\n "b": 2\n}\n' > tools/c.json; printf '{"k": 1}\n' > tools/d.json
g add tools/c.json tools/d.json; g commit -qm json; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master; g reset -q --hard origin/master
printf '{"a": {"x": 1}, "b": 2}\n' > tools/c.json; printf '{"k": 2}\n' > tools/d.json
shelve_code_edits 2>/dev/null
check "a layout-only JSON rewrite is put back as HEAD has it" 'git show HEAD:tools/c.json | cmp -s - tools/c.json'
check "and is neither shelved nor alerted" '[ ! -e "$t/shelf" ] && ! grep -q c.json "$t/alerts" 2>/dev/null'
check "a real JSON change is left alone" '[ "$(cat tools/d.json)" = "{\"k\": 2}" ]'

# The burn's own list files (the shape_reannotate shards, the source tables) are
# edited in the tree and shipped with the puzzle commit, so they are dirty at
# nearly every sync. Merged per row (tools/merge_held_rows.py) from the version
# HEAD had: a row origin added arrives; a row the burn settled stays settled; a
# row origin removed goes; a field both changed keeps the burn's value. That is for
# a puzzle whose file is still being written; any other puzzle's rows of the redo
# list are origin's (below).
rows() { printf '[\n'; local i=0 r; for r in "$@"; do [ $i -gt 0 ] && printf ',\n'; printf '%s' "$r"; i=1; done; printf '\n]\n'; }
ids_of() { python3 -c 'import json,sys; print(" ".join(r["id"].split("#")[1] for r in json.load(open(sys.argv[1]))))' "$1"; }
has() { case " $1 " in *" $2 "*) return 0;; esac; return 1; }
cd "$t/m"; g pull -q origin master 2>/dev/null
mkdir -p tools/data/shape_reannotate; cp "$here/json_merge.py" "$here/merge_held_rows.py" "$here/gitio.py" "$here/gitlog_cache.py" "$here/git_ancestry.py" tools/
# merge_held_rows.py takes the list's lock; the temp repo has no list code, so a no-op one.
printf 'import contextlib\n@contextlib.contextmanager\ndef locked():\n    yield\n' > tools/shape_queue.py
printf 'tools/data/shape_reannotate/*.json merge=json-keys\n' > .gitattributes
L=tools/data/shape_reannotate/x-00.json
rows '{"id": "x-1#1a", "reason": "r"}' '{"id": "x-1#2a", "reason": "r"}' '{"id": "x-1#3a", "reason": "r"}' \
  '{"id": "x-1#4a", "reason": "r"}' '{"id": "x-1#5a", "reason": "r"}' > $L
echo hinted > puzzles/x/1/x-1.json
g add -A; g commit -qm list; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master; g reset -q --hard origin/master
# The burn settles 2a, marks 4a tried, edits 5a's reason, adds 6a.
echo in-flight > puzzles/x/1/x-1.json
rows '{"id": "x-1#1a", "reason": "r"}' '{"id": "x-1#3a", "reason": "r"}' '{"id": "x-1#4a", "reason": "r", "tried": true}' \
  '{"id": "x-1#5a", "reason": "local"}' '{"id": "x-1#6a", "reason": "r"}' > $L
# Origin adds 7a, removes 3a, changes 4a's and 5a's reasons.
cd "$t/m"
rows '{"id": "x-1#1a", "reason": "r"}' '{"id": "x-1#2a", "reason": "r"}' '{"id": "x-1#4a", "reason": "new"}' \
  '{"id": "x-1#5a", "reason": "origin"}' '{"id": "x-1#7a", "reason": "r"}' > $L
g commit -qam "list moves"; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master
git reset -q --keep origin/master 2>/dev/null; rc=$?
check "the list, edited in the tree and changed by origin, refuses reset --keep" '[ "$rc" -ne 0 ]'
sync_tree >"$t/out" 2>&1; rc=$?
ids=$(ids_of $L)
check "the move succeeds" '[ "$rc" -eq 0 ] && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/master)" ]'
check "a row origin added arrives" 'has "$ids" 7a'
check "a row the burn settled stays settled" '! has "$ids" 2a'
check "a row origin removed is not kept" '! has "$ids" 3a'
check "the burn's own new row stays" 'has "$ids" 6a'
check "the burn's mark and origin's new reason of one row both land" \
  'grep -q "\"x-1#4a\", \"reason\": \"new\", \"tried\": true" $L'
check "a field both changed keeps the burn's value" 'grep -q "\"x-1#5a\", \"reason\": \"local\"" $L'
check "the merge stays the burn's own edit over origin's index" 'g diff --name-only HEAD | grep -qx "$L"'

# A copy that went stale while HEAD moved on (the old sync kept it whole): the
# tree is at origin, the file is days behind. Origin's rows come back; the one
# row the burn settled since stays settled.
cd "$t/m"; g pull -q origin master 2>/dev/null
rows '{"id": "x-1#1a", "reason": "r"}' '{"id": "x-1#2a", "reason": "r"}' '{"id": "x-1#4a", "reason": "new"}' \
  '{"id": "x-1#5a", "reason": "origin"}' '{"id": "x-1#7a", "reason": "r"}' '{"id": "x-1#8a", "reason": "r"}' '{"id": "x-1#9a", "reason": "r"}' > $L
g commit -qam "two more rows"; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master; g reset -q --hard origin/master
rows '{"id": "x-1#1a", "reason": "r"}' '{"id": "x-1#3a", "reason": "r"}' '{"id": "x-1#4a", "reason": "r", "tried": true}' \
  '{"id": "x-1#5a", "reason": "r"}' > $L
echo in-flight > puzzles/x/1/x-1.json
sync_tree >"$t/out" 2>&1; rc=$?
ids=$(ids_of $L)
check "a stale copy takes the rows origin added since" '[ "$rc" -eq 0 ] && has "$ids" 7a && has "$ids" 8a && has "$ids" 9a'
check "and the row settled since stays settled" '! has "$ids" 2a'
check "and the row origin removed since is gone" '! has "$ids" 3a'
check "and the burn's mark lands beside origin's new reason" 'grep -q "\"x-1#4a\", \"reason\": \"new\", \"tried\": true" $L'

# 12-05: redos the planner pins first were never taken. No run of theirs was in
# flight, yet the tree kept its own copy of their rows: a cause origin had released,
# a row queued again after the tree dropped it, a shard the tree had emptied.
cd "$t/m"; g pull -q origin master 2>/dev/null
I=tools/data/shape_reannotate/y-00.json E=tools/data/shape_reannotate/z-00.json
rows '{"id": "y-1#1a", "reason": "r"}' '{"id": "y-1#2a", "reason": "r"}' '{"id": "x-1#1a", "reason": "r"}' > $I
rows '{"id": "z-1#1a", "reason": "r"}' > $E
g add -A; g commit -qm idle; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master; g reset -q --hard origin/master
echo in-flight > puzzles/x/1/x-1.json
rows '{"id": "y-1#1a", "reason": "r", "cause": "stuck"}' '{"id": "x-1#1a", "reason": "r", "tried": true}' > $I
rm -f $E; rows '{"id": "w-1#1a", "reason": "r"}' > tools/data/shape_reannotate/w-00.json
sync_tree >"$t/out" 2>&1; rc=$?
check "an idle puzzle's released row loses the tree's cause" '[ "$rc" -eq 0 ] && grep -q "\"y-1#1a\", \"reason\": \"r\"}" $I'
check "an idle puzzle's row the tree lacks comes back" 'has "$(ids_of $I)" 2a'
check "a puzzle being written keeps its mark in the same shard" 'grep -q "\"x-1#1a\", \"reason\": \"r\", \"tried\": true" $I'
check "a shard the tree emptied comes back" 'cmp -s $E <(git show HEAD:$E)'
check "a shard origin does not have goes" '[ ! -e tools/data/shape_reannotate/w-00.json ]'

# 12-05 06:54: a bag run was filing four 'clue joined to its continuation light' redos
# (ftcryptic-7074 26d, independent-8911 27d, times-3554 7d, times-4691 13a) when the sync
# moved the tree. Each run had settled its row, but the rows were that day's, and an older
# version of the shard held every row the tree did and lacked them: it was taken for the
# version the tree grew from, so the settled rows read as rows origin had added, and came
# back. The site kept hiding the new hints and the burn redid them again.
cd "$t/m"; g pull -q origin master 2>/dev/null
V=tools/data/shape_reannotate/v-00.json
echo hinted > puzzles/x/1/v-1.json
rows '{"id": "v-1#1a", "reason": "r"}' '{"id": "v-2#1a", "reason": "r"}' > $V
g add -A; g commit -qm "v list, old"; g push -q origin HEAD:master
rows '{"id": "v-1#1a", "reason": "r"}' '{"id": "v-1#26d", "reason": "clue joined to its continuation light: hint read the first light alone"}' \
  '{"id": "v-2#1a", "reason": "r"}' '{"id": "v-1#27d", "reason": "clue joined to its continuation light: hint read the first light alone"}' > $V
g commit -qam "joined rows queued"; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master; g reset -q --hard origin/master
echo in-flight > puzzles/x/1/v-1.json
rows '{"id": "v-1#1a", "reason": "r"}' '{"id": "v-2#1a", "reason": "r"}' > $V
cd "$t/m"; rows '{"id": "v-1#1a", "reason": "r"}' '{"id": "v-1#26d", "reason": "clue joined to its continuation light: hint read the first light alone"}' \
  '{"id": "v-2#1a", "reason": "r"}' '{"id": "v-1#27d", "reason": "clue joined to its continuation light: hint read the first light alone"}' '{"id": "v-2#2a", "reason": "r"}' > $V
g commit -qam "another row"; g push -q origin HEAD:master
cd "$t/b"; git fetch -q origin master
sync_tree >"$t/out" 2>&1; rc=$?
ids=$(ids_of $V)
check "the tree's run settled two rows of its puzzle: they stay settled" '[ "$rc" -eq 0 ] && ! has "$ids" 26d && ! has "$ids" 27d'
check "and a row origin added meanwhile still arrives" 'has "$ids" 2a'

# 12-09: each sync offered every commit the waiting batch held to the pusher again, a fetch from
# GitHub each, so a reload with 57 held stood still for over a minute.
cd "$t/b"; git fetch -q origin master; g reset -q --hard origin/master
export PUSH_BATCH_SECS=3600 PUSH_BATCH_FLUSHER=0
date +%s >"$(git rev-parse --git-common-dir)/push_batch.last"
held() { echo "$1" > "puzzles/x/1/h-$1.json"; g add "puzzles/x/1/h-$1.json"; g commit -qm "held-$1"; }
for n in 1 2 3; do held $n; tools/push_puzzle_commit.sh HEAD; done
held 4
tools/push_puzzle_commit.sh() {
  [ "$1" = --sync-target ] || git log -1 --format=%s "$1" >>"$t/offered"
  bash "$here/push_puzzle_commit.sh" "$@" 2>/dev/null
}
in_batch() { git log --reverse --format=%s origin/master..refs/push-batch/tip | tr '\n' ' '; }
sync_attempt >"$t/out" 2>&1
check "a sync offers only the commit the batch lacks" '[ "$(tr "\n" " " <"$t/offered")" = "held-4 " ]'
check "and the batch then holds them all" '[ "$(in_batch)" = "held-1 held-2 held-3 held-4 " ]'
cd "$t/m"; g pull -q origin master 2>/dev/null; echo x > other.txt; g add other.txt; g commit -qm other; g push -q origin HEAD:master
cd "$t/b"; : >"$t/offered"; sync_attempt >"$t/out" 2>&1
check "a batch origin moved under is replayed by the first offer, and the last re-arms its flusher" \
  '[ "$(tr "\n" " " <"$t/offered")" = "held-1 held-4 " ] && [ "$(in_batch)" = "held-1 held-2 held-3 held-4 " ]'

# The history merge_held_rows.py reads, master's as kept (gitlog_cache) and the tree's own commits on it, is what one
# walk of all of it says: first made, then taken further by a commit of origin's, then with one of the tree's own.
g clone -q "$t/o.git" "$t/h"; cd "$t/h"; g checkout -q --detach
list() { mkdir -p "${L%/*}"; rows "{\"id\": \"$1\", \"reason\": \"r\"}" >"$L"; g add -A; g commit -qm "$1"; }
list one; list two; g push -q origin HEAD:master; g fetch -q origin
same_history() {   # how many commits it is
  (cd "$t/h" && python3 -c 'import sys
sys.path.insert(0, sys.argv[1])
import merge_held_rows as m
p, n = sys.argv[2], int(sys.argv[3])
kept, whole = m.kept_history({p}), m.walked({p})
sys.exit(0 if kept == whole and len(whole[p]) == n else f"{kept} is not the {n} of {whole}")' "$here" "$L" "$1")
}
n=$(g rev-list --count HEAD -- "$L")
check "the kept history is the whole one's" 'same_history "$n" && ls "$t/h/.git/gitlog-cache/"*.txt >/dev/null'
list three; g push -q origin HEAD:master; g fetch -q origin
check "and so it is a commit later" 'same_history $((n + 1))'
list own
check "and with a commit of the tree's own on it" 'same_history $((n + 2))'
exit $fail
