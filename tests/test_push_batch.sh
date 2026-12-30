#!/bin/bash
# Does tools/push_puzzle_commit.sh batch pushes that come inside its window,
# and does the batch always reach origin, with every commit kept as its own?
#
# The burn pushing each puzzle alone backed GitHub Actions up four hours
# (10-21), so pushes from a machine go out at most once per PUSH_BATCH_SECS.
# This runs it against a real origin: the first push goes, the next ones wait
# in refs/push-batch/tip, --flush (as the detached flusher runs it) publishes
# them in one push, a batch origin moved under is replayed onto origin, and
# PUSH_NOW=1 pushes at once.
#
#     bash tests/test_push_batch.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
. "$ROOT/tests/_check.sh"
check() { got_want "$@"; }

export PUSH_BATCH_SECS=300 PUSH_BATCH_FLUSHER=0
unset PUSH_NOW
tmp="$(mktemp -d)"
trap '[ -n "${KEEP_TMP:-}" ] && echo "kept $tmp" || rm -rf "$tmp"' EXIT
cd "$tmp" || exit 1
ident() { git config user.email nobody@example.com; git config user.name test; }
git init -q --bare -b master origin.git
git clone -q origin.git seed 2>/dev/null && cd seed && ident || exit 1
mkdir -p tools puzzles/cryptic/2026
cp "$ROOT/tools/push_puzzle_commit.sh" "$ROOT/tools/index_lock.sh" "$ROOT/tools/push_store.sh" "$ROOT/tools/same_history.sh" "$ROOT/tools/clobber_guard.py" "$ROOT/tools/gitio.py" \
  "$ROOT/tools/drop_credit.py" "$ROOT/tools/already_landed.py" "$ROOT/tools/reapply_annotation.py" "$ROOT/tools/resolve_promotion_conflict.py" \
  "$ROOT/tools/json_merge.py" "$ROOT/tools/puzzle_schema.py" tools/
mkdir -p tools/data && cp "$ROOT/tools/data/puzzle.schema.json" tools/data/
export ALERTS="$tmp/alerts"
echo 'alert() { echo "$*" >>"$ALERTS"; }' > tools/alert.sh
echo '{"id":"cryptic-0"}' > puzzles/cryptic/2026/cryptic-0.json
git add -A && git commit -qm base && git push -q origin master
cd .. && git clone -q origin.git burn && git clone -q origin.git upstream
(cd burn && ident) && (cd upstream && ident)

cd burn || exit 1
file() { echo "{\"id\":\"$1\"}" > "puzzles/cryptic/2026/$1.json" && git add -A && git commit -qm "Annotate $1"; }
origin_log() { git --git-dir="$tmp/origin.git" log --format=%s master | tr '\n' ' '; }

file cryptic-1; tools/push_puzzle_commit.sh 2>/dev/null
check "first push goes at once" "$(origin_log)" "Annotate cryptic-1 base "

file cryptic-2; tools/push_puzzle_commit.sh 2>/dev/null; rc2=$?
file cryptic-3; tools/push_puzzle_commit.sh 2>/dev/null; rc3=$?
check "pushes inside the window exit 0" "$rc2 $rc3" "0 0"
check "and leave origin alone" "$(origin_log)" "Annotate cryptic-1 base "
check "they wait in the batch, one commit each" \
  "$(git log --format=%s origin/master..refs/push-batch/tip | tr '\n' ' ')" "Annotate cryptic-3 Annotate cryptic-2 "
check "--sync-target names the batch" "$(tools/push_puzzle_commit.sh --sync-target)" "$(git rev-parse refs/push-batch/tip)"
tools/push_puzzle_commit.sh HEAD~1 2>/dev/null
check "re-pushing a batched commit adds nothing" "$(git rev-list --count origin/master..refs/push-batch/tip)" "2"

# A git killed while it moved the batch (a container restart, 12-17) leaves its lock file; the next push goes on.
keep=$(git rev-parse HEAD) batch=$(git rev-parse refs/push-batch/tip)
touch "$(git rev-parse --path-format=absolute --git-common-dir)/refs/push-batch/tip.lock"
file cryptic-3b; tools/push_puzzle_commit.sh 2>/dev/null; rcl=$?
check "a dead git's lock on the batch does not stop the next commit joining" "$rcl $(git rev-list --count origin/master..refs/push-batch/tip)" "0 3"
git reset -q --hard "$keep"; git update-ref refs/push-batch/tip "$batch"

