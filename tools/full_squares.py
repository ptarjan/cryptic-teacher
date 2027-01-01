"""Squares that take more than one letter: a puzzle's `fullSquares` and an entry's `split`.

    "fullSquares": [{"x": 4, "y": 2, "holds": "AJ"}]

The setter meant it (the preamble says so: `preambleGrants` grants `fullSquares`), or the paper slipped and its own
two answers disagree there (`slip`: the source's words and the page they are on). `[]` is a preamble that says some
squares are full, on a puzzle not solved yet. `split` ("DO/U/B/LE") cuts an answer that puts several letters in one
square, a part a square. A square the setter leaves empty is `{"x": 6, "y": 6, "empty": true}` (Listener 4091, "Mind the Gap"), and an answer
that jumps it has an empty part there ("ANAEST//HETIST"). An unclued light is cut the same way.

Crossings are compared in apply_solution.check_fill, which asks faults() here; the rest of the rules are problems(),
asked of every write (puzzle_integrity.check_puzzle). A puzzle without the key gets nothing from this module.

A person files the list (tools/hand_answers.py --squares), or a complete fill proves it (worked_out).
"""
import functools
import itertools
import re
from collections import Counter
from pathlib import Path

import arrow_squares
import arrowed_starts
import element_symbols
import enumeration
import paired_squares
import preamble_grants
import provenance
import square_values
from groups import cells, entry_id

KEY = "fullSquares"

#: How many clashes must stand the same steps apart in the alphabet before that proves them (worked_out).
SAME_STEP = 6

#: A page where each answer's two halves are laid one over the other (Listener 1704: PITPAT is P/IA/T; 1047, after "the number
#: of letters in the word": "only half of that number of squares is to be used in writing the answer").
HALVED = re.compile(r"\bhalf as many squares as (?:there are|it has|they have|the (?:word|answer) (?:has|contains)) letters\b"
                    r"|\bnumber of letters\b[^.]{0,60}\.\s+But only half of that number of squares (?:is|are) to be used\b", re.I)

#: A page that counts the clashes light by light, by the letters of each clue that no answer uses (Listener 3305: "each
#: light has one such "defect" for each letter ignored in its clue").
IGNORED = re.compile(r"\beach (?:light|answer|entry) has (?:just |exactly )?one (?:such )?\W?\w+\W? for (?:each|every) letter ignored in "
                     r"its clue\b", re.I)

#: A page that lets any square hold two letters and leaves how many do to the solver (Listener 3781: "Every square in the
#: completed grid contains either one or two letters").
ONE_OR_TWO = re.compile(r"\b(?:squares?|cells?)\b[^.;]{0,60}\b(?:one|1) or (?:two|2) letters\b"
                        r"|\b(?<!no )(?:squares?|cells?) (?:may|can|might)(?! not\b)[^.;]{0,30}\b(?:two|2) letters\b", re.I)
#: On such a page a short answer may lie wholly under full squares, clashing at every
#: crossing it has. One that clashes oftener than this, and more than twice for each agreement, is a wrong one.
SHORT_CLASHES = 3

#: A page whose clue counts say which answers share a square (Listener 3830: "Some answers — across and down — are one letter
#: too long for their grid location, so some cells must contain two letters side by side").
TOO_LONG = re.compile(r"\bone letter too long for (?:its|their|the)\b", re.I)
#: A page of which the solver makes a die, and which says that not every clue has "a conventional grid entry" (Listener 3734).
DIE = re.compile(r"\bmake the thematic object in three-D\b.*\ba conventional grid entry\b", re.I | re.S)
DIE_FACES = ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX")
#: A page whose one full square reads three ways (Listener 3105: "One square must contain two letters so that a solution is
#: obtained whether one, the other or both together are read").
THREE_WAYS = re.compile(r"\bwhether (?:either )?one,? (?:or )?the other,? or both(?: together)? (?:are|is) (?:read|used|entered)\b", re.I)

#: A page that says which answers have none of its clashes (Listener 3569: "20 squares where crossing words clash (never involving
#: an unclued answer)").
NOT_UNCLUED = re.compile(r"\bclash\w*\W{1,3}never involv(?:ing|es?) (?:an )?unclued (?:answers?|entry|entries|lights?)\b", re.I)

#: A page that has blank squares in every row of its grid (Listener 1556: "on each disc some spaces are left blank").
BLANK_IN_EACH = re.compile(r"\bon each (?:disc|ring|row|line) some (?:spaces|squares|cells) (?:are|must be) (?:left )?(?:blank|empty)\b", re.I)

#: What a refusal says of squares a fill cannot prove (apply_solution.find_squares).
BY_HAND = ("If every clue is sure, a person files the squares: write {\"<puzzle id>\": [{\"x\": 4, \"y\": 2, \"holds\": \"AJ\"}, ...]} "
           "(x and y from 0), run python3 tools/hand_answers.py --squares FILE --apply, and apply this same fill again, "
           "a cut answer with its strokes")


def listed(puzzle):
    """{(x, y): its item} of the squares the puzzle lists."""
    return {(s["x"], s["y"]): s for s in puzzle.get(KEY) or []}


def prefilled(puzzle):
    """{(x, y): its letters} of the listed squares the page prints filled with just those letters (`printed`), several in
    the one square (Independent 6,809's OF). The print itself is the proof that such a square takes them."""
    full = listed(puzzle)
    return {at: p["letter"] for p in puzzle.get("printed") or [] if len(p.get("letter") or "") > 1
            and (at := (p.get("x"), p.get("y"))) in full and full[at].get("holds") == p["letter"] and "slip" not in full[at]}


def room(puzzle):
    """{light: how many letters it takes}: one a square, and every letter of a square the page prints with several (prefilled)."""
    filled = prefilled(puzzle)
    return {entry_id(e): e.get("length") and e["length"] + (sum(len(filled.get(c, " ")) - 1 for c in cells(e)) if filled else 0)
            for e in puzzle.get("entries") or []}


def bare(entry, empty=frozenset()):
    """Whether `entry` is held as a row left wholly empty, the one form every writer and reader takes: no `solution` (a file
    holds no "", puzzle_schema.prune) and the strokes with nothing between them ("//" over three). A row of one square has
    no stroke to keep, so a file says it only by listing the square `empty` (`empty`: empty_squares). A row with neither
    has no answer."""
    n = entry.get("length")
    if not n or entry.get("solution"):
        return False
    if n > 1:
        return entry.get("split") == "/" * (n - 1)
    return entry.get("split") == "" or bool(empty) and set(cells(entry)) <= empty


def empty_squares(puzzle):
    """{(x, y)} of the squares the puzzle lists as holding no letter."""
    return {at for at, square in listed(puzzle).items() if square.get("empty")}


def parts(entry):
    """The letters `entry`'s answer puts in each of its squares. Of a file's rows of one square left empty it says nothing:
    rows() does."""
    if bare(entry):
        return [""] * entry["length"]
    answer = entry.get("solution")
    return entry["split"].split("/") if answer and entry.get("split") else list(answer or "")


def rows(puzzle):
    """{entry id: parts} of every entry, a row of one square left empty included."""
    empty = empty_squares(puzzle)
    return {entry_id(e): [""] if e.get("length") == 1 and bare(e, empty) else parts(e) for e in puzzle.get("entries") or []}


def answered(puzzle):
    """Whether every entry has its answer, a row left wholly empty included."""
    empty = empty_squares(puzzle)
    return all(e.get("solution") or bare(e, empty) for e in puzzle["entries"])


def as_filled(puzzle, entry):
    """`entry`'s held answer as a fill gives it: a row left wholly empty is its strokes ("/" for one square, left_bare).
    None when it has none."""
    if bare(entry, empty_squares(puzzle)):
        return "/" * max(entry["length"] - 1, 1)
    return entry.get("solution")


