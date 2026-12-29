#!/bin/bash
# Does the cold-solve queue skip a grid there is nothing to read in?
#
# A model cannot solve a puzzle whose clues the paper printed blank, so handing
# it one costs a full run and ends in an alert blaming the solver for a hole in
# the data. The index says how much clue text each puzzle actually has, and the
# selection line in tools/daily_update.sh (prereset_plan.nightly_solve) is read
# OUT of that file and driven against a made-up index here, rather than
# copied — a queue rule asserted against a copy is a rule about the copy.
#
#     bash tests/test_solve_queue_clues.sh
#
# Three things, and each fails on its own: the index carries the counts, the
# counts agree with the puzzle files, and the queue drops what it cannot read
# while every other reason a puzzle leaves the queue still works.
set -uo pipefail
cd "$(dirname "$0")/.."
REPO="$PWD"
. "$REPO/tests/_check.sh"
check() { got_want_indented "$@"; }

pick=$(grep '^unsolved=\$(solve_pick ' tools/daily_update.sh)
pick_fn=$(sed -n '/^solve_pick() {/,/^}/p' tools/daily_update.sh)
[ -n "$pick" ] && [ -n "$pick_fn" ] ||
  { echo "FAIL: the solve-queue block is no longer where this test reads it from"; exit 1; }

echo "the queue reads an index this checkout wrote"
# puzzles/index.json is generated and untracked, and the queue reads a missing
# field as a puzzle with nothing wrong. So an index left behind by older code
# answers "fine" for every puzzle. The tick rebuilds it detached, and reads it
# only once a rebuild by this checkout's indexer has finished (index_ready).
reindex_at=$(grep -n '^if ! index_ready; then$' tools/daily_update.sh |
             cut -d: -f1 | head -1)
select_at=$(grep -n '^unsolved=\$(solve_pick ' tools/daily_update.sh | cut -d: -f1 | head -1)
check "the index is rebuilt before the queue is chosen" \
  "$([ -n "$reindex_at" ] && [ "$reindex_at" -lt "$select_at" ] && echo yes || echo no)" yes

echo "the index counts the clues a solver can read, per puzzle"
# Straight at the function the index is built from, so this still says what the
# field means on a day the corpus holds no puzzle with a gap in it.
out=$(python3 - <<'EOF'
import sys
sys.path.insert(0, "tools")
from puzzle_io import clue_coverage
p = {"entries": [{"clue": {"text": "Vehicle for a comeback", "enumeration": "3"}},    # readable
                 {"clue": {"enumeration": "8", "missing": True}},       # printed blank
                 {"clue": {"text": "␣␣ 9", "enumeration": "5"}}]}        # bare cross-reference
c = clue_coverage(p)
print(f"{c['present']}/{c['total']}")
EOF
) || out="raised: $out"
check "a blank clue is unreadable, a cross-reference is not" \
  "$out" "2/3"

echo "and every puzzle on disk is counted the same way in puzzles/index.json"
# A small corpus of its own, indexed by the same reindex(): the whole corpus is 57k files and a
# full --reindex of it was a minute of this test, for what the field's meaning needs a few puzzles
# to show. Real filed puzzles (tools/fixtures), and copies of two with a clue blank or a clue a
# bare cross-reference, so each side of the count is met.
fix=$(mktemp -d)
out=$(python3 - "$fix" <<'EOF'
import copy, json, os, re, sys
from pathlib import Path
sys.path.insert(0, "tools")
import puzzle_paths
puzzle_paths.PUZZLE_DIR = Path(sys.argv[1]) / "puzzles"
import fetch_puzzle as F, index_build
from puzzle_io import read_puzzle_file


def put(p):
    path = puzzle_paths.file_for(p)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def blank(e):
    e["clue"].pop("text", None)
    e["clue"]["missing"] = True


made = [json.load(open(f"tools/fixtures/{n}.json")) for n in ("times-18", "listener-9", "cryptic-12575")]
for k, p in enumerate(made[:2]):
    for tag, edit in (("blank", blank), ("xref", lambda e: e["clue"].update(text="␣␣ 9"))):
        q = copy.deepcopy(p)
        q["number"] = 90000 + 10 * k + (tag == "xref")
        q["id"] = f"{p['id'].rsplit('-', 1)[0]}-{q['number']}"
        edit(q["entries"][1])
        made.append(q)
for p in made:
    put(p)
os.environ["CT_REINDEX_IDS"] = ",".join(p["id"] for p in made)   # reindex(): just these
index_build.reindex()


# Counted here rather than imported: a test that asks the writer what the writer
# wrote asserts nothing. Readable is anything left once the enumeration is off —
# "␣␣ 9 (5)" is a whole clue, cryptic-30059 14-down, and so is ")" on its own,
# the whole of CLOSE BRACKETS.
def readable(e):
    return bool(re.sub(r"\([\d,\-. ]*\)", "", e["clue"].get("text", "")).strip())


want = {}
for path in puzzle_paths.puzzle_files():
    p = read_puzzle_file(path)
    present, total = sum(1 for e in p["entries"] if readable(e)), len(p["entries"])
    if present < total:
        want[p["id"]] = {"present": present, "total": total}
got = {p["id"]: p["clues"] for p in json.load(open(puzzle_paths.PUZZLE_DIR / "index.json"))["puzzles"]
       if "clues" in p}
if got == want and len(want) == 2:   # the two blanks; a cross-reference is readable, the filed puzzles whole
    print(f"agreed on {len(want)}")
else:
    missing = {k: v for k, v in want.items() if got.get(k) != v}
    extra = {k: v for k, v in got.items() if k not in want}
    print("index disagrees — wrong or absent: "
          f"{dict(list(missing.items())[:4])} spurious: {dict(list(extra.items())[:4])}")
EOF
)
rm -rf "$fix"
check "the counts in the index are the counts in the files" \
  "$(printf '%s' "$out" | grep -c '^agreed on 2$')/$(printf '%s' "$out" | grep -c '^index disagrees')" "1/0"