# A change and the one that undoes it each replay cleanly onto the other's result, so a re-push (every
# sync of the burn's tree) must know them by patch (12-08: 8 copies of one reopen in a batch).
keep=$(git rev-parse HEAD) batch=$(git rev-parse refs/push-batch/tip)
echo '{"id":"cryptic-0","open":1}' > puzzles/cryptic/2026/cryptic-0.json && git commit -qam "Reopen cryptic-0"
echo '{"id":"cryptic-0"}' > puzzles/cryptic/2026/cryptic-0.json && git commit -qam "Annotate cryptic-0"
for again in 1 2; do
  tools/push_puzzle_commit.sh HEAD~1 2>/dev/null; tools/push_puzzle_commit.sh HEAD 2>/dev/null
done
check "re-pushing a batched change and its undoing adds neither" "$(git rev-list --count origin/master..refs/push-batch/tip)" "4"
git reset -q --hard "$keep"; git update-ref refs/push-batch/tip "$batch"

# Window still closed: --flush holds; with it open (stamp aged), it publishes.
echo $(( $(date +%s) - 301 )) > "$(git rev-parse --git-common-dir)/push_batch.last"
tools/push_puzzle_commit.sh --flush 2>/dev/null
check "--flush publishes the batch in one push" "$(origin_log)" "Annotate cryptic-3 Annotate cryptic-2 Annotate cryptic-1 base "
check "and clears it" "$(git rev-parse -q --verify refs/push-batch/tip)" ""
check "--sync-target is origin/master again" "$(tools/push_puzzle_commit.sh --sync-target)" "$(git rev-parse origin/master)"

# Origin moves under a waiting batch: the flush replays the batch onto it.
file cryptic-4; tools/push_puzzle_commit.sh 2>/dev/null
(cd ../upstream && git pull -q --rebase origin master && echo x > other.txt && git add -A &&
  git commit -qm "upstream code" && git push -q origin master)
PUSH_NOW=1 tools/push_puzzle_commit.sh --flush 2>/dev/null
check "a batch origin moved under is replayed onto it" "$(origin_log)" \
  "Annotate cryptic-4 upstream code Annotate cryptic-3 Annotate cryptic-2 Annotate cryptic-1 base "

# PUSH_NOW: a commit inside the window goes at once, with any batch before it.
file cryptic-5; tools/push_puzzle_commit.sh 2>/dev/null
file cryptic-6; PUSH_NOW=1 tools/push_puzzle_commit.sh 2>/dev/null
check "PUSH_NOW pushes the batch and the commit at once" "$(origin_log | cut -d' ' -f1-4)" \
  "Annotate cryptic-6 Annotate cryptic-5"

# A batched annotation origin changed the same field of (a re-date) meanwhile is
# settled by the same resolvers as a lone commit's, not parked as a conflict: the
# replay keeps origin's date and the annotation lands.
ann() {  # $1 date, $2 annotation or ""
  python3 - "$@" <<'EOF'
import json, sys
date, ann = sys.argv[1:3]
e = {"number": 1, "direction": "across", "clue": {"text": "Fish tale"}, "solution": "COD"}
if ann:
    e["annotation"] = {"definition": ann}
p = {"id": "cryptic-8", "date": date, "entries": [e]}
if ann:
    p["annotatedBy"] = ["model"]
open("puzzles/cryptic/2026/cryptic-8.json", "w").write(json.dumps(p, indent=1) + "\n")
EOF
}
ann 2011-07-01 ""; git add -A && git commit -qm "File cryptic-8"; PUSH_NOW=1 tools/push_puzzle_commit.sh 2>/dev/null
ann 2011-07-02 Fish; git commit -qam "Annotate cryptic-8"; tools/push_puzzle_commit.sh 2>/dev/null
(cd ../upstream && git pull -q --rebase origin master && ann 2011-07-18 "" && git add -A &&
  git commit -qm "Re-date cryptic-8" && git push -q origin master)