def left_bare(entry, raw):
    """Whether `raw` gives every square of `entry` as left empty: a stroke between each two ("//" over three). A row of
    one square has no two to stand between, so it is given as "" or "/" (Listener 3674); a row left out of the fill
    (`raw` None) is no answer."""
    n = entry.get("length", 0)
    return raw is not None and str(raw).strip() in (("", "/") if n == 1 else ("/" * (n - 1),))


def laid(puzzle, entry, raw, held):
    """What the answer `raw` puts in each square of `entry`: cut at its own strokes ("DO/U/B/LE") or as the file cuts
    that same answer, else a letter a square. `held` spells an answer as the puzzle holds it."""
    if square_values.KEY in puzzle:
        filed = "/" not in str(raw) and entry.get("split") and square_values.held(puzzle, raw) == entry.get("solution")
        if entry.get("length") == 1 and "/" not in str(raw):   # one square has no stroke to cut it at: all of it is there
            return [square_values.held(puzzle, raw)]
        return entry["split"].split("/") if filed else square_values.cut(puzzle, raw)
    if KEY in puzzle and left_bare(entry, raw):
        return [""] * entry["length"]
    if KEY in puzzle and "/" in str(raw):
        return [held(p) for p in str(raw).split("/")]
    answer = held(raw)
    if KEY in puzzle and entry.get("length") == 1 and answer:   # one square has no stroke to cut it at (Listener 3415's lowest)
        return [answer]
    return parts(entry) if answer and answer == entry.get("solution") else list(answer)


def single(puzzle, entry):
    """[(square, letter)] of `entry`'s answer, less the squares the puzzle lists: where a crossing answer must agree."""
    full = listed(puzzle)
    return [(c, p) for c, p in zip(cells(entry), parts(entry)) if c not in full]


def faults(puzzle, laid_in):
    """What is wrong with the letters in the squares of a grid, {square: {light: its letters there}}: several from one
    light in a square not listed, or a letter a listed one does not hold."""
    full, out = listed(puzzle), []
    for cell, lights in sorted(laid_in.items()):
        for light, part in sorted(lights.items()):
            if cell not in full:
                if len(part) != 1:
                    out.append(f"cell {cell}: {light} puts {part or 'nothing'} there, and {KEY} does not list the square")
            elif bool(part) != bool(full[cell].get("holds", "")) or Counter(part) - Counter(full[cell].get("holds", "")):
                out.append(f"cell {cell}: {light} puts {part or 'nothing'} there, and {KEY} says it holds "
                           f"{full[cell].get('holds') or 'nothing'}")
    return out


def _lights(puzzle):
    """{square: {light: its letters there, or None while it has no answer}}, the unclued lights included."""
    out, laid_in = {}, rows(puzzle)
    for e in puzzle.get("entries") or []:
        got = laid_in[entry_id(e)]
        for i, c in enumerate(cells(e)):
            out.setdefault(c, {})[entry_id(e)] = got[i] if i < len(got) else None
    for n, light in enumerate(puzzle.get("unclued") or [], 1):
        got = parts(light)
        for i, c in enumerate(light.get("cells") or []):
            out.setdefault((c["x"], c["y"]), {})[f"unclued light {n}"] = got[i] if i < len(got) else None
    return out


def sourced(puzzle):
    """The entry ids whose answer a source gave: the paper, a write-up, or a person reading the print. Never a model's."""
    out = set(provenance.writeup_answers(puzzle))
    if (puzzle.get("solutions") or {}).get("origin") in ("published", "writeup") or "model" in provenance.solution_detail(puzzle):
        out |= set(provenance.printed_answers(puzzle))
    return out - set(provenance.model_answers(puzzle)) | set(provenance.hand_lights(puzzle))


def names_both(words, entries):
    """Whether `words` name each of the lights `entries` ("21 down", "33ac"), or spell each one's answer."""
    said = re.findall(r"[A-Z]+", words.upper().replace("'", "").replace("\u2019", ""))

    def light(e):
        way = {"across": "a(?:c|cross)?", "down": "d(?:n|own)?"}[e["direction"]]
        return re.search(rf"\b{e['number']}\s*-?\s*{way}\b", words, re.I)

    def answer(e):
        return any("".join(said[i:j]) == e["solution"] for i in range(len(said)) for j in range(i + 1, len(said) + 1))
    return all(map(light, entries)) or all(map(answer, entries))


def _slip_fault(puzzle, square, lights):
    """Why the paper's slip `square` does not stand, or None."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    if len(lights) != 2 or not set(lights) <= set(by_id):
        return "a slip is between exactly two entries"
    if any(p is None or len(p) != 1 for p in lights.values()):
        return "a slip needs both entries answered, one letter each"
    if unsourced := sorted(set(lights) - sourced(puzzle)):
        return f"no source gave the answer at {' or '.join(unsourced)}, so it may be ours that is wrong, not the paper's"
    if not names_both(square["slip"]["words"], [by_id[i] for i in lights]):
        return f"the source's words name neither both lights nor both answers of {' and '.join(sorted(lights))}"
    return None


def problems(puzzle):
    """What is wrong with the puzzle's `fullSquares` and `split`s, but for a letter a square does not hold (faults)."""
    entries = puzzle.get("entries") or []
    out = []
    for name, e, length in [(entry_id(e), e, e["length"]) for e in entries] + [
            (f"unclued light {n}", u, len(u["cells"])) for n, u in enumerate(puzzle.get("unclued") or [], 1)]:
        if "split" not in e or square_values.KEY in puzzle:   # (square_values.faults has those)
            continue
        got = e["split"].split("/")
        if KEY not in puzzle:
            out.append(f"{name}: split, but the puzzle has no {KEY}")
        # A row left wholly empty is filed with its strokes and no solution (puzzle_io.puzzle_is_solved).
        if "".join(got) != (e.get("solution") or "") or len(got) != length or all(len(p) == 1 for p in got):
            out.append(f"{name}: split {e['split']!r} is not {e.get('solution')} cut into its {length} squares, "
                       f"one or more with several letters or none")
    if KEY not in puzzle:
        return out
    squares = puzzle[KEY]
    given = arrowed_starts.given(puzzle)      # a star the page prints itself is not one of those its preamble counts
    meant = [s for s in squares if "slip" not in s and not (s.get("empty") and (s["x"], s["y"]) in given)]
    grants = granted(puzzle)
    printed = prefilled(puzzle)
    unsaid = [s for s in meant if (s["x"], s["y"]) not in printed]
    if (unsaid or not squares) and not fill_finds(puzzle):
        out.append(f"{KEY}: no words of the preamble say a square takes several letters (preambleGrants), the page prints none "
                   f"so filled (`printed`), and no slip of the paper's is given")
    for want in counted(puzzle) if meant else ():
        if want != len(meant):
            out.append(f"{KEY}: {len(meant)} squares listed, the preamble says {want}")
    broken = isinstance(puzzle.get("openGrid"), dict) and "fault" in puzzle["openGrid"]     # its full squares are of the grid before the break
    done = answered({**puzzle, "entries": entries})
    if not squares and entries and done and not broken:
        out.append(f"{KEY}: [] is for a puzzle not solved yet; list the squares, or, if every answer is sure and none clash, the preamble "
                   f"does not say that squares take several letters: a person takes that grant off preambleGrants")
    if len(listed(puzzle)) != len(squares):
        out.append(f"{KEY}: a square is listed twice")
    held, laid_in = _lights(puzzle), rows(puzzle)
    if meant and entries and done and (
            why := shapes_unproved(puzzle, {(s["x"], s["y"]): s.get("holds", "") for s in meant})):
        out.append(f"{KEY}: {why}")
    if squares and entries and preamble_grants.haves(puzzle) and done and (
            why := _haves_unproved(puzzle, laid_in, held)):
        out.append(f"{KEY}: {why}")
    if squares and entries and arrow_squares.stated(puzzle) and done and (
            why := arrow_squares.unproved(puzzle, laid_in)):
        out.append(f"{KEY}: {why}")
    if squares and entries and element_symbols.stated(puzzle) and done and (why := element_symbols.unproved(held)):
        out.append(f"{KEY}: {why}")
    if squares and entries and USED_TWICE.search(preamble_grants.stated(puzzle)) and done and (
            why := _used_twice_unproved(puzzle, held)):
        out.append(f"{KEY}: {why}")
    if squares and entries and by_coordinates(puzzle) and done and (
            why := _coordinates_unproved(puzzle, held, {c for c, at in held.items() if len(set(at.values())) > 1 or any(len(p) > 1 for p in at.values())})):
        out.append(f"{KEY}: {why}")
    if squares and entries and done and (
            why := paired_squares.unproved(puzzle, laid_in) if paired_squares.rule(puzzle)
            else paired_squares.halved_unproved(puzzle, held, {(s["x"], s["y"]) for s in squares}) if halved_page(puzzle) else None):
        out.append(f"{KEY}: {why}")
    if squares and entries and UNCHECKED_PHRASE.search(preamble_grants.stated(puzzle)) and done and (
            why := _phrase_unproved(puzzle, laid_in, held)):
        out.append(f"{KEY}: {why}")
    if squares and entries and DIE.search(preamble_grants.stated(puzzle)) and done and (why := _die_unproved(held)):
        out.append(f"{KEY}: {why}")
    for cell, square in listed(puzzle).items():
        lights = held.get(cell)
        why = None
        if ("holds" in square) == ("empty" in square) or {"empty", "slip"} <= set(square):
            why = "a square `holds` letters or is `empty`, and a slip holds them"
        elif not lights:
            why = "no light covers it"
        elif "slip" in square:
            why = _slip_fault(puzzle, square, lights)
        if not why and lights and None not in lights.values():
            given = sum((Counter(p) for p in lights.values()), Counter())
            if len(set(lights.values())) == 1 and len(next(iter(lights.values()))) == 1:
                why = "nothing clashes or is split there"
            elif spare := Counter(square.get("holds", "")) - given:
                why = f"no light uses its {''.join(sorted(spare))}"
        if why:
            out.append(f"{KEY}: ({cell[0]}, {cell[1]}) {square.get('holds') or 'empty'}: {why}")
    return out + faults(puzzle, {c: {k: p for k, p in v.items() if p is not None and k.startswith("unclued")}
                                 for c, v in held.items()})


