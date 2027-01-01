"""An `openGrid` page whose diagram prints no number but all of its bars (`"barred": true`): every run of two squares or more
between them is a light, and only which clue goes where is left to the solver. With `wraps` a row or a column runs on over the
edge unless a bar stands there, `r` in the last column of `bars` or `b` in the last row.

Where the clues are a list, its counts must be the runs' lengths (list_faults). Where they are one running text that cites its lights
by number (Listener 1334), the numbers go in reading order from a corner the solver has to find, on over the edges: the counts must
fit from one corner and no other (story_faults), and no file says which, as the public file is what a reader's browser gets.
Where the diagram prints the numbers (`marked`, Listener 1790), the cites are held to those (marked_faults).

A `joined` page (Listener 832) prints neither: the solver adds every bar, and a clue's label names the lights its answer is cut
into, in order (joined_faults). A `spans` one (Sunday Times Mephisto 1896) prints neither either: a label names the light or
lights its answer is entered in, one count covers them all, and one of them may be a single square (spans_faults)."""
import json
import re
from collections import Counter

import enumeration
import light_cites
from groups import cells, off_grid

#: "68A (=57)": this light has the answer of that one.
SAME = re.compile(r"(?<![\d,.])(\d{1,2})\s?([AD])?\s?\(=\s?(\d{1,2})\s?([AD])?\)")
#: A page's key to an R after a number that only says the light reads backwards, across or down: "R. = reversed", "19R (3)", "2DR (3)".
REVERSED = re.compile(r"(?<![\w.])R\.?\s*=\s*reversed\b", re.I)
AFTER_R = re.compile(r"(?<![\d,.])(\d{1,2}[AD]?)R(?![A-Za-z])")
#: A light's answer said twice over, each time with its count, "35-35 (3-3)"; and one of hyphened words, "13 (2-2)".
TWICE = re.compile(r"(?<![\d,.])(\d{1,2}[AD]?)-\1 \((\d+)-\2\)")
HYPHENED = re.compile(r"\((\d+(?:-\d+)+)\)")
#: The preamble's own word that the story leaves some lights out.
NOT_CLUED = re.compile(r"\b[Tt]he lights not clued in the \w+")
WAY = {"A": "across", "D": "down", "": None, None: None}
#: The label of a line of a `joined` page: the numbers of its lights, each with its way, "33-38A-24A" or "37U-33A-34A". The first may
#: leave its way to the list it is in; B is an across light read backwards, U a down one.
CHAIN = re.compile(r"\d{1,2}[ABDU]?(?:-\d{1,2}[ABDU])*")
#: What the preamble of such a page says of B and U.
BACKWARDS = re.compile(r"\bB\s*=\s*Across reversed\b.*\bU\s*=\s*Down reversed\b", re.I | re.S)
#: ... and of the lights of two letters, which stand for the bars: with every one clued, the bars leave no light that no clue names.
ALL_CLUED = re.compile(r"\ball two-letter lights are clued\b", re.I)

#: The way of the lines of a page as Mephisto 1896 (spans_faults).
SPANS = "spans"
#: The ways whose bars a solved fill gives, filed as `openGrid.solvedBars` (apply_solution).
SOLVER_BARS = ("joined", SPANS)
#: The preamble's words that leave every bar to the solver, without which no page is `spans`.
BARS_TO_INSERT = re.compile(r"\bbars\b[^.]*\bare to be inserted by solvers\b", re.I)
#: One light of a `spans` line's label: "3", "47 down".
PIECE = re.compile(r"(\d{1,2})(?: (across|down))?")


#: The label of a line of a `centred` page whose answer is cut in half between two of the diagram's lights: "1A/40D" (Listener 3177).
HALVES = re.compile(r"(\d+)([AD])/(\d+)([AD])")


def halves(label):
    """[(number, "across" or "down")] of the two lights that hold the halves of a line's answer, either first; None where its label is
    no such one."""
    m = HALVES.fullmatch(label or "")
    return m and [(m[1], WAY[m[2]]), (m[3], WAY[m[4]])]


def halved(puzzle):
    """{(printed number, "across" or "down"): its squares} of the lights between the page's bars that start at a number."""
    names = puzzle["squareLabels"]
    return {(name, way): run for way, found in runs(puzzle)[0].items() for run in found if (name := names[run[0][1]][run[0][0]])}


