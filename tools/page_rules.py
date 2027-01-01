"""Open pages whose preamble alone says which squares each clue's light takes, filed from their printed solutions.

Such a page's squares show no light of their own, so the printed grid cannot say which run answers which clue (`openGrid`, its names
its own). The preamble does, in one of six ways:

- a chain (Listener 2107): "The across lights form a continuous chain of 39 words, each of which begins with the last two letters of its
  predecessor", written along the rows, each running on into the next and the last into the first. The words of --lines make that
  chain once round, each pair sharing two squares, in one way only. The clues of one length stand in the chain's order. Every down light
  is a run between the page's bars, from the number its label has: "18 & 35R" is two runs, the second read upwards, and
  "See 18." is the other half of that line's answer.
- turned lights (Listeners 2097 and 2232): a label names the square and the way a light would take, "E7" along row E and "7E" down column
  7, and its first letter says how it is then turned or reflected about the middle of the diagram ("Initial letter A-D: quarter turn
  anti-clockwise"). The preamble's own examples must come out as it says, and the squares in one light only be as many as it says.
- displaced lights (Listener 1981): each starts at its number and runs along its row or column, and "when a bar is reached the light may then
  be displaced by a line", so it is whole runs between bars, one after another, each in the same line as the last or the next one to
  either side. "All lights are displaced at least once", and every run of two squares or more is in one light each way.
- circled lights (Listener 2154): an across line has two answers, the first from margin to margin and the second from some square on and
  round to it again. A down light runs from its number, on over the foot of its column, to a bar or to the next number, and is jumbled
  unless the preamble excepts it ("with the exception of 3, 10, 16 rev. and 19 are jumbled").
- cycled answers (Listener 3313): "all answers undergo "cycling" before entry", one or more letters moved from the start to the end, and each list
  is headed by the way its answers travel: one headed North or West ends at its number. A label of two numbers, "11 & 12", is a light in two
  parts, the run at each number in turn. Every run of two squares or more between the page's bars is a light's or a part of one.
- a folded cube (Listener 2305): "The diagram may be folded so as to form a cube, along each edge of which opposed letters are the same. Parallel
  lights on the same face read in the same direction". Each list is headed by its face, whose numeral the diagram prints beside it, and each light
  crosses its face, all the across lights of a face one way and all its down lights one way.

`stated(puzzle)`: whether the page is one of these. `leaders(puzzle, told)`: the answers of its "See 18." lines.
`lay(puzzle, letters, told)`: each line's `path`, along which the printed `letters` read its answer, or a circled page's jumble of it.
`laid_bits(puzzle, letters)`: what choice the rule left each line of a displaced, circled, cycled or folded page, whose paths must be those it gives.
`steps(word, run)`: how an answer came to be entered as another `run` of letters.
"""
import re
from collections import Counter
from math import factorial, log2, prod

from unclued_counts import COUNT, number

CHAIN = re.compile(r"\bacross\s+lights\s+form\s+a\s+continuous\s+chain\s+of\s+" + COUNT + r"\s+words,\s+each\s+of\s+which\s+begins\s+with\s+the\s+last\s+two\s+"
                   r"letters\s+of\s+its\s+predecessor\b", re.I)
#: "only in lines 1, 2, 4, 6, 9 and 10 does a word actually begin at the beginning of a line"
BEGINS = re.compile(r"\bonly\s+in\s+lines\s+([\d,\sand]+?)\s+does\s+a\s+word\s+actually\s+begin\s+at\s+the\s+beginning\s+of\s+a\s+line\b", re.I)
ENDS = re.compile(r"\bonly\s+in\s+lines\s+([\d,\sand]+?)\s+does\s+a\s+word\s+actually\s+end\s+at\s+the\s+end\s+of\s+a\s+line\b", re.I)
#: A number of a label, and whether its run is read from the far end: "18", "35R"
PART = re.compile(r"(\d+)(R?)")
SEE = re.compile(r"See (\d+)R?\.?")

