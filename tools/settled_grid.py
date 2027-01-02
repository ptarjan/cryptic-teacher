"""A typed page's grid settled another way than by two readers typing it alike, and the check that two readers are two.

file_typed_pages.py --grids takes JSON lines, one a grid:

    {"id": "listener-3752", "rows": [a .grid file's rows], "method": one of METHODS, "by": who settled it,
     "evidence": [what they saw, in words], "file": the evidence, beside the JSON lines, "numbers": [[number, row, col]]
     (or the letter that names a light, "a", one line for each where a square prints two),
     "unnumbered": [[row, col, "across" or "down"]]}

`numbers` only where the page's numbers are not the usual ones. `unnumbered`: every light whose first square the page
prints no number in, and none that has one, so a number missed or a bar too few is refused; `numbers` with it. A run of two is
named there where a number the diagram leaves out would stand at it (reconstruct_grid.in_order), and a light whose clue has a
number the diagram does not print, one past its last (past_last).
`lone`: the numbers in `numbers` the page prints in a square where no light starts, for its preamble to name (Listener 2071's
"3-58"). One with a clue is refused: a bar was missed there.
`checked` runs the evidence again on every filing:

    counts     no file: every light of the grid has a clue under its number, and every clue a count that fills it, in each
               reader's own list. A bar moved, lost or added changes a light's length or the numbering.
    picture    `file`: the bars measured on the scan ([{"lattice", "rows"}]). A side where they differ from `rows` stands
               only where the lights both sides of it have a count that fills them. Blocks must be as measured, but where the
               page's `blank` row records an open panel (panel_of).
    solution   `file`: the grid typed off the printed solution, a picture of its own. The rows are the same.
    readings   `files`: two .grid files. Where they differ, `look`: the enlargement (an image) that settled them, and
               every side is as one of the two has it. Two that are both the rows need no look.

A page that numbers none of its clues has nothing to try a grid by, light by light. Its grid is settled only by such `files`,
both the rows, where two of the page's readers, different models (their answer.json), each typed those rows, and the page itself
counts its lights and the grid has them (unclued_counts.untallied), or its clue lines name every light of the grid, and no
other, as "13A" and "3D" (Listener 2186's sums). One reader's grid is refused, whoever else says it is so.
Where its clue lines name some of the lights and nothing it says accounts for the rest (Listener 4101), the grid wants this too:

    "printed": {"files": [two .grid files], "look": the picture of the later page that prints this puzzle's solution}

each typed off that picture, bars and all, by a reader of its own (<id>.answer.json beside it, tools/reader_answer.py), who is neither
the other nor one of the page's readers, and whose answer holds those rows and a line "heading: " with the puzzle's number as printed
over the solution. Both are the rows, side for side, or the grid is held (by_printed).

Two such readings that are both the rows (`files`, beside any method) hold the bars by themselves. A page may then print no
counts, or a few that do not fill their lights (OFF_MOST): "off" in what `checked` gives, for the filer to file as printed.

A person's look with none of these is one reading, and settles nothing. What was checked is filed in
data/settled_grids.tsv (record).
"""

import hashlib
import itertools
import json
import re
from itertools import combinations

import half_columns
import lettered
import paired_pages
import unclued_counts
from grid_lights import alone

WAYS = ("across", "down")
METHODS = ("counts", "picture", "solution", "readings")
RECORD = half_columns.SETTLED
#: The least share of sides a measured picture must have as the rows do: below it the lattice lies on something else.
ALIKE = 0.95
#: The largest share of a page's counts that may be off lights two readers drew alike: more, and it is the grid that is wrong.
OFF_MOST = 0.1
HOW = ('say how the grid was settled in a --grids line instead (tools/settled_grid.py: "method", "by", "evidence"), or put each '
       "reader's own whole answer beside its files as <id>.answer.json")


def total(count):
    return sum(map(int, re.findall(r"\d+", count or "")))


#: A count the paper prints with a note on its words, "(11, three words)", "(9, hyphen)", "(8, two words, with hyphen)", "(12, 2 words)": typed_clues leaves it in the
#: clue's words, and its one figure is still the printed length of the light.
NOTED = re.compile(r"\(\s*(\d{1,2})\s*,\s*(?:(?:one|two|three|four|five|six|[2-8])\s+words"
                   r"(?:,\s*with\s+hyphen)?|hyphen(?:ed|ated)?)\s*\)$")


#: The page's own word that a clue's two closing numbers are the length of its answer and then of what is entered (Listener 4308).
ANSWER_ENTRY = re.compile(
    r"(?i)\bfirst\s+(?:number|figure)\s+in\s+(?:brackets|parentheses)\s+(?:is|gives|shows|indicates)\s+the\s+"
    r"(?:length\s+of|number\s+of\s+(?:digits|letters)\s+in)\s+the\s+(?:clue\s+|clue['\u2019]s\s+)?(?:answer|solution)\W+"
    r"(?:and\s+|while\s+)?the\s+second(?:\s+(?:number|figure))?\s+(?:(?:is|gives|shows|indicates)\s+)?the\s+"
    r"(?:length\s+of|number\s+of\s+(?:digits|letters)\s+in)\s+the\s+(?:grid\s+|diagram\s+)?entry\b")


def entry_counts(lists, lights):
    """(the typed `lists` with each clue's count the second of its two numbers, None), or (None, why not): on an ANSWER_ENTRY
    page every clue must print two numbers, the second of them the squares of its light in `lights`. No misprint is let by."""
    pairs = [{k: re.fullmatch(r"\d+,(\d+)", str(count or "").replace(" ", "")) for k, (_, count) in clues.items()} for clues in lists]
    if odd := sorted({k for pair in pairs for k, m in pair.items() if not m or int(m[1]) != len(lights.get(k, ()))}):
        return None, f"the second number of its count is not the length of the entry in {odd[:6]}"
    return [{k: (text, pair[k][1]) for k, (text, _) in clues.items()} for clues, pair in zip(lists, pairs)], None