def halves_faults(puzzle):
    """What is wrong with the lines of a `centred` page that name two lights: one that the diagram has not, two of unlike length, a light
    in two lines, or a light of the diagram in none."""
    named = [(item["label"], found) for _, item in off_grid(puzzle) if (found := halves(item.get("label")))]
    if not named:
        return []
    lights, uses = halved(puzzle), Counter(one for _, found in named for one in found)
    out = [f"openGrid centred: {label} does not name two lights of one length" for label, found in named
           if not set(found) <= set(lights) or len({len(lights[one]) for one in found}) != 1]
    if odd := sorted(f"{n} {way}" for n, way in set(uses) | set(lights) if uses[n, way] != 1):
        out.append(f"openGrid centred: lights that are not half of one answer each: {', '.join(odd[:5])}")
    return out


def framed(lines):
    """The rows of a typed grid whose first line and first column are its top and left edges, "b" or "r" where a bar stands
    there: the inner rows, once both ends of each row and column agree. ValueError where they do not."""
    if len({len(line) for line in lines}) != 1 or len(lines) < 3 or len(lines[0]) < 3 or set("".join(lines)) - set("rb+.#"):
        raise ValueError("a grid that wraps is typed with a line above it and a column before it for its top and left edges")
    top, rows, left = lines[0][1:], [line[1:] for line in lines[1:]], [line[0] for line in lines[1:]]
    if lines[0][0] != "." or set(top) - set("b.") or set(left) - set("r."):
        raise ValueError("the edges of a grid that wraps are typed b or . along the top and r or . down the left")
    odd = [f"row {y}" for y, row in enumerate(rows, 1) if (left[y - 1] == "r") != (row[-1] in "r+")]
    odd += [f"column {x}" for x, (a, b) in enumerate(zip(top, rows[-1], strict=True), 1) if (a == "b") != (b in "b+")]
    if odd:
        raise ValueError(f"a bar at one end and none at the other, so the edges do not join: {', '.join(odd[:5])}")
    return rows


