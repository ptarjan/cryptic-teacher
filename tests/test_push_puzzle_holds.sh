#!/bin/bash
# tools/push_puzzle_commit.sh never refuses a push for a correction row (tools/push_checks.py --hold): a row added
# that its puzzle file does not show is left off origin/master and kept at refs/push-held/, the rest goes out and
# the commit still reads as published; a row nobody edited, broken by the push's puzzle, is only named.
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT=$PWD
fail() { echo "FAIL: $*"; [ -f "$tmp/log" ] && cat "$tmp/log"; exit 1; }
tmp=$(mktemp -d "${TMPDIR:-$HOME}/push_holds.XXXXXX"); trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp/home"; mkdir -p "$HOME"
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch master
# every push at once, and an alert that reaches no room
export PUSH_BATCH_SECS=0 ALERT_ENV_FILE="$tmp/none/.env" ALERT_STATE_DIR="$tmp/alerts"
unset HOUSEHOLD_LIVE_CHECKOUT
git init -q --bare "$tmp/origin.git"
git clone -q "$tmp/origin.git" "$tmp/work" 2>/dev/null
cd "$tmp/work" || exit 1
S=tools/data/source_clue_wrong/times-00.json
P=puzzles/times/2020/times-1.json
WHY="Scan reads: the page crop shows the printed clue in full as given here"
puzzle() {  # puzzle <1-across clue> <2-across clue>
  printf '{"source": {}, "entries": [{"number": 1, "direction": "across", "length": 4, "clue": {"text": "%s"}, "solution": "ABCD"}, {"number": 2, "direction": "across", "length": 4, "clue": {"text": "%s"}, "solution": "EFGH"}]}\n' "$1" "$2" >"$P"
}
row() { printf ' "times-1/%s": ["%s", "%s", "%s"]' "$1" "$2" "$3" "$WHY"; }
push() { bash "$ROOT/tools/push_puzzle_commit.sh" >"$tmp/log" 2>&1 || fail "the push was refused: $1"; git fetch -q origin master; }
mkdir -p "$(dirname "$S")" "$(dirname "$P")"
puzzle "Bird seen in the" "Fish caught by a"
git add -A; git commit -qm base; git push -q origin HEAD:master

puzzle "Bird seen in the garden" "Fish caught by a"
{ echo "{"; row 1-across "Bird seen in the" "Bird seen in the garden"; echo ","; row 2-across "Fish caught by a" "Fish caught by a net"; echo; echo "}"; } >"$S"
git add -A; git commit -qm "Annotate times-1"
push "a row its file does not show"
git show "origin/master:$P" | grep -q "in the garden" || fail "the puzzle did not go out"
git show "origin/master:$S" | grep -q "times-1/1-across" || fail "the good row did not go out"
git show "origin/master:$S" | grep -q "times-1/2-across" && fail "the row the file does not show went out"
held=$(git for-each-ref --format='%(refname)' refs/push-held/)
[ -n "$held" ] || fail "the held row is kept nowhere"
git show "$held:$S" | grep -q "times-1/2-across" || fail "$held does not hold the row"
grep -q "held: source_clue_wrong times-1 2-across" "$tmp/log" || fail "the held row is not named"
[ -z "$(git cherry origin/master HEAD | grep '^+')" ] || fail "the commit no longer reads as published"

git reset -q --hard origin/master
puzzle "Bird seen in a tree" "Fish caught by a"
git add -A; git commit -qm "Update times-1"
push "a puzzle that moved from under its row"
git show "origin/master:$P" | grep -q "in a tree" || fail "the puzzle did not go out"
git show "origin/master:$S" | grep -q "times-1/1-across" || fail "a row nobody edited was taken out"
grep -q "on master: source_clue_wrong times-1 1-across" "$tmp/log" || fail "the broken row is not named"
[ "$(git log -1 --format=%s origin/master)" = "Update times-1" ] || fail "a commit was added on top with nothing held"

