"""An open grid whose answers go in from its arrowed squares, each less one letter (`openGrid.arrowed`, Listener 3647).

The clues are in sets, one for each row and column, and a set's answers start at its arrows in clue order. The letter an answer
loses goes wherever it stands in it, so the answer is `alteration.from` and what goes in is `solution`. The letters lost, in clue
order, end a quotation, and the squares under the page's dashed outline begin it: the key is that quotation, filed with the
printed solution. Star squares hold STAR: an answer takes all of it, or ends with ST where the next one begins with AR.
A star the page prints itself is in no answer, and its square is listed as `empty`."""
import re
from collections import Counter

import preamble_grants
from groups import cells, off_grid

KEY, STAR, SIGN = "arrowed", "STAR", "★"
#: The words of a page that says all of it: where entry begins, what each answer loses, and where the two parts of the quotation are.
RULES = [re.compile(words, re.I) for words in (
    r"\bentry of answers begins in the arrowed cells\b", r"\bone letter must be omitted wherever it occurs in the word\b",
    r"\bthe omitted letters, in clue order, form the second part of a quotation\b",
    r"\bthe first part of which may be found in the cells crossed by the dotted lines\b",
    r"\ban isolated star is already given; solvers must make the remaining \w+ come out when entering the answers\b")]
#: The outline crosses a square when this much of it, in sides of a square, lies inside: less is a corner that the drawing clips.
INSIDE = 0.4


def stated(puzzle):
    """Whether the preamble of an open grid says all of the rule."""
    return "openGrid" in puzzle and all(rule.search(preamble_grants.stated(puzzle)) for rule in RULES)


def filed(puzzle):
    return isinstance(puzzle.get("openGrid"), dict) and KEY in puzzle["openGrid"]


def given(puzzle):
    """The squares whose star the page itself prints."""
    return {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("text") == SIGN} if stated(puzzle) else set()


def wanted(puzzle):
    """How many stars the preamble leaves to the solver, or None."""
    counts = {g["count"] for g in puzzle.get("preambleGrants") or [] if preamble_grants.FULL_SQUARES in g["grants"] and "count" in g}
    return counts.pop() if len(counts) == 1 else None