echo "the queue takes the readable grids and leaves the rest"
# A sandbox index of its own, so nothing here depends on which puzzles the
# corpus happens to hold tonight. The failure ledger is represented by
# $solve_blocked, the one line daily_update.sh reads it into (see
# tests/test_failed_inputs.sh for the ledger itself).
sand=$(mktemp -d)
trap 'rm -rf "$sand"' EXIT
ln -s "$REPO/tools" "$sand/tools"
mkdir -p "$sand/puzzles"
python3 - "$sand/puzzles/index.json" <<'EOF'
import json, sys
# id, date, hasSolutions, clues — newest first, so a queue that ignored the clue
# counts would hand back the blank one at the head of the list. A row's `when`
# is its index keys: `date`, or a book's `year`, or neither.
rows = [("ct-blank", "2026-09-09", False, {"present": 0, "total": 28}),
        ("ct-half", "2026-09-08", False, {"present": 14, "total": 28}),
        ("ct-most", "2026-09-07", False, {"present": 15, "total": 28}),
        ("ct-gap", "2026-09-06", False, {"present": 27, "total": 28}),
        ("ct-whole", "2026-09-05", False, None),
        ("ct-tried", "2026-09-04", False, None),
        ("ct-answered", "2026-09-03", True, None),
        # A book reprint, dated only by its book's year. Newest first is the
        # rule, and a 1973 reprint is not new — it is an old FT puzzle we will
        # get to eventually. A `year` and no `date`, which the sort key has to
        # order among the days rather than crash on.
        ("ct-reprint", {"year": 1973}, False, None),
        # And a puzzle with no date at all (a cyclops not yet dated).
        ("ct-nodate", {}, False, None),
        # A series' first puzzle, older than all of them, which goes first.
        ("quiptic-1", "1999-11-23", False, None)]
json.dump({"puzzles": [
    {"id": i, **(d if isinstance(d, dict) else {"date": d}), "hasSolutions": s,
     **({"clues": c} if c else {})}
    for i, d, s, c in rows]}, open(sys.argv[1], "w"))
EOF
# Cold solves are held but for the hand requests (prereset_plan.cold_hold), so every row here is one.
python3 - "$sand/puzzles/index.json" "$sand/requests.json" <<'EOF'
import json, sys
json.dump([p["id"] for p in json.load(open(sys.argv[1]))["puzzles"]], open(sys.argv[2], "w"))
EOF
export BURN_REQUESTS="$sand/requests.json"
run() (  # the line itself against the sandbox; the skip note goes to $sand/note
  cd "$sand" && SOLVE_MAX=${1:-5} solve_blocked="ct-tried ct-answered" annotate_blocked="ct-parked" \
    burn_up="" eval "$pick_fn; $pick" 2>"$sand/note" && printf '%s\n' "$unsolved"
)
check "the blank grid and the half-blank one are not handed to a model" \
  "$(run 9)" "quiptic-1 ct-most ct-gap ct-whole ct-reprint ct-nodate"
check "and the log says why, by name and by count" \
  "$(grep -c 'ct-blank (0/28 clues), ct-half (14/28 clues)' "$sand/note")" "1"
