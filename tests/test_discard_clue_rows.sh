#!/bin/bash
# Does discarding a run take its SOURCE_CLUE_WRONG rows with it?
#
#     bash tests/test_discard_clue_rows.sh
#
# discard_puzzle is read out of tools/puzzle_worker.sh and run in a scratch
# git tree holding this repo's tools and one puzzle. A run is simulated: it
# prints a corrected clue into the puzzle and files the row, and another files
# a row whose served text the file never held. After the discard:
#   - the puzzle file is back as committed;
#   - every SOURCE_CLUE_WRONG row for it names a clue the file shows, which is
#     what tests/test_source_answer_wrong.py holds CI to;
#   - the rows committed with its earlier annotation are kept;
#   - tools/data/source_clue_wrong/ is byte for byte as committed;
#   - a puzzle the run wrote new is removed, with its rows.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fails=0
check() {  # check <what> <expected> <got>
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi
}

tree="$(mktemp -d)"
trap 'rm -rf "$tree"' EXIT
mkdir -p "$tree/tools" "$tree/puzzles/times/1984"
cp "$REPO"/tools/*.py "$tree/tools/"
mkdir -p "$tree/tools/data"
# The tables own_rows splices are real files, since git stores a symlink's
# target; the rest are linked.
owned=$(cd "$REPO/tools" && python3 -c 'import own_rows; print(" ".join(own_rows.DATA_PATHS))')
for f in "$REPO"/tools/data/*; do
  case " $owned " in
    *" tools/data/${f##*/} "*) cp -r "$f" "$tree/tools/data/" ;;
    *) ln -s "$f" "$tree/tools/data/" ;;
  esac
done
PID=times-16348
cp "$REPO/puzzles/times/1984/$PID.json" "$tree/puzzles/times/1984/"
cd "$tree" || exit 1
git init -q && git add -A && git -c user.name=t -c user.email=t@t commit -qm base

eval "$(sed -n '/^puzzle_spec() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^clues_spec() {/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^puzzle_specs() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^restore_puzzle() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n "/^under_index_lock() {/,/^}/p" "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^worker_salvage() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^discard_puzzle() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^discard_carried() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
declare -A WORKER_CARRIED=()
SALVAGE_ROOT="$tree/.git/salvage"
ALERTS="$tree/alerts"
alert() { echo "$*" >>"$ALERTS"; }

# The run: a printed clue in the file plus its row, a row whose served text the
# file never held, and a new puzzle with a row of its own.
PYTHONPATH=tools python3 - "$PID" <<'PY'
import json, sys
from pathlib import Path
import fetch_puzzle as fetcher
from groups import entry_id

pid = sys.argv[1]
path = fetcher.puzzle_paths.find(pid)
puzzle = json.loads(path.read_text())
held = {e for (p, e) in fetcher.SOURCE_CLUE_WRONG if p == pid}
fresh = [e for e in puzzle["entries"] if entry_id(e) not in held][:2]
printed, mismatched = fresh
printed["clue"]["text"] = "Mended " + printed["clue"]["text"]
path.write_text(json.dumps(puzzle, indent=2) + "\n")
new = Path("puzzles/times/1984/times-99999.json")
new.write_text(path.read_text().replace(pid, "times-99999"))

from json_merge import dump_lines

import sharded_table
rows = sharded_table.load("source_clue_wrong")
rows[f"{pid}/{entry_id(printed)}"] = [printed["clue"]["text"][7:], printed["clue"]["text"],
                                     "OCR misread: simulated by test_discard_clue_rows"]
rows[f"{pid}/{entry_id(mismatched)}"] = ["A served text the file never held",
                                        "A printed text the file never held",
                                        "OCR misread: simulated by test_discard_clue_rows"]
rows["times-99999/1-across"] = ["Served", "Printed",
                                "OCR misread: simulated by test_discard_clue_rows"]
sharded_table.save("source_clue_wrong", rows)
PY
git add -N -- tools/data   # the new puzzle's shard is a new file: make diff show it
check "the simulated run filed three rows" "3" \
  "$(git diff -U0 -- tools/data | grep -c '^+ "times-\(16348\|99999\)/')"

discard_puzzle "$PID"
discard_puzzle times-99999

git reset -q -- tools/data
check "the puzzle file is back as committed" "" "$(git status --porcelain -- puzzles)"
check "the table is byte for byte as committed" "" "$(git diff --stat -- tools/data)"
check "no alert" "" "$(cat "$ALERTS" 2>/dev/null)"

out=$(PYTHONPATH=tools python3 - "$PID" <<'PY'
import sys
import fetch_puzzle as fetcher
from groups import entry_id

pid = sys.argv[1]
shown = {entry_id(e): e["clue"]["text"]
         for e in fetcher.read_puzzle_file(fetcher.puzzle_paths.find(pid))["entries"]}
rows = {e: printed for (p, e), (_s, printed, _w) in fetcher.SOURCE_CLUE_WRONG.items() if p == pid}
bad = [e for e, printed in rows.items()
       if fetcher.clue_words(shown.get(e)) != fetcher.clue_words(printed)]
print("KEPT", len(rows))
print("BAD", " ".join(bad) or "none")
print("NEW", sum(p == "times-99999" for p, _ in fetcher.SOURCE_CLUE_WRONG))
PY
)
field() { awk -v k="$1" '$1==k {$1=""; sub(/^ /, ""); print}' <<<"$out"; }
check "every row left for the puzzle names a clue its file shows" "none" "$(field BAD)"
check "the rows committed with its annotation are kept" \
  "$(cat "$REPO"/tools/data/source_clue_wrong/*.json | grep -c "\"$PID/")" "$(field KEPT)"
check "a new puzzle's rows go with it" "0" "$(field NEW)"

# A row the run filed and a sibling already committed is dropped all the same:
# the table must agree with the file, whatever HEAD holds.
python3 - <<'PY'
import json, sys
sys.path.insert(0, "tools")
import sharded_table
rows = sharded_table.load("source_clue_wrong")
rows["times-16348/1-across"] = ["Served", "Printed",
                                "OCR misread: simulated by test_discard_clue_rows"]
sharded_table.save("source_clue_wrong", rows)
PY
git -c user.name=t -c user.email=t@t commit -qam sibling
discard_puzzle "$PID"
check "a row a sibling already committed is dropped too" "0" \
  "$(cat tools/data/source_clue_wrong/*.json | grep -c '"times-16348/1-across"')"

[ "$fails" = 0 ] && echo "discard_clue_rows: all checks passed" \
  || echo "discard_clue_rows: $fails FAILED"
exit $((fails > 0))
