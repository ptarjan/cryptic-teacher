#!/bin/bash
# Does tools/push_puzzle_commit.sh publish a commit while another process keeps
# writing into the same working tree, where fetch + rebase --autostash + push
# fails? The burn (tools/prereset_backfill.sh) commits and pushes each puzzle
# while the rest of its wave is still writing into that tree.
#
#     bash tests/test_push_puzzle_commit.sh
#
# Each round moves origin from a second clone, commits one puzzle in the burn's
# clone and pushes it, with a sibling rewriting a tracked file in a tight loop.
# The old push's failures are printed to show the race, but not asserted: it is
# timing-dependent, and a fast runner may never lose it. The new push must
# never fail, must publish every puzzle, must leave HEAD and
# the sibling's file alone, and must not revert what the other clone pushed.
set -uo pipefail
export PUSH_BATCH_SECS=0  # every push at once, not batched 5 min apart (tools/push_puzzle_commit.sh)
here="$(cd "$(dirname "$0")/../tools" && pwd)"
rounds="${ROUNDS:-25}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# The puzzles here are stubs the validator refuses, so the script runs without push_checks.py, which would hold
# them back, and push_fold.py, whose start is most of a round; tests/test_push_puzzle_holds.sh is the test of what it holds.
mkdir "$tmp/tools"
ln -s "$here"/* "$tmp/tools/"
rm "$tmp/tools/push_checks.py" "$tmp/tools/push_fold.py"
push="$tmp/tools/push_puzzle_commit.sh"

g() { git -c user.name=t -c user.email=t@t -c advice.detachedHead=false "$@"; }
# The script under test runs plain git, which CI gives no identity to commit with.
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
git init -q --bare -b master "$tmp/origin.git"
g clone -q "$tmp/origin.git" "$tmp/seed" 2>/dev/null
mkdir -p "$tmp/seed/puzzles/s/2026"
echo 0 >"$tmp/seed/puzzles/s/2026/sibling.json"
echo 0 >"$tmp/seed/other.txt"
g -C "$tmp/seed" add -A && g -C "$tmp/seed" commit -qm seed && g -C "$tmp/seed" push -q origin HEAD:master
g clone -q "$tmp/origin.git" "$tmp/other"
g clone -q "$tmp/origin.git" "$tmp/burn"
g -C "$tmp/burn" checkout -q --detach

old_push() {
  git fetch -q origin master && g rebase -q --autostash origin/master &&
    git push -q origin HEAD:master
}

# $1 old|new. Prints how many rounds failed.
run() {
  local how="$1" i fails=0 wedged=0
  cd "$tmp/burn" || exit 1
  ( while :; do echo "$RANDOM" >puzzles/s/2026/sibling.json; sleep 0.01; done ) >/dev/null 2>&1 &
  writer=$!
  for i in $(seq "$rounds"); do
    echo "$how $i" >>"$tmp/other/other.txt"
    g -C "$tmp/other" commit -qam "other $how $i"
    g -C "$tmp/other" pull -q --rebase origin master >/dev/null 2>&1
    g -C "$tmp/other" push -q origin HEAD:master 2>/dev/null
    echo "{}" >"puzzles/s/2026/$how-$i.json"
    g add -- "puzzles/s/2026/$how-$i.json"
    g commit -qm "Annotate $how-$i" -- "puzzles/s/2026/$how-$i.json"
    if [ "$how" = old ]; then
      old_push >>"$tmp/old.err" 2>&1 || fails=$((fails + 1))
      # Unwedge, with the writer paused, so the next round can try again; its
      # rebase carries this round's commit along.
      kill -STOP "$writer"
      if [ -d "$(git rev-parse --git-dir)/rebase-merge" ]; then
        wedged=$((wedged + 1))
        g rebase --abort >/dev/null 2>&1 || rm -rf "$(git rev-parse --git-dir)/rebase-merge"
      fi
      [ -n "$(git stash list)" ] && g stash pop -q >/dev/null 2>&1
      g checkout -q -- puzzles/s/2026/sibling.json
      kill -CONT "$writer"
    else
      "$push" >>"$tmp/new.err" 2>&1 || fails=$((fails + 1))
    fi
  done
  kill "$writer"; wait "$writer" 2>/dev/null
  [ "$wedged" = 0 ] || echo "  ($wedged of those left rebase-merge/ behind)" >&2
  echo "$fails"
}

rc=0
old_fails=$(run old)
echo "old push (fetch, rebase --autostash, push): $old_fails of $rounds rounds failed, e.g.:"
grep -E "^(error|fatal)" "$tmp/old.err" | sort | uniq -c | sort -rn | head -4 | sed 's/^/    /' 
[ "$old_fails" -gt 0 ] || echo "  (the old push never lost the race this time; the checks below still hold)"

g -C "$tmp/burn" fetch -q origin master
g -C "$tmp/burn" reset -q --hard origin/master
g -C "$tmp/burn" stash clear
head_before=$(git -C "$tmp/burn" rev-parse HEAD)
new_fails=$(run new)
echo "new push (tools/push_puzzle_commit.sh):        $new_fails of $rounds rounds failed"
[ "$new_fails" = 0 ] || { echo "FAIL: push_puzzle_commit.sh failed with a sibling writing:"; sort "$tmp/new.err" | uniq -c | sort -rn | head -5; rc=1; }

cd "$tmp/burn" || exit 1
git fetch -q origin master
missing=0
for i in $(seq "$rounds"); do
  git cat-file -e "origin/master:puzzles/s/2026/new-$i.json" 2>/dev/null || missing=$((missing + 1))
  git cat-file -p origin/master:other.txt | grep -x "new $i" >/dev/null || { echo "FAIL: other clone's line $i was reverted"; rc=1; }
done
[ "$missing" = 0 ] || { echo "FAIL: $missing puzzles never reached origin/master"; rc=1; }
[ "$(git rev-list --count "$head_before..HEAD")" = "$rounds" ] ||
  { echo "FAIL: HEAD moved: the push touched the local branch"; rc=1; }
git diff --quiet HEAD -- puzzles/s/2026/sibling.json &&
  { echo "FAIL: the sibling's uncommitted write was swept away"; rc=1; }
[ -d "$(git rev-parse --git-dir)/rebase-merge" ] && { echo "FAIL: a rebase was left behind"; rc=1; }
[ -z "$(git stash list)" ] || { echo "FAIL: something was stashed"; rc=1; }

# The quiet-tree catch-up the burn does after a wave: the local copies drop out.
g rebase -q --autostash origin/master >/dev/null 2>&1
[ "$(git rev-list --count origin/master..HEAD)" = 0 ] ||
  { echo "FAIL: after the rebase, local commits were not recognised as already pushed"; rc=1; }

# An upstream edit to the same file conflicts; it must be refused, not reverted.
echo "{}" >puzzles/s/2026/clash.json && g add -A -- puzzles && g commit -qm clash-base -- puzzles/s/2026/clash.json
git push -q origin HEAD:master
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
echo '{"a":1}' >"$tmp/other/puzzles/s/2026/clash.json"
g -C "$tmp/other" commit -qam "other edits clash" && g -C "$tmp/other" push -q origin HEAD:master
echo '{"b":2}' >puzzles/s/2026/clash.json
g commit -qm "Annotate clash" -- puzzles/s/2026/clash.json
if "$push" 2>/dev/null; then
  echo "FAIL: a conflicting edit was pushed over the other clone's"; rc=1
fi
git fetch -q origin master
[ "$(git cat-file -p origin/master:puzzles/s/2026/clash.json)" = '{"a":1}' ] ||
  { echo "FAIL: origin's clash.json changed"; rc=1; }

# A promotion racing a re-read of its clues-only file (the book reader re-writes
# clues_only/X.json while the burn deletes it and files puzzles/.../X.json) is a
# modify/delete conflict: the promotion must still land, the clues-only copy
# must stay gone, and the re-read's text must reach the puzzle only where the
# filed clue is still the old reading.
# $1 file, $2..: across clue texts then "|" then down clue texts.
clues_only() {
  python3 - "$@" <<'EOF'
import json, sys
path, rest = sys.argv[1], sys.argv[2:]
cut = rest.index("|")
clue = lambda t: {"clue": {"text": t, "enumeration": "4"}, "length": 4}
rec = {"id": "bk-1", "clues": {"across": [clue(t) for t in rest[:cut]],
                              "down": [clue(t) for t in rest[cut + 1:]]}}
open(path, "w", encoding="utf-8").write(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
EOF
}
# $1 file, $2..: "<number><a|d>=<text>[=<definition>]".
promoted() {
  python3 - "$@" <<'EOF'
import json, sys
entries = []
for spec in sys.argv[2:]:
    key, text, *defn = spec.split("=")
    e = {"number": int(key[:-1]), "direction": {"a": "across", "d": "down"}[key[-1]],
         "clue": {"text": text, "enumeration": "4"}}
    if defn:
        e["annotation"] = {"definitions": [{"text": defn[0], "at": text.index(defn[0])}]}
    entries.append(e)
open(sys.argv[1], "w", encoding="utf-8").write(
    json.dumps({"id": "bk-1", "entries": entries}, indent=1, ensure_ascii=False) + "\n")
EOF
}
clue_of() {  # $1 rev, $2 number+direction letter
  git cat-file -p "$1:puzzles/bk/2009/bk-1.json" | python3 -c "
import json,sys; k=sys.argv[1]
print([e['clue']['text'] for e in json.load(sys.stdin)['entries']
       if f\"{e['number']}{e['direction'][0]}\" == k][0])" "$2"
}
race_setup() {  # a fresh clues-only bk-1 on origin, both clones on it
  cd "$tmp/burn" || exit 1
  git fetch -q origin master && g reset -q --hard origin/master
  git rm -rq --ignore-unmatch puzzles/bk clues_only >/dev/null
  mkdir -p clues_only/bk
  clues_only clues_only/bk/bk-1.json "Fish’s tale" "Odd shrib" "Bird’s nest" "|" "Crow’s feet"
  g add -A -- clues_only puzzles && g commit -qm "hold bk-1" -- clues_only puzzles
  git push -q origin HEAD:master
  g -C "$tmp/other" fetch -q origin master && g -C "$tmp/other" reset -q --hard origin/master
}
# The re-read straightens quotes in 1a, 7a (where the filed clue still has the
# old text) and 2d (filed with a fix), and leaves 4a's OCR slip alone.
reread() { clues_only "$1" "Fish's tale" "Odd shrib" "Bird's nest" "|" "Crow's feet"; }
promote() {  # in $1's tree
  mkdir -p "$1/puzzles/bk/2009" && git -C "$1" rm -q clues_only/bk/bk-1.json
  # 7a's annotation names "Bird’s" as its definition, which the re-read loses.
  promoted "$1/puzzles/bk/2009/bk-1.json" "1a=Fish’s tale" "4a=Odd shrub" \
    "7a=Bird’s nest=Bird’s" "2d=Crow's feet!"
  g -C "$1" add puzzles/bk/2009/bk-1.json
}

race_setup
reread "$tmp/other/clues_only/bk/bk-1.json"
g -C "$tmp/other" commit -qam "Read bk (so far)" && g -C "$tmp/other" push -q origin HEAD:master
promote "$tmp/burn"
g commit -qm "Annotate bk-1" -- puzzles/bk clues_only/bk
"$push" 2>"$tmp/race.err" || { echo "FAIL: a promotion racing a re-read was not pushed:"; cat "$tmp/race.err"; rc=1; }
git fetch -q origin master
git cat-file -e origin/master:clues_only/bk/bk-1.json 2>/dev/null &&
  { echo "FAIL: the re-read resurrected clues_only/bk/bk-1.json"; rc=1; }
[ "$(clue_of origin/master 1a)" = "Fish's tale" ] || { echo "FAIL: 1a did not take the re-read: $(clue_of origin/master 1a)"; rc=1; }
[ "$(clue_of origin/master 4a)" = "Odd shrub" ] || { echo "FAIL: 4a lost the annotator's fix"; rc=1; }
[ "$(clue_of origin/master 7a)" = "Bird’s nest" ] || { echo "FAIL: 7a took a re-read its annotation does not fit"; rc=1; }
[ "$(clue_of origin/master 2d)" = "Crow's feet!" ] || { echo "FAIL: 2d lost the annotator's fix"; rc=1; }
grep -q "7a: kept" "$tmp/race.err" || { echo "FAIL: the dropped 7a re-read was not reported"; rc=1; }

# The reverse: the reader's commit re-writes a clues-only file origin has
# promoted. The promotion stands; the re-read must not bring the file back.
race_setup
promote "$tmp/other"
g -C "$tmp/other" commit -qm "Annotate bk-1" && g -C "$tmp/other" push -q origin HEAD:master
reread clues_only/bk/bk-1.json
g commit -qm "Read bk (so far)" -- clues_only/bk/bk-1.json
"$push" 2>"$tmp/race.err" || { echo "FAIL: a re-read racing a promotion was refused:"; cat "$tmp/race.err"; rc=1; }
git fetch -q origin master
git cat-file -e origin/master:clues_only/bk/bk-1.json 2>/dev/null &&
  { echo "FAIL: a re-read resurrected a promoted puzzle's clues_only file"; rc=1; }
[ "$(clue_of origin/master 1a)" = "Fish's tale" ] || { echo "FAIL: reverse: 1a did not take the re-read"; rc=1; }
[ "$(clue_of origin/master 4a)" = "Odd shrub" ] || { echo "FAIL: reverse: 4a lost the annotator's fix"; rc=1; }

# A reader whose tree never saw the puzzle adds a clues-only file for it (book-26100, 01-01): no conflict, and the
# filed puzzle stands alone. What else the commit holds goes out.
race_setup
g rm -q clues_only/bk/bk-1.json && g commit -qm "No bk-1 yet" && git push -q origin HEAD:master
g -C "$tmp/other" fetch -q origin master && g -C "$tmp/other" reset -q --hard origin/master
mkdir -p "$tmp/other/puzzles/bk/2009"
promoted "$tmp/other/puzzles/bk/2009/bk-1.json" "1a=Fish’s tale"
sed -i 's/^   "number"/   "position": {"x": 0, "y": 0},\n   "length": 4,\n&/' "$tmp/other/puzzles/bk/2009/bk-1.json"
g -C "$tmp/other" add puzzles/bk && g -C "$tmp/other" commit -qm "File bk-1" && g -C "$tmp/other" push -q origin HEAD:master
mkdir -p clues_only/bk
reread clues_only/bk/bk-1.json
sed 's/bk-1/bk-2/' clues_only/bk/bk-1.json >clues_only/bk/bk-2.json
g add clues_only/bk && g commit -qm "Read bk (so far)" -- clues_only/bk
"$push" 2>"$tmp/race.err" || { echo "FAIL: a late reading of a filed puzzle was refused:"; cat "$tmp/race.err"; rc=1; }
git fetch -q origin master
git cat-file -e origin/master:clues_only/bk/bk-1.json 2>/dev/null &&
  { echo "FAIL: a late reading left a clues-only copy of a filed puzzle"; cat "$tmp/race.err"; rc=1; }
git cat-file -e origin/master:clues_only/bk/bk-2.json 2>/dev/null ||
  { echo "FAIL: the reading beside a filed puzzle's was lost"; cat "$tmp/race.err"; rc=1; }

# An annotation whose puzzle origin changed in a field the commit also touched
# (10-13: genius files re-dated / given setters on master while the burn
# annotated them) is re-applied onto origin's file, not refused: origin's
# fields stand, the commit's annotation lands.
ann_puzzle() {  # $1 file, $2 date, $3 setter or "", $4 annotation of 1a or ""
  python3 - "$@" <<'EOF'
import json, sys
f, date, setter, ann = sys.argv[1:5]
e1 = {"number": 1, "direction": "across", "clue": {"text": "Fish tale"}, "solution": "COD"}
if ann:
    e1["annotation"] = {"definition": ann}
p = {"id": "nn-1", "date": date, "entries": [e1, {"number": 2, "direction": "down",
     "clue": {"text": "Odd shrub"}, "solution": "BUSH"}]}
if setter:
    p["setter"] = setter
if ann:
    p["annotatedBy"] = ["model"]
open(f, "w").write(json.dumps(p, indent=1) + "\n")
EOF
}
mkdir -p puzzles/nn
ann_puzzle puzzles/nn/nn-1.json 2011-07-01 "" ""
g add puzzles/nn && g commit -qm "File nn-1" -- puzzles/nn && "$push" 2>/dev/null
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
ann_puzzle "$tmp/other/puzzles/nn/nn-1.json" 2011-07-18 Setter ""
g -C "$tmp/other" commit -qam "Re-date nn-1" && g -C "$tmp/other" push -q origin HEAD:master
ann_puzzle puzzles/nn/nn-1.json 2011-07-02 "" "Fish"
g commit -qm "Annotate nn-1" -- puzzles/nn/nn-1.json
"$push" 2>"$tmp/reapply.err" || { echo "FAIL: an annotation was refused over origin's re-date:"; cat "$tmp/reapply.err"; rc=1; }
git fetch -q origin master
python3 - <<EOF || rc=1
import json, subprocess
p = json.loads(subprocess.check_output(["git", "show", "origin/master:puzzles/nn/nn-1.json"]))
bad = []
if p.get("date") != "2011-07-18": bad.append(f"origin's date lost: {p.get('date')}")
if p.get("setter") != "Setter": bad.append("origin's setter lost")
if (p["entries"][0].get("annotation") or {}).get("definition") != "Fish": bad.append("annotation not re-applied")
if p.get("annotatedBy") != ["model"]: bad.append("annotatedBy not carried")
for b in bad: print("FAIL: reapply:", b)
raise SystemExit(1 if bad else 0)
EOF
grep -q "kept origin's value" "$tmp/reapply.err" || { echo "FAIL: reapply did not report the field origin kept"; rc=1; }

# A batch commit ("Annotate N puzzles: ..." from the burn's bags) holds several
# puzzle files. Origin re-dated two of them: both are re-applied in the one
# replay, the third merges cleanly, and origin gets ONE commit.
mkdir -p puzzles/mm
for n in 1 2 3; do ann_puzzle "puzzles/mm/mm-$n.json" 2011-07-01 "" ""; done
g add puzzles/mm && g commit -qm "File mm" -- puzzles/mm && "$push" 2>/dev/null
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
for n in 1 2; do ann_puzzle "$tmp/other/puzzles/mm/mm-$n.json" 2011-07-18 Setter ""; done
g -C "$tmp/other" commit -qam "Re-date mm" && g -C "$tmp/other" push -q origin HEAD:master
for n in 1 2 3; do ann_puzzle "puzzles/mm/mm-$n.json" 2011-07-02 "" "Fish$n"; done
g commit -qm "Annotate 3 puzzles: mm-1 mm-2 mm-3" -- puzzles/mm
git fetch -q origin master
before=$(git rev-list --count origin/master)
"$push" 2>"$tmp/batch.err" || { echo "FAIL: a 3-puzzle batch was refused:"; cat "$tmp/batch.err"; rc=1; }
git fetch -q origin master
[ "$(( $(git rev-list --count origin/master) - before ))" = 1 ] || { echo "FAIL: the batch did not reach origin as one commit"; rc=1; }
python3 - <<EOF || rc=1
import json, subprocess
bad = []
for n, date in ((1, "2011-07-18"), (2, "2011-07-18"), (3, "2011-07-02")):
    p = json.loads(subprocess.check_output(["git", "show", f"origin/master:puzzles/mm/mm-{n}.json"]))
    if p.get("date") != date: bad.append(f"mm-{n} date {p.get('date')}, want {date}")
    if (p["entries"][0].get("annotation") or {}).get("definition") != f"Fish{n}": bad.append(f"mm-{n} annotation missing")
for b in bad: print("FAIL: batch:", b)
raise SystemExit(1 if bad else 0)
EOF

# telegraph-15592 (12-09): the commit corrected a misread printed answer (TASK to TACK) and filed its row of
# tools/data/source_answer_wrong/; origin meanwhile published a key. Origin's answer stands, so the row does not
# land; the row of a light that came out as the commit has it does.
key_puzzle() {  # $1 file, $2 origin, $3 answer of 1d or "", $4 answer of 2d, $5 annotation or ""
  python3 - "$@" <<'EOF'
import json, sys
f, origin, one, two, ann = sys.argv[1:6]
es = [{"number": n, "direction": "down", "length": length, "clue": {"text": f"Clue {n}"}, **({"solution": s} if s else {}),
       **({"annotation": {"definition": ann}} if ann else {})} for n, s, length in ((1, one, 4), (2, two, 3))]
s = {"origin": origin, **({"model": "m"} if origin == "model" else {})}
open(f, "w").write(json.dumps({"id": "kk-1", "solutions": s, "entries": es}, indent=1) + "\n")
EOF
}
why="the page crop shows the printed answer, not the one served"
mkdir -p puzzles/kk tools/data/source_answer_wrong
key_puzzle puzzles/kk/kk-1.json unsolved "" CAT ""
echo '{"id": "kk-0", "entries": [{"number": 1, "direction": "down", "length": 1, "solution": "B"}]}' >puzzles/kk/kk-0.json
printf '{\n "kk-0/1-down": ["A", "B", "%s"]\n}\n' "$why" >tools/data/source_answer_wrong/kk-00.json
g add puzzles/kk tools/data/source_answer_wrong && g commit -qm "File kk-1" -- puzzles/kk tools/data/source_answer_wrong && "$push" 2>/dev/null
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
key_puzzle "$tmp/other/puzzles/kk/kk-1.json" published TASK COD ""
g -C "$tmp/other" commit -qam "Key kk-1" && g -C "$tmp/other" push -q origin HEAD:master
key_puzzle puzzles/kk/kk-1.json model TACK COD Fish
printf '{\n "kk-0/1-down": ["A", "B", "%s"],\n "kk-1/1-down": ["TASK", "TACK", "%s"],\n "kk-1/2-down": ["CAT", "COD", "%s"]\n}\n' "$why" "$why" "$why" >tools/data/source_answer_wrong/kk-00.json
g commit -qm "Annotate kk-1" -- puzzles/kk tools/data/source_answer_wrong
"$push" 2>"$tmp/rows.err" || { echo "FAIL: kk-1's hints were refused over origin's key:"; cat "$tmp/rows.err"; rc=1; }
git fetch -q origin master
python3 - <<EOF || rc=1
import json, subprocess
def at(p): return json.loads(subprocess.check_output(["git", "show", "origin/master:" + p]))
p, rows = at("puzzles/kk/kk-1.json"), at("tools/data/source_answer_wrong/kk-00.json")
bad = []
if [e.get("solution") for e in p["entries"]] != ["TASK", "COD"]: bad.append("origin's key lost")
if ["annotation" in e for e in p["entries"]] != [False, True]: bad.append("wrong lights annotated")
if sorted(rows) != ["kk-0/1-down", "kk-1/2-down"]: bad.append(f"rows {sorted(rows)}")
for b in bad: print("FAIL: rows:", b)
raise SystemExit(1 if bad else 0)
EOF

# A batch where one puzzle cannot be replayed (origin deleted mm-5): the commit
# still exits CONFLICT, but the other puzzle's annotation is published, and
# mm-5 is not resurrected.
for n in 4 5; do ann_puzzle "puzzles/mm/mm-$n.json" 2011-07-01 "" ""; done
g add puzzles/mm && g commit -qm "File mm 4 5" -- puzzles/mm && "$push" 2>/dev/null
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
g -C "$tmp/other" rm -q puzzles/mm/mm-5.json
g -C "$tmp/other" commit -qm "Delete mm-5" && g -C "$tmp/other" push -q origin HEAD:master
for n in 4 5; do ann_puzzle "puzzles/mm/mm-$n.json" 2011-07-02 "" "Fish$n"; done
printf '{\n "mm-4/1-across": ["A", "COD", "why"],\n "mm-5/1-across": ["A", "COD", "why"]\n}\n' >tools/data/source_answer_wrong/mm-00.json
g add tools/data/source_answer_wrong/mm-00.json
g commit -qm "Annotate 2 puzzles: mm-4 mm-5" -- puzzles/mm tools/data/source_answer_wrong/mm-00.json
"$push" 2>"$tmp/batch2.err"
[ $? = 3 ] || { echo "FAIL: a batch with a conflicting puzzle did not exit CONFLICT"; cat "$tmp/batch2.err"; rc=1; }
git fetch -q origin master
git cat-file -p origin/master:puzzles/mm/mm-4.json | grep Fish4 >/dev/null ||
  { echo "FAIL: the conflicting puzzle held back the batch's other puzzle"; cat "$tmp/batch2.err"; rc=1; }
case "$(git cat-file -p origin/master:tools/data/source_answer_wrong/mm-00.json)" in
  *mm-5*) echo "FAIL: the left-out mm-5's row was published without it"; rc=1 ;;
  *mm-4*) ;;
  *) echo "FAIL: mm-4's row was left out with mm-5's"; rc=1 ;;
esac
git cat-file -e origin/master:puzzles/mm/mm-5.json 2>/dev/null &&
  { echo "FAIL: the deleted mm-5 was resurrected"; rc=1; }

# The same puzzle annotated twice at once (12-05 timesjumbo-445: the daily run
# and the burn). Origin's copy is whole, the replayed one differs on every light
# and in the shared source_clue_wrong row for one of them. The replay is dropped
# as already done: no CONFLICT, origin's puzzle and rows stand byte for byte.
mkdir -p puzzles/cc tools/data/source_clue_wrong
g config merge.json-keys.driver "python3 $here/json_merge.py %O %A %B"
printf 'tools/data/source_clue_wrong/*.json merge=json-keys\n' >.gitattributes
g -C "$tmp/other" config merge.json-keys.driver "python3 $here/json_merge.py %O %A %B"
cc_puzzle() {  # $1 file, $2 annotation tag or "", $3 clue text of 2-down
  python3 - "$@" <<'EOF'
import json, sys
f, tag, clue2 = sys.argv[1:4]
es = [{"number": 1, "direction": "across", "clue": {"text": "Fish tale"}, "solution": "COD"},
      {"number": 2, "direction": "down", "clue": {"text": clue2}, "solution": "BUSH"}]
if tag:
    for e in es:
        e["annotation"] = {"definition": f"{tag}{e['number']}"}
open(f, "w").write(json.dumps({"id": "cc-1", "date": "2011-07-01", "entries": es,
                               **({"annotatedBy": ["model"]} if tag else {})}, indent=1) + "\n")
EOF
}
cc_rows() {  # $1 file, $2 text of the 2-down row
  python3 - "$@" "$here" <<'EOF'
import json, sys
sys.path.insert(0, sys.argv[3])
from json_merge import dump_lines
open(sys.argv[1], "w").write(dump_lines({"cc-1/9-down": ["a", "b", "c"], "cc-1/2-down": ["Odd shrub", "Odd shrub", sys.argv[2]]}))
EOF
}
cc_puzzle puzzles/cc/cc-1.json "" "Odd shrub"
cc_rows tools/data/source_clue_wrong/cc-00.json base
g add -A puzzles/cc tools/data .gitattributes && g commit -qm "File cc-1" -- puzzles/cc tools/data .gitattributes && "$push" 2>/dev/null
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
mkdir -p "$tmp/other/tools/data/source_clue_wrong"
cc_puzzle "$tmp/other/puzzles/cc/cc-1.json" Origin "Odd shrub!"
cc_rows "$tmp/other/tools/data/source_clue_wrong/cc-00.json" origin-row
g -C "$tmp/other" commit -qam "Annotate cc-1 (the nightly)" && g -C "$tmp/other" push -q origin HEAD:master
cc_puzzle puzzles/cc/cc-1.json Burn "Odd shrub"
cc_rows tools/data/source_clue_wrong/cc-00.json burn-row
g commit -qm "Annotate cc-1" -- puzzles/cc/cc-1.json tools/data/source_clue_wrong/cc-00.json
git fetch -q origin master
before=$(git rev-parse origin/master)
"$push" 2>"$tmp/twice.err" || { echo "FAIL: a puzzle origin already annotated was refused or alerted (rc $?):"; cat "$tmp/twice.err"; rc=1; }
git fetch -q origin master
[ "$(git rev-parse origin/master)" = "$before" ] ||
  { echo "FAIL: replaying a copy origin already has changed origin"; cat "$tmp/twice.err"; rc=1; }
git show origin/master:puzzles/cc/cc-1.json | grep Origin2 >/dev/null || { echo "FAIL: origin's annotation of 2-down was lost"; rc=1; }
git show origin/master:puzzles/cc/cc-1.json | grep Burn >/dev/null && { echo "FAIL: the replayed annotation replaced origin's"; rc=1; }
git show origin/master:tools/data/source_clue_wrong/cc-00.json | grep origin-row >/dev/null ||
  { echo "FAIL: the replay overwrote origin's source_clue_wrong row"; rc=1; }
git show origin/master:tools/data/source_clue_wrong/cc-00.json | grep burn-row >/dev/null &&
  { echo "FAIL: the replayed source_clue_wrong row reached origin"; rc=1; }

# A repair-queue shard this commit empties (deletes) while origin adds a row (12-08): the puzzle is
# published, and origin's shard stands.
mkdir -p tools/data/shape_reannotate
shard=tools/data/shape_reannotate/qq-00.json
git checkout -q --detach origin/master
mkdir -p puzzles/qq "$(dirname "$shard")"
printf '[\n{"id": "qq-1#1a", "reason": "x"}\n]\n' >"$shard"
g add "$shard" && g commit -qm "Queue qq-1" -- "$shard" && "$push" 2>/dev/null
g -C "$tmp/other" pull -q --rebase origin master 2>/dev/null
printf '[\n{"id": "qq-1#1a", "reason": "x"},\n{"id": "qq-2#3d", "reason": "y"}\n]\n' >"$tmp/other/$shard"
g -C "$tmp/other" commit -qam "Requeue qq-2" && g -C "$tmp/other" push -q origin HEAD:master
rm "$shard"; echo '{"id": "qq-9"}' >puzzles/qq/qq-9.json
g add -A puzzles/qq "$shard" && g commit -qm "Annotate qq-9" -- puzzles/qq "$shard"
"$push" 2>"$tmp/shard.err" || { echo "FAIL: a queue shard emptied here and changed on origin was refused (rc $?):"; cat "$tmp/shard.err"; rc=1; }
git fetch -q origin master
git cat-file -e origin/master:puzzles/qq/qq-9.json 2>/dev/null || { echo "FAIL: the emptied shard held back its puzzle"; cat "$tmp/shard.err"; rc=1; }
git show "origin/master:$shard" 2>/dev/null | grep 'qq-2#3d' >/dev/null || { echo "FAIL: origin's new queue row was lost"; rc=1; }

[ "$rc" = 0 ] && echo "PASS"
exit "$rc"
