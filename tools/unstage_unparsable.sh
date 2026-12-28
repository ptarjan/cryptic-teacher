#!/bin/bash
# Sourced by tools/durable.sh and tools/nightly_worktree.sh, the two that
# commit what a job filed.
#
# ct_unstage_unparsable <tree>: take out of the index each staged .json that
# does not parse (a write cut off by a kill), so no commit carries one.
ct_unstage_unparsable() {
  local bad
  bad=$(git -C "$1" diff --cached --name-only --diff-filter=AM -- '*.json' |
    (cd "$1" && python3 -c 'import json, sys
for p in sys.stdin.read().split("\n"):
    if p:
        try:
            json.load(open(p))
        except (OSError, ValueError):
            print(p)'))
  [ -n "$bad" ] || return 0
  printf '%s\n' "$bad" | (cd "$1" && xargs -d '\n' git reset -q --)
  echo "left out of the commit, not parsable: $(printf '%s\n' "$bad" | tr '\n' ' ')" >&2
}

# ct_unstage_refused <tree>: take out of the index each staged puzzle file the
# pre-push would refuse (puzzle_integrity.py --refused: its own checks and the
# corpus-wide DATE, DUPLICATE, NEARDUP), a rename's old path with it, so one
# refused puzzle is held in the tree and named here while the rest commit and
# push, instead of stranding the whole commit. Only its stdout is read: its
# progress lines go to the job's log, and `git reset --` with no path would
# unstage everything. A crash of the check is
# reported and the commit goes ahead: the pre-push still judges it.
ct_unstage_refused() {
  local staged out
  staged=$(git -C "$1" diff --cached --name-status -M --diff-filter=AMR -- 'puzzles/*.json')
  [ -n "$staged" ] || return 0
  if ! out=$(cut -f2- <<<"$staged" | awk -F'\t' '{print $NF}' |
      (cd "$1" && xargs -d '\n' python3 tools/puzzle_integrity.py --refused)); then
    echo "puzzle_integrity --refused failed, committing unchecked" >&2
    return 0
  fi
  [ -n "$out" ] || return 0
  cut -f1 <<<"$out" | while IFS= read -r p; do
    awk -F'\t' -v p="$p" '$NF == p { for (i = 2; i <= NF; i++) print $i }' <<<"$staged"
  done | (cd "$1" && xargs -r -d '\n' git reset -q --)
  echo "held out of the commit, the pre-push would refuse it:" >&2
  printf '  %s\n' "$out" >&2
  # A DATE pair of new files, one placed by a count the other's filed
  # neighbours now contradict: delete that one from the tree and have its
  # edition read again (tools/replace_held_pair.py); never fails the commit.
  if [ -f "$1/tools/replace_held_pair.py" ] && grep -q $'\tDATE \|; DATE ' <<<"$out"; then
    (cd "$1" && python3 tools/replace_held_pair.py . <<<"$out" >/dev/null) || true
  fi
}

# ct_unstage_rows <tree>: take out of the index each source_clue_wrong row
# whose puzzle file, as staged, does not show the row's printed text
# (tools/hold_rows_without_file.py), so a row is committed only together with
# its file. The working tree keeps the row; the next checkpoint stages it
# again, and it goes in once the file shows the text. A row that never will
# is named in the log at every checkpoint until discard_clue_rows.py drops
# it. Cheap: no staged shard, no python.
ct_unstage_rows() {
  [ -f "$1/tools/hold_rows_without_file.py" ] || return 0
  git -C "$1" diff --cached --quiet -- 'tools/data/source_clue_wrong/*.json' && return 0
  (cd "$1" && python3 tools/hold_rows_without_file.py .) || true
}
