#!/bin/bash
# Does a puzzle's commit carry its own rows of fetch_puzzle.py and no sibling's?
#
#     bash tests/test_own_rows.sh
#
# stage_puzzle and discard_puzzle are read out of tools/puzzle_worker.sh and
# run in a scratch git tree holding this repo's tools and two puzzles, both in
# flight at once as the pool runs them: each prints a corrected clue into its
# file and files rows into the one shared fetch_puzzle.py. A commits, B is
# discarded. Then:
#   - A's commit holds A's rows, and none of B's;
#   - B's rows are still in the tree after A's commit, for B's own;
#   - a shared-data checkpoint taken then (publish_shared_data) publishes the
#     other data files and none of B's rows, which its clue does not show yet;
#   - after B's discard the tree is clean, so nothing of B's reaches master;
#   - every SOURCE_CLUE_WRONG row committed names a clue its file shows, which
#     is what tests/test_source_answer_wrong.py holds CI to;
#   - a puzzle with no rows commits fetch_puzzle.py as HEAD has it.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fails=0
check() {  # check <what> <expected> <got>
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi
}

tree="$(mktemp -d)"
trap 'rm -rf "$tree"' EXIT
export PYTHONDONTWRITEBYTECODE=1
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
A=times-16348 B=times-16347
cp "$REPO/puzzles/times/1984/$A.json" "$REPO/puzzles/times/1984/$B.json" "$tree/puzzles/times/1984/"
cd "$tree" || exit 1
git init -q && git add -A && git -c user.name=t -c user.email=t@t commit -qm base
commit() { git -c user.name=t -c user.email=t@t commit -qm "$1"; }

eval "$(sed -n '/^puzzle_spec() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^clues_spec() {/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^puzzle_specs() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^restore_puzzle() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n "/^under_index_lock() {/,/^}/p" "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^worker_salvage() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^discard_puzzle() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^worker_carry() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^discard_carried() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
declare -A WORKER_CARRIED=()
SALVAGE_ROOT="$tree/.git/salvage"
eval "$(sed -n '/^stage_puzzle() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^worker_commit() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^publish_shared_data() {/,/^}/p' "$REPO/tools/prereset_backfill.sh")"
export DRY_RUN=0
# shellcheck disable=SC2329  # called by the eval'd publish_shared_data
index_lock() { :; }
# shellcheck disable=SC2329
index_unlock() { :; }
# shellcheck disable=SC2329
tools/push_puzzle_commit.sh() { :; }
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
ALERTS="$tree/alerts"
# shellcheck disable=SC2329  # called by the eval'd discard_puzzle
alert() { echo "$*" >>"$ALERTS"; }

# Both runs: A first, then B, each filing at the top of the table the way
# apply_annotations' callers do, so B's rows sit above A's. B also files a
# SOURCE_ANSWER_WRONG row, which must stay out of A's commit just the same.
PYTHONPATH=tools python3 - "$A" "$B" <<'PY'
import json, sys
from pathlib import Path
import fetch_puzzle as fetcher
from groups import entry_id

from json_merge import dump_lines


def file_row(table, key, row):
    import sharded_table
    data = Path("tools/data")
    rows = sharded_table.load(table, data)
    rows[key] = row
    sharded_table.save(table, rows, data)


for pid in sys.argv[1:]:
    path = fetcher.puzzle_paths.find(pid)
    puzzle = json.loads(path.read_text())
    held = {e for (p, e) in fetcher.SOURCE_CLUE_WRONG if p == pid}
    entry = next(e for e in puzzle["entries"] if entry_id(e) not in held)
    served = entry["clue"]["text"]
    entry["clue"]["text"] = "Mended " + served
    path.write_text(json.dumps(puzzle, indent=2) + "\n")
    file_row("source_clue_wrong", f"{pid}/{entry_id(entry)}",
             [served, entry["clue"]["text"], "OCR misread: simulated by test_own_rows"])
    if pid == sys.argv[2]:
        file_row("source_answer_wrong", f"{pid}/99-across", ["SERVED", "PRINTED", "simulated"])