def typed(puzzle, rows, multi):
    """(a reader's `rows` with each star it typed `*` as STAR, and the page's own star as no letter, None), or (None, why)."""
    stars = {(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "*"}
    if multi and ({(x - 1, y - 1) for y, x, _ in multi} != stars or {str(said).upper() for _, _, said in multi} != {STAR}):
        return None, "the squares typed `*` are not those `multi` lists, each a STAR"
    if not given(puzzle) <= stars or len(stars - given(puzzle)) != wanted(puzzle):
        return None, f"{len(stars)} squares are typed `*`: the page prints {len(given(puzzle))} star and leaves {wanted(puzzle)} to the solver"
    return [["#" if (x, y) in given(puzzle) else STAR if ch == "*" else ch for x, ch in enumerate(row)] for y, row in enumerate(rows)], None


def arrows(puzzle):
    """{"across" or "down": the squares with an arrow that way}, from the arrows the page draws inside its squares."""
    out = {"across": set(), "down": set()}
    for line in puzzle.get("drawn") or []:
        if line.get("arrow"):
            (x, y), (to, _) = line["points"][0], line["points"][-1]
            out["across" if to > x else "down"].add((int(x), int(y)))
    return out


def rooms(puzzle):
    """({line id: the squares from its arrow up to the next arrow of its row or column, that one too}, None), or (None, why)."""
    at, sets, out = arrows(puzzle), {}, {}
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    for cid, item in off_grid(puzzle):
        sets.setdefault(item.get("label"), []).append(cid)
    want = [f"{chr(97 + k)}-{way}" for way, many in (("across", rows), ("down", cols)) for k in range(many)]
    if list(sets) != want:
        return None, "the clues are not in one set for each row and then each column, in order"
    for label, cids in sets.items():
        name, way = label.split("-")
        k = ord(name) - 97
        line = [(x, k) for x in range(cols)] if way == "across" else [(k, y) for y in range(rows)]
        begins = [n for n, sq in enumerate(line) if sq in at[way]]
        if len(begins) != len(cids):
            return None, f"{label} has {len(cids)} clues, and its line {len(begins)} arrows"
        out |= {cid: line[a:b + 1] for cid, a, b in zip(cids, begins, [*begins[1:], len(line)])}
    return out, None


def outline(puzzle):
    """The squares that the page's one dashed outline crosses, in its order from its first corner, or []."""
    drawn = [line["points"] for line in puzzle.get("drawn") or [] if line.get("dashed")]
    if len(drawn) != 1 or drawn[0][0] != drawn[0][-1]:
        return []
    inside = Counter()      # in the order met
    for (x0, y0), (x1, y1) in zip(drawn[0], drawn[0][1:]):
        cuts = {0.0, 1.0} | {(n - a) / (b - a) for a, b in ((x0, x1), (y0, y1)) if a != b
                             for n in range(int(min(a, b)), int(max(a, b)) + 1) if 0 < (n - a) / (b - a) < 1}
        for s, t in zip(sorted(cuts), sorted(cuts)[1:]):
            half = (s + t) / 2
            inside[int(x0 + (x1 - x0) * half), int(y0 + (y1 - y0) * half)] += (t - s) * ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    return [sq for sq, long in inside.items() if long > INSIDE]


def first_part(puzzle, letters):
    """The two ways round of the letters under the outline, from its first corner."""
    line = [letters.get(sq, "") for sq in outline(puzzle)]
    return {"".join(line), "".join(line[:1] + line[:0:-1])}


def lost(quotation, puzzle, letters, many):
    """(the letters of `quotation` that the `many` answers lose, None), or (None, why): the rest are those under the outline."""
    said = re.sub("[^A-Z]", "", quotation)
    if not re.fullmatch(r"[A-Z]+(?: [A-Z]+)+", quotation) or len(said) <= many or said[:-many] not in first_part(puzzle, letters):
        return None, "the squares under the dashed outline do not begin the quotation, with a letter for each clue to end it"
    return said[-many:], None


def lay(puzzle, letters, told, quotation):
    """({line id: (the letters entered, its squares)}, None) of the answers `told` over the printed `letters` ({square: letters}), or
    (None, why). Each goes in from its arrow, less the quotation's letter for its clue, and ends before the next arrow."""
    where, why = rooms(puzzle)
    if why:
        return None, why
    if list(told) != list(where):
        return None, "there is not an answer for each clue, in the clues' order"
    gone, why = lost(quotation, puzzle, letters, len(where))
    if why:
        return None, why
    stars, out, shared = {sq for sq, held in letters.items() if held == STAR}, {}, {}
    if len(stars) != wanted(puzzle):
        return None, f"{len(stars)} squares hold a star, and the preamble leaves {wanted(puzzle)} to the solver"
    for (cid, room), letter in zip(where.items(), gone):
        word = told[cid]
        entered = word.replace(letter, "")
        if entered == word:
            return None, f"{cid}: {word} has no {letter}, the letter of the quotation that it loses"
        item = dict(off_grid(puzzle))[cid]
        count = (item.get("clue") or {}).get("enumeration") or (re.findall(r"\((\d+), \w+ words\)$", (item.get("clue") or {}).get("text") or "") or [""])[0]
        if not count.isdecimal() or int(count) != len(word):
            return None, f"{cid}: {word} has {len(word)} letters, and its clue says {count or 'no count'}"
        # the next arrow's square is the next answer's, but for a star they halve; a room that ends at the edge has all its squares
        last = room[-1] if room[-1] in arrows(puzzle)["across" if room[0][1] == room[-1][1] else "down"] and len(room) > 1 else None
        ways = []
        for first in (STAR, "AR") if room[0] in stars else (letters.get(room[0], ""),):
            got, run = "", []
            for sq in room:
                held = first if sq == room[0] else letters.get(sq, "")
                if sq == last:
                    held = "ST" if sq in stars else ""
                if got == entered or not held:
                    break
                got, run = got + held, [*run, sq]
            if got == entered:
                ways.append(run)
                shared.setdefault(room[0], set()).update({"AR"} if first == "AR" else set())
                shared.setdefault(run[-1], set()).update({"ST"} if run[-1] == last else set())
        if len(ways) != 1:
            return None, f"{cid}: {word} less {letter} does not read from its arrow before the next one"
        out[cid] = entered, ways[0]
    if odd := sorted(sq for sq, halves in shared.items() if len(halves) == 1):
        return None, f"the star at {odd[0]} is halved by one answer alone"
    if bare := sorted(set(letters) - {sq for _, run in out.values() for sq in run} - given(puzzle)):
        return None, f"no answer runs through these squares: {bare[:5]}"
    return out, None


def alteration(word):
    """What a line says of its whole answer `word`: the clue's wordplay builds what goes in."""
    return {"from": word, "builds": "entered", "steps": [{"op": "deletion"}]}


def faults(puzzle, letters):
    """What is wrong with a page whose `openGrid` has the key, over the grid's `letters` ({square: letters}, {} while unsolved)."""
    grid, items = puzzle["openGrid"], dict(off_grid(puzzle))
    if not stated(puzzle) or set(grid) != {"way", KEY} or grid["way"] != "either":
        return [f"openGrid: `{KEY}` is of an `either` page whose preamble says that entry begins in the arrowed squares, and takes no other key"]
    if not letters or not all(item.get("solution") and (item.get("alteration") or {}).get("from") for item in items.values()):
        return [f"openGrid: `{KEY}` is the quotation the solution makes, so it is written with every answer and what it is altered from"]
    empty = {(s["x"], s["y"]) for s in puzzle.get("fullSquares") or [] if s.get("empty")}
    if empty != given(puzzle):
        return ["openGrid: the squares listed as empty are not those whose star the page prints"]
    if odd := [sq for sq, held in letters.items() if len(held) > 1 and held != STAR]:
        return [f"openGrid: a full square of the page holds {STAR}, and not so {odd[:5]}"]
    laid, why = lay(puzzle, letters, {cid: item["alteration"]["from"] for cid, item in items.items()}, grid[KEY])
    if why:
        return [f"openGrid: {why}"]
    return [f"openGrid: line {cid}: {item['solution']} is not what goes in, {laid[cid][0]}" for cid, item in items.items()
            if item["solution"] != laid[cid][0]]


def grid_letters(puzzle, parts):
    """{square: its letters} of the page's rows, each cut by `parts`; {} while one has no answer."""
    entries = puzzle["entries"]
    return {sq: part for e in entries for sq, part in zip(cells(e), parts(e))} if all(e.get("solution") for e in entries) else {}