check "a puzzle missing one clue of 28 is still a solvable grid" \
  "$(grep -c 'ct-gap\|ct-most\|ct-whole' "$sand/note")" "0"
check "a puzzle that failed on its current inputs stays out" "$(run 9 | grep -c ct-tried)" "0"
check "a puzzle with answers is still out of the queue" "$(run 9 | grep -c ct-answered)" "0"
check "SOLVE_MAX still bounds the night" "$(run 2)" "quiptic-1 ct-most"
check "a series' No 1 goes ahead of the newest-first order" \
  "$(run 9 | cut -d' ' -f1)" "quiptic-1"

echo "a year-dated reprint is queued, but behind every puzzle dated by the day"
# Both halves matter and they pull opposite ways. Dropped from the queue, a book
# nobody can date never gets solved at all; put at the front, it spends the
# night's SOLVE_MAX on a 1970s reprint while today's crossword — the one someone
# is actually looking at — waits another day. Last in the list is both.
check "it is in the queue at all" "$(run 9 | grep -c ct-reprint)" "1"
check "and it is behind every dated puzzle, ahead only of the undated" \
  "$(run 9 | tr ' ' '\n' | tail -2 | head -1)" "ct-reprint"
check "so a night short of budget spends it on the dated ones" \
  "$(run 3)" "quiptic-1 ct-most ct-gap"

echo "a second solve goes behind them all, and only where one is owed"
python3 - "$sand/puzzles/index.json" <<'EOF'
import json, sys
index = json.load(open(sys.argv[1]))
# A hinted row is asked its series (prereset_plan.row_hold), as every index row has one.
partial = {"series": "times", "hasSolutions": False, "partial": 1, "modelPartial": True}
index["puzzles"] += [
    # A model's solve left a light blank and the clue has no hint.
    {"id": "ct-again", "date": "2026-09-10", "annotated": False, "unannotated": 1, **partial},
    # Hinted whole, and no file says a solve may be asked for its light.
    {"id": "ct-999999", "date": "2026-09-11", "annotated": True, **partial},
    # Held on the annotate ledger: the hints of its solve were refused.
    {"id": "ct-parked", "date": "2026-09-12", "annotated": False, "unannotated": 1, **partial}]
json.dump(index, open(sys.argv[1], "w"))
EOF
check "the newest of them is the last picked" \
  "$(run 9)" "quiptic-1 ct-most ct-gap ct-whole ct-reprint ct-nodate ct-again"

echo "and an answerless grid joins the ANNOTATION queue by the same rule"
# Step 3a places it where the annotation would reach it; the loop solves it
# only on the way to annotating it. A dated one goes to the front, as the newest
# puzzle and the one people are looking at; a dateless reprint, which the queue
# above deliberately keeps at the back, stays there — the annotation budget is a
# slice off the front, so putting one first drops a real puzzle off the end. And
# what the cut drops is not solved either. The lines themselves are run here,
# against a stubbed has_date, rather than grepped for: an ordering asserted by
# grep is an assertion about the spelling.
place=$(awk '/^dated_unsolved="" dateless_unsolved=""$/,/^pending="\$\{fresh:\+/' tools/daily_update.sh)
[ -n "$place" ] ||
  { echo "  FAIL: the queue-placement block is no longer where this test reads it from"
    fails=$((fails + 1)); }
run_place() (  # $1 = the unsolved ids, $2 = those with a date, $3 = ANNOTATE_MAX
  unsolved=$1 dated=" $2 " ANNOTATE_MAX=${3:-9} fresh="ct-fresh" pending="ct-today ct-yesterday"
  has_date() { case "$dated" in *" $1 "*) return 0 ;; esac; return 1; }
  eval "$place" >/dev/null
  printf '%s\n' "$pending"
)
check "a dated answerless grid is annotated first after the new arrivals" \
  "$(run_place ct-new ct-new)" "ct-fresh ct-new ct-today ct-yesterday"
check "a dateless one waits behind the dated backlog" \
  "$(run_place ct-new "")" "ct-fresh ct-today ct-yesterday ct-new"
check "several keep the selection's newest-first order" \
  "$(run_place "ct-a ct-b" "ct-a ct-b")" "ct-fresh ct-a ct-b ct-today ct-yesterday"
check "ANNOTATE_MAX cuts them with the backlog, and a cut one is not queued to solve" \
  "$(run_place "ct-new ct-old" "ct-new" 2)" "ct-fresh ct-new ct-today"

[ "$fails" = 0 ] && echo "solve queue clues: all checks passed" || echo "solve queue clues: $fails FAILED"
exit $((fails > 0))