def granted(puzzle):
    """The items of the preamble's reading that say squares take several letters."""
    return [g for g in puzzle.get("preambleGrants") or [] if preamble_grants.FULL_SQUARES in g["grants"]]


def counted(puzzle):
    """The numbers of full squares that the preamble's reading and its words (paired_squares.TWO_EACH) give."""
    return {g["count"] for g in granted(puzzle) if "count" in g} | ({paired_squares.count(puzzle)} - {None})


def either_order(puzzle):
    """Whether the two letters of a square on a halved page stand in either order: a grant files `halves`, or the preamble says so."""
    return any(g.get("halves") for g in granted(puzzle)) or bool(paired_squares.EITHER_ORDER.search(preamble_grants.stated(puzzle)))


def fill_finds(puzzle):
    """Whether a fill may say which squares hold no letter, or several: the preamble grants it, or the page's lines must
    prove their own paths, and the squares none runs through are then the empty ones (open_grid.crossed_faults), or the
    solver blacks out squares of its rows (`blocksToAdd`), or its squares hold cards, a 10 among them (`sum`), or its
    clues name the squares their answers fill, and the rest may be empty (`cited`), or the solver builds the grid on a larger sheet (`built`), or its walks go round trees (garden_walk)."""
    import garden_walk
    import open_grid    # it imports this module
    return bool(granted(puzzle)) or "openGrid" in puzzle and (
        "blocksToAdd" in puzzle or garden_walk.stated(puzzle) or open_grid.option(puzzle, "built") or open_grid.way_of(puzzle) in (*open_grid.CROSSED, "sum", "cited"))


def _steps(a, b):
    """How far apart two letters stand in the alphabet, Z next to A."""
    return min((ord(a) - ord(b)) % 26, (ord(b) - ord(a)) % 26)


def halves(answer):
    """What `answer` puts in each square with its second half laid over its first, or None: its halves do not pair."""
    n, odd = divmod(len(answer or ""), 2)
    return [a if a == b else a + b for a, b in zip(answer[:n], answer[n:])] if n and not odd else None


def halved_page(puzzle):
    """Whether the page lays each answer's halves one over the other: the preamble says it (HALVED), or a grant files `halves`."""
    return any(g.get("halves") for g in granted(puzzle or {})) or bool(HALVED.search(preamble_grants.stated(puzzle or {})))


def halving(puzzle):
    """The alteration step `halving` as `puzzle` reads it: BASEBALL to BASLEL, B/A/SL/EL, BALL laid over BASE. The two letters of a
    square stand in either order where either_order() says so."""
    either = either_order(puzzle)

    def step(before, after):
        at, laid_ = 0, halves(before)
        for pair in laid_ or ():
            got, at = after[at:at + len(pair)], at + len(pair)
            if got != pair and not (either and sorted(got) == sorted(pair)):
                return False
        return bool(laid_) and at == len(after)
    return step


def _halved(puzzle, laid_in, wholes, counts):
    """Whether the page lays each answer's halves one over the other, and every light holds its own whole answer's so. The
    preamble says it (HALVED), or a person who worked it out filed `halves` on the grant (Listener 3354, "ALL answers share
    a peculiarity, and are to be entered economically"): the two letters of a square then stand in either order, and a
    preamble that gives no count is met by any. One that turns a number of its answers about first (paired_squares.TURNED) has
    just so many that are laid backwards."""
    if not (any(g.get("halves") for g in granted(puzzle)) or counts and HALVED.search(preamble_grants.stated(puzzle))):
        return False
    put = (lambda got: [*map(sorted, got)]) if either_order(puzzle) else list
    backwards, either_way, turned = 0, 0, paired_squares.turned(puzzle)
    for e in puzzle["entries"]:
        whole, got = (wholes or {}).get(entry_id(e)) or "", put(laid_in[entry_id(e)])
        ahead, back = (bool(said) and put(said) == got for said in (halves(whole), halves(whole[::-1])))
        if not ahead and not (back and turned):
            return False
        backwards, either_way = backwards + (not ahead), either_way + (ahead and back)
    return turned is None or backwards <= turned <= backwards + either_way


def _ignored_miscount(puzzle, laid_in, held, squares):
    """Which lights do not clash once for each letter of their clue that no answer uses, as IGNORED has it, or None."""
    used = {ch for parts in laid_in.values() for part in parts for ch in part}
    off = []
    for e in puzzle["entries"]:
        eid = entry_id(e)
        text = str((e.get("clue") or {}).get("text") or "").upper()
        want = sum("A" <= ch <= "Z" and ch not in used for ch in text)
        got = sum(eid in held[c] for c in squares)
        if not text or want != got:
            off.append(f"{eid} clashes {got} times for {want}")
    return (f"the preamble gives each light one clash for each letter of its clue that no answer uses, and "
            f"{', '.join(off)}") if off else None