TURNED = re.compile(r"\btransformations?\b.{0,40}?\bdepend(?:s|ing)\s+upon\s+(?:the\s+initial|their\s+first)\s+letter\b", re.I | re.S)
#: "A – D: quarter turn anti-clockwise", "Initial letter T-Z: reflection in the vertical"
RULE = re.compile(r"\b([A-Z])\s*[-–—]\s*([A-Z]):\s*(quarter[- ]turn\s+anti-?clockwise|quarter[- ]turn\s+clockwise|half[- ]turn|reflection\s+in\s+the\s+(?:horizontal|vertical))\b", re.I)
#: The preamble's examples: "if the answer to E7 were BOLD, it would be entered upwards from 5H: if GOLD, downwards from 10G"
ASKED = re.compile(r"\bif\s+the\s+answer\s+to\s+([A-Z]\d+|\d+[A-Z])\s+were\b(.*)", re.I | re.S)
EXAMPLE = re.compile(r"\b([A-Z]{3,}),?\s+(?:it\s+would\s+be\s+entered\s+)?(upwards|downwards|forwards|backwards)\s+from\s+([A-Z]\d+|\d+[A-Z])\b")
WAYS = {"upwards": (0, -1), "downwards": (0, 1), "forwards": (1, 0), "backwards": (-1, 0)}
#: How many squares the preamble says are in one light only
UNCHECKED = re.compile(r"\b(?:there\s+are\s+(no)\s+unchecked\s+letters|only\s+" + COUNT + r"\s+letters?\s+(?:is|are)\s+unchecked)\b", re.I)

DISPLACED = re.compile(r"\blights\s+commence\s+from\s+the\s+number\s+indicated\b.{0,80}?\bwhen\s+a\s+bar\s+is\s+reached\s+the\s+light\s+may\s+then\s+be\s+"
                       r"displaced\s+by\s+a\s+line\s+\(horizontal\s+lights\)\s+or\s+column\s+\(vertical\s+lights\)\s+until\s+a\s+further\s+bar\s+is\s+reached\b"
                       r".{0,60}?\ball\s+lights\s+are\s+displaced\s+at\s+least\s+once\b", re.I | re.S)

CIRCLED = re.compile(r"\bone\s+group\s+read\s+continuously\s+from\s+the\s+left\s+hand\s+to\s+the\s+right\s+hand\s+margin,\s+the\s+other\s+group\s+starting\s+from\s+an\s+"
                     r"unspecified\s+square\s+in\s+the\s+line\s+again\s+read\s+continuously\s+circling\s+round\s+to\s+the\s+starting\s+point\b", re.I)
#: "the lights also circle, and with the exception of 3, 10, 16 rev. and 19 are jumbled"
JUMBLED = re.compile(r"\blights\s+also\s+circle,\s+and\s+with\s+the\s+exception\s+of\s+((?:\d+(?:\s+rev\.)?(?:,\s*|\s+and\s+|\s+))+)are\s+jumbled\b", re.I)

CYCLED = re.compile(r"\ball\s+answers\s+undergo\s+\W?cycling\W?\s+before\s+entry\b", re.I)
#: The heading of a list of cycled answers: (whether its runs go down, whether they travel back to their number)
COMPASS = {"north": (True, True), "south": (True, False), "east": (False, False), "west": (False, True)}


#: "The diagram may be folded so as to form a cube, along each edge of which opposed letters are the same. Parallel lights on the same face read in the
#: same direction; ... All lights are of seven letters."
FOLDED = re.compile(r"\bfolded\s+so\s+as\s+to\s+form\s+a\s+cube,\s+along\s+each\s+edge\s+of\s+which\s+opposed\s+letters\s+are\s+the\s+same\.\s+"
                    r"Parallel\s+lights\s+on\s+the\s+same\s+face\s+read\s+in\s+the\s+same\s+direction\b.*?\bAll\s+lights\s+are\s+of\s+(\w+)\s+letters", re.I | re.S)
#: "Face II — Across", over the first of a face's lists
FACE = re.compile(r"Face\s+([IVX]+)\s*\W\s*Across", re.I)


def chained(puzzle):
    """How many words the preamble says make the closed chain along the rows, or None."""
    found = CHAIN.search(puzzle.get("preamble") or "")
    return number(found[1]) if found and puzzle.get("bars") else None


