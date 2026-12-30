#!/usr/bin/env python3
"""An `answerTypo`: the paper's key printed a light with a letter or two wrong.

One judge and one filing for both places that accept the claim: an annotation
(annotate_check.file_rows, an entry's `answerTypo`) and a solver's fill
(apply_solution, a fill entry's `answerTypo`, for a held answer read wrong off a
scan). Both give [letters corrected, evidence]; the row filed is
[answer printed, letters corrected, evidence] in tools/data/source_answer_wrong/ (shards).
"""
import corroborate
import source_rows
import groups
from groups import entry_id
from az_letters import letters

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
    grid = crossing_letters(puzzle, eid, fixes)
    mine = corroborate.cells(entry)
    refuted = refutations(grid, mine, served, changed)
    if len(changed) > TYPO_LETTERS and not (misread and misread_fits(served, corrected, refuted)):
        return [(f"{corrected} changes {len(changed)} letters of the printed {served}; a "
                 f"misprint is at most {TYPO_LETTERS}, so re-read the wordplay"
                 + (". A scan's misread may change more only where crossings contradict the held word: at two "
                    "letters, or at one with most letters kept" if misread else ""))]
    return [f"its letter {i + 1} becomes {corrected[i]}, but crossing {other} has {ch} there"
            for i in changed for other, ch in grid.get(mine[i], ()) if ch != corrected[i]]


def crossing_letters(puzzle, eid, fixes, without=()):
    """{cell: [(entry id, letter)]} of every light but `eid` and those in `without`, a light's letters its
    correction in `fixes`, else its answer in `puzzle`."""
    grid = {}
    for e in puzzle["entries"]:
        word = fixes.get(entry_id(e)) or source_rows.held_letters(puzzle, e.get("solution"), letters)
        if entry_id(e) != eid and entry_id(e) not in without and len(word) == e.get("length"):
            for cell, ch in zip(corroborate.cells(e), word, strict=True):
                grid.setdefault(cell, []).append((entry_id(e), ch))
    return grid


def refutations(grid, mine, served, changed):
    """How many of the letters at `changed` of `served`, in the cells `mine`, every crossing light in `grid` contradicts."""
    return sum(bool(grid.get(mine[i])) and all(ch != served[i] for _, ch in grid[mine[i]]) for i in changed)


def too_long_alone(puzzle, eid, value, served, fixes, without=()):
    """Whether judge() refuses the claim `value` on a scan's `served` only for the number of letters it changes,
    while a crossing light (not one of `without`) contradicts `served`: the held word cannot stand, and the
    claimed one is not proven (apply_solution.answer_typos leaves such a light blank)."""
    entry = {entry_id(e): e for e in puzzle["entries"]}[eid]
    corrected = fixes[eid]
    if not served or not len(served) == len(corrected) == entry.get("length") or len(value[1].strip()) < EVIDENCE_FLOOR:
        return False
    changed = [i for i, (a, b) in enumerate(zip(served, corrected, strict=True)) if a != b]
    refuted = refutations(crossing_letters(puzzle, eid, fixes, without), corroborate.cells(entry), served, changed)
    return len(changed) > TYPO_LETTERS and refuted > 0 and not misread_fits(served, corrected, refuted)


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


def exact_wordplay_builds(puzzle, entry, ann, mine, theirs, theirs_puzzle=None):
    """Whether `ann` is an exact letter-level wordplay (an anagram, a hidden or
    a reversal of the clue's own words, no part built further) that yields
    `mine` and cannot yield `theirs`. annotation.view judges each: it raises
    when the tree does not spell the answer it is given. `theirs_puzzle` is
    `puzzle` as `theirs` leaves it, where the light changed is another of a
    linked answer's."""
    import annotation
    tree = ann.get("wordplay") if isinstance(ann, dict) else None
    if (not isinstance(tree, dict) or tree.get("op") not in EXACT_OPS or "spelling" in ann
            or annotation.alteration_from(entry)
            or any("op" in p or "words" not in p for p in tree.get("parts") or [])):
        return False

    def builds(word, held):
        try:
            annotation.view(ann, {**entry, "solution": word}, held)
        except ValueError:      # wordplay.WordplayError is one
            return False
        return True
    return builds(mine, puzzle) and not builds(theirs, theirs_puzzle or puzzle)


