"""Look at one clue of a puzzle file, and try a `wp` on it, without a script.

    python3 tools/annotate_check.py --show ID 6-down 9-across   # clue, answer, crossing lights, annotation on file
    python3 tools/annotate_check.py --try ID 6-down "<wp>"      # does this `wp` give 6-down's answer?

Annotation runs kept writing `python3 -c` for these two jobs and failing: a puzzle
file's `entries` are objects with `number` and `direction` and no `id`, their stored
annotation is under `annotation` with `wordplay` only where the clue has one, and
`wordplay.evaluate` wants the answer as well as the tree. Each such miss cost a turn
and a re-read of the whole conversation. These two commands do the lookup the way the
checker does, so there is nothing to get wrong.
"""
import json
import re

import annotation
import groups
import puzzle_io
import wordplay


def find(puzzle, eid):
    """The entry whose id is `eid` ("6-down"), or None; a further clue ("6-down/2") seen as its light's own."""
    found = next((e for e in puzzle.get("entries", []) if annotation.entry_id(e) == eid), None)
    if found or not re.search(r"/\d+$|offgrid", eid):
        return found
    return next((e for cid, e in puzzle_io.clues_by_id(puzzle) if cid == eid), None)


def _unknown(puzzle, eid):
    ids = ", ".join(annotation.entry_id(e) for e in puzzle.get("entries", []))
    return f"{eid}: no such entry; the puzzle's ids are {ids}"


def _crossing_line(puzzle, e):
    """"\\n  crosses: 1st P=3-down PAINT, ..." the lights that share a square with entry `e`:
    which letter of it, and that light's own answer. Runs opened the puzzle file for these
    (positions, then a grid walk) to judge a doubtful filed answer, and local_guard refused
    the glob. "" when `e` has no grid position or crosses nothing."""
    try:
        mine = groups.cells(e)
    except (KeyError, TypeError):
        return ""
    word = e.get("solution") or ""
    if len(word) != len(mine):
        return ""
    found = []
    for i, cell in enumerate(mine):
        for o in puzzle.get("entries", []):
            if o is e or o.get("direction") == e.get("direction"):
                continue
            try:
                if cell in groups.cells(o):
                    found.append(f"letter {i + 1} {word[i]} = {groups.entry_id(o)} {o.get('solution')}")
            except (KeyError, TypeError):
                continue
    return "\n  crosses: " + "; ".join(found) if found else ""


def show(puzzle, ids):
    """Each named entry as filed: its clue, answer and stored annotation."""
    out = []
    for eid in ids:
        e = find(puzzle, eid)
        if e is None:
            out.append(_unknown(puzzle, eid))
            continue
        clue = e.get("clue") or {}
        head = f"{eid}  {e.get('solution')}  {clue.get('text')} ({clue.get('enumeration')})"
        ann = e.get("annotation")
        out.append(head + _crossing_line(puzzle, e) + "\n" + (json.dumps(ann, ensure_ascii=False, indent=1) if ann
                                  else "(no annotation on file)"))
    return "\n\n".join(out)


def try_wp(puzzle, eid, wp):
    """What the checker would say of `wp` for entry `eid`: the stored tree when it
    gives the answer, else the same refusal line the apply step prints."""
    e = find(puzzle, eid)
    if e is None:
        return _unknown(puzzle, eid)
    if puzzle.get("numeric") is True:
        return f"{eid} {e.get('solution')}: every answer of this puzzle is a number (`numeric`), and it takes no hints: nothing is due here"
    if puzzle.get("quotations") is True:
        return f"{eid} {e.get('solution')}: every clue of this puzzle is a quotation with a word left out (`quotations`), and it takes no hints: nothing is due here"
    clue = (e.get("clue") or {}).get("text") or ""
    # a linked answer ("22-across, 5-down") is the lights joined, as apply/check read it
    answer = (annotation.display_answer(e, puzzle) if e.get("solution") else "") or ""
    # the word the wordplay builds, as apply and the validator read it (an altered entry's `from`)
    want = annotation.alteration_from(e) or answer
    if groups.shares_light(e):    # the light holds two answers' letters: which are this clue's, only its hint says
        e = annotation.as_read(e, puzzle)
        answer = want = (e.get("annotation") or {}).get("spelling")
        if not answer:
            return (f"{eid}: the light holds the answers of {1 + len(e['alsoClued'])} clues together ({e.get('solution')}), so "
                    f"only the check of a hint that gives this clue's own `answer` can say whether `wp` builds it")
    try:
        tree = wordplay.translate({"wp": wp, "notes": {}}, clue, want)
    except wordplay.WordplayError as err:
        return f"{eid} {answer}: {err}"
    import letter_sums
    if wrong := letter_sums.faults(puzzle, e, {**tree, "parts": [{**tree["parts"][0], "note": wp}]} if tree.get("op") == "sum" else tree):
        return f"{eid} {answer}: " + "; ".join(wrong)
    said = f"{eid} {answer}: ok, the letters come out\n" + json.dumps(tree, ensure_ascii=False, indent=1)
    import apply_annotations
    _, moved, cut = apply_annotations.cut_letter_gate({"wordplay": tree}, e, puzzle["entries"], puzzle)
    if moved:
        said += f"\n\napply will rewrite: {', '.join(moved)}"
    if refused := cut or _redo_gate(puzzle, e, wp):
        # Logged like apply's own refusal: a run that tried its trees here and then kept the old hint (null) left
        # no trace, and the ledger said "each new hint came out as the old one" (12-05, toughie-231 and others).
        import apply_annotations
        apply_annotations.log_refusals(puzzle.get("id"), [f"{eid}: {refused}"], {eid: {"wp": wp}})
        said += f"\n\nBUT apply would refuse this tree: {refused}"
    return said


def _redo_gate(puzzle, entry, wp):
    """What apply_annotations' redo gate (redo_refusal: the shape-list detectors, and what the old hint had)
    says of `wp` on a clue that already has a hint, with the definitions on file; None when it passes, or
    the clue has no hint to judge by. The gate apply runs, so a draft that passes here is not refused
    there for a reason this could have said."""
    old = entry.get("annotation")
    if not old or not old.get("definitions"):
        return None
    import apply_annotations
    import shape_queue
    errors = []
    new = apply_annotations.landed({"def": [dict(d) for d in old["definitions"]], "wp": wp, "notes": {}},
                                   entry, puzzle["entries"], annotation.entry_id(entry), errors, puzzle)
    if new is None:
        return None   # the tree does not check; translate has said so above
    return apply_annotations.redo_refusal(entry, new, shape_queue.listed_for_run(puzzle), puzzle.get("id"))