def printed_total(clue):
    """The squares a typed clue (text, count) prints, 0 where it prints none."""
    text, count = clue
    noted = not count and NOTED.search(text or "")
    return int(noted[1]) if noted else total(count)


def sides(rows):
    """{(row, col, "r" or "b"): whether a bar is there} of every inner side, and the blocks."""
    out = {}
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            out[y, x, "#"] = c == "#"
            if x + 1 < len(row):
                out[y, x, "r"] = c in "r+"
            if y + 1 < len(rows):
                out[y, x, "b"] = c in "b+"
    return out


def sound(rows):
    return isinstance(rows, list) and rows and all(isinstance(r, str) for r in rows) and len({len(r) for r in rows}) == 1 \
        and not set("".join(rows)) - set("rb+.#")


def rows_in(path):
    """The rows of a typed .grid file, or None where there is no such file or it is no grid."""
    if not path.is_file():
        return None
    rows = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows if sound(rows) else None


def down_last(name):
    """Sorts the two letters of one square: the down light's small Latin letter after a capital or a Greek one (Listener 928's
    "β x")."""
    return name.islower() and not lettered.GREEK.fullmatch(name), name


def named_by_letter(rows, numbers, unnumbered=(), clued=()):
    """lights_named of a page that names its lights by letters (tools/lettered.py), under our numbers for them, by which its typed
    clues go to the filer."""
    import reconstruct_grid as rg
    names, left, out = lettered.print_labels(rows, numbers), set(unnumbered), {}
    ours = lettered.numbers(names)
    runs = {(cells[0], way): cells for (_, way), cells in rg.light_cells(rows).items()}
    lone = {(at, way): [at] for at in numbers for way in WAYS if f"{ours[at]}-{way}" in clued and alone(rows, *at, way)}
    for (at, way), cells in {**runs, **lone}.items():
        if names[at[0]][at[1]].isdigit() or lettered.name_of(names, *at, way):
            out[f"{ours[at]}-{way}"] = [tuple(c) for c in cells]
        elif (*at, way) in left:
            left.remove((*at, way))
            out[f"r{at[0] + 1}c{at[1] + 1}-{way}"] = [tuple(c) for c in cells]
        elif len(cells) > 2:
            return None
    return None if left else out


def lights_named(rows, numbers, unnumbered=(), clued=()):
    """{light id under the printed number: its cells}, or None where a light's first square prints none and it is not one of
    the `unnumbered` ((row, col, way)), or one of those has a number or is no light. An unnumbered light is "r2c3-down".
    An undeclared run of two squares with no printed number is no light (Listener 113) and has no line here. `clued`: the ids
    the typed clues are under. Where they are all of one way, the runs of the other are named by no number and are no
    lights here (the rows of Listener 1065, clued by its columns alone); whether the page says so is asked of its
    preamble (file_typed_pages.silent_way). A clue's number may stand in a part of one square (grid_lights.alone): an answer in two
    parts, the first of one letter (Listener 2123)."""
    import reconstruct_grid as rg
    out, left = {}, set(unnumbered)
    ways = {k.split("-")[1] for k in clued}
    for (y, x), n in numbers.items():
        for way in ways:
            if f"{n}-{way}" in clued and alone(rows, y, x, way):
                out[f"{n}-{way}"] = [(y, x)]
    for (n, way), cells in rg.light_cells(rows).items():
        if len(ways) == 1 and numbers and way not in ways and (*cells[0], way) not in left:
            continue
        shown = numbers.get(tuple(cells[0])) if numbers else n
        if shown is None and (start := (*cells[0], way)) in left:
            left.remove(start)
            shown = f"r{cells[0][0] + 1}c{cells[0][1] + 1}"
        if shown is None and len(cells) == 2:
            continue
        if shown is None or f"{shown}-{way}" in out:
            return None
        out[f"{shown}-{way}"] = [tuple(c) for c in cells]
    return None if left else out


def past_last(lights, numbers, lists):
    """(`lights`, {first square: number}, None), or (None, None, why). A clue may have a number the diagram does not print, one more
    than its last (Listener 257's 49): it is that of the one light with no number that runs its way, starts after the last number in
    reading order and has the squares of its count, which is named by it. {} where no single clue is so."""
    lost = {k for clues in lists for k in clues} - set(lights)
    if len(lost) != 1 or not numbers or not all(isinstance(n, int) for n in numbers.values()):
        return lights, {}, None
    (key,), last = lost, max(numbers, key=numbers.get)
    n, way = key.split("-")
    if int(n) != numbers[last] + 1:
        return lights, {}, None
    fit = [k for k, cells in lights.items() if k[0] == "r" and k.endswith(way) and cells[0] > last
           and all(key in clues and printed_total(clues[key]) == len(cells) for clues in lists)]
    if len(fit) > 1:
        return None, None, f"gate: the diagram prints no {n}, and {len(fit)} lights with no number may be the clue's: {fit}"
    return ({key if k == fit[0] else k: cells for k, cells in lights.items()}, {lights[fit[0]][0]: int(n)}, None) if fit else (lights, {}, None)


def goes_on(light, lights):
    """The light that begins on the square after the last of `light`, its way, or None."""
    (y, x), way = lights[light][-1], light.split("-")[1]
    after = (y, x + 1) if way == "across" else (y + 1, x)
    return next((k for k, at in lights.items() if k.endswith(way) and at[0] == after), None)


SEE = re.compile(r"\s*see\W*", re.IGNORECASE)