puzzle "Bird seen in a tree" "Fish caught by a line"
git add -A; git commit -qm "Update times-1 again"
: >"$tmp/log"
push "a puzzle that breaks no row it did not already"
grep -q "times-1 1-across" "$tmp/log" && fail "a row origin/master already had wrong was named again"
# A puzzle renamed on origin under a job that still holds its old id: the job's hints reach the new file and its rows
# are filed under the new id; a row the renamed file does not show is held as any other.
git reset -q --hard origin/master
puzzle "Bird seen in a tree" "Fish caught by a line"
git add -A; git commit -qm "Before the rename"; push "the puzzle before its rename"
stale=$(git rev-parse HEAD)
N=puzzles/cryptic/1971/cryptic-5000.json
T=tools/data/source_clue_wrong/cryptic-01.json
mkdir -p "$(dirname "$N")"
git mv "$P" "$N"
printf '{\n "times-1": "cryptic-5000"\n}\n' >tools/data/renamed_ids.json
git rm -q "$S"
git add -A; git commit -qm "Renumber times-1 as cryptic-5000"
git push -q origin HEAD:master; git fetch -q origin master
git checkout -q --detach "$stale"
puzzle "Bird seen in a tree top" "Fish caught by a line"
mkdir -p "$(dirname "$S")"
{ echo "{"; row 1-across "Bird seen in a tree" "Bird seen in a tree top"; echo ","; row 2-across "Fish caught by a" "Fish caught by a net"; echo; echo "}"; } >"$S"
mkdir -p tools/data/shape_reannotate
printf '[\n{"id": "times-1#1a", "reason": "r"}\n]\n' >tools/data/shape_reannotate/times-00.json
git add -A; git commit -qm "Annotate times-1"
push "a commit under a renamed id"
git show origin/master:tools/data/shape_reannotate/cryptic-01.json | grep -q '"cryptic-5000#1a"' || fail "the queued clue was not moved"
git show "origin/master:$N" | grep -q "a tree top" || fail "the stale commit's puzzle change did not reach the new file"
git show "origin/master:$T" | grep -q '"cryptic-5000/1-across"' || fail "the row was not filed under the new id"
git show "origin/master:$T" | grep -q '"cryptic-5000/2-across"' && fail "a row the renamed file does not show went out"
git show "origin/master:$S" 2>/dev/null | grep -q 'times-1/' && fail "a row under the old id went out"
grep -q "held: source_clue_wrong times-1 2-across" "$tmp/log" || fail "the unshown row is not named as held"
# A renamed puzzle whose new file reads less like the old one than another puzzle's does: the hint goes where
# renamed_ids.json says, never where git's rename guess would pair the old file, and only onto the entry whose clue and
# answer it was written for.
git checkout -q --detach origin/master
O=puzzles/times/2020/times-2.json
W=puzzles/cryptic/1971/cryptic-5001.json
X=puzzles/telegraph/2026/telegraph-7.json
doc() {  # doc <id> <1-across clue> <2-across clue> <note on 1-across, or ""> [<note on 2-across>]
  python3 - "$@" <<'EOF'
import json, sys
pid, one, two, first, second = (sys.argv[1:] + [""])[:5]
entries = []
for n, clue, answer, note in ((1, one, "ABCD", first), (2, two, "EFGH", second)):
    e = {"number": n, "direction": "across", "length": 4, "clue": {"text": clue}, "solution": answer}
    if note:
        e["annotationWithheld"] = {"why": note, "clue": clue, "answer": answer}
    entries.append(e)
print(json.dumps({"id": pid, "source": {}, "entries": entries}, indent=1))
EOF
}
mkdir -p "$(dirname "$O")" "$(dirname "$X")"
doc times-2 "Old clue one of this puzzle here" "Old clue two of this puzzle here" "" >"$O"
git add -A; git commit -qm "File times-2"; git push -q origin HEAD:master; git fetch -q origin master
stale=$(git rev-parse HEAD)
git rm -q "$O"
mkdir -p "$(dirname "$W")"
doc cryptic-5001 "Old clue one of this puzzle here" "A clue the reprint words differently" "" >"$W"
python3 -c 'import json, sys; p = sys.argv[1]; d = json.load(open(p)); d["source"] = {"a": "x" * 2000}; json.dump(d, open(p, "w"), indent=1)' "$W"
doc times-2 "Old clue one of this puzzle here" "Old clue two of this puzzle here" "" >"$X"
printf '{\n "times-1": "cryptic-5000",\n "times-2": "cryptic-5001"\n}\n' >tools/data/renamed_ids.json
git add -A; git commit -qm "Renumber times-2, and file a puzzle that reads like it"
git push -q origin HEAD:master; git fetch -q origin master
other=$(git rev-parse "origin/master:$X")
git checkout -q --detach "$stale"
doc times-2 "Old clue one of this puzzle here" "Old clue two of this puzzle here" "hint for one" "hint for two" >"$O"
git add -A; git commit -qm "Annotate times-2"
push "hints for a renamed puzzle another file reads like"
[ "$(git rev-parse "origin/master:$X")" = "$other" ] || fail "a puzzle of another id was touched"
git show "origin/master:$W" | grep -q "hint for one" || fail "the matching entry's hint did not reach the renamed puzzle"
git show "origin/master:$W" | grep -q "hint for two" && fail "a hint went onto a clue it was not written for"
git cat-file -e "origin/master:$O" 2>/dev/null && fail "the renamed puzzle came back under its old id"
echo "PASS"