def _one_or_two_unproved(puzzle, laid_in, held, squares):
    """Why the `squares` of a page that lets any square hold two letters (ONE_OR_TWO) may be a wrong answer's, or None: each
    has to be accounted for by its own lights, and the fill as a whole by the page's letter counts and its crossings."""
    for c in sorted(squares):
        at = held[c]
        ways = {eid.rpartition("-")[2] for eid in at}
        run = max(at.values(), key=len)
        if len(run) > 2 or len(at) != len(ways):
            return f"cell {c} takes {' and '.join(at.values())}, and the preamble gives a square one or two letters"
        if len(at) == 2 and len(run) == 2 and len(set(at.values())) > 1:
            return (f"cell {c} takes {' and '.join(at.values())}: two letters of one answer in a crossed square are proved "
                    f"only by the crossing answer putting the same two there")
    for e in puzzle["entries"]:
        eid, got = entry_id(e), laid_in[entry_id(e)]
        printed = 0 if e.get("group") else sum(enumeration.counts((e.get("clue") or {}).get("enumeration")))
        size, cut = sum(map(len, got)), any(len(p) > 1 for p in got)
        if cut and not printed:
            return f"{eid} is cut, and its clue prints no letter count of its own that says it has more letters than squares"
        if printed and size != printed:
            return f"{eid} has {size} letters, and its clue prints {printed}"
    crossed = [c for c, at in held.items() if len(at) > 1]
    clashed = {c for c in crossed if len(set(held[c].values())) > 1}
    if len(squares) < SAME_STEP:
        return (f"the preamble does not say how many squares there are, and {len(squares)} are too few to tell from a wrong "
                f"answer's: {SAME_STEP} or more are needed")
    if 2 * len(clashed) >= len(crossed):
        return f"{len(clashed)} of the {len(crossed)} crossings disagree: more must agree than do not"
    for eid in sorted({e for c in clashed for e in held[c]}):
        mine = [c for c in crossed if eid in held[c]]
        bad = len(clashed.intersection(mine))
        if bad > SHORT_CLASHES and 2 * (len(mine) - bad) < bad:
            return f"{eid} disagrees at {bad} of its {len(mine)} crossings: that is a wrong answer's mark"
    return None


def _cuts(answer, n):
    """Every way to put `answer`, one letter too long for `n` squares, in them with two letters in one."""
    return [[*answer[:i], answer[i:i + 2], *answer[i + 2:]] for i in range(n)] if len(answer) == n + 1 else []


def _too_long_unproved(puzzle, laid_in, held, wholes):
    """Why the squares of a page that says some answers are one letter too long for their lights (TOO_LONG) may be another
    cut's, or None. Each clue's count says whether its answer is too long, every crossing agrees, and no other way to cut
    the answers has them all agree: so the fill chose neither which are cut nor where, crossed there or not."""
    cut = {}
    for e in puzzle["entries"]:
        eid, got = entry_id(e), laid_in[entry_id(e)]
        answer, whole = "".join(got), (wholes or {}).get(entry_id(e))
        printed = 0 if e.get("group") else sum(enumeration.counts((e.get("clue") or {}).get("enumeration")))
        if printed and printed != len(whole or answer):
            return f"{eid} has {len(whole or answer)} letters, and its clue prints {printed}"
        if len(answer) == len(got):
            continue
        if not printed:
            return f"{eid} is cut, and its clue prints no letter count of its own that says it has more letters than squares"
        if len(answer) != len(got) + 1:
            return f"{eid} has {len(answer)} letters in {len(got)} squares, and the preamble has an answer one letter too long"
        cut[eid] = e
    if clash := sorted(c for c, at in held.items() if len(set(at.values())) > 1):
        return f"cell {clash[0]} takes {' and '.join(held[clash[0]].values())}, which no count explains"
    fixed = {c: part for c, at in held.items() for eid, part in at.items() if eid not in cut}
    order, found = sorted(cut), []

    def lay(k, filled):
        if k == len(order):
            found.append(filled)
            return
        light = cut[order[k]]
        for parts_ in _cuts("".join(laid_in[order[k]]), light["length"]):
            mine = dict(zip(cells(light), parts_))
            if len(found) < 2 and all(filled.get(c, p) == p for c, p in mine.items()):
                lay(k + 1, {**filled, **mine})
    lay(0, fixed)
    if len(found) > 1:
        at = sorted(c for c in held if found[0][c] != found[1][c])
        return f"the crossings let the answers be cut in more ways than one, at cells {at}"
    return None


#: How many ways of cutting its answers _counted_unproved tries before it gives a page up as not proved.
MOST_TRIED = 200_000
#: So with _shown_unproved, whose every step looks at all the answers still to lay: a grid whose crossings settle it takes one for each.
MOST_CUTS = 2_000


def _cut_all(answer, n):
    """Every way to put the letters of `answer` in `n` squares in order, one or more in each."""
    for ends in itertools.combinations(range(1, len(answer)), n - 1):
        yield [answer[a:b] for a, b in itertools.pairwise((0, *ends, len(answer)))]


def _counted_unproved(puzzle, laid_in, held, wholes):
    """Why the squares of a page whose counts alone say that some take several letters (preamble_grants.BY_COUNTS) may be
    another cut's, or None. Each such light's answer has the letters its count says and every other light a letter a
    square, every crossing agrees, and no other way to cut the answers has them all agree with as few full squares: a
    letter too many in two answers is one square both share, before it is two squares that nothing crosses."""
    want, cut = preamble_grants.by_counts(puzzle), {}
    for e in puzzle["entries"]:
        eid, got = entry_id(e), laid_in[entry_id(e)]
        whole = (wholes or {}).get(eid) or "".join(got)
        if eid in want and len(whole) != want[eid]:
            return f"{eid} has {len(whole)} letters, and its clue counts {want[eid]}"
        if eid not in want and any(len(p) > 1 for p in got):
            return f"{eid} is cut, and its count is not over its squares"
        if eid in want:
            cut[eid] = e
    if clash := sorted(c for c, at in held.items() if len(set(at.values())) > 1):
        return f"cell {clash[0]} takes {' and '.join(held[clash[0]].values())}, which no count explains"
    return _cut_otherwise(laid_in, held, cut)


def _cut_otherwise(laid_in, held, cut):
    """That the lights `cut` ({entry id: entry}) can be cut another way, every crossing agreeing and no more squares full, or None."""
    mine = {c: next(iter(at.values())) for c, at in held.items()}
    fixed = {c: part for c, at in held.items() for eid, part in at.items() if eid not in cut}
    most, other, tried = sum(len(p) > 1 for p in mine.values()), None, 0

    def lay(left, filled):
        nonlocal other, tried
        if not left:
            other = filled if filled != mine else other
            return
        eid = max(left, key=lambda i: (sum(c in filled for c in cells(cut[i])), i))
        for way in _cut_all("".join(laid_in[eid]), cut[eid]["length"]):
            tried += 1
            if other or tried > MOST_TRIED:
                return
            laid_ = dict(zip(cells(cut[eid]), way))
            if any(filled.get(c, p) != p for c, p in laid_.items()):
                continue
            now = {**filled, **laid_}
            if sum(len(p) > 1 for p in now.values()) <= most:
                lay(left - {eid}, now)
    lay(frozenset(cut), fixed)
    if other:
        return (f"the answers can be cut another way with every crossing agreeing and no more than your {most} full squares, at cells "
                f"{sorted(c for c in held if mine[c] != other[c])}")
    return f"more than {MOST_TRIED} ways to cut the answers were tried" if tried > MOST_TRIED else None


#: A page that lets some squares hold two letters, never says how many, and prints what the letters of its unclued lights that no
#: other answer checks make: ... their unchecked letters form the phrase: "EACH HAS SAFE DEFINITION" SUGGESTED TOAD (Listener 3505).
UNCHECKED_PHRASE = re.compile(r"\bunclued lights\b.*\btheir unchecked letters form the phrase:? (?P<phrase>[^a-z]+)$", re.S)


def _unclued(puzzle):
    return {entry_id(e) for e in puzzle["entries"] if not (e.get("clue") or {}).get("text")}


def _phrase_unproved(puzzle, laid_in, held):
    """Why the squares of an UNCHECKED_PHRASE page are not proved, or None. Both answers put the same letters in every square they
    share, the letters of the unclued lights that nothing crosses are the printed phrase's, each as often, and no answer can be cut
    another way with every crossing agreeing and no more squares full. So a full square that is crossed is checked by both its
    letters, one that is not is in the phrase or could be nowhere else, and the fill chose none of them."""
    if clash := sorted(c for c, at in held.items() if len(set(at.values())) > 1):
        return f"cell {clash[0]} takes {' and '.join(held[clash[0]].values())}, and the preamble has two answers never clash"
    if many := sorted(c for c, at in held.items() if len(next(iter(at.values()))) > 2):
        return f"cell {many[0]} takes {next(iter(held[many[0]].values()))}, and the preamble lets a square hold two letters"
    want = Counter(re.sub(r"[^A-Z]", "", UNCHECKED_PHRASE.search(preamble_grants.stated(puzzle))["phrase"]))
    unclued = _unclued(puzzle)
    got = Counter("".join(part for at in held.values() if len(at) == 1 for eid, part in at.items() if eid in unclued))
    if got != want:
        return (f"the unchecked letters of the unclued lights are not the printed phrase's: {''.join(sorted((got - want).elements())) or 'none'} "
                f"too many, {''.join(sorted((want - got).elements())) or 'none'} missing")
    return _cut_otherwise(laid_in, held, {entry_id(e): e for e in puzzle["entries"] if any(len(p) > 1 for p in laid_in[entry_id(e)])})


