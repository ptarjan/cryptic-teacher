"""A note of the editor's that the page prints in square brackets after a clue's count: "It is twice \u2014\u2014. (5) [Shortest
spelling.]" (Listener 1103). It is no word of the clue and no part of the count, so it is the clue's `countNote`, brackets and
all, and the app and the pages show it after the count. A bracket printed before the count, or on a clue with no count, is
the clue's own words (source_rows.seen_print)."""
import re

NOTE = re.compile(r"\[[^\[\]]*[A-Za-z]{2}[^\[\]]*\]")
NOTED = re.compile(rf"(?P<text>.*\S) \((?P<count>\d{{1,2}}(?:[,\-'] ?\d{{1,2}})*)\) (?P<note>{NOTE.pattern})", re.S)


def parted(clue):
    """`clue` with a note typed after its count as its `countNote` and the count as its `enumeration`; any other as it is."""
    m = None if clue.get("enumeration") else NOTED.fullmatch(clue.get("text") or "")
    return {**clue, "text": m["text"], "enumeration": m["count"].replace(" ", ""), "countNote": m["note"]} if m else clue


def faults(puzzle):
    """What is wrong with each `countNote` of `puzzle`: one that is not a whole bracketed note, or stands after no count."""
    named = [(f"{e['number']}-{e['direction']}", e) for e in puzzle.get("entries") or []]
    named += [(f"clue line {k}", item) for k, item in enumerate(puzzle.get("offGrid") or [], 1)]
    out = []
    for name, item in named:
        clue = item.get("clue") or {}
        if "countNote" not in clue:
            continue
        if not NOTE.fullmatch(clue["countNote"]):
            out.append(f"{name}: countNote {clue['countNote']!r} is no note in square brackets")
        if not clue.get("text") or not clue.get("enumeration"):
            out.append(f"{name}: countNote stands after no clue with a count")
    return out
