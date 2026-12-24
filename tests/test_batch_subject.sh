#!/bin/bash
# A batch commit's subject names only the puzzles whose file the commit changes
# (164738e46f2 listed 20 ids and changed just the queue file).
#
#     bash tests/test_batch_subject.sh
#
# worker_commit_batch is read out of tools/puzzle_worker.sh and run in a scratch
# git tree with the commit and staging stubbed to what the real ones leave in
# the index.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fails=0
check() {  # check <what> <expected> <got>
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi
}
tree="$(mktemp -d)"
trap 'rm -rf "$tree"' EXIT
mkdir -p "$tree/tools" "$tree/p"
printf '#!/usr/bin/env python3\n' >"$tree/tools/own_rows.py"
# Stands in for the real carry: with p/carry there, puzzle a gives b its answers.
cat >"$tree/tools/carry_reprint_answers.py" <<'EOF'
import os, sys
open("carry.calls", "a").write(" ".join(sys.argv[2:]) + "\n")
if os.path.exists("p/carry") and sys.argv[1:] in (["--write", "a"], ["--write", "a", "c"], ["--write", "a", "b"]):
    open("p/b.json", "w").write("carried\n")
    print("b <- a (published)")
print("carried 1 of 1")
EOF
cd "$tree" || exit 1
git init -q .
git config user.email t@t
git config user.name t
echo old >p/a.json
echo old >p/b.json
echo q0 >queue.json
git add -A
git commit -qm base

puzzle_spec() { echo "p/$1.json"; }
clues_spec() { echo "p/$1.clues.json"; }
eval "$(sed -n '/^puzzles_specs() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^worker_carry() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^discard_carried() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
declare -gA WORKER_CARRIED=()
eval "$(sed -n '/^worker_commit_batch() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
index_lock() { :; }
index_unlock() { :; }
alert() { echo "ALERT $*"; }
worker_settle() { echo "$1 $2 $3 $4" >>"$tree/settled"; }
worker_settle_clean() { [ $# -eq 0 ] || echo "clean $*" >>"$tree/settled"; }
stage_puzzles() { git add -A; }
worker_commit() { SUBJECT="$1"; PATHS="${*:2}"; BODY="${WORKER_COMMIT_BODY:-}"; WORKER_COMMIT_BODY=; }
declare -gA WORKER_BATCH_POST=([a]="||" [b]="||")
WORKER_JOB=t

echo new >p/a.json
echo q1 >queue.json
WORKER_BATCH_IDS=(a b)
worker_commit_batch Annotate >/dev/null
check "only the changed puzzle is named" "Annotate a" "$SUBJECT"

echo new >p/b.json
WORKER_BATCH_IDS=(a b)
worker_commit_batch Annotate >/dev/null
check "both changed: short subject" "Annotate 2 puzzles" "$SUBJECT"
check "both changed: ids in the body" "a b" "$BODY"

git add -A
git commit -qm two
echo q2 >queue.json
WORKER_BATCH_IDS=(a b)
worker_commit_batch Annotate >/dev/null
check "no puzzle file changed" "Annotate: queue rows of 2 puzzles, no puzzle file changed" "$SUBJECT"

git add -A
git commit -qm three
touch p/carry
echo newer >p/a.json
WORKER_BATCH_IDS=(a)
worker_commit_batch Annotate >/dev/null 2>&1
check "a reprint given its answers is in the same commit" "p/a.json p/b.json" "$PATHS"
check "and is forgotten once committed" "" "${WORKER_CARRIED[a]}"

check "a puzzle that is no book's is never read against a key" "no" "$([ -e book_keys.calls ] && echo yes || echo no)"

# A book puzzle is read against its book's printed key too (tools/book_keys.py --puzzle): the puzzles
# the key settles for it ride in its commit.
cat >tools/book_keys.py <<'EOF'
import os, sys
open("book_keys.calls", "a").write(" ".join(sys.argv[1:]) + "\n")
if os.path.exists("p/key") and sys.argv[1:] == ["--puzzle", "book-1"]:
    open("p/book-2.json", "w").write("keyed\n")
    print("book-2 <- book-1 (published)")
    print("book-1 <- book-1 (published)")
EOF
echo old >p/book-1.json
echo old >p/book-2.json
# the answers carried to b above were only staged for that stubbed commit: keep them out of these commits,
# so b is still the "new" the refused-commit case below restores it to
git checkout -q HEAD -- p/b.json
git add -A
git commit -qm four
touch p/key
echo newer >p/book-1.json
declare -gA WORKER_BATCH_POST=([book-1]="||")
WORKER_BATCH_IDS=(book-1)
worker_commit_batch Annotate >/dev/null 2>&1
check "the key was asked about the book puzzle" "--puzzle book-1" "$(cat book_keys.calls)"
check "a puzzle its key settles is in the same commit" "p/book-1.json p/book-2.json" "$PATHS"
check "and is forgotten once committed" "" "${WORKER_CARRIED[book-1]}"
rm -f p/key book_keys.calls
git add -A
git commit -qm five
declare -gA WORKER_BATCH_POST=([a]="||" [b]="||")

# A bag's puzzles are carried in one call; a partner goes with the one that gave it answers, and one that is of
# the same commit already is nobody's carry. The clean ones are settled together, the parked one by itself.
echo old >p/c.json
git add -A
git commit -qm six
echo newest >p/a.json
echo newest >p/c.json
rm -f carry.calls settled
declare -gA WORKER_BATCH_POST=([a]="||" [b]="||" [c]="p|parked|its reason")
WORKER_BATCH_IDS=(a c)
worker_commit_batch Annotate >/dev/null 2>"$tree/said"
check "one carry for the whole commit" "a c" "$(cat carry.calls)"
check "its partner is said to be a's, and committed" "1 p/a.json p/b.json p/c.json" \
  "$(grep -c '\[a\] carried its answers to b' "$tree/said") $PATHS"
check "each puzzle settled its own way, once" "c p parked its reason|clean a" "$(LC_ALL=C sort settled | tr '\n' '|' | sed 's/|$//')"
rm -f settled
WORKER_BATCH_IDS=(a b)
worker_commit_batch Annotate >/dev/null 2>&1
check "a partner in the same commit is not listed twice" "p/a.json p/b.json" "$PATHS"
check "two clean puzzles are settled in one call" "clean a b" "$(cat settled)"
# as after commit four: those commits were stubs, and b's committed answers stay the "new" a refusal goes back to
git checkout -q HEAD -- p/b.json
git add -A
git commit -qm seven

restore_puzzle() { git checkout -q HEAD -- "p/$1.json"; }
worker_commit() { SEEN=$(cat p/b.json); return 1; }
for batch in "a" "a c"; do
  read -ra WORKER_BATCH_IDS <<<"$batch"
  SEEN=""
  worker_commit_batch Annotate >/dev/null 2>&1
  check "the commit of $batch that is refused had carried the answers" "carried" "$SEEN"
  check "a refused commit puts the reprint back" "new" "$(cat p/b.json)"
done
exit $((fails > 0))
