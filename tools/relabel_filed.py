#!/usr/bin/env python3
"""Put the clue labels two readers agree on (a `clueLabels` shape row) on a puzzle already filed from typed pages.

    python3 tools/relabel_filed.py ID [ID ...]

The labels take the place of their copy at the head of a clue's words, so the source_clue_wrong rows that
hold those words follow in the same run. A puzzle that carries the labels already has only its rows followed.
"""
import json
import sys

import file_typed_pages as typed
import puzzle_paths
import puzzle_write
import sharded_table


def relabelled(puzzle, labels):
    """Put `labels` on the filed `puzzle`; why it is held, or None."""
    entries = {f"{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    if all(entries.get(light, {}).get("label") == label for light, label in labels.items()):
        return None
    return typed.label_clues(puzzle, labels)


def rows_followed(puzzle, rows):
    """{key: row, or None to drop it} for the source_clue_wrong `rows` of `puzzle` whose printed clue still opens on the
    head its light's label now says. A row that then corrects nothing is dropped."""
    entries = {f"{puzzle['id']}/{e['number']}-{e['direction']}": e for e in puzzle["entries"]}
    out = {}
    for key, (served, printed, why) in rows.items():
        entry = entries.get(key) or {}
        text = (entry.get("clue") or {}).get("text")
        if entry.get("label") and printed != text and typed.unheaded(printed, entry["label"]) == text:
            out[key] = None if served == text else [served, text, why]
    return out


def main(ids):
    shapes = typed.seen_shapes()
    for pid in ids:
        labels = (typed.shape_values(shapes.get(pid) or {})[0] or {}).get("clueLabels")
        if not labels:
            print(f"{pid}: held: no `clueLabels` two readers agree on")
            continue
        path = puzzle_paths.find(pid)
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        before = json.dumps(puzzle, sort_keys=True)
        if why := relabelled(puzzle, labels):
            print(f"{pid}: {why}")
            continue
        if json.dumps(puzzle, sort_keys=True) != before:
            puzzle_write.write_puzzle_file(path, puzzle)
        changed = rows_followed(puzzle, sharded_table.of_puzzle("source_clue_wrong", pid))
        sharded_table.update("source_clue_wrong", changed)
        print(f"{pid}: labelled, {len(changed)} source_clue_wrong row(s) followed")


if __name__ == "__main__":
    main(sys.argv[1:])
