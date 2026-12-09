"""The label words a scan's reader left at the head of a linked leader's clue.

A print heads a leader with its light numbers ("12, 6 down Bird's body on fish (8)", "28 and 7 across Drink
these"); the reader took the number cut away and kept "Down" or "And across" as clue words. `cut(text)` is the
clue's words without them, or None. "Down"/"Across" can be a real first word, so a cut needs the evidence: the
leader is linked (a `group` whose first light is its own), the label is only those words (no figure: "13 across
Hard to shift" is a clue naming a light), and a capital starts what follows ("Down To reveal its charms";
"Down to earth" stays)."""
import json
import re

import count_leak
import enumeration
import provenance

_LABEL = re.compile(r"^\s*(?:(?:(?:and|&)\s+)?(?:across|down|ac|dn)(?=[\s,.:;])[\s,.:;]+)+", re.I)


def cut(text):
    m = _LABEL.match(text or "")
    if not m:
        return None
    rest = text[m.end():]
    if not rest.lstrip('"\u201c\u2018(')[:1].isupper():
        return None
    return rest


def recut(entry, words):
    """A copy of `entry` whose clue text is `words`, its hint offsets moved with the cut (each cut span on its
    own: count_leak.offsets_cuts), or None when the cut would change what the annotation quotes: every definition,
    leaf and other quoted string of the clue must keep its own words, still standing where its `at` says."""
    text = entry["clue"].get("text") or ""
    out = json.loads(json.dumps(entry))
    was = [(h[k], h.get("at") if isinstance(h, dict) else None) for h, k in enumeration._quoted_strings(out)]
    enumeration.rewrite_entry(out, lambda t: (words, count_leak.offsets_cuts(t, words)) if t == text
                              else (t, list(range(len(t) + 1))))
    now = [(h[k], h.get("at") if isinstance(h, dict) else None) for h, k in enumeration._quoted_strings(out)]
    if len(now) != len(was):
        return None
    for (before, _), (after, at) in zip(was, now):
        if not isinstance(after, str) or not after.strip() or after != before:
            return None
        if isinstance(at, int) and out["clue"]["text"][at:at + len(after)] != after:
            return None
    return out


def swapped(puzzle, entries, i, words):
    """`entries` (puzzle's, copied) with light `i` recut to `words`, or None when the cut is refused: recut's own
    refusal, or a puzzle that puzzle_schema.validate faults where the filed one was not."""
    import puzzle_schema
    new = recut(entries[i], words)
    if new is None:
        return None
    out = list(entries)
    out[i] = new
    if set(puzzle_schema.validate({**puzzle, "entries": out})) - set(puzzle_schema.validate(puzzle)):
        return None
    return out


def mended(puzzle):
    """`puzzle` with the label words cut from each linked leader's clue (hint offsets moved with them), an OCR channel's only."""
    if (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
        return puzzle
    entries = puzzle.get("entries") or []
    out = None
    for i, e in enumerate(entries):
        g = e.get("group")
        clue = e.get("clue")
        if not g or not isinstance(clue, dict) or g[0] != f"{e.get('number')}-{e.get('direction')}":
            continue
        text = clue.get("text") or ""
        words = cut(text)
        if words is None or words == text:
            continue
        got = swapped(puzzle, out or entries, i, words)
        if got is not None:
            out = got
    return puzzle if out is None else {**puzzle, "entries": out}
