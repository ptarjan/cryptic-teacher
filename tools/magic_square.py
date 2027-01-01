"""The second diagram of a numerical: a small square to fill as a magic one, beside the grid (Listener 1876).

"When the nine digits, zero excluded, are inserted appropriately in the right-hand diagram, it becomes a magic square. The eight
3-digit numbers ... reading across from left to right, downwards and diagonally from top left and top right corners are denoted by
P, Q, R, S, T, U, V, W, not necessarily respectively."

The page prints the square empty, so it is a `figures` diagram of three empty rows, for the solver to `fill`. The puzzle's `magicSquare` says what goes in it: `named`,
the letters its preamble gives the lines, and, once solved, `rows`, one string of digits to a row. A fill gives those as
"magicSquare": "618/753/294".

Turned or mirrored, a magic square stays one, but other numbers are read off it. Where the preamble says the left-hand side of each
clue is a whole number M/N whose digits are all different, each of the named lines has to be the N of its own clue, which holds
the square to the grid's answers and to one way up."""
import itertools
import re

KEY = "magicSquare"

SAID = re.compile(r"\bnine\s+digits,\s+zero\s+excluded,[^.]{0,80}\bdiagram,\s+it\s+becomes\s+a\s+magic\s+square\b", re.IGNORECASE)
NAMED = re.compile(r"\bacross\s+from\s+left\s+to\s+right,\s+downwards\s+and\s+diagonally\s+from\s+top\s+left\s+and\s+top\s+right\s+corners"
                   r"\s+are\s+denoted\s+by\s+((?:[A-Z],\s+)+[A-Z])\b")
#: "each clue is of the form M/N, an integer, in which the six digits of M and the three digits of N are all different".
OVER = re.compile(r"\bleft-hand\s+side\s+of\s+each\s+clue\s+is\s+of\s+the\s+form\s+M/N,\s+an\s+integer,\s+in\s+which\s+the\s+\w+\s+digits\s+of\s+M"
                  r"\s+and\s+the\s+\w+\s+digits\s+of\s+N\s+are\s+all\s+different\b")
#: A clue's M/N: a light's letter, primed where it is read backwards, over a line's, as it is or as p(N), some order of its digits.
SIDE = re.compile(r"^([A-Za-z])([\u2032']?)/(?:([A-Z])|p\(([A-Z])\))(?=\s*=)")

DIGITS = "123456789"

#: The square as the page prints it.
PRINTED = {"kind": "diagram", "fill": True, "rows": [["", "", ""]] * 3}


def told(preamble):
    """The letters a preamble gives the lines of its magic square, as one string, or None for a preamble with no such square."""
    named = SAID.search(preamble or "") and NAMED.search(preamble)
    return "".join(re.findall("[A-Z]", named[1])) if named else None


def lines(rows):
    """The numbers read off a square: across, down, and from its top left and top right corners."""
    return [*rows, *map("".join, zip(*rows, strict=True)), "".join(row[i] for i, row in enumerate(rows)),
            "".join(row[-1 - i] for i, row in enumerate(rows))]


def square_faults(rows):
    """Why `rows` are no magic square of the nine digits."""
    if not isinstance(rows, list) or len(rows) != 3 or not all(isinstance(row, str) and re.fullmatch("[0-9]{3}", row) for row in rows):
        return ["its rows are not three strings of three digits"]
    if sorted("".join(rows)) != list(DIGITS):
        return ["it does not hold each of the digits 1 to 9 once"]
    sums = {sum(map(int, line)) for line in lines(rows)}
    return [f"its rows, columns and diagonals do not add up alike: {sorted(sums)}"] if len(sums) > 1 else []


def sides(puzzle):
    """{line's letter: (light's letter, read backwards, its digits in any order)} of the clues' left-hand sides."""
    found = [SIDE.match(line["clue"]["text"]) for line in puzzle.get("offGrid") or ()]
    return {m[3] or m[4]: (m[1], bool(m[2]), bool(m[4])) for m in found if m}


def divides(number, line, any_order):
    """Whether the digits of `number` and `line` are all different, with no 0, and `line` (or some order of it) divides it."""
    both = number + line
    return "0" not in both and len(set(both)) == len(both) and any(
        int(number) % int("".join(p)) == 0 for p in (itertools.permutations(line) if any_order else (line,)))


def lines_named(puzzle, rows):
    """Each way, {letter: number}, to give the square's lines to the letters so that every clue's M/N is what the preamble says."""
    answers, read = {e.get("label"): e.get("solution") or "" for e in puzzle["entries"]}, lines(rows)
    ways = [{}]
    for letter, (light, back, any_order) in sides(puzzle).items():
        number = answers.get(light, "")[::-1 if back else 1]
        fit = [k for k, line in enumerate(read) if number and divides(number, line, any_order)]
        ways = [{**way, letter: k} for way in ways for k in fit if k not in way.values()]
    return [{letter: read[k] for letter, k in way.items()} for way in ways]


def faults(puzzle):
    """What is wrong with a puzzle's `magicSquare`: with what the page prints of it and, once solved, with its rows."""
    if KEY not in puzzle:
        return []
    square, named = puzzle[KEY], told(puzzle.get("preamble"))
    if puzzle.get("numeric") is not True:
        return [f"{KEY} beside no `numeric`"]
    if not named or square.get("named") != named or len(set(named)) != 8:
        return [f"{KEY}: its `named` are not eight letters that the preamble gives the lines of a magic square: {named}"]
    if [f for f in puzzle.get("figures") or () if "fill" in f] != [PRINTED]:
        return [f"{KEY}: the page's empty square is not its one figure to fill: {PRINTED}"]
    over = bool(OVER.search(puzzle["preamble"]))
    if over and set(sides(puzzle)) != set(named):
        return [f"{KEY}: the clues' left-hand sides have {sorted(sides(puzzle))} below the line, not each of {named}"]
    solved = all(e.get("solution") for e in puzzle["entries"])
    if "rows" not in square:
        return [f"{KEY}: every light is answered, and the square has no `rows`"] if solved else []
    if why := square_faults(square["rows"]):
        return [f"{KEY}: {w}" for w in why]
    if not solved:
        return [f"{KEY}: it has `rows`, and not every light is answered"]
    if over and not lines_named(puzzle, square["rows"]):
        return [f"{KEY}: its lines cannot be {', '.join(named)}: no way to share them out makes each clue's left-hand side a whole number of "
                "digits all different (is the square turned or mirrored?)"]
    return []


def filled(puzzle, given):
    """The puzzle's `magicSquare` with the rows a fill gives: "618/753/294", or a list of them."""
    return {**puzzle[KEY], "rows": given.split("/") if isinstance(given, str) else given}
