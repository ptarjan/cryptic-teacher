#!/usr/bin/env python3
"""Does each SOURCE_ANSWER_WRONG row still describe the puzzle it corrects?

    python3 tools/check_source_answer_table.py BEFORE CHANGED_FILE

The burn push's check (.github/workflows/check.yml). A row is checked when its puzzle
is among the files this push changed (the file listed in CHANGED_FILE, one path a line)
or the row is new or edited since BEFORE: the puzzle's file at HEAD must hold the
row's corrected answer in the row's entry. A puzzle rewritten without the answer (a
re-source that dropped it), or a row written for an entry that is not there, is
refused at that push instead of in the whole-suite run later (times-20778, 2026-12-04).

tests/test_source_answer_wrong.py holds every row to the same rules over the whole
corpus (row_problems below).
"""
import json
import subprocess
import sys

import source_rows
from groups import entry_id

#: The table's files in a tree: the shard folder, and the one file it was before it was sharded
#: (tools/sharded_table.py), which a BEFORE from that time still has.
PATHS = ("tools/data/source_answer_wrong", "tools/data/source_answer_wrong.json")


def row_problems(pid, eid, row, puzzle):
    """What is wrong with the table row `row` of entry `eid` of `puzzle` (the
    puzzle's JSON, None when no file holds it)."""
    served, corrected, why = row
    if puzzle is None:
        return [f"{pid}: no such puzzle file"]
    entry = {entry_id(e): e for e in puzzle["entries"]}.get(eid)
    if entry is None:
        return [f"{pid} {eid}: no such entry"]
    out = []
    # A light whose squares hold several letters is given cut, a part a square, as its `split` is (Listener 1571).
    stored = entry.get("split" if "/" in corrected else "solution")
    if stored != corrected:
        out.append(f"{pid} {eid}: stored {stored!r}, table corrects to {corrected!r}")
    if served == corrected:
        out.append(f"{pid} {eid}: corrects {served!r} to itself")
    parts = [[len(part) for part in word.split("/")] if "/" in word else [1] * len(word) for word in (served, corrected)]
    if parts[0] != parts[1] or len(parts[1]) != entry["length"]:
        out.append(f"{pid} {eid}: {served}/{corrected} against a light of {entry['length']}")
    # A puzzle answered in another alphabet (Listener 274, Greek) holds its capitals and no letter of ours.
    bare = (lambda w: source_rows.is_grid_answer(w, puzzle)) if source_rows.own_alphabet(puzzle) else source_rows.is_bare_letters
    if not all(bare(word.replace("/", "")) for word in (served, corrected)):
        out.append(f"{pid} {eid}: {served}/{corrected} is not bare letters")
    if len(why) < 40:
        out.append(f"{pid} {eid}: the note is not evidence")
    return out


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def _puzzle_at_head(pid):
    """The puzzle `pid` as HEAD holds it, or None. Reads names from the tree and one
    blob, so it works in a sparse, blob-less checkout."""
    series = pid.rsplit("-", 1)[0]
    names = _git("ls-tree", "-r", "--name-only", "HEAD", f"puzzles/{series}/").splitlines()
    hits = [n for n in names if n.rsplit("/", 1)[-1] == f"{pid}.json"]
    return json.loads(_git("show", f"HEAD:{hits[0]}")) if len(hits) == 1 else None


def rows_at(rev):
    """The table's rows in commit `rev`, from the shards or from the one file it was before
    them: `rev` may be on either side of the split. Reads blobs only, so a sparse checkout does."""
    rows = {}
    for path in _git("ls-tree", "-r", "--name-only", rev, "--", *PATHS).splitlines():
        rows.update(json.loads(_git("show", f"{rev}:{path}")))
    return rows


def selected_keys(before, changed):
    """The table's keys this push is answerable for: those of a changed puzzle, and
    those added or edited in the table since `before`."""
    ids = {p.rsplit("/", 1)[-1][:-len(".json")] for p in changed if p.endswith(".json")}
    was = rows_at(before)
    edited = {tuple(k.split("/", 1)) for k, row in rows_at("HEAD").items() if was.get(k) != row}
    return sorted(k for k in source_rows.SOURCE_ANSWER_WRONG if k[0] in ids or k in edited)


def main(argv):
    before, changed_file = argv
    with open(changed_file, encoding="utf-8") as f:
        changed = [line.strip() for line in f if line.strip()]
    keys = selected_keys(before, changed)
    held = {}
    bad = []
    for pid, eid in keys:
        if pid not in held:
            held[pid] = _puzzle_at_head(pid)
        bad += row_problems(pid, eid, source_rows.SOURCE_ANSWER_WRONG[(pid, eid)], held[pid])
    print(f"{len(keys)} source_answer_wrong row(s) checked")
    for b in bad:
        print(f"SOURCE_ANSWER_WRONG {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