def _shown_unproved(puzzle, laid_in, held, squares):
    """Why the squares of a page that says only that its entry method affects squares, each of them checked (preamble_grants.SHOWN_BY_ENTRY),
    may be another cut's, or None. Every crossing agrees, each full square is crossed, SAME_STEP squares or more are full, in as many
    answers, and there is no other way at all to put the same answers in their lights, with no more letters to a square and one in each
    unchecked one, that has every crossing agree. So the fill chose none of the squares: its answers did."""
    if clash := sorted(c for c, at in held.items() if len(set(at.values())) > 1):
        return f"cell {clash[0]} takes {' and '.join(held[clash[0]].values())}, and the preamble speaks of no clash"
    if alone := sorted(c for c in squares if len(held[c]) < 2):
        return f"cell {alone[0]} is full and no answer crosses there: the preamble says every such square is checked"
    lights, cut = {entry_id(e): cells(e) for e in puzzle["entries"]}, set()
    for e in puzzle["entries"]:
        eid, got = entry_id(e), laid_in[entry_id(e)]
        printed = 0 if e.get("group") else sum(enumeration.counts((e.get("clue") or {}).get("enumeration")))
        if printed and printed not in (len(got), sum(map(len, got))):
            return f"{eid} has {sum(map(len, got))} letters, and its clue prints {printed}"
        cut |= {eid} if any(len(p) > 1 for p in got) else set()
    if min(len(squares), len(cut)) < SAME_STEP:
        return f"{len(squares)} squares in {len(cut)} answers are too few to tell from a wrong answer's: {SAME_STEP} of each are needed"
    mine, most = {c: next(iter(at.values())) for c, at in held.items()}, max(len(p) for at in held.values() for p in at.values())
    other, tried = None, 0

    def ways(rest, squares_, filled):
        """Every way to put the letters `rest` in `squares_`, past what is `filled`."""
        if not squares_ or not len(squares_) <= len(rest) <= most * len(squares_):
            return [] if squares_ or rest else [[]]
        c, left = squares_[0], squares_[1:]
        sizes = [len(filled[c])] if c in filled else range(1, 1 + (most if len(held[c]) > 1 else 1))
        return [[rest[:n], *way] for n in sizes if n <= len(rest) and filled.get(c, rest[:n]) == rest[:n] for way in ways(rest[n:], left, filled)]

    def lay(todo, filled):
        nonlocal other, tried
        tried += 1
        if other or tried > MOST_CUTS:
            return
        if not todo:
            other = filled if filled != mine else None
            return
        found = {eid: ways("".join(laid_in[eid]), lights[eid], filled) for eid in todo}
        eid = min(sorted(todo), key=lambda i: len(found[i]))
        for way in found[eid]:
            lay(todo - {eid}, {**filled, **dict(zip(lights[eid], way))})
    lay(frozenset(lights), {})
    if other:
        return f"the crossings let the answers be cut in more ways than one, at cells {sorted(c for c in held if mine[c] != other[c])}"
    return f"more than {MOST_CUTS} ways to cut the answers were tried" if tried > MOST_CUTS else None


@functools.cache
def _words():
    """The words of tools/data/lexicon.tsv."""
    text = (Path(__file__).resolve().parent / "data" / "lexicon.tsv").read_text(encoding="utf-8")
    return frozenset(line.split("\t", 1)[0] for line in text.splitlines())


def _haves_unproved(puzzle, laid_in, held):
    """Why the squares of a page that counts the answers with a group of letters to a square (preamble_grants.HAVES) are not proved, or
    None: one group alone is ever put in a square, wherever an answer has it; every crossing agrees; and as many answers have it,
    and have it not, as the preamble says. The fill then chose no cut: the group settles them all."""
    runs = {part for got in laid_in.values() for part in got if len(part) > 1}
    if len(runs) != 1:
        return f"the haves put {' and '.join(sorted(runs)) or 'no group of letters'} in a square, and the preamble speaks of one adjustment"
    if clash := sorted(c for c, at in held.items() if len(set(at.values())) > 1):
        return f"cell {clash[0]} takes {' and '.join(held[clash[0]].values())}"
    run = next(iter(runs))
    if split := sorted(eid for eid, got in laid_in.items() if "".join(got).count(run) != got.count(run)):
        return f"{', '.join(split)} has {run} in two squares, where another answer has it in one"
    have = sum(run in got for got in laid_in.values())
    said = preamble_grants.haves(puzzle)
    return None if (have, len(laid_in) - have) == said else (
        f"{have} answers have {run} and {len(laid_in) - have} have not, and the preamble says {said[0]} and {said[1]}")


def _die_unproved(held):
    """Why the squares of a page whose solver makes a die of its grid (DIE) are not its six faces, or None: the crossings agree, and the
    squares of several letters hold ONE to SIX, each of them once."""
    if clash := sorted(c for c, at in held.items() if len(set(at.values())) > 1):
        return f"the answers put different letters in {clash}"
    there = sorted(part for at in held.values() for part in set(at.values()) if len(part) > 1)
    return None if there == sorted(DIE_FACES) else f"the squares of several letters hold {', '.join(there)}, not ONE to SIX, each once"


def _three_ways_unproved(counts, laid_in, held, squares):
    """Why the one square of a page that has a solution read there three ways (THREE_WAYS) is not proved, or None: it is one
    square, each light through it is a word with its one letter, the other and both, and cut nowhere else is it so."""
    if len(squares) != 1 or counts - {1}:
        return f"the fill makes {len(squares)}, and the preamble says one"
    at = held[next(iter(squares))]
    for eid, part in at.items():
        got = laid_in[eid]

        def read(cut):
            i = next(i for i, p in enumerate(cut) if len(p) == 2)
            return [w for p in (cut[i][0], cut[i][1], cut[i]) if (w := "".join([*cut[:i], p, *cut[i + 1:]])) not in _words()]
        if len(part) != 2 or part != next(iter(at.values())):
            return f"{eid} puts {part} there, not the two letters of the preamble"
        if bad := read(got):
            return f"{eid} read with one letter, the other and both gives {', '.join(bad)}, no word we know"
        if sum(not read(cut) for cut in _cuts("".join(got), len(got))) > 1:
            return f"{eid} gives three words cut in another place too"
    return None


def one_pair(pairs):
    """The two letters that nearly all of `pairs`, the letters that clash in each square, are: SAME_STEP squares or more and three
    in four of them. None: they are of all sorts. (Listener 3569: twenty squares, each R against M.)"""
    said = Counter(frozenset(p) for p in pairs)
    pair, n = said.most_common(1)[0] if said else (None, 0)
    return pair if len(pair or ()) == 2 and n >= SAME_STEP and 4 * n >= 3 * said.total() else None


def unchecked(puzzle):
    """The listed squares whose clash says nothing of the letters there. Where every square of the list holds the same two letters
    (one_pair), the one answer's letter does tell the other's."""
    full = listed(puzzle)
    holds = [s.get("holds", "") for s in full.values()]
    pair = one_pair(holds)
    return set() if pair and all(len(h) == 2 and set(h) == pair for h in holds) else set(full)