def runs(puzzle):
    """({"across", "down": [the squares of each run of two or more]}, the rows and columns that go all the way round)."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    white, bars = {sq for e in puzzle["entries"] for sq in cells(e)}, puzzle.get("bars") or ["." * cols] * rows
    wraps, out, rings = puzzle["openGrid"].get("wraps") is True, {}, []
    lines = {"across": [[(x, y) for x in range(cols)] for y in range(rows)], "down": [[(x, y) for y in range(rows)] for x in range(cols)]}
    for way, wall in (("across", "r+"), ("down", "b+")):
        found = out[way] = []
        for k, line in enumerate(lines[way]):
            # whether the light stops after each square
            stops = [sq not in white or line[(i + 1) % len(line)] not in white or bars[sq[1]][sq[0]] in wall or i + 1 == len(line) and not wraps
                     for i, sq in enumerate(line)]
            if not any(stops):
                rings.append(f"{'row' if way == 'across' else 'column'} {k + 1}")
                continue
            first, run = stops.index(True) + 1, []
            for i in range(first, first + len(line)):
                run.append(line[i % len(line)])
                if stops[i % len(line)]:
                    found += [run] if len(run) > 1 else []
                    run = []
    return out, rings


def numbered(puzzle, lights, first):
    """{number: {way: the light's squares}} where the numbers go in reading order over the grid whose top left corner is the square
    `first`: along its row and over the edge to the square before it, then the row beneath, the top row coming after the last."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    begins = {}
    for way, found in lights.items():
        for run in found:
            begins.setdefault(run[0], {})[way] = run
    order = sorted(begins, key=lambda sq: ((sq[1] - first[1]) % rows, (sq[0] - first[0]) % cols))
    return dict(enumerate((begins[sq] for sq in order), 1))


def told(text):
    """([([(number, way)], count or None)], [((number, way), (number, way))]): the lights `text` cites with a count or by their
    way, and the pairs it gives one answer ("68A (=57)")."""
    same = [((int(a), WAY[b]), (int(c), WAY[d])) for a, b, c, d in SAME.findall(text)]
    cited = [([(n, way) for n, way, _ in chain], count) for chain, count, aslant, _ in light_cites.cites(SAME.sub(" ", text))
             if not aslant and (count or any(way for _, way, _ in chain))]
    return cited, same


def misfits(lights, cited, same):
    """How many of the cites are no light, or not one alone, or of another length; and the squares of each light cited."""
    named, bad = {}, 0

    def light(n, way):
        have = [w for w in lights.get(n, ()) if way in (None, w)]
        if len(have) == 1:
            named[n, have[0]] = lights[n][have[0]]
            return lights[n][have[0]]
        return None
    for chain, count in cited:
        found = [light(*one) for one in chain]
        bad += None in found or count is not None and count != sum(map(len, found))
    for pair in same:
        a, b = (light(*one) for one in pair)
        bad += not a or not b or len(a) != len(b)
    return bad, named


def marked_faults(puzzle, lights):
    """What is wrong with the lights a running text cites by the numbers that the diagram prints (`marked`): a number printed twice, or
    where no light starts, or that no cite names, or a cite that is no light of its length. A light of three squares or more that no
    cite names is one the preamble says is not clued (NOT_CLUED)."""
    text, words = " ".join(item["clue"]["text"] for item in puzzle["offGrid"]), puzzle.get("preamble") or ""
    text = HYPHENED.sub(lambda m: f"({sum(map(int, m[1].split('-')))})", TWICE.sub(r"\1 (\2)", text))
    cited, same = told(AFTER_R.sub(r"\1", text) if REVERSED.search(words) else text)
    begins, at = {}, {}
    for way, found in lights.items():
        for run in found:
            begins.setdefault(run[0], {})[way] = run
    for mark in puzzle["marked"]:
        sq, n = (mark["x"], mark["y"]), str(mark["text"])
        if not n.isdigit() or int(n) in at or sq not in begins:
            return [f"openGrid: {n!r} is printed in {sq}, and is not the one number of a square where a light starts"]
        at[int(n)] = begins[sq]
    bad, named = misfits(at, cited, same)
    if bad:
        return [f"openGrid: {bad} of the {len(cited) + len(same)} lights the text cites do not fit the bars at the printed numbers"]
    if idle := sorted(set(at) - {n for n, _ in named}):
        return [f"openGrid: the text cites no light at {', '.join(map(str, idle[:5]))}"]
    of = {tuple(run) for run in named.values()}
    left = [run for found in lights.values() for run in found if len(run) > 2 and tuple(run) not in of]
    if left and not NOT_CLUED.search(words):
        return [f"openGrid: the text cites no light of {len(left)} runs of three squares or more, and the preamble does not say so"]
    return []


def story_faults(puzzle, lights, letters):
    """What is wrong with the lights a running text cites: they fit the grid from no corner, or number it several ways, or leave out a light of
    three squares or more; or a solved grid has two answers where the text says one."""
    cited, same = told(" ".join(item["clue"]["text"] for item in puzzle["offGrid"]))
    if not cited:
        return ["openGrid: the running text cites no light by its number and length"]
    if puzzle.get("marked"):
        return marked_faults(puzzle, lights)
    size = puzzle["dimensions"]
    corners = [(x, y) for y in range(size["rows"]) for x in range(size["cols"])]
    ways = {json.dumps(sorted(at.items())): (at, first) for first in corners for at in [numbered(puzzle, lights, first)]}   # corners that number it alike are one
    tried = [(misfits(at, cited, same), first) for at, first in ways.values()]
    fits = [(named, first) for (bad, named), first in tried if not bad]
    if len(fits) != 1:
        least = min((bad for (bad, _), _ in tried), default=len(cited))
        return [f"openGrid: the lights the text cites fit the bars numbered from {len(fits)} corners, where one has to be the first" if fits
                else f"openGrid: the lights the text cites fit the bars from no first corner: at best {least} of {len(cited) + len(same)} do not"]
    named, first = fits[0]
    of = {tuple(run) for run in named.values()}
    if left := [run for found in lights.values() for run in found if len(run) > 2 and tuple(run) not in of]:
        return [f"openGrid: the text cites no light of {len(left)} runs of three squares or more: {', '.join(f'{r[0]}-{r[-1]}' for r in left[:4])}"]
    if letters:
        at = numbered(puzzle, lights, first)
        read = [["".join(letters.get(sq) or "" for sq in next(run for w, run in at[n].items() if way in (None, w))) for n, way in pair] for pair in same]
        return [f"openGrid: the text gives {a} and {b} as one answer" for a, b in read if a != b]
    return []


def length_of(clue):
    """The letters a clue counts, its words' counts added or the total of a count that says how many words, "(9, two words)"; 0 for none."""
    return sum(enumeration.counts(clue.get("enumeration") or "")) or (enumeration.worded(clue.get("text")) or (0,))[0]


def list_faults(puzzle, lights, letters, listed):
    """What is wrong with a list of clues, `listed` [(line, "across", "down" or None)], for the runs between the bars: of each length, one
    line for each run, but for the runs of two squares that `spareTwos` says are not all clued: the preamble's words, or true where the page
    does not speak of them and its bars and counts alone show it."""
    spare, out, over = puzzle["openGrid"].get("spareTwos"), [], 0
    squash = lambda text: " ".join(str(text or "").split())
    if spare and spare is not True and squash(spare) not in squash(puzzle.get("preamble")):
        out.append("openGrid: the preamble has not the words of `spareTwos`")
    either = all(way is None for _, way in listed)
    for ways in (("across", "down"),) if either else (("across",), ("down",)):
        name = ways[0] if len(ways) == 1 else "either way"
        lines = [item for item, way in listed if either or way == ways[0]]
        counts = [length_of(item.get("clue") or {}) for item in lines]
        if not all(counts):
            return [*out, f"openGrid: the bars mark every light, and {counts.count(0)} clues ({name}) have no count to hold to them"]
        have, want = Counter(len(run) for way in ways for run in lights[way]), Counter(counts)
        for n in sorted({*have, *want}):
            if have[n] == want[n]:
                continue
            if n == 2 and have[n] > want[n] and spare:
                over += have[n] - want[n]
            else:
                out.append(f"openGrid: {have[n]} runs of {n} squares ({name}) between the bars, and {want[n]} clues of {n}")
        if letters and all(item.get("solution") for item in lines):
            words = Counter("".join(letters.get(sq) or "" for sq in run) for way in ways for run in lights[way])
            if lost := sorted((Counter(item["solution"] for item in lines) - words).elements()):
                out.append(f"openGrid: no run between the bars ({name}) holds {', '.join(lost[:5])}")
    if spare and not out and not over:
        out.append("openGrid: `spareTwos`, and there are as many clues of two letters as runs of two squares")
    return out


def faults(puzzle, letters, listed):
    """What is wrong with a page of `barred`. `letters`, {square: its letters}, of a filled grid, else None; `listed` the lines, each
    with its list's way."""
    lights, rings = runs(puzzle)
    if rings:
        return [f"openGrid: no bar anywhere along {', '.join(rings[:5])}, which so has no first square"]
    if puzzle.get("runningClues") is True and all(item.get("noAnswer") for item, _ in listed):
        return ["openGrid: `spareTwos` is of a list of clues"] if "spareTwos" in puzzle["openGrid"] else story_faults(puzzle, lights, letters)
    return list_faults(puzzle, lights, letters, listed)


def chain(label, way):
    """[(number, "across" or "down", whether it is read backwards)] of the lights a `joined` line's label names, `way` its list's;
    None where it is no such label."""
    if not way or not CHAIN.fullmatch(label or ""):
        return None
    named = {"A": ("across", False), "B": ("across", True), "D": ("down", False), "U": ("down", True), "": (way, False)}
    return [(int(n), *named[letter]) for n, letter in re.findall(r"(\d+)([ABDU]?)", label)]


def joined_faults(puzzle, listed):
    """What is wrong with a `joined` page: a label that names no lights, a count that has not one part for each of them, or a light given
    two lengths; and in a solved one, `solvedBars`, the bars the solver adds, whose lights, numbered as usual, do not have the printed
    numbers (`marked`), leave one that no label names, or do not hold the parts of the answers as the labels read them."""
    if set(puzzle["openGrid"]) - {"way", "solvedBars"} or "bars" in puzzle or puzzle.get("barsToAdd") is not True:
        return ["openGrid joined: every bar is the solver's to add (`barsToAdd`), and it takes `solvedBars` alone"]
    if any(name for row in puzzle["squareLabels"] for name in row):
        return ["openGrid joined: the few numbers the diagram prints are `marked`, so no squareLabels"]
    words = puzzle.get("preamble") or ""
    if not BACKWARDS.search(words) or not ALL_CLUED.search(words):
        return ["openGrid joined: the preamble does not say that B and U are across and down reversed, and that all two-letter lights are clued"]
    out, sizes, chains = [], {}, []
    for item, way in listed:
        found, counts = chain(item.get("label"), way), enumeration.counts((item.get("clue") or {}).get("enumeration") or "")
        if not found or len(found) != len(counts):
            out.append(f"openGrid joined: {item.get('label')!r} ({way or 'no list'}) does not name a light for each part of its count")
            continue
        chains.append((item, found, counts))
        for (n, at, _), count in zip(found, counts):
            if sizes.setdefault((n, at), count) != count:
                out.append(f"openGrid joined: {n} {at} has {sizes[n, at]} letters in one clue and {count} in another")
    if out or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    size, bars = puzzle["dimensions"], puzzle["openGrid"].get("solvedBars")
    if not bars or len(bars) != size["rows"] or any(len(row) != size["cols"] for row in bars):
        return ["openGrid joined: a solved page has the solver's bars, a string for each row (`solvedBars`)"]
    lights = numbered(puzzle, runs({**puzzle, "bars": bars})[0], (0, 0))
    at = {run[0]: n for n, ways in lights.items() for run in ways.values()}
    if wrong := [one["text"] for one in puzzle.get("marked") or () if one.get("text", "").isdigit() and at.get((one["x"], one["y"])) != int(one["text"])]:
        out.append(f"openGrid joined: by the solver's bars the squares of the printed numbers {', '.join(wrong[:5])} have others")
    if bare := [f"{n} {way}" for n, ways in lights.items() for way in ways if (n, way) not in sizes]:
        out.append(f"openGrid joined: lights between the solver's bars that no clue names: {', '.join(bare[:5])}")
    letters = {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), e["solution"], strict=True)}
    held = dict(off_grid(puzzle))
    for item, found, counts in chains:
        # a line that "See N" lines carry on has its answer from them all, and its label names all of the lights
        answers = [held.get(cid, {}).get("solution") for cid in item["group"]] if "group" in item else [item.get("solution")]
        if not all(answers):
            continue
        parts = ["".join(letters.get(sq) or "" for sq in lights.get(n, {}).get(way, ()))[::-1 if back else 1] for n, way, back in found]
        if [len(part) for part in parts] != counts or "".join(parts) != "".join(answers):
            out.append(f"openGrid joined: {item['label']} is {''.join(answers)}, and its lights hold {'/'.join(part or '-' for part in parts)}")
    return out