PY

stage_puzzle "$A" && commit "Annotate $A"
D=tools/data
shown() { git show "$1" -- $D | grep -c "^+.*\"$2/"; }
check "A's commit carries A's row" "1" "$(shown HEAD "$A")"
check "A's commit carries none of B's rows" "0" "$(shown HEAD "$B")"
check "A's commit carries A's puzzle" "puzzles/times/1984/$A.json" \
  "$(git show --name-only --format= HEAD -- puzzles)"
check "B's rows are still in the tree for B's commit" "2" \
  "$(git diff -U0 -- $D | grep -c "^+.*\"$B/")"
check "and nothing else is" "2" "$(git diff -U0 -- $D | grep -c "^+ ")"

# A checkpoint while B is in flight: the glossary-style files go, B's rows stay.
echo '{}' >"$D/scratch_shared.json"
before=$(git rev-parse HEAD)
publish_shared_data
check "the checkpoint commits the shared data" "$D/scratch_shared.json" \
  "$(git show --name-only --format= HEAD)"
check "and none of B's rows" "0" "$(shown HEAD "$B")"
check "B's rows are still in the tree" "2" "$(git diff -U0 -- $D | grep -c "^+.*\"$B/")"
git reset -q "$before" && rm "$D/scratch_shared.json"

discard_puzzle "$B"
check "after B's discard the tree is clean" "" "$(git status --porcelain)"
check "no alert" "" "$(cat "$ALERTS" 2>/dev/null)"

bad=$(PYTHONPATH=tools python3 - <<'PY'
import fetch_puzzle as fetcher
from groups import entry_id

bad = []
for (pid, eid), (_served, printed, _why) in fetcher.SOURCE_CLUE_WRONG.items():
    path = fetcher.puzzle_paths.find(pid)
    if path is None:
        continue
    shown = {entry_id(e): e["clue"]["text"] for e in fetcher.read_puzzle_file(path)["entries"]}
    if fetcher.clue_words(shown.get(eid)) != fetcher.clue_words(printed):
        bad.append(f"{pid} {eid}")
print(" ".join(bad) or "none")
PY
)
check "every committed clue row holds on disk" "none" "$bad"

# A puzzle with no rows, committed while a sibling's rows sit in the tree.
python3 - "$B" <<'PY'
import json, sys
sys.path.insert(0, "tools")
from json_merge import dump_lines
from pathlib import Path
import sharded_table
rows = sharded_table.load("source_clue_wrong")
rows[f"{sys.argv[1]}/99-across"] = ["Served", "Printed", "simulated"]
sharded_table.save("source_clue_wrong", rows)
PY
printf '\n' >>"puzzles/times/1984/$A.json"
stage_puzzle "$A" && commit "Reannotate $A"
check "a puzzle with no rows commits the tables as HEAD had them" "" \
  "$(git show --name-only --format= HEAD -- tools/fetch_puzzle.py $D)"
check "and the sibling's row stays in the tree" "1" \
  "$(git diff -U0 -- $D | grep -c "^+.*\"$B/")"

# A row ships only with an entry its puzzle's file changed
# (own_rows.hold_unchanged), so each row below comes with one.
add_entry() {  # add_entry <number>: that across entry, in both puzzles' files
  python3 - "$1" "puzzles/times/1984/$A.json" "puzzles/times/1984/$B.json" <<'PY'
import json, sys
from pathlib import Path
for path in map(Path, sys.argv[2:]):
    puzzle = json.loads(path.read_text())
    puzzle["entries"].append({"number": int(sys.argv[1]), "direction": "across",
                              "clue": {"text": "Printed"}})
    path.write_text(json.dumps(puzzle, indent=2) + "\n")
PY
}