def turned(puzzle):
    """{first letter: how its light is turned} where the preamble gives a rule for each letter of the alphabet, else None."""
    said = puzzle.get("preamble") or ""
    rules = RULE.findall(said) if TURNED.search(said) else ()
    out = [(chr(k), " ".join(re.split(r"[-\s]+", how.lower()))) for a, b, how in rules for k in range(ord(a.upper()), ord(b.upper()) + 1)]
    return dict(out) if [ch for ch, _ in out] == [chr(k) for k in range(65, 91)] else None


def displaced(puzzle):
    """Whether the preamble has each light displaced to the next line at one bar or more."""
    return bool(puzzle.get("bars") and DISPLACED.search(puzzle.get("preamble") or ""))


def circled(puzzle):
    """{number: whether it is reversed} of the down lights that are not jumbled where the preamble has every light circle, else None."""
    said = puzzle.get("preamble") or ""
    found = JUMBLED.search(said) if puzzle.get("bars") and CIRCLED.search(said) else None
    return {n: bool(back) for n, back in re.findall(r"(\d+)(\s+rev\.)?", found[1], re.I)} if found else None


def cycled(puzzle):
    """Whether the preamble has every answer cycled before entry."""
    return bool(puzzle.get("bars") and CYCLED.search(puzzle.get("preamble") or ""))


def folded(puzzle):
    """How many squares each light takes, the side of a face, where the preamble folds the diagram to a cube; or None."""
    found = FOLDED.search(puzzle.get("preamble") or "")
    return number(found[1]) if found else None


def alters(puzzle):
    """Whether the rule enters an answer otherwise than it is read, so that the printed solution does not show it."""
    return circled(puzzle) is not None or cycled(puzzle)


def way_of(puzzle):
    """What lays the lights of `puzzle` by the rule its preamble gives, or None."""
    return next((lays for states, lays in ((chained, chain_paths), (turned, turned_paths), (displaced, displaced_paths), (circled, circled_paths), (cycled, cycled_paths), (folded, folded_paths)) if states(puzzle)), None)


def stated(puzzle):
    """Whether `puzzle` is a page of one of these rules."""
    return puzzle.get("openGrid") == {"ownNames": True} and bool(way_of(puzzle))


def cycles(word):
    """What `word` may be entered as, its first letters moved to its end."""
    return {word[k:] + word[:k] for k in range(1, len(word))} - {word}


def steps(word, run, moved=False):
    """The steps of the `alteration` that makes an answer `word` the letters `run` along its squares: `moved`, where the page cycled it."""
    return [{"op": "move"}] if moved else [{"op": "reversal" if run == word[::-1] else "anagram"}]


def leaders(puzzle, told):
    """{line id: answer} of the lines of a chained page that only say "See 18.", each the answer `told` gives the line whose label has
    that number and its own."""
    lines = list(enumerate(puzzle.get("offGrid") or (), 1)) if chained(puzzle) else []
    parts, out = {k: dict(PART.findall(item.get("label") or "")) for k, item in lines}, {}
    for k, item in lines:
        found = SEE.fullmatch((item.get("clue") or {}).get("text") or "")
        first = [j for j, _ in lines if found and j != k and found[1] in parts[j] and parts[k].items() <= parts[j].items() and f"{j}-offgrid" in told]
        if len(first) == 1:
            out[f"{k}-offgrid"] = told[f"{first[0]}-offgrid"]
    return out


def lay(puzzle, letters, told):
    """({line id: its `path`}, None) of the answers `told` {line id: ANSWER}, one for each line, on a stated() page whose printed
    solution holds `letters` {square: letter}; or (None, why)."""
    lines = [(f"{k}-offgrid", item) for k, item in enumerate(puzzle["offGrid"], 1)]
    laid, why = way_of(puzzle)(puzzle, letters, told, lines)
    if why:
        return None, why
    for cid, run in laid.items() if not alters(puzzle) else ():     # such a rule holds its own lights to the letters
        if (held := "".join(letters.get(sq, "?") for sq in run)) != told[cid]:
            return None, f"{cid}: {told[cid]} does not read along its squares in the printed solution, which hold {held}"
    return {cid: " ".join(f"{x},{y}" for x, y in run) for cid, run in laid.items()}, None


