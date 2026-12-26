#!/bin/bash
# The checkpoint commits a source_clue_wrong row only with a puzzle file that shows its printed text
# (tools/hold_rows_without_file.py, ct_unstage_rows): the other rows are held, named, and kept in the tree.
set -u
cd "$(dirname "$0")/.." || exit 1
fail() { echo "FAIL: $*"; exit 1; }
tmp=$(mktemp -d "${TMPDIR:-$HOME}/hold_rows.XXXXXX"); trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp/home"; mkdir -p "$HOME"
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch master
R="$tmp/repo"; git init -q "$R"; mkdir -p "$R/tools/data/source_clue_wrong" "$R/puzzles"
cp tools/hold_rows_without_file.py tools/gitio.py tools/json_merge.py tools/sharded_table.py tools/unstage_unparsable.sh "$R/tools/"
# stubs for the two checks the real tool reuses: a puzzle file is {"light": "clue text"}
cat >"$R/tools/discard_clue_rows.py" <<'EOF'
import json, subprocess
def shown_texts(pid, staged=None):
    out = subprocess.run(["git", "-C", staged, "show", f":puzzles/{pid}.json"], capture_output=True, text=True)
    return json.loads(out.stdout) if out.returncode == 0 else {}
EOF
cat >"$R/tools/validate_committed.py" <<'EOF'
def clue_row_disk_problems(disk, served, printed, why):
    return [] if disk == printed else [f"stored {disk!r}, table prints {printed!r}"]
EOF
S=tools/data/source_clue_wrong/a-00.json
row() { printf ' "%s": ["%s", "%s", "Scan reads: x"]' "$1" "$2" "$3"; }
{ echo "{"; row a-1/1-across "old one" "old one"; echo; echo "}"; } >"$R/$S"
echo '{"1-across": "old one"}' >"$R/puzzles/a-1.json"; echo '{"1-across": "cut"}' >"$R/puzzles/a-2.json"; echo '{"1-across": "cut"}' >"$R/puzzles/a-3.json"
git -C "$R" add -A; git -C "$R" commit -qm base
# a-2's file shows its row's text, a-3's does not (the file never got it), a-4 has no file at all
{ echo "{"; row a-1/1-across "old one" "old one"; echo ","; row a-2/1-across cut "cut whole"; echo ","; row a-3/1-across cut "cut whole"; echo ","; row a-4/1-across cut "cut whole"; echo; echo "}"; } >"$R/$S"
echo '{"1-across": "cut whole"}' >"$R/puzzles/a-2.json"
git -C "$R" add -A
out=$(. "$R/tools/unstage_unparsable.sh"; ct_unstage_rows "$R" 2>&1) || fail "ct_unstage_rows failed: $out"
staged=$(git -C "$R" show ":$S")
grep -q 'a-2/1-across' <<<"$staged" || fail "the row whose file shows it was held: $staged"
for held in a-3 a-4; do
  grep -q "$held/1-across" <<<"$staged" && fail "$held's row was committed without its text"
  grep -q "row held out of the commit.*$held/1-across" <<<"$out" || fail "the log does not name $held's row: $out"
  grep -q "$held/1-across" "$R/$S" || fail "$held's row was lost from the tree"
done
grep -q 'row held.*a-2/1-across' <<<"$out" && fail "the good row was named as held"
# the file gets the text: the next checkpoint's add stages the row, and it is held no more
echo '{"1-across": "cut whole"}' >"$R/puzzles/a-3.json"; git -C "$R" add -A
out=$(. "$R/tools/unstage_unparsable.sh"; ct_unstage_rows "$R" 2>&1)
grep -q 'a-3/1-across' <<<"$(git -C "$R" show ":$S")" || fail "a-3's row stayed held once its file showed it: $out"
grep -q 'a-4/1-across' <<<"$out" || fail "a-4's row, whose file never comes, is not named again: $out"
# held for longer than a read takes to file: the row leaves the tree, kept in the git folder; the good rows stay
python3 - "$R/.git/held-clue-rows.json" <<'EOF' || fail "no first-held time was kept for a-4's row"
import json, sys
seen = json.load(open(sys.argv[1])); seen["a-4/1-across"][0] -= 7200; json.dump(seen, open(sys.argv[1], "w"))
EOF
git -C "$R" add -A
out=$(. "$R/tools/unstage_unparsable.sh"; ct_unstage_rows "$R" 2>&1)
grep -q 'row dropped from the tree.*a-4/1-across' <<<"$out" || fail "a-4's stale row was not dropped: $out"
grep -q 'a-4/1-across' "$R/$S" && fail "a-4's stale row is still in the tree"
grep -q 'a-4/1-across' "$R/.git/dropped-clue-rows.jsonl" || fail "a-4's dropped row was not kept"
grep -q 'a-3/1-across' "$R/$S" || fail "a good row went with the stale one"
git -C "$R" diff --quiet -- "$S" || fail "the shard still differs from the index: $(git -C "$R" diff -- "$S")"
# a committed row changed to one its file never shows: the stale change leaves, the committed row returns
sed -i 's/"old one", "old one"/"old one", "new one"/' "$R/$S"
for back in 0 7200; do
  [ "$back" = 0 ] || python3 -c 'import json, sys; p = sys.argv[1]; d = json.load(open(p)); d["a-1/1-across"][0] -= 7200; json.dump(d, open(p, "w"))' "$R/.git/held-clue-rows.json"
  git -C "$R" add -A; out=$(. "$R/tools/unstage_unparsable.sh"; ct_unstage_rows "$R" 2>&1)
done
grep -q '"old one", "old one"' "$R/$S" || fail "the committed row did not come back: $out"
# nothing staged in the table: nothing runs
git -C "$R" commit -qm c; out=$(. "$R/tools/unstage_unparsable.sh"; ct_unstage_rows "$R" 2>&1); [ -z "$out" ] || fail "output with no staged row: $out"
echo "test_hold_rows: ok"
