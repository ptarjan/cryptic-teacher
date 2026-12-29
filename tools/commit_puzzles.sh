#!/bin/bash
# One commit per new puzzle: commit each staged puzzle or clues-only file on its
# own, except rereads, which go out together.
#
#     . tools/commit_puzzles.sh; ct_commit_puzzles "<job>"    # from a shell job
#     tools/commit_puzzles.sh "<job>"                         # from anything else
#
# Paul 10-12: "The archive makes one commit instead of one per puzzle." Every
# writer that files puzzles in bulk calls this before its own catch-all commit,
# so a run's history reads "File times-17317", "File book-123", ... and not one
# commit holding a night's worth. Each commit is subject "File <id>" (or
# Update, Drop, Renumber; tools/commit_subject.py), a rename's two paths
# together. What is staged outside puzzles/ and clues_only/ (ledgers, series
# files, generated pages) is left staged for the caller's own commit, except the
# table rows a drop or rename carries, which go in that puzzle's commit.
#
# Rereads of puzzles already filed (an "M" line) are batched like the
# annotators' commits (Paul 10-21: "If you can do git commits in reasonable
# batches you can do that ... Look at the annotation ones"): one "Update N
# puzzles" per call with the ids in the body, or "Update <id>" for one, so an
# answers-linked sweep is not 150 commits an hour. A new puzzle, a drop and a
# rename keep their own commit.
#
# Prints nothing; returns 1 if a commit fails, or if a staged puzzle is not in a year folder.
_cp_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

_cp_staged() {  # staged puzzle and clues-only files, each folder alone so a promotion is an add and a drop, not a rename
  git diff --cached --name-status -M -- puzzles
  git diff --cached --name-status -M -- clues_only
}

ct_commit_puzzles() {  # ct_commit_puzzles <job>
  local what="$1" trailer line subj p t gone now
  local -a upd=() upd_ids=()
  git diff --cached --quiet && return 0
  # A puzzle goes in puzzles/<series>/<year>/ (puzzle_paths.file_for). One copied flat into puzzles/ commits
  # and pushes, then fails CI's puzzle_integrity for everybody (five of The Nation, 12-16).
  local flat
  flat="$(git diff --cached --name-only --no-renames --diff-filter=AM -- puzzles | grep -E '^puzzles/[^/]*-[0-9][^/]*\.json$')"
  if [ -n "$flat" ]; then
    echo "commit_puzzles: not in a year folder, so nothing was committed; write it with puzzle_write.write_puzzle_file:" $flat >&2
    return 1
  fi
  trailer="$(python3 "$_cp_dir/provenance.py" trailer 2>/dev/null)"
  # One id, one state: a puzzle filed under puzzles/ takes its clues-only copy
  # (clues_only/<series>/<id>.json) with it in the same commit, whichever filer
  # wrote it (times-26591, 11-17). A copy holding anything the puzzle lacks stays,
  # reported on stderr (tools/drop_clues_only_twin.py).
  local -a added=() twins=()
  mapfile -t added < <(git diff --cached --name-only --diff-filter=A -- puzzles | grep '\.json$')
  if [ "${#added[@]}" -gt 0 ] && [ -f "$_cp_dir/drop_clues_only_twin.py" ]; then
    mapfile -t twins < <(python3 "$_cp_dir/drop_clues_only_twin.py" "${added[@]}")
  fi
  while IFS= read -r line; do
    [[ "$line" == *.json ]] || continue
    IFS=$'\t' read -r -a p <<<"$line"
    # Its twin goes in the commit of the puzzle it was promoted to.
    if [[ "$line" == D*$'\t'clues_only/* ]]; then
      [[ " ${twins[*]} " == *" ${p[1]} "* ]] && continue
    fi
    if [[ "$line" == A* ]]; then
      t="${p[1]#puzzles/}"
      t="clues_only/${t%%/*}/${p[1]##*/}"
      [[ " ${twins[*]} " == *" $t "* ]] && p+=("$t")
      # A puzzle parked for want of a form is parked no more once filed: its row goes with it (puzzle_write.unpark).
      t="${p[1]##*/}"
      if git show HEAD:tools/data/form_parked.json 2>/dev/null | grep -cF "\"${t%.json}\":" >/dev/null; then
        p+=(tools/data/form_parked.json)
      fi
    fi
    if [[ "$line" == M* ]]; then
      upd+=("${p[1]}")
      t="${p[1]##*/}"
      upd_ids+=("${t%.json}")
      continue
    fi
    if [[ "$line" == [DR]* ]]; then _cp_commit_updates || return 1; fi
    subj="$(printf '%s\n' "$line" | python3 "$_cp_dir/commit_subject.py" "$what")"
    # A rename carries its row of tools/data/renamed_ids.json, the old id's redirect.
    if [[ "$line" == R* ]]; then
      python3 "$_cp_dir/renamed_ids.py" --stage || return 1
      p+=(tools/data/renamed_ids.json)
    fi
    # A deletion or rename takes its per-puzzle table rows (tools/puzzle_rows.py:
    # carried to the new id, else discarded) in this commit; otherwise
    # the rows name no puzzle and CI fails (book-12076, 10-11). These lines
    # come last, so the whole tables they carry follow every puzzle file
    # their other rows describe. A clues-only file dropped is usually promoted
    # to a puzzle of the same id, which keeps its rows.
    if [[ "$line" == [DR]* ]] && [[ "$line" != D*$'\t'clues_only/* ]] && [ -f "$_cp_dir/puzzle_rows.py" ]; then
      gone="${p[1]##*/}"
      now=""
      [[ "$line" == R* ]] && now="${p[2]##*/}" && now="${now%.json}"
      python3 "$_cp_dir/puzzle_rows.py" retire "${gone%.json}" $now >/dev/null || return 1
      # book_twins too: a book file that gave way to its newspaper copy (puzzle_write.unsolved_book_yields) drops its pair.
      for t in $(python3 "$_cp_dir/puzzle_rows.py" --tables) renamed_ids; do
        if [ -d "tools/data/$t" ]; then   # a sharded ledger (tools/sharded_table.py): a folder, new shards too
          git add -A -- "tools/data/$t" && p+=("tools/data/$t")
        elif [ -f "tools/data/$t.json" ]; then
          p+=("tools/data/$t.json")
        fi
      done
    fi
    git commit -q -m "$(printf '%s\n\n%s' "$subj" "$trailer")" -- "${p[@]:1}" || return 1
  done < <(_cp_staged | grep -v '^[DR]'
           _cp_staged | grep '^[DR]')
  _cp_commit_updates
}

_cp_commit_updates() {  # the batched rereads (upd, upd_ids) in one commit, before any drop or rename
  [ "${#upd[@]}" -gt 0 ] || return 0
  local msg
  if [ "${#upd[@]}" -eq 1 ]; then msg="$(printf 'Update %s\n\n%s' "${upd_ids[0]}" "$trailer")"
  else msg="$(printf 'Update %s puzzles\n\n%s\n\n%s' "${#upd[@]}" "$(printf '%s' "${upd_ids[*]}" | fold -s -w 72)" "$trailer")"
  fi
  git commit -q -m "$msg" -- "${upd[@]}" || return 1
  upd=() upd_ids=()
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then ct_commit_puzzles "$@"; fi