def laid_bits(puzzle, letters):
    """({line id: the bits of choice its light took}, None) on a solved page of displaced, circled, cycled or folded lights, whose rule leaves a light little choice,
    or (None, why) where its lines' paths are not those the rule gives their answers over the grid's `letters`. None on any other page."""
    if puzzle.get("openGrid") != {"ownNames": True} or not (displaced(puzzle) or alters(puzzle) or folded(puzzle)):
        return None
    lines = {f"{k}-offgrid": item for k, item in enumerate(puzzle["offGrid"], 1)}
    told = {cid: (item.get("alteration") or {}).get("from") or item["solution"] for cid, item in lines.items()}
    paths, why = lay(puzzle, letters, told)
    if not why and (odd := [cid for cid, item in lines.items() if item.get("path") != paths[cid]]):
        why = f"{odd[0]}: its `path` is {lines[odd[0]].get('path')}, and the preamble's rule lays it {paths[odd[0]]}"
    if why:
        return None, why
    if folded(puzzle):      # which way the lights of each list run: the first says it of them all
        heads = [item.get("heading") for item in lines.values()]
        return {cid: float(bool(head)) for cid, head in zip(lines, heads)}, None
    out, runs, down = {}, bar_runs(puzzle), False
    for cid, item in lines.items():
        down = (item.get("heading") or "down" * down).lower() == "down"
        path = [tuple(map(int, sq.split(","))) for sq in paths[cid].split()]
        if displaced(puzzle):       # at each bar it stops or goes on into one of the runs there
            ends = {run[-1] for (way, at), run in runs.items() if way == down and at in path}
            out[cid] = sum(log2(1 + len(next_runs(runs, down, sq))) for sq in path if sq in ends)
        elif cycled(puzzle):        # how many of its letters moved
            out[cid] = log2(len(path) - 1)
        elif not down:              # where its second answer starts
            out[cid] = log2(puzzle["dimensions"]["cols"])
        else:                       # the order of its letters, where it is jumbled
            word = item["solution"]
            out[cid] = 0.0 if item["label"] in circled(puzzle) else log2(factorial(len(word)) / prod(map(factorial, Counter(word).values())))
    return out, None


def chain_paths(puzzle, letters, told, lines):
    """({line id: its squares}, None) on a chained page, or (None, why)."""
    down = next((k for k, (_, item) in enumerate(lines) if (item.get("heading") or "").lower() == "down"), None)
    if down is None:
        return None, "no list of the page is headed Down"
    across, why = chain_squares(puzzle, letters, told, lines[:down])
    if why:
        return None, why
    runs, out = column_runs(puzzle), {}
    for cid, item in lines[down:]:
        parts = PART.findall(item.get("label") or "")
        see = SEE.fullmatch(item["clue"].get("text") or "")
        if " & ".join(map("".join, parts)) != item.get("label") or any(n not in runs for n, _ in parts):
            return None, f"{cid}: its label {item.get('label')!r} names no run of a column between bars"
        out[cid] = (see and see[1], parts, [sq for n, back in parts for sq in (runs[n][::-1] if back else runs[n])])
    own = Counter(n for see, parts, _ in out.values() if not see for n, _ in parts)
    if own != Counter(list(runs)):
        return None, f"the down clues do not take each run of the columns once: {sorted(set(own.items()) ^ set(Counter(list(runs)).items()), key=str)[:5]}"
    for cid, (see, parts, _) in list(out.items()):
        if see:
            lead = [run for other, named, run in out.values() if not other and see in dict(named) and set(parts) <= set(named)]
            if len(lead) != 1:
                return None, f"{cid}: no one line it sees is its own"
            out[cid] = None, parts, lead[0]
    return across | {cid: run for cid, (_, _, run) in out.items()}, None


