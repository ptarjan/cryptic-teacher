"""A page that prints no grid at all and has the solver build one (`openGrid` "built", Listener 3713: "Solvers will need to
construct the grid, which is composed of squares touching along common sides").

Nothing the page prints says how big the built grid is, so what is filed is a sheet to build it on, and never the grid's own
size, outline or bars, which are part of the answer. The sheet's size is worked out from the clue lists alone (sheet): a
square of as many rows and columns as the longer list has lines. Any other size is refused (faults), so the size of a printed
solution cannot be filed by mistake.

What is built need not be flat. 3713's grid is a strip given a half turn and joined end to end, written on all along its one
side. The page does not say so, so its shape (`openGrid.strip`) is written with a solve and never before it. It is laid on the
sheet as the strip lies cut open: the rows of its front, and under them those of its back. So an across line that runs off the
right end of a row of the front goes on in the same row of the back, and off that one on the front again, and a down line that
goes over the edge goes on round the back in its own column (strip_square). strip works the whole of it out from the answers."""
import re
from itertools import product

#: The preamble's words that the grid is the solver's to build, where the page prints none.
SAID = re.compile(r"\bsolvers?\s+(?:will\s+(?:need|have)\s+to|must|should|(?:is|are)\s+to|has\s+to|have\s+to|needs?\s+to)\s+"
                  r"(?:construct|build)\s+the\s+grid\b", re.I)

#: The preamble's words that a clued line crosses every letter of the unclued ones.
FULLY = re.compile(r"\bunclued\s+(?:across\s+)?entries\s+\(fully\s+checked\b", re.I)


def sheet(ways):
    """(rows, columns) of the sheet for a list whose lines stand under `ways`, "across" or "down" each, or None where one of the lists is
    missing or a line stands in neither. A square: a row or a column of the built grid may have no line of its own (three columns of
    3713 have no down one), so neither list alone says how far it goes."""
    across, down = ways.count("across"), ways.count("down")
    return (max(across, down),) * 2 if across and down and across + down == len(ways) else None


def strip_square(row, place, long, deep):
    """The square (x, y) of the sheet for the square `place` along row `row` of a strip of `deep` rows, each `long` squares on its front
    and as many on its back. The half turn makes one round of the two: the front's end is the back's start, and the back's the front's."""
    back, x = divmod(place % (2 * long), long)
    return x, row + deep * back


def strip(answers):
    """({"long", "deep", "halfTurn"}, {(x, y): letter}, [the squares of each line]) of the one strip with a half turn that the `answers`,
    [(answer, its way)] in the order of the list, fill, or None. Each across line follows the last round a row, a letter to
    a square and none left over, the first from the top left square; the first line to start in a lower row may leave squares before it that
    the row's last line comes round to. Each down line reads from a front or a back edge round to where it set off. None where no
    strip is filled so, or more than one: then nothing shows which it is."""
    across = [word for word, way in answers if way == "across"]
    down = [word for word, way in answers if way == "down"]
    if not across or not down or len({len(word) for word in down}) != 1 or len(down[0]) % 2:
        return None
    deep, area = len(down[0]) // 2, sum(map(len, across))
    if area % (2 * deep):
        return None
    long = area // (2 * deep)
    rows, row = [], []
    for word in across:
        row.append(word)
        if sum(map(len, row)) >= 2 * long:
            rows.append(row)
            row = []
    if row or len(rows) != deep or any(sum(map(len, one)) != 2 * long for one in rows):
        return None
    found = []      # of each strip: its shape, its letters, its lines' squares
    for shifts in product([0], *(range(len(one[-1])) for one in rows[1:])):
        letters, runs = {}, []
        for y, (one, at) in enumerate(zip(rows, shifts)):
            for word in one:
                runs.append([strip_square(y, at + i, long, deep) for i in range(len(word))])
                letters.update(zip(runs[-1], word))
                at += len(word)
        column = [[strip_square(y, place + back, long, deep) for back in (0, long) for y in range(deep)] for place in range(2 * long)]
        reads = ["".join(letters[sq] for sq in run) for run in column]
        starts = [[place for place, read in enumerate(reads) if read == word] for word in down]
        if all(len(one) == 1 for one in starts) and [one[0] for one in starts] == sorted({one[0] for one in starts}):
            found.append(({"long": long, "deep": deep, "halfTurn": True}, letters, runs + [column[one[0]] for one in starts]))
    # where no across line comes to an end of the front or the back, nothing says that the two are one piece
    return found[0] if len(found) == 1 and any(run[0][1] != run[-1][1] for run in found[0][2][:len(across)]) else None


