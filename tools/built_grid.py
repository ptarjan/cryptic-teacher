"""A page that prints no grid at all and has the solver build one (`openGrid` "built", Listener 3713: "Solvers will need to
construct the grid, which is composed of squares touching along common sides").

Nothing the page prints says how big the built grid is, so what is filed is a sheet to build it on, and never the grid's own
size, outline or bars, which are part of the answer. The sheet's size is worked out from the clue lists alone (sheet): a
row for each across line and a column for each down one, which hold any grid with an answer in each of its rows and columns.
Any other size is refused (faults), so the size of a printed solution cannot be filed by mistake."""
import re

#: The preamble's words that the grid is the solver's to build, where the page prints none.
SAID = re.compile(r"\bsolvers?\s+(?:will\s+(?:need|have)\s+to|must|should|(?:is|are)\s+to|has\s+to|have\s+to|needs?\s+to)\s+"
                  r"(?:construct|build)\s+the\s+grid\b", re.I)


def sheet(ways):
    """(rows, columns) of the sheet for a list whose lines stand under `ways`, "across" or "down" each, or None where one of the lists is
    missing or a line stands in neither."""
    across, down = ways.count("across"), ways.count("down")
    return (across, down) if across and down and across + down == len(ways) else None


def faults(puzzle, ways, letters=None, lines=()):
    """What is wrong with a `built` page whose lines stand under `ways`. `letters`: {(x, y): what a solved fill has there}, or None while
    it is unsolved; `lines`: [(answer, its way)] of those that go in the grid."""
    size = (puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"])
    out = []
    if not SAID.search(puzzle.get("preamble") or ""):
        out.append("openGrid: `built` is of a page whose preamble has the solver construct the grid")
    if size != (want := sheet(ways)):
        out.append(f"openGrid: the page prints no grid, so {size[0]} rows by {size[1]} columns is not its own: the sheet to build on has "
                   + (f"{want[0]} by {want[1]}, a row for each across line and a column for each down one" if want else
                      "a row for each across line and a column for each down one, and the list does not say which its lines are"))
    if drawn := [key for key in ("bars", "dashedBars", "blocksToAdd", "marked", "shaded", "edgeLabels", "board") if puzzle.get(key)]:
        out.append(f"openGrid: the page prints no grid, so it has no {', '.join(drawn)}")
    if sum(e["length"] for e in puzzle["entries"]) != size[0] * size[1]:
        out.append("openGrid: the page prints no grid, so no square of the sheet is black")
    return out or ([] if letters is None else laid_faults(letters, size, lines))


def laid_faults(letters, size, lines):
    """What is wrong with the grid a solved fill builds on its sheet: its squares touch along their sides in one piece with no empty square
    shut inside, and each answer reads along a row or down a column, a down one going on over the built grid's own edge."""
    used = {at for at, text in letters.items() if text}
    if not used:
        return ["openGrid: nothing is built on the sheet"]
    if reached(min(used), used) != used:
        return ["openGrid: the squares of the built grid do not all touch along their sides"]
    spare = {(x, y) for x in range(-1, size[1] + 1) for y in range(-1, size[0] + 1)} - used
    if inside := sorted(spare - reached((-1, -1), spare)):
        return [f"openGrid: the built grid has empty squares inside it: {inside[:5]}"]
    rows = ["".join(letters.get((x, y)) or " " for x in range(size[1])).split() for y in range(size[0])]
    cols = ["".join(letters.get((x, y)) or " " for y in range(size[0])).split() for x in range(size[1])]
    return [f"openGrid: line {k}: {answer} does not read {way} in the built grid" for k, (answer, way) in enumerate(lines, 1)
            if not (any(answer in run for row in rows for run in row) if way == "across" else
                    any(len(answer) <= len(run) and answer in run * 2 for col in cols for run in col))]


def reached(start, squares):
    """Those of `squares` that steps from side to side lead to from `start`, one of them."""
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        new = {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} & squares - seen
        seen |= new
        todo += new
    return seen