def column_runs(puzzle):
    """{printed number: its squares}: the runs of two squares or more that the bars leave in the columns, by the number in the first."""
    at, out = {(m["x"], m["y"]): m.get("text") for m in puzzle.get("marked") or ()}, {}
    for x in range(puzzle["dimensions"]["cols"]):
        run = []
        for y in range(rows := puzzle["dimensions"]["rows"]):
            run.append((x, y))
            if y == rows - 1 or puzzle["bars"][y][x] in "b+":
                if len(run) > 1:
                    out[at.get(run[0]) or run[0]] = run
                run = []
    return out


def chain_squares(puzzle, letters, told, lines):
    """({line id: its squares}, None) of the across `lines` of a chained page, or (None, why)."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    ring = [(x, y) for y in range(rows) for x in range(cols)]
    n, text = len(ring), "".join(letters.get(sq) or "?" for sq in ring)
    if len(text) != n or "?" in text:
        return None, "the chain runs through every square, and the printed solution does not show one letter in each"
    back = {cid: (item.get("label") or "").endswith("R") for cid, item in lines}
    words = {cid: told[cid][::-1] if back[cid] else told[cid] for cid, _ in lines}
    if len(words) != chained(puzzle):
        return None, f"{len(words)} across lines, and the preamble has a chain of {chained(puzzle)}"
    if sum(len(word) - 2 for word in words.values()) != n or min(map(len, words.values())) < 3:
        return None, f"the across answers, each sharing two letters with the next, do not come to the {n} squares once round"
    places = {cid: [k for k in range(n) if (text[k:] + text[:k]).startswith(word)] for cid, word in words.items()}
    if lost := [cid for cid, found in places.items() if not found]:
        return None, f"{lost[0]}: {told[lost[0]]} does not read along the rows of the printed solution{', backwards' if back[lost[0]] else ''}"
    first, found = next(iter(words)), []

    def go_on(chain, at, left):
        if len(found) > 1:
            return
        if not left:
            if at == chain[0][1]:
                found.append(dict(chain))
            return
        for cid in sorted(left):
            if at in places[cid]:
                go_on([*chain, (cid, at)], (at + len(words[cid]) - 2) % n, left - {cid})
    for at in places[first]:
        go_on([(first, at)], (at + len(words[first]) - 2) % n, frozenset(words) - {first})
    if len(found) != 1:
        return None, f"the across answers make the preamble's chain in {'no way' if not found else 'more ways than one'}"
    starts = found[0]
    for size in {len(word) for word in words.values()}:      # clued in the chain's order, from any point of it
        turn = [starts[cid] for cid in words if len(words[cid]) == size]
        k = turn.index(min(turn))
        if turn[k:] + turn[:k] != sorted(turn):
            return None, f"the clues of {size} letters do not stand in the order of the chain"
    ends = {(at + len(words[cid]) - 1) % n for cid, at in starts.items()}
    for rule, met in ((BEGINS, {at // cols + 1 for at in starts.values() if at % cols == 0}), (ENDS, {at // cols + 1 for at in ends if at % cols == cols - 1})):
        if (said := rule.search(puzzle["preamble"])) and {int(k) for k in re.findall(r"\d+", said[1])} != met:
            return None, f"the preamble says \"{said[0]}\", and in the printed solution it is lines {sorted(met)}"
    runs = {cid: [ring[(at + k) % n] for k in range(len(words[cid]))] for cid, at in starts.items()}
    return {cid: run[::-1] if back[cid] else run for cid, run in runs.items()}, None


def square(puzzle, label):
    """((x, y), its step) of a label of a turned page, "E7" along row E or "7E" down column 7, by the names at the edges; else None."""
    edges = puzzle.get("edgeLabels") or {}
    tops, lefts = ((edges.get(side) or {}).get("labels") or [] for side in ("top", "left"))
    found = re.fullmatch(r"([A-Z])(\d+)|(\d+)([A-Z])", label or "")
    row, col = (found[1] or found[4], found[2] or found[3]) if found else (None, None)
    return ((tops.index(col), lefts.index(row)), (1, 0) if found[1] else (0, 1)) if col in tops and row in lefts else None


def turn(how, sq, size):
    """Where the square `sq` of a diagram `size` squares each way goes, turned or reflected about its middle."""
    (x, y), last = sq, size - 1
    return {"quarter turn anti clockwise": (y, last - x), "quarter turn anticlockwise": (y, last - x), "quarter turn clockwise": (last - y, x),
            "half turn": (last - x, last - y), "reflection in the horizontal": (x, last - y), "reflection in the vertical": (last - x, y)}[how]


def turned_run(puzzle, label, word):
    """The squares that `word`, the answer to `label`, goes in on a turned page, or None where its light leaves the diagram."""
    named, size = square(puzzle, label), puzzle["dimensions"]["cols"]
    if not named:
        return None
    (x, y), (dx, dy) = named
    run = [(x + k * dx, y + k * dy) for k in range(len(word))]
    return [turn(turned(puzzle)[word[0]], sq, size) for sq in run] if max(run[-1]) < size else None


def turned_paths(puzzle, letters, told, lines):
    """({line id: its squares}, None) on a turned page, or (None, why)."""
    if puzzle["dimensions"]["cols"] != puzzle["dimensions"]["rows"]:
        return None, "the diagram is not square, and its lights are turned about its middle"
    asked = ASKED.search(puzzle["preamble"])
    examples = EXAMPLE.findall(asked[2]) if asked else []
    for word, way, at in examples:
        run, named = turned_run(puzzle, asked[1], word), square(puzzle, at)
        if not run or not named or (run[0], (run[1][0] - run[0][0], run[1][1] - run[0][1])) != (named[0], WAYS[way]):
            return None, f"the preamble enters {word} at {asked[1]} {way} from {at}, and its rule read here does not"
    if {turned(puzzle)[word[0]] for word, _, _ in examples} != set(turned(puzzle).values()):
        return None, "the preamble does not give an example of each way its lights are turned"
    out = {}
    for cid, item in lines:
        if not (run := turned_run(puzzle, item.get("label"), told[cid])):
            return None, f"{cid}: {told[cid]} does not go in the diagram from {item.get('label')!r}"
        out[cid] = run
    if len({frozenset(run) for run in out.values()}) != len(out):
        return None, "two lines take the same light"
    uses, said = Counter(sq for run in out.values() for sq in run), UNCHECKED.search(puzzle["preamble"])
    once = [sq for sq in letters if uses[sq] < 2]
    if said and ([sq for sq in once if not uses[sq]] or len(once) != (0 if said[1] else number(said[2]))):
        return None, f"the preamble says \"{said[0]}\", and {len(once)} squares are in fewer than two lights: {sorted(once)[:5]}"
    return out, None


def headed(lines):
    """[(line id, its line, whether it is a down light)] of a page whose lists are headed Across and Down, or None where one is headed otherwise."""
    head, out = None, []
    for cid, item in lines:
        head = (item.get("heading") or head or "").lower()
        out.append((cid, item, head == "down"))
        if head not in ("across", "down"):
            return None
    return out


def numbered(puzzle):
    """{printed number: [its squares]}."""
    out = {}
    for m in puzzle.get("marked") or ():
        out.setdefault(m.get("text"), []).append((m["x"], m["y"]))
    return out


def bar_runs(puzzle):
    """{(whether it goes down, its first square): its squares} of each run of squares from bar to bar, those of one square too. None goes over a blank square."""
    cols, rows, runs = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"], {}
    blank = {(x, y) for y, row in enumerate(puzzle.get("blank") or ()) for x, ch in enumerate(row) if ch != "."}
    for down, lasts, sides in ((False, cols - 1, "r+"), (True, rows - 1, "b+")):
        for line in range(cols if down else rows):
            run = []
            for k in range(lasts + 1):
                x, y = (line, k) if down else (k, line)
                if (x, y) not in blank:
                    run.append((x, y))
                if run and (k == lasts or (x, y) in blank or puzzle["bars"][y][x] in sides):
                    runs[down, run[0]] = run
                    run = []
    return runs


def next_runs(runs, down, last):
    """The first squares of the `runs` that a light may go on into from its square `last` at a bar: in its own line, or in the next to either side."""
    x, y = last
    return [to for side in (0, 1, -1) if (down, to := (x + side, y + 1) if down else (x + 1, y + side)) in runs]


def displaced_paths(puzzle, letters, told, lines):
    """({line id: its squares}, None) on a page of displaced lights, or (None, why)."""
    if not (named := headed(lines)):
        return None, "the page's lists are not headed Across and Down"
    runs, at, out = bar_runs(puzzle), numbered(puzzle), {}
    for cid, item, down in named:
        if len(starts := at.get(item.get("label"), ())) != 1 or (down, starts[0]) not in runs:
            return None, f"{cid}: {item.get('label')!r} is no one number that starts a run between bars"
        found = []

        def go_on(path, moved):
            held = "".join(letters.get(sq, "?") for sq in path)
            if not told[cid].startswith(held) or held == told[cid]:
                if held == told[cid] and moved:
                    found.append(path)
                return
            for to in next_runs(runs, down, path[-1]):
                go_on(path + runs[down, to], moved or to[not down] != path[-1][not down])
        go_on(runs[down, starts[0]], False)
        if len(found) != 1:
            return None, (f"{cid}: {told[cid]} does not read from {item['label']} in the printed solution, displaced at a bar or more" if not found
                          else f"{cid}: {told[cid]} reads from {item['label']} in more ways than one")
        out[cid] = found[0]
    uses = Counter((down, sq) for cid, _, down in named for sq in out[cid])
    if twice := sorted(key for key, n in uses.items() if n > 1):
        return None, f"square {twice[0][1]} is in two {'down' if twice[0][0] else 'across'} lights"
    if left := sorted(key for key, run in runs.items() if len(run) > 1 and (key[0], run[0]) not in uses):
        return None, f"the run at {left[0][1]} is in no {'down' if left[0][0] else 'across'} light"
    return out, None


def circled_paths(puzzle, letters, told, lines):
    """({line id: its squares}, None) on a page of circled lights, or (None, why): an across line's are its row, twice over."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if not (named := headed(lines)):
        return None, "the page's lists are not headed Across and Down"
    names, at, plain = ((puzzle.get("edgeLabels") or {}).get("left") or {}).get("labels") or [], numbered(puzzle), circled(puzzle)
    if [item.get("label") for _, item, down in named if not down] != names or len(names) != rows:
        return None, "the across lines are not one for each letter beside the rows"
    numbers = [item.get("label") for _, item, down in named if down]
    if sorted(numbers) != sorted(at) or any(len(squares) != 1 for squares in at.values()) or not plain.keys() <= set(numbers):
        return None, "the down lines are not one for each number the diagram prints once"
    starts, out = {squares[0] for squares in at.values()}, {}
    for cid, item, down in named:
        word = told[cid]
        if not down:
            row = [(x, names.index(item["label"])) for x in range(cols)]
            held = "".join(letters.get(sq, "?") for sq in row)
            if len(word) != 2 * cols or word[:cols] != held:
                return None, f"{cid}: {word[:cols]} does not read from margin to margin in the printed solution, which holds {held}"
            turns = [k for k in range(1, cols) if held[k:] + held[:k] == word[cols:]]
            if len(turns) != 1:
                return None, f"{cid}: {word[cols:]} does not read round the row in one way from another square of it, which holds {held}"
            out[cid] = row + row[turns[0]:] + row[:turns[0]]
            continue
        run = list(at[item["label"]])
        while puzzle["bars"][run[-1][1]][run[-1][0]] not in "b+" and (to := (run[-1][0], (run[-1][1] + 1) % rows)) not in starts:
            run.append(to)
        held, back = "".join(letters.get(sq, "?") for sq in run), plain.get(item["label"])
        if back is not None and held != (word[::-1] if back else word):
            return None, f"{cid}: the preamble has {item['label']} {'reversed' if back else 'as it is'}, and {word} does not read so in {held}"
        if back is None and (held == word or sorted(held) != sorted(word)):
            return None, f"{cid}: {held} is no jumble of {word}"
        out[cid] = run
    if Counter(sq for cid, _, down in named if down for sq in out[cid]) != Counter((x, y) for x in range(cols) for y in range(rows)):
        return None, "the down lights do not take each square once"
    return out, None