def points_on(light, clue, lights):
    """`lights`: {light: its cells, or how many}. Whether the bracket that ends `clue` (text, count) names another light and is no count: "See (12)" alone, 12 a number the
    diagram prints and not the squares of this light (Listener 209's 11 down, of three); or after other words, where a crop was seen to print the clue so
    (source_rows.seen_print: 209's "would also hamper (32).")."""
    import source_rows
    text, n = clue[0] or "", printed_total(clue)
    said = SEE.fullmatch(re.sub(r"\(\d+\)\W*$", "", text))
    size = lights[light] if isinstance(lights[light], int) else len(lights[light])
    if not said:
        said = any(source_rows.seen_print(whole) for whole in (text, f"{text} ({n})", f"{text} ({n})."))
    return bool(said and n and n != size and any(k.split("-")[0] == str(n) and k != light for k in lights))


def crossed(light, lights, clued):
    """Whether each square of `light` stands in one of the `clued` lights the other way."""
    way = light.split("-")[1]
    return set(lights[light]) <= {at for k in clued if k in lights and k.split("-")[1] != way for at in lights[k]}


def drawn_clueless(light, lights, clued):
    """Whether a light that two blind readings of the diagram drew alike may stand with no clue: a clue was not lost from the
    lists for it, as no number is printed in its first square or it is of two squares, and the page still gives each of its
    letters, in a clued light the other way (Listener 23's three squares under 11 down; 96's 36 across)."""
    return (light[0] == "r" or len(lights[light]) == 2) and crossed(light, lights, clued)


def second_lines(lights, lists, preamble, cols):
    """{light: the (y, x) squares of the line it goes on into} of a page whose preamble says that some solutions are
    continued into a second line (puzzle_integrity.SECOND_LINE, Times 2,180): an across light that ends at the right edge,
    short of its count by just one of the runs the page gives no number, which opens at the left edge one row or two
    further down. None where the page does not say so, the lists count such a light apart, or any such run is no one light's."""
    from puzzle_integrity import SECOND_LINE, next_line
    if not SECOND_LINE.search(preamble or "") or not lists:
        return None
    runs = {k: at for k, at in lights.items() if k[0] == "r" and k.endswith("-across")}
    took = {}
    for k in {k for clues in lists for k in clues if k in lights and k.endswith("-across")} - set(runs):
        totals = {printed_total(clues.get(k, ("", None))) for clues in lists}
        if lights[k][-1][1] != cols - 1 or totals == {len(lights[k])}:
            continue
        fits = [r for r, at in runs.items() if totals == {len(lights[k]) + len(at)}]
        if len(fits) != 1 or not next_line(lights[k][-1][::-1], runs[fits[0]][0][::-1], cols):
            return None
        took[k] = fits[0]
    return {k: runs[r] for k, r in took.items()} if took and sorted(took.values()) == sorted(runs) else None


def by_counts(lights, lists, off=None, misprinted=None, tails_of=None, unsaid=None, over=()):
    """Why the `lights` are not what the counts of the typed `lists` hold them to, or None. `off`: {way: squares a light
    has more than its count}, where the page's preamble says so (steady_shift). `misprinted`: a dict, given where two
    readers drew the grid alike, for {light: the count its squares want} of the few counts, typed alike, that are off. Such a
    grid is proved by the two readings: drawn_clueless and points_on then say what its lists need not hold.
    The filer's word on the page: `tails_of(head, clues, cells)`, the further lights a clue's label names ("(17D, 19U)"),
    and `unsaid(lights, bare, agreed)`, those of the lights with no clue that its preamble does not account for.
    `over`: lights whose counts two readers typed as over their squares (a shape row's `fullSquares`), which hold no bar;
    file_typed_pages.lay_counted holds the page to those lights and no others; or that turn a corner past their run, which
    file_typed_pages.cornered_lights holds to their counts."""
    off, agreed = off or {}, misprinted is not None
    for clues in lists:
        cells = {k: len(at) for k, at in lights.items()}
        took = {k: [k, *(tails_of(k, clues, cells) if tails_of else ())] for k in clues if k in lights}
        # an answer in two parts, a bar between them: its count is of both, and the second has no clue of its own
        runs_on = {k: t for k in took if (t := goes_on(k, lights)) and t not in clues
                   and printed_total(clues[k]) == len(lights[k]) + len(lights[t])}
        tails = {t for group in took.values() for t in group[1:]}
        bare = sorted(set(lights) - set(took) - tails - set(runs_on.values()))
        if unsaid and bare:
            bare = unsaid(lights, bare, agreed)
        if bare := [k for k in bare if k[0] != "r" or len(lights[k]) > 2]:     # a run of two named as unnumbered is no light
            bare = unsaid(lights, bare, agreed) if unsaid else bare
        if agreed:
            bare = [k for k in bare if not drawn_clueless(k, lights, {t for group in took.values() for t in group})]
        if bare:
            return f"no clue is typed for its lights {bare[:6]}"
        counted = {k: printed_total(clue) for k, clue in clues.items() if printed_total(clue) and k not in over
                   and not (agreed and k in lights and points_on(k, clue, lights))}
        if not agreed and (short := sorted(set(clues) - set(counted) - tails - set(over))):
            return f"{short[:6]} print no count to hold it by"
        want = {k: sum(len(lights[t]) - off.get(t.split("-")[1], 0) for t in took[k]) for k in counted}
        wrong = sorted(k for k, n in counted.items() if n != want[k] and k not in runs_on)
        alike = [k for k in wrong if all(printed_total(said.get(k, ("", None))) == counted[k] for said in lists)]
        if wrong and not (agreed and wrong == alike and len(wrong) <= OFF_MOST * len(counted)):
            return f"the count does not fill the light in {wrong[:6]}"
        if agreed:
            misprinted.update({k: want[k] for k in wrong})
    return None


