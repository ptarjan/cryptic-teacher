"""Quote the cross-reference number a words-less `gives` leaf stands for.

A clue like "Fall-guy gets worried about 6" parses the 6 (another light's answer, here OO) as a leaf
`{"gives": "OO", "note": ...}`. Without `words` the validator reads it as letters the preamble supplies and
refuses it ("a block with no clueFragment ... is for letters the preamble supplies"). Where the clue holds
exactly one bare number no other span quotes and the puzzle's annotation has exactly one such leaf, the leaf
is that number: set `words` to its text and `at` to its offset. More than one candidate on either side is
listed, never decided.

Registered in tools/repairs.py MENDERS as crossref_words (`python3 tools/repairs.py crossref_words` sweeps it).
"""
import re

import annotation

#: A bare cross-reference number in a clue: digits not part of a longer figure ("1,000", "3.5", "70s", "1-2").
NUMBER = re.compile(r"(?<![\w.,'’\-–/£$])\d+(?![\w%]|[.,]\d|[\-–/]\d)")


def _theme_source(puzzle):
    return bool(puzzle.get("preamble") or puzzle.get("themeClue"))


def _nodes(tree):
    yield tree
    for p in tree.get("parts") or []:
        if isinstance(p, dict):
            yield from _nodes(p)


def wordless_leaves(puzzle, entry):
    """Every leaf of the entry's wordplay trees that gives letters, quotes no clue words, and whose
    letters the validator refuses as a block with no clueFragment (letters a deletion takes out, or an
    own-letters piece an op reads, make no such block and are no cross-reference)."""
    import wordplay
    ann = entry["annotation"]
    try:
        blocks = annotation.view(ann, entry, puzzle).get("blocks") or []
    except (wordplay.WordplayError, ValueError, KeyError, TypeError, AttributeError):
        return []
    bare = [b.get("gives") for b in blocks if b.get("gives") and not b.get("clueFragment")]
    return [n for t in annotation.trees(ann) for n in _nodes(t)
            if "parts" not in n and "op" not in n and n.get("gives") and not n.get("words")
            and n["gives"] in bare]


def _quoted(ann, clue, foreign=()):
    """(start, end) of every clue span some definition, indicator, link word or leaf quotes. `foreign`, when the
    puzzle puts definitions in other clues (`definitionSource`), is the (at, text) other entries define by here."""
    spans = [(at, at + len(t)) for at, t in foreign]
    for d in ann.get("definitions") or []:
        if isinstance(d, dict) and isinstance(d.get("text"), str) and isinstance(d.get("at"), int):
            spans.append((d["at"], d["at"] + len(d["text"])))
    for t in annotation.trees(ann):
        for n in _nodes(t):
            for i in n.get("indicators") or []:
                if isinstance(i, dict) and isinstance(i.get("text"), str) and isinstance(i.get("at"), int):
                    spans.append((i["at"], i["at"] + len(i["text"])))
            if isinstance(n.get("words"), str) and isinstance(n.get("at"), int):
                spans.append((n["at"], n["at"] + len(n["words"])))
    for w in ann.get("linkWords") or []:
        if isinstance(w, str) and w and w in clue:
            h = clue.find(w)
            spans.append((h, h + len(w)))
    return spans


def unquoted_numbers(ann, clue, foreign=()):
    """[(offset, text)] of the bare numbers in `clue` that no span of `ann` covers."""
    import definitions
    import validate_annotations
    spans = _quoted(ann, clue, foreign) + [m.span() for m in validate_annotations.WORDED_HINT.finditer(clue)]
    if tail := definitions.ENUM_TAIL.search(clue):
        spans.append(tail.span())      # a printed count "(5, 3)" is no cross-reference
    return [(m.start(), m.group()) for m in NUMBER.finditer(clue)
            if not any(s < m.end() and m.start() < e for s, e in spans)]


def plan(puzzle, entry):
    """None when the clue is not this shape; ("fix", leaf, offset, text) when unambiguous;
    ("ambiguous", why) otherwise."""
    entry = annotation.as_read(entry, puzzle)    # a whole clue printed at another number
    ann = entry.get("annotation")
    clue = (entry.get("clue") or {}).get("text")
    if not isinstance(ann, dict) or not isinstance(clue, str) or _theme_source(puzzle):
        return None
    leaves = wordless_leaves(puzzle, entry)
    if not leaves:
        return None
    if entry.get("definitionSource"):
        ann = {k: v for k, v in ann.items() if k != "definitions"}    # offsets in another clue
    nums = unquoted_numbers(ann, clue, annotation.held_definitions(entry, puzzle))
    if not nums:
        return None
    if len(nums) == 1 and len(leaves) == 1:
        return ("fix", leaves[0], nums[0][0], nums[0][1])
    return ("ambiguous", f"{len(leaves)} words-less leaf(s) {[l['gives'] for l in leaves]}, "
                         f"{len(nums)} unquoted number(s) {[n[1] for n in nums]}")


def mend_puzzle(puzzle):
    """([ "7D" ], [ "7D why" ]): clues mended in place, and ambiguous ones left alone."""
    done, left = [], []
    for e in puzzle.get("entries") or []:
        tag = f"{e.get('number')}{'A' if e.get('direction') == 'across' else 'D'}"
        p = plan(puzzle, e)
        if not p:
            continue
        if p[0] == "ambiguous":
            left.append(f"{tag} {p[1]}")
            continue
        _, leaf, at, text = p
        rest = {k: v for k, v in leaf.items() if k not in ("words", "at")}
        leaf.clear()
        leaf.update({"words": text, "at": at, **rest})
        done.append(tag)
    return done, left


def stored(puzzle, path):
    """mend_puzzle: annotate_check runs it on the file as applied, tools/repairs.py sweeps with it."""
    return mend_puzzle(puzzle)