def cycled_paths(puzzle, letters, told, lines):
    """({line id: its squares, the way it travels}, None) on a page of cycled answers, or (None, why)."""
    runs, at, out, head = {key: run for key, run in bar_runs(puzzle).items() if len(run) > 1}, numbered(puzzle), {}, None
    for cid, item in lines:
        head, label = (item.get("heading") or head or "").lower(), item.get("label") or ""
        if head not in COMPASS:
            return None, f"{cid}: its list is not headed by the way its answers travel"
        (down, back), path = COMPASS[head], []
        for name in label.split(" & "):     # "11 & 12" is a light in two parts
            run = runs.pop((down, at[name][0]), None) if len(at.get(name, ())) == 1 else None
            if not run:
                return None, f"{cid}: {name!r} is no one number that starts a run between bars that no line before has"
            path += run[::-1] if back else run
        if (held := "".join(letters.get(sq, "?") for sq in path)) not in cycles(told[cid]):
            return None, f"{cid}: {told[cid]} cycled is not {held}, which the printed solution has at {label}"
        out[cid] = path
    if runs:
        return None, f"the run at {min(at for _, at in runs)} is in no light"
    return out, None


def folded_paths(puzzle, letters, told, lines):
    """({line id: its squares, as its answer reads}, None) on a page folded to a cube, or (None, why)."""
    from open_grid import cube_edges        # which imports this module
    side, at, faces = folded(puzzle), {}, {}
    blank = puzzle.get("blank") or [""] * puzzle["dimensions"]["rows"]
    net = {(x // side, y // side) for y in range(puzzle["dimensions"]["rows"]) for x in range(puzzle["dimensions"]["cols"]) if blank[y][x:x + 1] in ("", ".")}
    if not (edges := cube_edges(net, side)):
        return None, f"the diagram's faces of {side} squares a side fold to no cube"
    if odd := [group for group in edges if len({letters[sq] for sq in group if sq in letters}) > 1]:
        return None, f"squares {sorted(odd[0])} come together on the cube and hold different letters"
    for art in puzzle.get("drawn") or ():
        if "words" in art:
            x, y = art["at"]
            faces[art["words"]] = min(net, key=lambda f: (f[0] * side + side / 2 - x) ** 2 + (f[1] * side + side / 2 - y) ** 2)
    if len(faces) != 6 or set(faces.values()) != net:
        return None, "the diagram does not print a numeral beside each face"
    for mark in puzzle["marked"]:
        at.setdefault((mark["x"] // side, mark["y"] // side, mark["text"]), []).append((mark["x"], mark["y"]))
    lists, face, down = {}, None, None
    for cid, item in lines:
        if head := item.get("heading"):
            named, down = FACE.fullmatch(head), head.lower() == "down"
            face = faces.get(named[1]) if named else face if down else None
        if not face or len(starts := at.get((*face, item.get("label")), ())) != 1:
            return None, f"{cid}: no one square of its face is numbered {item.get('label')}"
        x, y = starts[0]
        run = [(x, face[1] * side + k) if down else (face[0] * side + k, y) for k in range(side)]
        if run[0] != (x, y) or any(run in [r for _, r in held] for held in lists.values()):
            return None, f"{cid}: no light of its own starts at {item.get('label')}"
        lists.setdefault((face, down), []).append((cid, run))
    out = {}
    for held in lists.values():
        ways = [{cid: run[::step] for cid, run in held} for step in (1, -1)]
        fits = [way for way in ways if all("".join(letters.get(sq, "?") for sq in run) == told[cid] for cid, run in way.items())]
        if len(fits) != 1:
            return None, f"{', '.join(told[cid] for cid, _ in held)} do not all read one way along their face in the printed solution"
        out.update(fits[0])
    for fx, fy in net:
        for down in (False, True):
            for j in range(side):
                run = [(fx * side + j, fy * side + k) if down else (fx * side + k, fy * side + j) for k in range(side)]
                if all(sq in letters for sq in run) and not any(run == r for _, r in lists.get(((fx, fy), down), ())):
                    return None, f"the run from {run[0]} is in no light"
    return out, None
