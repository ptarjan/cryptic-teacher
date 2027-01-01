"""A page whose clues lead to names of places, each entered as a two-letter index mark of the vehicles registered there (`openGrid` way
`cited`, `labelled`; Listener 2100, "When solved, the puzzle explains in what form the names to which the clues lead are to be inserted
into the diagram").

Each clue is labelled with the numbers of its two squares, so nothing is laid by the solver. The count at a clue is of the name, which the
line keeps as `alteration.from`, with one step, `indexMark`. The step is held to a table of the marks, tools/data/index_marks.json, {mark:
the places it was issued at}: every place of Great Britain and Ireland to 1974, as two published lists have them, joined
(anglia-models.co.uk/history-regnouk02.htm and icenicam.org.uk/articlez/archive/arc0607.html). And the form itself is the page's own to say:
the rows of the solved grid have to read it out."""
import json
import re
from functools import cache
from pathlib import Path

import groups

#: The option of `openGrid` that files this, and the preamble's words for it.
KEY, OP = "labelled", "indexMark"
SAID = re.compile(r"\bthe puzzle explains in what form the names to which the clues lead are to be (?:inserted into|entered in) the "
                  r"(?:diagram|grid)\b", re.I)
#: The form, as the solved rows read.
FORM = "INDEXMARKS"
LABEL = re.compile(r"(\d+), (\d+)")


@cache
def places():
    """{mark: the letters of each place it was issued at}. A hyphenated town goes by its first word too (STOKE)."""
    table = json.loads((Path(__file__).parent / "data" / "index_marks.json").read_text(encoding="utf-8"))
    def letters(name):
        return re.sub("[^A-Z]", "", name.upper())
    return {mark: {letters(n) for name in names for n in ([name, name.split("-")[0]] if re.search("-(?:on|upon|in)-", name) else [name])}
            for mark, names in table.items()}


def enters(before, after):
    """The `indexMark` op: `after` is a mark issued at the place `before`."""
    return before in places().get(after, ())


def filed(puzzle):
    """Whether the puzzle files this form."""
    said = (puzzle or {}).get("openGrid")
    return isinstance(said, dict) and said.get(KEY) is True


def squares(puzzle, item):
    """The two squares whose printed numbers (`marked`) the label of the line `item` gives, or [] where it gives no two of them."""
    at = {}
    for mark in puzzle.get("marked") or ():
        at.setdefault(str(mark.get("text")), []).append((mark["x"], mark["y"]))
    said = LABEL.fullmatch(item.get("label") or "")
    found = [at.get(n) or [] for n in said.groups()] if said else []
    return [sq for sq, in found] if found and all(len(sqs) == 1 for sqs in found) and found[0] != found[1] else []


def stated(puzzle):
    """Whether the preamble says this of an open grid, and every line is labelled with two of its squares."""
    lines, said = [item for _, item in groups.off_grid(puzzle)], puzzle.get("preamble") or ""
    said = said if isinstance(said, str) else " ".join(map(str, said))
    return "openGrid" in puzzle and bool(lines and SAID.search(said)) and all(squares(puzzle, item) for item in lines)


def lay(puzzle):
    """Give a puzzle whose preamble says so this form: changed in place."""
    if stated(puzzle):
        puzzle["openGrid"] = {"way": "cited", KEY: True}


def page_faults(puzzle):
    """What keeps a page from this form: the preamble's words, and two numbered squares to a line, and no square of the grid in none."""
    said = puzzle.get("preamble") or ""
    if not SAID.search(said if isinstance(said, str) else " ".join(map(str, said))):
        return ["openGrid cited: `labelled` is of a preamble that says the puzzle explains in what form its names are inserted"]
    out, named = [], []
    for cid, item in groups.off_grid(puzzle):
        named += (two := squares(puzzle, item))
        if not two:
            out.append(f"openGrid cited: line {cid}: its label {item.get('label')!r} is not the numbers of two squares")
    if not out and set(named) != set(at for e in puzzle["entries"] for at in groups.cells(e)):
        out.append("openGrid cited: the labels do not name every square of the grid")
    return out


def faults(puzzle):
    """What is wrong with the solved lines and rows: each line keeps the name it stands for, and the rows say the form."""
    out = [f"openGrid cited: line {cid} {item['solution']}: its `alteration` is not one `{OP}` step from the name its clue leads to"
           for cid, item in groups.off_grid(puzzle) if [s.get("op") for s in (item.get("alteration") or {}).get("steps") or ()] != [OP]]
    if FORM not in "".join(e.get("solution") or "" for e in puzzle["entries"]):
        out.append("openGrid cited: the rows do not say in what form the names are inserted, and the preamble says the puzzle does")
    return out