def half_turned(rows):
    """Whether every bar and block of `rows` has its half-turn twin."""
    R, C = len(rows), len(rows[0])
    bars = {(r, c, r, c + 1) for r in range(R) for c in range(C - 1) if rows[r][c] in "r+"}
    bars |= {(r, c, r + 1, c) for r in range(R - 1) for c in range(C) if rows[r][c] in "b+"}
    blocks = {(r, c) for r in range(R) for c in range(C) if rows[r][c] == "#"}
    return (bars == {(R - 1 - y, C - 1 - x, R - 1 - r, C - 1 - c) for r, c, y, x in bars}
            and blocks == {(R - 1 - r, C - 1 - c) for r, c in blocks})


#: A count that is figures alone: "(4 or 6)" and "(two words)" say more than one number of squares.
FIGURES = re.compile(r"\d{1,2}(?:\s*[,\-\u2013'. ]\s*\d{1,2})*")


#: A light's line that is a pointer at one other clue and no more, "See 1.", "(See 19 ac)".
POINTS_BACK = re.compile(r"\W*see\s+(\d{1,2})\s*(?:across|down|ac|dn|a|d)?\W*", re.IGNORECASE)


def one_misprint(grids, lists, tails_of=None):
    """(light, the count printed, its squares) of the one count that two typings of a page print alike and its light does not
    fill, or None. `grids`: the rows each typed; `lists`: each one's clues ({light: (text, count)}); `tails_of` as by_counts takes it.

    A count is the paper's slip, and no misread square or hidden link, only where nothing else of the page is off:
    - the grids are one, with every block and bar at its half-turn twin;
    - each list has a clue for every light and for no other, and every light has a count of its own or is in a linked clue whose
      count fills all its lights. A light left with neither could be the rest of the misfit's answer;
    - one count alone does not fill its light. Two could be one wrong square, or two clues under each other's numbers;
    - the count is over its squares by less than the page's shortest light. A count over by more
      can be of an answer that runs on through lights with clues of their own ("4, 11, 4 Whistler's alleged reply", its label
      left on the words);
    - the light stands in no link, which could name a wrong light, but one where each further light's own line points back at it
      ("1, 8 Set thy finger ..." over "8 See 1.") and whose lights together are their own half-turn twin: the squares are the link's;
    - its half-turn twin is another light, whose squares are as many: a pair of squares
      misread at the one is misread at the other, whose count would not fit either. A light (or such a link) that is its own twin has only its
      count against its squares, so it passes only where the two differ by an odd number, which no such pair can give."""
    import reconstruct_grid as rg
    if len(grids) < 2 or len(lists) < 2 or any(g != grids[0] for g in grids) or not half_turned(rows := grids[0]):
        return None
    lights = {f"{n}-{way}": cells for (n, way), cells in rg.light_cells(rows).items()}
    size, off = {k: len(cells) for k, cells in lights.items()}, {}
    if by_counts(lights, lists, misprinted=off, tails_of=tails_of) or len(off) != 1:
        return None
    (light,), linked = off, set()
    for clues in lists:
        links = {k: [k, *(tails_of(k, clues, size) if tails_of else ())] for k in clues if printed_total(clues[k])}
        if set(clues) - set(lights) or set(lights) - {k for group in links.values() for k in group}:
            return None
        linked.add(next((tuple(group) for group in links.values() if len(group) > 1 and light in group), (light,)))
    printed = lists[0][light][1]
    if any(clues[light][1] != printed for clues in lists) or not FIGURES.fullmatch(printed or ""):
        return None
    (group, *others), cells = linked, [at for k in next(iter(linked)) for at in lights[k]]
    if others or group[0] != light or total(printed) - len(cells) >= min(size.values()):
        return None
    whole = {(len(rows) - 1 - y, len(rows[0]) - 1 - x) for y, x in cells} == set(cells)
    if len(group) > 1 and not (whole and all((said := POINTS_BACK.fullmatch((clues.get(k) or ("",))[0] or "")) and said[1] == light.split("-")[0]
                                             for clues in lists for k in group[1:])):
        return None
    if whole and (total(printed) - len(cells)) % 2 == 0:
        return None
    return light, printed, len(cells)


def steady_shift(pid, preamble):
    """{"across", "down": squares a light has more than its count} of a page whose preamble says that every light of one
    way differs from its count by one same number (source_rows.counts_altered: Listener 2487), or None. A row that leaves
    a choice of lengths holds no bar."""
    import source_rows
    row = source_rows.counts_altered(pid, preamble)
    ways = {way: list(row[way]) for way in ("across", "down")} if row else {}
    return {way: rule[0] for way, rule in ways.items()} if ways and all(
        len(rule) == 1 and isinstance(rule[0], int) for rule in ways.values()) else None


def panel_of(rows, blank):
    """{(row, col)} of the blocks of `rows` that the page's `blank` records as no black squares: an area of open or empty squares that
    is in no light (Listener 397's lettered panel). A picture measures them as they look."""
    if not blank or [len(row) for row in blank] != [len(row) for row in rows]:
        return set()
    return {(y, x) for y, row in enumerate(rows) for x, c in enumerate(row) if c == "#" and blank[y][x] in "os"}