#: A page whose split squares take two letters of one answer and one of the other, the way each is split saying which
#: (Listener 2840, "Spoiled for Choice II"). Each clue counts its answer's letters, not its squares.
USED_TWICE = re.compile(r"\ba horizontally split square is used once and a vertically split square twice for across lights, and a horizontally "
                        r"split square twice and a vertically split square once for down lights\b"
                        # the same, said by halves (Listener 3761)
                        r"|\bacross entries use both halves of the vertically split squares and either the top or bottom half of the "
                        r"horizontally split squares, whereas down entries use both halves of the horizontally split squares and either "
                        r"the left[- ]hand or right[- ]hand half of the vertically split squares\b", re.I)


def _used_twice_unproved(puzzle, held):
    """Why the squares of a USED_TWICE page are not proved by `held` ({square: {entry id: its letters there}}), or None. The page
    prints the stroke of each split square (`marked`), so how many letters each answer has there is the page's word and never the
    fill's: "-" is one across and two down, "|" the other way about. The one letter is of the two, for every square that is
    crossed, and every split square is: a wrong letter shows at each, as at a crossing of an ordinary grid but for the choice of two."""
    strokes = {(m["x"], m["y"]): m["stroke"] for m in puzzle.get("marked") or [] if m.get("split") and "stroke" in m}
    for c, at in sorted(held.items(), key=lambda pair: pair[0][::-1]):
        across, down = ([part for eid, part in at.items() if eid.endswith(way)] for way in ("-across", "-down"))
        if c not in strokes:
            if len({*across, *down}) != 1 or len((across or down)[0]) != 1:
                return f"cell {c} takes {' and '.join(at.values())}, and the page prints it whole"
            continue
        if len(across) != 1 or len(down) != 1:
            return f"cell {c} is split and no answer crosses there to show its letters"
        want = (1, 2) if strokes[c] == "-" else (2, 1)
        if (len(across[0]), len(down[0])) != want:
            return f"cell {c}, split {strokes[c]!r}, has {want[0]} of the across answer's letters and {want[1]} of the down's, not {across[0]} and {down[0]}"
        one, two = sorted((across[0], down[0]), key=len)
        if one not in two:
            return f"cell {c}: {one} is neither of the letters {two} its other answer puts there"
    if missing := set(strokes) - set(held):
        return f"cell {min(missing)} is split and holds no letter"
    return None


def _dots_unnumbered(counts, held, squares):
    """Why the clashes of a page that numbers them by how far apart their two letters stand (preamble_grants.DOTTED_CLASHES)
    are not as many as it says, numbered 1, 2, 3 ... each once, or None. That order proves every clash at once, however many
    one answer has: wrong letters would have to make each number of the row, and none twice."""
    if counts != {len(squares)} or any(len(held[c]) != 2 or any(len(part) != 1 for part in held[c].values()) for c in squares):
        return f"the fill has {len(squares)} clashes, and the preamble says {' and '.join(map(str, sorted(counts)))}, each of two letters"
    apart = sorted(abs(ord(a) - ord(b)) for a, b in (held[c].values() for c in squares))
    return None if apart == list(range(1, len(squares) + 1)) else (
        f"the clashing letters stand {', '.join(map(str, apart))} apart, and the preamble numbers the squares by that, each number once")


def by_coordinates(puzzle):
    """Whether the preamble has the two letters of a clash name its square's column and row (preamble_grants.COORDINATES)."""
    return any(g.get("coordinates") for g in granted(puzzle))


def _coordinates_unproved(puzzle, held, squares):
    """Why the `squares` of a page that names them by coordinates are not proved by `held` ({square: {entry id: its letters
    there}}), or None. The names are the one across light and the one down light that nothing crosses and no clue leads to, and
    between them they have each letter of the alphabet once. Every clash is the letter over its column and the letter beside its row,
    so a wrong letter at any crossing would have to be one of those two, its crossing answer putting the other. The clashes
    must also say which name is whose: a clash alone in both its column and its row could have its two names the other way
    about, and two columns or rows without a clash could change theirs; one is the letter left over."""
    index = {}
    for way in ("across", "down"):
        bare = [e for e in puzzle["entries"] if e["direction"] == way and e.get("uncrossed")
                and not any((e.get("clue") or {}).get(k) for k in ("text", "lines"))]
        if len(bare) != 1:
            return f"the preamble has one indexing row and one column, and {len(bare)} {way} lights have no clue and no crossing"
        index[way] = {c: held[c][entry_id(bare[0])] for c in cells(bare[0])}
    over = {x: letter for (x, _), letter in index["across"].items()}
    beside = {y: letter for (_, y), letter in index["down"].items()}
    if sorted([*over.values(), *beside.values()]) != [chr(c) for c in range(ord("A"), ord("Z") + 1)]:
        return f"the indexing row {''.join(over.values())} and column {''.join(beside.values())} are not the 26 letters of the alphabet, each once"
    for c in sorted(squares, key=lambda c: c[::-1]):
        at, names = held[c], (over.get(c[0]), beside.get(c[1]))
        if len(at) != 2 or None in names or sorted(at.values()) != sorted(names):
            return f"cell {c} takes {' and '.join(at.values())}, and its column and row are {names[0]} and {names[1]}"
    xs, ys = [x for x, _ in squares], [y for _, y in squares]
    if alone := [c for c in sorted(squares) if xs.count(c[0]) == ys.count(c[1]) == 1]:
        return f"cell {alone[0]} is the only clash of its column and of its row, so which of its letters names which is not shown"
    unshown = [f"column {x}" for x in over if x not in xs] + [f"row {y}" for y in beside if y not in ys]
    if len(unshown) > 1:
        return f"no clash shows the letters of {' and '.join(unshown)}"
    return None


def _unproved(counts, held, squares, by_light=None):
    """Why the `squares` of `held` ({square: {entry id: its letters there}}) may be a wrong answer's, or None.
    `by_light`: asked of a page that counts each light's clashes, why the fill's are others, or None."""
    runs = {c for c in squares if any(len(p) > 1 for p in held[c].values())}
    for c in sorted(squares):
        at = held[c]
        if len(at) != 2 or len({eid.rpartition("-")[2] for eid in at}) != 2:
            return f"cell {c} is not where one across and one down answer cross"
        if c in runs and len(set(at.values())) > 1:
            return (f"cell {c} takes {' and '.join(at.values())}: where an answer is cut is the fill's own choice, so "
                    f"several letters in a square are proved only by the crossing answer putting the same ones there")
    if counts:
        if counts != {len(squares)}:
            return f"the fill makes {len(squares)}, the preamble says {' and '.join(map(str, sorted(counts)))}"
        clash = {c: set(held[c].values()) for c in squares - runs}
        if (pair := one_pair(clash.values())) and (odd := [c for c in sorted(clash) if clash[c] != pair]):
            return (f"the other clashes are all {' against '.join(sorted(pair))}, and cell {odd[0]} takes "
                    f"{' and '.join(held[odd[0]].values())}: that is a wrong answer's mark")
        for eid in sorted({e for c in squares for e in held[c]}):
            mine = [c for c, at in held.items() if eid in at and len(at) > 1]
            clashes = sum(len(set(held[c].values())) > 1 for c in mine)
            if 2 * (len(mine) - clashes) < clashes:
                return f"{eid} disagrees at {clashes} of its {len(mine)} crossings: that is a wrong answer's mark"
        return None
    clashing = squares - runs
    if not clashing:
        return None
    if by_light:
        return by_light()
    if (len(clashing) < SAME_STEP or len({_steps(*held[c].values()) for c in clashing}) > 1
            or set.intersection(*(set(held[c]) for c in clashing))):
        return (f"the preamble does not say how many squares there are, and the {len(clashing)} clashes are not "
                f"{SAME_STEP} or more, in several answers, whose two letters all stand the same steps apart in the alphabet")
    return None