def path(run):
    """The squares `run` as a line's `path`."""
    return " ".join(f"{x},{y}" for x, y in run)


def faults(puzzle, ways, letters=None, lines=(), paths=()):
    """What is wrong with a `built` page whose lines stand under `ways`. `letters`: {(x, y): what a solved fill has there}, or None while
    it is unsolved; `lines`: [(answer, its way)] of those that go in the grid; `paths`: the `path` of each, or None."""
    size = (puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"])
    out = []
    if not SAID.search(puzzle.get("preamble") or ""):
        out.append("openGrid: `built` is of a page whose preamble has the solver construct the grid")
    if size != (want := sheet(ways)):
        out.append(f"openGrid: the page prints no grid, so {size[0]} rows by {size[1]} columns is not its own: the sheet to build on has "
                   + (f"{want[0]} by {want[1]}, as many each way as the longer list has lines" if want else
                      "as many each way as the longer list has lines, and the list does not say which its lines are"))
    if drawn := [key for key in ("bars", "dashedBars", "blocksToAdd", "marked", "shaded", "edgeLabels", "board") if puzzle.get(key)]:
        out.append(f"openGrid: the page prints no grid, so it has no {', '.join(drawn)}")
    if sum(e["length"] for e in puzzle["entries"]) != size[0] * size[1]:
        out.append("openGrid: the page prints no grid, so no square of the sheet is black")
    shape = puzzle["openGrid"].get("strip")
    if letters is None:
        out += ["openGrid: `strip` is what the solver builds, so an unsolved page has none"] if shape else []
    if any(paths) and not shape:
        out.append("openGrid: of the grids that the solver builds, only a solved `strip` has the `path` of its lines")
    return out or ([] if letters is None else strip_faults(puzzle, letters, lines, paths) if shape else laid_faults(letters, size, lines))


def strip_faults(puzzle, letters, lines, paths):
    """What is wrong with a solved fill built on a `strip`: its shape, its squares and the `path` of every line are those that the answers
    make, and a down line crosses every square of the unclued lines where the preamble says they are fully checked."""
    shape, made = puzzle["openGrid"]["strip"], strip(lines)
    if not made:
        return ["openGrid strip: its answers do not fill one strip with a half turn, each across line after the last and each down line over the edge"]
    if shape != made[0]:
        return [f"openGrid strip: its answers fill a strip of {made[0]}, not {shape}"]
    if wrong := sorted(sq for sq in letters.keys() | made[1].keys() if letters.get(sq) != made[1].get(sq, "")):
        return [f"openGrid strip: squares that do not hold what the strip has there: {wrong[:5]}"]
    crossed = {sq for (_, way), run in zip(lines, made[2]) if way == "down" for sq in run}
    bare = [k for k, (item, run) in enumerate(zip(puzzle["offGrid"], made[2]), 1) if item["clue"].get("text") == "Unclued" and not set(run) <= crossed]
    if bare and FULLY.search(puzzle["preamble"]):
        return [f"openGrid strip: the preamble says the unclued lines are fully checked, and no down line crosses some squares of line {bare[0]}"]
    return [f"openGrid strip: line {k}: its `path` is not where {word} lies on the strip" for k, ((word, _), run, given) in enumerate(
        zip(lines, made[2], paths), 1) if given != path(run)]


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