def span_lights(label, way):
    """[(number, "across" or "down")] of the lights that a `spans` line's answer is entered in, in the order its label names
    them ("1 and 3", "24 and 47 down"), each of the list the line is in (`way`) unless it says otherwise; None where the label
    is no such one."""
    found = [PIECE.fullmatch(part) for part in re.split(r", | and ", label or "")]
    if not all(found) or not all(m[2] or way for m in found):
        return None
    return [(int(m[1]), m[2] or way) for m in found]


def span_numbered(puzzle, bars, named, fits):
    """{(number, way): squares} of the lights between `bars`, or None where no numbering of them has exactly the lights of
    `named` ({(number, way): whether its label names more than one light}) and passes `fits` ({number: a test of the lights
    numbered so far, made once that number is given}). The numbers go in reading order: a square takes the next where a run
    of two squares or more starts there, and may take it where it stands alone in a direction that a label of more than one
    light names, as the bars alone do not say which single squares are lights. Every square is in one of the lights."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    squares = [(x, y) for y in range(rows) for x in range(cols)]
    starts, alone = {}, {sq: {"across", "down"} for sq in squares}
    for way, found in runs({**puzzle, "bars": bars})[0].items():
        for run in found:
            starts.setdefault(run[0], {})[way] = run
            for sq in run:
                alone[sq].discard(way)
    top = max(n for n, _ in named)

    def walk(i, n, lights):
        if i == len(squares):
            return lights if n > top and {sq for run in lights.values() for sq in run} == set(squares) else None
        sq, begins = squares[i], starts.get(squares[i], {})
        here = {way for way in ("across", "down") if (n, way) in named}
        single = here - set(begins)
        if here and set(begins) <= here and single <= {way for way in alone[sq] if named.get((n, way))}:
            held = {**lights, **{(n, way): begins.get(way, [sq]) for way in here}}
            if n not in fits or fits[n](held):
                if found := walk(i + 1, n + 1, held):
                    return found
        return None if begins else walk(i + 1, n, lights)

    return walk(0, 1, {})


def spans_faults(puzzle, listed):
    """What is wrong with a `spans` page: a label that names no light, or a light another line has; a line that has not one
    count for all its lights, nor records that the page prints none (`noCount`); and in a solved one, `solvedBars`, the bars
    the solver adds, that leave a light no label names, lack one a label names, or whose lights do not hold a line's count
    and answer in the label's order. A single square is a light only where a label of more than one light names it."""
    if set(puzzle["openGrid"]) - {"way", "solvedBars"} or "bars" in puzzle or puzzle.get("barsToAdd") is not True:
        return ["openGrid spans: every bar is the solver's to add (`barsToAdd`), and it takes `solvedBars` alone"]
    if any(name for row in puzzle["squareLabels"] for name in row) or any(one.get("text", "").isdigit() for one in puzzle.get("marked") or ()):
        return ["openGrid spans: the diagram prints no number"]
    if not BARS_TO_INSERT.search(puzzle.get("preamble") or ""):
        return ["openGrid spans: the preamble does not say that the bars are to be inserted by solvers"]
    out, spanned, lines = [], {}, []
    for item, way in listed:
        label, lights = item.get("label"), span_lights(item.get("label"), way)
        if not lights:
            out.append(f"openGrid spans: {label!r} ({way or 'no list'}) names no light")
            continue
        count = sum(enumeration.counts((item.get("clue") or {}).get("enumeration") or ""))
        if bool(count) == bool(item.get("noCount")):
            out.append(f"openGrid spans: {label} {way} has a count, or records that the page prints none (`noCount`), and not both")
        elif count and count < len(lights):
            out.append(f"openGrid spans: {label} counts {count} letters for {len(lights)} lights")
        for light in lights:
            if light in spanned:
                out.append(f"openGrid spans: {light[0]} {light[1]} is named twice")
            spanned[light] = len(lights) > 1
        lines.append((item, lights, count))
    if not out and not any(spanned.values()):
        out.append("openGrid spans: no label names two lights")
    if out or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    size, bars = puzzle["dimensions"], puzzle["openGrid"].get("solvedBars")
    if not bars or len(bars) != size["rows"] or any(len(row) != size["cols"] or set(row) - set("rb+.") for row in bars):
        return ["openGrid spans: a solved page has the solver's bars, a string for each row (`solvedBars`)"]
    letters = {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), e["solution"], strict=True)}

    def held(lights, item, count, spelt):
        found = [sq for run in lights for sq in run]
        return (not count or len(found) == count) and (not spelt or not item.get("solution")
                                                        or "".join(letters[sq] for sq in found) == item["solution"])

    def fits(counted, spelt):
        due = {}
        for item, lit, count in lines:
            due.setdefault(max(n for n, _ in lit), []).append((item, lit, count if counted else 0))
        return {n: lambda lights, here=here: all(held([lights[one] for one in lit], item, count, spelt)
                                                 for item, lit, count in here) for n, here in due.items()}
    # the first of these that no numbering passes says what the bars get wrong
    for counted, spelt, wrong in ((False, False, "leave a light that no label names, lack one that a label names, or leave a square in none"),
                                  (True, False, "give a label's lights other than its count of letters"),
                                  (True, True, "do not give each line's lights the letters of its answer")):
        if not span_numbered(puzzle, bars, spanned, fits(counted, spelt)):
            return [f"openGrid spans: the solver's bars {wrong}"]
    return []