def by_picture(rows, path, lights, lists, panel=frozenset()):
    found = [one["rows"] for one in json.loads(path.read_text(encoding="utf-8"))
             if one.get("lattice") and sound(one.get("rows"))]
    found = [f for f in found if (len(f), len(f[0])) == (len(rows), len(rows[0]))]
    if not found:
        return None, "the picture has no measured grid of its size"
    # what the picture shows in the panel, and on its edge, is no block and no bar of the grid
    want = {(y, x, way): v for (y, x, way), v in sides(rows).items()
            if not {(y, x), {"r": (y, x + 1), "b": (y + 1, x)}.get(way, (y, x))} & panel}
    score, off = max(((sum(v == got[k] for k, v in want.items() if k[2] != "#") / sum(k[2] != "#" for k in want),
                       [k for k, v in want.items() if k[2] != "#" and v != got[k]]) for got in map(sides, found)),
                     key=lambda s: s[0])
    if any(v != got[k] for got in map(sides, found[:1]) for k, v in want.items() if k[2] == "#"):
        return score, "its blocks are not as measured on the picture"
    if score < ALIKE:
        return score, f"only {score:.1%} of its sides are as measured on the picture"
    full = {k for k, cells in lights.items() if all(k in clues and printed_total(clues[k]) == len(cells) for clues in lists)}
    for y, x, way in off:
        other, run = ((y, x + 1), "across") if way == "r" else ((y + 1, x), "down")
        beside = {k for k, cells in lights.items() if k.endswith(run) and {(y, x), other} & set(cells)}
        if not beside or beside - full:
            return score, f"the picture differs at row {y + 1} column {x + 1}, and no printed count settles it"
    return score, None


def picture(path):
    return path.read_bytes()[:4].startswith((b"\x89PNG", b"\xff\xd8\xff"))


def by_readings(rows, paths, look):
    if len(paths) != 2 or paths[0].samefile(paths[1]):
        return "it takes two readings"
    if not picture(look):
        return "the look is no picture"
    read = [rows_in(p) for p in paths]
    if not all(read) or any((len(r), len(r[0])) != (len(rows), len(rows[0])) for r in read):
        return "the readings are not grids of its size"
    if read[0] == read[1]:
        return "the two readings do not differ, and the grid is not theirs"
    one, two = map(sides, read)
    if odd := [k for k, v in sides(rows).items() if v not in (one[k], two[k])]:
        return f"neither reading has row {odd[0][0] + 1} column {odd[0][1] + 1} so"
    return None


def legs(bent):
    """{(first (y, x), way)} of the straight runs the lights `bent` (bent_lights') are made of."""
    out = set()
    for path in bent:
        for way, i in (("across", 0), ("down", 1)):
            for _, run in itertools.groupby(zip(path, path[1:]), key=lambda pair: pair[0][i] == pair[1][i]):
                pairs = list(run)
                if pairs[0][0][i] == pairs[0][1][i]:
                    out.add((min(c for pair in pairs for c in pair), way))
    return out


def bent_lights(line, rows, lights, clued):
    """([[(y, x), ...], ...], None): the squares, in order, of each light the settled `line` says turns a corner, or (None, why).
    Its "bent" lists the squares each starts, turns and ends at, [[1, 0], [0, 0], [0, 3]]: every leg between two of them is
    a whole run between bars of `rows` (`lights`: {light: cells} of those with a name) that no clue of `clued` is for, and no run is two lights' (Listener 1712, whose
    unclued lights run round the diagram: a run of two there is the end of one, past the corner). A light that goes all the way round ends
    on the square before its own first, which its last leg lacks of a whole run (Times 1,762's epitaph on the edge squares)."""
    import reconstruct_grid as rg
    runs = {frozenset(map(tuple, c)): (way, tuple(c[0])) for (_, way), c in rg.light_cells(rows).items()}
    runs.update((frozenset(c), k) for k, c in lights.items())
    paths, used = [], set()
    for points in line.get("bent") or ():
        points = [tuple(p) for p in points]
        path = points[:1]
        for (y, x), (v, u) in zip(points, points[1:]):
            if (y == v) == (x == u):
                return None, f"gate: a bent light of the settled grid has no straight leg from {(y, x)} to {(v, u)}"
            step = (v > y) - (v < y), (u > x) - (u < x)
            leg = [(y + step[0] * i, x + step[1] * i) for i in range(abs(v - y) + abs(u - x) + 1)]
            run = runs.get(frozenset(leg))
            if run is None and len(points) > 4 and (v, u) == points[-1] and (v + step[0], u + step[1]) == points[0]:
                run = runs.get(frozenset([*leg, points[0]]))
            if run is None or run in clued or run in used:
                return None, (f"gate: a bent light's leg from {(y, x)} to {(v, u)} is "
                              f"{'no whole run of the settled grid' if run is None else 'a clued light' if run in clued else 'in two lights'}")
            used.add(run)
            path += leg[1:]
        if len(points) < 3 or len(set(path)) != len(path):
            return None, f"gate: a bent light of the settled grid turns no corner, or crosses itself: {points}"
        paths.append(path)
    return paths, None


#: "13A", "3D", or as Listener 4101 prints them "13a", "3d": a light a clue line names by its number and way.
NAMED_LIGHT = re.compile(r"\b(\d{1,2})([AD])\b", re.I)


def by_printed(line, readers):
    """Why the "printed" of a --grids `line`, this puzzle's solution as a later page prints it, does not prove its rows, or None."""
    printed, rows = line["printed"], line["rows"]
    files = [line["folder"] / str(p) for p in printed.get("files") or ()]
    look = line["folder"] / str(printed.get("look") or "")
    if len(files) != 2 or not all(p.is_file() for p in files) or files[0].samefile(files[1]):
        return "it takes two typings of it"
    if not look.is_file() or not picture(look):
        return "its look is no picture"

    def said(path):
        answer = path.with_suffix(".answer.json")
        got = json.loads(answer.read_text(encoding="utf-8")) if answer.is_file() else {}
        return got if isinstance(got, dict) else {}
    told, others = [said(p) for p in files], [said(p).get("agent") for p in readers]
    agents = [t.get("agent") for t in told]
    if not others or not all(agents + others):
        return "not every reader of it and of the page has an answer that names its agent"
    if agents[0] == agents[1] or set(agents) & set(others):
        return "its readers are not two, apart from each other and from the page's"
    number = re.escape(line["id"].rsplit("-", 1)[1])
    for path, answer in zip(files, told):
        text, typed = str(answer.get("text") or ""), rows_in(path)
        if not re.search(rf"^\W*heading:.*(?<!\d){number}(?!\d)", text.replace(",", ""), re.I | re.M):
            return "a reader of it does not give a heading with the puzzle's number"
        if not typed or "\n".join(typed) not in "\n".join(row.strip() for row in text.splitlines()):
            return "a typing of it is not what its reader answered"
        if (len(typed), len(typed[0])) != (len(rows), len(rows[0])):
            return "it is a grid of another size"
        ours, theirs = sides(rows), sides(typed)
        if odd := [k for k in ours if ours[k] != theirs[k]]:
            return f"it differs at row {odd[0][0] + 1} column {odd[0][1] + 1}"
    return None


