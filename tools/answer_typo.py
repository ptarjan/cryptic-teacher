#!/usr/bin/env python3
"""An `answerTypo`: the paper's key printed a light with a letter or two wrong.

One judge and one filing for both places that accept the claim: an annotation
(annotate_check.file_rows, an entry's `answerTypo`) and a solver's fill
(apply_solution, a fill entry's `answerTypo`, for a held answer read wrong off a
scan). Both give [letters corrected, evidence]; the row filed is
[answer printed, letters corrected, evidence] in tools/data/source_answer_wrong/ (shards).
"""
import corroborate
import fetch_puzzle
from groups import entry_id
from validate_base import letters

# A key's misprint is a slipped letter or two; more is a different answer.
TYPO_LETTERS = 2
# tests/test_source_answer_wrong.py's floor on the evidence.
EVIDENCE_FLOOR = 40


def misread_fits(served, corrected, refuted):
    """Whether a scan's `served` may be a misread of `corrected` past TYPO_LETTERS: `refuted` is
    how many of its changed letters a crossing light contradicts. Two contradictions show the
    held word cannot stand (HANOI for MAHDI); one is enough when at least half the letters still agree
    (ARAKING for DRIVING, REEMERGE for REELECTS). None, or one with more than half the letters
    changed, is another answer."""
    kept = sum(a == b for a, b in zip(served, corrected, strict=True))
    return refuted >= 2 or (refuted == 1 and 2 * kept >= len(served))


def answer_typo_problems(puzzle, eid, corrected, served, fixes, misread=False):
    """What stops `served` at `eid` being filed as the paper's misprint of
    `corrected`, with `fixes` ({entry id: letters}) the batch's corrections.
    `misread`: `served` was read off a scan, where a blurred word can lose more
    letters than a misprint does, so misread_fits judges a longer change."""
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
    grid = {}
    for e in puzzle["entries"]:
        word = fixes.get(entry_id(e)) or letters(e.get("solution"))
        if entry_id(e) != eid and len(word) == e.get("length"):
            for cell, ch in zip(corroborate.cells(e), word, strict=True):
                grid.setdefault(cell, []).append((entry_id(e), ch))
    mine = corroborate.cells(entry)
    refuted = sum(bool(grid.get(mine[i])) and all(ch != served[i] for _, ch in grid[mine[i]]) for i in changed)
    if len(changed) > TYPO_LETTERS and not (misread and misread_fits(served, corrected, refuted)):
        return [(f"{corrected} changes {len(changed)} letters of the printed {served}; a "
                 f"misprint is at most {TYPO_LETTERS}, so re-read the wordplay"
                 + (". A scan's misread may change more only where crossings contradict the held word: at two "
                    "letters, or at one with most letters kept" if misread else ""))]
    return [f"its letter {i + 1} becomes {corrected[i]}, but crossing {other} has {ch} there"
            for i in changed for other, ch in grid.get(mine[i], ()) if ch != corrected[i]]


def judge(puzzle, eid, value, served, fixes, misread=False):
    """The problems with one `answerTypo` value [corrected, evidence]: the
    shape of answer_typo_problems, plus the evidence floor, held at filing so a
    short note goes back to the run instead of turning CI red."""
    problems = answer_typo_problems(puzzle, eid, fixes[eid], served, fixes, misread)
    if len(value[1].strip()) < EVIDENCE_FLOOR:
        problems.append(f"the evidence {value[1]!r} is under {EVIDENCE_FLOOR} characters: say what "
                        f"the grid prints and why the wordplay builds {fixes[eid]}")
    return problems


# The wordplays that spell their answer letter for letter from the clue's own words.
EXACT_OPS = ("anagram", "hidden", "reversal")


def exact_wordplay_builds(puzzle, entry, ann, mine, theirs):
    """Whether `ann` is an exact letter-level wordplay (an anagram, a hidden or
    a reversal of the clue's own words, no part built further) that yields
    `mine` and cannot yield `theirs`. annotation.view judges each: it raises
    when the tree does not spell the answer it is given."""
    import annotation
    tree = ann.get("wordplay") if isinstance(ann, dict) else None
    if (not isinstance(tree, dict) or tree.get("op") not in EXACT_OPS or "spelling" in ann
            or annotation.alteration_from(entry)
            or any("op" in p or "words" not in p for p in tree.get("parts") or [])):
        return False

    def builds(word):
        try:
            annotation.view(ann, {**entry, "solution": word}, puzzle)
        except ValueError:      # wordplay.WordplayError is one
            return False
        return True
    return builds(mine) and not builds(theirs)


def blind_typos(puzzle, wrong, held=None, data=None):
    """The misses of a model's graded solve that are the publisher's typo.

    `wrong` is grade_model_fill's [(entry id, ours, theirs)] against `puzzle`,
    which holds the published answers; `held` is the puzzle as the model left it,
    where an annotation the vote dropped is still found. A miss is a typo when
    our stored annotation is an exact letter-level wordplay that builds our
    answer and not theirs, and answer_typo_problems (the refusals of an
    annotation's `answerTypo`: same length, at most TYPO_LETTERS letters, no
    crossing light holding another letter) finds nothing against it.

    Each typo is filed through file_row (the table saved, the corrected letters
    put in `puzzle`'s grid, the annotation put back). Returns (the typos filed
    as (entry id, ours, theirs), the misses that stand)."""
    import sharded_table
    data = data or sharded_table.DATA
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    was = {entry_id(e): e for e in (held or {}).get("entries", [])}
    rows, filed, standing = {}, [], []
    for eid, mine, theirs in wrong:
        entry = by_id[eid]
        ann = entry.get("annotation") or (was.get(eid) or {}).get("annotation")
        ours = letters(mine)
        theirs_letters = letters(theirs)
        if (not ann or not exact_wordplay_builds(puzzle, entry, ann, ours, theirs_letters)
                or answer_typo_problems(puzzle, eid, ours, theirs_letters, {eid: ours})):
            standing.append((eid, mine, theirs))
            continue
        op = ann["wordplay"]["op"]
        cells = ", ".join(str(i + 1) for i, (a, b) in enumerate(zip(ours, theirs_letters, strict=True)) if a != b)
        why = (f"The published key has {theirs_letters}, but the stored {op} wordplay spells {ours} "
               f"letter for letter and cannot spell {theirs_letters}; letter(s) {cells} of the "
               f"answer are held by no crossing light.")
        file_row(puzzle["id"], entry, theirs_letters, ours, why, rows)
        entry["annotation"] = ann
        filed.append((eid, mine, theirs))
        print(f"  published typo {eid}: answer is {ours}, the key printed {theirs_letters}")
    if filed:
        sharded_table.update("source_answer_wrong", rows, data)
        if held and held.get("annotatedBy") and not puzzle.get("annotatedBy"):
            puzzle["annotatedBy"] = held["annotatedBy"]
    return filed, standing


def file_row(puzzle_id, entry, served, corrected, why, rows):
    """File the claim: the row into `rows` (the caller's, for sharded_table.update) and
    this process's SOURCE_ANSWER_WRONG, the corrected letters into `entry`'s
    grid. Returns the row."""
    row = [served, corrected, why.strip()]
    fetch_puzzle.SOURCE_ANSWER_WRONG[(puzzle_id, entry_id(entry))] = tuple(row)
    entry["solution"] = corrected
    rows[f"{puzzle_id}/{entry_id(entry)}"] = row
    return row