PUSH_NOW=1 tools/push_puzzle_commit.sh --flush 2>/dev/null
check "a batched annotation over origin's re-date is replayed, not parked" \
  "$(origin_log | cut -d' ' -f1-4) $(git for-each-ref refs/push-batch/conflicts | wc -l | tr -d ' ')" \
  "Annotate cryptic-8 Re-date cryptic-8 0"
check "with origin's date and the annotation" \
  "$(git --git-dir="$tmp/origin.git" show master:puzzles/cryptic/2026/cryptic-8.json |
     python3 -c 'import json,sys; p=json.load(sys.stdin); print(p["date"], p["entries"][0]["annotation"]["definition"], p["annotatedBy"])')" \
  "2011-07-18 Fish ['model']"

# A batched re-read that filled a puzzle's answers from the printed grid, while origin solved and annotated it:
# origin's annotation stays, nothing is parked, and answers that agree are the published ones.
reread() {  # $1 solutions origin, $2 answer or "", $3 annotation or "", $4 id
  python3 - "$@" <<'EOF'
import json, sys
origin, answer, ann, pid = sys.argv[1:5]
e = {"number": 1, "direction": "across", "clue": {"text": "Fish tale"}}
if answer:
    e["solution"] = answer
if ann:
    e["annotation"] = {"definition": ann}
p = {"id": pid, "solutions": {"origin": origin}, "entries": [e]}
open(f"puzzles/cryptic/2026/{pid}.json", "w").write(json.dumps(p, indent=1) + "\n")
EOF
}
for print in COD EEL; do
  id=cryptic-11; [ $print = EEL ] && id=cryptic-12
  reread unsolved "" "" $id; git add -A && git commit -qm "File $id"; PUSH_NOW=1 tools/push_puzzle_commit.sh 2>/dev/null
  reread published $print "" $id; git commit -qam "Update $id"; tools/push_puzzle_commit.sh 2>/dev/null
  (cd ../upstream && git pull -q --rebase origin master && reread model COD Fish $id &&
    git commit -qam "Annotate $id" && git push -q origin master)
  PUSH_NOW=1 tools/push_puzzle_commit.sh --flush 2>/dev/null
  check "a batched re-read printing $print under origin's annotation is settled" \
    "$(git --git-dir="$tmp/origin.git" show "master:puzzles/cryptic/2026/$id.json" |
       python3 -c 'import json,sys; p=json.load(sys.stdin); e=p["entries"][0]; print(p["solutions"]["origin"], e["solution"], e["annotation"]["definition"])') $(git for-each-ref refs/push-batch/conflicts | wc -l | tr -d ' ')" \
    "$([ $print = COD ] && echo published || echo model) COD Fish 0"
  git fetch -q origin && git reset -q --hard origin/master
done

# A batched commit of several puzzles, one of them changed on origin meanwhile: the others are published, the
# conflicting one is origin's, and the commit is parked for it.
two() { for n in 9 10; do echo "{\"id\":\"cryptic-$n\",\"v\":\"$1\"}" > "puzzles/cryptic/2026/cryptic-$n.json"; done; }
two base; git add -A && git commit -qm "File two"; PUSH_NOW=1 tools/push_puzzle_commit.sh 2>/dev/null
two ours; git commit -qam "Update 2 puzzles"; tools/push_puzzle_commit.sh 2>/dev/null
(cd ../upstream && git pull -q --rebase origin master &&
  echo '{"id":"cryptic-9","v":"theirs"}' > puzzles/cryptic/2026/cryptic-9.json &&
  git commit -qam "Change cryptic-9" && git push -q origin master)
PUSH_NOW=1 tools/push_puzzle_commit.sh --flush 2>/dev/null
check "a batched commit's other puzzles are published past one that conflicts" \
  "$(for n in 9 10; do git --git-dir="$tmp/origin.git" show "master:puzzles/cryptic/2026/cryptic-$n.json"; done |
     grep -o 'theirs\|ours\|base' | tr '\n' ' ')$(git for-each-ref refs/push-batch/conflicts | wc -l | tr -d ' ')" \
  "theirs ours 1"