def unnumbered_clues(line, readers, preamble, loose):
    """Why the grid `line` of a page whose every clue is one of the `loose` lines is not settled, or None: two readers of
    different models each typed its rows, and what the page says of its lights is so of them. The rest of the line's
    evidence, its two `files`, is `checked`'s to try."""
    import reconstruct_grid as rg
    if line["method"] != "readings":
        return "held: the settled grid has no typed clues to be tried by"
    models = {json.loads(said.read_text(encoding="utf-8")).get("model") for p in readers
              if p.is_file() and rows_in(p) == line["rows"] and (said := p.with_suffix(".answer.json")).is_file()}
    if len(models - {None}) < 2:
        return "held: the settled grid has no typed clues to be tried by, and no two readers of different models typed it"
    if line.get("numbers") or line.get("unnumbered"):
        return "held: the settled grid has no typed clues to be tried by, and numbers of its own"
    lights = [(n, way, len(cells)) for (n, way), cells in rg.light_cells(line["rows"]).items()]
    named = {(int(n), {"A": "across", "D": "down"}[way.upper()])
             for item in loose for n, way in NAMED_LIGHT.findall((item.get("clue") or {}).get("text") or "")}
    drawn = {(n, way) for n, way, _ in lights}
    if line.get("printed"):
        if why := by_printed(line, readers):
            return f"held: the settled grid is not proved by the printed solution: {why}"
        if named and named <= drawn:
            return None
    if named != drawn and (why := unclued_counts.untallied(preamble, loose, lights)):
        # which lights the clues and the grid do not share, for who looks at the page again
        apart = ", ".join(f"{n}{way[0]}" for n, way in sorted(named ^ drawn))
        return (f"held: the settled grid has no typed clues to be tried by: {why}"
                + (f"; the clues name {len(named & drawn)} of its {len(drawn)} lights, and these are in one alone: {apart}" if named else ""))
    return None


