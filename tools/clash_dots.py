"""A page that puts a dot where an across and a down entry clash, and counts them (Listener 4071: "Five dots must appear in the
completed grid. Four of these result from clashing across and down entries").

The dot stands for a run of letters in each of the two answers that cross there, TZI(GANY) and SO(MEDE)LE, so an entry is `TZI.` from
TZIGANY, by a `symbol` step; the two runs together name what the dot is, which the solver is asked for. No page says which letters go,
so the counts prove them (faults): the grid holds as many dots as the page says, and the lines that hold one, each a single dot with
every other letter entered plainly, are just an across and a down line for each clash. A dot that no clash makes is on no line."""
import re

import groups
import open_grid
import preamble_grants
import shared_signs
from unclued_counts import COUNT, number

DOT = "."
SAID = re.compile(rf"\b{COUNT}\s+dots\s+must\s+appear\s+in\s+the\s+(?:completed\s+|final\s+)?grid\.\s+{COUNT}\s+of\s+these\s+result\s+from\s+"
                  r"clashing\s+across\s+and\s+down\s+entries\b", re.I)


def said(puzzle):
    """(the dots in the grid, those that clashes make) by the preamble of an `openGrid` page, or None."""
    m = SAID.search(preamble_grants.stated(puzzle)) if "openGrid" in (puzzle or {}) else None
    return m and (number(m[1]), number(m[2]))


def dotted(before, after):
    """The `symbol` op of such a page: `after` is `before` with one dot for a run of its letters."""
    return shared_signs.signs(after) == [DOT] and bool(shared_signs.piece(before, after))


def runs(puzzle):
    """{square: {"across", "down": (line name, the letters its dot stands for or None)}} of the lines that hold a dot."""
    at, out = open_grid.starts(puzzle), {}
    for k, (item, way) in enumerate(open_grid.headings(puzzle), 1):
        held = item.get("solution") or ""
        if DOT not in held or way is None or len(at.get(item.get("label")) or ()) != 1:
            continue
        (x, y), n = at[item["label"]][0], held.index(DOT)
        square = (x + n, y) if way == "across" else (x, y + n)
        out.setdefault(square, {})[way] = (groups.line_name(puzzle, k), shared_signs.piece((item.get("alteration") or {}).get("from"), held))
    return out


def faults(puzzle):
    """What in the solved page disagrees with its preamble's counts of dots, [] for any other page."""
    if not (counts := said(puzzle)) or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    total, clashes = counts
    dots = {sq for e in puzzle["entries"] for sq, ch in zip(groups.cells(e), e["solution"]) if ch == DOT}
    out = [] if len(dots) == total else [f"the grid holds {len(dots)} dots, and the preamble says {total}"]
    lines = runs(puzzle)
    for square, ways in sorted(lines.items()):
        names = " and ".join(name for name, _ in ways.values())
        if len(ways) != 2:
            out.append(f"{names}: the dot at {square} is on one line only, and a clash is of an across and a down one")
        out += [f"{name}: a dot stands for letters of its answer, so give the whole answer as its `from`, one dot in it and every other "
                "letter entered plainly" for name, run in ways.values() if not run]
    if len(lines) != clashes:
        out.append(f"{len(lines)} dots are on lines, and the preamble says {clashes} result from clashes")
    out += [f"{groups.line_name(puzzle, k)}: {item['alteration']['from']} is entered as {item['solution']}, with no dot: everything else goes in "
            "plainly" for k, item in enumerate(puzzle["offGrid"], 1) if item.get("solution") and item.get("alteration") and DOT not in item["solution"]]
    return out


def told(puzzle):
    """What the solver's packet says of it, [] for any other page."""
    return ["Where an across and a down answer clash the square takes a dot, which stands for a run of letters in each. Give such a line's "
            '"answer" with "." for them and the whole answer as "from" (TZIGANY as "TZI."); every dot stands in its row too.', ""] if said(puzzle) else []