# A batch commit stages several puzzles' rows in one call: the second id's
# splice builds on the first's, so both rows land (and a third id's, filed but
# not named, stays out).
add_entry 98
python3 - "$A" "$B" <<'PY'
import json, sys
sys.path.insert(0, "tools")
from json_merge import dump_lines
from pathlib import Path
import sharded_table
rows = sharded_table.load("source_clue_wrong")
for pid in sys.argv[1:] + ["times-1"]:
    rows[f"{pid}/98-across"] = ["Served", "Printed", "simulated"]
sharded_table.save("source_clue_wrong", rows)
PY
python3 tools/own_rows.py stage "$A" "$B"
check "a multi-id stage holds every named puzzle's row" "2" \
  "$(git diff --cached -U0 -- $D | grep -c '^+.*98-across')"
check "and no unnamed puzzle's" "0" "$(git diff --cached -U0 -- $D | grep -c '"times-1/98-across')"

# The whole batch commit: one commit, one subject naming both puzzles.
git reset -q
eval "$(sed -n '/^stage_puzzles() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^puzzles_specs() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
eval "$(sed -n '/^worker_commit_batch() {/,/^}/p' "$REPO/tools/puzzle_worker.sh")"
# shellcheck disable=SC2329  # called by the eval'd worker_commit_batch
worker_settle_clean() { printf 'settle %s\n' "$@" >>"$ALERTS.settle"; }
WORKER_BATCH_IDS=("$A" "$B")
declare -A WORKER_BATCH_POST=([$A]="||" [$B]="||")
worker_commit_batch Annotate >/dev/null
check "a batch is one commit with a short subject" "Annotate 2 puzzles" \
  "$(git log -1 --format=%s)"
check "and the ids of all its puzzles in the body" "$A $B" \
  "$(git log -1 --format=%b | head -1)"
check "holding both puzzle files" "2" "$(git show --name-only --format= HEAD -- puzzles | wc -l | tr -d ' ')"
check "and both rows" "2" "$(git show -U0 HEAD -- $D | grep -c "^+.*\"\($A\|$B\)/98-across")"
check "each puzzle is settled once" "2" "$(wc -l <"$ALERTS.settle" | tr -d ' ')"

# worker_commit itself, with both puzzles' rows in the shared table's working
# tree: it used to commit `-- <paths>`, the working-tree content, so B's row
# rode in A's commit. Now the commit is the index, which own_rows staged for A.
python3 - "$A" "$B" <<'PY'
import json, sys
sys.path.insert(0, "tools")
from json_merge import dump_lines
from pathlib import Path
import sharded_table
rows = sharded_table.load("source_clue_wrong")
for pid in sys.argv[1:]:
    rows[f"{pid}/97-across"] = ["Served", "Printed", "simulated"]
sharded_table.save("source_clue_wrong", rows)
PY
add_entry 97
stage_puzzle "$A" && worker_commit "Annotate $A (shared table)" "puzzles/times/1984/$A.json" $(python3 tools/own_rows.py paths)
check "worker_commit: A's commit carries A's row" "1" "$(shown HEAD "$A" | head -1)"
check "worker_commit: and none of B's" "0" "$(git show HEAD -U0 -- $D | grep -c "^+.*\"$B/97-across")"
check "worker_commit: B's row waits in the tree" "1" "$(git diff -U0 -- $D | grep -c "^+.*\"$B/97-across")"
stage_puzzle "$B" && worker_commit "Annotate $B (shared table)" "puzzles/times/1984/$B.json" $(python3 tools/own_rows.py paths)
check "worker_commit: B's later commit carries B's row" "1" "$(git show HEAD -U0 -- $D | grep -c "^+.*\"$B/97-across")"
check "worker_commit: and not A's again" "0" "$(git show HEAD -U0 -- $D | grep -c "^+.*\"$A/97-across")"

[ "$fails" = 0 ] && echo "own_rows: all checks passed" || echo "own_rows: $fails FAILED"
exit $((fails > 0))