def checked(line, lists, readers=(), preamble="", tails_of=None, unsaid=None, blank=None, story=False, loose=None, run=None, over=()):
    """({"rows", "numbers", "unnumbered", "lone": set of numbers, "bent": bent_lights', "beyond": past_last's, "second": second_lines', "off": {light: the count its squares want}, "row": its line of RECORD}, None) of a --grids `line` (settled_lines) whose evidence holds, or
    (None, why). `lists`: each reader's {light: (text, count)}; `readers`: the readers' own .grid files, which are no
    evidence for a grid said to be settled by something else; `preamble`: the page's, for what it says of its counts;
    `tails_of`, `unsaid`: by_counts'; `blank`: the areas the page leaves in no light, as its two rows of listener_shape_eye.tsv have them; `story`: every
    reader typed the clues as one running text, whose cites story_clues.read holds to the grid's lights, or as that text and a list of words
    down the columns, which the grid's lights and squares fit (column_words.tried); `loose`: the page's
    clue lines with no number (`offGrid` items), which may be all it has (unnumbered_clues); `run(rows, numbers)`: ({light: its
    cells}, why) of a page whose words say its lights run from their numbers by the way and count typed, whatever bars they cross
    (bar_paths.RUN_AS_INDICATED). Its counts lay the lights, so they prove no bar: the two readings must."""
    import source_rows
    import story_clues
    pid, method, rows = line["id"], line.get("method"), line.get("rows")
    if method not in METHODS:
        return None, f"held: the settled grid names no method of {', '.join(METHODS)}: one look with nothing beside it settles nothing"
    if not (str(line.get("by") or "").strip() and line.get("evidence")):
        return None, "held: the settled grid does not say who settled it and what they saw"
    if not sound(rows):
        return None, "held: the settled grid is not the rows of a .grid file"
    numbers = {}
    for n, y, x in line.get("numbers") or ():
        if not (0 <= y < len(rows) and 0 <= x < len(rows[0])):
            return None, f"held: the settled grid has {n!r} in row {y + 1}, column {x + 1}, outside its {len(rows)} rows of {len(rows[0])}"
        numbers[y, x] = " ".join(sorted((numbers[y, x], n), key=down_last)) if isinstance(numbers.get((y, x)), str) else n
    letters = lettered.by_letter(lettered.print_labels(rows, numbers))
    # two letters of one square are two lines of `numbers`, or "A a": run together, "Aa", they are no name, and no light would have them
    if letters and (odd := [(n, at) for at, n in numbers.items() if isinstance(n, str) and not n.isdigit() and not lettered.names(n)]):
        (n, (y, x)), *_ = odd
        return None, f"held: the settled grid has {n!r} in row {y + 1}, column {x + 1}, which is neither a number nor the letters of a light"
    lists = [clues for clues in lists if clues]
    if not lists and loose and not (letters or story):
        if why := unnumbered_clues(line, readers, preamble, loose):
            return None, why
    elif not lists and (not (letters or story) or method == "counts"):     # a lettered page may print its preamble alone (Listener 1321)
        return None, "held: the settled grid has no typed clues to be tried by"
    unnumbered = {(y, x, way) for y, x, way in line.get("unnumbered") or ()}
    if run and (method != "readings" or letters or len(lists) < 2):
        return None, "held: lights that run as their counts say, bars or no bars, take two readings of the grid and two typed lists"
    lights, why = run(rows, numbers) if run else (None, None)
    if why:
        return None, f"gate: the settled grid's lights by the typed ways and counts: {why}"
    lights = lights or (named_by_letter if letters else lights_named)(rows, numbers, unnumbered, {k for clues in lists for k in clues})
    lone = {at for at, n in numbers.items() if n in (line.get("lone") or ())}
    if len(lone) != len(line.get("lone") or ()) or any(k.split("-")[0] in map(str, line["lone"]) for k in {k for c in lists for k in c} if lone):
        return None, "gate: a number the settled grid calls lone is not in it, or has a clue"
    starts = {c[0] for k, c in (lights or {}).items() if not k.startswith("r")}
    # a number printed only to end a slanting light the page lists starts none
    slanted = {str(n) for pair in story_clues.headed_slants(preamble) for n in pair}
    lone |= {at for at, n in numbers.items() if str(n) in slanted and at not in starts}
    if lights is None or numbers and not letters and set(numbers) - lone != starts:
        return None, "gate: the settled grid's printed numbers do not stand in the first squares of its lights"
    lights, beyond, why = (lights, {}, None) if run else past_last(lights, numbers, lists)
    if why:
        return None, why
    if lost := sorted({k for clues in lists for k in clues} - set(lights)):
        return None, f"gate: typed clues on no light of the settled grid: {lost[:6]}"
    bent, why = ({}, None) if run else bent_lights(line, rows, lights, {k for clues in lists for k in clues})
    if why:
        return None, why
    two = [line["folder"] / str(p) for p in line.get("files") or ()]
    alike = len(two) == 2 and all(p.is_file() and rows_in(p) == rows for p in two) and not two[0].samefile(two[1])
    names = {"picture": ["file"], "solution": ["file", "look"], "readings": ["files"] if alike else ["files", "look"]}.get(method, [])
    told = [line.get(n) or [] for n in names]
    given = [[line["folder"] / str(p) for p in (v if isinstance(v, list) else [v])] for v in told]
    files = [p for some in given for p in some]
    if not all(given) or not all(p.is_file() for p in files):
        return None, f"held: the settled grid's evidence is not there: {' and '.join(names)}"
    if method != "readings" and any(p.samefile(r) for p in files for r in readers if r.exists()):
        return None, "held: the settled grid's evidence is a reader's own typing"
    score, why, off, second = 1.0, None, {}, None
    if (alike or method == "counts") and not run:
        shift = steady_shift(pid, preamble)
        if alike and letters:     # lettered_pages.lettered_puzzle asks why a light has no clue
            unsaid = lambda *_: []
        if alike and shift is None and (source_rows.counts_waived({"preamble": preamble}) or source_rows.counts_altered(pid, preamble)):
            lists = [{k: (NOTED.sub("", text or ""), None) for k, (text, _) in clues.items()} for clues in lists]  # the filer's to judge
        if paired_pages.SAYS.search(preamble or ""):    # each clue is two, for two lights
            lists = [paired_pages.unfolded(clues, lights) for clues in lists]
        second = second_lines(lights, lists, preamble, len(rows[0])) if alike else None
        whole = {k: [*at, *(second or {}).get(k, ())] for k, at in lights.items()
                 if not any(at == tail for tail in (second or {}).values())}
        if ANSWER_ENTRY.search(preamble or ""):
            lists, why = entry_counts(lists, lights)
        why = why or by_counts(whole, lists, shift, off if alike else None, tails_of, unsaid, over)
    if why or method == "counts" or alike and method == "readings":
        pass
    elif method == "picture":
        score, why = by_picture(rows, files[0], lights, lists, panel_of(rows, blank))
    elif method == "solution":
        why = "the look is no picture" if not picture(files[-1]) else \
            None if rows_in(files[0]) == rows else "it is not the printed solution's"
    else:
        why = by_readings(rows, given[0], files[-1])
    if why:
        return None, f"gate: the settled grid ({method}): {why}"
    if (printed := line.get("printed")) and not lists:      # by_printed has held them
        files = files + [line["folder"] / str(p) for p in (*printed["files"], printed["look"])]
    proof = ", ".join(f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()[:16]}" for p in files)
    words = "; ".join(map(str, line["evidence"] if isinstance(line["evidence"], list) else [line["evidence"]]))
    row = [pid, method, f"{score:.4f}", str(line["by"]), proof or "the typed clue lists", words]
    return {"rows": rows, "numbers": numbers, "unnumbered": unnumbered, "lone": {numbers[at] for at in lone}, "bent": bent, "beyond": beyond, "off": off, "second": second, "row": [" ".join(cell.split()) for cell in row]}, None


def settled_lines(paths):
    """{puzzle id: its line, with the "folder" its files are beside} of --grids files; a later line stands over an earlier.
    One marked not settled is none. A line barred_settle.py wrote names its method as settled_by "logic": the counts, and
    its numbers as `numbers_at`, {number: [row, col]}: `numbers`, where they are not the usual ones."""
    import reconstruct_grid as rg
    out = {}
    for path in paths:
        for text in path.read_text(encoding="utf-8").splitlines():
            line = json.loads(text) if text.strip() else {}
            if not line.get("rows") or line.get("settled") is False:
                continue
            if line.get("settled_by") == "logic" and not line.get("method"):
                line = {**line, "method": "counts", "by": "barred_settle.py"}
            if (at := line.get("numbers_at")) and "numbers" not in line and sound(line["rows"]):
                usual = {(n, *cells[0]) for (n, _), cells in rg.light_cells(line["rows"]).items()}
                if (told := {(int(n), *square) for n, square in at.items()}) != usual:
                    line = {**line, "numbers": sorted(map(list, told))}
            out[line["id"]] = {**line, "folder": path.parent}
    return out