def shapes_unproved(puzzle, squares):
    """Why `squares` {square: what it holds, "" empty} are not the empty shapes a grant counts (`shapes`), or None: as many
    groups of squares joined side to side as it says, all of one size, no two one shape however turned, and no square of
    several letters. None too where no grant counts shapes."""
    many = next((g["shapes"] for g in granted(puzzle) if "shapes" in g), None)
    if many is None:
        return None
    if any(squares.values()):
        return "the preamble counts empty shapes, and a square here takes several letters"
    left, groups = set(squares), []
    while left:
        group = [left.pop()]
        for x, y in group:      # grows as it is read
            for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if near in left:
                    left.remove(near)
                    group.append(near)
        groups.append(group)

    def shape(group):
        turned = []
        for a, b, c, d in ((1, 0, 0, 1), (0, -1, 1, 0), (-1, 0, 0, -1), (0, 1, -1, 0),
                           (-1, 0, 0, 1), (0, 1, 1, 0), (1, 0, 0, -1), (0, -1, -1, 0)):
            at = [(a * x + b * y, c * x + d * y) for x, y in group]
            left_, top = min(x for x, _ in at), min(y for _, y in at)
            turned.append(tuple(sorted((x - left_, y - top) for x, y in at)))
        return min(turned)
    sizes = sorted(len(g) for g in groups)
    if len(groups) == many and len(set(sizes)) == 1 and len({shape(g) for g in groups}) == many:
        return None
    return (f"the preamble has {many} empty shapes of equal size, all different, and the empty squares make "
            f"{len(groups)}, of {', '.join(map(str, sizes))} squares" + (", two of one shape" if len({shape(g) for g in groups}) < len(groups) else ""))


def _left_empty(puzzle, laid_in):
    """worked_out for an `openGrid`, whose entries are its rows and cross nothing: the squares the fill leaves empty
    (Listener 3500), the pockets, whose squares take three letters and the cards numbered 10. They are the setter's where every clue line reads in the grid
    past them, which open_grid.faults asks of every solved one. A square takes several letters only on a page whose lines are
    read square by square (open_grid.LINED), where one has to run through it (laid_faults), on a page with a
    clash in each row, which one line runs through each way (open_grid.row_clash_faults), on one that counts its clashes, held
    the same (open_grid.clash_faults), on one whose stated paths conflict in a counted number (open_grid.conflicts),
    on one whose lines take parts of them (open_grid.split_faults), on one that puts a point such as NE in one (open_grid.turns_faults), on one filled twice (open_grid.two_fill_faults), or on a `string` page, where lines have to both ways (pairs_unread); else no crossing would show it."""
    import open_grid    # it imports this module
    laid = [(c, part) for e in puzzle["entries"] for c, part in zip(cells(e), laid_in.get(entry_id(e)) or [])]
    if len(laid) != sum(e["length"] for e in puzzle["entries"]) or not any(part for _, part in laid):
        return [], None     # not complete: that is said of the row itself
    shown = (open_grid.way_of(puzzle) in (*open_grid.LINED, "string", "turns") or open_grid.clashes_shown(puzzle) or open_grid.conflicts(puzzle)
             or open_grid.takes_parts(puzzle) or open_grid.two_fills(puzzle)) and granted(puzzle)
    if full := sorted(c for c, part in laid if not shown and len(part) > 1 and not (len(part) == 3 and c in open_grid.pockets(puzzle))
                      and not (open_grid.way_of(puzzle) == "sum" and part in open_grid.CARDS)):
        return [], f"cell {full[0]} takes several letters, and no light crosses a row of this page to show it"
    if BLANK_IN_EACH.search(preamble_grants.stated(puzzle)) and (
            full := [entry_id(e) for e in puzzle["entries"] if all(laid_in[entry_id(e)])]):
        return [], f"the preamble has blank squares in every row, and {', '.join(full)} has none"
    if why := shapes_unproved(puzzle, {c: part for c, part in laid if len(part) != 1}):
        return [], why
    return [{"x": x, "y": y, **({"holds": part} if part else {"empty": True})}
            for (x, y), part in sorted(laid, key=lambda at: at[0][::-1]) if len(part) != 1], None