# A commit that no longer replays never holds back the rest. What master already has of it, or had and wrote over
# since, is dropped without a word; what master lacks is kept under refs/push-batch/conflicts and said once, by puzzle.
rm -f "$ALERTS"; git fetch -q origin && git reset -q --hard origin/master
for r in $(git for-each-ref --format='%(refname)' refs/push-batch/conflicts); do git update-ref -d "$r"; done
put() { echo "{\"id\":\"cryptic-$1\",\"v\":\"$2\"}" > "puzzles/cryptic/2026/cryptic-$1.json"; }
held() { git --git-dir="$tmp/origin.git" show "master:puzzles/cryptic/2026/cryptic-$1.json" | sed 's/.*"v":"\(.*\)".*/\1/'; }
kept() { git for-each-ref --format='%(subject)' refs/push-batch/conflicts | sort -u | paste -sd, -; }
said() { grep -c . "$ALERTS" 2>/dev/null || true; }
upstream() {   # commit what the function "$@" writes, in the other clone, and push it
  (cd ../upstream && git pull -q --rebase origin master && "$@" && git commit -qam "Change upstream" && git push -q origin master)
}
offer() { tools/push_puzzle_commit.sh "$1" 2>/dev/null || tools/push_puzzle_commit.sh --set-aside "$1" HEAD 2>/dev/null; }
export PUSH_NOW=1
for n in 13 14 15 16; do put $n base; done; git add -A && git commit -qm "File four"; offer HEAD

put 13 ours; git commit -qam "Annotate cryptic-13"
upstream put 13 ours; upstream put 13 newer
offer HEAD; rc=$?
check "a commit master took in and wrote over is dropped in silence" "$rc $(held 13) [$(kept)] $(said)" "0 newer [] "

git fetch -q origin && git reset -q --hard origin/master
put 14 ours; put 15 ours; git commit -qam "Update 14 and 15"; both=$(git rev-parse HEAD)
upstream put 14 ours; upstream put 14 newer; upstream put 15 theirs
offer "$both"; rc=$?
check "a commit partly on master is kept for the rest" "$rc $(held 14) $(held 15) [$(kept)]" "0 newer theirs [Update 14 and 15]"
check "one alarm names the puzzle master lacks, and not the other" \
  "$(said) $(grep -o 'cryptic-15 is not' "$ALERTS") $(grep -c 'cryptic-14' "$ALERTS")" "1 cryptic-15 is not 0"

git fetch -q origin && git reset -q --hard origin/master; rm -f "$ALERTS"; unset PUSH_NOW
put 16 ours; git commit -qam "Annotate cryptic-16"; clash=$(git rev-parse HEAD); tools/push_puzzle_commit.sh 2>/dev/null
file cryptic-17; tools/push_puzzle_commit.sh 2>/dev/null
upstream put 16 theirs
PUSH_NOW=1 tools/push_puzzle_commit.sh --flush 2>/dev/null
check "the commits after one that conflicts still go out" "$(origin_log | cut -d' ' -f1-2) $(held 16)" "Annotate cryptic-17 theirs"
check "the one that conflicts is kept, with one alarm naming its puzzle" \
  "$(kept) $(said) $(grep -o 'cryptic-16 is not' "$ALERTS")" "Annotate cryptic-16,Update 14 and 15 1 cryptic-16 is not"
offer "$clash"; rc=$?
check "its original, offered again, is kept without a second alarm" \
  "$rc $(git rev-parse -q --verify "refs/push-batch/conflicts/$clash") $(said)" "0 $clash 1"
upstream put 16 base
PUSH_NOW=1 tools/push_puzzle_commit.sh "$clash" 2>/dev/null
check "published after all, it is kept no more" \
  "$(held 16) $(git rev-parse -q --verify "refs/push-batch/conflicts/$clash")" "ours "
git fetch -q origin && git reset -q --hard origin/master

# The last commit of a run is never stranded: the detached flusher pushes it
# once the window opens, with nothing else calling (a 2s window here).
file cryptic-7; PUSH_BATCH_SECS=2 PUSH_BATCH_FLUSHER=1 tools/push_puzzle_commit.sh 2>/dev/null
for _ in $(seq 30); do
  [ "$(origin_log | cut -d' ' -f1-2)" = "Annotate cryptic-7" ] && break
  sleep 0.5
done
check "the detached flusher pushes the last batched commit" "$(origin_log | cut -d' ' -f1-2)" "Annotate cryptic-7"

exit $((fails > 0))