def own_names(line, rows, numbers, readers, numbers_of):
    """(what `checked` gives, None) for a --grids line of a page whose clues name its squares otherwise than the diagram's numbers and
    letters do (an `own-names` row of listener_open_eye.tsv: "AH" from A to H, Listener 1293), or (None, why). What is printed in
    a square starts no light, so no clue or count tries it, and what holds it is `files`: two .grid files that are the rows and,
    beside each, a .numbers file that prints the line's names in the line's squares. `rows` and `numbers`: what every reader's
    files have; `numbers_of(path)`: a .numbers file's {square: name}; `readers`: those readers' .grid files."""
    got, why = parted(line, rows, readers, "a grid whose clues have names of their own")
    if why:
        return None, why
    told = {(y, x): str(n) for n, y, x in line.get("numbers") or ()}
    if not told or len(told) != len(line["numbers"]):
        return None, "held: the settled grid does not say what its squares print, one name a square"
    beside = [numbers_of((line["folder"] / str(p)).with_suffix(".numbers")) for p in line["files"]]
    if any({at: str(n) for at, n in (names or {}).items()} != told for names in (*beside, numbers)):
        return None, "held: the settled grid's printed names are not those of its two readings and of the readers' files"
    return {**got, "numbers": dict(numbers)}, None


def parted(line, rows, readers, what="a grid in parts"):
    """(what `checked` gives, None) for a --grids line of a grid in parts (parted_pages.py), or (None, why). Its diagrams number
    no rectangle, so the clue counts are tried part by part where the puzzle is built (parted_pages.lay), and what holds the
    bars here is `files`: two .grid files, each the rows every reader's .grid has (`rows`). `readers`: those readers' .grid files; `what`: what the page is, for the reason."""
    pid = line["id"]
    if line.get("method") != "readings":
        return None, f"held: {what} is settled by two .grid files alone (\"method\": \"readings\")"
    if not (str(line.get("by") or "").strip() and line.get("evidence")):
        return None, "held: the settled grid does not say who settled it and what they saw"
    if not sound(line.get("rows")) or line["rows"] != rows:
        return None, "held: the settled grid is not the rows the readers' .grid files have"
    two = [line["folder"] / str(p) for p in line.get("files") or ()]
    if len(two) != 2 or not all(p.is_file() and rows_in(p) == rows for p in two) or two[0].samefile(two[1]):
        return None, f"held: {what} wants two .grid files, both the rows"
    if any(p.samefile(r) for p in two for r in readers if r.exists()):
        return None, "held: the settled grid's evidence is a reader's own typing"
    proof = ", ".join(f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()[:16]}" for p in two)
    words = "; ".join(map(str, line["evidence"] if isinstance(line["evidence"], list) else [line["evidence"]]))
    row = [pid, "readings", "1.0000", str(line["by"]), proof, words]
    return {"rows": rows, "numbers": {}, "unnumbered": set(), "lone": set(), "bent": {}, "beyond": {}, "off": {},
            "row": [" ".join(cell.split()) for cell in row]}, None


def witnesses(got):
    """{name: rows} of a checked grid as the filer counts typings: the grid, and the evidence that bears it out."""
    return {f"settled by {got['row'][1]}": got["rows"], f"its evidence, {got['row'][1]}": got["rows"]}


def record(got, table=None):
    with (table or RECORD).open("a", encoding="utf-8") as f:
        f.write("\t".join(got["row"]) + "\n")


def one_typing(folders, stem, settled=False):
    """Why the `folders` ({reader: folder}) of page `stem` hold one typing and not two, or None. `settled`: its grid and
    numbers come from a --grids line, so only the clues must be two.

    Two honest readers often agree to the byte: a grid that files at all is typed alike by both, and about one clue list in
    seven is too, and one converter writes every reader's files within the same instant. So neither equal grids, equal
    clues nor close write times say anything. What does:
    - the two names are one file on disk (a symlink or hard link): never two typings;
    - each reader's own whole answer is there (<id>.answer.json, as the model gave it, with its model, time and cost): the
      same answer twice is one typing, two answers are two;
    - with no answers, .grid and .numbers are BOTH the same bytes. The export that carries readers' blind grids over writes
      no .numbers, so such a pair was put together by hand or script from something else, and is asked where it came from.
    """
    for (a, one), (b, two) in combinations(sorted(folders.items()), 2):
        def pair(ext, one=one, two=two):
            files = one / f"{stem}.{ext}", two / f"{stem}.{ext}"
            return files if all(f.exists() for f in files) else None
        kinds = ("txt",) if settled else ("txt", "grid", "numbers")
        if linked := [ext for ext in kinds if (p := pair(ext)) and p[0].samefile(p[1])]:
            return f"held: {a} and {b} are one file, not two typings (.{', .'.join(linked)}): {HOW}"
        if answers := pair("answer.json"):
            told = [json.loads(p.read_text(encoding="utf-8")) for p in answers]
            if told[0] == told[1] or not all(isinstance(t, dict) and t.get("model") and t.get("text") for t in told):
                return f"held: {a} and {b} do not each have an answer of their own: {HOW}"
            continue
        if not settled and all((p := pair(ext)) and p[0].read_bytes() == p[1].read_bytes() for ext in ("grid", "numbers")):
            return f"held: {a} and {b} have the same grid and numbers files, and nothing shows two people typed them: {HOW}"
    return None