def worked_out(puzzle, laid_in, defined=None, wholes=None):
    """(the `fullSquares` a complete fill proves, why it proves none). ([], None) when the preamble grants none, the
    puzzle lists its squares already, or nothing clashes. `laid_in`: entry id -> what its answer puts in each square
    (laid). `defined`: the entry ids whose definition the fill gives; None: not asked, the answers are filed.
    `wholes`: entry id -> the whole answer an altered light was made from.

    A wrong answer clashes too, so the clash and the grant together prove nothing: some fact the fill did not choose
    must agree with it. Every light is answered, every clashing answer has its definition, every other crossing agrees,
    each square is where one across and one down answer cross, and then either:

      * the preamble COUNTS the squares and the fill makes exactly that many. One wrong answer adds its own clashes to
        the setter's, so the count is passed; it fits only by clashing just as often as the right one, which leaves the
        odds of an ordinary grid but for the setter's own squares, which check nothing. Several wrong answers fit only
        if they hide as many clashes as they make, so none may look wrong by itself: an answer with more than two
        clashes for each agreement is refused (listener-3725's BLET, right, has two for one). So is a clash of other letters
        where nearly all are of one pair (one_pair).
      * it does not count them, but at least SAME_STEP clashes, not all one answer's, ALL stand the same steps apart
        in the alphabet (Listener 3660: neighbours, "don't always quite agree"). A wrong letter does so 8 times in
        100, where it agrees by chance 6 in 100, so each crossing still checks its answers about as well as ever.
      * or the preamble gives each light its own number of clashes, one for each letter of its clue that no answer uses
        (IGNORED), and every light has just that many. Each light is then a check of its own, clue text against grid.
      * or the page itself prints which squares are split in halves (`marked`, `split`), and every clash is in one of them.
      * or the preamble lets any square hold two letters and gives no count (ONE_OR_TWO, Listener 3781), and every full
        square is accounted for by its own lights (_one_or_two_unproved): a letter from each of the two that cross
        there, or two letters of a light that nothing crosses there. Each answer has just as many letters as its clue
        prints, so a light is cut only where the page says so; six squares or more are full, more crossings agree than
        clash, and no answer but a short one clashes nearly everywhere. This is the weakest of these proofs: an answer
        wrong in one letter passes it, and where in its light an answer is cut is the fill's word. The hints, which
        must build every answer from its clue, are what then tells a wrong letter.
      * or nothing clashes at all: both answers put the same several letters in the square.
      * or the page prints the phrase its unclued lights' unchecked letters make (UNCHECKED_PHRASE): they do, letter for letter, no
        square clashes, and no answer can be cut another way (_phrase_unproved).
      * or the page prints which way each square is split, and says which way gives the across answer two letters and the down
        answer one (USED_TWICE): the one is always of the two (_used_twice_unproved).
      * or the preamble has the two letters of a clash name its square's column and row (`coordinates` on the grant): each does, by
        the 26 letters of an indexing row and column, and the clashes say which name is whose (_coordinates_unproved).
      * or the page halves every answer (HALVED) and counts the squares: which squares are full follows from the whole
        answers, so the fill chose no cut, crossed or not. The crossings all agree and the count is met. A page that says
        it only as a puzzle has `halves` on its grant, filed by a person, and may give no count (_halved).

      * or the preamble says some answers are one letter too long for their lights (TOO_LONG): the clue counts say which,
        and no other way to cut them has every crossing agree (_too_long_unproved).
      * or the preamble says only that the way answers go in affects squares, all of them checked (preamble_grants.SHOWN_BY_ENTRY): the
        answers can be cut in no other way at all with every crossing agreeing (_shown_unproved).
      * or no words say so and the page's printed counts do, over some lights' squares (preamble_grants.BY_COUNTS): the same
        proof, for any number of letters too many (_counted_unproved).
      * or the preamble enters the points of the compass as arrows, another letter across than down (arrow_squares): every crossing is
        one arrow or one letter, and the answers can be cut in no other way.
      * or it puts the symbol of an element in every square and each of the 92 somewhere (element_symbols).
      * or it has the solver make a die of the grid (DIE): the squares hold ONE to SIX, each once (_die_unproved).
      * or the preamble has clashing letters give way to numbers (clash_numbers): every square is worked out from whole answers.
      * or it counts the answers that have a group of letters which takes one square (preamble_grants.HAVES), and just those do
        (_haves_unproved).
      * or it has one square that gives a solution with either of its letters and with both (THREE_WAYS), and the light there
        does (_three_ways_unproved). Such a light may print no definition: its three words are asked instead.

    A page whose answers lose a letter and go in with blank squares has a proof of its own (left_blank).
    A page whose bars the solver finds (`openGrid`) lists instead the squares its fill leaves empty (_left_empty).

      * or it says how the two answers that cross in a square share its letters (paired_squares): they do, and no answer can be cut
        another way.

    With neither (Beelzebub 1190, "Where letters clash, enter both") an answer wrong in one letter looks just like
    the setter's clash, and a person files the squares. So too where the two answers put different runs in a square
    (Listener 4291, LACK across B): the fill cuts an answer where it likes, and a wrong one that is too long
    can be cut to agree everywhere else."""
    grants = granted(puzzle)
    if not fill_finds(puzzle) or puzzle.get(KEY):
        return [], None
    entries = puzzle["entries"]
    if "openGrid" in puzzle:
        return _left_empty(puzzle, laid_in)
    import left_blank    # it reads the preamble as this module does
    if left_blank.words_of(puzzle):
        if not all(laid_in.get(entry_id(e)) for e in entries):
            return [], None     # not complete: that is said of the light itself
        if not (why := left_blank.unproved(puzzle, laid_in, wholes)) and defined is not None and (
                bare := sorted({entry_id(e) for e in entries} - set(defined))):
            why = f"no definition is given for {', '.join(bare)}"
        return ([], why) if why else ([{"x": x, "y": y, "empty": True} for x, y in sorted(
            {c for e in entries for c, part in zip(cells(e), laid_in[entry_id(e)]) if not part}, key=lambda c: c[::-1])], None)
    held = {}
    for e in entries:
        got = laid_in.get(entry_id(e)) or []
        if len(got) != e["length"] or not all(got):
            return [], None     # not complete: that is said of the light itself
        for c, part in zip(cells(e), got):
            if held.setdefault(c, {}).setdefault(entry_id(e), part) != part:
                return [], None
    squares = {c for c, at in held.items() if len(set(at.values())) > 1 or any(len(p) > 1 for p in at.values())}
    if not squares:
        return [], None
    counts = counted(puzzle)
    # Two answers put the same letters in a square in either order (_halved) or agree to the letter.
    filed = halved_page(puzzle) and either_order(puzzle)
    paired = paired_squares.rule(puzzle)
    if filed:
        held = {c: dict.fromkeys(at, next(iter(at.values()))) if len({"".join(sorted(p)) for p in at.values()}) == 1 else at
                for c, at in held.items()}
    agreed = all(len(set(at.values())) == 1 for at in held.values())
    split = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("split")}
    halved = agreed and counts in (set(), {len(squares)}) and _halved(puzzle, laid_in, wholes, counts)
    says = preamble_grants.stated(puzzle)
    three_ways = bool(THREE_WAYS.search(says))
    used_twice = bool(USED_TWICE.search(says))
    import clash_numbers    # it imports this module
    numbered = clash_numbers.stated(puzzle)     # each square of two digits is worked out from the answers that cross there
    why = (arrow_squares.unproved(puzzle, laid_in) if arrow_squares.stated(puzzle)
           else element_symbols.unproved(held) if element_symbols.stated(puzzle)
           else _die_unproved(held) if DIE.search(says)
           else _used_twice_unproved(puzzle, held) if used_twice
           else _coordinates_unproved(puzzle, held, squares) if by_coordinates(puzzle)
           else paired_squares.unproved(puzzle, laid_in) if paired
           else _phrase_unproved(puzzle, laid_in, held) if not counts and UNCHECKED_PHRASE.search(says)
           else "; ".join(clash_numbers.faults(puzzle, laid_in, wholes)) or None if numbered else paired_squares.halved_unproved(puzzle, held, squares) if halved else _three_ways_unproved(counts, laid_in, held, squares) if three_ways
           else _haves_unproved(puzzle, {entry_id(e): laid_in[entry_id(e)] for e in entries}, held) if preamble_grants.haves(puzzle)
           else _counted_unproved(puzzle, laid_in, held, wholes) if preamble_grants.by_counts(puzzle) and len(grants) == 1
           else _too_long_unproved(puzzle, laid_in, held, wholes) if not counts and TOO_LONG.search(says)
           else _shown_unproved(puzzle, laid_in, held, squares) if not counts and preamble_grants.shown_by_entry(puzzle)
           else "the preamble says each answer's second half is laid over its first, and some answer is "
           "not laid so, crosses other letters, or makes another number of full squares" if filed
           else f"the answers clash at {sorted(squares - split)}, which the page does not print split" if split and squares - split
           else _unproved(set(), held, squares, lambda: None) if split
           else _one_or_two_unproved(puzzle, laid_in, held, squares) if not counts and ONE_OR_TWO.search(says)
           else _dots_unnumbered(counts, held, squares) if preamble_grants.DOTTED_CLASHES.search(says)
           else _unproved(counts, held, squares, (lambda: _ignored_miscount(puzzle, laid_in, held, squares))
                          if IGNORED.search(says) else None))
    if not why and NOT_UNCLUED.search(says) and (sure := sorted(
            {entry_id(e) for e in entries if not (e.get("clue") or {}).get("text")} & {eid for c in squares for eid in held[c]})):
        why = f"the preamble says no unclued answer clashes, and {', '.join(sure)} does"
    # The printed phrase stands in for the definitions of the lights whose letters make it: they have no clue to take one from.
    by_phrase = _unclued(puzzle) if not counts and UNCHECKED_PHRASE.search(says) else set()
    if not why and defined is not None and not three_ways and (bare := sorted({e for c in squares for e in held[c]} - set(defined) - by_phrase)):
        why = f"no definition is given for {', '.join(bare)}"
    if why:
        return [], why
    if used_twice or paired:      # the two letters, in the order the answer that has both puts them
        return [{"x": x, "y": y, "holds": max(held[x, y].values(), key=len)} for x, y in sorted(squares, key=lambda c: c[::-1])], None
    return [{"x": x, "y": y, "holds": "".join(dict.fromkeys(held[x, y][eid] for eid in sorted(held[x, y], key=lambda i: i.endswith("-down"))))}
            for x, y in sorted(squares, key=lambda c: (c[1], c[0]))], None


def filed_by_fill(was, now):
    """Whether the squares `now` lists are the ones its own answers prove, on a puzzle `was` that listed none: a solve
    filed them (apply_solution). Anything else is a list somebody wrote."""
    return (not was.get(KEY) and bool(now.get(KEY)) and was.get("preambleGrants") == now.get("preambleGrants")
            and worked_out({**now, KEY: []}, rows(now),
                           wholes={entry_id(e): (e.get("alteration") or {}).get("from") for e in now["entries"]})[0] == now[KEY])


def carry(old, puzzle):
    """Keep the squares and splits of the file `old` on `puzzle`, a writer's fresh copy of the same grid, and give `[]`
    to an unsolved puzzle whose preamble was read as filling squares. A slip whose two answers now agree goes."""
    def lights(p):
        return {(entry_id(e), *cells(e)) for e in p.get("entries") or []}
    if old is not None and KEY in old and lights(old) == lights(puzzle):
        if KEY not in puzzle:
            now = _lights(puzzle)
            puzzle[KEY] = [s for s in old[KEY] if "slip" not in s or len(set(now[s["x"], s["y"]].values())) > 1]
            if old[KEY] and not puzzle[KEY]:
                del puzzle[KEY]
        was = {entry_id(e): e for e in old["entries"] if "split" in e}
        for e in puzzle["entries"]:
            if (o := was.get(entry_id(e))) and o.get("solution") == e.get("solution"):
                e.setdefault("split", o["split"])
    grants = granted(puzzle)
    if grants and KEY not in puzzle and not answered(puzzle):
        puzzle[KEY] = []
    elif not grants and puzzle.get(KEY) == []:
        del puzzle[KEY]
