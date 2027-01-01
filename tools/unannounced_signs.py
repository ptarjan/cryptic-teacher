"""Squares that hold a sign for a whole word, where the preamble does not say so and the printed solution shows it
(`unannouncedSigns`, Listener 2849: LIONHEART goes in as the sign of Leo and HEART).

The mark is put on a puzzle by hand. It names the sign and quotes the printed solution's own words for it, and the app shows it only
once the grid is finished. Without it a square typed with several letters stays refused (hand_answers.typed_squares).

What earns it: READERS independent readings or more of the printed solution are alike square for square (settled), the preamble
really says nothing of signs, and every light through such a square is a listed word with one name of the sign read there. The
sign may read one way across and another down. Where only one light meets the square, one name alone may make a listed word."""
import re

import clash_symbols
import groups
import source_rows

KEY = "unannouncedSigns"
#: The fewest readings of the printed solution that must be alike.
READERS = 3


def sign(puzzle):
    """The sign the mark names, or ""."""
    return ((puzzle or {}).get(KEY) or {}).get("sign") or ""


def names(puzzle):
    return source_rows.SYMBOL_NAMES.get(sign(puzzle), ())


def reading(puzzle, word, entered):
    """The name of the sign that makes `word` of the squares `entered`, one of which holds it, or None."""
    if (entered or "").count(sign(puzzle) or "\0") != 1:
        return None
    return next((name for name in names(puzzle) if entered.replace(sign(puzzle), name) == word), None)


def typed(puzzle, rows, multi):
    """(the rows of a reader's grid with the sign in each square typed `*`, None), or (None, why). The reader says in `multi`, in
    words of his own, what the print has there, and names the sign."""
    stars = {(y, x) for y, row in enumerate(rows, 1) for x, ch in enumerate(row, 1) if ch == "*"}
    if len(multi) != len(stars) or {(y, x) for y, x, _ in multi} != stars:
        return None, "the squares typed `*` are not those `multi` lists"
    for y, x, said in multi:
        if not set(names(puzzle)) & set(re.findall("[A-Z]+", str(said).upper())):
            return None, f"row {y} column {x} is typed {said!r}, which names no {' or '.join(names(puzzle)) or 'sign'}"
    return [row.replace("*", sign(puzzle)) for row in rows], None


def settled(puzzle, grids, notes):
    """Why the printed solution does not prove the mark, by its readers' rows (`grids`, {reader: rows}) and what each typed of the
    words beside it (`notes`, {reader: text}); None when it does, or for a puzzle without the mark."""
    if KEY not in puzzle:
        return None
    if len(grids) < READERS:
        return f"{KEY}: {len(grids)} readings of the printed solution, and it takes {READERS}"
    if len({tuple(rows) for rows in grids.values()}) > 1:
        return f"{KEY}: the readings of the printed solution are not alike square for square"
    quoted = _words(puzzle[KEY]["note"])
    if sum(f" {quoted} " in f" {_words(text)} " for text in notes.values()) < 2:
        return f"{KEY}: no two readers typed its `note` beside the printed solution"
    return None


def printed(puzzle, item):
    """Whether the printed solution lists, in its words beside the grid (`note`), the word a light with the sign stands for."""
    alteration = item.get("alteration") or {}
    word = alteration.get("from")
    if [s.get("op") for s in alteration.get("steps") or []] != ["symbol"] or not reading(puzzle, word, item.get("solution")):
        return False
    said = _words(puzzle[KEY]["note"]).split()
    return any("".join(said[i:j]) == word for i in range(len(said)) for j in range(i + 1, len(said) + 1))


def _words(text):
    return " ".join(re.findall("[A-Z0-9]+", (text or "").upper()))


def _places(letters, run, way, size):
    """Each run of squares that reads `run` in the rows (`way` across), the columns (down) or either (None)."""
    lines = ([[(x, y) for x in range(size["cols"])] for y in range(size["rows"])] if way != "down" else []) + (
        [[(x, y) for y in range(size["rows"])] for x in range(size["cols"])] if way != "across" else [])
    return [line[i:i + len(run)] for line in lines for i in range(len(line) - len(run) + 1)
            if all(letters.get(at) == ch for at, ch in zip(line[i:], run))]


def _lights(puzzle):
    """[(name, its word, the squares' characters, [the places it may stand])] of the clued lights that hold the sign."""
    if "openGrid" not in puzzle:
        return [(groups.entry_id(e), (e.get("alteration") or {}).get("from"), e["solution"], [groups.cells(e)])
                for e in puzzle["entries"] if sign(puzzle) in e["solution"]]
    import open_grid   # here, for it imports provenance, which imports this
    letters = {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])}
    return [(groups.line_name(puzzle, k), (item.get("alteration") or {}).get("from"), held,
             _places(letters, held, way, puzzle["dimensions"]))
            for k, (item, way) in enumerate(open_grid.headings(puzzle), 1)
            for held in [item.get("solution") or ""] if sign(puzzle) in held]


def faults(puzzle):
    """What in a puzzle with the mark does not bear it out, [] when all does. Its lights are judged once every square is filled."""
    if KEY not in puzzle:
        return []
    import shared_signs   # here, for it reads source_rows, which reaches this while it loads
    if not names(puzzle):
        return [f"{KEY}: {sign(puzzle)!r} is no sign a square may hold (source_rows.SYMBOL_NAMES)"]
    if "sharedSigns" in puzzle or source_rows.SYMBOLS_STATED.search(puzzle.get("preamble") or "") or shared_signs.entering_left(puzzle):
        return [f"{KEY}: the preamble speaks of signs, or leaves how answers are entered to the solver: drop the mark"]
    if not all(e.get("solution") for e in puzzle["entries"]):
        return []
    out = [] if puzzle.get("symbols") is True else [f"{KEY} goes with symbols: true"]
    if (puzzle[KEY].get("readers") or 0) < READERS:
        out.append(f"{KEY}: `readers` says how many read the printed solution alike, {READERS} or more")
    squares = {at for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"]) if ch == sign(puzzle)}
    if not squares:
        out.append(f"{KEY}: no square holds {sign(puzzle)}: drop the mark")
    noted, listed, through = set(_words(puzzle[KEY]["note"]).split()), clash_symbols.lexicon(), {at: [] for at in squares}
    for name, word, held, places in _lights(puzzle):
        read = reading(puzzle, word, held)
        if not read:
            out.append(f"{KEY}: {name}: {held} is not {word or 'a word given as its `from`'} with one {sign(puzzle)} for a name of it")
        elif word not in listed:
            out.append(f"{KEY}: {name}: {word} is not in the word list (tools/data/lexicon.tsv, lexicon_extra.tsv)")
        elif read not in noted:
            out.append(f"{KEY}: {name}: {word} reads {sign(puzzle)} as {read}, and the printed solution's words do not say so")
        elif len(places) != 1:
            out.append(f"{KEY}: {name}: {held} stands in {len(places)} places in the grid")
        else:
            through[places[0][held.index(sign(puzzle))]].append((name, held))
    if out:
        return out
    for at, lights in sorted(through.items()):
        if not lights:
            out.append(f"{KEY}: no light goes through the {sign(puzzle)} at {at}")
        elif len(lights) == 1:
            name, held = lights[0]
            if len(ways := [w for n in names(puzzle) for w in [held.replace(sign(puzzle), n)] if w in listed]) != 1:
                out.append(f"{KEY}: {name} alone goes through the {sign(puzzle)} at {at}, and it may be {' or '.join(ways)}")
    return out
