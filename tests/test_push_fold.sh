#!/bin/bash
# Two trees each file one side of one puzzle (a Canberra Times reprint, its Guardian original) and meet at the push:
# does the second push fold them (tools/push_fold.py), on both push paths, with no clue, answer, hint or table row
# lost? A pair that cannot be folded: is the second one left off master, named, and the rest pushed? With no copy
# about, does the push go out as it was made?
#
#     bash tests/test_push_fold.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }
tmp="$(mktemp -d)"
trap '[ -n "${KEEP_TMP:-}" ] && echo "kept $tmp" || rm -rf "$tmp"' EXIT
export HOME="$tmp/home" PUSH_BACKOFF_MAX=1 PUSH_BATCH_FLUSHER=0 PUSH_BATCH_SECS=0
export ALERT_ENV_FILE="$tmp/none/.env" ALERT_STATE_DIR="$tmp/alerts"   # an alert that reaches no room
unset HOUSEHOLD_LIVE_CHECKOUT GITHUB_ACTIONS GITHUB_STEP_SUMMARY CI_WAIT PUSH_SKIP_CONFLICTS PUSH_NOW PUSH_WITH
mkdir -p "$HOME"
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch master; git config --global advice.detachedHead false
# Git's own upkeep, started in the background by a commit, fetch or push, prunes a worktree's record while `worktree add`
# is still writing it ("could not open '.git/worktrees/a/locked'").
git config --global maintenance.auto false

