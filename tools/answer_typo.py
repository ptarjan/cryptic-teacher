#!/usr/bin/env python3
"""An `answerTypo`: the paper's key printed a light with a letter or two wrong.

One judge and one filing for both places that accept the claim: an annotation
(annotate_check.file_rows, an entry's `answerTypo`) and a solver's fill
(apply_solution, a fill entry's `answerTypo`, for a held answer read wrong off a
scan). Both give [letters corrected, evidence]; the row filed is
[answer printed, letters corrected, evidence] in tools/data/source_answer_wrong.
"""
import corroborate
import fetch_puzzle
from groups import entry_id
from validate_base import letters

# A key's misprint is a slipped letter or two; more is a different answer.
TYPO_LETTERS = 2
# tests/test_source_answer_wrong.py's floor on the evidence.
EVIDENCE_FLOOR = 40


def answer_typo_problems(puzzle, eid, corrected, served, fixes):
    """What stops `served` at `eid` being filed as the paper's misprint of
    `corrected`, with `fixes` ({entry id: letters}) the batch's corrections."""
    entry = {entry_id(e): e for e in puzzle["entries"]}[eid]
    if not served:
        return ["names an answer the paper never printed: a model's fill is "
                "corrected through `answer`"]
    if len(served) != entry.get("length"):
        return [f"the printed {served} spans more than its light: file it by hand"]
    if len(corrected) != len(served):
        return [f"{corrected} is {len(corrected)} letters; the printed {served} is {len(served)}"]
    changed = [i for i, (a, b) in enumerate(zip(served, corrected, strict=True)) if a != b]
    if not changed:
        return [f"{corrected} is what the grid already holds"]
    if len(changed) > TYPO_LETTERS:
        return [(f"{corrected} changes {len(changed)} letters of the printed {served}; a "
                 f"misprint is at most {TYPO_LETTERS}, so re-read the wordplay")]
    grid = {}
    for e in puzzle["entries"]:
        word = fixes.get(entry_id(e)) or letters(e.get("solution"))
        if entry_id(e) != eid and len(word) == e.get("length"):
            for cell, ch in zip(corroborate.cells(e), word, strict=True):
                grid.setdefault(cell, []).append((entry_id(e), ch))
    mine = corroborate.cells(entry)
    return [f"its letter {i + 1} becomes {corrected[i]}, but crossing {other} has {ch} there"
            for i in changed for other, ch in grid.get(mine[i], ()) if ch != corrected[i]]


def judge(puzzle, eid, value, served, fixes):
    """The problems with one `answerTypo` value [corrected, evidence]: the
    shape of answer_typo_problems, plus the evidence floor, held at filing so a
    short note goes back to the run instead of turning CI red."""
    problems = answer_typo_problems(puzzle, eid, fixes[eid], served, fixes)
    if len(value[1].strip()) < EVIDENCE_FLOOR:
        problems.append(f"the evidence {value[1]!r} is under {EVIDENCE_FLOOR} characters: say what "
                        f"the grid prints and why the wordplay builds {fixes[eid]}")
    return problems


def file_row(puzzle_id, entry, served, corrected, why, rows):
    """File the claim: the row into `rows` (the table, saved by the caller) and
    this process's SOURCE_ANSWER_WRONG, the corrected letters into `entry`'s
    grid. Returns the row."""
    row = [served, corrected, why.strip()]
    fetch_puzzle.SOURCE_ANSWER_WRONG[(puzzle_id, entry_id(entry))] = tuple(row)
    entry["solution"] = corrected
    rows[f"{puzzle_id}/{entry_id(entry)}"] = row
    return row