def hint_proves_held(puzzle, new):
    """{entry id: (held, read)} of the lights of held file `puzzle` whose answer
    `new` ({entry id: letters}, a reading of the paper's printed grid) would
    change on the reading's word alone: no other light (its read answer, else its
    held one) has any of the new letters in the cells they differ on, and the
    filed hint (the light's own, or its linked answer's) is exact_wordplay_builds
    of the held answer and not the read one. Such a change is a misread
    (ftcryptic-5273: FOOT WEAR read FOOT NEAR)."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    held = {eid: e["solution"] for eid, e in by_id.items() if e.get("solution")}
    word = {eid: new[eid] if len(new.get(eid) or "") == len(w) else w for eid, w in held.items()}
    word.update({eid: w for eid, w in new.items() if eid in by_id and eid not in held})
    at = {}
    for eid, w in word.items():
        for cell, ch in zip(corroborate.cells(by_id[eid]), w):
            at.setdefault(cell, {})[eid] = ch
    out = {}
    for eid, was in held.items():
        now = word[eid]
        if now == was or any(ch == n for cell, w, n in zip(corroborate.cells(by_id[eid]), was, now) if w != n
                             for other, ch in at[cell].items() if other != eid):
            continue
        for h in puzzle["entries"]:
            hid = entry_id(h)
            tree = (h.get("annotation") or {}).get("wordplay") or {}
            # A part that `gives` letters was written to fit the held answer, so it proves nothing about it
            # (times-1471: RUDE MEN TRY with "try gives TRI" for ERMINTRUDE, the print's ERMYNTRUDE right).
            if (not h.get("annotation") or hid not in held or eid not in (h.get("group") or [hid])
                    or any("gives" in p for p in tree.get("parts") or [])):
                continue
            read = {**puzzle, "entries": [{**e, "solution": now} if entry_id(e) == eid else e
                                          for e in puzzle["entries"]]}
            if exact_wordplay_builds(puzzle, h, h["annotation"], held[hid], now if hid == eid else held[hid], read):
                out[eid] = (was, now)
    return out


def drop_stale_linked(puzzle, changed):
    """Drop, in place, the hint a change of answer left stale on a linked
    answer's leader. The hint is filed on the leader, so correcting another of
    its lights (`changed`, entry ids) leaves it, and so does correcting any light
    of a further answer the leader starts (alsoLeads): it goes where annotation.view
    no longer checks it against the new full answer. The leader then has no
    hint, which puts the puzzle back in the annotate backlog
    (puzzle_io.unannotated) as any dropped hint does; nothing else is
    written."""
    import annotation
    for h in puzzle["entries"]:
        hid = entry_id(h)
        if not h.get("annotation") or not any(eid != hid and eid in changed for eid in h.get("group") or []):
            continue
        try:
            annotation.view(h["annotation"], h, puzzle)
        except ValueError:      # wordplay.WordplayError is one
            h.pop("annotation")
    for _, i, k, item in groups.also_clues(puzzle["entries"]):
        if item.get("annotation") and set(changed) & set(item.get("group") or [entry_id(puzzle["entries"][i])]):
            try:
                annotation.view(item["annotation"], groups.item_entry(puzzle["entries"][i], k), puzzle)
            except ValueError:
                item.pop("annotation")


def blind_typos(puzzle, wrong, held=None, data=None):
    """The misses of a model's graded solve that are the publisher's typo.

    `wrong` is grade_model_fill's [(entry id, ours, theirs)] against `puzzle`,
    which holds the published answers; `held` is the puzzle as the model left it,
    where an annotation the vote dropped is still found. A miss is a typo when
    our stored annotation is an exact letter-level wordplay that builds our
    answer and not theirs, and answer_typo_problems (the refusals of an
    annotation's `answerTypo`: same length, at most TYPO_LETTERS letters, no
    crossing light holding another letter) finds nothing against it. A linked
    answer's other lights carry no annotation: theirs is the leader's, judged by
    hint_proves_held, and a miss that stands drops it where it no longer checks
    (drop_stale_linked).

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
        ours = source_rows.held_letters(puzzle, mine, letters)
        theirs_letters = source_rows.held_letters(puzzle, theirs, letters)
        lead, proven = entry, False
        if ann:
            proven = exact_wordplay_builds(puzzle, entry, ann, ours, theirs_letters)
        else:
            guesses = {i: source_rows.held_letters(puzzle, m, letters) for i, m, _ in wrong}
            as_held = {**puzzle, "entries": [
                {**e, "solution": guesses.get(i, e.get("solution")),
                 "annotation": e.get("annotation") or (was.get(i) or {}).get("annotation")}
                for e in puzzle["entries"] for i in [entry_id(e)]]}
            leader = next((e for e in as_held["entries"]
                           if entry_id(e) != eid and eid in (e.get("group") or []) and e["annotation"]), None)
            if leader and eid in hint_proves_held(as_held, {eid: theirs_letters}):
                lead, ann, proven = by_id[entry_id(leader)], leader["annotation"], True
        if not proven or answer_typo_problems(puzzle, eid, ours, theirs_letters, {eid: ours}):
            standing.append((eid, mine, theirs))
            continue
        op = ann["wordplay"]["op"]
        cells = ", ".join(str(i + 1) for i, (a, b) in enumerate(zip(ours, theirs_letters, strict=True)) if a != b)
        why = (f"The published key has {theirs_letters}, but the stored {op} wordplay spells {ours} "
               f"letter for letter and cannot spell {theirs_letters}; letter(s) {cells} of the "
               f"answer are held by no crossing light.")
        file_row(puzzle["id"], entry, theirs_letters, ours, why, rows)
        lead["annotation"] = ann
        filed.append((eid, mine, theirs))
        print(f"  published typo {eid}: answer is {ours}, the key printed {theirs_letters}")
    if filed:
        sharded_table.update("source_answer_wrong", rows, data)
        if held and held.get("annotatedBy") and not puzzle.get("annotatedBy"):
            puzzle["annotatedBy"] = held["annotatedBy"]
    drop_stale_linked(puzzle, {eid for eid, _, _ in standing})
    return filed, standing


def file_row(puzzle_id, entry, served, corrected, why, rows):
    """File the claim: the row into `rows` (the caller's, for sharded_table.update) and
    this process's SOURCE_ANSWER_WRONG, the corrected letters into `entry`'s
    grid. Returns the row."""
    row = [served, corrected, why.strip()]
    source_rows.SOURCE_ANSWER_WRONG[(puzzle_id, entry_id(entry))] = tuple(row)
    entry["solution"] = corrected
    rows[f"{puzzle_id}/{entry_id(entry)}"] = row
    return row