# push_checked asks its first checks of the repository its tools are in, so it runs from a folder without them.
mkdir "$tmp/tools"
ln -s "$REPO"/tools/* "$tmp/tools/"
rm "$tmp/tools/push_checks.py"
echo "raise SystemExit(0)" >"$tmp/tools/push_checks.py"

ORIGINAL=puzzles/cryptic/1985/cryptic-17168.json
OTHER=puzzles/cryptic/1985/cryptic-17169.json
COPY=puzzles/canberra/1989/canberra-890424.json
EARLY=puzzles/canberra/1980/canberra-800424.json
ROWS=tools/data/source_clue_wrong

# file <kind>: write a puzzle into the current tree and commit it. The copy holds the answers and the hints, and a
# correction row; the original has its clues alone. `early` is a copy printed before the original, so no reprint of it.
file() {
  python3 - "$REPO" "$1" <<'EOF' || exit 1
import json, sys
from pathlib import Path
repo, kind = sys.argv[1:]
sys.path.insert(0, f"{repo}/tools")
import json_merge
import puzzle_schema
import sharded_table
full = json.loads(Path(repo, "tests/fixtures/push_fold_cryptic-17168.json").read_text())
bare = {k: v for k, v in full.items() if k != "annotatedBy"}
bare["solutions"] = {"origin": "unsolved"}
bare["entries"] = [{**{k: v for k, v in e.items() if k not in ("solution", "annotation")},
                    "clue": {k: e["clue"][k] for k in ("text", "enumeration") if k in e["clue"]}} for e in full["entries"]]
printed = {"publisher": "Canberra Times", "url": "https://trove.nla.gov.au/newspaper/article/122256704",
           "retrievedFrom": "newspaper", "acquiredBy": "tools/file_trove_puzzles.py", "acquiredOn": "2026-12-27",
           "gridOrigin": "published"}
if kind == "original":
    puzzle = bare
elif kind == "other":
    puzzle = {**bare, "id": "cryptic-17169", "number": 17169, "date": "1985-02-25",
              "entries": [{**e, "clue": {**e["clue"], "text": f"Another clue {e['number']} {e['direction']} altogether"}}
                          for e in bare["entries"]]}
    if puzzle["date"] <= full["date"]:
        raise SystemExit(f"the other puzzle must be printed after {full['date']}")
else:
    day = {"copy": "1989-04-24", "early": "1980-04-24"}[kind]
    number = int(day[2:].replace("-", ""))
    puzzle = {**(full if kind == "copy" else bare), "id": f"canberra-{number}", "number": number, "date": day,
              "label": "English cryptic", "source": printed}
    if kind == "copy":
        first = full["entries"][0]
        text, key = first["clue"]["text"], f"{puzzle['id']}/{first['number']}-{first['direction']}"
        row = [text + "x", text, "Scan reads: the page crop shows the printed clue in full as given here"]
        shard = Path("tools/data/source_clue_wrong", f"{sharded_table.shard_of(key)}.json")
        shard.parent.mkdir(parents=True, exist_ok=True)
        shard.write_text(json_merge.dump_lines({key: row}))
year = puzzle["date"][:4]
path = Path("puzzles", puzzle["id"].split("-")[0], year, f"{puzzle['id']}.json")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json_merge.puzzle_text(puzzle_schema.order(puzzle)))
EOF
  git add -A && git commit -qm "File $1"
}

# start <name>: a new origin, and two trees of it, $a and $b, that share one git dir as the filers' trees do.
start() {
  local box="$tmp/$1"
  git init -q --bare "$box/origin.git"
  git clone -q "$box/origin.git" "$box/seed" 2>/dev/null
  cd "$box/seed" || exit 1
  cp "$REPO/.gitattributes" .
  PYTHONPATH="$REPO/tools" python3 -c 'import push_fold; push_fold.push_checks(); print(*push_fold.table_paths(["cryptic-17168"]), sep="\n")' |
    while IFS= read -r table; do
      case "$table" in tools/data/source_*|tools/data/blog_disagree/*|tools/data/shape_reannotate/*) continue ;; esac
      [ -f "$REPO/$table" ] || continue
      mkdir -p "$(dirname "$table")" && cp "$REPO/$table" "$table"
    done
  git add -A && git commit -qm seed && git push -q origin HEAD:master && git fetch -q origin
  a="$box/a" b="$box/b" log="$box/log"
  git worktree add -q --detach "$a" origin/master
  git worktree add -q --detach "$b" origin/master
}
puzzle_push() { bash "$REPO/tools/push_puzzle_commit.sh" "$@" >"$log" 2>&1 || { echo "FAIL the push failed"; cat "$log"; fails=$((fails + 1)); }; git fetch -q origin master; }
checked_push() {
  local last
  last=$(bash "$tmp/tools/push_checked.sh" 2>"$log" | tail -1)
  check "push_checked says it pushed what is on master" "PUSHED $(git rev-parse --short HEAD)" "$last"
  [ "${last%% *}" = PUSHED ] || cat "$log"
  git fetch -q origin master
  check "and master is its HEAD" "$(git rev-parse HEAD)" "$(git rev-parse origin/master)"
}
on_master() { git cat-file -e "origin/master:$1" 2>/dev/null && echo yes || echo no; }

# folded: master holds the original alone, with every answer and hint of the copy, its print recorded, its row moved.
folded() {
  check "the copy is folded away" no "$(on_master "$COPY")"
  check "the original has the copy's answers and hints, and its print" \
    "$(python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); n = len(d["entries"]); print(n, n, sum("annotation" in e for e in d["entries"]), "canberra 890424")' "$REPO/tests/fixtures/push_fold_cryptic-17168.json")" \
    "$(git show "origin/master:$ORIGINAL" | python3 -c '
import json, sys
d = json.load(sys.stdin)
prints = d["source"].get("reprintedIn") or [{}]
print(len(d["entries"]), sum(bool(e.get("solution")) for e in d["entries"]), sum("annotation" in e for e in d["entries"]),
      prints[0].get("series"), prints[0].get("number"))')"
  check "the copy's correction row is the original's" "1 0" \
    "$(git grep -h cryptic-17168/ origin/master -- $ROWS | grep -c .) $(git grep -h canberra- origin/master -- $ROWS | grep -c .)"
  check "the fold is said" 1 "$(grep -c 'push_fold: folded canberra-890424 into cryptic-17168' "$log")"
}

echo "the puzzle filers' push, the reprint first:"
start filer_copy_first
cd "$a" && file copy && puzzle_push
cd "$b" && file original && puzzle_push
folded

echo "the puzzle filers' push, the original first:"
start filer_original_first
cd "$a" && file original && puzzle_push
cd "$b" && file copy && puzzle_push
folded

echo "both waiting in one batch, on a master that moved:"
start filer_batch
cd "$a" && file other && puzzle_push
cd "$a" && file original && PUSH_BATCH_SECS=3000 puzzle_push
cd "$b" && file copy && PUSH_BATCH_SECS=3000 puzzle_push
check "neither is out yet" "no no" "$(on_master "$ORIGINAL") $(on_master "$COPY")"
puzzle_push --flush
folded
check "the batch's refs are gone" "" "$(git for-each-ref refs/push-batch)"

echo "a batch replayed after its other side was pushed from elsewhere:"
start filer_replayed
cd "$a" && file other && puzzle_push
cd "$b" && file copy && PUSH_BATCH_SECS=3000 puzzle_push
git clone -q "$tmp/filer_replayed/origin.git" "$tmp/filer_replayed/far"
cd "$tmp/filer_replayed/far" && file original && git push -q origin HEAD:master
cd "$a" && git checkout -q --detach origin/master && echo x >note && git add note && git commit -qm "A note" && PUSH_BATCH_SECS=3000 puzzle_push
cd "$b" && puzzle_push --flush
folded

echo "push_checked, the reprint first:"
start checked_copy_first
git clone -q "$tmp/checked_copy_first/origin.git" "$tmp/checked_copy_first/far"
cd "$tmp/checked_copy_first/far" && file copy && git push -q origin HEAD:master
cd "$b" && file original && checked_push
folded

echo "push_checked, from a tree rebased by hand onto the other side:"
start checked_rebased
cd "$b" && file copy && sleep 1.1
cd "$a" && file original && git push -q origin HEAD:master && git fetch -q origin
cd "$b" && git rebase -q origin/master && checked_push
folded

for path in puzzle checked; do
  echo "a pair that cannot be folded, by the $path push:"
  start "unfoldable_$path"
  git clone -q "$tmp/unfoldable_$path/origin.git" "$tmp/unfoldable_$path/far"
  cd "$tmp/unfoldable_$path/far" && file original && git push -q origin HEAD:master
  cd "$b" && file other && mkdir -p "$(dirname "$EARLY")" && file early
  # One commit of both puzzles, as a filer's batch is.
  git reset -q --soft HEAD~2 && git commit -qm "File 2 puzzles"
  mine=$(git rev-parse HEAD)
  "${path}_push"
  check "the copy is left off, the other puzzle and the original are on" "no yes yes" \
    "$(on_master "$EARLY") $(on_master "$OTHER") $(on_master "$ORIGINAL")"
  check "both ids and the reason are named" yes \
    "$(grep -q 'canberra-800424: .* are cryptic-17168.s, filed meanwhile, and the two cannot be folded: its clues and date' "$log" && echo yes)"
  held=$(git for-each-ref --format='%(refname)' refs/push-held | head -1)
  check "what was held is kept" yes "$(git cat-file -e "$held:$EARLY" && echo yes)"
  check "with every file of the commit" "$(git ls-tree -r --name-only "$mine" puzzles/canberra)" "$(git ls-tree -r --name-only "$held" puzzles/canberra)"
done

for path in puzzle checked; do
  echo "no copy about, by the $path push:"
  start "alone_$path"
  git clone -q "$tmp/alone_$path/origin.git" "$tmp/alone_$path/far"
  cd "$tmp/alone_$path/far" && file other && git push -q origin HEAD:master
  cd "$b" && file original && "${path}_push"
  check "the push is the commit made, and nothing on top" "File original;File other;seed;" \
    "$(git log --format=%s origin/master | tr '\n' ';')"
  check "the puzzle is as filed" "$(git rev-parse "HEAD:$ORIGINAL")" "$(git rev-parse "origin/master:$ORIGINAL")"
  check "nothing is said of a fold" 0 "$(grep -c 'push_fold' "$log")"
done
exit $((fails > 0))
