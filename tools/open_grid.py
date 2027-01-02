"""The `openGrid` puzzles (docs/PUZZLE_FORMAT.md): the page prints where an answer starts, or less, and leaves the way it
runs to the solver, so no light can be filed. The entries are the rows of squares, which hold the letters and carry no
clue, and every clue is a line of `offGrid` that no entry names. `way`, where the page says it or a solve proves it, is
how a line reads from the square its label is printed in (a letter after the number only tells its clues apart), and a solved line is held to
it. A `plain` one (an Azed "Carte Blanche") prints a diagram with no number, for answers that run across or down as
their list's heading says; an `either` one's list does not say which way (Listener 3482); a `string` one joins each row on to
the next, and each column (Listener 3042); a `cyclic` one's rows and columns are rings of words (cyclic_faults), and a `dial`
one's rows are the discs of a lock (dial_faults). An `edge` one's lines are named by the row or column they fill, one or
several to each (edge_faults), and on a `sum` one a line's label is the squares whose cards add up to its word (sum_faults).
On a `value` one an answer goes in as the one letter its numbers work out to (value_letter). On a `heading` one a line runs
right or down, as its list is headed, and only where it stops is left open (laid_faults). On a `centred` one an answer fills the
block about its letter in any order (centred_faults). On a `joined` one a line's label names the lights its answer is cut into
(barred_lights.joined_faults), and on a `spans` one the light or lights it is
entered in, with one count for them all (barred_lights.spans_faults).

On a page of CROSSED the solver chooses each line's path, among those the page's own rule allows (layings) or one the
fill states square by square (`path`), so agreeing with the grid proves nothing by itself: unproved() weighs the letters
that two lines share against the choices made."""
import functools
import re
from collections import Counter
from itertools import groupby, permutations, product
from math import atan2, comb, dist, factorial, gcd, isqrt, log2, pi, prod, sqrt
from operator import add, mul

import barred_lights
import arrowed_starts
import batched_rows
import built_grid
import entry_instructions
import enumeration
import full_squares
import clumped_print
import garden_walk
import grid_parts
import handed_turns
import hexameters
import index_marks
import chess_lights
import cuboid
import kept_letters
import knight_tours
import label_squares
import lettered_sums
import page_rules
import stowaways
import preamble_grants
import unclued_counts
from unclued_counts import COUNT, NUMBER_WORDS, number
from full_squares import parts
import groups
from groups import cells, off_grid, square_named
import ring_lights
import source_rows
import tennis_points
import tiles

#: The step (x, y) to each touching square.
STEPS = [(dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
#: What an `aslant` page (Listener 1222) says of its lights.
ASLANT = re.compile(r"\bentered\s+aslant\b.*\bnumbers\s+denote\s+the\s+squares\s+at\s+which\s+entries\s+begin\s+and\s+end,\s+some\s+making\s+"
                    r"one\s+change\s+of\s+direction\s+but\s+not\s+more\s+than\s+one\b", re.I | re.S)


def aslant_ways(a, b, size):
    """The ways aslant from the square `a` to `b` with at most one change of direction, none leaving the grid: the one straight line, or the
    two sides of a rectangle taken in either order, or [] where the squares are of two colours."""
    (x, y), (u, v) = a, b
    across, down = u - x, v - y
    far = max(abs(across), abs(down))
    if not far or (across + down) % 2:
        return []
    if abs(across) == abs(down):
        return [straight_from(a, b)]
    main, side = ((1, 0), (0, 1)) if abs(across) > abs(down) else ((0, 1), (1, 0))
    on, off = (across, down) if main == (1, 0) else (down, across)
    sign, out = on // far, []
    for first in (1, -1):     # the side of the long way the line leaves by
        turn = (far + first * off) // 2
        run = [(step * sign, first * (step if step <= turn else 2 * turn - step)) for step in range(far + 1)]
        out.append([(x + i * main[0] + j * side[0], y + i * main[1] + j * side[1]) for i, j in run])
    return [run for run in out if all(0 <= c < size[0] and 0 <= r < size[1] for c, r in run)]


def aslant_routes(puzzle):
    """[(line, from 1, its clue, every path its answer may take)] of an `aslant` page: the pairs of printed numbers in its label, each
    with its aslant_ways, one after another; no path where a pair is no two printed numbers with a way between them."""
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    printed = {name: (m["x"], m["y"]) for m in puzzle.get("marked") or [] for name in (m.get("text") or "").split()}
    out = []
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        ends = [[printed.get(n) for n in pair.split("-")] for pair in re.split(r", | and ", (item.get("label") or "").strip())]
        routes = [aslant_ways(*pair, size) if len(pair) == 2 and None not in pair else [] for pair in ends]
        out.append((k, item, [[sq for run in runs for sq in run] for runs in product(*routes)]))
    return out


def lay_aslant(puzzle, held, told):
    """({clue id: its path}, None) for the answers `told` ({clue id: ANSWER}) of an `aslant` page whose solution prints the letters `held`
    ({square: letter}): each answer on the one way between its clue's printed numbers that reads it. (None, why) where none or more than one does."""
    laid = {}
    for cid, item, whole in ((f"{k}-offgrid", item, whole) for k, item, whole in aslant_routes(puzzle)):
        reads = [run for run in whole if [held.get(sq) for sq in run] == list(told[cid])]
        if len(reads) != 1:
            return None, f"{cid}: {told[cid]} reads along {len(reads)} of the {len(whole)} ways aslant between the numbers of {item.get('label') or 'no label'}, not one"
        laid[cid] = " ".join(f"{x},{y}" for x, y in reads[0])
    return laid, None


def aslant_faults(puzzle):
    """What is wrong with an `aslant` page, solved or not: its preamble says ASLANT. Each line is named by the two printed numbers its light
    runs between, and by several pairs where its answer fills them one after another: "29-27", "19-12, 3-42", "28-41 and 28-41". Each pair has
    one of aslant_ways, and every square is on one; a pair named twice is gone over twice. Once solved, each line's `path` is such a way, and
    the crossings with other lines pay for the choice where there were two (unproved)."""
    if not ASLANT.search(preamble_grants.stated(puzzle)):
        return ["openGrid aslant: the preamble does not say that the lights run aslant from number to number with no more than one change of direction"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way", "ownNames"}):
        return [f"openGrid aslant: takes no `{odd[0]}`"]
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines, reached = aslant_routes(puzzle), set()
    for k, item, whole in lines:
        if not whole:
            return [f"openGrid aslant: line {k}: {(item.get('label') or '').strip() or 'no name'} is no pair of printed numbers with a way aslant between them"]
        reached |= {sq for run in whole for sq in run}
    if bare := [(x, y) for y in range(size[1]) for x in range(size[0]) if (x, y) not in reached]:
        return [f"openGrid aslant: no line can run through {bare[0][0]},{bare[0][1]}"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for _, item, _ in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid, own = [], [], [], []
    for k, item, whole in lines:
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if run not in whole:
            out.append(f"openGrid aslant: line {k}: the `path` of {word or 'no answer'} is no way aslant between its numbers")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid aslant: line {k}: {word} does not read along its `path`")
        else:
            called.append(f"line {k} {word}")
            laid.append(list(dict.fromkeys(run)))
            own.append(log2(len(whole)))
    if not out and (bare := sorted(letters.keys() - {sq for run in laid for sq in run})):
        out.append(f"openGrid aslant: no line runs through {bare[0][0]},{bare[0][1]}, whose letter nothing shows")
    return out or unproved(called, laid, sum(own), own)


#: `cardinal` runs in the four of them across and down, `straight` in any of the eight, `diagonal` in the other four;
#: `sixways` in the six of a `hex` board, whose rows each stand half a square further right, never past an edge (Listener 3527).
WAYS = ("cardinal", "straight", "stairs", "diagonal", "touching", "plain", "either", "string", "value", "quadrangle", "reflect", "snooker",
        "split", "points", "path", "cyclic", "dial", "chess", "strips", "sixways", "edge", "sum", "heading", "compass", "mines", "pieces", "own", "block",
        "armorial", "jigsaw", "pentominoes", "arms", "masonry", "interlock", "centred", "strides", "knights", "spiral", "joined", barred_lights.SPANS, "feet", "games", "cited", label_squares.WAY, batched_rows.WAY, "bends", "walk", "cube", cuboid.WAY, "folds", "rows", "maze", "boustrophedon", "superimposed", "elbow", "snakes", "golf", "series", "bricks", "chessmen", "rounds", "bishops", "isosceles", "chain", "chequers", "aslant", "courses", "pipes", "turns", chess_lights.WAY, chess_lights.DOUBLE, knight_tours.WAY, "kings")
#: The `way` a line of an `own` page has: `up`, straight up or up aslant, not past an edge, or `down`, from square to touching
#: square, none twice and never upwards. Where the page does not say which of the two a line is (Listener 1205), no line has one.
LINE_WAYS = ("up", "down")
#: The ways (None: the page says none) whose lines each state their `path`, "0,0 1,1 2,2": the column and row, from 0, of
#: each letter's square. It starts at the line's number; where the page says nothing it passes it, and a line of `pieces`
#: with a number has none (piece_faults), nor one of a `jigsaw` with a row's (jigsaw_faults).
STATED = (None, "path", "points", "chess", "compass", "mines", "pieces", "jigsaw", "pentominoes", "arms", "masonry", "interlock", "knights", "spiral", "bends", "walk", "cube", "folds", "rows", "maze", "boustrophedon", "superimposed", "elbow", "snakes", "golf", "series", "bricks", "chessmen", "rounds", "chain", "chequers", "aslant", "courses", "pipes", "turns", chess_lights.WAY, chess_lights.DOUBLE, knight_tours.WAY, "kings")
#: The label of a row or column that says how many bars it has, and whether it is entered in reverse (`barsCounted`): "b [6] (rev)".
BARS_COUNTED = re.compile(r"(\S+) \[(\d+)\]( \(rev\))?")
#: The name of a line of a `chess` page (Listener 1242): the piece whose moves it follows, king or rook, from one numbered
#: square to another.
CHESS = re.compile(r"([KR])\. (\d+)-(\d+)")
#: The ways whose fill must prove itself by its crossings (unproved), and leaves empty the squares no line runs through.
CROSSED = (*STATED, "quadrangle", "reflect", "snooker", "split", "block")
#: The ways a solve may prove on a page that says none: each lays an answer from its number in a set shape. `touching`
#: bends wherever the fill's own letters suit it, so a fill reading that way proves nothing.
PROVABLE = ("straight", "stairs", "diagonal", "strides")
#: The ways that lay an answer along one of its `runs`.
RUNS = ("cardinal", "straight", "stairs", "diagonal", "heading", "sixways")
#: Those whose squares may hold several letters or none, where the preamble says so, as each line is read square by square
#: (lies); and what else such a page may say beside its way: `stops`, a line does not go on over an edge (a `heading` one
#: never does), `unprinted`, the diagram leaves out most of the numbers, which go in reading order (in_order), and `faceDown`,
#: the page's jigsaw pieces are to be turned over; and `morse`, it prints a cross at every corner of the squares, and clues the lines
#: of crosses beside the lights (morse_faults).
LINED = ("cardinal", "straight", "heading", "armorial", "sixways")
#: `barred`: the page prints every bar, so each run between them is a light (tools/barred_lights.py).
#: `wraps`: an answer that goes over the right or the bottom edge goes on at the start of its row or column (an `edge` page has it too).
OPTIONS = {"stops": ("cardinal", "straight"), "unprinted": ("cardinal", "heading"), "faceDown": ("jigsaw",),
           "morse": ("plain",), "built": ("plain",), "wraps": ("plain", "either"), "barred": ("plain", "either"), "inwards": ("either",),
           "overlaps": ("heading",), "uncluedChoices": ("heading",), "ownNames": (None,), "lightRefs": (None,), "northing": ("cited",), "firstLast": ("cited",),
           "labelled": ("cited",), "pairs": ("heading",), "moved": ("heading",)}
#: `inwards`: an answer begins in an end square of its row or column and reads away from that edge, so leftwards from the right one and
#: upwards from the bottom one, and no two begin at the same end of a line (Listener 3185, whose four bridge hands lie along the edges).
#: `northing`: a reference of four figures counts its rows from the foot of the grid, as a map's does (Listener 1539, whose solution says
#: "numbered by the co-ordinates of their south-west corners, easting being taken before northing").
#: `sheets`, of a `cited` page too, is no word alone but the squares of each sheet of a map (sheets_of).
#: `labelled`: a line's label is the numbers of its two squares, and what goes there is a form of the name clued (tools/index_marks.py).
#: `ownNames`: the list names its clues otherwise than the diagram's printed numbers and letters do ("20-3" for a way from one
#: number to another, the letters of a chain), so those are `marked`, no line starts at one, and each solved line states its `path`.
#: So too the names along the edges of a page that turns or mirrors each entry after its clue names a square (Listeners 2097, 2232).
#: `built`: the page prints no grid at all and has the solver build one, so what is filed is a sheet to build on (tools/built_grid.py);
#: and on a solved one `strip`, the shape that its lines make of it.
#: `uncluedChoices`: the unclued entries, `uncluedPaths`, read two ways through the same squares, one letter of each square of
#: two going to each (Listener 3841: a country with one choice of letter, its capital with the other). `aslant` (a count, not
#: one of these): how many of a `heading` page's lines run diagonally from their numbers, each stating its `path`.
CHOICE_SAID = re.compile(r"\bwith one choice of letter\b.*?\bwith the other choice of letter\b", re.I | re.S)
#: `overlaps`: the page's own numbers and counts lay two lines of one list over one square (forced_overlap).
#: `pairs`: two clues of one list printed at one number, whose answers make one entry between them (paired); `moved`: some answers of the
#: Down list go down from a square that is not their number's (moved_lines). Both are Listener 4317's.
#: What an `ignored` page says of the clues whose answers are not in the grid, which the solver is to find (Listener 4137; 3969:
#: "After filling the grid, two answers will be left over"; 3130: "Five definitionless clues (see below) that interrupt the order do
#: not lead to across or down lights and should be ignored during the construction of the grid pattern").
IGNORED = re.compile(rf"\b{COUNT} (?:of the (?:remaining |other )?clues (?:must|should|is to|are to) be ignored for the purposes? of filling"
                     r"|answers (?:will be|are) left over"
                     r"|(?:[a-z]+ )?clues\b[^.;]{0,60} do not lead to across or down lights and (?:must|should|are to) be ignored during the "
                     r"construction of the grid(?: pattern)?)\b", re.I)
#: Morse code, the letters alone.
MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --..").split(), strict=True))
#: The ways with a finite list of layings from a line's number (tools/place_lines.py). `touching` and STATED bend anywhere,
#: an EMPTY one gives a line no start, and a `value` one lays none.
LAID = (*RUNS, "quadrangle", "reflect", "snooker", "split")
#: The ways that bend from square to square, whose paths are listed only as far as BENT_MOST of them (bent_runs).
BENT = ("touching", "own")
#: The most paths, and the most steps to find them, that are listed for one line of a BENT page.
BENT_MOST, BENT_STEPS = 400, 6000
#: The ways a fill may give as traced paths alone, its rows worked out from them (rows_traced).
TRACED = (None, "path", "points", "chess", "compass", "bends", *BENT, *RUNS, "quadrangle", "strips", "turns")
#: The ways of a page whose diagram gives no line its place.
EMPTY = ("plain", "either", "string", "cyclic", "dial", "edge", "sum", "joined", barred_lights.SPANS, "feet", "games")
#: A number and a letter in one square: the names of the row and of the column that begin there, on an `edge` page (corner_faults).
CORNER = re.compile(r"\d{1,2} [A-Za-z]")
#: What an `edge` page says of the clues that share a name: `printed`, their answers stand in the order of the clues; `any`,
#: it does not say; `first`, the first is of the line it names, and each other one of a line the solver finds (Listener 3852).
ORDERS = ("printed", "any", "first")
#: What the cards of a `sum` page count (Listener 1371); the rest count their own number.
CARDS = {"A": 20, "K": 18, "Q": 16, "J": 14, **{str(n): n for n in range(2, 11)}}
#: The squares a line of a `sum` page names: column 8 from row S to row C, "8S-C"; row S from column 1 to 5, "S1-5".
CITED = re.compile(r"(\d{1,2})([A-Z])-([A-Z])|([A-Z])(\d{1,2})-(\d{1,2})")
#: What a fill adds to such a name for the word that takes its place in the text: "2S-C-word".
WORD_KEY = "-word"
#: What stands as such a name inside running text, right or not: capitals and figures both, about one hyphen ("3-0" is no name).
CITE_LIKE = re.compile(r"(?<![\w-])(?=[A-Z\d-]*[A-Z])(?=[A-Z\d-]*\d)[A-Z\d]+-[A-Z\d]+(?![\w-])")
#: The ways whose lines may have their first square, and their last, from the names along the grid's edges (`starts`, `ends`).
NAMED = (None, "path", "compass", "mines", "points", "touching", "own", "folds", "kings", *RUNS)


#: The ways whose page prints its bars and names its lines by the grid's edges: its readers' typed grid stands, bars and all.
PRINTED_BARS = ("kings",)

#: A `cited` page's clues print the square of each letter of their answers, in order (Listeners 1495, 1522, 1539, 1653): the
#: words of the preamble that say so.
CITES_SAID = re.compile(
    r"\banswers\s+to\s+(?:the\s+)?clues\s+(?:are\s+to|must)\s+be\s+entered\s+in\s+(?:the\s+)?squares\s+listed\b"
    r"|\bin\s+the\s+clues(?:\s+which\s+follow|\s+below)?,?\s+(?:e\.g\.,?\s+)?"
    r"(?:a\s+square\s+is\s+denoted\s+by\s+two\s+letters\b|(?-i:[A-Z]{2})\s+(?:is|would\s+be)\s+the\s+(?:square|letter)\b)"
    r"|\beach\s+word\s+is\s+clued\s+by\s+its\s+individual\s+letters\b"
    r"|\bentering\s+the\s+individual\s+letters\s+of\s+each\s+light\s+in\s+accordance\s+with\s+the\s+biliteral\s+indication\b", re.I)
#: And that the squares no clue names hold nothing.
UNLISTED_BLACK = re.compile(r"\bsquares\s+not\s+listed\s+are\s+to\s+be\s+blacked\s+(?:in|out)\b", re.I)
#: Or that they print the squares of its first and last figures alone (`firstLast`, Listener 1049: "17,15"), and that a reference is the
#: number of the line and then of the column, a figure each, from 1. The answer is the straight run from the one square to the other.
FIRST_LAST_SAID = re.compile(r"\bclued\s+by\s+the\s+reference\s+numbers\s+of\s+the\s+squares\s+containing\s+respectively\s+their\s+first\s+and"
                             r"\s+last\s+(?:digits|figures|letters)\b", re.I)
LINE_FIRST_SAID = re.compile(r"\bthe\s+first\s+denoting\s+the\s+(?:line|row)\s+and\s+the\s+second\s+the\s+column\b", re.I)
FIRST_LAST = re.compile(r"(?:^|\s)([1-9])([1-9])\s*,\s*([1-9])([1-9])\s*$")
#: One reference to a square, and the list of them that a clue of such a page begins or ends with: two letters, the names
#: of its column and row along the edges (`edgeLabels`; "Gb", Listener 1586, whose rows have small ones), or four figures, two of the column and two of the row, from 0.
#: One list keeps to one of these, so "BX. It's" ends its list at BX (Listener 1522).
REF_SHAPES = ("[A-Z]{2}", "[A-Z][a-z]", r"\d{4}")
REF = f"(?:{'|'.join(REF_SHAPES)})"
#: A reference on a page whose grid is sheets of a map (`sheets`, Listener 1621): the sheet's letter, one figure east and one north ("U83").
SHEET_REF = r"[A-Z]\d{2}"
#: One sheet as `sheets` has it: its first column and row in the grid, its columns and rows, and the two figures of its top left square.
SHEET = re.compile(r"(\d+),(\d+),([1-9]\d?),([1-9]\d?),(\d)(\d)")


def refs_in(shapes):
    """The pattern of a list of references that keeps to one of `shapes`."""
    return "(?:" + "|".join(rf"{ref}(?:\s*[,;.]\s*{ref}\b)+" for ref in shapes) + ")"


REFS, SHEET_REFS = refs_in(REF_SHAPES), refs_in((SHEET_REF,))


def printed_refs(item, sheets=False):
    """The references to squares that the clue of the line `item` prints, in order, [] where it prints no list of them: to squares of the
    `sheets` of a map, or of one grid."""
    text = (item.get("clue") or {}).get("text") or ""
    one, many = (SHEET_REF, SHEET_REFS) if sheets else (REF, REFS)
    said = re.match(rf"\s*({many})\b", text) or re.search(rf"\b({many})\s*[.…)]*\s*$", text)
    return re.findall(one, said[1]) if said else []


def has_sheets(puzzle):
    """Whether the page's grid is filed as sheets of a map (`sheets`)."""
    return isinstance(puzzle.get("openGrid"), dict) and "sheets" in puzzle["openGrid"]


def sheets_of(puzzle):
    """{sheet letter: {(east, north) figure: (column, row)}} of the page's `sheets`: a sheet's figures rise by one a square to the right and
    fall by one a square downwards, as a map's do. {} where the value is no such thing, or a figure would pass 0 or 9."""
    said, out = puzzle["openGrid"]["sheets"], {}
    for letter, text in said.items() if isinstance(said, dict) else ():
        m = SHEET.fullmatch(text) if isinstance(text, str) and re.fullmatch("[A-Z]", letter) else None
        if not m:
            return {}
        x, y, cols, rows, east, north = map(int, m.groups())
        if east + cols > 10 or north - rows < -1:
            return {}
        out[letter] = {(east + i, north - j): (x + i, y + j) for i in range(cols) for j in range(rows)}
    return out


def sheet_faults(puzzle):
    """What is wrong with the `sheets` of a `cited` page: they cover the grid, each square in one sheet, the line between two sheets is a rule
    drawn on the map and no bar, and the clues name every square of the grid once."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if any(name in puzzle["openGrid"] for name in ("northing", "firstLast", "labelled")) or puzzle.get("edgeLabels"):
        return ["openGrid cited: a page of `sheets` has its references from them alone, with no other option and no `edgeLabels`"]
    sheets = sheets_of(puzzle)
    every = sorted((x, y) for x in range(cols) for y in range(rows))
    if sorted(sq for sheet in sheets.values() for sq in sheet.values()) != every:
        return ["openGrid cited: `sheets` gives each sheet letter its first column and row, its columns and rows, and the figures of its top left "
                "square, which stay within 0 to 9, and the sheets cover each square of the grid once"]
    of = {sq: letter for letter, sheet in sheets.items() for sq in sheet.values()}
    out = [f"openGrid cited: a bar at {x},{y} is the line between the sheets {of[x, y]} and {of[on]}, which is `drawn`"
           for y, row in enumerate(puzzle.get("bars") or ()) for x, mark in enumerate(row)
           for on, marks in (((x + 1, y), "r+"), ((x, y + 1), "b+")) if mark in marks and on in of and of[on] != of[x, y]]
    named = [sq for _, item in off_grid(puzzle) for sq in squares_said(puzzle, item)]
    if stray := [f"{name}: {ref}" for name, item in off_grid(puzzle)
                 for ref, sq in zip(printed_refs(item, True), squares_said(puzzle, item)) if None in sq]:
        out.append(f"openGrid cited: these references name no square of the sheets: {stray[:5]}")
    if twice := sorted({sq for sq in named if None not in sq and named.count(sq) > 1}):
        out.append(f"openGrid cited: the clues name these squares more than once: {twice[:5]}")
    if missed := sorted({*every} - {*named}):
        out.append(f"openGrid cited: no clue names these squares: {missed[:5]}")
    return out


def ref_parts(puzzle, ref):
    """(the column, the row) that the reference `ref` names, each None where it names none of the grid's."""
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if has_sheets(puzzle):
        return sheets_of(puzzle).get(ref[0], {}).get((int(ref[1]), int(ref[2])), (None, None))
    if ref.isdigit():
        x, y = (v if v < n else None for v, n in zip((int(ref[:2]), int(ref[2:])), size))
        return x, size[1] - 1 - y if y is not None and option(puzzle, "northing") else y
    edges = puzzle.get("edgeLabels") or {}
    found = []
    for name, sides, n in zip(ref, (("top", "bottom"), ("left", "right")), size):
        labels = next((edges[side]["labels"] for side in sides if side in edges), [])
        found.append(labels.index(name) if name in labels and len(labels) == n else None)
    return tuple(found)


def first_last(puzzle, item):
    """The squares of the straight run between the two that the clue of the line `item` ends with (`firstLast`), one square where they are the
    same, or [] where it names no two of the grid's in line across, down or at 45 degrees."""
    said = FIRST_LAST.search((item.get("clue") or {}).get("text") or "")
    if not said:
        return []
    y, x, v, u = (int(figure) - 1 for figure in said.groups())
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    far = max(abs(u - x), abs(v - y))
    if max(x, u) >= cols or max(y, v) >= rows or {abs(u - x), abs(v - y)} - {0, far}:
        return []
    dx, dy = ((u > x) - (u < x), (v > y) - (v < y))
    return [(x + k * dx, y + k * dy) for k in range(far + 1)]


def squares_said(puzzle, item):
    """What the clue of the line `item` of a `cited` page says of the square of each letter, in order: ref_parts of each reference."""
    if index_marks.filed(puzzle):
        return index_marks.squares(puzzle, item)
    return first_last(puzzle, item) if option(puzzle, "firstLast") else [
        ref_parts(puzzle, ref) for ref in printed_refs(item, has_sheets(puzzle))]


def cited_path(puzzle, item):
    """The `path` that the printed references of the line `item` give it, or None where one of them names no square."""
    squares = squares_said(puzzle, item)
    return " ".join(f"{x},{y}" for x, y in squares) if squares and not any(None in sq for sq in squares) else None


def blacked(puzzle):
    """The squares a `cited` page has the solver black in, those no clue lists (UNLISTED_BLACK), or an empty set; the grid is printed blank.
    Of a page of `twoFills`, whose grid is printed blank too, those listed as empty (two_fill_blacks reads them off its solution). Of a garden
    (garden_walk), its trees."""
    if two_fills(puzzle):
        return {(s["x"], s["y"]) for s in puzzle.get(full_squares.KEY) or () if s.get("empty")}
    if garden_walk.stated(puzzle):
        return garden_walk.trees(puzzle)
    if not ("openGrid" in puzzle and way_of(puzzle) == "cited" and UNLISTED_BLACK.search(puzzle.get("preamble") or "")):
        return set()
    named = [sq for _, item in off_grid(puzzle) for sq in squares_said(puzzle, item)]
    return set() if any(None in sq for sq in named) else {
        (x, y) for x in range(puzzle["dimensions"]["cols"]) for y in range(puzzle["dimensions"]["rows"])} - set(named)


def cited_answers(puzzle, held, said=None):
    """({line id: (its answer, its path)}, why not) of a `cited` page's printed solution, `held` its letters {square: what it holds}:
    each answer is read at the squares its clue lists. A reference that names no square, a misprint, leaves its letter unread:
    `said` {line id: ANSWER} is that line's word, taken where the grid has its other letters and one square alone of the half
    the reference does name holds the letter."""
    out, said = {}, dict(said or {})
    for cid, item in off_grid(puzzle):
        refs, squares = printed_refs(item, has_sheets(puzzle)), []
        parts, word = squares_said(puzzle, item), said.pop(cid, None)
        if not any(None in sq for sq in parts):
            if word:
                return {}, f"{cid}: its clue names every square, so the grid alone says its answer"
            squares = parts
        elif not word or len(word) != len(refs):
            return {}, f"{cid}: its clue lists {', '.join(refs)}, and not each is a square: --lines must give its answer, {len(refs)} letters"
        else:
            for ref, (x, y), letter in zip(refs, parts, word):
                could = [(x, y)] if None not in (x, y) else [] if x is None and y is None else [
                    at for at, ch in held.items() if ch == letter and (at[0] == x or at[1] == y)]
                if len(could) != 1:
                    return {}, f"{cid}: {len(could)} squares hold the {letter} of {word} where its clue has {ref}"
                squares += could
        read = [held.get(sq) or "" for sq in squares]
        if not squares or any(len(ch) != 1 for ch in read) or word and "".join(read) != word:
            return {}, f"{cid}: its squares read {'/'.join(read)}" + (f", not {word}" if word else ", not one letter each")
        out[cid] = "".join(read), " ".join(f"{x},{y}" for x, y in squares)
    return ({}, f"--lines names no clue line of the page: {sorted(said)}") if said else (out, None)


def says_cites(puzzle):
    """Whether the page says its clues name their squares, and every line of it prints such a list."""
    lines = [item for _, item in off_grid(puzzle)]
    return bool(lines and CITES_SAID.search(puzzle.get("preamble") or "") and all(map(printed_refs, lines)))


def says_first_last(puzzle):
    """Whether the page says its clues name the squares of their first and last figures (`firstLast`), and every line ends with two."""
    lines, said = [item for _, item in off_grid(puzzle)], puzzle.get("preamble") or ""
    return bool(lines and FIRST_LAST_SAID.search(said) and LINE_FIRST_SAID.search(said)
                and all(FIRST_LAST.search((item.get("clue") or {}).get("text") or "") for item in lines))


def cited_page_faults(puzzle):
    """What keeps a page from being `cited`: its preamble must say so, and each line must print one reference a letter."""
    if index_marks.filed(puzzle):
        return index_marks.page_faults(puzzle)
    if option(puzzle, "northing") and not all(ref.isdigit() for _, item in off_grid(puzzle) for ref in printed_refs(item)):
        return ["openGrid cited: `northing` is of references in figures"]
    said, ends = puzzle.get("preamble") or "", option(puzzle, "firstLast")
    if ends and not (FIRST_LAST_SAID.search(said) and LINE_FIRST_SAID.search(said)):
        return ["openGrid cited: `firstLast` is of a preamble that says the clues name the squares of the first and last figures, the line and then the column"]
    out = [] if ends or CITES_SAID.search(said) else [
        "openGrid cited: the preamble does not say that the clues name the squares of their answers"]
    for name, item in off_grid(puzzle):
        refs, count = squares_said(puzzle, item), (item.get("clue") or {}).get("enumeration") or ""
        if not refs:
            out.append(f"openGrid cited: line {name}: its clue prints no " + ("two squares in a straight line" if ends else "list of squares"))
        elif count and sum(map(int, re.findall(r"\d+", count))) != len(refs):
            out.append(f"openGrid cited: line {name}: its clue lists {len(refs)} squares and counts {count}")
        elif not any(None not in ref for ref in refs):
            out.append(f"openGrid cited: line {name}: none of its references names a square of the grid")
    return out + (sheet_faults(puzzle) if has_sheets(puzzle) else [])


def cited_faults(puzzle, letters):
    """What is wrong with the solved lines of a `cited` page over the grid's `letters` {square: what it holds, "" empty}. The
    page lays every line, so there is no path to prove: each letter stands where its reference says. Only a reference that
    names no square, a misprint, leaves its square to the line's `path`, which must keep the half of it that does name one."""
    out, named = [], set()
    for name, item in off_grid(puzzle):
        if not item.get("solution"):
            return []       # said of the lines (puzzle_integrity.loose_faults)
        refs = squares_said(puzzle, item)
        run = [tuple(map(int, square.split(","))) for square in (item.get("path") or "").split()]
        word = item["solution"]
        if len(run) != len(word) or len(refs) != len(word):
            out.append(f"openGrid cited: line {name} {word}: its path has {len(run)} squares and its clue lists {len(refs)}, "
                       f"for {len(word)} letters")
            continue
        named |= set(run)
        if off := [k for k, (sq, ref) in enumerate(zip(run, refs), 1)
                   if (sq != ref if None not in ref else not any(a == b for a, b in zip(sq, ref)))]:
            out.append(f"openGrid cited: line {name} {word}: letters {off[:5]} are not in the squares its clue prints")
        elif wrong := [k for k, (sq, letter) in enumerate(zip(run, word), 1) if letters.get(sq) != letter]:
            out.append(f"openGrid cited: line {name} {word}: the grid does not hold letters {wrong[:5]} in their squares")
    if UNLISTED_BLACK.search(puzzle.get("preamble") or "") and (more := sorted(sq for sq, ch in letters.items() if ch and sq not in named)):
        out.append(f"openGrid cited: no clue names these squares, and the preamble has them blacked in: {more[:5]}")
    if index_marks.filed(puzzle):
        out += index_marks.faults(puzzle)
    for mark in puzzle.get("marked") or []:     # a capital on the diagram is a letter it prints (Listener 1495's T)
        if re.fullmatch("[A-Z]", mark.get("text") or "") and letters.get((mark["x"], mark["y"])) != mark["text"]:
            out.append(f"openGrid cited: the diagram prints {mark['text']} at {mark['x']},{mark['y']}")
    return out


#: What a page with one clash in every row says of it (`rowClash`, Listener 4019).
ROW_CLASH = re.compile(r"\beach row contains exactly one (?:cell|square) where crossing entries clash; these (?:cells|squares) occur "
                       r"with 180-degree symmetry\b", re.I)


#: What a page whose solved grid is another one broken in two (`fault`, Listener 4122) says of the break.
NEW_PAIRS = re.compile(r"\binitial grid must be constrained to fit the solution grid, producing new pairs of letters in single cells\b", re.I)


#: The most clashes a page that counts them may have (`clashes`): each is tried both ways round (clash_faults).
CLASHES_MOST = 8


def clashes_shown(puzzle):
    """Whether the page's rows and columns show which squares hold two letters: it has one clash a row, or it counts them."""
    said = puzzle.get("openGrid")
    return isinstance(said, dict) and ("rowClash" in said or "clashes" in said)


#: The words of a page whose every clue gives a whole row or column, its answers end to end (Listener 3160).
WHOLE_LINE = re.compile(rf"\beach\s+of\s+the\s+{COUNT}\s+clues\s+yields\s+a\s+line\s+of\s+entries\b", re.I)


def way_of(puzzle):
    """How the page says an answer runs from its number: one of WAYS, or None where it says neither."""
    said = puzzle.get("openGrid")
    return said.get("way") if isinstance(said, dict) else None


def option(puzzle, name):
    """Whether the page's `openGrid` has the option `name` (OPTIONS)."""
    said = puzzle.get("openGrid")
    return isinstance(said, dict) and said.get(name) is True


def stops(puzzle):
    """Whether a line of the page ends at an edge, rather than going on at the opposite one."""
    return way_of(puzzle) == "heading" or option(puzzle, "stops")


#: The words by which a page whose lines each state their `path` counts the squares its lights conflict in (Listener 3534).
CONFLICT = re.compile(r"\bconflict\s+between\s+(?:the\s+)?(?:lights|answers|entries)\b", re.I)


def conflicts(puzzle):
    """How many squares take a letter from each of their lines, by a counted `fullSquares` grant of CONFLICT's words, or 0."""
    counts = {g["count"] for g in full_squares.granted(puzzle) if "count" in g and CONFLICT.search(g["words"])}
    return counts.pop() if "openGrid" in puzzle and way_of(puzzle) is None and len(counts) == 1 else 0


def conflict_faults(squares, laid):
    """Which of the `squares` {square: the letters it holds} do not hold just the different letters that the lines `laid`
    [{square: letter}] put there, each once: a letter more is the fill's own, and one line alone, or lines that agree, conflict in none."""
    put = {sq: sorted({one[sq] for one in laid if sq in one}) for sq in squares}
    return [f"openGrid: {sq[0]},{sq[1]} holds {held}, and its lines put {' and '.join(put[sq]) or 'nothing'} there"
            for sq, held in sorted(squares.items()) if len(put[sq]) < 2 or put[sq] != sorted(held)]


def placeable(puzzle):
    """Whether tools/place_lines.py can search for each line's place from its printed number: not where the list alone
    gives most numbers, nor where a square may hold several letters or none, so that a count does not tell a line's squares."""
    way = way_of(puzzle)
    if way == "strips" and "diagrams" in puzzle["openGrid"]:
        return False    # the Pieces lines are in no place of their own
    if way in BENT:
        return all(len(squares) == 1 for squares in begins(puzzle)) and not full_squares.fill_finds(puzzle)
    return way in LAID and not option(puzzle, "unprinted") and not (way in LINED and full_squares.fill_finds(puzzle))


def row_entries(rows):
    """The entries of a grid typed as `rows`: each run of open squares along a row, cut at blocks and at printed bars."""
    entries = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            if row[x] == "#":
                x += 1
                continue
            start = x
            while row[x] not in "r+" and x + 1 < len(row) and row[x + 1] != "#":
                x += 1
            x += 1
            entries.append({"number": len(entries) + 1, "direction": "across", "position": {"x": start, "y": y},
                            "length": x - start, "clue": {"lines": []}, "solution": None})
    return entries


def rays(way, start, size, stop, to=None, bars=None):
    """The squares from `start` on in each direction of a LINED way: to the edge where `stop`, else once round. A `heading`
    line goes right or down, or the one of them `to` ("across", "down") says, and through none of the printed `bars`. An
    `armorial` one (Listener 3415, on a shield) goes right, down or down aslant either way, never past an edge, or as a chevron:
    up aslant to the right as far as some square, and from there down aslant."""
    if way == "armorial":
        def on(at, by):
            out = [at]
            while inside(moved(out[-1], by), size):
                out.append(moved(out[-1], by))
            return out
        up = on(start, (1, -1))
        return [on(start, by) for by in ((1, 0), (0, 1), (1, 1), (-1, 1))] + [
            up[:k] + on(up[k], (1, 1)) for k in range(1, len(up)) if inside(moved(up[k], (1, 1)), size)]
    steps = ring_lights.SIX if way == "sixways" else [by for by in STEPS if way == "straight" or not by[0] * by[1]]
    if way == "heading":
        steps = [by for by, name in (((1, 0), "across"), ((0, 1), "down")) if to in (None, name)]
    out = []
    for by in steps:
        ray = [start]
        while True:
            on = moved(ray[-1], by)
            if not inside(on, size):
                if stop:
                    break
                on = on[0] % size[0], on[1] % size[1]
            if on == start or way == "heading" and bars and walled(ray[-1], on, bars):
                break
            ray.append(on)
        out.append(ray)
    return out


def lies(letters, ray, answer):
    """The squares of `ray` that spell `answer` from its first on, each with all it holds (nothing, in one left empty), or None."""
    said = ""
    for k, sq in enumerate(ray, 1):
        said += letters.get(sq, " ")
        if said == answer:
            return ray[:k]
        if not answer.startswith(said):
            return None
    return None


def runs(way, start, n, size, stop=False, to=None, bars=None):
    """The squares of every line of `n` letters from the square `start` of a `size` (cols, rows) grid, in the order of its
    letters: straight on at the opposite edge in four directions (`cardinal`) or eight (`straight`), or, stopping at an
    edge, right one square and down one in turn (`stairs`) or as a bishop moves (`diagonal`, Listener 2951). `stop`, `to`, `bars`: rays."""
    (x, y), (cols, rows) = start, size
    if way == "stairs":     # right first: k // 2 squares down and the rest of k to the right after k steps
        run = [(x + k - k // 2, y + k // 2) for k in range(n)]
        return [run] if all(inside(sq, size) for sq in run) else []
    if way == "diagonal":
        lines = [[(x + k * dx, y + k * dy) for k in range(n)] for dx, dy in STEPS if dx * dy]
        return [run for run in lines if inside(run[-1], size)]
    if stop or way in ("heading", "sixways"):
        return [ray[:n] for ray in rays(way, start, size, True, to, bars) if len(ray) >= n]
    return [[((x + k * dx) % cols, (y + k * dy) % rows) for k in range(n)]
            for dx, dy in STEPS if way == "straight" or not dx * dy]


def strips(start, n):
    """The runs of `n` triangles from `start` on a `triangle` board (docs/PUZZLE_FORMAT.md), over its sides: from a triangle
    three sides lead on, and from the next one two that do not lead back, taken in turn, so six ways along three strips."""
    def sides(at):
        return [by for by in ring_lights.SIX if (at[0] + by[0] - at[1] - by[1]) % 3]
    out = []
    for by in sides(start):
        for then in sides(moved(start, by)):
            if then != (-by[0], -by[1]):
                run = [start]
                while len(run) < n:
                    run.append(moved(run[-1], then if len(run) % 2 == 0 else by))
                out.append(run)
    return out


def walled(at, to, bars):
    """Whether a page that prints `bars` keeps a `touching` line from stepping between the squares `at` and `to`: a maze
    (Listener 2448), whose lines go through no wall and only from side to side."""
    (x, y), (dx, dy) = map(min, zip(at, to)), (abs(a - b) for a, b in zip(at, to))
    return bool(dx and dy) or bars[y][x] in ("r+" if dx else "b+")


def reads(letters, size, start, answer, way, bars=None, end=None):
    """Whether `answer` reads from the square `start` of `letters` {(x, y): letter} along one of its `runs`, or, `touching`,
    from square to touching square, none used twice and none `walled` off by the page's `bars`; to the square `end`, if any.
    `up` and `down` are LINE_WAYS, and `own` is either of them."""
    if letters.get(start) != answer[0]:
        return False
    if way == "own":
        return any(reads(letters, size, start, answer, one, bars, end) for one in LINE_WAYS)
    if way == "up":
        lines = [[(start[0] + k * dx, start[1] - k) for k in range(len(answer))] for dx in (-1, 0, 1)]
        return any(all(letters.get(sq) == ch for sq, ch in zip(run, answer)) and end in (None, run[-1])
                   and not (bars and any(walled(a, b, bars) for a, b in zip(run, run[1:]))) for run in lines)
    if way not in ("touching", "down"):
        ways = strips(start, len(answer)) if way == "strips" else runs(way, start, len(answer), size)
        return any(all(letters.get(sq) == ch for sq, ch in zip(run, answer)) and end in (None, run[-1]) for run in ways)

    def go(at, i, used):
        return end in (None, at) if i == len(answer) else any(
            letters.get(to) == answer[i] and to not in used and not (bars and walled(at, to, bars)) and go(to, i + 1, used | {to})
            for to in bent_steps(way, at))
    return go(start, 1, {start})


def bent_steps(way, at, bars=None):
    """The squares next to `at` that a line of a `touching` or a `down` way may go on to, through no printed bar."""
    return [to for dx, dy in STEPS if way == "touching" or dy >= 0
            for to in [(at[0] + dx, at[1] + dy)] if not (bars and to[0] >= 0 <= to[1] and walled(at, to, bars))]


def bent_runs(way, start, n, squares, bars=None, end=None, fits=None):
    """Every path of `n` of the `squares` from `start` on a BENT page, or None where there are too many to list. `way` as
    reads() has it. `fits(k, square)`: whether letter k may stand there, which cuts the search short."""
    if way == "own":
        both = [bent_runs(one, start, n, squares, bars, end, fits) for one in LINE_WAYS]
        return None if None in both else [run for i, some in enumerate(both) for run in some if not (i and n == 1)]
    if fits and not fits(0, start):
        return []
    if way == "up":
        lines = [[(start[0] + k * dx, start[1] - k) for k in range(n)] for dx in ((-1, 0, 1) if n > 1 else (0,))]
        return [run for run in lines if squares.issuperset(run) and end in (None, run[-1])
                and not (bars and any(walled(a, b, bars) for a, b in zip(run, run[1:])))
                and (not fits or all(fits(k, sq) for k, sq in enumerate(run)))]
    found, steps, left = [], 0, [[start]]
    while left:
        run = left.pop()
        steps += 1
        if len(run) == n:
            if end in (None, run[-1]):
                found.append(run)
        else:
            left += [[*run, to] for to in bent_steps(way, run[-1], bars)
                     if to in squares and to not in run and (not fits or fits(len(run), to))]
        if len(found) > BENT_MOST or steps > BENT_STEPS:
            return None
    return found


def trace_fault(puzzle, item, run, at):
    """Why the squares `run` are no path the page allows the line `item` from its number `at`, or None. A STATED way's is
    stated_path's, and past its two ends a straight one's is left to faults(), which reads the answer in the rows."""
    way, bars, end = way_of(puzzle), puzzle.get("bars"), square_of(item, "ends")
    if at and run[0] != at:
        return f"its path does not start at its number, {at[0]},{at[1]}"
    if end and run[-1] != end:
        return f"its path does not end at the square its clue names, {end[0]},{end[1]}"
    if way not in BENT:
        return None
    ways = [item["way"]] if "way" in item else LINE_WAYS if way == "own" else [way]
    if len(set(run)) != len(run):
        return "its path uses a square twice"
    if "up" in ways and run in (bent_runs("up", run[0], len(run), set(run), bars) or []):
        return None
    down = next((one for one in ways if one != "up"), None)
    if not down:
        return "its path does not go straight up, or up at 45 degrees"
    if off := [(a, b) for a, b in zip(run, run[1:]) if b not in bent_steps(down, a, bars)]:
        (a, b), (c, d) = off[0]
        return f"its path steps from {a},{b} to {c},{d}, " + (
            "which do not touch" if max(abs(a - c), abs(b - d)) > 1 else "through a bar or aslant" if bars else "which is upwards")
    return None


def rows_traced(puzzle, words, paths):
    """({entry number: its row as a fill gives it}, None) that the traced `paths` {line id: "0,0 1,1"} of the answers `words`
    {line id: letters} lay down, or (None, [why not]): each path has to be one the page allows, no two may put different
    letters in one square, and only a page that leaves squares empty (CROSSED) may have some that no line runs through."""
    way, size = way_of(puzzle), (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    white = {sq for e in puzzle["entries"] for sq in cells(e)}
    if way not in TRACED or diagrams(puzzle) or way in LINED and full_squares.fill_finds(puzzle):
        return None, ["the lines of this page do not give its rows by their paths: give each row's letters by its light"]
    laid, out, turned = {}, [], turned_lines(puzzle) if way == "turns" else None
    for n, ((cid, item), first) in enumerate(zip(off_grid(puzzle), begins(puzzle))):
        if unlaid(item) or marked(puzzle, {**item, "solution": words.get(cid) or "", "path": str(paths.get(cid) or "")}):
            continue
        name = f"{cid}" + (f" [{item['label']}]" if item.get("label") else "")
        if not words.get(cid) or not paths.get(cid):
            out.append(f"{name}: no {'path' if words.get(cid) else 'answer'}. A fill gives every line's path, or else every row's letters")
            continue
        if not re.fullmatch(r"\d+,\d+( \d+,\d+)*", str(paths[cid])):
            out.append(f"{name}: its path is not squares as column,row with a space between: {str(paths[cid])[:40]!r}")
            continue
        # A `bends` page's labels tell its clues apart, in no order of the squares (Listener 1430): no line starts at its label's.
        line, at = {**item, "solution": words[cid], "path": paths[cid]}, None if way == "bends" else next(iter(first), None)
        if turned:
            run, word, why = turned_run(line, *turned[n][1:]) if all(turned[n]) else ([], [], "no number or no heading places it")
        elif way in STATED:
            run, word, why = stated_path(puzzle, line, at)
        else:
            run, word = [tuple(map(int, sq.split(","))) for sq in paths[cid].split()], words[cid]
            why = f"its path has {len(run)} squares for {len(word)} letters" if len(run) != len(word) else None
        if not why and (off := [sq for sq in run if sq not in white]):
            why = f"its path leaves the grid at {off[0][0]},{off[0][1]}"
        if why := why or (None if way in STATED else trace_fault(puzzle, line, run, at)):
            out.append(f"{name} {words[cid]}: {why}")
            continue
        for sq, ch in zip(run, word):
            was, by = laid.setdefault(sq, (ch, name))
            if was != ch:
                out.append(f"{name} {words[cid]} puts {ch} at {sq[0]},{sq[1]}, where {by} has {was}")
    if not out and way not in CROSSED and (bare := sorted(white - set(laid), key=lambda sq: sq[::-1])):
        out.append("no line runs through these squares (column,row): " + " ".join(f"{x},{y}" for x, y in bare[:12])
                   + (f" and {len(bare) - 12} more" if len(bare) > 12 else ""))
    if out:
        return None, out
    rows = {}
    for e in puzzle["entries"]:
        row = [laid[sq][0] if sq in laid else "" for sq in cells(e)]
        rows[e["number"]] = "".join(row) if all(len(part) == 1 for part in row) else "/".join(row)
    return rows, None


def free(puzzle, item, at):
    """Whether the page leaves the start and the way of the line `item` of a `heading` page to the solver: it is under a
    title other than Across and Down (`at`, headings()) in a list that has those, or its name is no number."""
    label = item.get("label") or ""
    return way_of(puzzle) == "heading" and (bool(label) and not label[0].isdigit()
                                            or at is None and any(to for _, to in headings(puzzle)))


def free_lines(puzzle):
    """The lines of `offGrid` that are `free`."""
    return [item for item, at in headings(puzzle) if not unlaid(item) and free(puzzle, item, at)]


#: The words of a page whose lists each go in by a method of their own (Listener 4059).
SETS_APART = re.compile(r"\bsets\s+with\s+different\s+methods\s+of\s+entry\b", re.I)


def loose_lists(puzzle):
    """[(title, [its lines])] of the lists the `free` lines are printed in."""
    out, title = {}, None
    for item, at in headings(puzzle):
        title = item.get("heading") or title
        if not unlaid(item) and free(puzzle, item, at):
            out.setdefault(title, []).append(item)
    return list(out.items())


def starred(puzzle):
    """(the lines of the list whose answers start at printed marks, {those squares}) by the `starred` of a `heading` page, or ([], set())."""
    said = puzzle["openGrid"].get("starred") if isinstance(puzzle["openGrid"], dict) else None
    return (dict(loose_lists(puzzle)).get(said["heading"], []), {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("text") == said["mark"]}
            ) if said else ([], set())


def starred_faults(puzzle):
    """What is wrong with the `starred` of a page: its preamble says those words, and prints a mark for each line of that list; and
    a line of it that states its `path` starts at a mark, each at its own."""
    if not isinstance(puzzle["openGrid"], dict) or not (said := puzzle["openGrid"].get("starred")):
        return []
    lines, marks = starred(puzzle)
    if way_of(puzzle) != "heading" or said["words"] not in (puzzle.get("preamble") or ""):
        return ["openGrid: `starred` is of a `heading` page, by words of its preamble"]
    if not lines or len(lines) != len(marks):
        return [f"openGrid: {len(lines)} lines under {said['heading']!r}, and {len(marks)} squares print {said['mark']!r}: one is where each starts"]
    first = [tuple(map(int, item["path"].split()[0].split(","))) for item in lines if item.get("path")]
    return [f"openGrid: a line under {said['heading']!r} starts at {x},{y}, which prints no {said['mark']!r} of its own"
            for (x, y), many in Counter(first).items() if many > 1 or (x, y) not in marks]


def value_letter(answer):
    """The letter a `value` line is entered as, or None. Listener 3473: its answer is one of eight letters and then one of
    four; with A=1, B=2 ... the sums of the longer one's two halves are multiplied, divided by the shorter one's sum, and
    the result is a letter again (A=1, 27, 53 ...)."""
    if len(answer) != 12 or not answer.isalpha():
        return None
    first, second, by = (sum(ord(ch) - ord("A") + 1 for ch in answer[i:i + 4]) for i in (0, 4, 8))
    whole, rest = divmod(first * second, by)
    return None if rest else chr(ord("A") + (whole - 1) % 26)


def along(letters, answer):
    """Whether `answer` reads along the chain of `letters`, on from its end to its start, forwards or backwards, in
    squares next to one another or in every other one."""
    n = len(letters)
    return len(answer) <= n and any(
        all(letters[(at + by * i) % n] == ch for i, ch in enumerate(answer)) for by in (1, 2, -1, -2) for at in range(n))


def parts_along(runs, answer, count):
    """Whether `answer` is `count` words joined, each of three letters or more and read along one of the chains `runs`
    (Listener 3995: a ring's paragraph clues several words, and no light is numbered for one)."""
    if count == 1:
        return len(answer) >= 3 and any(along(run, answer) for run in runs)
    return any(parts_along(runs, answer[:n], 1) and parts_along(runs, answer[n:], count - 1)
               for n in range(3, len(answer) - 3 * (count - 1) + 1))


def unlaid(item):
    """Whether the line has no path in the grid: nothing answers it (`noAnswer`), or its answer is never entered
    (`notEntered`; Listener 2361's block-capital answers, which say where the clues after them stand)."""
    return bool(item.get("noAnswer") or item.get("notEntered"))


def headings(puzzle):
    """[(line, "across", "down" or None)]: each line of `offGrid` with the list it is printed in."""
    out, at = [], None
    for item in puzzle.get("offGrid") or []:
        at = item.get("heading") or at
        out.append((item, at.lower() if at and at.lower() in ("across", "down") else None))
    return out


def read_off(puzzle, letters, squares, way):
    """The string `squares`, a run of a row (`way` across) or a column, holds in `letters`: a space for a block and after a bar
    the page prints. A square left empty is read past, but where the page has the solver black out squares it is one of those."""
    bars, bar = puzzle.get("bars"), "r+" if way == "across" else "b+"
    shut = " " if "blocksToAdd" in puzzle else ""
    return "".join((letters.get((x, y), " ") or shut) + (" " if bars and bars[y][x] in bar else "") for x, y in squares)


def lines_of(puzzle, letters):
    """{"across", "down", None (either): the strings a line of an EMPTY way reads in}: the rows and the columns, cut at the
    bars and the blocks the page prints, or, for `string`, all the rows end to end and all the columns."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    out = {"across": [read_off(puzzle, letters, [(x, y) for x in range(cols)], "across") for y in range(rows)],
           "down": [read_off(puzzle, letters, [(x, y) for y in range(rows)], "down") for x in range(cols)]}
    if way_of(puzzle) == "string":
        out = {way: ["".join(letters.get(sq) or "" for sq in run)] for way, run in strung(puzzle).items()}
    return {**out, None: out["across"] + out["down"]}


def strung(puzzle):
    """{"across", "down": the squares of a `string` page in the order its rows, or its columns, join}. A top row or a left
    column that a printed bar cuts off along its whole length is no part of either (Listener 3683)."""
    cols, rows, bars = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"], puzzle.get("bars")
    white = {sq for e in puzzle["entries"] for sq in cells(e)}

    def cut_off(line, bar):
        line = [(x, y) for x, y in line if (x, y) in white]
        return bool(bars) and bool(line) and all(bars[y][x] in (bar, "+") for x, y in line)
    left, top = cut_off([(0, y) for y in range(1, rows)], "r"), cut_off([(x, 0) for x in range(1, cols)], "b")
    rest = [(x, y) for y in range(top, rows) for x in range(left, cols) if (x, y) in white]
    return {"across": rest, "down": sorted(rest)}


def inward_faults(puzzle, letters, lines):
    """What is wrong with the answers of an `inwards` page of `lines`: each is to read from an end of a row or a column away from
    that edge, and each from an end of its own."""
    runs = [run for line in lines_of(puzzle, letters)[None] for run in (line, line[::-1])]
    taken = {}

    def seat(k, tried):
        for end, run in enumerate(runs):
            if end not in tried and run.startswith(lines[k]["solution"]):
                tried.add(end)
                if end not in taken or seat(taken[end], tried):
                    taken[end] = k
                    return True
        return False

    return [f"openGrid: line {k + 1}: {item['solution']} does not read inwards from an edge"
            + (" where no other answer begins" if any(run.startswith(item["solution"]) for run in runs) else "")
            for k, item in enumerate(lines) if item.get("solution") and not unlaid(item) and not seat(k, set())]


def runs_in(answer, run, ring=False):
    """Whether `answer` reads in `run`, the letters of a row or a column (read_off); on a `ring` its end goes on to its start."""
    return answer in run or ring and len(answer) <= len(run) and answer in run * 2


def pairs_unread(puzzle, letters, lines):
    """The squares of a solved `string` page that hold several letters and that no one of the `lines`, answers, runs through
    whole each way: nothing else shows what is in them."""
    out = set()
    for run in strung(puzzle).values():
        owner = [sq for sq in run for _ in letters.get(sq) or ""]
        text, seen = "".join(letters.get(sq) or "" for sq in run), set()
        for word in lines:
            at = text.find(word)
            while at >= 0:
                seen.update(Counter(owner[at:at + len(word)]).items())
                at = text.find(word, at + 1)
        out |= {sq for sq in run if len(letters.get(sq) or "") > 1 and (sq, len(letters[sq])) not in seen}
    return sorted(out)


#: A page that has every square no answer uses blacked out: "unused cells must be blacked out" (Listener 4278), "blacken all unfilled
#: cells" (3922).
UNUSED = re.compile(r"\bunused\s+(?:cells?|squares?)\b[^.;]{0,40}\b(?:black|shad|fill|block)|"
                    r"\bblacken\s+(?:all\s+)?(?:the\s+)?(?:unfilled|unused)\s+(?:cells|squares)\b", re.I)

#: A page whose finished diagram looks the same upside down: "the final diagram is symmetrical, appearing the same when rotated through
#: 180 degrees" (Listener 3502), "the grid looks the same if turned through 180 degrees" (ftcryptic-8340).
HALF_TURN = re.compile(r"\b(?:diagram|grid|pattern)\s+looks\s+the\s+same\s+(?:if|when)\s+(?:turned|rotated)\s+through\s+180\b|\b(?:diagram|grid|pattern)\b[^.;]{0,60}\bsymmetrical\b[^.;]{0,60}\brotated\s+through\s+180\b", re.I)


def unpaired(puzzle, letters):
    """The squares left empty of a solved page whose diagram looks the same upside down (HALF_TURN) that face a letter across its centre."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return sorted((sq for sq, part in letters.items() if not part and letters.get((cols - 1 - sq[0], rows - 1 - sq[1]))), key=lambda c: c[::-1])


def unread_letters(puzzle, letters, lines):
    """The squares of a solved page of UNUSED squares that hold a letter no line of `lines`, [(item, its list)], reads through."""
    cols, rows, used = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"], set()
    for way, run in [*(("across", [(x, y) for x in range(cols)]) for y in range(rows)), *(("down", [(x, y) for y in range(rows)]) for x in range(cols))]:
        # each square's string, a bar after it too, so that a place in the run's string is a square
        text, at = "", []
        for square in run:
            part = read_off(puzzle, letters, [square], way)
            text, at = text + part, at + [square] * len(part)
        for answer in {item["solution"] for item, listed in lines if listed in (way, None)}:
            for m in re.finditer(f"(?={re.escape(answer)})", text):
                used |= set(at[m.start():m.start() + len(answer)])
    return sorted((square for square, part in letters.items() if part and square not in used), key=lambda c: c[::-1])


#: Each clue line leads to two whole lights of an `either` page, one across and one down, that share a square (Listener 2778).
CROSSED_PAIRS = re.compile(r"\b(?:every|each) clue is in fact two clues side by side to two intersecting lights\b", re.I)


def crossed_pairs(puzzle):
    """Whether the preamble gives each line of an `either` page two lights that cross (CROSSED_PAIRS)."""
    return way_of(puzzle) == "either" and bool(CROSSED_PAIRS.search(preamble_grants.stated(puzzle)))


def pair_fault(puzzle, letters, item):
    """What is wrong with a solved line of a crossed_pairs() page, or None. Its clue's two counts cut its answer in two, and somewhere
    in the grid one part reads across and the other down through a square of it."""
    counts, answer = enumeration.counts((item.get("clue") or {}).get("enumeration")), item["solution"]
    if len(counts) != 2 or sum(counts) != len(answer):
        return f"{answer} is not two answers of the counts its clue prints"

    def places(word):
        return [[{(x + k * dx, y + k * dy) for k in range(len(word))} for (x, y) in letters
                 if all(letters.get((x + k * dx, y + k * dy)) == ch for k, ch in enumerate(word))] for dx, dy in ((1, 0), (0, 1))]

    one, other = places(answer[:counts[0]]), places(answer[counts[0]:])
    return None if any(a & b for way in (0, 1) for a in one[way] for b in other[1 - way]) else (
        f"{answer[:counts[0]]} and {answer[counts[0]:]} do not read one across and one down through a square they share")


#: The lights of the finished diagram are the same upside down (Listener 3575).
SAME_TURNED = re.compile(r"\b(?:the )?(?:diagram|grid) has 180(?:-degree|\s?°| degrees?(?: of)?)(?: rotational)? symmetry\b", re.I)


def successive_pairs(puzzle):
    """Whether each line of an `either` page clues two answers whose numbers follow one another, the page printing no count and no
    number (unclued_counts.SUCCESSIVE_PAIRS)."""
    return way_of(puzzle) == "either" and bool(unclued_counts.SUCCESSIVE_PAIRS.search(preamble_grants.stated(puzzle)))


def successive_faults(puzzle, letters, items):
    """What is wrong with the solved lines of a successive_pairs() page. Each solution is its two answers, that of the lower number first,
    and the cut is where both read across or down; through the whole list each answer begins later in reading order than the one
    before it, as numbers do. Of a diagram the same upside down, every answer's squares turned are some answer's."""
    def places(word):
        return [tuple((x + k * dx, y + k * dy) for k in range(len(word))) for dx, dy in ((1, 0), (0, 1)) for (x, y) in letters
                if all(letters.get((x + k * dx, y + k * dy)) == ch for k, ch in enumerate(word))]

    def later(one, other):
        return one[0][::-1] < other[0][::-1]

    pairs = [(k, item["solution"], [(a, b) for cut in range(2, len(item["solution"]) - 1) for a in places(item["solution"][:cut])
                                    for b in places(item["solution"][cut:]) if later(a, b)])
             for k, item in enumerate(items, 1) if item.get("solution") and not unlaid(item)]
    if bare := [f"openGrid: line {k}: {answer} is not two answers, the lower number first, that each read across or down in the grid"
                for k, answer, found in pairs if not found]:
        return bare
    laid = {()}     # every way the lines so far can lie
    for k, answer, found in pairs:
        laid = {(*before, a, b) for before in laid for a, b in found if not before or later(before[-1], a)}
        if not laid:
            return [f"openGrid: line {k}: the two answers in {answer} do not begin after those of the lines before, so the pairs are not in order of number"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if len(pairs) < len(items) or not SAME_TURNED.search(puzzle.get("preamble") or "") or any(
            {tuple((cols - 1 - x, rows - 1 - y) for x, y in reversed(light)) for light in lights} == set(lights) for lights in laid):
        return []
    return ["openGrid: the page's diagram is the same upside down, and the answers' lights are not"]


def ignored_said(puzzle):
    """How many clues the preamble has the solver ignore for filling the grid (IGNORED), or None."""
    said = IGNORED.search(preamble_grants.stated(puzzle))
    return said and (int(said[1]) if said[1].isdigit() else NUMBER_WORDS[said[1].lower()])


#: A page of numbers each square of which holds one, up to the last of a range: "A number in the range 1 to 25 is to be entered in
#: each cell" (Listener 4062).
NUMBER_A_SQUARE = re.compile(r"\bnumbers? in the range \d+ to (\d+) (?:is|are) to be entered in each (?:cell|square)\b", re.I)


def forced_overlap(puzzle):
    """The first two lines of one list that the page itself lays over one square, (number, the later number), or None: the
    earlier one's printed count takes it past the square of the later one's number, along its row or column. Read where each
    square holds one letter, so that a count is a line's squares, or a number of a stated range (NUMBER_A_SQUARE), so that a line has
    no fewer squares than its digits need."""
    ranged = NUMBER_A_SQUARE.search(preamble_grants.stated(puzzle)) if puzzle.get("numeric") is True else None
    if full_squares.fill_finds(puzzle) and not ranged:
        return None
    most = len(ranged[1]) if ranged else 1
    start, ends = starts(puzzle), []
    for item, to in headings(puzzle):
        many = (item["clue"].get("enumeration") or "") if to and not item.get("noAnswer") else ""
        if (n := sum(map(int, re.findall(r"\d+", many)))) and len(at := start.get(item["label"]) or ()) == 1:
            ends.append((item["label"], to, at[0], -(-n // most)))
    for name, to, (x, y), n in ends:
        for other, way, (u, v), _ in ends:
            if way == to and (v == y and 0 < u - x < n if to == "across" else u == x and 0 < v - y < n):
                return name, other
    return None


#: A `plain` page whose lines across, below a line the page prints, go up or down a row as they run: "Below the line, answers reading
#: across may drift gently up and down" (Listener 3418).
DRIFTS = re.compile(r"\bbelow\s+the\s+line\b[^.;]{0,40}\bacross\b[^.;]{0,20}\bdrift\b", re.I)
#: What such a page says of its lines together: the clues are in the order of the squares their answers start at, and the whole
#: lay-out is its own mirror image.
START_ORDER = re.compile(r"\bclues\s+are\s+given\s+in\s+normal\s+order\b[^.;]*\bstarting\s+points\b", re.I)
MIRRORED = re.compile(r"\barrangement\s+of\s+answers\s+is\s+symmetrical\s+about\s+a\s+central\s+vertical\s+axis\b", re.I)


def drift_page_faults(puzzle):
    """What is wrong with a page's `drift`, {"words", "after"}, solved or not: the preamble says those words, and the one line the page
    prints in its grid runs the whole way across under the first `after` rows."""
    said = puzzle["openGrid"]["drift"]
    if way_of(puzzle) != "plain" or said["words"] not in (puzzle.get("preamble") or "") or not DRIFTS.search(said["words"]):
        return ["openGrid: `drift` is of a `plain` page whose preamble says that answers across drift up and down below the line"]
    (cols, rows), after = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), said["after"]
    if not 0 < after < rows or puzzle.get("bars") != ["b" * cols if y == after - 1 else "." * cols for y in range(rows)]:
        return [f"openGrid: `drift`: the one line the page prints across its grid is not under row {after}"]
    return []


def drift_runs(letters, answer, to, after):
    """The ways `answer` lies in the `letters` of a page whose lines drift `after` so many rows, each the squares of its letters: down a column,
    over the line, which is no bar; or across, along one row above the line, and below it a column on at each letter and in the same row or the next
    one up or down, never over the line."""
    found = [[sq] for sq, part in letters.items() if part == answer[0]]
    for ch in answer[1:]:
        found = [[*run, (x + dx, y + dy)] for run in found for x, y in run[-1:]
                 for dx, dy in ([(0, 1)] if to == "down" else [(1, 0)] if y < after else [(1, -1), (1, 0), (1, 1)])
                 if letters.get((x + dx, y + dy)) == ch and (to == "down" or (y + dy < after) == (y < after))]
    return found


def drift_faults(puzzle, letters, lines):
    """What is wrong with the solved `lines` [(line, its list)] of a page whose lines `drift`: each lies somewhere in the grid (drift_runs),
    and once all are solved some line runs through every square, and they stand in order and mirror one another where the preamble
    says so (START_ORDER, MIRRORED)."""
    after, cols = puzzle["openGrid"]["drift"]["after"], puzzle["dimensions"]["cols"]
    laid = [(k, item["solution"], to, drift_runs(letters, item["solution"], to, after))
            for k, (item, to) in enumerate(lines, 1) if item.get("solution") and not unlaid(item)]
    if out := [f"openGrid: line {k}: {answer} does not read {to} in the grid" for k, answer, to, runs in laid if not runs]:
        return out
    if not all(item.get("solution") for item, _ in lines):
        return []
    out, preamble = [], preamble_grants.stated(puzzle)
    if bare := sorted(set(letters) - {sq for *_, runs in laid for run in runs for sq in run}, key=lambda sq: sq[::-1]):
        out.append(f"openGrid: squares no line runs through: {bare[:5]}")
    if START_ORDER.search(preamble):
        last = {}
        for k, answer, to, runs in laid:
            later = [run[0][::-1] for run in runs if run[0][::-1] > last.get(to, (-1, -1))]
            if not later:
                out.append(f"openGrid: line {k}: {answer} starts before the {to} line above it in the list, and the clues are in the order of their starts")
                break
            last[to] = min(later)
    given = puzzle.get("uncluedPaths") or []
    if len(given) != unclued_said(puzzle):
        out.append(f"openGrid: {len(given)} unclued answers with their paths, and the preamble has {unclued_said(puzzle)} shaded")
    clued = {answer for _, answer, _, _ in laid}
    for item in given:
        run = [tuple(map(int, square.split(","))) for square in item["path"].split()]
        if item["solution"] in clued or run not in drift_runs(letters, item["solution"], "across", after):
            out.append(f"openGrid: unclued {item['solution']}: " + ("a clue has it" if item["solution"] in clued else "its path is not one it reads across in the grid"))
    if MIRRORED.search(preamble):
        shapes = {(to, frozenset(run)) for _, _, to, runs in laid for run in runs}
        out += [f"openGrid: line {k}: {answer} has no answer opposite it, and the arrangement is symmetrical" for k, answer, to, runs in laid
                if not any((to, frozenset((cols - 1 - x, y) for x, y in run)) in shapes for run in runs)]
    return out


def plain_faults(puzzle):
    """What is wrong with an `openGrid` whose way is one of EMPTY: no square prints a line's name (the names the list has are
    its own, "3" or "K", and say nothing of where a line starts; what else a square prints is `marked`), each line is
    in the Across or the Down list (`plain`) or under neither heading (`either`), and in a solved puzzle it reads along a row
    or down a column, past any square the setter leaves empty (`fullSquares`), and across no bar the page prints."""
    out, way = [], way_of(puzzle)
    if way == "edge":
        return edge_faults(puzzle)
    if way == "sum":
        return sum_faults(puzzle)
    if way == "joined":
        return barred_lights.joined_faults(puzzle, headings(puzzle))
    if way == barred_lights.SPANS:
        return barred_lights.spans_faults(puzzle, headings(puzzle))
    if way == "feet":
        return hexameters.faults(puzzle)
    if way == "games":
        return tennis_points.faults(puzzle)
    if odd := [name for name in ("wraps", "barred", "inwards", "built") if option(puzzle, name) and way not in OPTIONS[name]]:
        return [f"openGrid {way}: takes no `{odd[0]}`"]
    if "drift" in puzzle["openGrid"] and (why := drift_page_faults(puzzle)):
        return why
    if "spareTwos" in puzzle["openGrid"] and not option(puzzle, "barred"):
        out.append("openGrid: `spareTwos` is of a page whose bars mark every light (`barred`)")
    if "ignored" in puzzle["openGrid"] and (way not in ("plain", "either") or ignored_said(puzzle) != puzzle["openGrid"]["ignored"]):
        out.append("openGrid: `ignored` is the count a plain page's preamble gives of clues to be ignored for filling the grid")
    names = [name for row in puzzle["squareLabels"] for name in row]
    # The clues of an `either` page may call the squares by number: then each has its own, in reading order. A `string`'s
    # numbers are its two ends.
    counted = way == "either" and names == [str(n) for n in range(1, len(names) + 1)]
    if way != "string" and any(names) and not counted:
        out.append(f"openGrid {way}: the page prints no number, so no squareLabels")
    lines, entries = headings(puzzle), puzzle["entries"]
    size = puzzle["dimensions"]
    if option(puzzle, "inwards") and (why := unclued_counts.inwards_misfit([item for item, _ in lines], size["rows"], size["cols"])):
        out.append(f"openGrid: {why}")
    if option(puzzle, "morse"):     # the lettered lines come first, under neither heading
        many = len(lattice(puzzle))
        out += morse_faults(puzzle, [item for item, _ in lines[:many]])
        lines = [(item, "drawn" if k < many else at) for k, (item, at) in enumerate(lines)]
    if way == "either":
        if any(at for _, at in lines):
            out.append("openGrid either: a list headed Across or Down says which way its answers run")
    elif way in ("plain", "cyclic") and (lost := [k for k, (_, at) in enumerate(lines, 1) if not at]):
        out.append(f"openGrid {way}: lines in neither an Across nor a Down list: {lost[:5]}")
    if option(puzzle, "built"):
        if more := sorted(set(puzzle["openGrid"]) - {"way", "built", "strip"}):
            return [*out, f"openGrid: a grid the solver builds takes no `{more[0]}`"]
        # a row of the sheet left wholly empty has no solution, only its squares listed as empty (puzzle_io.puzzle_is_solved)
        done = {(s["x"], s["y"]): "" for s in puzzle.get("fullSquares") or [] if s.get("empty")}
        done |= {sq: part for e in entries for sq, part in zip(cells(e), parts(e))}
        whole = any(e.get("solution") for e in entries) and all(sq in done for e in entries for sq in cells(e))
        return out + built_grid.faults(puzzle, [at for _, at in lines], done if whole else None,
                                       [(item["solution"], at) for item, at in lines if item.get("solution") and not unlaid(item)],
                                       [item.get("path") for item, _ in lines if not unlaid(item)])
    if "fault" in puzzle["openGrid"] and not out:
        return fault_faults(puzzle, not all(one.get("solution") for one in (*entries, *(item for item, _ in lines)))) if way == "either" else [
            f"openGrid {way}: takes no `fault`"]
    if out:
        return out
    if way == "cyclic":
        return cyclic_faults(puzzle)
    if way == "dial":
        return dial_faults(puzzle)
    full = all(e.get("solution") for e in entries)
    letters = {sq: ch for e in entries for sq, ch in zip(cells(e), parts(e))} if full else None
    if option(puzzle, "barred"):
        # a count the paper printed wrong is held to the runs as its row reads it (source_rows.PRINTED_COUNT_WRONG)
        meant = source_rows.meant_lines(puzzle, [item for item, _ in lines])
        out += barred_lights.faults(puzzle, letters, [(item, at) for item, (_, at) in zip(meant, lines, strict=True)
                                                      if not (apart_of(puzzle) and item.get("notEntered"))])     # (those build a grid of their own)
    if not full:
        return out
    if takes_parts(puzzle):
        return out + split_faults(puzzle, letters)
    if two_fills(puzzle):
        return out + two_fill_faults(puzzle, letters)
    if "drift" in puzzle["openGrid"]:
        return out + drift_faults(puzzle, letters, lines)
    runs = lines_of(puzzle, letters)
    lines = [(item, at) for item, at in lines if not item.get("solution") or kept_letters.entered(puzzle, item["solution"])]
    laid = [item.get("solution") for item, _ in lines if not unlaid(item)]     # what is in the grid to run through it
    if way == "string" and all(item.get("solution") for item, _ in lines) and (
            bare := pairs_unread(puzzle, letters, laid)):
        out.append(f"openGrid: squares of several letters that no line runs through both across and down: {bare[:5]}")
    if way in ("plain", "either") and "blocksToAdd" in puzzle and UNUSED.search(puzzle.get("preamble") or "") \
            and all(item.get("solution") for item, _ in lines) \
            and (bare := unread_letters(puzzle, letters, [(item, at) for item, at in lines if not unlaid(item)])):
        out.append(f"openGrid: the page has every unused square blacked out, and no line reads through {bare[:5]}")
    if way in ("plain", "either") and "blocksToAdd" in puzzle and HALF_TURN.search(puzzle.get("preamble") or "") \
            and (odd := unpaired(puzzle, letters)):
        out.append(f"openGrid: the page's diagram is the same upside down, and the squares left empty at {odd[:5]} face a letter")
    if way in ("plain", "either") and kept_letters.stated(puzzle) and "bars" not in puzzle and all(item.get("solution") for item, _ in lines):
        cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
        out += kept_letters.cut_faults(puzzle, ["".join(letters.get((x, y), " ") for x in range(cols)) for y in range(rows)],
                                       laid)
    if crossed_pairs(puzzle):
        return out + [f"openGrid: line {k}: {why}" for k, (item, _) in enumerate(lines, 1)
                      if item.get("solution") and not unlaid(item) and (why := pair_fault(puzzle, letters, item))]
    if successive_pairs(puzzle):
        return out + successive_faults(puzzle, letters, [item for item, _ in lines])
    if option(puzzle, "inwards"):
        return out + inward_faults(puzzle, letters, [item for item, _ in lines])
    unread = [f"openGrid: line {k}: {item['solution']} does not read {at or 'across or down'} in the grid"
              for k, (item, at) in enumerate(lines, 1)
              if item.get("solution") and not unlaid(item) and at != "drawn" and not any(
                  runs_in(item["solution"], run, option(puzzle, "wraps")) for run in runs[at])]
    if "ignored" in puzzle["openGrid"] and all(item.get("solution") for item, _ in lines):
        many = puzzle["openGrid"]["ignored"]
        unread = [] if len(unread) == many else [
            f"openGrid: the preamble has {many} of the answers left out of the grid, and {len(unread)} do not read in it", *unread]
    return out + unread


def lattice(puzzle):
    """The lines of crosses of a `morse` page, in the order of their clues, each the sides of squares along it, (x, y, "r" the
    right side of that square or "b" the lower one; -1 is before the first): upright ones, left to right, then level ones."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return [[(x - 1, y, "r") for y in range(rows)] for x in range(cols + 1)] + [
        [(x, y - 1, "b") for x in range(cols)] for y in range(rows + 1)]


def in_morse(answer):
    """The dots and dashes of `answer`, run together."""
    return "".join(MORSE.get(ch, "?") for ch in answer)


def morse_faults(puzzle, drawn):
    """What is wrong with a `morse` page (Listener 1569), whose crosses stand at the corners of the squares: each line of crosses
    has a clue named by a letter (`drawn`), whose answer in Morse, with no gap, puts one dot or dash between each two crosses, and a
    dash is a bar. In a solved puzzle the runs of three squares or more between the bars are the answers of the Across and the
    Down list, each in the order of their first squares, row by row."""
    lines, numbered = lattice(puzzle), headings(puzzle)[len(drawn):]
    if len(drawn) != len(lines) or not all(re.fullmatch("[A-Za-z]", item.get("label") or "") for item in drawn) \
            or len({item["label"] for item in drawn}) != len(drawn) or any(at for _, at in headings(puzzle)[:len(drawn)]):
        return [f"openGrid morse: the first {len(lines)} clues are not of its lines of crosses, each named by a letter, under neither heading"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if puzzle.get("bars") or [e["length"] for e in puzzle["entries"]] != [cols] * rows:
        return ["openGrid morse: the page prints a bar or a black square, where its dashes are the bars"]
    out = [f"openGrid morse: {item['label']}: {item['solution']} is {len(in_morse(item['solution']))} dots and dashes, for {len(line)} spaces"
           for item, line in zip(drawn, lines) if item.get("solution") and len(in_morse(item["solution"])) != len(line)]
    if out or not all(item.get("solution") for item, _ in headings(puzzle)) or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    shut = {side for item, line in zip(drawn, lines) for side, sign in zip(line, in_morse(item["solution"])) if sign == "-"}
    letters = {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), parts(e))}
    for way, side, runs in (("across", "r", [[(x, y) for x in range(cols)] for y in range(rows)]),
                            ("down", "b", [[(x, y) for y in range(rows)] for x in range(cols)])):
        cut = []
        for run in runs:
            ends = [i + 1 for i, sq in enumerate(run) if i + 1 == len(run) or (*sq, side) in shut]
            cut += [(run[a][::-1], "".join(letters[sq] for sq in run[a:b])) for a, b in zip([0, *ends], ends)]
        # A list is in the order of its answers' first squares, row by row, the down answers' too.
        want, said = [word for _, word in sorted(cut) if len(word) > 2], [item["solution"] for item, at in numbered if at == way]
        if want != said:
            k = next((k for k, (a, b) in enumerate(zip(want, said)) if a != b), min(len(want), len(said)))
            out.append(f"openGrid morse: the bars cut {len(want)} answers {way}, and its list has {len(said)}: number {k + 1} is "
                       f"{(want[k:] or ['none'])[0]} in the grid and {(said[k:] or ['none'])[0]} in the list")
    return out


def cyclic_faults(puzzle):
    """What is wrong with a `cyclic` page (Listener 1774, 1931, 2069): each row and each column is a ring of whole words,
    clued together under the letter at its edge ("B2", or one line "B" for them all, its words run together). In a solved
    puzzle the words, laid end to end in the order of their clues, go once round it from some square. Where a label says
    "R" or "(Rev)" the words are in the reverse order, or the word it is on is backwards."""
    edges, out, under = puzzle.get("edgeLabels") or {}, [], {}
    names = {"across": (edges.get("left") or {}).get("labels") or [], "down": (edges.get("top") or {}).get("labels") or []}
    for item, at in headings(puzzle):
        m = re.fullmatch(r"([A-Z])(\d*)(R| \(Rev\))?", item.get("label") or "")
        if not m or m[1] not in names[at]:
            out.append(f"openGrid cyclic: {item.get('label')} {at} names no line by the letter at its edge")
        else:
            under.setdefault((at, names[at].index(m[1])), []).append((item, m[2], bool(m[3])))
    for at, letters in names.items():
        for k, letter in enumerate(letters):
            if [n for _, n, _ in under.get((at, k), ())] not in ([""], ["1", "2", "3"]):
                out.append(f"openGrid cyclic: {letter} {at} has not its three clues, or one line for them all")
    if out or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    runs = lines_of(puzzle, {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), parts(e))})
    for (at, k), items in under.items():
        ring = runs[at][k]
        words = [item.get("solution") for item, _, _ in items]
        if not all(words):
            continue
        if len(items) == 1:
            n = len(ring) // 3
            words = [words[0][i:i + n] for i in range(0, len(words[0]), n)]
        orders = [words]
        if any(back for _, _, back in items):
            orders = [words[::-1]] + [[word[::-1] if back else word for word, (_, _, back) in zip(words, items)]] * (len(items) > 1)
        if not any(len(laid := "".join(order)) == len(ring) and laid in ring * 2 for order in orders):
            out.append(f"openGrid: {items[0][0]['label']} {at}: {' '.join(words)} does not go round {ring}")
    return out


def same_names(listed, printed):
    """Whether a list names its clues by just the numbers and letters that the diagram prints, each once (`ownNames` is of no such list)."""
    listed, printed = sorted(map(str, listed)), sorted(map(str, printed))
    return listed == printed and len(set(printed)) == len(printed)


def typed_way(text):
    """The `openGrid` a row of tools/data/listener_open_eye.tsv says: its way, "" for a page that says none (true), and "own-names" for one whose list names
    its clues otherwise than the diagram does (`ownNames`), and after `edge` the order of the clues that share a name, "wraps" where a line goes on over the edge, and the part of the grid a
    list is read in, as its first column and row and its size: "edge any across=0,0,9,9 down=10,0,9,9". `unclued-down=b,d,n` names
    the lines of a list the preamble says are unclued without saying which (unclued_faults).
    "bars-counted" says the labels of an `edge` page count the bars of their lines (counted_faults), and "crosses" that its first clues are to the
    strokes drawn over the squares (cross_faults).
    After another way, its OPTIONS: "cardinal stops unprinted", "plain morse", and after `cited` the `sheets` of a map (sheets_of):
    "cited sheets=U:0,0,3,4,73;Q:3,0,10,4,03". ValueError for anything else."""
    if not text:
        return True
    if text == "own-names":
        return {"ownNames": True}
    way, *more = text.split()
    if way != "edge":
        if way == "cited" and len(more) == 1 and (m := re.fullmatch(rf"sheets=([A-Z]:{SHEET.pattern}(?:;[A-Z]:{SHEET.pattern})*)", more[0])):
            pairs = [sheet.split(":") for sheet in m[1].split(";")]
            if len(dict(pairs)) == len(pairs):
                return {"way": way, "sheets": dict(pairs)}
        spare = "spare-twos" in more    # the row's words are then the preamble's, for `spareTwos` (file_typed_pages.open_puzzle)
        more = [word for word in more if word != "spare-twos"]
        if way not in WAYS or any(way not in OPTIONS.get(word, ()) for word in more) or spare and "barred" not in more:
            raise ValueError(f"no way an open grid is read: {text!r}")
        return {"way": way, **dict.fromkeys(more, True), **({"spareTwos": True} if spare else {})}
    out = {"way": way}
    for word in more:
        if word in ORDERS and "order" not in out:
            out["order"] = word
        elif word == "wraps":
            out["wraps"] = True
        elif word == "runs-on":
            out["runsOn"] = True
        elif word == "whole":
            out["whole"] = True
        elif word == "bars-counted":
            out["barsCounted"] = True
        elif word == "crosses":
            out["crosses"] = True
        elif word in ("plain=across", "plain=down") and "plain" not in out:
            out["plain"] = word[6:]
        elif m := re.fullmatch(r"(across|down)=(\d+),(\d+),(\d+),(\d+)", word):
            out[m[1]] = [int(n) for n in m.groups()[1:]]
        elif (m := re.fullmatch(r"unclued-(across|down)=([^,\s]+(?:,[^,\s]+)*)", word)) and m[1] not in out.get("unclued", ()):
            out.setdefault("unclued", {})[m[1]] = m[2].split(",")
        else:
            raise ValueError(f"no word of an edge page: {word!r}")
    if "order" not in out:
        raise ValueError(f"an edge page says the order of the clues that share a name, one of {', '.join(ORDERS)}: {text!r}")
    return out


def counted_label(item):
    """(name, bars, whether it is entered in reverse) of a line of an `edge` page whose labels count bars (`barsCounted`), or None."""
    m = BARS_COUNTED.fullmatch(item.get("label") or "")
    return m and (m[1], int(m[2]), bool(m[3]))


def edge_label(puzzle, item):
    """The name a line of an `edge` page gives its row or column: its label, less the count of bars after it (`barsCounted`)."""
    told = counted_label(item) if puzzle["openGrid"].get("barsCounted") else None
    return told[0] if told else item.get("label")


def strokes_crossed(puzzle):
    """[(squares, squares)] of each two of a page's `drawn` diagonal strokes that cross in the middle of a square (Listener 3372), or None where
    a stroke is no diagonal or does not cross exactly one other."""
    runs = []
    for stroke in puzzle.get("drawn") or []:
        ends = stroke.get("points") or []
        if len(ends) != 2 or abs(ends[0][0] - ends[1][0]) != abs(ends[0][1] - ends[1][1]) or ends[0][0] == ends[1][0]:
            return None
        (x, y), (u, v) = [[int(n) for n in end] for end in ends]
        runs.append([(x + (k if u > x else -k), y + (k if v > y else -k)) for k in range(abs(u - x) + 1)])

    def cross(a, b):
        lean = [(r[1][0] - r[0][0]) * (r[1][1] - r[0][1]) for r in (a, b)]
        return lean[0] != lean[1] and bool({*a[1:-1]} & {*b[1:-1]})
    if any(len(run) < 3 for run in runs) or any(sum(cross(a, b) for b in runs) != 1 for a in runs):
        return None
    return [(a, b) for i, a in enumerate(runs) for b in runs[i + 1:] if cross(a, b)]


def counted_faults(puzzle):
    """What is wrong with an `edge` page each of whose labels says how many bars its row or column has, those printed among them, and
    whether it is entered in reverse, "b [6] (rev)" (`barsCounted`, Listener 3372). Each line's counts fill it from end to end, and so does its solution."""
    out, bars, size = [], puzzle.get("bars") or [], puzzle["dimensions"]
    if "barsToAdd" not in puzzle:
        out.append("openGrid edge: `barsCounted` is of a page whose solver adds the bars (`barsToAdd`)")
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))} if all(e.get("solution") for e in puzzle["entries"]) else {}
    for item, way, squares, _ in edge_lines(puzzle):
        if not squares:
            continue
        told, label = counted_label(item), item["label"]
        if not told:
            out.append(f"openGrid edge: {label} says no count of bars")
            continue
        drawn = sum(bars[y][x] in ("r+" if way == "across" else "b+") for x, y in squares) if bars else 0
        # a bar stands between two squares side by side of the row or column, and the sides of the grid are none
        if not drawn <= told[1] < (size["cols"] if way == "across" else size["rows"]):
            out.append(f"openGrid edge: {label} counts {told[1]} bars, and {drawn} are printed in its {len(squares)} squares")
        # "(1,4,4 apostrophe)" is no count by itself, and stays at the end of its clue's words
        counts = [int(n) for n in re.findall(r"\d+", item["clue"].get("enumeration") or item["clue"]["text"].rpartition("(")[2])]
        if sum(counts) != len(squares):
            out.append(f"openGrid edge: the counts of {label} come to {sum(counts)}, and its line has {len(squares)} squares")
        row = "".join(letters.get(sq) or "" for sq in squares)
        if letters and item.get("solution") and item["solution"] != (row[::-1] if told[2] else row):
            out.append(f"openGrid: {label}: {item['solution']} does not fill {row}" + (" in reverse" if told[2] else ""))
    return out


def edge_lists(puzzle):
    """[(line, "across", "down" or None)] of an `edge` page: the list each line is printed in, as its heading says in any words
    ("ROWS", "Down (prime)"), or None."""
    out, at = [], None
    for item in puzzle.get("offGrid") or []:
        if item.get("heading"):
            said = {"across" if word[0] in "ar" else "down" for word in re.findall(
                r"\b(across|rows?|down|columns?)\b", item["heading"].lower())}
            at = said.pop() if len(said) == 1 else None
        out.append((item, at))
    return out


def corner_faults(puzzle):
    """What is wrong with a number and a letter in one square of an `edge` page (Listener 3586 prints "1" and "A" in its first): it is
    the first square of both the rows and the columns, and each other row's first square prints a name of the one kind, each other
    column's one of the other, the numbers running 1, 2, 3 ... and the letters in the order of the alphabet."""
    names = puzzle["squareLabels"]
    if not any(CORNER.fullmatch(name) for row in names for name in row):
        return []
    if sum(bool(CORNER.fullmatch(name)) for row in names for name in row) != 1 or not CORNER.fullmatch(names[0][0]):
        return ["openGrid edge: a number and a letter in one square are the names of the first row and the first column, in the first square"]
    number, letter = names[0][0].split()
    row, column = names[0][1:], [line[0] for line in names[1:]]
    counted, by_letter = (row, column) if "".join(row).isdigit() else (column, row)
    if [number, *counted] != [str(n) for n in range(1, len(counted) + 2)] or not all(re.fullmatch("[A-Za-z]", name) for name in by_letter) \
            or [letter, *by_letter] != sorted({letter, *by_letter}):
        return [f"openGrid edge: the first square prints {names[0][0]!r}, and the rows and the columns are not named one by the numbers, "
                "the other by the letters, in order"]
    return []


def square_name(puzzle, x, y, way):
    """The name a square prints for a line of an `edge` page that runs `way`: all it prints, or where that is a number and a letter the one
    of the kind the next line's first square has (corner_faults)."""
    said = puzzle["squareLabels"][y][x]
    if not CORNER.fullmatch(said):
        return said
    beside = [line[0] for line in puzzle["squareLabels"][1:]] if way == "across" else puzzle["squareLabels"][0][1:]
    return said.split()[0 if "".join(beside[:1]).isdigit() else 1]


def edge_names(puzzle, way):
    """[(name, squares)] of the lines of an `edge` page that run `way`, in the part of the grid that list is read in. A line's
    name is what the page prints at the end of its row or column (`edgeLabels`), or in its first square, whence it runs to the
    next bar (Listeners 2604, 4177), or, `whole`, past any (3738). Where the page prints neither, its lists count the rows and the
    columns (3852). The lines of a list that is `plain` have no names."""
    size, said = puzzle["dimensions"], puzzle["openGrid"]
    if said.get("plain") == way:
        return []
    x, y, cols, rows = said.get(way) or (0, 0, size["cols"], size["rows"])
    across, bars = way == "across", puzzle.get("bars")
    lines = ([[(i, j) for i in range(x, x + cols)] for j in range(y, y + rows)] if across else
             [[(i, j) for j in range(y, y + rows)] for i in range(x, x + cols)])
    edges = [labels[y if across else x:] for side in (("left", "right") if across else ("top", "bottom"))
             if (labels := ((puzzle.get("edgeLabels") or {}).get(side) or {}).get("labels"))]
    out = [(name, line) for k, line in enumerate(lines) for name in dict.fromkeys(e[k] for e in edges) if name]
    printed = [(line[k:], name) for line in lines for k, (i, j) in enumerate(line) if (name := square_name(puzzle, i, j, way))]
    # with no bars, and each of the lines named in its first square, the names further along are those of the lines that cross (3748)
    if not any(set(row) - {"."} for row in bars or []) and all(puzzle["squareLabels"][line[0][1]][line[0][0]] for line in lines):
        printed = [(line, name) for line, name in printed if len(line) == (cols if across else rows)]
    for line, name in printed:
        stop = next((k for k, (i, j) in enumerate(line, 1) if bars and not said.get("whole") and bars[j][i] in ("r+" if across else "b+")), len(line))
        out.append((name, line[:stop]))
    return out if edges or any(map(any, puzzle["squareLabels"])) else [(str(k), line) for k, line in enumerate(lines, 1)]


def whole_lines(puzzle):
    """{line id: its squares} of an `edge` page each of whose lines fills its row or column from end to end, by the preamble's words
    (WHOLE_LINE: as many as there are clues, rows and columns), or {}: its printed solution has every answer whole."""
    said, size = WHOLE_LINE.search(puzzle.get("preamble") or ""), puzzle["dimensions"]
    if way_of(puzzle) != "edge" or not said or puzzle["openGrid"].get("order") == "first" or option(puzzle, "runsOn"):
        return {}
    lines = [tuple(squares or ()) for _, _, squares, _ in edge_lines(puzzle)]
    if not number(said[1]) == len(set(lines)) == len(lines) == size["cols"] + size["rows"] or () in lines or any(
            set(row) - {"."} for row in puzzle.get("bars") or ()):
        return {}
    return {cid: squares for (cid, _), squares in zip(off_grid(puzzle), lines)}


def edge_lines(puzzle):
    """[(line, the list it is in, squares or None, whether they are its own)] of an `edge` page: the squares its name has, or
    None where no line or more than one has it, or its list is `plain`. They are not its own where the page leaves its row to the
    solver (`first`)."""
    named, out, seen = {way: edge_names(puzzle, way) for way in ("across", "down")}, [], set()
    for item, at in edge_lists(puzzle):
        found = [(way, squares) for way in ((at,) if at else named) for name, squares in named[way] if name == edge_label(puzzle, item)]
        way, squares = found[0] if len(found) == 1 else (at, None)
        key = way, tuple(squares or ())
        out.append((item, way, squares, puzzle["openGrid"].get("order") != "first" or key not in seen))
        seen.add(key)
    return out


def placed(row, words, order, ring=False):
    """Whether `words` all read in `row`, its letters in order with " " where none runs on, sharing no square, in the order given
    (`printed`) or any. On a `ring` the row's end runs on to its start."""
    n = len(row)

    def go(left, used, first, last):
        if not left:
            return True
        word, rest = left[0], left[1:]
        for at in range(n if ring else n - len(word) + 1):
            squares = {(at + i) % n for i in range(len(word))}
            if len(word) > n or "".join(row[(at + i) % n] for i in range(len(word))) != word or squares & used:
                continue
            place = at if first is None or not ring else (at - first) % n
            if place > last and go(rest, used | squares, at if first is None else first, 0 if ring and first is None else place):
                return True
        return False
    return any(go(list(some), set(), None, -1) for some in ([words] if order == "printed" else permutations(words)))


def tilings(contents, words):
    """The letters `words` take from a row or column of `contents`, {its place: [the letters its square holds]}, whose end runs on
    to its start, each way they fill it whole with one letter of every square: [the letters read, by place]."""
    n, out = len(contents), []
    if sum(map(len, words)) != n:
        return out
    for some in permutations(words[1:]):
        text = "".join([*words[:1], *some])
        for at in range(n):
            read = "".join(text[(k - at) % n] for k in range(n))
            if read not in out and all(ch in contents[k] for k, ch in enumerate(read)):
                out.append(read)
    return out


def row_clash_faults(puzzle, said_only=False):
    """What is wrong with an `edge` page each of whose rows has one square where its across and its down answers put different
    letters, both of them written (`rowClash`, Listener 4019). The preamble says so in `words`. In a solved puzzle every row has
    one such square, of two different letters, they lie the same turned half round, and the letters in them read `reads` along the
    rows. Every row and column is its answers end to end, each square giving one letter to its row and one to its column: the
    same letter, and in a clash the one letter and the other. So a wrong answer shows at every square it runs through."""
    said, size = puzzle["openGrid"]["rowClash"], puzzle["dimensions"]
    if not puzzle["openGrid"].get("wraps") or puzzle["openGrid"].get("runsOn") or puzzle["openGrid"].get("order") == "first" or puzzle.get("bars"):
        return ["openGrid edge: `rowClash` is of a page with no bar whose rows and columns wrap, each clue under its own"]
    plain = " ".join((puzzle.get("preamble") or "").split())
    if said["words"] not in plain or not ROW_CLASH.search(said["words"]):
        return ["openGrid edge: `rowClash` quotes the preamble's words that each row has one square where answers clash, symmetrically"]
    if said_only:
        return []
    held = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    clash = sorted((sq for sq, part in held.items() if len(part) != 1), key=lambda sq: sq[::-1])
    if [y for _, y in clash] != list(range(size["rows"])) or any(len(set(held[sq])) != 2 or len(held[sq]) != 2 for sq in clash):
        return ["openGrid edge: the page has one square of two different letters in each row, and the grid has them at "
                + ", ".join(f"{sq} {held[sq] or 'empty'}" for sq in clash)]
    out = []
    if {(size["cols"] - 1 - x, size["rows"] - 1 - y) for x, y in clash} != set(clash):
        out.append("openGrid edge: the clashes are not the same turned half round")
    if (got := "".join(held[sq] for sq in clash)) != "".join(re.findall("[A-Z]", said["reads"].upper())):
        out.append(f"openGrid edge: the clashes read {got}, not {said['reads']}")
    # each clash is the only one of its row, so the columns can be judged one at a time
    under, left = {}, {}
    for item, way, squares, _ in edge_lines(puzzle):
        under.setdefault((way, tuple(squares)), []).append(item.get("solution") or "")
    for (way, squares), words in sorted(under.items()):     # the rows first
        reads = tilings([held[sq] for sq in squares], words)
        if way == "across":
            at = next(k for k, sq in enumerate(squares) if sq in clash)
            left[squares[at]] = {held[squares[at]].replace(read[at], "") for read in reads}
        else:
            reads = [read for read in reads if all(ch in left.get(sq, ch) for ch, sq in zip(read, squares))]
        if not reads:
            out.append(f"openGrid edge: {' '.join(words)} {way} do not fill {'/'.join(held[sq] for sq in squares)}, with one letter "
                       "of each clash and the other left for the answer that crosses it")
    return out


def before_fault(puzzle):
    """{square: its letters, one or two} of the grid the clues are of, on a page whose `fault` parts it in two plates: the solved
    grid with the plate left of the fault's column a row lower again, and in that column the `pairs`."""
    fault, held = puzzle["openGrid"]["fault"], {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), e["solution"])}
    return {**{(x, y + (x < fault["column"])): ch for (x, y), ch in held.items() if x != fault["column"]},
            **{(fault["column"], y): pair for y, pair in enumerate(fault["pairs"])}}


def fault_faults(puzzle, said_only=False):
    """What is wrong with an `either` page whose grid breaks along one column, the plate left of it a row up (`fault`, Listener 4122).
    The preamble says so in `words`, and that each square of the column then takes a new pair of letters, which are added. In a
    solved puzzle those sums are the column's letters; the first letters of the old pairs and one letter more make the last word
    that the page `spells`; and in the grid before the break every answer reads in one place, the across ones first and each
    list in the order of its squares, as clues are numbered; they leave no letter out, and lie the same turned half round.
    So a wrong answer, pair or shift shows: nothing of the grid before the break is taken on trust."""
    fault, size = puzzle["openGrid"]["fault"], puzzle["dimensions"]
    if puzzle.get("bars") or not 0 < fault["column"] < size["cols"] - 1 or len(fault["pairs"]) != size["rows"] + 1 or any(
            len(pair) != 2 for pair in fault["pairs"][1:-1]):
        return ["openGrid either: `fault` is of a page with no bar: a column inside the grid, and the letters there of each row before the "
                "break, one row more than the grid has, two letters in all but the first and the last"]
    if fault["words"] not in " ".join((puzzle.get("preamble") or "").split()) or not NEW_PAIRS.search(fault["words"]):
        return ["openGrid either: `fault` quotes the preamble's words that the grid is constrained to fit and makes new pairs of letters"]
    if said_only:
        return []
    pairs, column = fault["pairs"], fault["column"]
    out, size_was = [], (size["cols"], size["rows"] + 1)
    held = {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), e["solution"])}
    for y, (right, left) in enumerate(zip(pairs, pairs[1:])):
        if (summed := chr((ord(right[-1]) + ord(left[0]) - 2 * 64 - 1) % 26 + 65)) != held[column, y]:
            out.append(f"openGrid either: at the fault row {y + 1} adds {right[-1]} and {left[0]}, {summed}, and the grid has {held[column, y]}")
    first, word = "".join(pair[0] for pair in pairs if len(pair) == 2), fault["spells"].split()[-1]
    if first not in {word[:k] + word[k + 1:] for k in range(len(word))}:
        out.append(f"openGrid either: the first letters of the pairs are {first}, not those of {word} but one")
    was, laid = before_fault(puzzle), []
    for k, (item, _) in enumerate(headings(puzzle), 1):
        found = []
        for sq in was:
            for by in ((1, 0), (0, 1)):
                run, got = [], ""
                at = sq
                while at in was and len(got) < len(item["solution"]):
                    run, got, at = [*run, at], got + was[at], moved(at, by)
                if got == item["solution"]:
                    found.append((by[1], run))
        if len(found) != 1:
            out.append(f"openGrid either: line {k}: {item['solution']} reads in {len(found)} places of the grid before the break, not one")
        laid += found[:1]
    if out:
        return out
    if (order := [(down, run[0][::-1]) for down, run in laid]) != sorted(order):
        k = next(k for k, (a, b) in enumerate(zip(order, order[1:]), 2) if b < a)
        out.append(f"openGrid either: line {k} starts before the line above it, and the clues are in the normal order")
    if bare := sorted(set(was) - {sq for _, run in laid for sq in run}):
        out.append(f"openGrid either: no line runs through {bare[:5]} of the grid before the break")
    lies_at = {(down, *sorted(run)) for down, run in laid}
    if lies_at != {(down, *sorted((size_was[0] - 1 - x, size_was[1] - 1 - y) for x, y in run)) for down, run in laid}:
        out.append("openGrid either: the lines before the break do not lie the same turned half round")
    return out


def told_unclued(puzzle, name, way):
    """Whether the preamble says that the row or the column `name` has no clue ("except column 20, which is unclued")."""
    kind = r"(?:row|rank)" if way == "across" else r"(?:column|file)"
    return bool(re.search(rf"\b{kind}\s+{re.escape(name)}\b[^.;:)]{{0,40}}\bunclued\b", puzzle.get("preamble") or "", re.IGNORECASE))


#: The preamble's words for unclued lines it does not name, by the list they are missing from: "The unclued columns each contain
#: two words", "the unclued across entry is a relevant surname" (Listener 3832), "the three unclued rows".
UNCLUED_LINES = {way: re.compile(rf"\bthe\s+(?:{unclued_counts.COUNT}\s+)?un-?clued\s+(?:{kinds}|{way}\s+{unclued_counts.LIGHTS})\b", re.IGNORECASE)
                 for way, kinds in (("across", "rows?|ranks?"), ("down", "columns?|files?"))}


def unclued_faults(puzzle, bare):
    """What is wrong with the lines an `edge` page says the preamble leaves unclued without naming them (`unclued`, {list: names}).
    `bare`: {list: the names with no clue}. The names declared are those, every one and no other, so a clue lost in typing shows;
    the preamble speaks of unclued lines of that list, and of as many as it says: the number it gives, one where it says "column"
    or "entry", two or more where it says "columns"."""
    out, said = [], puzzle["openGrid"].get("unclued") or {}
    for way, names in said.items():
        if way not in UNCLUED_LINES or not names or len(set(names)) != len(names):
            return ["openGrid edge: `unclued` is {across or down: the names of its lines with no clue, each once}"]
        found = list(UNCLUED_LINES[way].finditer(preamble_grants.stated(puzzle)))
        many = {unclued_counts.number(m[1]) if m[1] else 0 if m[0].lower().endswith("s") else 1 for m in found}
        if not found:
            out.append(f"openGrid edge: the preamble says nothing of unclued lines {way}")
        elif sorted(names) != sorted(bare[way]):
            out.append(f"openGrid edge: `unclued` {way} names {', '.join(names)}, and those with no clue are {', '.join(bare[way]) or 'none'}")
        elif any(len(names) != n if n else len(names) < 2 for n in many):
            out.append(f"openGrid edge: {len(names)} unclued {way}, and the preamble says {found[0][0]!r}")
    return out


def told_mentioned(puzzle, name):
    """Whether the preamble tells an entry clued directly from one only "mentioned in another clue", and some clue does mention
    `name`, standing alone in its sum ("b - 2a - p": Listener 4177 prints no clue to p)."""
    return bool(re.search(r"\bclued directly or mentioned in another clue\b", puzzle.get("preamble") or "")) and any(
        re.search(rf"(?<!\w){re.escape(name)}(?!\w)", item["clue"].get("text") or "") for item, _ in edge_lists(puzzle))


def run_on(rows, under, order, ring=False):
    """The first of `rows` (each its letters, read_off), all read end to end, whose answers `under` it do not fit; None where all
    do. An answer begins in its own row, after the end of the one before it, and goes on into the next row where it does not
    end there: past the last row only on a `ring`, whose first answers then begin after its end. `order`: ORDERS."""
    text, at = "".join(rows), [0]
    for row in rows:
        at.append(at[-1] + len(row))

    def lay(floor):
        """(the row that does not fit, None), or (None, where the last answer ends), each answer as early as it can be."""
        end = floor
        for k, words in enumerate(under):
            ends = []
            for some in [words] if order == "printed" else permutations(words):
                place = max(end, at[k])
                for word in some:
                    place = (text * 2 if ring else text).find(word, place) + len(word)
                    if not at[k] + len(word) <= place < at[k + 1] + len(word):
                        break
                else:
                    ends.append(place)
            if words and not ends:
                return k, None
            end = min(ends) if words else end
        return None, end
    floor = 0
    while True:
        bad, end = lay(floor)
        if bad is not None or end - len(text) <= floor:
            return bad
        floor = end - len(text)


def clash_faults(puzzle, said_only=False):
    """What is wrong with an `edge` page that counts the squares where its across and its down answers put different letters, both
    of them written (`clashes`, Listener 4252). `words` is the preamble's for it, which counts them after the squares left blank. In a
    solved puzzle there are so many squares of two different letters, and one way to share each out, one letter to its row and
    the other to its column, by which every answer reads in its line and one of them runs through each clash both ways. So
    neither a wrong letter nor one letter too many can stand where no answer needs it."""
    said = puzzle["openGrid"]
    if any(name in said for name in ("wraps", "runsOn", "plain", "rowClash")) or said["order"] == "first" or puzzle.get("bars"):
        return ["openGrid edge: `clashes` is of a page with no bar whose rows and columns end at the edges, each clue under its own"]
    words = said["clashes"]["words"]
    first = preamble_grants.LEFT_EMPTY.search(words)
    told = first and preamble_grants.and_clashes(words, first.end())
    if not told or words not in preamble_grants.stated(puzzle) or told[0] > CLASHES_MOST:
        return [f"openGrid edge: `clashes` quotes the preamble's words that count the squares left blank and those with clashes, {CLASHES_MOST} at most"]
    if said_only:
        return []
    held = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    clash = sorted((sq for sq, part in held.items() if len(part) > 1), key=lambda sq: sq[::-1])
    if len(clash) != told[0] or any(len(held[sq]) != 2 or len(set(held[sq])) != 2 for sq in clash):
        return [f"openGrid edge: the preamble counts {told[0]} squares where two letters clash, and the grid has them at "
                + (", ".join(f"{sq} {held[sq]}" for sq in clash) or "none")]
    under, squares_of = {}, {}
    for item, way, squares, _ in edge_lines(puzzle):
        under.setdefault((way, item["label"]), []).append(item.get("solution") or "")
        squares_of[way, item["label"]] = squares
    out, fits = [], [dict(zip(clash, some)) for some in product((0, 1), repeat=len(clash))]
    for (way, label), words in under.items():
        squares = squares_of[way, label]
        mine, reads = [sq for sq in squares if sq in clash], {}

        def runs(some):
            """Whether the line's answers read in it, a clash giving the letter `some` has for it, and run through each one."""
            row = {sq: some.get(sq, held.get(sq, " ")) for sq in squares}
            return placed(read_off(puzzle, row, squares, way), words, said["order"]) and not any(
                placed(read_off(puzzle, {**row, sq: " "}, squares, way), words, said["order"]) for sq in mine)
        for turn in product((0, 1), repeat=len(mine)):
            reads[turn] = runs({sq: held[sq][k if way == "across" else 1 - k] for sq, k in zip(mine, turn)})
        if not any(reads.values()):
            out.append(f"openGrid: {label} {way}: {' '.join(words)} {'does' if len(words) == 1 else 'do'} not read in "
                       f"{'/'.join(held[sq] for sq in squares)}" + (", through one letter of each clash" if mine else ""))
        fits = [turn for turn in fits if reads[tuple(turn[sq] for sq in mine)]]
    return out or ([] if fits else ["openGrid edge: an across and a down answer read the same letter of a clash"])


def cross_faults(puzzle, letters, crossed):
    """What is wrong with the answers of a solved page's first lines (`crosses`): each has its own two strokes, one word along
    either, from either end, the longer first in its `solution`."""
    def ways(pair):
        reads = [["".join(letters.get(sq) or "" for sq in run)] for run in sorted(pair, key=len, reverse=True)]
        return {a + b for a in (reads[0][0], reads[0][0][::-1]) for b in (reads[1][0], reads[1][0][::-1])}
    told, fits = [item.get("solution") for item, _ in edge_lists(puzzle)[:len(crossed)]], [ways(pair) for pair in crossed]
    if any(all(not word or word in fit for word, fit in zip(told, some)) for some in permutations(fits)):
        return []
    return [f"openGrid edge: {' '.join(filter(None, told))} do not read along the strokes that cross, each pair of them one clue's"]


def edge_faults(puzzle):
    """What is wrong with an `edge` page (ORDERS): each line has the name of one row or column (edge_names), and no name of a list
    the page clues is left without one. In a solved puzzle the answers of the lines that share a name read in its row or
    column, no square used twice, in the order the page says; a line holding several answers in one has them as the grid does. Where
    they run on (`runsOn`) a line has the name of the row or column its answer begins in (run_on)."""
    said, size = puzzle["openGrid"], puzzle["dimensions"]
    if said.get("order") not in ORDERS:
        return [f"openGrid edge: `order` is one of {', '.join(ORDERS)}"]
    if said.get("runsOn") and (said["order"] == "first" or "plain" in said or any(map(any, puzzle["squareLabels"]))):
        return ["openGrid edge: `runsOn` is of whole rows and columns, named at the edge or by their count, in the order `printed` or `any`"]
    if off := [way for way in ("across", "down") if way in said and not (
            0 <= said[way][0] < said[way][0] + said[way][2] <= size["cols"]
            and 0 <= said[way][1] < said[way][1] + said[way][3] <= size["rows"])]:
        return [f"openGrid edge: the part {off[0]} is read in is not in the grid"]
    if corner := corner_faults(puzzle):
        return corner
    lines, free = edge_lines(puzzle), 0
    if said.get("crosses"):    # its first clues are to the strokes drawn over the squares, and say not which
        crossed = strokes_crossed(puzzle)
        free = len(crossed or ())
        if not free or any(squares for *_, squares, _ in lines[:free]) or not lines[free:]:
            return ["openGrid edge: `crosses` is of a page whose first list has a clue for each two strokes `drawn` across each other, and names no line"]
        lines = lines[free:]
    out = counted_faults(puzzle) if said.get("barsCounted") else []
    out += [f"openGrid edge: {item.get('label') or f'line {k}'} {at or ''}".rstrip() + " names no one row or column"
           for k, (item, at, squares, _) in enumerate(lines, 1) if not squares and not (at and at == said.get("plain"))]
    if "plain" in said and {said["plain"]} == {at for _, at, _, _ in lines}:
        out.append(f"openGrid edge: {said['plain']} is `plain`, and no other list names its lines")
    clued = {(at, edge_label(puzzle, item)) for item, at, _, _ in lines}
    names = {way: [name for name, _ in edge_names(puzzle, way)] for way in ("across", "down")}
    # A name printed in a square is of a line across, down or both, as the lists say.
    squared = {name for row in puzzle["squareLabels"] for label in row for name in label.split() or [""]}
    # where answers run on, one from the row before may fill a row in which none begins
    bare = {way: [name for name in dict.fromkeys(names[way]) if (way, name) not in clued
                  and not (name in squared and any(label == name for _, label in clued)) and not told_unclued(puzzle, name, way)
                  and not (name in squared and told_mentioned(puzzle, name))]
            if not said.get("runsOn") and any(at == way for at, _ in clued) else [] for way in names}
    out += unclued_faults(puzzle, bare)
    out += [f"openGrid edge: {name} {way} has no clue" for way in names if way not in (said.get("unclued") or ()) for name in bare[way]]
    if "rowClash" in said and not out:
        return row_clash_faults(puzzle, not all(e.get("solution") for e in puzzle["entries"]))
    if "clashes" in said and not out:
        return clash_faults(puzzle, not all(e.get("solution") for e in puzzle["entries"]))
    if out or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    if free:
        out += cross_faults(puzzle, letters, crossed)
    if said.get("barsCounted"):    # each line filled whole, which counted_faults has held to the grid
        return out
    ring, order = bool(said.get("wraps")), said["order"]
    under, loose, anywhere = {}, [], lines_of(puzzle, letters)
    for item, way, squares, own in lines:
        if unlaid(item):
            continue
        if way and way == said.get("plain"):
            if item.get("solution") and not any(runs_in(item["solution"], run, ring) for run in anywhere[way]):
                out.append(f"openGrid: {item['solution']} does not read {way} in the grid")
            continue
        if word := item.get("solution"):
            if own:
                under.setdefault((way, tuple(squares)), []).append((item, word))
            else:
                loose.append((item, word, way, tuple(squares)))
    if said.get("runsOn"):
        for way in names:
            rows = [(name, squares, under.get((way, tuple(squares)), [])) for name, squares in edge_names(puzzle, way)]
            bad = run_on([read_off(puzzle, letters, squares, way) for _, squares, _ in rows], [[word for _, word in items] for *_, items in rows],
                         order, ring)
            if bad is not None:
                out.append(f"openGrid: {rows[bad][0]} {way}: {' '.join(word for _, word in rows[bad][2])} do not read on from there in "
                           "the squares left")
        return out
    for (way, squares), items in under.items():
        # the first clue of a row is to the answer that stands whole in it, not cut by the edge
        row = read_off(puzzle, letters, squares, way)
        if not placed(row, [word for _, word in items], order, ring and not (order == "first" and way == "across")):
            out.append(f"openGrid: {items[0][0]['label']} {way}: {' '.join(word for _, word in items)} "
                       f"{'does' if len(items) == 1 else 'do'} not read in {row}")
    if out or not loose:
        return out
    return stray_faults(loose, under, {(way, tuple(squares)): read_off(puzzle, letters, squares, way)
                                       for way in names for _, squares in edge_names(puzzle, way)}, ring)


def stray_faults(loose, under, rows, ring):
    """What is wrong with the lines of a `first` page whose rows the solver finds, `loose` [(line, answer, list, the row its name
    has)]: each stands in a row of its own, not the one it is printed under, beside the answers `under` it."""
    fits = [[at for at, letters in rows.items() if at[0] == way and at[1] != own
             and placed(letters, [word, *(w for _, w in under.get(at, ()))], "any", ring)] for _, word, way, own in loose]
    held = {}

    def settle(k, tried):
        for at in fits[k]:
            if at not in tried:
                tried.add(at)
                if at not in held or settle(held[at], tried):
                    held[at] = k
                    return True
        return False
    return [f"openGrid: {item['label']} {way}: {word} reads in no other row left for it" for k, (item, word, way, _) in enumerate(loose)
            if not settle(k, set())]


def cited_squares(puzzle, label):
    """The squares that the label of a `sum` page's line names (CITED), its rows by the letters at the grid's left edge; None
    where it names none."""
    m, names = CITED.fullmatch(label or ""), ((puzzle.get("edgeLabels") or {}).get("left") or {}).get("labels") or []
    if not m or any(name not in names for name in (m[2], m[3], m[4]) if name):
        return None
    if m[1]:
        x, (top, end) = int(m[1]) - 1, sorted(map(names.index, m.group(2, 3)))
        squares = [(x, y) for y in range(top, end + 1)]
    else:
        y, (left, end) = names.index(m[4]), sorted(int(n) - 1 for n in m.group(5, 6))
        squares = [(x, y) for x in range(left, end + 1)]
    return squares if all(inside(sq, (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])) for sq in squares) else None


def text_cites(puzzle):
    """The names of squares inside the running text of a `sum` page, each once, in the order printed."""
    return list(dict.fromkeys(name for item, _ in headings(puzzle) for name in CITE_LIKE.findall(item["clue"].get("text") or "")))


def word_names(puzzle):
    """The names whose words a solved page records in `openGrid.words`, and a fill gives as "<name>-word": those in a `sum` page's
    running text, and the groups and squares that the preamble of a `coordinates` page names. []: a page with no such words."""
    if "openGrid" not in puzzle:
        return []
    if way_of(puzzle) == label_squares.WAY:
        return label_squares.word_names(puzzle)
    return text_cites(puzzle) if way_of(puzzle) == "sum" and puzzle.get("runningClues") is True else []


def sum_faults(puzzle):
    """What is wrong with a `sum` page (Listener 1371): its rows are the suits of a pack, each square a card, and each line's label
    names the squares whose cards add up to its word, A=1 to Z=26 (CARDS). In a solved puzzle every row is a whole suit. A page of
    `runningClues` (Listener 1948) names the squares inside its text, and a solved one has the word of each name in `words`."""
    lines, running, given = [item for item, _ in headings(puzzle)], puzzle.get("runningClues") is True, puzzle["openGrid"].get("words")
    if running:
        if labels := [item["label"] for item in lines if item.get("label")]:
            return [f"openGrid sum: the text names its squares itself, so no line has a label: {', '.join(labels[:5])}"]
        names = text_cites(puzzle)
        out = [f"openGrid sum: the text's {name} names no squares by their row and column" for name in names if not cited_squares(puzzle, name)]
        if not names:
            out = ["openGrid sum: the running text names no squares by their row and column"]
    else:
        out = [f"openGrid sum: {item.get('label') or f'line {k}'} names no squares by their row and column"
               for k, item in enumerate(lines, 1) if not cited_squares(puzzle, item.get("label"))]
    solved = all(e.get("solution") for e in puzzle["entries"])
    if given is not None and not (running and solved):
        out.append("openGrid sum: `words` are of the running text of a solved page")
    if out or not solved:
        return out
    cards = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out = [f"openGrid sum: row {e['position']['y'] + 1} is not the {len(CARDS)} cards of a suit, once each"
           for e in puzzle["entries"] if sorted(parts(e)) != sorted(CARDS)]
    if out:
        return out
    if running:
        if not isinstance(given, dict) or set(given) != set(names) or not all(
                isinstance(word, str) and re.fullmatch("[A-Z]+", word) for word in given.values()):
            return ["openGrid sum: a solved page has a word in capitals for each name in its text, and for no other (`words`)"]
        said = list(given.items())
    else:
        said = [(item["label"], item["solution"]) for item in lines if item.get("solution")]
    for name, word in said:
        worth, want = sum(ord(ch) - 64 for ch in word), sum(CARDS[cards[sq]] for sq in cited_squares(puzzle, name))
        if worth != want:
            out.append(f"openGrid: {name}: {word} is {worth}, and its cards are {want}")
    return out


def dial_faults(puzzle):
    """What is wrong with a `dial` page (Listener 1556): its rows are the discs of a lock, the outer one first, and a line's
    label is the turns that set it, a disc each ("2L 1R": the outer disc two squares anticlockwise, the next one clockwise),
    from where the line before left them. The first line may name no turn: the discs stand as printed. In a solved puzzle
    each line reads inwards under the arrow, past the squares left empty."""
    board, rows, out, lines = puzzle.get("board") or {}, puzzle["dimensions"]["rows"], [], headings(puzzle)
    if board.get("shape") != "round" or not board.get("arrow") or "rings" in board:
        out.append("openGrid dial: the discs are a round board with an arrow, each of as many squares")
    turned, river = [0] * rows, {}
    discs = {e["position"]["y"]: parts(e) for e in puzzle["entries"]}
    for k, (item, _) in enumerate(lines, 1):
        label = item.get("label") or ""
        turns = re.findall(r"(\d+)([LR])", label)
        if re.sub(r"\d+[LR]", "", label).strip() if turns or k > 1 else re.search(r"\d", label):
            out.append(f"openGrid dial: line {k}: {label!r} is not a list of turns")
        elif len(turns) != (rows if turns or k > 1 else 0):
            out.append(f"openGrid dial: line {k}: {len(turns)} turns for {rows} discs")
        else:
            turned = [at + int(n) * (1 if way == "R" else -1) for at, (n, way) in zip(turned, turns)] or turned
            river[k] = turned
    if out or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    for k, at in river.items():
        said = lines[k - 1][0].get("solution")
        read = "".join(discs[y][-n % len(discs[y])] for y, n in enumerate(at))
        if said and said != read:
            out.append(f"openGrid: line {k}: {said} is not under the arrow, which shows {read}")
    return out


def two_numbers(name):
    """The names a square prints: the two of "2 26" or "6/7", else `name` itself."""
    return re.split("[ /]", name) if re.fullmatch(r"\d+[ /]\d+", name) else [name]


def starts(puzzle):
    """{label: the squares it is printed in} of each line of `offGrid`."""
    at = {}
    for y, row in enumerate(puzzle["squareLabels"]):
        for x, label in enumerate(row):
            for name in two_numbers(label) if label else ():
                at.setdefault(name, []).append((x, y))
    if way_of(puzzle) == "chess":
        return {name: at.get(m[2], []) if (m := CHESS.fullmatch(name or "")) else []
                for name in (item.get("label") for _, item in off_grid(puzzle))}
    # "6a" and "6b" are two clues of the one printed 6, and "25*" a starred one: such a label reads from its number's square.
    return {item.get("label"): at.get(item.get("label")) or at.get(re.sub(r"(?<=\d)[a-z*]$", "", item.get("label") or ""), [])
            for _, item in off_grid(puzzle)}


def square_of(item, key):
    """The square (x, y) that the line `item` holds as `key` (`starts` or `ends`), or None."""
    return (item[key]["x"], item[key]["y"]) if key in item else None


def titles(puzzle):
    """{id(line): the title its list is printed under, or None} of the lines of `offGrid`."""
    out, title = {}, None
    for item in puzzle.get("offGrid") or []:
        title = out[id(item)] = item.get("heading") or title
    return out


def diagrams(puzzle):
    """[(title, {its squares})] of the `diagrams` of a `strips` page: the strips in order, as many to each as it says."""
    said, out, k = puzzle.get("openGrid"), [], 0
    for part in said.get("diagrams", ()) if isinstance(said, dict) else ():
        out.append((part["heading"], {sq for e in puzzle["entries"][k:k + part["rows"]] for sq in cells(e)}))
        k += part["rows"]
    return out


def diagram_faults(puzzle):
    """What is wrong with a `strips` page of several `diagrams` made of the same pieces (Listener 3095): each diagram prints the number of
    each line under its title once, and no other; and the preamble has the words that say each piece holds the letters of an answer
    under the title of `pieces`, jumbled, whose counts fill each diagram. Solved, each line reads in its own diagram, and each
    diagram holds the letters of all the pieces' answers. No fault says which triangles are a piece: the solver finds that."""
    said, apart, under = puzzle["openGrid"], diagrams(puzzle), titles(puzzle)
    if way_of(puzzle) != "strips" or not {"diagrams", "pieces"} <= set(said):
        return ["openGrid: `diagrams` and `pieces` are of one `strips` page"]
    lines, names, own, out = [item for _, item in off_grid(puzzle)], puzzle["squareLabels"], said["pieces"], []
    if sum(part["rows"] for part in said["diagrams"]) != len(puzzle["entries"]):
        out.append("openGrid: the `diagrams` do not share out the strips")
    if " ".join(own["words"].split()) not in " ".join((puzzle.get("preamble") or "").split()):
        out.append("openGrid: the preamble does not say what the `pieces` hold in the words it is given")
    if {under[id(item)] for item in lines} != {own["heading"], *dict(apart)} or len({own["heading"], *dict(apart)}) != len(apart) + 1:
        return [*out, "openGrid: each diagram, and the pieces, have one list of lines, and no other list is there"]
    for title, squares in apart:
        printed, told = (sorted(some) for some in ([names[y][x] for x, y in squares if names[y][x]],
                                                  [item.get("label") or "" for item in lines if under[id(item)] == title]))
        if printed != told or len(set(told)) != len(told):
            out.append(f"openGrid: {title} does not print the number of each of its lines once: {sorted(set(printed) ^ set(told))[:5]}")
    pieces = [item for item in lines if under[id(item)] == own["heading"]]
    counts = [item["clue"].get("enumeration") or "" for item in pieces]
    if all(count.isdigit() for count in counts) and any(len(squares) != sum(map(int, counts)) for _, squares in apart):
        out.append("openGrid: the counts of the pieces' answers do not fill each diagram")
    if out or not all(e.get("solution") for e in puzzle["entries"]):
        return out
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    for item, squares in zip(lines, begins(puzzle)):
        held = {sq: letters[sq] for sq in dict(apart).get(under[id(item)], ())}
        if held and item.get("solution") and not reads(held, size, squares[0], item["solution"], "strips"):
            out.append(f"openGrid: {under[id(item)]} {item['label']}: {item['solution']} does not read from its number there")
    if all(item.get("solution") for item in pieces):
        want = Counter("".join(item["solution"] for item in pieces))
        out += [f"openGrid: {title} does not hold the letters of the pieces' answers" for title, squares in apart
                if Counter("".join(letters[sq] for sq in squares)) != want]
    return out


def begins(puzzle):
    """[the squares that say where it starts] of each line of `offGrid`: its own `starts`, or where its number is printed."""
    if parts := dict(diagrams(puzzle)):
        names, under = puzzle["squareLabels"], titles(puzzle)
        return [[(x, y) for x, y in sorted(parts.get(under[id(item)], ())) if names[y][x] == item.get("label")] for _, item in off_grid(puzzle)]
    at = starts(puzzle)
    return [[square_of(item, "starts")] if "starts" in item else at[item.get("label")] for _, item in off_grid(puzzle)]


def named_ends(edges, label):
    """(first, last) of the squares that a line's `label` names by the page's `edgeLabels`, last None where it names one:
    "B7", "B7-F9", or a row or column and where in it, "A: 3-5" (Listener 2566). None where it names no one square, or more than two."""
    line, colon, names = (label or "").strip().rpartition(":")
    at = [square_named(edges, line.strip() + name if colon else name) for name in re.split(r"\s*[-\u2013\u2014]\s*", names.strip())]
    return None if len(at) > 2 or None in at else (*at, None)[:2]


#: A line's label that prints its whole path: the column, then the row of each letter in turn, "B 7.6.9.1.8" (Listener 2459).
COLUMN_ROWS = re.compile(r"([A-Z]) (\d+(?:\.\d+)+)")


#: A line's label on a `lightRefs` page, its lights by their printed numbers after any letter of its own: "(b)\u2020 7A, 22A, 6D".
LIGHT_REFS = re.compile(r"(?:\([a-z]\)[^\w\s]*\s+)?(\d{1,2}[ADBUadbu](?:\s*[-\u2013,]\s*\d{1,2}[ADBUadbu])*)")
#: A whole clue that prints its lights in brackets and nothing else, on a line with no label: "[6a-12d]" (Listener 943).
BRACKETED_REFS = re.compile(r"\s*\[([^\[\]]*)\]\s*\.?\s*")
#: The one other way such a page says "See 44a", of a light that holds the same letters: "Same as 44a" (Listener 943).
SAME_AS = re.compile(r"(?i)^\s*same\s+as\b")


def light_refs(item):
    """The names of the lights, "6A", that the line `item` of a `lightRefs` page prints for its answer, in order: by its label,
    or where it has none by a clue that is nothing but those names in brackets. [] where it prints no such list."""
    printed = (item.get("label") or "").strip()
    if not printed and (inside := BRACKETED_REFS.fullmatch((item.get("clue") or {}).get("text") or "")):
        printed = inside[1].strip()
    found = LIGHT_REFS.fullmatch(printed)
    return re.findall(r"\d+[ADBU]", found[1].upper()) if found else []


def label_lights(puzzle, item):
    """[the squares of each light, in the order it is entered] that the line `item` names (light_refs) on a barred diagram
    that prints its numbers: A and D are the light across and down from the number's square, B (back) and U (up) that light
    entered backwards, from its far end to the numbered square (Listener 782: "14A, 32U, 3D"). None where it prints no
    such list, or names a light the diagram has not."""
    refs = light_refs(item)
    if not refs or not puzzle.get("bars"):
        return None
    size = len(puzzle["squareLabels"][0]), len(puzzle["squareLabels"])
    numbers = {(m["x"], m["y"]): two_numbers(m.get("text") or "") for m in puzzle.get("marked") or []}
    lights = {}
    for down, ahead, back in ((False, "A", "B"), (True, "D", "U")):
        for run in bar_runs(size, puzzle["bars"], down):
            for name in numbers.get(run[0], ()):
                lights[name + ahead], lights[name + back] = run, run[::-1]
    out = [lights.get(ref) for ref in refs]
    return None if None in out else out


def names_lights(puzzle):
    """Whether every line names lights of the diagram (label_lights), each as long as the count its clue gives it where it
    prints one: a `lightRefs` page."""
    lines = [item for _, item in off_grid(puzzle)]
    return bool(lines) and all(
        (lights := label_lights(puzzle, item))
        and (not (count := (item.get("clue") or {}).get("enumeration"))
             or [str(len(light)) for light in lights] == re.split(r"\s*,\s*", count))
        for item in lines)


def same_as(item):
    """The name of the light, "44A", that the line `item` says its own is the same as ("Same as 44a"), or None."""
    text = (item.get("clue") or {}).get("text") or ""
    return SAME_AS.match(text) and groups.points_on(SAME_AS.sub("See", text)) and re.sub(r"[^\dA-Z]", "", SAME_AS.sub("", text).upper()) or None


def as_light_refs(puzzle):
    """The `ownNames` page `puzzle` as the `lightRefs` page it is (names_lights), or None. A line that only points on
    (groups.points_on: "See 8d and 30b") has no answer of its own (`noAnswer`): its light is a part of the answer of each line it
    points at, and the page is none where one of those has no such line. So has "Same as 44a", of a light as long as that one."""
    if puzzle.get("openGrid") not in ({"ownNames": True}, {"ownNames": True, "lightRefs": True}):    # or a bare True
        return None
    lines = puzzle.get("offGrid") or []
    points = [item for _, item in off_grid(puzzle) if item.get("label") and not (item.get("clue") or {}).get("enumeration")
              and (same_as(item) or groups.points_on((item.get("clue") or {}).get("text")))]
    answers = [set(light_refs(item)) for _, item in off_grid(puzzle) if not any(item is one for one in points)]
    for item in points:
        own, same = light_refs(item), same_as(item)
        at = [same] if same else re.findall(r"\d+[A-Z]?", item["clue"]["text"].upper())
        if len(own) != 1 or not all(any({name, *(() if same else own)} <= refs for refs in answers) for name in at):
            return None
        if same and [len(x) for x in label_lights(puzzle, item) or ()] != [len(x) for x in label_lights(puzzle, {"label": same}) or ()]:
            return None
    silent = {f"{k}-{groups.OFF_GRID}" for k, item in enumerate(lines, 1) if any(item is one for one in points)}
    out = {**puzzle, "openGrid": {"ownNames": True, "lightRefs": True}, "offGrid": [
        {**{k: v for k, v in item.items() if k != "group" or not silent & {*v}},
         **({"noAnswer": True} if f"{n}-{groups.OFF_GRID}" in silent else {})} for n, item in enumerate(lines, 1)]}
    return out if names_lights(out) else None


def light_refs_answers(puzzle, held):
    """({line id: its answer}, {line id: its squares in order, as a `path`}, None) of a `lightRefs` page whose printed solution
    holds `held` {square: letter}: the letters of the lights each line names, end to end. Or ({}, {}, why) where a light that is
    "Same as" another does not read the same."""
    for item in puzzle.get("offGrid") or ():
        if item.get("noAnswer") and (same := same_as(item)):
            one, other = ("".join(held[at] for light in label_lights(puzzle, x) for at in light) for x in (item, {"label": same}))
            if one != other:
                return {}, {}, f"{item['label']} is the same as {same.lower()}, and the grid has {one} and {other}"
    lines = {cid: printed_path(puzzle, item) for cid, item in off_grid(puzzle)}
    return ({cid: "".join(held[at] for at in line) for cid, line in lines.items()},
            {cid: " ".join(f"{x},{y}" for x, y in line) for cid, line in lines.items()}, None)


def printed_path(puzzle, item):
    """The squares that the label of the line `item` prints for its answer, by the names along the page's edges: a column and
    one row a letter (COLUMN_ROWS), or on a page of INCREMENTS the first square, whence the page's own steps lead (stepped_path).
    None where the label is no such list, names a square the edges do not, or has not one row for each letter: the line is then
    laid by the fill's choice, and priced. On a `lightRefs` page the label names lights of the diagram (label_lights)."""
    if option(puzzle, "lightRefs"):
        lights = label_lights(puzzle, item)
        return None if lights is None else [sq for light in lights for sq in light]
    if steps_by_edges(puzzle):
        return stepped_path(puzzle, item, len(item.get("solution") or ""))[0]
    found = COLUMN_ROWS.fullmatch((item.get("label") or "").strip())
    if not found or len(rows := found[2].split(".")) != len(item.get("solution") or ""):
        return None
    squares = [square_named(puzzle.get("edgeLabels") or {}, found[1] + row) for row in rows]
    return None if None in squares else [tuple(sq) for sq in squares]


#: "The positions of subsequent letters are derived by the addition or subtraction of the appropriate increments" (Listener 1929).
INCREMENTS = re.compile(r"\bsubsequent\s+letters\s+are\s+derived\s+by\s+the\s+addition\s+or\s+subtraction\s+of\s+the\s+appropriate\s+increments\b", re.I)
#: The square such a page's label names, "9,6R": its column and row from 1, R where the answer stands reversed. "3,6-2" is the second line from there.
FIRST_SQUARE = re.compile(r"(\d+),\s*(\d+)\s*(R?)(?:-(\d+))?")
#: Its example: "A four-lettered 'addition 8, 9' will be entered in 8, 9; 12, 10; 4, 11; 9, 3 respectively".
STEPPED = re.compile(r"\b(addition|subtraction)\s+(\d+,\s*\d+)\W+will\s+be\s+entered\s+in\s+(\d+,\s*\d+(?:;\s*\d+,\s*\d+)+)", re.I)


def steps_by_edges(puzzle):
    """Whether the preamble has each letter's square lead to the next by the increments printed along the grid's edges (INCREMENTS)."""
    return way_of(puzzle) is None and bool(INCREMENTS.search(puzzle.get("preamble") or ""))


def increments(puzzle):
    """((each column's increment, each row's), None) as `edgeLabels` print them, "8(4)" for the eighth's 4, or (None, why)."""
    edges, out = puzzle.get("edgeLabels") or {}, []
    for side, n in (("top", puzzle["dimensions"]["cols"]), ("left", puzzle["dimensions"]["rows"])):
        found = [re.fullmatch(r"(\d+)\s*\((\d+)\)", name or "") for name in (edges.get(side) or {}).get("labels") or ()]
        if not all(found) or [int(m[1]) for m in found] != list(range(1, n + 1)):
            return None, f"the preamble has increments lead from letter to letter, and `edgeLabels` does not print one for each of {n} at the {side}"
        out.append([int(m[2]) for m in found])
    return tuple(out), None


def stepped(by, at, n, sign):
    """The `n` squares from `at` on, each the one before with its column's and its row's increment added (`sign` 1) or taken away (-1), round the edges."""
    run = [at] if n else []
    while len(run) < n:
        x, y = run[-1]
        run.append(((x + sign * by[0][x]) % len(by[0]), (y + sign * by[1][y]) % len(by[1])))
    return run


def stepped_path(puzzle, item, n):
    """(the `n` squares of the line `item` of a page of INCREMENTS, None), or (None, why) where the page does not lay it: its label
    names the first, and the heading of its list, Addition or Subtraction, says which way the increments go."""
    by, why = increments(puzzle)
    if why:
        return None, why
    for sign, at, squares in STEPPED.findall(puzzle["preamble"]):
        run = [tuple(int(k) - 1 for k in square.split(",")) for square in (at, *squares.split(";"))]
        if not all(inside(sq, (len(by[0]), len(by[1]))) for sq in run) or run[1:] != stepped(by, run[0], len(run) - 1, 1 if sign.lower() == "addition" else -1):
            return None, f"the increments of `edgeLabels` do not make the preamble's example, {squares}"
    label, names = item.get("label") or "", [one.get("label") or "" for one in puzzle.get("offGrid") or ()]
    if names.count(label) != 1:
        return None, f"its label {label!r} is that of {names.count(label)} lines"
    earlier = [(m[1], m[2]) for name in names[:names.index(label)] if (m := FIRST_SQUARE.fullmatch(name))]
    heading = next((one["heading"] for one in puzzle["offGrid"][names.index(label)::-1] if one.get("heading")), "")
    named = FIRST_SQUARE.fullmatch(label)
    at = named and (int(named[1]) - 1, int(named[2]) - 1)
    if not named or not inside(at, (len(by[0]), len(by[1]))):
        return None, f"its label {label!r} names no first square"
    if int(named[4] or 1) != earlier.count((named[1], named[2])) + 1:
        return None, f"its label {label!r} does not count the lines from that square"
    signs = {word.lower() for word in re.findall(r"\b(?:addition|subtraction)\b", heading, re.I)}
    if len(signs) != 1:
        return None, "no `heading` over its list says whether the increments are added or subtracted (Addition, Subtraction)"
    return stepped(by, at, n, 1 if signs == {"addition"} else -1), None


def stepped_lines(puzzle, letters, told):
    """({line id: (the letters entered, its `path`)}, None) of the answers `told` {line id: ANSWER} on a page of INCREMENTS, or
    (None, why): each reads in `letters` {square: letter} along the squares the page gives it, backwards where its label has the
    page's R and nowhere else, and together they run through every square."""
    out, met = {}, set()
    for cid, item in off_grid(puzzle):
        run, why = stepped_path(puzzle, item, len(told[cid]))
        if why:
            return None, f"{cid}: {why}"
        entered = told[cid][::-1] if stands_reversed(item) else told[cid]
        if (held := "".join(letters.get(sq, "?") for sq in run)) != entered:
            return None, f"{cid}: {told[cid]} does not read {'backwards ' if stands_reversed(item) else ''}along the increments from {item['label']}, where the solution has {held}"
        met.update(run)
        out[cid] = entered, " ".join(f"{x},{y}" for x, y in run)
    if bare := sorted(set(letters) - met):
        return None, f"no line of --lines runs through {len(bare)} squares of the printed solution: {bare[:5]}"
    return out, None


def stands_reversed(item):
    """Whether the label of a line of a page of INCREMENTS has the page's R."""
    return bool((named := FIRST_SQUARE.fullmatch(item.get("label") or "")) and named[3])


def stepped_faults(puzzle):
    """What is wrong with the solved lines of a page of INCREMENTS: each states as its `path` the squares the page gives it, and is an
    answer reversed just where its label has the page's R. Their letters are held to the grid with every stated path's (crossed_faults)."""
    out = []
    for cid, item in off_grid(puzzle):
        if not (word := item.get("solution")):
            continue
        run, why = stepped_path(puzzle, item, len(word))
        came = item.get("alteration") or {}
        turned = came.get("from") == word[::-1] and [step.get("op") for step in came.get("steps") or ()] == ["reversal"]
        if not why and item.get("path") != " ".join(f"{x},{y}" for x, y in run):
            why = "its `path` is not the squares the increments lead to"
        if not why and not (not came and word == word[::-1] or (turned if stands_reversed(item) else not came)):     # a palindrome shows no change
            why = "a line is an answer reversed where its label has R, and there alone"
        if why:
            out.append(f"openGrid: {item.get('label') or cid} {word}: {why}")
    return out


#: "an endless chain of links overlapping by two or three letters" (Listener 2459), on a page whose own bars draw its track.
ENDLESS_CHAIN = re.compile(r"\bendless\s+chain\s+of\s+links\s+overlapping\s+by\s+(two|three)(?:\s+or\s+(three|four))?\s+letters\b", re.I)


def barred_track(puzzle):
    """The squares in turn of the one closed track that the page's `bars` draw through its whole grid, each open to just two of
    its neighbours, where the preamble says ENDLESS_CHAIN; else None."""
    bars, cols, rows = puzzle.get("bars"), puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if way_of(puzzle) is not None or not bars or not ENDLESS_CHAIN.search(puzzle.get("preamble") or ""):
        return None
    track = [(0, 0)]
    while True:
        x, y = track[-1]
        on = [sq for sq in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)) if inside(sq, (cols, rows)) and not walled((x, y), sq, bars)]
        if len(on) != 2:
            return None
        ahead = next(sq for sq in on if sq != track[-2]) if len(track) > 1 else on[0]
        if ahead == track[0]:
            return track if len(track) == cols * rows else None
        track.append(ahead)


def track_lines(puzzle, letters, told):
    """({line id: its `path`}, None) of the answers `told` {line id: ANSWER} on a page with a barred_track, or (None, why): each
    lies on the squares its label prints (printed_path), or reads along the track of `letters` {square: letter}, from the square
    its label names if it names one. Where a word reads at two places ("ELAN"), the chain they make (track_faults) says which."""
    track, out, links = barred_track(puzzle), {}, {}
    for cid, item in zip(told, (item for _, item in off_grid(puzzle))):
        word = told[cid]
        if squares := printed_path(puzzle, {**item, "solution": word}):
            out[cid] = squares
            continue
        first = named_ends(puzzle.get("edgeLabels") or {}, item.get("label")) if item.get("label") else None
        stretches = [(way[k:] + way[:k])[:len(word)] for way in (track, track[::-1]) for k in range(len(way))]
        links[cid] = item, [run for run in stretches if (not first or run[0] == tuple(first[0])) and [letters.get(sq) for sq in run] == list(word)]
        if not links[cid][1]:
            return None, f"{cid}: {word} does not read along the track of the bars{' from the square its label names' if first else ''}"
    if (many := prod(len(found) for _, found in links.values())) > 4096:
        return None, f"the lines read along the track of the bars in {many} ways"
    chains = [laid for laid in product(*(found for _, found in links.values()))
              if not track_faults(puzzle, [(cid, item, run) for (cid, (item, _)), run in zip(links.items(), laid)])]
    if len(chains) != 1:
        return None, f"the lines make the preamble's endless chain along the track of the bars in {len(chains)} ways, not one"
    out |= dict(zip(links, chains[0]))
    return {cid: " ".join(f"{x},{y}" for x, y in out[cid]) for cid in told}, None


def track_faults(puzzle, links):
    """What is wrong with the `links` [(name, line, its squares)] of a page with a barred_track, those no label lays: each goes
    along the track, all one way, from the square its label names if it names one, and shares with the next as many squares as
    the preamble says (ENDLESS_CHAIN)."""
    track, wanted = barred_track(puzzle), ["two", "three", "four"]
    said = [wanted.index(word.lower()) + 2 for word in ENDLESS_CHAIN.search(puzzle["preamble"]).groups() if word]
    at, n = {sq: k for k, sq in enumerate(track)}, len(track)
    ways = {(at[b] - at[a]) % n for _, _, run in links for a, b in zip(run, run[1:])}
    if ways not in ({1}, {n - 1}):
        return ["openGrid: the links do not all go one way along the track that the bars draw"]
    out = []
    for name, item, run in links:
        first = named_ends(puzzle.get("edgeLabels") or {}, item.get("label")) if item.get("label") else None
        if first and tuple(first[0]) != run[0]:
            out.append(f"openGrid: {name} does not start at the square its label names")
    back = ways == {n - 1}
    order = sorted(links, key=lambda one: -at[one[2][0]] if back else at[one[2][0]])
    for (name, _, run), (after, _, then) in zip(order, [*order[1:], order[0]]):
        gap = (at[then[0]] - at[run[0]]) * (-1 if back else 1) % n
        if len(run) - gap not in said:
            out.append(f"openGrid: {name} and {after} overlap by {len(run) - gap} letters, and the preamble says {' or '.join(map(str, said))}")
    return out


#: "The letters of the alphabet have been divided into three categories", each with a diagram of its own, and "The normal order of the
#: letters in the lights, apart from this division, is preserved" (Listener 2657).
SORTED = re.compile(rf"\bletters\s+of\s+the\s+alphabet\s+have\s+been\s+divided\s+into\s+{COUNT}\s+categories\b.*?\border\s+of\s+the\s+"
                    r"letters\s+in\s+the\s+lights,\s+apart\s+from\s+this\s+division,\s+is\s+preserved\b", re.I | re.S)
#: The letters whose category it tells: "category I (which includes A)", "categories II and III (which include, respectively, B and C)".
SORTED_TOLD = re.compile(r"\bcategor(?:y|ies)\s+([IVX]+(?:(?:,\s*|\s+and\s+)[IVX]+)*)\s+\(which\s+includes?,?\s+(?:respectively,?\s+)?"
                         r"([A-Z](?:(?:,\s*|\s+and\s+)[A-Z])*)\)")
ROMAN = ("I", "II", "III", "IV", "V", "VI")


def sorted_count(puzzle):
    """How many categories the preamble of a page that says no way sorts the letters into (SORTED), or None."""
    found = way_of(puzzle) is None and SORTED.search(puzzle.get("preamble") or "")
    return number(found[1]) if found else None


def sorted_told(puzzle):
    """{letter: which category, from 0} of the letters whose category the preamble tells (SORTED_TOLD)."""
    out = {}
    for kinds, named in SORTED_TOLD.findall(puzzle.get("preamble") or ""):
        kinds, named = re.findall("[IVX]+", kinds), re.findall(r"\b[A-Z]\b", named)
        if len(kinds) == 1:
            kinds *= len(named)
        if len(kinds) == len(named):
            out.update((ch, ROMAN.index(kind)) for ch, kind in zip(named, kinds) if kind in ROMAN)
    return out


def sorted_lights(puzzle):
    """[{(number, "across" or "down"): its squares}] of each diagram, left to right, of a page that sorts its letters: the diagrams
    stand apart by columns with no square, and each light runs from its printed number (`marked`) to a bar,
    a word of one letter to each diagram in a single square."""
    white, size = {sq for e in puzzle["entries"] for sq in cells(e)}, (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    used = {x for x, _ in white}
    side = {x: sum(k not in used for k in range(x)) for x in used}
    sides = sorted(set(side.values()))
    out, at = [{} for _ in sides], {(m["x"], m["y"]): m.get("text") for m in puzzle.get("marked") or []}
    for down in (False, True):
        for run in bar_runs(size, puzzle["bars"], down, 1):
            for (inked, x), part in groupby(run, lambda sq: (sq in white, side.get(sq[0]))):
                part = list(part)
                if inked and at.get(part[0]):
                    out[sides.index(x)][at[part[0]], "down" if down else "across"] = part
    return out


def sorted_faults(puzzle, names, lines, told):
    """What is wrong with the solved `lines` (`told`: squares, letters) of a page that sorts the letters into diagrams. Each goes in the
    light of its number in every diagram, as many letters to each, and each letter in the diagram of its category, in order. So a
    line chooses no square: the fill chooses the category of each letter that the preamble does not tell, and pays for all of those,
    used or not. Sorting makes letters agree more often by chance (of C, O and S, one time in three), so a crossing is worth only
    what the letters of its own diagram make it."""
    many, lights, known = sorted_count(puzzle), sorted_lights(puzzle) if puzzle.get("bars") else [], sorted_told(puzzle)
    if len(lights) != many:
        return [f"openGrid: the preamble sorts the letters into {many} categories, and the page has {len(lights)} barred diagrams"]
    out, kind, lists, side = [], dict(known), {id(item): list_ for item, list_ in headings(puzzle)}, {}
    for k, diagram in enumerate(lights):
        side.update((sq, k) for run in diagram.values() for sq in run)
    for name, (run, word, _) in zip(names, told):
        for sq, ch in zip(run, word):
            if sq in side and kind.setdefault(ch, side[sq]) != side[sq]:
                out.append(f"openGrid: {name} puts {ch} in diagram {side[sq] + 1}, and it belongs in diagram {kind[ch] + 1}")
    if out:
        return out
    for name, item, (run, word, _) in zip(names, lines, told):
        mine = [diagram.get((item.get("label"), lists.get(id(item))), []) for diagram in lights]
        rest = [iter(part) for part in mine]
        if sorted(run) != sorted(sq for part in mine for sq in part) or len(set(map(len, mine))) != 1:
            out.append(f"openGrid: {name} does not fill the light of its number in each diagram, as many letters to each")
        elif run != [next(rest[kind[ch]], None) for ch in word]:
            out.append(f"openGrid: {name} does not keep the order of its letters in each diagram")
    if out:
        return out
    uses, held = Counter(sq for run, _, _ in told for sq in run), {sq: ch for run, word, _ in told for sq, ch in zip(run, word)}
    worth = []
    for k in range(many):
        drawn = Counter(ch for sq, ch in held.items() if side[sq] == k)
        worth.append(-log2(sum(n * n for n in drawn.values()) / drawn.total() ** 2) if drawn else 0.0)
    within, each = Counter(ch for _, word, _ in told for ch in set(word)), log2(many)
    for name, (run, word, _) in zip(names, told):
        own = each * sum(within[ch] == 1 and ch not in known for ch in set(word))     # a letter that no other line has chose for this one
        if sum(worth[side[sq]] for sq in run if uses[sq] > 1) <= own:
            out.append(f"openGrid: {name} crosses other lines at too few squares to check it")
    agreed, total = sum(worth[side[sq]] * (n - 1) for sq, n in uses.items()), each * (26 - len(known))
    if agreed < total + SURE:
        out.append(f"openGrid: the lines agree at {uses.total() - len(uses)} crossings, worth {agreed:.0f} bits, too few to prove a fill that "
                   f"chose the categories of {26 - len(known)} letters, {total:.0f} bits")
    return out


def named_faults(puzzle):
    """What is wrong with the lines' `starts` and `ends`: squares of the grid that the line's `label` names by the names
    along its edges, on a way that goes on from a first square (NAMED)."""
    out, way, white = [], way_of(puzzle), {sq for e in puzzle["entries"] for sq in cells(e)}
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        if not {"starts", "ends"} & set(item):
            continue
        name, ends = item.get("label") or f"line {k}", (square_of(item, "starts"), square_of(item, "ends"))
        if way not in NAMED:
            out.append(f"openGrid {way}: {name}: no line of such a page has a first square by name")
        elif named_ends(puzzle.get("edgeLabels") or {}, item.get("label")) != ends:
            out.append(f"openGrid: {name}: the names at the grid's edges do not make it the squares {ends[0]} and {ends[1]}")
        elif off := [sq for sq in ends if sq and sq not in white]:
            out.append(f"openGrid: {name}: ({off[0][0]}, {off[0][1]}) is no square of the grid")
    return out


def moved(at, by):
    return at[0] + by[0], at[1] + by[1]


def inside(at, size):
    return 0 <= at[0] < size[0] and 0 <= at[1] < size[1]


def rebounds(at, by, n, size):
    """The runs of `n` squares from `at` by the step `by`, turning 90 degrees, to whichever side stays in the grid, where
    an edge stops them. A diagonal one that runs into a corner ends there."""
    if n == 1:
        yield [at]
        return
    turned = [by] if inside(moved(at, by), size) else [(-by[1], by[0]), (by[1], -by[0])]
    for on in turned:
        if inside(moved(at, on), size):
            yield from ([at, *rest] for rest in rebounds(moved(at, on), on, n - 1, size))


def reflected(at, by, n, size):
    """The `n` squares from `at` by the step `by`, back along the same line from an edge, whose square is used twice."""
    run = [at]
    while len(run) < n:
        if inside(moved(at, by), size):
            at = moved(at, by)
        else:
            by = (-by[0], -by[1])
        run.append(at)
    return run


def pockets(puzzle):
    """The six squares of a `snooker` page that a pocket opens from: the corners and the middles of the long sides. Each holds the
    last letter that its shot lays on the table, which any line through it shares, and then the two in the pocket."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return {(x, y) for x in (0, cols - 1) for y in (0, rows // 2, rows - 1)} if way_of(puzzle) == "snooker" else set()


def split_layings(at, answer, apart, size):
    """`answer` cut in two parts of two letters or more, `apart` letters different in length, one across and one down, that
    share the letter of the square `at`."""
    for cut in range(2, len(answer) - 1):
        if abs(len(answer) - 2 * cut) != apart:
            continue
        for across, down in ((answer[:cut], answer[cut:]), (answer[cut:], answer[:cut])):
            for i, j in ((i, j) for i, a in enumerate(across) for j, d in enumerate(down) if a == d):
                laid = {**{(at[0] + k - i, at[1]): ch for k, ch in enumerate(across)},
                        **{(at[0], at[1] + k - j): ch for k, ch in enumerate(down)}}
                if all(inside(sq, size) for sq in laid):
                    yield laid


def block_layings(puzzle, answer, at):
    """Every way of a `block` page (Listener 4168): the parts of the grid are the layers of a solid, and an answer goes from
    square to square parallel to its edges, through the layers too, never twice through one. After a letter whose value
    (A=1) divides by 5, and where its next step would leave the solid, it turns 90 degrees; anywhere else it goes straight on."""
    *size, where = grid_parts.solid(puzzle)
    flat, steps = {v: k for k, v in where.items()}, [tuple(s * (axis == k) for k in range(3)) for axis in range(3) for s in (1, -1)]

    def go(run, by):
        if len(run) == len(answer):
            yield {flat[sq]: ch for sq, ch in zip(run, answer)}
            return
        on = tuple(map(add, run[-1], by or steps[0]))
        turns = by and ((ord(answer[len(run) - 1]) - ord("A") + 1) % 5 == 0 or on not in flat)
        # the turn after the first letter is no turn: any of the six ways is its first
        for to in steps if not by else [s for s in steps if not any(map(mul, s, by))] if turns else [by]:
            if (sq := tuple(map(add, run[-1], to))) in flat and sq not in run:
                yield from go([*run, sq], to)
    return list(go([where[at]], None)) if at in where else []


def layings(puzzle, item, at, to=None):
    """Every way the page's rule lets the line `item` lie from its number's square `at`, each {square: its letters there}.
    `cardinal`, `straight`, `stairs` and `heading` (whose list says `to`, "across" or "down"): one of its runs.
    `quadrangle` (Listener 1124): an odd number's letters go in every other square along a row or column, an even one's
    diagonally, off the walls. `reflect` (3584): a straight line, back over itself from an edge, the later letter staying.
    `snooker` (2856): a straight line, off the cushions at 90 degrees, its last two letters in the pocket
    beside the square it ends in.
    `split` (2568): split_layings. `block` (4168): block_layings."""
    way, answer, size = way_of(puzzle), item["solution"], (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    if way in RUNS:
        return unique(dict(zip(run, answer)) for run in runs(way, at, len(answer), size, stops(puzzle), to, puzzle.get("bars"))
                      if agrees(run, answer))
    if way == "block":
        return unique(block_layings(puzzle, answer, at))
    if way == "split":
        return unique(split_layings(at, answer, int(item["clue"]["enumeration"]), size))
    if way == "reflect":
        lines = [reflected(at, by, len(answer), size) for by in STEPS]
        return unique(dict(zip(run, answer)) for run in lines if len(set(run)) > 1)
    if way == "quadrangle" and int(re.match(r"\d+", item["label"])[0]) % 2:
        lines = [[(at[0] + 2 * k * dx, at[1] + 2 * k * dy) for k in range(len(answer))] for dx, dy in STEPS if not dx * dy]
        return unique(dict(zip(run, answer)) for run in lines if inside(run[-1], size))
    steps = [by for by in STEPS if (way == "snooker" or by[0] * by[1]) and inside(moved(at, by), size)]
    out = [dict(zip(run, answer)) for by in steps for run in rebounds(at, by, len(answer), size) if agrees(run, answer)]
    if way == "snooker":
        out += [{**dict(zip(run, answer)), run[-1]: answer[-3:]} for by in steps if len(answer) > 3
                for run in rebounds(at, by, len(answer) - 2, size) if run[-1] in pockets(puzzle) and agrees(run, answer)]
    return unique(out)


def unique(laid):
    out = []
    for one in laid:
        if one not in out:
            out.append(one)
    return out


def agrees(run, answer):
    """Whether a square that `run` passes twice gets one letter."""
    return len(set(run)) == len(set(zip(run, answer)))


def chess_moves(puzzle, piece, at):
    """The numbered squares one move of `piece` (K or R, a rook passing over any square) takes a line to from `at`."""
    (x, y), names = at, puzzle["squareLabels"]
    return {(u, v) for v, row in enumerate(names) for u, name in enumerate(row) if name and (u, v) != at
            and (max(abs(u - x), abs(v - y)) == 1 if piece == "K" else u == x or v == y)}


#: Some answers run off the grid's edge: "the ball is out (the word is too long)" (Listener 3520).
TOO_LONG = re.compile(r"\b(?:word|answer|light|entry)\s+(?:is|may\s+be)\s+too\s+long\b", re.I)


def runs_out(puzzle):
    """Whether the page lets an answer run off the edge of the grid, its last letters in no square: its lines state their own
    squares, and the preamble says that a word may be too long."""
    return "openGrid" in puzzle and way_of(puzzle) in (None, "path") and bool(TOO_LONG.search(preamble_grants.stated(puzzle)))


def left_out(puzzle, item):
    """The letters of the line `item` that its `path` leaves no square for on a page that has such (runs_out): "" for none."""
    word, n = item.get("solution") or "", len(item.get("path", "").split())
    return word[n:] if n and runs_out(puzzle) else ""


def out_faults(run, out, word, size):
    """Why the letters `out` do not fall off the end of the squares `run`, None where they do: the line goes straight to the
    edge, and its next square would be past it."""
    if not word.endswith(out) or len(run) + len(out) != len(word):
        return f"{out} is not what its path of {len(run)} squares leaves of its {len(word)} letters"
    steps = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(run, run[1:])}
    if len(steps) != 1 or not steps <= set(STEPS):
        return "an answer that runs out of the grid goes straight, from square to touching square"
    return f"{out} is left out, and the line has not come to the edge" if inside(moved(run[-1], *steps), size) else None


def stated_path(puzzle, item, at):
    """(the squares of the line `item` as its `path` states them, the letters it enters there, None), or why they do not
    stand. `points` (Listener 1992): the answer's own N, E, S and W are its directions and are not entered, and the clue
    counts the squares the line occupies, one it comes back to once. `compass` (4217): the same letters, each point of the compass the way to the letters after it
    (compass_ways). `mines` (3700) has its steps judged by mined(). Letters that fall `out` past the edge (3520) are
    entered nowhere, and the line is held to the way there (out_faults)."""
    way, size, word = way_of(puzzle), (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), item["solution"]
    run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
    if way == "points":
        word = re.sub("[NESW]", "", word)
    if way == "compass":
        word, _ = compass_ways(word)
    if out := item.get("out"):
        if not runs_out(puzzle):
            return run, word, f"{out} is `out` of the grid, and the preamble does not say that a word may be too long"
        if all(inside(sq, size) for sq in run) and (why := out_faults(run, out, word, size)):
            return run, word, why
        word = word[:len(run)]
    if len(run) != len(word) or not all(inside(sq, size) for sq in run):
        return run, word, f"its path has {len(run)} squares of the grid for the {len(word)} letters it enters"
    if way == "points" and len(set(run)) != int(item["clue"]["enumeration"]):
        return run, word, f"its path has {len(set(run))} different squares, its clue counts {item['clue']['enumeration']}"
    if at and at not in (run if way is None else run[:1]):
        return run, word, f"its path does not {'pass' if way is None else 'start at'} its number, {at[0]},{at[1]}"
    if (end := square_of(item, "ends")) and run[-1:] != [end]:
        return run, word, f"its path does not end at the square its clue names, {end[0]},{end[1]}"
    if not agrees(run, word):
        return run, word, "its path puts two letters in one square"
    if off := [(a, b) for a, b in zip(run, run[1:]) if parted(puzzle, a, b)]:
        return run, word, "the small square and the square aslant of it do not touch: {},{} to {},{}".format(*off[0][0], *off[0][1])
    if way == "compass" and (why := off_compass(item["solution"], run)):
        return run, word, why
    if way == "chess":
        piece, _, end = CHESS.fullmatch(item["label"]).groups()
        if puzzle["squareLabels"][run[-1][1]][run[-1][0]] != end:
            return run, word, f"its path does not end at {end}"
        if off := [b for a, b in zip(run, run[1:]) if b not in chess_moves(puzzle, piece, a)]:
            return run, word, f"no {'king' if piece == 'K' else 'rook'}'s move to a numbered square leads to {off[0][0]},{off[0][1]}"
    if way == "points" and (off := [b for a, b in zip(run, run[1:]) if step(a, b, size) not in pointed(item["solution"])]):
        return run, word, f"no direction in it leads to {off[0][0]},{off[0][1]}"
    return run, word, None


def small(puzzle, at):
    """Whether `at` is one of the small squares of an `octagon` board, which take turns with the octagons."""
    board = puzzle.get("board") or {}
    return board.get("shape") == "octagon" and (at[0] + at[1]) % 2 != bool(board.get("squareFirst"))


def parted(puzzle, a, b):
    """Whether squares `a` and `b` lie aslant of each other on an `octagon` board and are small ones, which touch only the
    four octagons at their sides."""
    return a[0] != b[0] and a[1] != b[1] and small(puzzle, a)


#: The step each of the eight points of the compass makes.
POINTS = {(" SN"[y] + " EW"[x]).strip(): (x, y) for x, y in STEPS}


def compass_ways(answer):
    """(the letters of a `compass` answer that are entered, [the steps that may lead on to each after the first]). The points
    of the compass before a letter are the way to it: the last of them, alone or with the one before it (N, E: east, or
    north-east). [] is straight on. What stands before the first letter gives no step of its own: from there an answer
    goes any way."""
    runs = re.findall(r"([NESW]*)([^NESW])", answer)
    return "".join(ch for _, ch in runs), [[POINTS[p] for p in dict.fromkeys((told[-1:], told[-2:])) if p in POINTS]
                                           for told, _ in runs[1:]]


def off_compass(answer, run):
    """Why the squares `run` are not where a `compass` answer leads, or None."""
    was = None
    for told, a, b in zip(compass_ways(answer)[1], run, run[1:]):
        by = (b[0] - a[0], b[1] - a[1])
        if by not in (told or ([was] if was else STEPS)):
            return f"{'its directions do' if told else 'going straight on does'} not lead from {a[0]},{a[1]} to {b[0]},{b[1]}"
        was = by
    return None


def compass_bits(answer):
    """The bits of choice a `compass` answer leaves: its first step, if it gives none, and each point read alone or as two."""
    told = compass_ways(answer)[1]
    return sum(log2(len(ways)) for ways in told if ways) + (log2(len(STEPS)) if told and not told[0] else 0)


def mined(run, mines, size):
    """(why the squares `run` are no voyage of a `mines` page (Listener 3700) or None, [each mine it comes up against], its
    turns): it goes straight on by king's moves, turns only where the next square ahead is one of the `mines`, and ends at
    the grid's edge or with a mine ahead."""
    met, turns, was = [], 0, None
    for a, b in zip(run, run[1:]):
        by = (b[0] - a[0], b[1] - a[1])
        if by not in STEPS:
            return f"no king's move leads from {a[0]},{a[1]} to {b[0]},{b[1]}", [], 0
        if was and by != was:
            if (ahead := moved(a, was)) not in mines:
                return f"it turns at {a[0]},{a[1]}, with no empty square ahead of it", [], 0
            met.append(ahead)
            turns += 1
        was = by
    x, y = run[-1]
    if was and (ahead := moved(run[-1], was)) in mines:
        met.append(ahead)
    elif was and 0 < x < size[0] - 1 and 0 < y < size[1] - 1:
        return f"it ends at {x},{y}, neither at the grid's edge nor before an empty square", [], 0
    return None, met, turns


#: What a `knights` page says of the square it marks with dashes (Listener 4140).
KNIGHTS = re.compile(r"\bafter the first entry of an answer letter into a cell within the square marked by dashed lines, all subsequent answer "
                     r"letters must be entered following a chain of knight.s moves\b", re.I)
KNIGHT = {(a, b) for a in (-2, -1, 1, 2) for b in (-2, -1, 1, 2) if abs(a) != abs(b)}


def dashed_square(puzzle):
    """The squares within the one square the page of a `knights` puzzle marks with dashes (`drawn`), or None: it marks none, or
    more than one, or its preamble does not say what the mark does."""
    drawn = [{tuple(point) for point in one["points"]} for one in puzzle.get("drawn") or [] if one.get("dashed")]
    if len(drawn) != 1 or not KNIGHTS.search(preamble_grants.stated(puzzle)):
        return None
    xs, ys = ({point[k] for point in drawn[0]} for k in (0, 1))
    if len(drawn[0]) != 4 or len(xs) != 2 or len(ys) != 2 or max(xs) - min(xs) != max(ys) - min(ys):
        return None
    return {(x, y) for x in range(min(xs), max(xs)) for y in range(min(ys), max(ys))}


def knighted(run, heading, dashed, bars, size):
    """(why the squares `run` are no line of a `knights` page or None, the bits its knight's moves took to choose): it goes along its
    row or down its column, as the list it is in says, past no bar, as far as its first square in `dashed`, and by knight's
    moves from there; one that comes to no such square ends at a bar or the edge. So only the knight's moves are the fill's choice."""
    if not heading:
        return "it is in neither the across list nor the down", 0.0
    turn, by = next((k for k, sq in enumerate(run) if sq in dashed), None), (1, 0) if heading == "across" else (0, 1)
    straight, leaps = (run, []) if turn is None else (run[:turn + 1], run[turn:])
    for a, b in zip(straight, straight[1:]):
        if b != moved(a, by):
            return f"it does not run {heading} from {a[0]},{a[1]} to {b[0]},{b[1]}, before it comes to the dashed square", 0.0
        if bars and walled(a, b, bars):
            return f"it passes the bar between {a[0]},{a[1]} and {b[0]},{b[1]}", 0.0
    if turn is None and inside(on := moved(run[-1], by), size) and not (bars and walled(run[-1], on, bars)):
        return f"it ends at {run[-1][0]},{run[-1][1]}, neither at a bar nor at the edge", 0.0
    bits = 0.0
    for a, b in zip(leaps, leaps[1:]):
        if (b[0] - a[0], b[1] - a[1]) not in KNIGHT:
            return f"no knight's move leads from {a[0]},{a[1]} to {b[0]},{b[1]}, and it has come to the dashed square", 0.0
        bits += log2(sum(inside(moved(a, leap), size) for leap in KNIGHT))
    return None, bits


def pointed(answer):
    """The steps the points of the compass in `answer` make, one or two together (S and E: south, east, south-east)."""
    return [by for by in STEPS if {" SN"[by[1]], " EW"[by[0]]} - {" "} <= set(answer)]


def step(a, b, size):
    """The step from square `a` to `b`, the shorter way round where that is over an edge."""
    return tuple((v - u + n // 2) % n - n // 2 for u, v, n in zip(a, b, size))


#: Two letters of English answers agree by chance about once in 15 (the sum of the squares of their shares): what a letter
#: that two lines both put in a square is worth, in bits.
AGREE = log2(15)
#: How far a fill's shared letters must outweigh its choices, in bits: a chance of one in a million.
SURE = 20

#: What a stated path's next step may follow from, in a page's method: the step before it, that and the edges its square is
#: on, or the letter just entered.
METHODS = (lambda was, edges, letter: was, lambda was, edges, letter: (was, edges), lambda was, edges, letter: letter)


def price(line, seen, method, size):
    """The bits it takes to tell the path of `line` (run, letters, number's square) to one who knows the steps `seen`, a
    Counter it adds these to: [where on it the number is, its first step, each further one]. A step the lines before took
    in the same place costs next to nothing, a new one 4 bits, one to a square that does not touch about 9."""
    run, word, at = line
    bits, was = [], None

    def tell(place, said, share):
        bits.append(-log2((seen[place, said] + share) / (seen[place] + 1)))
        seen.update([(place, said), place])
    place = run.index(at)
    tell("number", "end" if place and place == len(run) - 1 else place, 1 / 18)
    for a, b, letter in zip(run, run[1:], word):
        by = step(a, b, size)
        edges = tuple((v == 0) - (v == n - 1) for v, n in zip(a, size))
        said = "on" if by == was else by
        tell("first" if was is None else method(was, edges, letter), said,
             1 / 18 if said == "on" or by in STEPS else 1 / (2 * size[0] * size[1]))
        was = by
    return bits


def one_rule(lines, size):
    """path_choices of `lines` that all go straight, each in one of a few directions, and that all go on in one way where a direction
    meets its edge: from the opposite edge, so many rows or columns along, the same for every line (Listener 3398, whose lines leave at the right to
    come in at the left seven rows down). None where they do not. The rule costs its directions and its shifts, once; a line, then,
    only its direction and which of its letters is at its number."""
    ways, shifts = set(), {}
    for run, _, _ in lines:
        fits = []
        for by in STEPS:
            mine = {}
            for a, b in zip(run, run[1:]):
                on = moved(a, by)
                if inside(on, size):
                    if b != on:
                        break
                    continue
                axis = 0 if by[0] else 1        # the way it runs, across or down
                if by[0] and by[1] or b[axis] != on[axis] % size[axis] or \
                        mine.setdefault(by, shift := (b[1 - axis] - a[1 - axis]) % size[1 - axis]) != shift:
                    break
            else:
                fits.append((by, mine))
        if len(fits) != 1 or any(shifts.setdefault(by, shift) != shift for by, shift in fits[0][1].items()):
            return None
        ways.add(fits[0][0])
    # one bit says that this rule is meant and not one of METHODS
    rule = 1 + log2(len(STEPS)) + log2(comb(len(STEPS), len(ways))) + sum(log2(size[1] if by[0] else size[0]) for by in shifts)
    own = [log2(len(ways)) + log2(len(run)) for run, _, _ in lines]
    return rule + sum(own), own


def path_choices(lines, size):
    """(the bits all the stated paths of `lines` cost, what each line's own bends cost), by the method that tells them
    shortest. All: one after another, each told what those before did. Each line's own: told what every other does, less
    its first step, which each line has to choose. Where all keep to one_rule and that tells them shorter, by it."""
    def told(method):
        seen = Counter()
        return sum(sum(price(line, seen, method, size)) for line in lines), seen, method
    total, seen, method = min(map(told, METHODS), key=lambda t: t[0])
    own = []
    for line in lines:
        mine = Counter()
        price(line, mine, method, size)
        first, *rest = price(line, seen - mine, method, size)
        own.append(first + sum(rest[1:]))
    ruled = one_rule(lines, size)
    return ruled if ruled and ruled[0] < total else (total, own)


def unproved(names, laid, total, own, beside=()):
    """Why the lines `names` that lie in the squares `laid` do not prove the fill, []: they do. Each square that a further
    line runs through is a letter that had to agree, by chance one time in 15. A fill proves itself when those outweigh, by
    SURE, the bits `total` of choice that laying the lines took, and no line rests on its own choice: each shares more
    letters than its `own` bits explain, so at least one. A fill that bends its lines to suit itself fails: each bend no
    other line makes costs 4 bits or more, and a shared letter is worth 3.9, where only some letters are shared. `beside`: the
    squares of each line the page itself lays, whose crossings with one another prove nothing of these."""
    uses = Counter(sq for squares in (*laid, *beside) for sq in squares)
    out = [f"openGrid: {name} crosses other lines at {shared} of its squares, too few to check where it was laid"
           for name, squares, bits in zip(names, laid, own)
           if AGREE * (shared := sum(uses[sq] > 1 for sq in squares)) <= bits]
    known = Counter(sq for squares in beside for sq in squares)
    agreed = uses.total() - len(uses) - (known.total() - len(known))
    if AGREE * agreed < total + SURE:
        out.append(f"openGrid: the lines agree at {agreed} crossings, worth {AGREE * agreed:.0f} bits, too few to prove a fill "
                   f"whose paths took {total:.0f} bits of choice: a wrong answer, or paths that follow no one method")
    return out


#: The unclued entries of a page whose lines state their paths, beside its clue lines (`uncluedPaths`): "Four long unclued entries"
#: (Listener 3398).
UNCLUED = re.compile(rf"\b{unclued_counts.COUNT}\s+(?:[a-z]+\s+){{0,2}}un-?clued\s+{unclued_counts.LIGHTS}\b", re.I)

#: The same of a page of clumps(): "eight unclued thematically related entries" (Listener 3527).
UNCLUED_THEME = re.compile(rf"\b{unclued_counts.COUNT}\s+un-?clued\s+(?:[a-z]+\s+){{0,2}}{unclued_counts.LIGHTS}\b", re.I)

#: "should shade the unclued answer that is the puzzle's subject" (Listener 3418).
UNCLUED_SHADED = re.compile(r"\bshade\s+the\s+un-?clued\s+answer\b", re.I)


def unclued_said(puzzle):
    """How many unclued entries the preamble counts on a page whose lines state their paths, or one of clumps(), whose places a solve then
    gives; or the 1 that a page whose lines `drift` has shaded, or the 1 path round the edges of a cuboid; 0: none."""
    if cuboid.filed(puzzle):
        return 1
    said = UNCLUED if "openGrid" in puzzle and way_of(puzzle) in (None, "path") else UNCLUED_THEME if clumps(puzzle) else None
    found = {unclued_counts.number(m[1]) for m in said.finditer(preamble_grants.stated(puzzle))} if said else ()
    if isinstance(puzzle.get("openGrid"), dict) and "drift" in puzzle["openGrid"] and UNCLUED_SHADED.search(preamble_grants.stated(puzzle)):
        return 1
    return found.pop() if len(found) == 1 else 0


def guess_bits(word):
    """The bits it takes to name `word`, which no clue proves: a listed word of four letters or more is one choice of the whole list,
    and any letter outside such words one of 26. So letters put together out of the grid cost more than their crossings are worth,
    and only a long real word earns something."""
    listed = full_squares._words()      # not wordplay's: that would put its code in the key of every integrity row
    best = [0.0]
    for end in range(1, len(word) + 1):
        best.append(min([best[-1] + log2(26)] + [best[at] + log2(len(listed)) for at in range(end - 3) if word[at:end] in listed]))
    return best[-1]


def turned(squares):
    """`squares` turned a quarter round, moved to the top left corner."""
    out = {(-y, x) for x, y in squares}
    left, top = min(x for x, _ in out), min(y for _, y in out)
    return frozenset((x - left, y - top) for x, y in out)


def printed_shapes(puzzle):
    """The shapes the page prints beside its grid (`figures` of kind `piece`), each a set of the ways it lies as it is
    turned, never turned over."""
    out = []
    for figure in puzzle.get("figures") or ():
        if figure["kind"] == "piece":
            ways = [{(x, y) for y, row in enumerate(figure["rows"]) for x, text in enumerate(row) if text != "-"}]
            for _ in range(4):
                ways.append(turned(ways[-1]))
            out.append(set(ways[1:]))
    return out


def side_by_side(run):
    """Whether each square of `run` shares a side with the one before it."""
    return all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(run, run[1:]))


def orders(squares):
    """The orders in which a word may go into the shape `squares`: from end to end of it, or round it from any square,
    either way; where no walk takes in the whole shape (a T), along its straight line, its stem first or last."""
    walks = [run for run in permutations(squares) if side_by_side(run)]
    return walks or [run for run in permutations(squares) if any(
        side_by_side(bar) and any(len({sq[i] for sq in bar}) == 1 for i in (0, 1)) for bar in (run[1:], run[:-1]))]


def piece_faults(puzzle, lines, letters):
    """What is wrong with the solved lines of a `pieces` page (Listener 4297). A line with a number reads along its row from
    there. Each other one goes, letter by letter, into one or more of the shapes printed beside the grid, one after
    another, which share a side; the shapes fall in the order of their clues, each past no square already full on to the
    floor or a full square, and fill the grid, each square once."""
    shapes, (cols, rows), at = printed_shapes(puzzle), (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), begins(puzzle)
    size, full, out, used, agreed = len(next(iter(shapes[0]))), set(), [], 0, 0

    def falls(piece, full):
        return not any((x, v) in full for x, y in piece for v in range(y + 1)) and any(
            y == rows - 1 or (x, y + 1) in full for x, y in piece)

    def lands(pieces):
        """Whether the shapes of one line can fall, in one order or another."""
        return any(all(falls(piece, full.union(*order[:i])) for i, piece in enumerate(order)) for order in permutations(pieces))
    for k, (item, squares) in enumerate(zip(lines, at), 1):
        name, word = f"openGrid: {item.get('label') or f'line {k}'} {item['solution']}", item["solution"]
        if squares:
            x, y = squares[0]
            if any(letters.get((x + i, y)) != ch for i, ch in enumerate(word)):
                out.append(f"{name}: does not read along its row from its number")
            agreed += len(word)
            continue
        run, _, why = stated_path(puzzle, item, None)
        if why or len(run) % size:
            out.append(f"{name}: {why or f'its letters fill no whole number of shapes of {size} squares'}")
            continue
        pieces = [tuple(run[i:i + size]) for i in range(0, len(run), size)]
        if off := [piece for piece in pieces if not any(turned(piece) in ways for ways in shapes) or piece not in orders(piece)]:
            out.append(f"{name}: goes into no shape the page prints at {' '.join(f'{x},{y}' for x, y in off[0])}")
        elif not all(any(side_by_side((a, b)) for a in one for b in two) for one, two in zip(pieces, pieces[1:])):
            out.append(f"{name}: its shapes do not share a side")
        elif len(set(run)) != len(run) or full & set(run):
            out.append(f"{name}: a square is in two shapes")
        elif not lands(pieces):
            out.append(f"{name}: its shapes cannot fall there in the order of the clues")
        elif wrong := [sq for sq, ch in zip(run, word) if letters.get(sq) != ch]:
            out.append(f"{name}: does not read in the grid at {wrong[0][0]},{wrong[0][1]}")
        full.update(run)
        used += len(pieces)
    if not out and (bare := sorted(set(letters) - full)):
        out.append(f"openGrid: the shapes do not fill the grid: {bare[:5]}")
    if out:
        return out
    # Each shape in turn falls in some column, turned some way, its word in some order: that settles where it lands.
    falling = log2(sum((cols - max(x for x, _ in way)) * len(orders(way)) for ways in shapes for way in ways))
    if AGREE * agreed < used * falling + SURE:
        out.append(f"openGrid: the rows check {agreed} letters, worth {AGREE * agreed:.0f} bits, too few to prove a fill whose "
                   f"shapes took {used * falling:.0f} bits of choice")
    return out


def jigsaw_rows(puzzle):
    """{the name printed at the left of a row: its place} of a `jigsaw` page."""
    names = ((puzzle.get("edgeLabels") or {}).get("left") or {}).get("labels") or []
    return {name: y for y, name in enumerate(names) if name}


def jigsaw_shapes(puzzle):
    """The printed pieces of a `jigsaw` page, as printed_shapes has them, but turned over where the page lays them face down."""
    if not option(puzzle, "faceDown"):
        return printed_shapes(puzzle)
    return [{turned({(-x, y) for x, y in way}) for way in ways} for ways in printed_shapes(puzzle)]


def jigsaw_page_faults(puzzle):
    """What is wrong with a `jigsaw` page, solved or not: its printed pieces have as many squares as the grid, each row is named
    at the left and has two lines, and each other line is a piece's."""
    rows, shapes, lines = jigsaw_rows(puzzle), jigsaw_shapes(puzzle), [item for _, item in off_grid(puzzle)]
    names = Counter(item["label"] for item in lines if "label" in item)
    out = []
    if len(rows) != puzzle["dimensions"]["rows"] or names != dict.fromkeys(rows, 2):
        out.append("openGrid jigsaw: each row is named by `edgeLabels` at the left, and two lines have its name")
    if sum(len(next(iter(ways))) for ways in shapes) != sum(e["length"] for e in puzzle["entries"]):
        out.append("openGrid jigsaw: the pieces the page prints (`figures` of kind `piece`) have as many squares as the grid")
    if len(shapes) != sum("label" not in item for item in lines):
        out.append("openGrid jigsaw: each line with no label is one piece's")
    return out


def jigsaw_faults(puzzle, lines, letters):
    """What is wrong with the solved lines of a `jigsaw` page (Listener 3438). The two answers of a row fill it, either first.
    Each other answer is the letters of one printed piece, turned any way, whose squares its `path` gives in the order of the
    letters; no two pieces share a square. One line may have no `path`: its piece is the wrong one, whose letters are another
    puzzle's, and it fits the squares left over. The page does not say how a word lies in its piece, so a path that does not
    go along the piece's rows in reading order costs what the choice of that order is worth."""
    (cols, rows), out, free = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), [], [item for item in lines if "label" not in item]
    for name, y in jigsaw_rows(puzzle).items():
        one, two = (item["solution"] for item in lines if item.get("label") == name)
        if "".join(letters.get((x, y), "") for x in range(cols)) not in (one + two, two + one):
            out.append(f"openGrid: row {name}: {one} and {two} do not fill it")
    left, taken, bits, agreed = Counter(map(frozenset, jigsaw_shapes(puzzle))), set(), 0, 0

    def places(ways):
        return log2(sum((cols - max(x for x, _ in way)) * (rows - max(y for _, y in way)) for way in ways))
    astray = [item for item in free if "path" not in item]
    for item in free:
        if "path" not in item:
            continue
        name = f"openGrid: {item['solution']}"
        run, word, why = stated_path(puzzle, item, None)
        if why:
            out.append(f"{name}: {why}")
            continue
        shape = next((ways for ways in left if left[ways] and turned(run) in ways), None)
        if len(set(run)) != len(run) or taken & set(run):
            out.append(f"{name}: a square is in two pieces")
        elif shape is None:
            out.append(f"{name}: goes into no piece the page prints that is still to be placed")
        elif wrong := [sq for sq, ch in zip(run, word) if letters.get(sq) != ch]:
            out.append(f"{name}: does not read in the grid at {wrong[0][0]},{wrong[0][1]}")
        else:
            left[shape] -= 1
            bits += places(shape) + (0 if run == sorted(run, key=lambda sq: sq[::-1]) else log2(factorial(len(run))))
            agreed += len(run)
        taken.update(run)
    if out:
        return out
    if len(astray) > 1:
        return [f"openGrid: only one piece is the wrong one, and these lines have no `path`: "
                f"{', '.join(item['solution'] for item in astray[:5])}"]
    if astray and turned(set(letters) - taken) not in next(ways for ways in left if left[ways]):
        return ["openGrid: the last piece does not fit the squares the others leave"]
    if AGREE * agreed < bits + SURE:
        out.append(f"openGrid: the rows check {agreed} letters, worth {AGREE * agreed:.0f} bits, too few to prove a fill whose "
                   f"pieces took {bits:.0f} bits of choice")
    return out


#: What a `pentominoes` page says of its filled grid (Listener 3685), the whole of what proves one: how its digits are mirrored,
#: and how many different ones there are.
MIRRORED_DIGITS = re.compile(r"\bdigits are symmetrical about the vertical and horizontal axes\b", re.I)
DIFFERENT_DIGITS = re.compile(rf"\bonly ({COUNT}) different digits appear in the grid\b", re.I)


def shut_in(puzzle, at):
    """The squares that the page's `bars` shut in with the square `at`."""
    (cols, rows), bars, seen, edge = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), puzzle.get("bars"), {at}, [at]
    while edge:
        x, y = edge.pop()
        for sq in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if sq not in seen and inside(sq, (cols, rows)) and not (bars and walled((x, y), sq, bars)):
                seen.add(sq)
                edge.append(sq)
    return seen


def pentomino_page_faults(puzzle):
    """What is wrong with a `pentominoes` page, solved or not (Listener 3685): it prints beside its grid one named piece of
    five squares for each of its clues, as many squares as the grid, and its preamble says how the filled grid's digits are
    mirrored. A number printed in the grid is that of a piece already in place, which the bars there shut in."""
    figures = [f for f in puzzle.get("figures") or () if f["kind"] == "piece"]
    labels, shapes, out = [item.get("label") for _, item in off_grid(puzzle)], printed_shapes(puzzle), []
    if [f.get("name") for f in figures] != labels or len(set(labels)) != len(labels):
        out.append("openGrid pentominoes: each clue has a name, and the page prints one piece (`figures` of kind `piece`) of that `name` for it")
    elif {len(next(iter(ways))) for ways in shapes} != {5} or 5 * len(shapes) != sum(e["length"] for e in puzzle["entries"]):
        out.append("openGrid pentominoes: each piece has five squares, and all of them as many as the grid")
    else:
        out += [f"openGrid pentominoes: the squares shut in at {name} are not its piece" for name, ways in zip(labels, shapes)
                for at in starts(puzzle)[name] if turned(shut_in(puzzle, at)) not in ways]
    if not MIRRORED_DIGITS.search(puzzle.get("preamble") or ""):
        out.append("openGrid pentominoes: the preamble does not say how the digits are mirrored, which proves a filled grid")
    return out


def pentomino_faults(puzzle, lines, letters):
    """What is wrong with the solved lines of a `pentominoes` page. Each answer's digits stand in its own piece in any order,
    so its `path` gives their squares; a piece is turned but never turned over, one already in place stays there, no two
    share a square, and the filled grid is as the preamble says: the same in both mirrors, with so many different digits."""
    (cols, rows), out, taken, at = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), [], set(), starts(puzzle)
    shapes = {f.get("name"): ways for f, ways in zip(
        [f for f in puzzle["figures"] if f["kind"] == "piece"], printed_shapes(puzzle))}
    for item in lines:
        name = f"openGrid: {item['label']}"
        run, word, why = stated_path(puzzle, item, None)
        if why:
            out.append(f"{name}: {why}")
        elif turned(run) not in shapes.get(item["label"], ()):
            out.append(f"{name}: its squares are not its piece, turned but not turned over")
        elif at[item["label"]] and set(run) != shut_in(puzzle, at[item["label"]][0]):
            out.append(f"{name}: the page prints its piece in place elsewhere")
        elif taken & set(run):
            out.append(f"{name}: a square is in two pieces")
        elif wrong := [sq for sq, ch in zip(run, word) if letters.get(sq) != ch]:
            out.append(f"{name}: does not read in the grid at {wrong[0][0]},{wrong[0][1]}")
        taken.update(run)
    if odd := sorted((x, y) for (x, y), ch in letters.items() if ch and not ch == letters.get((cols - 1 - x, y)) == letters.get((x, rows - 1 - y))):
        out.append(f"openGrid: the digits are not the same in both mirrors: {odd[:3]}")
    if (said := DIFFERENT_DIGITS.search(puzzle["preamble"])) and len(held := {ch for ch in letters.values() if ch}) != number(said[1]):
        out.append(f"openGrid: the preamble counts {said[1]} different digits, and the grid has {len(held)}")
    if not out and (why := fifth_powers_fault(puzzle, {item["label"]: item["solution"] for item in lines})):
        out.append(f"openGrid: {why}")
    return out


#: "EACH letter used in the clues represents a single digit raised to the power of five" (Listener 3685).
FIFTH_POWERS = re.compile(r"\beach\s+letter\s+used\s+in\s+the\s+clues\s+represents\s+a\s+single\s+digit\s+raised\s+to\s+the\s+power\s+of\s+five\b", re.I)


def fifth_powers_fault(puzzle, answers):
    """Why no fifth powers of single digits, one for each letter, make the clues of a page that says FIFTH_POWERS come to `answers`
    ({label: the number}), or None: some do, or the page says nothing of them."""
    if not FIFTH_POWERS.search(preamble_grants.stated(puzzle)):
        return None
    sums = {item["label"]: item["clue"]["text"] for _, item in off_grid(puzzle)}
    known = [{}]    # every value of the letters met so far that the sums so far allow
    while sums:
        label = min(sums, key=lambda name: len(set(re.findall("[a-z]", sums[name])) - known[0].keys()))
        text = sums.pop(label)
        fresh = sorted(set(re.findall("[a-z]", text)) - known[0].keys())
        tried = ({**held, **dict(zip(fresh, powers))} for held in known for powers in product([n ** 5 for n in range(10)], repeat=len(fresh)))
        known = [held for held in tried if str(lettered_sums.work(text, held)) == answers.get(label)]
        if not known:
            return f"{label}: no fifth powers of single digits make {text} come to {answers.get(label)} beside the other answers"
    return None


def sides_named(bars):
    """{(the square left of or above it, "r" or "b")} of the sides that rows of `bars` make thick."""
    return {((x, y), side) for y, row in enumerate(bars) for x, ch in enumerate(row) for side in "rb" if ch in (side, "+")}


def piece_cut(puzzle, sides):
    """([the squares of each piece], None) where the thick `sides` cut the lights of a `pentominoes` page into the pieces it prints, each turned
    but not turned over, or (None, why). A side between a light and a square of no light is an edge, drawn or not."""
    lit = {sq for e in puzzle["entries"] for sq in cells(e)}
    todo, pieces = set(lit), []
    while todo:
        edge = [min(todo)]
        piece = {edge[0]}
        while edge:
            x, y = edge.pop()
            for to, side in (((x + 1, y), ((x, y), "r")), ((x - 1, y), ((x - 1, y), "r")), ((x, y + 1), ((x, y), "b")), ((x, y - 1), ((x, y - 1), "b"))):
                if to in lit and to not in piece and side not in sides:
                    piece.add(to)
                    edge.append(to)
        todo -= piece
        pieces.append(piece)
        x, y = min(piece, key=lambda sq: sq[::-1])
        if not any(turned(piece) in ways for ways in printed_shapes(puzzle)):
            return None, f"the outline round row {y + 1} column {x + 1} holds {len(piece)} squares that are no printed piece, turned but not turned over"
    of = {sq: k for k, piece in enumerate(pieces) for sq in piece}
    if loose := sorted((y, x, side) for (x, y), side in sides if (x, y) in of and of[x, y] == of.get((x + (side == "r"), y + (side == "b")))):
        y, x, side = loose[0]
        return None, f"row {y + 1} column {x + 1} {'right' if side == 'r' else 'below'} is a thick line inside a piece"
    return pieces, None


def outlines(puzzle, bars, unread=()):
    """(the rows of `bars`, None) of the printed solution of a `pentominoes` page, whose outlines the solver draws: every bar the puzzle
    prints is there, and they cut the grid into its pieces (piece_cut); or (None, why). `unread`: the sides the print leaves in doubt
    ("row 2 column 4 below"), which those rules settle where one reading of them alone passes."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if not bars or [len(row) for row in bars] != [cols] * rows or not set("".join(bars)) <= set("rb+."):
        return None, f"no outlines of {cols} by {rows} squares were read off the print"
    doubt = set()
    for name in unread:
        found = re.fullmatch(r"row (\d+) column (\d+) (right|below)", name)
        side = found and ((int(found[2]) - 1, int(found[1]) - 1), found[3][0])
        if not side or not inside(side[0], (cols, rows)):
            return None, f"{name!r} names no side of the grid"
        doubt.add((side[0], "r" if side[1] == "r" else "b"))
    if len(doubt) > 10:
        return None, f"{len(doubt)} sides unread are too many to settle"
    read, own = sides_named(bars) - doubt, sides_named(puzzle.get("bars") or ())
    if lost := sorted(own - read - doubt):
        (x, y), side = lost[0]
        return None, f"the print lacks a bar of the puzzle: row {y + 1} column {x + 1} {'right' if side == 'r' else 'below'}"
    good, why = [], None
    for more in product((False, True), repeat=len(doubt)):
        sides = read | {side for side, thick in zip(sorted(doubt), more) if thick}
        if own <= sides:
            pieces, fault = piece_cut(puzzle, sides)
            why = why or fault
            if pieces:
                good.append(sides)
    if len(good) != 1:
        return None, f"{len(good)} readings of the {len(doubt)} unread sides cut the grid into the printed pieces" if doubt else why
    return ["".join(".rb+"[(((x, y), "r") in good[0]) + 2 * (((x, y), "b") in good[0])] for x in range(cols)) for y in range(rows)], None


def outlines_fault(puzzle, bars):
    """Why `bars`, every one of them read, are not the outlines() of a `pentominoes` page, or None."""
    return outlines(puzzle, bars)[1]


def lay_pentominoes(puzzle, letters, told, bars):
    """({line id: its `path`}, None) where the outlines `bars` put the answers `told` ({line id: ANSWER}) on the filled grid `letters`
    ({square: digit}) in one way only, or (None, why): each printed piece is one outline, with just the digits of its clue's answer, and one the
    page has in place is where it shows it; the clues' sums hold as well. Equal digits of a piece are taken row by row."""
    pieces, why = piece_cut(puzzle, sides_named(bars))
    if why:
        return None, why
    lines, shapes, at = list(off_grid(puzzle)), printed_shapes(puzzle), starts(puzzle)
    if why := fifth_powers_fault(puzzle, {item["label"]: told[cid] for cid, item in lines}):
        return None, why
    fits = []
    for (cid, item), ways in zip(lines, shapes):
        here = [k for k, piece in enumerate(pieces) if turned(piece) in ways and Counter(map(letters.get, piece)) == Counter(told[cid])
                and all(piece == shut_in(puzzle, sq) for sq in at[item["label"]])]
        if not here:
            return None, f"{item['label']}: no outline is its piece with the digits of {told[cid]}"
        fits.append(here)
    found = [()]
    for here in fits:
        found = [(*some, k) for some in found for k in here if k not in some][:1000]
    if len(found) != 1 or len(pieces) != len(lines):
        return None, f"the answers go into the outlines in {len(found) or 'no'} ways"
    paths = {}
    for (cid, _), k in zip(lines, found[0]):
        left = sorted(pieces[k], key=lambda sq: sq[::-1])
        paths[cid] = " ".join("{},{}".format(*left.pop(next(i for i, sq in enumerate(left) if letters[sq] == ch))) for ch in told[cid])
    return paths, None


#: What a `masonry` page says (Listener 3733): the clues of each row and column of a brick wall stand in order, and a column runs through
#: whole bricks and one or the other of the two halves between them.
MASONRY_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bclues\s+are\s+listed\s+in\s+the\s+order\s+of\s+their\s+entry\s+into\s+rows\s+and\s+columns\b",
    r"\bcolumn\s+consists\s+of\s+whole\s+bricks\s+alternating\s+with\s+pairs\s+of\s+adjoining\s+half-bricks\b", r"\bonly\s+one\s+letter\s+in\s+each\s+brick\b",
    r"\b180-degree\s+symmetry\s+prevails\s+except\s+for\s+the\s+necessary\s+asymmetry\s+at\s+the\s+vertical\s+edges\s+of\s+the\s+hole\b"))


def masonry_columns(puzzle):
    """{column: {row: [(brick, the half of a brick, counted from the left, that it has in the column)]}}, two to a column of each row."""
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    out = {}
    for (x, y), points in tiles.corners(puzzle["board"], *size).items():
        for half in range(round(2 * min(q[0] for q in points)), round(2 * max(q[0] for q in points))):
            out.setdefault(half // 2, {}).setdefault(y, []).append(((x, y), half))
    return out


def masonry_faults(puzzle):
    """What is wrong with a `masonry` page, solved or not (Listener 3733). Each line's label is the letter of its row or column, as its list is
    headed, and the lines of one stand in the order they go in. Once solved, a row's answers are runs of its bricks, left to right; a column's
    go down it a brick a row, through either of the two bricks that have half of theirs in it, past no printed bar; no brick is in two
    columns' answers; and the answers stand alike either way up, but in the columns beside the hole. So the crossings prove the
    choice of each brick and of where an answer starts."""
    if not all(words.search(puzzle.get("preamble") or "") for words in MASONRY_WORDS):
        return ["openGrid masonry: the preamble does not say how the rows and columns of its wall are read"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid masonry: takes no `{odd[0]}`"]
    if (puzzle.get("board") or {}).get("shape") != "tiles":
        return ["openGrid masonry: the board is a wall of bricks"]
    columns, rows = masonry_columns(puzzle), puzzle["dimensions"]["rows"]
    lines = [(item, way, ord(item["label"]) - 65 if re.fullmatch("[A-Z]", item.get("label") or "") else -1) for item, way in headings(puzzle)]
    order = [(way, at) for _, way, at in lines]
    if order != sorted(order, key=lambda line: (line[0] or "", line[1])) or {at for way, at in order if way == "across"} != set(range(rows)) \
            or {at for way, at in order if way == "down"} != set(columns) or any(way is None for way, _ in order):
        return ["openGrid masonry: its lists are of every row, across, and every column, down, each by its letter and in order"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not all(item.get("solution") for item, _, _ in lines):
        return []
    held, out = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}, []
    shut = {frozenset(((a, b), (c, d))) for a, b, c, d in puzzle["board"].get("bars") or []}
    stands, used, last = {"across": [], "down": []}, {"across": Counter(), "down": Counter()}, {}
    for item, way, at in lines:
        name, run = f"openGrid masonry: {item['label']} {way} {item['solution']}", [tuple(map(int, sq.split(","))) for sq in item.get("path", "").split()]
        along, across = (0, 1) if way == "across" else (1, 0)
        steps = run and [sq[along] for sq in run] == list(range(run[0][along], run[0][along] + len(run)))
        if not steps or any(sq not in held for sq in run) or (any(sq[1] != at for sq in run) if way == "across" else any(
                sq not in [brick for brick, _ in columns[at].get(sq[1], ())] for sq in run)):
            out.append(f"{name}: its `path` is no run of bricks of its {'row' if way == 'across' else 'column'}")
            continue
        if [held[sq] for sq in run] != list(item["solution"]):
            out.append(f"{name} does not read along its `path`")
        if (way, at) in last and last[way, at] >= run[0][along]:
            out.append(f"{name}: it does not follow the line before it")
        if way == "down" and any(frozenset(step) in shut for step in zip(run, run[1:])):
            out.append(f"{name}: a printed bar stops it")
        last[way, at] = run[-1][along]
        used[way].update(run)
        stands[way].append((at, run[0][along], run[-1][along]))
    if out:
        return out
    if twice := sorted(sq for sq, n in used["down"].items() if n > 1):
        out.append(f"openGrid masonry: the brick {twice[0][0]},{twice[0][1]} is in two columns' answers")
    if bare := sorted(sq for sq, ch in held.items() if ch and not used["across"][sq] and not used["down"][sq]):
        out.append(f"openGrid masonry: no clue fills the brick {bare[0][0]},{bare[0][1]}")
    wide, whole = {y: len([sq for sq in held if sq[1] == y]) for y in range(rows)}, max(columns) + 1
    beside = {c for c, held_in in columns.items() if any(len(held_in.get(y, ())) < 2 for y in range(rows))}
    beside |= {c + by for c in beside for by in (-1, 1)}
    far = {y: max(x for x, row in held if row == y) for y in wide}
    for way, spans in stands.items():
        turned = {(rows - 1 - at, far[at] - b, far[at] - a) if way == "across" else (whole - 1 - at, rows - 1 - b, rows - 1 - a) for at, a, b in spans}
        if odd := sorted(span for span in set(spans) ^ turned if way == "across" or span[0] not in beside):
            out.append(f"openGrid masonry: the answers {way} are not the same either way up, at {chr(65 + odd[0][0])}")
    return out


#: What an `arms` page says (Listener 3529): each clue is a triangle with a vertex in a grey cell of a board of hexagons, and its two other
#: sides are numbers written in straight lines out from there.
ARMS_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\btriangle\s+with\s+one\s+vertex\s+at\s+a\s+grey\s+cell\b",
    r"\b60\s*(?:deg|\u00b0)\s*\(if\s+the\s+grey\s+cell\s+is\s+on\s+the\s+periphery\s+of\s+the\s+diagram\)\s*or\s+120\s*(?:deg|\u00b0)\s*\(if\s+not\)",
    r"\bhcf\s+less\s+than\s+9\s+in\s+each\s+case\b", r"\beach\s+arm\s+terminates\s+at\s+a\s+grey\s+cell\s+or\s+on\s+the\s+periphery\b",
    r"\bfrom\s+the\s+first\s+arm\s+to\s+the\s+second\s+is\s+always\s+clockwise\b", r"\bJust\s+one\s+white\s+cell\s+is\s+double-checked\b",
    r"\bcompleted\s+diagram\s+exhibits\s+120\s*(?:deg|\u00b0)\s*symmetry\b"))


def hexagon_steps(puzzle):
    """{cell: the cell beyond each of its six sides, clockwise, or None past the edge} of a board of regular hexagons, or None."""
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    corners = tiles.corners(puzzle.get("board") or {}, *size) if (puzzle.get("board") or {}).get("shape") == "tiles" else {}
    if not corners or any(len(points) != 6 for points in corners.values()):
        return None
    edges = {}
    for cell, points in corners.items():
        for a, b in zip(points, [*points[1:], points[0]]):
            edges.setdefault(frozenset((tuple(a), tuple(b))), []).append(cell)
    middle = {cell: [sum(q[k] for q in points) / 6 for k in (0, 1)] for cell, points in corners.items()}
    out = {}
    for cell, points in corners.items():
        sides = []
        for a, b in zip(points, [*points[1:], points[0]]):
            way = atan2((a[1] + b[1]) / 2 - middle[cell][1], (a[0] + b[0]) / 2 - middle[cell][0])
            sides.append((round(way / (pi / 3) * 2) % 12, next((c for c in edges[frozenset((tuple(a), tuple(b)))] if c != cell), None)))
        out[cell] = [on for _, on in sorted(sides, key=lambda side: side[0])]
    return out


#: And what one on squares says (Listener 4256): each clue is a box of length a, width b and height c whose longest diagonal is d, and a and b are
#: written in letters for the digits of base 24 in straight lines out from the grey cell that prints the clue's own letter.
BOX_ARMS_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\ba\^2\s*\+\s*b\^2\s*\+\s*c\^2\s*=\s*d\^2", r"\bno\s+factor\s+other\s+than\s+1\s+common\s+to\s+them\s+all\b",
    r"\bbase\s+24,\s+with\s+digits\s+A\s*=\s*1,\s*B\s*=\s*2,.*?\bW\s*=\s*23,\s*Z\s*=\s*0\b",
    r"\bhow\s+many\s+base-24\s+digits\s+there\s+are\s+in\s+each\s+of\s+a,\s*b,\s*c\s+\(none\s+starting\s+with\s+Z\)",
    r"\bperpendicular\s+arms\s+extending\s+from\s+the\s+appropriate\s+grey\s+cell\b",
    r"\beach\s+arm\s+terminating\s+either\s+at\s+a\s+grey\s+cell\s+or\s+on\s+the\s+grid's\s+periphery\b",
    r"\bright\s+angle\s+from\s+a\s+to\s+b\s+is\s+always\s+clockwise\s+and\s+there\s+are\s+no\s+empty\s+cells\b"))
#: "the letters in the four central cells may be arranged to form WHAP".
CENTRAL_LETTERS = re.compile(r"\bletters\s+in\s+the\s+four\s+central\s+cells\s+may\s+be\s+arranged\s+to\s+form\s+([A-Z]{4})\b")
BOX_CLUE = re.compile(r"\((\d+),\s*(\d+),\s*(\d+)\),\s*([A-W][A-WZ]*)\s*\((\d+)\)")


def letter_number(word):
    """The number that letters for the digits of base 24 write, A to W being 1 to 23 and Z 0."""
    return functools.reduce(lambda n, ch: n * 24 + "ZABCDEFGHIJKLMNOPQRSTUVW".index(ch), word, 0)


def box_arms_faults(puzzle):
    """What is wrong with an `arms` page on a board of squares, solved or not (Listener 4256). Each line's label is the letter that one grey cell
    prints; its clue gives the digits of a, b and c and the number d, twice over; and its answer is a and then b, each written outwards from that
    cell in a straight line of white cells as far as a grey cell or the edge, b a quarter turn clockwise of a. Those, a whole number c of the
    digits the clue counts, a letter in every cell and the word of the four central ones prove a fill."""
    preamble, lines = puzzle.get("preamble") or "", [item for _, item in off_grid(puzzle)]
    if not all(words.search(preamble) for words in BOX_ARMS_WORDS) or not (centre := CENTRAL_LETTERS.search(preamble)):
        return ["openGrid arms: the preamble does not say how the arms of each clue's box run from its grey cell"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid arms: takes no `{odd[0]}`"]
    grey = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("shaded") is True}
    at = {p["letter"]: (p["x"], p["y"]) for p in puzzle.get("printed") or []}
    labels = [item.get("label") or "" for item in lines]
    if sorted(labels) != sorted(at) or set(at.values()) != grey or len(at) != len(puzzle.get("printed") or []) or not lines:
        return ["openGrid arms: each clue has a letter of its own, and each grey cell prints one clue's"]
    clues = {item["label"]: BOX_CLUE.fullmatch(item["clue"].get("text") or "") for item in lines}
    if odd := [name for name, m in clues.items() if not m or letter_number(m[4]) != int(m[5])]:
        return [f"openGrid arms: a clue is the digits of a, b and c and the number d, the same in base 24 and base 10: {odd[:5]}"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not all(item.get("solution") for item in lines):
        return []
    held, out, used = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}, [], set()

    def arm(cell, way):
        run = []
        while (cell := (cell[0] + way[0], cell[1] + way[1])) in held and cell not in grey:
            run.append(cell)
        return run

    for item in lines:
        name, word = f"openGrid arms: {item['label']} {item['solution']}", item["solution"]
        long, short, high, d = (int(clues[item["label"]][k]) for k in (1, 2, 3, 5))
        ways = [(arm(at[item["label"]], (dx, dy)), arm(at[item["label"]], (-dy, dx))) for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))]
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not any([len(a), len(b)] == [long, short] and a + b == run for a, b in ways):
            out.append(f"{name}: its `path` is no two whole arms of its grey cell, the second clockwise of the first")
        elif [held.get(sq) for sq in run] != list(word) or not re.fullmatch("[A-WZ]+", word):
            out.append(f"{name} does not read along its `path`")
        else:
            a, b = letter_number(word[:long]), letter_number(word[long:])
            c = isqrt(max(0, d * d - a * a - b * b))
            if "Z" in (word[0], word[long]) or a * a + b * b + c * c != d * d or not 24 ** (high - 1) <= c < 24 ** high or gcd(a, b, c, d) > 1:
                out.append(f"{name}: no box of that length and width has the clue's height and diagonal")
        used.update(run)
    if out:
        return out
    if bare := sorted(set(held) - used - grey):
        return [f"openGrid arms: no clue fills {bare[0][0]},{bare[0][1]}"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    middle = [held.get((x, y)) or "" for x in (cols // 2 - 1, cols // 2) for y in (rows // 2 - 1, rows // 2)]
    return [] if sorted(middle) == sorted(centre[1]) else [f"openGrid arms: the four central cells do not hold the letters of {centre[1]}"]


def _white_arm(beyond, grey, cell, way):
    """The white cells in a straight line from `cell` towards `way`, as far as a cell of `grey` or the edge."""
    run = []
    while (cell := beyond[cell][way]) and cell not in grey:
        run.append(cell)
    return run


def arms_faults(puzzle):
    """What is wrong with an `arms` page, solved or not (Listener 3529). Each line's label is a letter that one grey cell takes; its clue is the
    side of a triangle opposite that cell; and its answer is the other two sides, each written outwards from there in a straight line of white cells
    as far as a grey cell or the edge, the second 60 degrees clockwise of the first where the grey cell is on the edge and 120 elsewhere.
    Those, a grid every crossing of which agrees, one cell in three arms and the same pattern after a turn of 120 degrees prove a fill
    but for turning it: three turns of it are as good."""
    preamble, lines = puzzle.get("preamble") or "", [item for _, item in off_grid(puzzle)]
    if not all(words.search(preamble) for words in ARMS_WORDS):
        return ["openGrid arms: the preamble does not say how the arms of each clue's triangle run from its grey cell"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid arms: takes no `{odd[0]}`"]
    if not (beyond := hexagon_steps(puzzle)):
        return ["openGrid arms: the board is of hexagons"]
    grey = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("shaded")}
    labels = [item.get("label") or "" for item in lines]
    if len(set(labels)) != len(labels) or not all(re.fullmatch("[A-Z]", name) for name in labels) or len(labels) > len(grey):
        return ["openGrid arms: each clue has a letter of its own, and the diagram a grey cell for it"]
    if odd := [item["label"] for item in lines if not re.fullmatch(r"[1-9]\d*", item["clue"].get("text") or "") or not re.fullmatch(
            r"\d+,\s*\d+", item["clue"].get("enumeration") or "")]:
        return [f"openGrid arms: a clue is a length and the digits of two others: {odd[:5]}"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not all(item.get("solution") for item in lines):
        return []
    held, out, uses = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}, [], Counter()

    for item in lines:
        name, word = f"openGrid arms: {item['label']} {item['solution']}", item["solution"]
        long, short = map(int, item["clue"]["enumeration"].split(","))
        if len(at := [cell for cell in grey if held.get(cell) == item["label"]]) != 1:
            out.append(f"{name}: its letter is in {len(at)} grey cells")
            continue
        rim = None in beyond[at[0]]
        ways = [(_white_arm(beyond, grey, at[0], k), _white_arm(beyond, grey, at[0], (k + (1 if rim else 2)) % 6)) for k in range(6)]
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not any([len(a), len(b)] == [long, short] and a + b == run for a, b in ways):
            out.append(f"{name}: its `path` is no two whole arms of its grey cell, the second clockwise of the first")
        elif [held.get(sq) for sq in run] != list(word):
            out.append(f"{name} does not read along its `path`")
        elif "0" in (word[0], word[long]) or (a := int(word[:long])) ** 2 + (b := int(word[long:])) ** 2 + (-a * b if rim else a * b) != int(
                item["clue"]["text"]) ** 2 or gcd(a, b) >= 9:
            out.append(f"{name}: the arms do not make a triangle whose other side is {item['clue']['text']}")
        uses.update(run)
    if out:
        return out
    filled = {sq for sq, ch in held.items() if ch}
    if bare := sorted(filled - set(uses) - {sq for sq in grey if re.fullmatch("[A-Z]", held[sq])}):     # the print letters every grey cell
        return [f"openGrid arms: no clue fills {bare[0][0]},{bare[0][1]}"]
    if (many := sum(n == 3 for n in uses.values())) != 1 or max(uses.values()) > 3:
        out.append(f"openGrid arms: the preamble has one cell in three arms, and {many} are")
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    middle = {cell: [sum(q[k] for q in points) / 6 for k in (0, 1)] for cell, points in tiles.corners(puzzle["board"], *size).items()}
    hub = [sum(q[k] for q in middle.values()) / len(middle) for k in (0, 1)]
    spun = [(hub[0] - dx / 2 - dy * sqrt(3) / 2, hub[1] + dx * sqrt(3) / 2 - dy / 2) for cell in filled
            for dx, dy in [(middle[cell][0] - hub[0], middle[cell][1] - hub[1])]]
    if not all(any(dist(q, middle[cell]) < 0.05 for cell in filled) for q in spun):
        out.append("openGrid arms: the filled cells are not the same after a turn of 120 degrees")
    return out


def lay_arms(puzzle, held, told):
    """({cid: the squares of its two arms, as a `path`}, None) for an `arms` page of hexagons or squares whose cells hold `held`, each line's answer
    `told` being the one that two whole arms of its own grey cell read, the second clockwise of the first; or (None, why)."""
    if beyond := hexagon_steps(puzzle):
        turn = {cell: 1 if None in sides else 2 for cell, sides in beyond.items()}
    else:
        beyond = {(x, y): [on if on in held else None for on in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1))] for x, y in held}
        turn = dict.fromkeys(beyond, 1)
    grey = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("shaded")}
    at, laid = {**held, **{(p["x"], p["y"]): p["letter"] for p in puzzle.get("printed") or []}}, {}

    for cid, item in off_grid(puzzle):
        starts = [cell for cell in grey if at.get(cell) == item.get("label")]
        if len(starts) != 1:
            return None, f"{cid}: its letter {item.get('label')} is in {len(starts)} grey cells"
        sides = len(beyond[starts[0]])
        runs = [_white_arm(beyond, grey, starts[0], k) + _white_arm(beyond, grey, starts[0], (k + turn[starts[0]]) % sides) for k in range(sides)]
        runs = [run for run in runs if "".join(held.get(cell) or "?" for cell in run) == told[cid]]
        if len(runs) != 1:
            return None, f"{cid}: {told[cid]} is read on {len(runs)} pairs of arms of the cell {item['label']}"
        laid[cid] = " ".join(f"{x},{y}" for x, y in runs[0])
    return laid, None


#: What a `spiral` page says of its first list (Listener 3902).
WHOLE_GRID = re.compile(r"""\bAlong["'\u201d\u2019]?\s+entries\s+fill\s+the\s+whole\s+grid\b""", re.I)


def spirals(size):
    """Each spiral that starts in a corner of a grid of `size`, goes along an edge and turns inwards wherever the way on is taken, as a
    list of its squares."""
    cols, rows = size
    for start in ((0, 0), (cols - 1, 0), (0, rows - 1), (cols - 1, rows - 1)):
        for by in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if not inside(moved(start, by), size):
                continue
            run, seen = [start], {start}
            while (on := next((sq for turn in (by, by[::-1], (-by[1], -by[0])) if inside(
                    sq := moved(run[-1], turn), size) and sq not in seen), None)):
                by = (on[0] - run[-1][0], on[1] - run[-1][1])
                run.append(on)
                seen.add(on)
            yield run


def strips_athwart(run, size):
    """The strips of two squares or more that go straight in from the edge across the coils of the spiral `run`, in the order it comes
    to them along the edge: each stops before the square where the spiral turns to run along it, or comes back outwards."""
    at, out = {sq: k for k, sq in enumerate(run)}, []
    for sq in run:
        for by in STEPS:
            if by[0] and by[1] or inside(moved(sq, (-by[0], -by[1])), size):
                continue
            strip, on, back = [], sq, (-by[0], -by[1])
            while inside(on, size) and (not strip or at[on] > at[strip[-1]]) and not any(
                    0 <= k < len(run) and run[k] in (moved(on, by), moved(on, back)) for k in (at[on] - 1, at[on] + 1)):
                strip.append(on)
                on = moved(on, by)
            out += [strip] * (len(strip) > 1)
    return out


def spiral_lists(puzzle):
    """The lines of a `spiral` page as its two lists have them: [the Along ones], [the Athwart ones], what is under another title."""
    lists, title = {"along": [], "athwart": []}, None
    for item in puzzle.get("offGrid") or []:
        title = (item.get("heading") or title or "").lower()
        if not unlaid(item):
            lists.setdefault(title, []).append(item)
    return lists.pop("along"), lists.pop("athwart"), [item for rest in lists.values() for item in rest]


def spiral_page_faults(puzzle):
    """What is wrong with a `spiral` page, solved or not: its preamble says that the Along entries fill the grid, those have no number and
    their counts come to its squares, and the numbers of the Athwart ones are 1, 2, 3 ..., each once, one line having two or more."""
    along_, athwart, rest = spiral_lists(puzzle)
    out = [] if WHOLE_GRID.search(preamble_grants.stated(puzzle)) else ["openGrid spiral: the preamble does not say that the Along entries "
                                                                        "fill the whole grid"]
    if rest or not along_ or not athwart or any("label" in item for item in along_):
        out.append("openGrid spiral: its lists are Along, with no numbers, and Athwart, and no other")
    if sorted(n for item in athwart for n in strip_numbers(item)) != list(range(1, sum(len(strip_numbers(item)) for item in athwart) + 1)):
        out.append("openGrid spiral: the numbers of the Athwart lines are not 1, 2, 3 ..., each once")
    return out


def strip_numbers(item):
    """The numbers of an Athwart line: "1, 9" goes in at 1 and goes on at 9."""
    return [int(n) for n in re.findall(r"\d+", item.get("label") or "")]


def spiral_faults(puzzle, letters):
    """What is wrong with the solved lines of a `spiral` page (Listener 3902). The Along answers, end to end in the order of their clues,
    are one spiral over the whole grid, in from a corner or out to it. An Athwart answer goes straight in from the edge across its coils
    (strips_athwart), and one with two numbers takes two such strips; the numbers go round the edge as the spiral does. So the fill
    chooses the spiral, which strips have a number, and where a word of two numbers is cut, and the letters the two lists share
    outweigh that. Only the entry the preamble itself says is unclued may be crossed by none."""
    size, (along_, athwart, _) = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), spiral_lists(puzzle)
    out, runs_ = [], {}
    for item in (*along_, *athwart):
        run, word, why = stated_path(puzzle, item, None)
        runs_[id(item)] = run
        if why or (wrong := next((sq for sq, ch in zip(run, word) if letters.get(sq) != ch), None)):
            out.append(f"openGrid: {item['solution']}: {why or 'does not read in the grid at {},{}'.format(*wrong)}")
    if out:
        return out
    whole, ways = [sq for item in along_ for sq in runs_[id(item)]], list(spirals(size))
    if whole not in ways and whole[::-1] not in ways:
        return ["openGrid: the Along answers, end to end in the order of their clues, are not one spiral over the whole grid"]
    strips_ = strips_athwart(whole if whole in ways else whole[::-1], size)
    if whole not in ways:
        strips_.reverse()
    took, cut = {}, {}
    for item in athwart:
        left, numbers = runs_[id(item)], strip_numbers(item)
        for n in numbers:
            k, many = max(((k, next((i for i, (a, b) in enumerate(zip(strip, left)) if a != b), min(len(strip), len(left))))
                           for k, strip in enumerate(strips_)), key=lambda one: one[1])
            if many < 2:
                break
            took[n], left = k, left[many:]
        if left or any(n not in took for n in numbers):
            out.append(f"openGrid: {item['label']} {item['solution']} does not go straight in from the edge across the spiral, once for each number")
        cut[id(item)] = log2(comb(len(item["solution"]) - 1, len(numbers) - 1))
    if out:
        return out
    order = [took[n] for n in sorted(took)]
    if back := [n for n, (a, b) in enumerate(zip(order, order[1:]), 2) if b <= a]:
        return [f"openGrid: number {back[0]} does not come after number {back[0] - 1} round the edge, the way the spiral goes"]
    # what one line alone chooses, where the others stand: for each number any strip between its neighbours'
    ends = [-1, *order, len(strips_)]
    own = [cut[id(item)] + sum(log2(ends[n + 1] - ends[n - 1] - 1) for n in strip_numbers(item)) for item in athwart]
    crossed = {sq for item in athwart for sq in runs_[id(item)]}
    out = [f"openGrid: no Athwart answer crosses {item['solution']}, and the preamble does not say that it is unclued"
           for k, item in enumerate(puzzle["offGrid"], 1) if any(item is one for one in along_) and not crossed & set(runs_[id(item)])
           and not preamble_grants.allows(puzzle, preamble_grants.NO_DEFINITION, f"{k}-offgrid")]
    return out + unproved([f"{item['label']} {item['solution']}" for item in athwart], [runs_[id(item)] for item in athwart],
                          log2(2 * len(ways)) + log2(comb(len(strips_), len(order))) + sum(cut.values()), own,
                          [runs_[id(item)] for item in along_])


def shape_faults(puzzle):
    """What is wrong with a `pieces` page before it is solved: it prints its shapes, all of as many squares, and has lines
    with a number and lines with none."""
    sizes = {len(way) for ways in printed_shapes(puzzle) for way in ways}
    if len(sizes) != 1:
        return ["openGrid pieces: the shapes the page prints are `figures` of kind `piece`, each of as many squares"]
    return [] if {bool(squares) for squares in begins(puzzle)} == {True, False} else [
        "openGrid pieces: some lines read along a row from their number, and the rest go into the shapes"]


#: The page lists its clues in the order their lights would be numbered, and prints no number: "Clues are in what would be the
#: numerical order of lights" (Listener 3298).
IN_TURN = re.compile(r"\bclues\b[^.]*\bnumerical\s+order\s+of\s+(?:the\s+)?(?:lights|entries)\b", re.I)


def in_turn(puzzle, start):
    """Whether no line's number is printed (`start`, begins()) and the preamble says the list goes by the squares they start in."""
    return not any(start) and bool(IN_TURN.search(preamble_grants.stated(puzzle)))


def start_bits(puzzle, start, many):
    """The bits it takes to say where the lines with no number start, in a grid of `many` squares: any square each, or, where
    the list goes along the rows (in_turn, which crossed_faults holds it to), one choice of that many squares in order."""
    free = sum(not squares for squares in start)
    return log2(comb(many + free - 1, free)) if in_turn(puzzle, start) else free * log2(many)


#: "Block-letter answers, split in twos, Provide locations for their clues" (Listener 2361).
SPLIT_STARTS = re.compile(r"\bletter\s+answers\W+split\s+in(?:to)?\s+(?:twos|pairs)\W+(?:to\s+)?(?:provide|give|supply)\s+(?:the\s+)?"
                          r"(?:locations|positions|starting\s+squares)\s+(?:for|of)\s+(?:their|the)\s+clues\b", re.I)
#: The bits charged for each answer SPLIT_STARTS reads: no square of it is crossed, so it is weighed as if its clue had left 256
#: words to choose from.
SPLIT_WORD = 8


def split_starts(puzzle):
    """({line's place in offGrid: ({the squares it may start in}, the bits that takes)}, the bits of all, faults) on a page whose
    preamble says SPLIT_STARTS, else None. Each answer that is not entered names, two letters at a time, a column and a row by
    their `edgeLabels`, and those are where the lines printed after it start, up to the next such answer. Which of them starts
    in which is not said, so that is charged, and so is each such answer (SPLIT_WORD)."""
    if not SPLIT_STARTS.search(preamble_grants.stated(puzzle)):
        return None
    edges = puzzle.get("edgeLabels") or {}
    top, left = (((edges.get(side) or {}).get("labels") or []) for side in ("top", "left"))
    if len({*top, *left}) != puzzle["dimensions"]["cols"] + puzzle["dimensions"]["rows"]:
        return {}, 0.0, ["openGrid: the preamble has answers name columns and rows by two letters, and `edgeLabels` does not name each apart"]
    lots, out, places, total = [], [], {}, 0.0
    for k, (_, item) in enumerate(off_grid(puzzle)):
        if bool(item.get("notEntered")) != str((item.get("clue") or {}).get("text") or "").isupper():
            return {}, 0.0, [f"openGrid: the answers that say where lines start are those of the clues in block letters, and line {k + 1} is not so"]
        if item.get("notEntered"):
            lots.append((item, []))
        elif not lots:
            return {}, 0.0, ["openGrid: a line stands before the first answer that says where lines start"]
        elif not unlaid(item):
            lots[-1][1].append((k, item))
    for head, after in lots:
        word, said = head.get("solution") or "", set()
        for a, b in zip(word[::2], word[1::2]):
            if (a in top) == (b in top) or (a in left) == (b in left):
                out.append(f"openGrid: {a}{b} of {word} is not a column and a row")
                break
            said.add((top.index(a if a in top else b), left.index(a if a in left else b)))
        else:
            mine = {tuple(map(int, item["path"].split()[0].split(","))) for _, item in after if item.get("path")}
            if len(word) != 2 * len(after) or len(said) != len(after) or mine != said:
                out.append(f"openGrid: {word}, split in twos, does not say where the {len(after)} lines after it start")
        places.update((k, (said, log2(len(after)) + SPLIT_WORD / len(after))) for k, _ in after)
        total += log2(factorial(len(after))) + SPLIT_WORD
    return places, total, out


def numbered_starts(lines):
    """{square: its number} of the squares where the `lines` start by their `path`, numbered along the rows in turn."""
    firsts = {tuple(map(int, item["path"].split()[0].split(","))) for item in lines if item.get("path")}
    return {sq: n for n, sq in enumerate(sorted(firsts, key=lambda sq: sq[::-1]), 1)}


def marked(puzzle, item):
    """Whether the whole answer of the line `item` is one square's, by a `markedSquare` grant (Listener 3298)."""
    return preamble_grants.marked_number(puzzle) is not None and len(item.get("path", "").split()) == 1 < len(item["solution"])


def marked_faults(puzzle, lines, names, letters):
    """What is wrong with the lines whose answers are `marked` in one square: the preamble has one, it stands at the number the
    preamble gives, counted over the squares where every line starts, and its first letter is the one the crossing answers put
    there. The rest of it is entered nowhere, so nothing else checks it."""
    mine, number, at = [k for k, item in enumerate(lines) if marked(puzzle, item)], preamble_grants.marked_number(puzzle), numbered_starts(lines)
    if number is None:
        return []
    if len(mine) != 1:
        return [f"openGrid: the preamble marks the answer at {number} in one square, and {len(mine)} lines have a path of one square"]
    square, = [tuple(map(int, lines[k]["path"].split(","))) for k in mine]
    if at[square] != number:
        return [f"openGrid: {names[mine[0]]}: its square is number {at[square]} by where the lines start, and the preamble has it at {number}"]
    return [] if letters.get(square) == lines[mine[0]]["solution"][0] else [
        f"openGrid: {names[mine[0]]}: its square holds {letters.get(square) or 'nothing'}, not its first letter"]


def about(at):
    """The nine squares of the 3 x 3 block centred on the square `at`."""
    return [(at[0] + dx, at[1] + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]


def centred_ends(puzzle):
    """({letter: the square it is printed in, the centre of its block}, {number: (its square, [the squares its answer may end
    in])}) of the lines of a `centred` page. An answer ends beside the number after its own, or on it where no line has that number."""
    at, names = starts(puzzle), {}
    for y, row in enumerate(puzzle["squareLabels"]):
        for x, name in enumerate(row):
            if name:
                names[name] = x, y
    centres = {name: squares[0] for name, squares in at.items() if name and not name.isdigit() and squares}
    ends = {}
    for name, squares in at.items():
        if name and name.isdigit() and squares:
            to = names.get(following := str(int(name) + 1))
            ends[name] = squares[0], [] if to is None else [sq for sq in about(to) if sq != to] if following in at else [to]
    return centres, ends


def centred_page_faults(puzzle):
    """What is wrong with a `centred` page, solved or not: a line is named by a letter whose block lies in the grid, or by a number
    that another follows."""
    white, (centres, ends) = {sq for e in puzzle["entries"] for sq in cells(e)}, centred_ends(puzzle)
    out = [f"openGrid centred: the block about {name} is not all in the grid" for name, at in centres.items() if not white.issuperset(about(at))]
    out += [f"openGrid centred: no number after {name} is printed, so nothing says where its answer ends" for name, (_, to) in ends.items() if not to]
    out += barred_lights.halves_faults(puzzle)
    return out if centres else [*out, "openGrid centred: no line is named by a letter the grid prints"]


def centred_faults(puzzle, letters):
    """What is wrong with the solved lines of a `centred` page (Listener 3368) over the grid's `letters`. A lettered line's answer is
    the nine letters of the 3 x 3 block centred on its letter, in any order, so what is laid there is a set and costs the choice
    of that order. A numbered one goes from its number, from square to touching square and none twice, never over a lettered
    square, to its end (centred_ends), and costs the choice of a way there. One that names two lights ("1A/40D", Listener 3177) is a
    half in each, and costs the choice of the first. unproved() weighs those against the shared letters."""
    (centres, ends), names, laid, own, out = centred_ends(puzzle), [], [], [], []
    shut, white, lights = set(centres.values()), set(letters), barred_lights.halved(puzzle)

    def near(at):
        return [sq for sq in about(at) if sq != at and sq in white and sq not in shut]

    def walk(run, word, to):
        if len(run) == len(word):
            return run if run[-1] in to else None
        return next((found for sq in near(run[-1]) if sq not in run and letters[sq] == word[len(run)]
                     and (found := walk([*run, sq], word, to))), None)
    for _, item in off_grid(puzzle):
        name, word = item.get("label"), item.get("solution")
        if not word:
            return []       # said of the lines (puzzle_integrity.loose_faults)
        names.append(f"{name} {word}")
        if name in centres:
            squares, count = about(centres[name]), Counter(word)
            if count != Counter(letters.get(sq) for sq in squares):
                out.append(f"openGrid: {names[-1]} is not the nine letters of the block about {name}, "
                           f"{''.join(sorted(letters.get(sq) or '-' for sq in squares))}")
            own.append(log2(factorial(len(word))) - sum(log2(factorial(n)) for n in count.values()))
        elif pair := barred_lights.halves(name):
            one, two = (lights[light] for light in pair)
            squares = next((run for run in (one + two, two + one) if "".join(letters.get(sq) or "-" for sq in run) == word), None)
            if not squares:
                out.append(f"openGrid: {names[-1]} is not the two halves in its lights, either first")
            own.append(1)
        else:
            at, to = ends[name]
            squares = walk([at], word, to) if letters.get(at) == word[0] else None
            if not squares:
                out.append(f"openGrid: {names[-1]} does not go from its number, square to touching square and past no lettered one, to "
                           f"{'beside ' if len(to) > 1 else ''}the next number")
            ways = Counter([at])
            for _ in word[1:]:      # every walk of that length, those that cross themselves too: no fewer than the choices there are
                ways = sum((Counter({sq: n for sq in near(was)}) for was, n in ways.items()), Counter())
            own.append(log2(max(sum(ways[sq] for sq in to), 1)))
        laid.append(squares)
    if out:
        return out
    if bare := sorted(white - {sq for squares in laid for sq in squares}):
        return [f"openGrid: no line runs through these squares: {bare[:5]}"]
    return unproved(names, laid, sum(own), own)


def coordinate_faults(puzzle):
    """What is wrong with a `coordinates` page (label_squares): its lines prove the fill by their crossings with one another, and
    so do the lines and the preamble's groups together, each group letter a crossing only where it is a check."""
    solved = all(row.get("solution") for row in [*puzzle["entries"], *(item for _, item in off_grid(puzzle))])
    if out := label_squares.page_faults(puzzle):
        return out
    if not solved:
        return [f"openGrid {label_squares.WAY}: `words` are of a solved page"] if "words" in puzzle["openGrid"] and not any(
            e.get("solution") for e in puzzle["entries"]) else []
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    out, lines, grouped = label_squares.laid_lines(puzzle, lambda at, n: runs("heading", at, n, size, True, None, puzzle.get("bars")))
    if out:
        return out
    return unproved(*lines[:2], sum(lines[2]), lines[2]) or unproved(
        *(one + more for one, more in zip(lines[:2], grouped)), sum(lines[2]) + sum(grouped[2]), lines[2] + grouped[2])


def crossed_faults(puzzle, letters):
    """What is wrong with the solved lines of a CROSSED page over the grid's `letters` {square: what it holds, "" empty}."""
    held = [(item, squares) for (_, item), squares in zip(off_grid(puzzle), begins(puzzle)) if not unlaid(item)]
    lines, start = [item for item, _ in held], [squares for _, squares in held]
    if not all(item.get("solution") for item in lines):
        return []       # said of the lines (puzzle_integrity.loose_faults)
    way, size = way_of(puzzle), (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    stated, holes = way in STATED, pockets(puzzle)
    if stated and not any("path" in item for item in lines):
        return []       # the paper's own solution: apply_solution.loose_fill takes no other without paths
    if way == "pieces":
        return piece_faults(puzzle, lines, letters)
    if way == "jigsaw":
        return jigsaw_faults(puzzle, lines, letters)
    if way == "pentominoes":
        return pentomino_faults(puzzle, lines, letters)
    if way == "spiral":
        return spiral_faults(puzzle, letters)
    numbered = any(start)
    names = [f"{item['label'] if numbered and 'label' in item else f'line {k}'} {item['solution']}" for k, item in enumerate(lines, 1)]
    listed = [tuple(map(int, item["path"].split()[0].split(",")))[::-1] for item in lines] if stated and all(item.get("path") for item in lines) else []
    if in_turn(puzzle, start) and (back := next((k for k, (a, b) in enumerate(zip(listed, listed[1:]), 2) if b < a), None)):
        return [f"openGrid: {names[back - 1]} starts before the line above it, and the preamble lists the clues in the order of their lights"]
    out, laid, told, own, run_through = marked_faults(puzzle, lines, names, letters) if stated else [], [], [], [], set()
    if stated and (kept := [not marked(puzzle, item) for item in lines]) and not all(kept):
        lines, start, names = ([one for one, keep in zip(some, kept) if keep] for some in (lines, start, names))
    # the unclued entries: lines too, of no number, whose words are the solver's choice (guess_bits)
    bare, many = puzzle.get("uncluedPaths") or [], unclued_said(puzzle)
    if len(bare) != many:
        return [*out, f"openGrid: {len(bare)} unclued entries with their paths, and the preamble counts {many}"]
    lines, start = [*lines, *bare], [*start, *([] for _ in bare)]
    names += [f"unclued {k} {item['solution']}" for k, item in enumerate(bare, 1)]
    guessed = [0.0] * (len(lines) - len(bare)) + [guess_bits(item["solution"]) for item in bare]
    mines, met = {sq for sq, ch in letters.items() if not ch}, Counter()
    clash = {sq: held for sq, held in letters.items() if len(held) > 1} if conflicts(puzzle) else {}
    dashed, lists = dashed_square(puzzle) if way == "knights" else None, {id(item): list_ for item, list_ in headings(puzzle)}
    printed = []        # of each line, on a page of free paths, whether its label prints its squares (printed_path)
    for name, item, squares in zip(names, lines, start):
        at = next(iter(squares), None)
        if stated:
            run, word, why = stated_path(puzzle, item, at)
            page = None if way else printed_path(puzzle, item)
            if not why and page and [tuple(sq) for sq in run] != page:
                why = "does not run through the squares its label prints"
            printed.append(bool(page))
            if way == "mines":
                off, bumps, turns = (why, [], 0) if why else mined(run, mines, size)
                why = off
                met.update(bumps)
            if way == "knights" and not why:
                why, leaps = knighted(run, lists.get(id(item)), dashed or set(), puzzle.get("bars"), size)
            fits = [] if why else [dict(zip(run, word))]
            told.append((run, word, at or next(iter(run), None)))
            if way == "chess":  # both its ends are given
                piece = CHESS.fullmatch(item["label"])[1]
                own.append(sum(log2(max(len(chess_moves(puzzle, piece, sq)), 1)) for sq in run[:-2]))
            elif way == "knights":
                own.append(0.0 if why else leaps)
            elif way == "compass":
                own.append(compass_bits(item["solution"]))
            elif way == "mines":  # its first step is any of eight, and each turn any of the seven others
                # a square it comes back to had to agree
                own.append(max(log2(8) * (len(run) > 1) + log2(7) * turns - AGREE * (len(run) - len(set(run))), 0.0))
            else:
                own.append(max(len(run) - 1, 0) * log2(max(len(pointed(item["solution"])), 1)))
        else:
            fits, why = layings(puzzle, item, at), None
            own.append(log2(max(len(fits), 1)))
        # What a pocket's square holds before the two letters in the pocket is on the table, for every line through it.
        fits = [one for one in fits if all(letters.get(sq) == ch or sq in holes and letters.get(sq, "")[:1] == ch or ch in clash.get(sq, "")
                                           for sq, ch in one.items())]
        if not fits:
            out.append(f"openGrid: {name}: {why or 'does not read from its number in the grid as the page lays it'}")
        laid += fits[:1]
        run_through |= {sq for one in fits for sq in one}
    if out:
        return out
    out += conflict_faults(clash, laid)
    uses = Counter(sq for one in laid for sq in one)
    if bare := sorted(sq for sq, ch in letters.items() if ch and sq not in run_through and sq not in stowaways.unclued(puzzle)):
        out.append(f"openGrid: no line runs through these squares, so leave them empty: {bare[:5]}")
    passed = Counter(sq for run, _, _ in told for sq in run)  # a line may come back to a square
    if way == "mines" and (thin := sorted(sq for sq, ch in letters.items() if ch and uses[sq] < 2)) or (
            way == "points" and (thin := sorted(sq for sq in letters if passed[sq] < 2))):
        out.append(f"openGrid: the page uses every square at least twice, and the lines do not use these so: {thin[:5]}")
    if way == "chess" and (odd := sorted(sq for sq in letters if passed[sq] != 2)):
        out.append(f"openGrid: the page uses every square twice and only twice, and the lines do not use these so: {odd[:5]}")
    if way == "mines" and (once := sorted(sq for sq in mines if met[sq] < 2)):
        out.append(f"openGrid: lines come up against each empty square at least twice, and not so these: {once[:5]}")
    if way == "snooker" and sorted(sq for one in laid for sq, ch in one.items() if len(ch) > 1) != sorted(holes):
        out.append(f"openGrid: {sum(len(ch) > 1 for one in laid for ch in one.values())} shots end in a pocket, and the page says six, "
                   "one in each")
    if sorted_count(puzzle) and len(laid) == len(lines):       # the page lays every line, once the letters are sorted
        return out + sorted_faults(puzzle, names, lines, told)
    beside = []
    if any(printed) and len(laid) == len(lines) and not clash:     # the page laid these: no choice to price
        beside = [one for one, page in zip(laid, printed) if page]
        names, lines, start, laid, told, own, guessed = ([one for one, page in zip(some, printed) if not page]
                                                         for some in (names, lines, start, laid, told, own, guessed))
        if not lines:
            return out
    if stated and not clash and len(laid) == len(lines) and barred_track(puzzle):    # the bars lay every step: the start, and one way for all
        if out := [*out, *track_faults(puzzle, [(name, item, run) for name, item, (run, _, _) in zip(names, lines, told)])]:
            return out
        start = [[told_[0][0]] if item.get("label") else [] for item, told_ in zip(lines, told)]
        total, own = 1.0, [0.0] * len(lines)
    else:
        total, own = path_choices(told, size) if way in (None, "path") else (sum(own), own)
    if way in (None, "path") and entry_instructions.stated(puzzle):     # a line whose answer spells its path chose no bend
        own = [bits if (said := entry_instructions.bits(puzzle, item, run)) is None else min(bits, said)
               for bits, item, (run, _, _) in zip(own, lines, told)]
    free = [log2(len(letters)) * (not squares) for squares in start]  # a start no number gives: any square
    where = log2(comb(len(letters), len(mines))) if way == "mines" else 0  # which squares the mines are in
    begun = start_bits(puzzle, start, len(letters))
    if said := split_starts(puzzle):
        places, begun, wrong = said
        if wrong or puzzle.get("uncluedPaths") or len(places) != len(lines):
            return [*out, *(wrong or ["openGrid: the preamble has answers say where every line starts, and one has no such start"])]
        free = [bits for _, bits in places.values()]
    if ruled := page_rules.laid_bits(puzzle, letters) or stowaways.laid_bits(puzzle):      # the preamble's rule gave every path, and is held to them: what it left open is the choice
        bits, why = ruled
        if why:
            return [*out, f"openGrid: {why}"]
        total, own, begun, free = sum(bits.values()), list(bits.values()), 0.0, [0.0] * len(lines)
    if handed_turns.filed(puzzle):      # its faults() held every bend to the letters: what is left to choose is where each line starts
        total, own, (begun, free) = 0.0, [0.0] * len(lines), handed_turns.start_bits(puzzle, lines)
    total, own = total + begun + where, [bits + more for bits, more in zip(own, free)]
    total, own = total + sum(guessed), [bits + more for bits, more in zip(own, guessed)]
    if clash:       # which squares conflict is the fill's choice, and only lines that put one letter there agree
        total += log2(comb(len(letters), len(clash)))
        laid = [{(sq, ch) if sq in clash else sq: ch for sq, ch in one.items()} for one in laid]
    return out + unproved(names, laid, total, own, beside)


def placings(letters, square, lines, puzzle):
    """The ways the `lines` [(answer, "across", "down" or None)] of one number all read from `square`, each a list of the
    squares of each line. On a page of ordinary lights no two of one number go the same way."""
    way, size = way_of(puzzle), (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    apart = way == "heading" or option(puzzle, "unprinted")
    found = [[]]
    for answer, to in lines:
        # (which direction, its squares)
        mine = [(k if to != "down" else 1, run) for k, ray in enumerate(rays(way, square, size, stops(puzzle), to, puzzle.get("bars")))
                if (run := lies(letters, ray, answer))]
        found = [[*was, one] for was in found for one in mine if not apart or one[0] not in {k for k, _ in was}]
    return found


def number_of(label):
    """The number of a line's `label`: "6b" is the second clue of 6."""
    return int(re.match(r"\d+", label)[0])


def in_order(puzzle, letters=None):
    """({number: its square}, None) of an `unprinted` page, whose list alone gives most of the numbers: each number's square
    comes after that of the one before, along the rows, the printed ones where they stand; or (None, why it cannot be). With the
    `letters` of a solved grid each is where its lines read (placings)."""
    lines, printed = {}, {}
    for item, at in headings(puzzle):
        if not unlaid(item) and not free(puzzle, item, at):
            lines.setdefault(number_of(item["label"]), []).append((item.get("solution"), at if way_of(puzzle) == "heading" else None))
    for y, row in enumerate(puzzle["squareLabels"]):
        for x, name in enumerate(row):
            if name.isdigit():
                printed[int(name)] = x, y
    every = sorted({sq for e in puzzle["entries"] for sq in cells(e)}, key=lambda sq: sq[::-1])
    at, out = (-1, -1), {}
    for n in sorted({*lines, *printed}):
        squares = [printed[n]] if n in printed else every
        words = [line for line in lines.get(n, ()) if line[0]]
        if letters and words:
            squares = [sq for sq in squares if placings(letters, sq, words, puzzle)]
            if not squares:
                return None, f"openGrid: {n}: {', '.join(word for word, _ in words)} does not read from one square of the grid"
        after = [sq for sq in squares if sq[::-1] > at]
        if not after:
            return None, f"openGrid: {n} has no square after that of the number before it, and the numbers go along the rows in turn"
        out[n], at = after[0], after[0][::-1]
    return out, None


#: The words of a page that counts squares, some of several letters, of which a line may take some and leave the rest (Listener 3451).
SQUARES_COUNTED = re.compile(r"\bfor\s+the\s+number\s+of\s+squares\s+given\s+in\s+(?:parentheses|brackets)\b", re.I)
#: The count of a line whose clue prints its words beside it: "(4,2 words)", four squares.
WORDS_BESIDE = re.compile(r"\((\d+),\s*\d+\s+words\)")


def takes_parts(puzzle):
    """The words by which a line of this page takes only some of the letters of a full square (`partSquares` of `openGrid`), or None."""
    said = puzzle.get("openGrid")
    return said.get("partSquares") if isinstance(said, dict) else None


def counts_squares(puzzle):
    """Whether a `partSquares` page's clues count squares, not letters (Listener 3451)."""
    return bool(takes_parts(puzzle) and SQUARES_COUNTED.search(puzzle.get("preamble") or ""))


#: The lists whose members the full squares of a page hold, each in one square. A page names its list only as "a famous list" or
#: "the various bodies", for the solver to find; whichever it is, the squares hold all of one of these and nothing else.
MEMBERS = {
    "presidents": frozenset(
        "WASHINGTON ADAMS JEFFERSON MADISON MONROE JACKSON VANBUREN HARRISON TYLER POLK TAYLOR FILLMORE PIERCE BUCHANAN LINCOLN JOHNSON "
        "GRANT HAYES GARFIELD ARTHUR CLEVELAND MCKINLEY ROOSEVELT TAFT WILSON HARDING COOLIDGE HOOVER TRUMAN EISENHOWER KENNEDY NIXON "
        "FORD CARTER REAGAN CLINTON BUSH".split()),      # to 2001, when Listener 3638 was printed
    "planets": frozenset("SUN MERCURY VENUS EARTH MARS JUPITER SATURN URANUS NEPTUNE PLUTO".split()),
    # near the San Andreas Fault, as the solution of Listener 3588 names them
    "settlements": frozenset("SACRAMENTO SANFRANCISCO SANANDREAS STOCKTON MONTEREY FRESNO DEATHVALLEY SANTAMARIA LOSANGELES PALMSPRINGS".split())}
#: From the Sun out, as "the relative positions of which can be confirmed with compasses" has them stand in the grid.
ORBITS = "MERCURY VENUS EARTH MARS JUPITER SATURN URANUS NEPTUNE PLUTO".split()
#: {the list: (the way of its page, whose clues count letters, what the preamble says of its full squares)}: Listeners 3638, 3634 and 3588.
LISTED_SQUARES = {
    "presidents": ("cardinal", re.compile(
        r"\bsquares\s+need\s+to\s+accommodate\s+several\s+letters,\s+comprising\s+all\s+members\s+\(no\s+duplicates\)\s+of\s+a\s+famous\s+list\b", re.I)),
    "planets": ("either", re.compile(
        r"\bdrawing\s+the\s+various\s+bodies,\s+the\s+relative\s+positions\s+of\s+which\s+can\s+be\s+confirmed\s+with\s+compasses\b", re.I)),
    "settlements": ("cardinal", re.compile(r"\bwhere\s+solutions\s+clash,\s+a\s+settlement\s+must\s+be\s+reached\b", re.I))}
#: The lists whose names the lines through a square make between them, each letter taken by one line: SACRAL and PIMENTO make SACRAMENTO.
SHARED_OUT = ("settlements",)


#: The words of a page whose starred answers each put a run of their letters in one square, which the submitted diagram then does
#: not show: "Two or more consecutive letters in the solutions to starred clues must temporarily be clumped into a single cell" (Listener 3527).
CLUMPED = re.compile(r"\bconsecutive\s+letters\s+in\s+the\s+solutions\s+to\s+starred\s+clues\s+must\s+temporarily\s+be\s+clumped\s+into\s+a\s+single\s+(?:cell|square)\b", re.I)


def clumps(puzzle):
    """Whether the full squares of a `sixways` page are the clumps of its starred answers, by the words of its `partSquares` (CLUMPED)."""
    return way_of(puzzle) == "sixways" and bool(CLUMPED.search(takes_parts(puzzle) or ""))


def submitted(puzzle, letters):
    """(the submitted diagram of a solved page of clumps(), {square: its one letter}, or None; what is wrong with it). Its full squares take
    the letters that the unclued entries, `uncluedPaths`, have there: each entry runs straight on over the sides of the hexagons, spells
    its word with the single letters as they stand, and no two give one square different letters; and every full square is in one."""
    given, many, size = puzzle.get("uncluedPaths") or [], unclued_said(puzzle), (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    if len(given) != many:
        return None, [f"openGrid: {len(given)} unclued entries with their paths, and the preamble counts {many}"]
    out, last, seen = [], {sq: part for sq, part in letters.items() if len(part) == 1}, []
    for item in given:
        run, word, why = stated_path(puzzle, item, None)
        if not why and ({(b[0] - a[0], b[1] - a[1]) for a, b in zip(run, run[1:])} - set(ring_lights.SIX) or run not in [
                ray[:len(run)] for ray in rays("sixways", run[0], size, True)]):
            why = "its path is not straight on, one of the six ways"
        if not why and set(run) in seen:
            why = "its squares are another entry's"
        if not why and (off := [sq for sq, ch in zip(run, word) if last.setdefault(sq, ch) != ch or sq not in letters]):
            why = f"{off[0][0]},{off[0][1]} holds {last[off[0]]}"
        seen.append(set(run))
        out += [f"openGrid: unclued {item['solution']}: {why}"] if why else []
    if not out and (bare := sorted(set(letters) - set(last))):
        out.append(f"openGrid: squares of several letters that no unclued entry runs through, so nothing gives the one submitted there: {bare[:5]}")
    return (None, out) if out else (last, [])


def clump_faults(puzzle, letters, lines):
    """What is wrong with the clumps of a page of clumps() whose solved `lines` [(line, the ways it reads, as pieces_taken has them)]
    read from their numbers: a starred line takes two or more letters of just one full square and an unstarred line none of any, two lines or more
    take letters of each full square, and the unclued entries give each its one letter in the submitted diagram. The list a printed solution
    gives of the clumps, where the file keeps one, agrees (clumped_print.faults)."""
    out, through = [], Counter()
    for item, found in lines:
        star = (item["clue"].get("text") or "").lstrip().startswith("*")
        fit = [clumped for way in found for clumped in [[(sq, b - a) for sq, a, b in way if len(letters[sq]) > 1]]
               if (len(clumped) == 1 and clumped[0][1] > 1 if star else not clumped)]
        if not fit:
            out.append(f"openGrid: {item['label']}: {item['solution']} is " + ("starred, and does not take two or more letters of just one full square"
                                                                              if star else "not starred, and runs through a full square"))
        through.update({sq for clumped in fit for sq, _ in clumped})
    if thin := sorted(sq for sq, part in letters.items() if len(part) > 1 and through[sq] < 2):
        out.append(f"openGrid: full squares that fewer than two starred lines take letters of: {thin[:5]}")
    shown, why = (None, out) if out else submitted(puzzle, letters)
    return why or (clumped_print.faults(puzzle, letters, lines, shown) if clumped_print.KEY in (puzzle.get("solutions") or {}) else [])


def listed_squares(puzzle):
    """The list of LISTED_SQUARES that the full squares of this page hold, by its way and the words of its `partSquares`, or None."""
    words = takes_parts(puzzle) or ""
    return next((name for name, (way, said) in LISTED_SQUARES.items() if way == way_of(puzzle) and said.search(words)), None)


#: The words of a page whose lines go on in another row past a line down the grid (Listener 3588: an answer that crosses the San
#: Andreas Fault goes on a row lower to the right, a row higher to the left).
TRANSLATED = re.compile(r"\bcrossing\s+the\s+line\s+must\s+be\s+translated\b", re.I)


def offset_of(puzzle):
    """The `offset` of the page's `openGrid`, {"words", "after", "right"}, or None: a line that goes right out of the column before
    `after`, across the line the page prints there, goes on `right` rows lower, and one that goes left over it as many rows higher."""
    said = puzzle.get("openGrid")
    return said.get("offset") if isinstance(said, dict) else None


def offset_page_faults(puzzle):
    """What is wrong with a page's `offset`, solved or not: the preamble says its words, and the line is printed the whole way down."""
    if not (said := offset_of(puzzle)):
        return []
    if way_of(puzzle) != "cardinal" or not counts_letters_in_parts(puzzle) or said["words"] not in (puzzle.get("preamble") or "") \
            or not TRANSLATED.search(said["words"]):
        return ["openGrid: `offset` is of a `cardinal` page with `partSquares`, whose preamble says that answers that cross the line are translated"]
    after, rows = said["after"], puzzle.get("bars") or []
    if len(rows) != puzzle["dimensions"]["rows"] or not 0 < after < puzzle["dimensions"]["cols"] or any(
            [x for x, mark in enumerate(row) if mark in "r+"] != [after - 1] for row in rows):
        return [f"openGrid: `offset`: the one line the page prints down its grid is not after column {after} in every row"]
    return []


def counts_letters_in_parts(puzzle):
    """Whether lines take parts of the page's full squares while its clues count letters, not squares (LISTED_SQUARES)."""
    return bool(takes_parts(puzzle)) and not counts_squares(puzzle)


def offset_ray(ray, by, size, offset):
    """The squares a line that sets out along `ray` by steps `by` runs through where the page's `offset` moves it at each crossing."""
    if not offset or not by[0]:
        return ray
    (cols, rows), down, out = size, 0, []
    for k, (x, y) in enumerate(ray):
        if k and min(ray[k - 1][0], x) == offset["after"] - 1 and max(ray[k - 1][0], x) == offset["after"]:
            down += offset["right"] * by[0]
        out.append((x % cols, (y + down) % rows))
    return out


def part_page_faults(puzzle):
    """What is wrong with a page's `partSquares`, solved or not: they are words of its preamble, which a `fullSquares` grant rests on,
    and that preamble counts squares (`cardinal`) or says what its full squares hold (LISTED_SQUARES, or clumps())."""
    said = puzzle.get("openGrid")
    if not isinstance(said, dict) or "partSquares" not in said:
        return []
    words, preamble, way = said["partSquares"], puzzle.get("preamble") or "", way_of(puzzle)
    if words in preamble and way == "cardinal" and counts_squares(puzzle):
        return []
    if not words or words not in preamble or not (listed_squares(puzzle) or clumps(puzzle)):
        return ["openGrid: `partSquares` is of a `cardinal` page whose preamble says those words and counts squares, or of one whose words say "
                "that its full squares hold a list, or of a `sixways` one whose words say that starred answers are clumped in them"]
    return [] if full_squares.granted(puzzle) else [
        "openGrid: `partSquares` goes with a `fullSquares` grant in `preambleGrants`"]


def member_faults(puzzle, letters):
    """What is wrong with the full squares of a page that has them hold a list (LISTED_SQUARES): all its members, each once, and the bodies
    of Listener 3634 further from the Sun's square in the order of their orbits."""
    held = {part: sq for sq, part in letters.items() if len(part) > 1}
    many = sum(len(part) > 1 for part in letters.values())
    members = MEMBERS[listed_squares(puzzle)]
    if odd := sorted(held.keys() - members):
        return [f"openGrid: squares hold {', '.join(odd[:5])}, no member of the list the preamble speaks of"]
    if many != len(held) or len(held) != len(members):
        return [f"openGrid: {many} squares hold {len(held)} members of a list of {len(members)}: each has one square"]
    if "SUN" in members:
        u, v = held["SUN"]
        far = [(held[body][0] - u) ** 2 + (held[body][1] - v) ** 2 for body in ORBITS]
        if far != sorted(set(far)):
            return ["openGrid: the bodies do not stand further from the Sun in the order of their orbits, as compasses would confirm"]
    return []


def split_faults(puzzle, letters):
    """What is wrong with the solved lines of an `either` page whose lines take parts of its full squares (Listener 3634): each reads
    along a row or down a column, and the lines across and down through a full square take its name between them, one the start of it and
    the other the rest: RETURNABLE and ASSAYER cross at SATURN."""
    if why := member_faults(puzzle, letters):
        return why
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    runs = [(0, [(x, y) for x in range(cols)]) for y in range(rows)] + [(1, [(x, y) for y in range(rows)]) for x in range(cols)]
    out, taken = [], {}
    for k, item in enumerate((item for item, _ in headings(puzzle)), 1):
        if unlaid(item) or not (answer := item.get("solution")):
            continue
        found = [{(sq, down): (a, b) for sq, a, b in way} for down, run in runs for i in range(len(run))
                 for n in range(1, min(len(run) - i, len(answer)) + 1) for way in pieces_taken(letters, run[i:i + n], answer)]
        if not found:
            out.append(f"openGrid: line {k}: {answer} does not read across or down in the grid")
            continue
        for at in found[0]:     # a line that reads two ways shows only what both take
            if len(letters[at[0]]) > 1 and len({way.get(at) for way in found}) == 1:
                taken.setdefault(at, set()).add(found[0][at])
    if out or not all(item.get("solution") for item, _ in headings(puzzle)):
        return out
    return [f"openGrid: the square {x},{y} holds {part}, which no two lines, one each way, make between them"
            for (x, y), part in sorted(letters.items()) if len(part) > 1 and not any(
                sorted((one, other)) == [(0, cut), (cut, len(part))] for cut in range(1, len(part))
                for one in taken.get(((x, y), 0), ()) for other in taken.get(((x, y), 1), ()))]


#: What a page with two fills of one grid says of them (Listener 1486), each of which the check of its fill rests on.
TWO_FILLS = {
    "there are two solutions, of one design": re.compile(
        r"\bthere\s+are\s+two\s+solutions;\s+the\s+\W*design\W*\s+is\s+the\s+same\s+for\s+each\s+solution\b", re.I),
    "the letters of each solution go in a half of their own in every square": re.compile(
        r"\bthe\s+letters\s+of\s+the\s+lights\s+of\s+each\s+solution\s+are\s+to\s+be\s+entered\s+respectively\s+on\s+the\s+"
        r"(?:bottom\s+right\s+and\s+top\s+left|top\s+left\s+and\s+bottom\s+right)\s+of\s+the\s+diagonals\s+of\s+the\s+squares\b", re.I),
    "the clues follow the lights, those across first": re.compile(
        r"\bthe\s+clues\s+are\s+in\s+sequence,?\s+starting\s+with\s+those\s+across\b", re.I),
    "the blacks are symmetrical": re.compile(r"\bis\s+symmetrical\s+about\s+the\s+centre\b", re.I)}


def two_fills(puzzle):
    """Whether the page's grid is filled twice, a letter of each fill in every square (`twoFills` of `openGrid`)."""
    said = puzzle.get("openGrid")
    return isinstance(said, dict) and "twoFills" in said


def two_fill_page_faults(puzzle):
    """What is wrong with a page's `twoFills`, solved or not: its preamble says all of TWO_FILLS, a `fullSquares` grant lets a square hold
    both letters, and each clue leads to an answer in each fill (`alsoAnswers`)."""
    if not two_fills(puzzle):
        return []
    preamble = puzzle.get("preamble") or ""
    if way_of(puzzle) != "either" or takes_parts(puzzle) or not all(words.search(preamble) for words in TWO_FILLS.values()):
        return ["openGrid: `twoFills` is of an `either` page whose preamble says that " + "; ".join(TWO_FILLS)]
    if not full_squares.granted(puzzle):
        return ["openGrid: `twoFills` goes with a `fullSquares` grant in `preambleGrants`"]
    if odd := [k for k, (item, _) in enumerate(headings(puzzle), 1) if item.get("answers") != 2 or len(item.get("alsoAnswers") or ()) != 1]:
        return [f"openGrid: of two fills each clue has an answer in each, so `answers` 2 and one of `alsoAnswers`: lines {odd[:5]}"]
    return []


def two_fill_blacks(puzzle, grids):
    """The (x, y) of the squares black in every one of `grids` (each a reader's rows, "#" a black), the printed solution of a page of
    `twoFills`, which prints none: the solver fills them in. Empty where they are not symmetrical or leave other than a light a clue."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    dark = {frozenset((x, y) for y, row in enumerate(grid) for x, ch in enumerate(row) if ch == "#") for grid in grids}
    if not two_fills(puzzle) or len(dark) != 1:
        return set()
    black = set(dark.pop())
    if {(cols - 1 - x, rows - 1 - y) for x, y in black} != black or len(lights_in_sequence((cols, rows), black)) != len(off_grid(puzzle)):
        return set()
    return black


def two_fill_answers(puzzle, held):
    """{line id: its two answers end to end} of a page of `twoFills` whose squares hold `held` ({(x, y): both letters, "" a black})."""
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lights = lights_in_sequence(size, {at for at, part in held.items() if not part})
    return {cid: "".join(held[at][n] for n in (0, 1) for at in light) for (cid, _), light in zip(off_grid(puzzle), lights)}


def lights_in_sequence(size, black):
    """The lights that the squares `black` leave in a grid of `size`, each two squares or more: those across in reading order, then those down."""
    cols, rows = size
    out = []
    for run in [[(x, y) for x in range(cols)] for y in range(rows)], [[(x, y) for y in range(rows)] for x in range(cols)]:
        found = [list(part) for line in run for dark, part in groupby(line, key=black.__contains__) if not dark]
        out += sorted((part for part in found if len(part) > 1), key=lambda part: part[0][::-1])
    return out


def two_fill_faults(puzzle, letters):
    """What is wrong with the two fills of one grid (Listener 1486): each square is black or holds a letter of each, the blacks are
    symmetrical, and as the clues follow the lights, the first answer of each clue is its light in the first fill, the second in the
    second. So the blacks place every answer, and a letter no line takes, or a line in another's place, is seen."""
    size = cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if odd := [(x, y) for (x, y), part in sorted(letters.items()) if len(part) not in (0, 2)]:
        return [f"openGrid: squares that hold one letter, or more than two, where each of two fills has one: {odd[:5]}"]
    black = {sq for sq, part in letters.items() if not part}
    if odd := sorted((x, y) for x, y in black if (cols - 1 - x, rows - 1 - y) not in black):
        return [f"openGrid: the blacks are not symmetrical about the centre, as the preamble has them: {odd[:5]}"]
    lights, lines = lights_in_sequence(size, black), [item for item, _ in headings(puzzle)]
    if len(lights) != len(lines):
        return [f"openGrid: the blacks leave {len(lights)} lights for {len(lines)} clues"]
    return [f"openGrid: line {k}: {item['solution']} is not the two letters a square of its light, {both[0]} and {both[1]}"
            for k, (item, light) in enumerate(zip(lines, lights), 1)
            if item.get("solution") and item["solution"] != "".join(both := ["".join(letters[sq][n] for sq in light) for n in (0, 1)])]


#: What a `bends` page says of its lights (Listener 1430), each of which the proof of its fill rests on.
BEND_WORDS = {
    "each light bends once": re.compile(r"\bevery\s+light\s+changes\s+direction\s+once\s+and\s+only\s+once\b", re.I),
    "its numbers are where lights start and finish": re.compile(
        r"\bnumbers\s+in\s+the\s+diagram\s+indicate\s+where\s+lights\s+start\s+and\s+finish\b", re.I),
    "each light ends on the first letter of the next": re.compile(
        r"\bthe\s+last\s+letter\s+of\s+each\s+light\s+is\s+the\s+initial\s+letter\s+of\s+the\s+next\s+one\b", re.I)}
#: And the one square it gives: where its first clue's light starts.
BEND_FIRST = re.compile(r"\bclues\s+are\s+not\s+in\s+order,\s+except\s+the\s+first\s+one\s+which\s+begins\s+at\s+square\s+(\d+)\b", re.I)


def bent_once(start, n, ends, size):
    """Each way `n` letters run from the square `start`, straight in one of the eight directions and then straight in another, over no square
    twice, to one of the squares `ends`."""
    out = []
    for first in STEPS:
        for then in STEPS:
            for at in range(1, n - 1) if first != then else ():
                run = [start]
                for k in range(1, n):
                    run.append(moved(run[-1], first if k <= at else then))
                if run[-1] in ends and len(set(run)) == n and all(inside(sq, size) for sq in run):
                    out.append(run)
    return out


def one_trail(steps, start):
    """Whether the `steps` [(from, to)], each taken once, can be walked one after another from `start`."""
    if not steps:
        return True
    over = Counter(a for a, _ in steps)
    over.subtract(b for _, b in steps)
    met, todo = {start}, [start]
    while todo:
        here = todo.pop()
        new = {b for a, b in steps if a == here} - met
        met |= new
        todo += new
    uneven = {sq: n for sq, n in over.items() if n}
    return all(a in met for a, _ in steps) and (not uneven or uneven.get(start) == 1 and sorted(uneven.values()) == [-1, 1])


def bend_faults(puzzle):
    """What is wrong with a `bends` page (Listener 1430), solved or not: its preamble says BEND_WORDS, and at which printed number its first
    clue's light starts. Once solved, each line's `path` is one of bent_once between two numbers; the lines make one chain from the first, each
    starting in the square where the one before ends; every number is an end of a line and every letter on one. The list's order says nothing of
    the chain, so the proof (unproved) pays for it, and for which of its bent ways each line took from where the one before left it."""
    preamble, names = preamble_grants.stated(puzzle), puzzle["squareLabels"]
    if lost := [said for said, words in BEND_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid bends: the preamble does not say that {lost[0]}"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid bends: takes no `{odd[0]}`"]
    ends = {(x, y): name for y, row in enumerate(names) for x, name in enumerate(row) if name}
    first = BEND_FIRST.search(preamble)
    begin = [sq for sq, name in ends.items() if first and name == first[1]]
    if len(begin) != 1:
        return ["openGrid bends: the preamble does not say at which printed number the first clue's light starts"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid, own = [], [], [], []
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        ways = bent_once(run[0], len(word), ends, size) if run and run[0] in ends else []
        if run not in ways:
            out.append(f"openGrid bends: line {k}: {word or 'no answer'} does not run from a number to a number with one bend, by its `path`")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid bends: line {k}: {word} does not read along its `path`")
        else:
            called.append(f"line {k} {word}")
            laid.append(run)
            own.append(log2(len(ways)))
    if out:
        return out
    if laid[0][0] != begin[0]:
        out.append(f"openGrid bends: the first line starts at {ends[laid[0][0]]}, and the preamble has it start at {first[1]}")
    if not one_trail([(run[0], run[-1]) for run in laid[1:]], laid[0][-1]):
        out.append("openGrid bends: the lines make no one chain from the first, each starting where the one before ends")
    if spare := [name for sq, name in ends.items() if not any(sq in (run[0], run[-1]) for run in laid)]:
        out.append(f"openGrid bends: no line starts or finishes at {', '.join(spare[:5])}")
    if bare := sorted(letters.keys() - {sq for run in laid for sq in run}):
        out.append(f"openGrid bends: no line runs through {bare[0][0]},{bare[0][1]}, whose letter nothing shows")
    return out or unproved(called, laid, sum(own) + log2(factorial(len(laid) - 1)), own)


#: What a `maze` page (Listener 2717) has to say, each with the words that say it.
MAZE_WORDS = {
    "lights go sideways and down through the maze, never up": re.compile(r"\bentered sideways and down through the maze, never up\b", re.I),
    "each light but the way out finishes at a dead end": re.compile(r"\ball lights, except the way out, finish at a dead[- ]end\b", re.I)}


def maze_steps(at, size, bars):
    """The squares a `maze` line may go on to from `at`: left, right or down, through no printed bar."""
    return [to for to in ((at[0] - 1, at[1]), (at[0] + 1, at[1]), (at[0], at[1] + 1)) if inside(to, size) and not walled(at, to, bars)]


def maze_walks(run, n, size, bars):
    """Each way on from `run` to `n` squares, none twice, that finishes at a dead end (no square left to go on to) or at the way out, the
    bottom right square."""
    onward = [to for to in maze_steps(run[-1], size, bars) if to not in run]
    if len(run) == n:
        return [run] if not onward or run[-1] == (size[0] - 1, size[1] - 1) else []
    return [walk for to in onward for walk in maze_walks([*run, to], n, size, bars)]


#: A `boustrophedon` page (Listener 4021): "Clues to the maze are given in order, starting at 1 down, and entries continue in
#: boustrophedon style, later switching to across."
BOUSTROPHEDON = re.compile(r"\bclues\b[^.]*\bgiven\s+in\s+order,\s+starting\s+at\s+1\s+down,\s+and\s+entries\s+continue\s+in\s+boustrophedon\s+"
                           r"style\b[^.]{0,30}?\bswitching\s+to\s+across\b", re.I)


def boustrophedon_track(size):
    """The squares a `boustrophedon` page's entries fill, in turn: the columns from the left, the first downwards and each the
    other way from the one before, then the rows from the corner the last column ends in, the first leftwards."""
    cols, rows = size
    down = [(x, y) for x in range(cols) for y in (range(rows) if x % 2 == 0 else range(rows - 1, -1, -1))]
    ys = range(rows) if cols % 2 == 0 else range(rows - 1, -1, -1)
    return down + [(x, y) for k, y in enumerate(ys) for x in (range(cols - 1, -1, -1) if k % 2 == 0 else range(cols))]


def boustrophedon_faults(puzzle):
    """What is wrong with a `boustrophedon` page, solved or not: its preamble says BOUSTROPHEDON. Once solved, each line's `path`
    is a stretch of boustrophedon_track that begins after the line before it ends, and reads its answer. So the proof (unproved)
    pays only for the squares skipped between lines: the ways to lay lines of these lengths in this order, and for a line the
    places it could start between its neighbours."""
    if not BOUSTROPHEDON.search(preamble_grants.stated(puzzle)):
        return ["openGrid boustrophedon: the preamble does not say that the entries go in order from 1 down, in boustrophedon style, "
                "later switching to across"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid boustrophedon: takes no `{odd[0]}`"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    track = boustrophedon_track((puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]))
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, starts_at, laid, called, end = [], [], [], [], 0
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        at = next((i for i in range(end, len(track)) if track[i:i + len(run)] == run), None) if word and len(run) == len(word) else None
        if at is None:
            out.append(f"openGrid boustrophedon: line {k}: {word or 'no answer'} does not go by its `path` along the track, after the "
                       "line before it")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid boustrophedon: line {k}: {word} does not read along its `path`")
        else:
            starts_at.append(at)
            laid.append(run)
            called.append(f"line {k} {word}")
            end = at + len(run)
    if bare := sorted(set(letters) - {sq for run in laid for sq in run}):
        out.append(f"openGrid boustrophedon: letters on no line: {bare[:5]}")
    if out:
        return out
    ends = [0] + [at + len(run) for at, run in zip(starts_at, laid)]
    later = starts_at[1:] + [None]
    own = [log2((then if then is not None else len(track)) - len(run) - before + 1) for before, run, then in zip(ends, laid, later)]
    total = log2(comb(len(track) - sum(map(len, laid)) + len(laid), len(laid)))
    return unproved(called, laid, total, own)


#: A `superimposed` page (Listener 1857, 2148): two puzzles share each row and column, and the page says which clue of a pair
#: starts it and between which squares each diagonal runs.
SUPERIMPOSED = {
    "one puzzle is superimposed on the other": re.compile(r"\bsuperimposed\s+on\s+the\s+other\s+so\s+that\s+every\s+square\b", re.I),
    "the first of each pair of clues starts its line or column": re.compile(
        r"\bfirst\s+of\s+each\s+pair\s+of\s+clues\s+leads\s+to\s+the\s+light\s+which\s+begins\s+in\s+the\s+first\s+square\s+of\s+the\s+"
        r"line\s+or\s+column\b", re.I),
    "the diagonal clues give the squares they start and finish in": re.compile(
        r"\bdiagonal\s+clues,\s+indicated\s+by\s+the\s+co-?ordinates\s+of\s+the\s+squares\s+in\s+which\s+they\b[^.]{0,30}?\bstart\s+and\s+"
        r"finish\b", re.I),
}


def superimposed_faults(puzzle):
    """What is wrong with a `superimposed` page, solved or not: its preamble says SUPERIMPOSED and its `edgeLabels` letter the rows
    (left) and columns (top). A line labelled with one of those letters is one of the two of that row or column; one labelled
    "ej-an" runs straight from the square in row e, column j to that in row a, column n. Once solved, each line's `path` goes
    forward along its row or column, the two of a letter take every square of it between them, the first listed its first square,
    and a diagonal's `path` is the one its label gives. So the proof (unproved) pays only for how each pair shares its squares."""
    said = preamble_grants.stated(puzzle)
    if lost := [what for what, words in SUPERIMPOSED.items() if not words.search(said)]:
        return [f"openGrid superimposed: the preamble does not say that {lost[0]}"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid superimposed: takes no `{odd[0]}`"]
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    edges = puzzle.get("edgeLabels") or {}
    rows, columns = (((edges.get(side) or {}).get("labels") or []) for side in ("left", "top"))
    if (len(columns), len(rows)) != size:
        return ["openGrid superimposed: `edgeLabels` letter each row at the left and each column at the top"]
    whole = {name: [(x, y) for x in range(size[0])] for y, name in enumerate(rows)}
    whole.update({name: [(x, y) for y in range(size[1])] for x, name in enumerate(columns)})
    lines = [item for _, item in off_grid(puzzle)]
    pairs, slants, out = {}, {}, []
    for k, item in enumerate(lines, 1):
        label = item.get("label") or ""
        ends = re.fullmatch(r"(\w)(\w)-(\w)(\w)", label)
        if label in whole:
            pairs.setdefault(label, []).append(k)
        elif ends and {ends[1], ends[3]} <= set(rows) and {ends[2], ends[4]} <= set(columns):
            (x, y), (u, v) = [(columns.index(ends[c]), rows.index(ends[r])) for r, c in ((1, 2), (3, 4))]
            if abs(u - x) != abs(v - y) or x == u:
                out.append(f"openGrid superimposed: line {k}: {label} is not a diagonal of the grid")
            else:
                n = abs(u - x)
                slants[k] = [(x + (u - x) // n * i, y + (v - y) // n * i) for i in range(n + 1)]
        else:
            out.append(f"openGrid superimposed: line {k}: its label {label!r} names no row, column or diagonal")
    out += [f"openGrid superimposed: {name}: a row or column has two lines" for name in whole if len(pairs.get(name, ())) != 2]
    if out or not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return out
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    runs = {}
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid superimposed: line {k}: {word or 'no answer'} does not read along its `path`")
        runs[k] = run
    out += [f"openGrid superimposed: line {k}: its `path` is not the diagonal its label gives" for k, run in slants.items() if runs[k] != run]
    total, own, laid, called = 0.0, [], [], []
    for name, (first, second) in pairs.items():
        along = whole[name]
        a, b = runs[first], runs[second]
        if sorted(a + b) != along or a != sorted(a) or b != sorted(b) or a[:1] != along[:1]:
            out.append(f"openGrid superimposed: {name}: its two lines do not go forward and share its squares between them, the "
                       "first listed from the first square")
            continue
        bits = log2(comb(len(along) - 1, len(a) - 1))
        total += bits
        for k, run in ((first, a), (second, b)):
            own.append(bits)
            laid.append(run)
            called.append(f"line {k} {lines[k - 1]['solution']}")
    return out or unproved(called, laid, total, own, beside=list(slants.values()))


#: An `elbow` page (Listener 2213): each answer is a horizontal light and a vertical one of the barred diagram.
ELBOW = re.compile(r"\beach\s+answer\s+is\s+split\s+between\s+two\s+lights,\s+a\s+horizontal\s+\(numbered\)\s+and\s+a\s+vertical\.\s+half\s+the\s+"
                   r"answers\s+begin\s+horizontally,\s+left\s+to\s+right,\s+and\s+end\s+vertically\s+downwards;\s+the\s+rest\s+begin\s+vertically\s+"
                   r"upwards\s+and\s+end\s+horizontally,\s+right\s+to\s+left\b", re.I)


def bar_runs(size, bars, down, least=2):
    """The barred diagram's lights of `least` squares or more, across or (`down`) down."""
    (cols, rows), out = size, []
    for line in range(cols if down else rows):
        run = []
        for at in range(rows if down else cols):
            sq = (line, at) if down else (at, line)
            if run and walled(run[-1], sq, bars):
                out.append(run)
                run = []
            run.append(sq)
        out.append(run)
    return [run for run in out if len(run) >= least]


def elbow_faults(puzzle):
    """What is wrong with an `elbow` page, solved or not: its preamble says ELBOW and its diagram has bars. Once solved, each line's
    `path` is the across light that starts at its number and then a down light, or that down light upwards and then the across
    light backwards; each down light serves one line, and half the lines go each way. So the proof (unproved) pays only for the
    way each line goes and which down light of the length left over it takes."""
    if not ELBOW.search(preamble_grants.stated(puzzle)):
        return ["openGrid elbow: the preamble does not say that each answer is split between a numbered horizontal light and a vertical"]
    bars = puzzle.get("bars")
    if not bars:
        return ["openGrid elbow: the diagram has no bars to bound its lights"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid elbow: takes no `{odd[0]}`"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    numbered = {name: (x, y) for y, row in enumerate(puzzle["squareLabels"]) for x, name in enumerate(row) if name}
    across = {run[0]: run for run in bar_runs(size, bars, False)}
    downs = bar_runs(size, bars, True)
    out, called, laid, own, used, ways = [], [], [], [], [], []
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        flat = across.get(numbered.get(item.get("label")))
        fits = [] if not flat else [d for d in downs if len(d) == len(word) - len(flat)]
        took = [(way, d) for d in fits for way, path in enumerate((flat + d, d[::-1] + flat[::-1])) if path == run]
        if not took:
            out.append(f"openGrid elbow: line {k}: {word or 'no answer'} does not go by its `path` along the light at its number and "
                       "then a down one, as the preamble says")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid elbow: line {k}: {word} does not read along its `path`")
        else:
            ways.append(took[0][0])
            used.append(took[0][1][0])
            called.append(f"line {k} {word}")
            laid.append(run)
            own.append(1 + log2(len(fits)))
    if not out and (len(used) != len(set(used)) or len(set(used)) != len(downs)):
        out.append("openGrid elbow: each down light serves one line")
    if not out and abs(ways.count(0) - ways.count(1)) > len(lines) % 2:
        out.append("openGrid elbow: half the answers go each way")
    return out or unproved(called, laid, sum(own), own)


#: A `courses` page (Listener 2960): the holes of two golf courses are the lights of one barred diagram, two to a clue.
COURSES_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\btwo\s+18-hole\s+golf\s+courses\b", r"\bfirst\s+letter\s+of\s+each\s+light\)\s+of\s+each\s+hole\s+is\s+adjacent\s+to\b.{0,80}"
    r"\blast\s+letter\s+of\s+each\s+light\)\s+of\s+the\s+previous\s+hole\b", r"\bclues\s+is\s+actually\s+two\s+clues\s+run\s+together\b"))


def touch(a, b):
    """Whether squares `a` and `b` share a side."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1


def courses_faults(puzzle):
    """What is wrong with a `courses` page, solved or not: its preamble says COURSES_WORDS, and its barred diagram prints each
    line's number (`marked`, "1/16" for two) in two squares. Once solved, each line's `path` is two lights, each whole between
    its bars and begun in one of those squares, and the two begin beside the ends of the two of the line before. So the proof
    (unproved) pays only for which light at each number, and which of the two the line gives first."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in COURSES_WORDS):
        return ["openGrid courses: the preamble does not give two golf courses, each hole begun beside the end of the one before"]
    if not puzzle.get("bars"):
        return ["openGrid courses: the diagram has no bars to bound its lights"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way", "ownNames"})):
        return [f"openGrid courses: takes no `{odd[0]}`"]
    lines, tees = [item for _, item in off_grid(puzzle)], {}
    for m in puzzle.get("marked") or []:
        for name in (m.get("text") or "").split("/"):
            tees.setdefault(name, []).append((m["x"], m["y"]))
    if sorted(tees) != sorted(str(item.get("label")) for item in lines) or any(len(at) != 2 for at in tees.values()):
        return ["openGrid courses: the diagram does not print each line's number in two squares"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    lights = [run[::turn] for down in (False, True) for run in bar_runs(size, puzzle["bars"], down) for turn in (1, -1)]
    out, called, laid, own, used, greens = [], [], [], [], Counter(), None
    for item in lines:
        word, name = item.get("solution") or "", item["label"]
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        first, second = ([light for light in lights if light[0] == tee] for tee in tees[name])
        ways = [pair for a in first for b in second for pair in ((a, b), (b, a)) if len(a) + len(b) == len(word)]
        took = next((pair for pair in ways if pair[0] + pair[1] == run), None)
        if not took or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid courses: line {name}: {word or 'no answer'} does not read along its `path`, two whole lights from the "
                       "squares of its number")
            greens = None
            continue
        (a, b), began = (light[0] for light in took), greens
        if began and not (touch(a, began[0]) and touch(b, began[1]) or touch(a, began[1]) and touch(b, began[0])):
            out.append(f"openGrid courses: line {name}: {word} does not begin beside the ends of the line before")
        greens = [light[-1] for light in took]
        used.update(frozenset(light) for light in took)
        called.append(f"line {name} {word}")
        laid.append(run)
        own.append(log2(len(ways)))
    if not out and any(many > 1 for many in used.values()):
        out.append("openGrid courses: each light serves one line")
    return out or unproved(called, laid, sum(own), own)


#: An `interlock` page (Listener 2834): its barred diagram prints no number, and its lights are one closed chain, two to a clue.
INTERLOCK_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\blights\s+form\s+a\s+chain\s+of\s+words,\s+alternately\s+across\s+and\s+down,\s+such\s+that\s+each\s+interlocks\s+with\s+the\s+next\s+and\s+the\s+"
    r"last\s+word\s+interlocks\s+with\s+the\s+first\b", r"\beach\s+clue\s+is\s+really\s+two\s+clues\b"))


def interlock_faults(puzzle):
    """What is wrong with an `interlock` page, solved or not: its preamble says INTERLOCK_WORDS, and its bars make as many lights across,
    and as many down, as there are clues. Once solved, each line's `path` is an across light and then a down one that crosses it, the
    across light crossing the down one of the line before and the first line's that of the last, and each light serves one line. So
    the proof (unproved) pays for which two lights of the answer's length, among those that carry the chain on, each line takes."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in INTERLOCK_WORDS):
        return ["openGrid interlock: the preamble does not say that the lights are a closed chain, across and down by turns, two to a clue"]
    if not puzzle.get("bars"):
        return ["openGrid interlock: the diagram has no bars to bound its lights"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid interlock: takes no `{odd[0]}`"]
    size, lines = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), [item for _, item in off_grid(puzzle)]
    across, down = (bar_runs(size, puzzle["bars"], way) for way in (False, True))
    if not len(across) == len(down) == len(lines):
        return [f"openGrid interlock: {len(lines)} clues for {len(across)} lights across and {len(down)} down"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid, own, took = [], [], [], [], []
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        pairs = [(a, d) for a in across for d in down if len(a) + len(d) == len(word) and set(a) & set(d)]
        pair = next(((a, d) for a, d in pairs if a + d == run), None)
        if not pair or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid interlock: line {k}: {word or 'no answer'} does not read along its `path`, a whole light across and then a "
                       "whole one down that crosses it")
            continue
        if k > 1 and not out:
            pairs = [(a, d) for a, d in pairs if set(a) & set(took[-1][1])]
        took.append(pair)
        called.append(f"line {k} {word}")
        laid.append(run)
        own.append(log2(len(pairs) or 1))
    if not out:
        out = [f"openGrid interlock: line {k}: its light across does not cross the down one of the line before"
               for k, ((a, _), (_, d)) in enumerate(zip(took, [took[-1], *took]), 1) if not set(a) & set(d)]
    if not out and len({light[0] for light, _ in took}) + len({light[0] for _, light in took}) < 2 * len(lines):
        out.append("openGrid interlock: each light serves one line")
    return out or unproved(called, laid, sum(own), own)


#: A `pipes` page (Listener 3009): three pipes run through every square twice, and the letter in a square says how they run there.
PIPES_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bthree\s+pipes\b.{0,60}\benter\s+at\s+the\s+top\s+and\s+leave\s+at\s+the\s+bottom\b",
    r"\beach\s+square\s+contains\s+two\s+sections\s+of\s+pipe\s+joining\s+the\s+midpoints\s+of\s+its\s+sides,\s+in\s+one\s+of\s+three\s+configurations\b",
    r"\bthree\s+groups,\s+one\s+corresponding\s+to\s+each\s+configuration\b",
    r"\beach\s+of\s+the\s+three\s+pipes\s+traces\s+out\s+a\s+series\s+of\s+words\s+from\s+inlet\s+to\s+outlet\b"))
PIPE_JOINS = re.compile(r"\b(\d+)\s+re-entrant\s+sections\s+around\s+the\s+outside\b", re.I)
#: The sides of a square, clockwise: top, right, bottom, left.
SIDES = ((0, -1), (1, 0), (0, 1), (-1, 0))


def border(white):
    """[(square, which of its SIDES)] of the edge of the squares `white`, clockwise from the top side of the first one."""
    out, sq, side = [], min(white, key=lambda at: at[::-1]), 0
    while not out or (sq, side) != out[0]:
        out.append((sq, side))
        on = (side + 1) % 4
        ahead = sq[0] + SIDES[on][0], sq[1] + SIDES[on][1]
        beyond = ahead[0] + SIDES[side][0], ahead[1] + SIDES[side][1]
        sq, side = (sq, on) if ahead not in white else (beyond, (side - 1) % 4) if beyond in white else (ahead, side)
    return out


def pipe_joins(white, rows, cols):
    """([the three inlets], {the three outlets}, {a side on the edge: the side its outer section joins it to}), each a side of `border`:
    the inlets are the sides about the gap in the top row, the outlets those about the gap in the bottom one, and the sides
    between are joined to their neighbours two by two. None where the squares `white` leave no such gaps."""
    edge = border(white)
    gaps = [[(sq, side) for sq, side in edge if (at := (sq[0] + SIDES[side][0], sq[1] + SIDES[side][1]))[1] == row and at not in white and 0 <= at[0] < cols]
            for row in (0, rows - 1)]
    spots = [[edge.index(one) for one in gap] for gap in gaps]
    if any(len(at) != 3 or max(at) - min(at) != 2 for at in spots):
        return None
    right, left = edge[max(spots[0]) + 1:min(spots[1])], edge[max(spots[1]) + 1:] + edge[:min(spots[0])]
    if len(right) % 2 or len(left) % 2:
        return None
    pairs = [pair for way in (right, left) for pair in zip(way[::2], way[1::2])]
    return gaps[0], set(gaps[1]), {a: b for one, two in pairs for a, b in ((one, two), (two, one))}


def pipes_faults(puzzle):
    """What is wrong with a `pipes` page, solved or not: its preamble says PIPES_WORDS and how many sections join the edge, and the
    lines are in three lists, one to a pipe. Once solved, each line's `path` starts at its number, and the lines of a list, end
    to end, are one pipe from an inlet to an outlet: each letter takes it across its square in one of the three configurations,
    the same one wherever that letter stands, and every side of every square is passed once. So the proof (unproved) pays
    only for which configuration each letter has."""
    preamble = preamble_grants.stated(puzzle)
    joins = PIPE_JOINS.search(preamble)
    if not joins or not all(words.search(preamble) for words in PIPES_WORDS):
        return ["openGrid pipes: the preamble does not give three pipes, two sections to a square as its letter says"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid pipes: takes no `{odd[0]}`"]
    white = {sq for e in puzzle["entries"] for sq in cells(e)}
    plumbing = pipe_joins(white, *(puzzle["dimensions"][way] for way in ("rows", "cols")))
    if not plumbing or len(plumbing[2]) != 2 * int(joins[1]):
        return ["openGrid pipes: the edge of the grid has not three inlets, three outlets and the re-entrant sections the preamble counts"]
    lists = []
    for k, (_, item) in enumerate(off_grid(puzzle), 1):
        if "heading" in item or not lists:
            lists.append([])
        lists[-1].append((k, item))
    if len(lists) != 3:
        return ["openGrid pipes: the clues are not in three lists, one to a pipe"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for _, item in off_grid(puzzle)):
        return []
    (inlets, outlets, across), laid, called, flow = plumbing, [], [], []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    printed = {(m["x"], m["y"]): set(re.findall(r"\d+", m.get("text") or "")) for m in puzzle.get("marked") or []}
    for lines in lists:
        pipe = []
        for k, item in lines:
            word = item.get("solution") or ""
            run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
            if not word or [letters.get(sq) for sq in run] != list(word):
                return [f"openGrid pipes: line {k}: {word or 'no answer'} does not read along its `path`"]
            if item.get("label") not in printed.get(run[0], ()):
                return [f"openGrid pipes: line {k}: {word} does not start at its number"]
            called.append(f"line {k} {word}")
            laid.append(run)
            pipe += [(called[-1], sq) for sq in run]
        enters = next((side for sq, side in inlets if sq == pipe[0][1]), None)
        if enters is None:
            return [f"openGrid pipes: {pipe[0][0]} does not start at an inlet"]
        flow += [(line, sq, enters if n == 0 else None, pipe[n + 1][1] if n + 1 < len(pipe) else None) for n, (line, sq) in enumerate(pipe)]
    turns = pipe_turns(flow, letters, outlets, across)
    if isinstance(turns, str):
        return [f"openGrid pipes: {turns}"]
    if len(flow) != 2 * len(white):
        return ["openGrid pipes: the pipes do not pass each side of each square once"]
    return unproved(called, laid, log2(3) * len(turns), [0.0] * len(laid))


def pipe_turns(flow, letters, outlets, across):
    """{letter: which of the three configurations it has} by which the pipes run as `flow` says, [(the line, its square, the side it
    enters by where that is an inlet, the next square or None at the end)], or what is wrong. No side is passed twice."""
    left, far, why = [(0, None, {}, frozenset())], -1, ""
    while left:
        n, came, turns, passed = left.pop()
        if n == len(flow):
            return turns
        line, sq, enters, after = flow[n]
        came = came if enters is None else enters
        if n > far:
            far, why = n, f"{line}: its pipe does not run on from {sq[0]},{sq[1]} as {letters[sq]} lies elsewhere"
        for side, by in enumerate(SIDES):
            # 0: straight on; 1: top with right and bottom with left; 2: top with left and bottom with right
            kind = 0 if (side - came) % 4 == 2 else 1 if {side, came} in ({0, 1}, {2, 3}) else 2
            to = across.get((sq, side)) or ((sq[0] + by[0], sq[1] + by[1]), (side + 2) % 4)
            if side != came and turns.get(letters[sq], kind) == kind and not passed & {(sq, came), (sq, side)} and (
                    (sq, side) in outlets if after is None else (sq, side) not in outlets and to[0] == after):
                left.append((n + 1, to[1], {**turns, letters[sq]: kind}, passed | {(sq, came), (sq, side)}))
    return why


#: A `turns` page (Listener 2836): each answer sets off as its list is headed, and its own points of the compass turn it.
TURNS_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bentered\s+in\s+the\s+directions\s+indicated\s+above\s+each\s+set\s+of\s+clues\b",
    r"\bdigraphs\s+are\s+to\s+be\s+entered\s+in\s+a\s+single\s+square\b",
    r"\bcause\s+subsequent\s+letters\s+in\s+the\s+light\s+to\s+turn\s+in\s+the\s+appropriate\s+direction\b"))
HEADED = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}


def turned_path(word, at, by):
    """[(square, what it holds)] of `word` from the square `at` in the direction `by`: a letter, or a digraph such as NE, to a square,
    and each that is a point of the compass turns what follows it."""
    out = []
    for part in re.findall(r"[NS][EW]|.", word):
        out.append((at, part))
        by = POINTS.get(part, by)
        at = at[0] + by[0], at[1] + by[1]
    return out


def turned_lines(puzzle):
    """[(the line, the square of its number, the step its list's heading gives)], None for what the page lacks."""
    at, heading, out = {m.get("text"): (m["x"], m["y"]) for m in puzzle.get("marked") or []}, None, []
    for _, item in off_grid(puzzle):
        heading = item.get("heading") or heading
        out.append((item, at.get(str(item.get("label") or "").lstrip("*")), HEADED.get(str(heading).lower())))
    return out


def turned_run(item, at, by):
    """(the squares of the solved line `item` of a `turns` page, what each holds, why its `path` is not that or None)."""
    way = turned_path(item["solution"], at, by)
    same = " ".join(f"{x},{y}" for (x, y), part in way for _ in part) == item.get("path")
    return [sq for sq, _ in way], [part for _, part in way], None if same else "its `path` is not as its heading and its points turn it"


def turns_faults(puzzle):
    """What is wrong with a `turns` page, solved or not: its preamble says TURNS_WORDS, each list is headed by a point of the compass,
    and the diagram prints each line's number (`marked`). Once solved, each line's `path` is the one its number, its heading and
    its own letters give (turned_path), a digraph's square twice. So the lines choose nothing, and the proof (unproved) is
    that they agree where they cross."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in TURNS_WORDS):
        return ["openGrid turns: the preamble does not say that the points of the compass in an answer turn it"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid turns: takes no `{odd[0]}`"]
    lines = [(k, *line) for k, line in enumerate(turned_lines(puzzle), 1)]
    if lost := [k for k, _, at, by in lines if not at or not by]:
        return [f"openGrid turns: line {lost[0]} has no number in the diagram, or no list headed by a point of the compass"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in puzzle["offGrid"]):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid = [], [], []
    for k, item, at, by in lines:
        if not (word := item.get("solution")):
            return [f"openGrid turns: line {k} has no answer"]
        run, held, why = turned_run(item, at, by)
        if why or [letters.get(sq) for sq in run] != held:
            out.append(f"openGrid turns: line {k}: {word}: {why or 'it does not read along its `path`'}")
        called.append(f"line {k} {word}")
        laid.append(run)
    if not out and (bare := sorted(set(letters) - {sq for run in laid for sq in run})):
        out.append(f"openGrid turns: no line runs through these squares: {bare[:5]}")
    return out or unproved(called, laid, 0.0, [0.0] * len(laid))


#: A `snakes` page (Listener 2313): two players' throws follow one another round a snakes-and-ladders board.
SNAKES = re.compile(r"\bsnake-words\b.{0,80}\bladder-words\b", re.I | re.S)


def snakes_track(size):
    """The squares of a snakes-and-ladders board of `size` from square 1, bottom left: along the rows, each the other way."""
    cols, rows = size
    return [(x if k % 2 == 0 else cols - 1 - x, rows - 1 - k) for k in range(rows) for x in range(cols)]


def snakes_faults(puzzle):
    """What is wrong with a `snakes` page, solved or not: its preamble speaks of snake-words and ladder-words. Once solved, each
    list (begun by a heading) goes along snakes_track from square 1, each line on the squares after the line before. A line
    clued "Ladder-word" instead starts on the last square of the one before and goes straight up; a "Snake-word" starts there
    and goes a row down at each step, one column to either side. So the only free choice is a snake's side at each step."""
    if not SNAKES.search(preamble_grants.stated(puzzle)):
        return ["openGrid snakes: the preamble does not speak of snake-words and ladder-words"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid snakes: takes no `{odd[0]}`"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    track = snakes_track((puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]))
    place = {sq: k for k, sq in enumerate(track)}
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, laid, called, own, at = [], [], [], [], -1
    for k, item in enumerate(lines, 1):
        if item.get("heading"):
            at = -1
        word, text = item.get("solution") or "", (item.get("clue") or {}).get("text") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        kind = next((name for name in ("ladder", "snake") if text.strip().lower().startswith(f"{name}-word")), None)
        steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(run, run[1:])]
        if not word or len(run) != len(word) or any(sq not in place for sq in run):
            good = False
        elif kind is None:
            good = run == track[at + 1:at + 1 + len(run)]
        else:
            good = at >= 0 and run[0] == track[at] and all(
                step == (0, -1) if kind == "ladder" else step[1] == 1 and abs(step[0]) == 1 for step in steps)
        if not good:
            return [f"openGrid snakes: line {k}: {word or 'no answer'} does not go by its `path` from where the line before it ends"]
        if [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid snakes: line {k}: {word} does not read along its `path`")
        at = place[run[-1]]
        laid.append(run)
        called.append(f"line {k} {word}")
        own.append(len(steps) if kind == "snake" else 0)
    if bare := sorted(set(letters) - {sq for run in laid for sq in run}):
        out.append(f"openGrid snakes: letters on no line: {bare[:5]}")
    return out or unproved(called, laid, sum(own), own)


#: What a `chequers` page (Listeners 1101 and 1133) says of its two sets of lights, and which word of the second ends at which letter.
CHEQUERS = re.compile(r"\bgo\s+direct\s+from\s+one\s+number\s+to\s+the\s+other\b.*\binserted\s+in\s+alternate\s+squares\s+along\s+the\s+spiral\b"
                      r".*\bbeginning\s+at\s+the\s+first\s+blank\s+square\b.*\bthe\s+(last|penultimate)\s+word\s+of\s+this\s+set\s+"
                      r"(?:finishes|ends)\s+in\s+the\s+square\s+([A-Z])\b.*\bsum\s+of\s+the\s+letters\s+is\s+given\b", re.I | re.S)


def chequer_squares(lengths, spiral):
    """The squares of each of the words of `lengths` in turn, laid in alternate squares of `spiral` from the first blank one, or None where
    one would pass the end of the spiral or fall on a square already filled."""
    filled, out = set(), []
    for n in lengths:
        at = next((k for k in range(len(spiral)) if k not in filled), len(spiral))
        run = range(at, at + 2 * n, 2)
        if not n or run[-1] >= len(spiral) or filled & {*run}:
            return None
        filled |= {*run}
        out.append([spiral[k] for k in run])
    return out


def straight_from(a, b):
    """The squares from `a` straight to `b`, across, down or aslant; None where no such line joins them."""
    (x, y), (u, v) = a, b
    far = max(abs(u - x), abs(v - y))
    if not far or {abs(u - x), abs(v - y)} - {0, far}:
        return None
    return [(x + (u - x) // far * i, y + (v - y) // far * i) for i in range(far + 1)]


def chequers_faults(puzzle):
    """What is wrong with a `chequers` page, solved or not: its preamble says CHEQUERS. A line named by pairs of printed numbers, "2-8, 11-10",
    runs straight from the first of each pair to the second, and the figures after its clue are the count of those squares and the sum of its
    letters, A = 1; one with no answer names a part of another. The rest are A, B, C ..., each with its sum alone, and " (R)" where it goes in
    reversed. Once solved, these fill the one clockwise spiral from A, each in alternate squares from the first blank one, and the word the
    preamble names ends at its letter. The page leaves no choice of squares, and every word has its sum to answer to."""
    said = CHEQUERS.search(preamble_grants.stated(puzzle))
    if not said:
        return ["openGrid chequers: the preamble does not say that one set of lights goes from number to number and the other in alternate "
                "squares along the spiral, and where that one ends"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way", "ownNames"}):
        return [f"openGrid chequers: takes no `{odd[0]}`"]
    size = cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    printed = {name: (m["x"], m["y"]) for m in puzzle.get("marked") or [] for name in (m.get("text") or "").split()}
    spiral = next(run for run in spirals(size) if run[0] == (0, 0) and run[1] == (1, 0)) if cols > 1 < rows else []
    if not spiral or [printed.get("A"), printed.get("B"), printed.get(said[2])] != [*spiral[:2], spiral[-1]]:
        return [f"openGrid chequers: no clockwise spiral goes from the square A by B to the square {said[2]}"]
    sets, parts_of, wanted = ([], []), [], []
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        label = (item.get("label") or "").strip()
        ends = [[printed.get(n) for n in pair.split("-")] for pair in label.split(", ")]
        runs_ = [straight_from(*pair) if len(pair) == 2 and None not in pair else None for pair in ends]
        figures = [int(n) for n in re.findall(r"\d+", (re.search(r"\(([^()]*)\)$", (item.get("clue") or {}).get("text") or "") or [""])[0])]
        if unlaid(item):
            wanted.append((k, label))
        elif None not in runs_:
            run = [sq for part in runs_ for sq in part]
            if len(figures) < 2 or len(run) not in figures[:2]:
                return [f"openGrid chequers: line {k}: {label} has {len(run)} squares, and its clue ends with {figures[:2]}"]
            parts_of += label.split(", ")
            sets[0].append((k, item, run, figures[1 - figures[:2].index(len(run))]))
        elif (m := re.fullmatch(r"([A-Z])( \(R\))?", label)) and m[1] == chr(ord("A") + len(sets[1])) and len(figures) == 1:
            sets[1].append((k, item, bool(m[2]), figures[0]))
        else:
            return [f"openGrid chequers: line {k}: its label is neither pairs of printed numbers in straight lines nor the next letter, with its sum"]
    if stray := [k for k, label in wanted if label not in parts_of]:
        return [f"openGrid chequers: line {stray[0]} has no answer, and its label is no part of another's"]
    if not all(sets):
        return ["openGrid chequers: it wants lines from number to number and lines along the spiral"]
    every = [*sets[0], *sets[1]]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for _, item, _, _ in every):
        return []
    words = [item.get("solution") or "" for _, item, _, _ in every]
    out = [f"openGrid chequers: line {k}: the letters of {word or 'no answer'} do not come to {total}"
           for (k, _, _, total), word in zip(every, words) if sum(ord(c) - 64 for c in word) != total]
    laid = chequer_squares([len(word) for word in words[len(sets[0]):]], spiral)
    if out or not laid or sum(map(len, laid)) != len(spiral):
        return out or ["openGrid chequers: the words of the letters do not fill the spiral, each in alternate squares from the first blank one"]
    if laid[-1 if said[1].lower() == "last" else -2][-1] != spiral[-1]:
        return [f"openGrid chequers: the {said[1].lower()} word of the letters does not end at the square {said[2]}"]
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    squares = [*(run for _, _, run, _ in sets[0]), *(run[::-1] if back else run for run, (_, _, back, _) in zip(laid, sets[1]))]
    for (k, item, _, _), word, run in zip(every, words, squares):
        if item.get("path") != " ".join(f"{x},{y}" for x, y in run):
            out.append(f"openGrid chequers: line {k}: its `path` is not the squares the page lays it in")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid chequers: line {k}: {word} does not read along its `path`")
    return out


#: What a `chain` page (Listener 1403) says of its one chain: the numbers of the squares it begins and ends at.
CHAIN = re.compile(r"\bchain\s+beginning\s+at\s+square\s+(\d+),?\s+proceeding\s+clockwise,?\s+and\s+culminating\s+at\s+square\s+(\d+)", re.I)


def chain_faults(puzzle):
    """What is wrong with a `chain` page, solved or not: its preamble says CHAIN, so the chain is the one spiral that goes clockwise
    from the first square it names, a corner, to the second. A line with a number is a light of the chain, and one named by two
    squares, "3-2", runs straight from the first to the second. Once solved, the chain's answers fill the spiral one after
    another, in an order the page does not give. So the proof (unproved) pays for that order, against the letters the other
    lines, which the page lays, put in the chain."""
    said = CHAIN.search(preamble_grants.stated(puzzle))
    if not said:
        return ["openGrid chain: the preamble does not say which squares the clockwise chain begins and ends at"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid chain: takes no `{odd[0]}`"]
    size = cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    printed = {m["text"]: (m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("text")}
    turn = {(0, 0): (1, 0), (cols - 1, 0): (0, 1), (cols - 1, rows - 1): (-1, 0), (0, rows - 1): (0, -1)}
    start = printed.get(said[1])
    spiral = next((run for run in spirals(size) if run[0] == start and run[1] == moved(start, turn[start])), None) if start in turn else None
    if not spiral or printed.get(said[2]) != spiral[-1]:
        return [f"openGrid chain: no clockwise spiral runs from the square numbered {said[1]} to the one numbered {said[2]}"]
    chain, straight = [], []
    for k, (_, item) in enumerate(off_grid(puzzle), 1):
        label = (item.get("label") or "").strip()
        if label.isdigit():
            chain.append((k, int(label), item))
            continue
        ends = [printed.get(n) for n in label.split("-")]
        if len(ends) != 2 or None in ends or ends[0] == ends[1] or (ends[0][0] != ends[1][0] and ends[0][1] != ends[1][1]
                                                                  and abs(ends[1][0] - ends[0][0]) != abs(ends[1][1] - ends[0][1])):
            return [f"openGrid chain: line {k}: its label is neither a number nor two numbered squares in one straight line"]
        (x, y), (u, v) = ends
        far = max(abs(u - x), abs(v - y))
        straight.append((k, item, [(x + (u - x) // far * i, y + (v - y) // far * i) for i in range(far + 1)]))
    if not straight or sorted(n for _, n, _ in chain) != list(range(1, len(chain) + 1)):
        return ["openGrid chain: its lines are the chain's, numbered 1, 2, 3 ..., and those named by two squares"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for _, item in off_grid(puzzle)):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    runs_, out = {}, []
    for k, item in [*((k, item) for k, _, item in chain), *((k, item) for k, item, _ in straight)]:
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        runs_[k] = run
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid chain: line {k}: {word or 'no answer'} does not read along its `path`")
    out += [f"openGrid chain: line {k}: {item.get('solution')} does not run from the first square its label names to the second"
            for k, item, run in straight if runs_[k] != run]
    if out:
        return out
    where = {sq: i for i, sq in enumerate(spiral)}
    order = sorted(chain, key=lambda one: where[runs_[one[0]][0]])
    if [sq for k, _, _ in order for sq in runs_[k]] != spiral:
        return ["openGrid chain: the chain's answers, one after another, do not fill the spiral clockwise"]
    crossed = {sq for _, _, run in straight for sq in run}
    words = [item["solution"] for _, _, item in chain]
    own = [log2(sum(len(other) == len(item["solution"]) and all(a == b for a, b, sq in zip(other, item["solution"], runs_[k])
                                                               if sq in crossed) for other in words)) for k, _, item in chain]
    return unproved([f"{n} {item['solution']}" for _, n, item in chain], [runs_[k] for k, _, _ in chain],
                    sum(log2(i) for i in range(2, len(chain) + 1)), own, [run for _, _, run in straight])


#: What a `golf` page (Listener 4211) has to say, each with the words that say it.
GOLF_WORDS = {
    "the greens are shown as circles": re.compile(r"\bgreens\s+are\s+shown\s+as\s+circles\b", re.I),
    "each hole runs straight or turns once": re.compile(r"\beach\s+hole\s+either\s+runs\s+straight\s+to\s+its\s+green\s+or\s+is\s+a\s+dogleg\s+"
                                                        r"having\s+one\s+90-degree\s+turn\b", re.I),
    "each tee touches the green before it": re.compile(r"\btees\s+\(except\s+1\s+and\s+10\)\s+are\s+horizontally\s+or\s+vertically\s+adjacent\s+"
                                                       r"to\s+the\s+preceding\s+green\b", re.I),
    "no two holes share a cell": re.compile(r"\bno\s+two\s+share\s+a\s+cell\b", re.I)}


def golf_holes(begins, n, size, greens):
    """Each way a `golf` hole of `n` squares goes from one of `begins`: straight, or with one right-angle turn, to one of `greens`."""
    for start in begins:
        for by in STEPS:
            if by[0] and by[1]:
                continue
            for first in range(2, n + 1):
                run = [(start[0] + by[0] * k, start[1] + by[1] * k) for k in range(first)]
                turns = [(0, 0)] if first == n else [(by[1], by[0]), (-by[1], -by[0])]
                for turn in turns:
                    whole = run + [(run[-1][0] + turn[0] * k, run[-1][1] + turn[1] * k) for k in range(1, n - first + 1)]
                    if all(inside(sq, size) for sq in whole) and whole[-1] in greens:
                        yield whole


def golf_faults(puzzle):
    """What is wrong with a `golf` page, solved or not: its preamble says GOLF_WORDS, its greens are circled, and the tees of 1 and 10
    are numbered. Once solved, each line with a number is a hole (golf_holes) from beside the green before, no two sharing a square,
    and each line with a letter goes straight down its column. The preamble's count of squares no hole covers must hold. So the proof
    (unproved) pays only for which way each hole, and which start each column's answer, took."""
    preamble = preamble_grants.stated(puzzle)
    if lost := [said for said, words in GOLF_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid golf: the preamble does not say that {lost[0]}"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid golf: takes no `{odd[0]}`"]
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    greens = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("circle")}
    printed = {m["text"]: (m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("text")}
    if not {"1", "10"} <= printed.keys() or not greens:
        return ["openGrid golf: the diagram does not mark the greens and the tees of 1 and 10"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    holes, columns = {}, []
    for k, item in enumerate(lines, 1):
        word, label = item.get("solution") or "", (item.get("label") or "").strip()
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            return [f"openGrid golf: line {k}: {word or 'no answer'} does not read along its `path`"]
        if label.isdigit() and int(label) not in holes:
            holes[int(label)] = (k, word, run)
        elif label[:1].isalpha():
            columns.append((k, word, run, ord(label[0].lower()) - ord("a")))
        else:
            return [f"openGrid golf: line {k}: its label is neither a hole's number nor a column's letter"]
    if sorted(holes) != list(range(1, len(greens) + 1)):
        return [f"openGrid golf: the holes are not 1 to {len(greens)}, one for each green"]
    out, called, laid, own = [], [], [], []
    for n in sorted(holes):
        k, word, run = holes[n]
        if str(n) in ("1", "10"):
            begins = [printed[str(n)]]
        else:
            green = holes[n - 1][2][-1]
            begins = [sq for sq in (moved(green, by) for by in STEPS if not (by[0] and by[1])) if inside(sq, size)]
        ways = {tuple(way) for way in golf_holes(begins, len(word), size, greens)}
        if tuple(run) not in ways or (str(n) in printed and str(n) not in ("1", "10") and run[-1] != printed[str(n)]):
            out.append(f"openGrid golf: hole {n}: {word} does not run from its tee to a green, straight or with one turn")
            continue
        called.append(f"line {k} {word}")
        laid.append(run)
        own.append(log2(len(ways)))
    for k, word, run, x in columns:
        if run != [(x, run[0][1] + i) for i in range(len(run))]:
            out.append(f"openGrid golf: line {k}: {word} does not go straight down its column")
            continue
        called.append(f"line {k} {word}")
        laid.append(run)
        own.append(log2(size[1] - len(word) + 1))
    if out:
        return out
    on_holes = [sq for _, _, run in holes.values() for sq in run]
    if len(set(on_holes)) != len(on_holes) or len({run[-1] for _, _, run in holes.values()}) != len(holes):
        out.append("openGrid golf: two holes share a square")
    said = re.search(r"\bthere\s+are\s+(\d+)\s+cells\s+not\s+covered\s+by\s+hole\s+answers\b", preamble, re.I)
    if said and len(letters.keys() - set(on_holes)) != int(said[1]):
        out.append(f"openGrid golf: {len(letters.keys() - set(on_holes))} squares are on no hole, and the preamble says {said[1]}")
    return out or unproved(called, laid, sum(own), own)


#: Listener 3062's two series, each digit the last of the sum of the two before it, and what its preamble says of the squares left.
SERIES_STARTS = re.compile(r"\bsum of the previous two\b.*?\bstarting pairs (\d), (\d) and (\d), (\d)\b", re.I | re.S)
SERIES_LEFT = re.compile(r"\bthe (one|two|three|four|five|six) squares? not covered by these chains\b", re.I)


def series_chains(starts, size):
    """The squares of the chains a `series` page draws, for the y co-ordinate counted up from the bottom row and then down from
    the top: for each starting pair, the overlapping pairs of its digits' series until the start comes round, read (x, y) and
    (y, x)."""
    pairs = []
    for a, b in starts:
        run = [(a, b)]
        while (step := (run[-1][1], sum(run[-1]) % 10)) != (a, b) and len(run) <= 100:
            run.append(step)
        pairs.append(run)
    for up in (True, False):
        yield [[(x, size[1] - 1 - y if up else y) for x, y in ((t, s) if turned else (s, t) for s, t in run)]
               for run in pairs for turned in (False, True)]


def series_faults(puzzle):
    """What is wrong with a `series` page, solved or not: its preamble gives two starting pairs of digits, each digit after them
    the last of the sum of the two before. Once solved, the lines, in clue order, take the squares of one chain after another
    (series_chains), each chain used up once, and the squares on no chain are as many as the preamble says. The paths are
    the series', so the proof (unproved) pays only for the order of the chains and which way y counts."""
    preamble = preamble_grants.stated(puzzle)
    if not (said := SERIES_STARTS.search(preamble)):
        return ["openGrid series: the preamble does not give the starting pairs of series that add the previous two digits"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid series: takes no `{odd[0]}`"]
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    if size != (10, 10):
        return ["openGrid series: a digit names a column or a row, so the grid is 10 by 10"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    starts = [(int(said[1]), int(said[2])), (int(said[3]), int(said[4]))]
    laid, called = [], []
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            return [f"openGrid series: line {k}: {word or 'no answer'} does not read along its `path`"]
        laid.append(run)
        called.append(f"line {k} {word}")
    for chains in series_chains(starts, size):
        left, now = list(chains), []
        for k, run in enumerate(laid, 1):
            if not now:
                now = next((chain for chain in left if chain[:len(run)] == run), [])
                if not now:
                    break
                left.remove(now)
            if now[:len(run)] != run:
                break
            now = now[len(run):]
        else:
            if left or now:
                return [f"openGrid series: the lines use up {len(chains) - len(left) - bool(now)} of the {len(chains)} chains"]
            off = len(letters.keys() - {sq for run in laid for sq in run})
            count = SERIES_LEFT.search(preamble)
            if count and off != ("one", "two", "three", "four", "five", "six").index(count[1].lower()) + 1:
                return [f"openGrid series: {off} squares are on no chain, and the preamble says {count[1]}"]
            return unproved(called, laid, log2(factorial(len(chains))) + 1, [0] * len(laid))
    return ["openGrid series: the lines do not follow one another along the series' chains"]


#: Listener 3417's falling bricks, each named by the letter its answer loses, and the order of both lists of clues.
BRICKS_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bbricks\b[^.]*?\bfour\s+squares\b[^.]*?\bfall\b", r"\bdeleted\s+letter\s+indicates\s+the\s+shape\s+of\s+the\s+brick\b",
    r"\bbrick\s+clues\s+appear\s+in\s+the\s+order\s+in\s+which\s+the\s+bricks\s+were\s+built\s+up\b",
    r"\brow\s+clues\s+appear\s+in\s+order\s+from\s+the\s+bottom\b"))
#: The squares of each brick, one way up: the other ways are its quarter turns.
BRICKS = {"I": ((0, 0), (1, 0), (2, 0), (3, 0)), "O": ((0, 0), (1, 0), (0, 1), (1, 1)), "T": ((0, 0), (1, 0), (2, 0), (1, 1)),
          "L": ((0, 0), (0, 1), (0, 2), (1, 2)), "J": ((1, 0), (1, 1), (1, 2), (0, 2)),
          "S": ((1, 0), (2, 0), (0, 1), (1, 1)), "Z": ((0, 0), (1, 0), (1, 1), (2, 1))}


def turns(shape):
    """The ways a brick of `shape` can lie, each as its squares set against the top and left, in reading order."""
    out = set()
    for _ in range(4):
        left, top = min(x for x, _ in shape), min(y for _, y in shape)
        out.add(tuple(sorted(((x - left, y - top) for x, y in shape), key=lambda sq: sq[::-1])))
        shape = [(-y, x) for x, y in shape]
    return out


def brick_faults(puzzle):
    """What is wrong with a `bricks` page, solved or not: its preamble says BRICKS_WORDS and its lines are one for each four
    squares and then one for each row. Once solved, a row's line reads along its row, the first at the bottom. Each brick's
    line, whose answer is its word less one letter (`alteration.from`), reads its `path` left to right and top to bottom, in
    a brick that the lost letter names, which rests on the floor or on an earlier brick; together the bricks fill the grid.
    So the proof (unproved) pays for where each brick lies and which way up."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in BRICKS_WORDS):
        return ["openGrid bricks: the preamble does not say what the bricks are, how one is named and the order of both lists"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid bricks: takes no `{odd[0]}`"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines, count = [item for _, item in off_grid(puzzle)], cols * rows // 4
    if cols * rows % 4 or len(lines) != count + rows:
        return [f"openGrid bricks: {len(lines)} lines, not {count} for the bricks and {rows} for the rows"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    laid, own, called, full = [], [], [], set()
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        if k > count:
            run = [(x, rows - (k - count)) for x in range(cols)]
        else:
            run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            return [f"openGrid bricks: line {k}: {word or 'no answer'} does not read along "
                    f"{'its row' if k > count else 'its `path`'}"]
        laid.append(run)
        called.append(f"line {k} {word}")
        if k > count:
            own.append(0)
            continue
        whole = (item.get("alteration") or {}).get("from") or ""
        lost = {ch for i, ch in enumerate(whole) if whole[:i] + whole[i + 1:] == word}
        left, top = min(x for x, _ in run), min(y for _, y in run)
        shape = tuple((x - left, y - top) for x, y in run)
        named = next((ways for ch in sorted(lost) if ch in BRICKS and shape in (ways := turns(BRICKS[ch]))), None)
        if named is None:
            return [f"openGrid bricks: line {k}: {word} from {whole or 'nothing'} is not a brick that the lost letter names, "
                    "read left to right and top to bottom"]
        if full & set(run) or not any(y == rows - 1 or (x, y + 1) in full for x, y in run):
            return [f"openGrid bricks: line {k}: {word} does not come to rest on the floor or an earlier brick"]
        full |= set(run)
        own.append(log2(cols * rows) + log2(len(named)))
    if len(full) != cols * rows:
        return [f"openGrid bricks: the bricks fill {len(full)} of the {cols * rows} squares"]
    return unproved(called, laid, sum(own), own)


#: A `bishops` page (Listener 873): one clue for two lights, which two bishops take from squares of one number.
BISHOPS_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bpawns\b[^.]*?\bstops\b", r"\beach\s+light\s+is\s+a\s+bishop\Ws\s+move\b",
    r"\bone\s+moving\s+always\s+diagonally\s+down\s+on\s+squares\s+of\s+his\s+own\s+colour\W\s*and\s+his\s+opponent\s+correspondingly\s+up\b",
    r"\bboth\s+bishops\s+answer\s+the\s+whole\s+clue\b[^.]*?\breturn\s+different\s+answers\b"))
BISHOPS_SIDE = re.compile(r"\bto\s+the\s+(left|right)\W*$", re.I)


def bishop_lights(puzzle, colour):
    """([(down light, up light)] for each line, why not). Both start at squares that print the line's number, the bishop going
    down on the squares whose column and row add to an even number (`colour` 0) or an odd one (1), the other on the rest. Each
    goes to the side its list's heading names, as far as a pawn, which is no square of the entries, or the board's edge."""
    white, names = {sq for e in puzzle["entries"] for sq in cells(e)}, puzzle["squareLabels"]
    out, heading = [], ""
    for k, item in enumerate(puzzle["offGrid"], 1):
        heading, label = item.get("heading") or heading, item.get("label")
        if not (side := BISHOPS_SIDE.search(heading)) or not label:
            return [], f"line {k} is under no heading that says left or right, or has no number"
        dx, pair = 1 if side[1].lower() == "right" else -1, []
        for down in (True, False):
            at = [(x, y) for y, row in enumerate(names) for x, name in enumerate(row)
                  if label in two_numbers(name) and (x + y) % 2 == (colour if down else 1 - colour)]
            if len(at) != 1:
                return [], f"{label} is printed on {len(at)} squares of the colour of the bishop going {'down' if down else 'up'}"
            run, sq = [], at[0]
            while sq in white:
                run.append(sq)
                sq = moved(sq, (dx, 1 if down else -1))
            if moved(at[0], (-dx, -1 if down else 1)) in white:
                return [], f"{label} starts a move {'down' if down else 'up'} at no pawn and no edge"
            pair.append(run)
        count = item["clue"].get("enumeration")
        if len(pair[0]) != len(pair[1]) or count and str(len(pair[0])) != count:
            return [], f"{label} to the {side[1].lower()} moves {len(pair[0])} squares down and {len(pair[1])} up, and its clue counts {count}"
        out.append(pair)
    return out, None


def bishop_faults(puzzle):
    """What is wrong with a `bishops` page, solved or not: its preamble says BISHOPS_WORDS, each clue has two answers, and the
    numbers, headings, pawns and counts place every move one way only (bishop_lights), and every square is on a move.
    Once solved, a line's answer is the two end to end, the one going down first, and they differ. The page lays every
    light, so the letters that cross are all the proof there is to ask for."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in BISHOPS_WORDS):
        return ["openGrid bishops: the preamble does not say that pawns stop two bishops, one going down and one up, who answer one clue differently"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid bishops: takes no `{odd[0]}`"]
    lines = puzzle.get("offGrid") or []
    if odd := [k for k, item in enumerate(lines, 1) if item.get("answers") != 2 or len(item.get("alsoAnswers") or ()) != 1]:
        return [f"openGrid bishops: each clue has an answer for each bishop, so `answers` 2 and one of `alsoAnswers`: lines {odd[:5]}"]
    tried = [bishop_lights(puzzle, colour) for colour in (0, 1)]
    laid = [lights for lights, why in tried if why is None]
    if len(laid) != 1:
        return [f"openGrid bishops: {why}" for _, why in tried if why] or ["openGrid bishops: either bishop could be the one going down"]
    used = {sq for pair in laid[0] for run in pair for sq in run}
    if odd := sorted(sq for e in puzzle["entries"] for sq in cells(e) if sq not in used):
        return [f"openGrid bishops: squares that are on no move: {odd[:5]}"]
    letters = {sq: part for e in puzzle["entries"] if e.get("solution") for sq, part in zip(cells(e), parts(e))}
    out = []
    for item, pair in zip(lines, laid[0]):
        word = item.get("solution")
        down, up = ("".join(letters.get(sq) or " " for sq in run) for run in pair)
        if word and " " not in down + up and (word != down + up or down == up):
            out.append(f"openGrid bishops: {item['label']}: {word} is not two answers, {down} going down and {up} going up")
    return out


#: Listener 1777: each clue gives three words, which go in as the base and the two sides of a triangle.
ISOSCELES_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bthree\s+words\b[^.]*\bthe\s+base\s+and\s+two\s+sides\s+of\s+an\s+isosceles\s+triangle\b",
    r"\bstanding\s+on\s+its\s+base\s+or\s+inverted\b", r"\bbase\s+words\s+are\s+to\s+be\s+entered\s+reading\s+from\s+left\s+to\s+right\b",
    r"\bsides\s+of\s+the\s+triangle\s+must\s+run\s+from\s+apex\s+to\s+base\b", r"\bclue\s+number\s+appears\s+at\s+the\s+apex\b"))


def triangle(apex, side, down):
    """The squares of a base, a left and a right side of `side` squares each, whose sides leave `apex` a square aslant at a time, going
    `down` (1) or up (-1): the base joins their ends, and the three are one list, the base first."""
    x, y = apex
    return [*((x + i, y + down * (side - 1)) for i in range(1 - side, side)),
            *((x + to * i, y + down * i) for to in (-1, 1) for i in range(side))]


def covering(choices, squares, tries=10000):
    """One of each line's `choices`, sets of squares, that together take in all `squares`, or None when none do (or none is
    found in `tries` steps). A line with one choice takes it; the rest are tried square by square, on the squares still bare,
    and a line no bare square needs takes its first."""
    def walk(chosen, bare):
        nonlocal tries
        if not bare:
            return chosen
        tries -= 1
        if tries < 0:
            return None
        may = {sq: [(i, read) for i, reads in enumerate(choices) if i not in chosen for read in reads if sq in read] for sq in bare}
        for i, read in may[min(bare, key=lambda sq: (len(may[sq]), sq))]:
            if (found := walk({**chosen, i: read}, bare - read)) is not None:
                return found
        return None
    fixed = {i: reads[0] for i, reads in enumerate(choices) if len(reads) == 1}
    found = walk(fixed, squares - set().union(*fixed.values()))
    return None if found is None else [found.get(i, reads[0]) for i, reads in enumerate(choices)]


def isosceles_faults(puzzle):
    """What is wrong with an `isosceles` page, solved or not: its preamble says ISOSCELES_WORDS, each clue has three answers and a
    number of its own, and each number the diagram prints is a clue's. The page does not say where a triangle whose number it leaves
    out goes, nor which way up any stands, so an unsolved page states neither. A line's solution is its base and then its two sides, the
    left one first. Once all is solved each reads round a triangle with its printed number, if any, at the apex; the triangles use
    every square; and the squares they share are more than chance would give (unproved)."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in ISOSCELES_WORDS):
        return ["openGrid isosceles: the preamble does not say that three words make a triangle, either way up, with the clue number at its apex"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid isosceles: takes no `{odd[0]}`"]
    lines = puzzle.get("offGrid") or []
    names = [item.get("label") for item in lines]
    if odd := [k for k, item in enumerate(lines, 1) if item.get("answers") != 3 or "alsoAnswers" in item]:
        return [f"openGrid isosceles: each clue gives three words, so `answers` 3 and no `alsoAnswers`: lines {odd[:5]}"]
    if None in names or len(set(names)) < len(names):
        return ["openGrid isosceles: each clue has a number of its own"]
    squares = {sq for e in puzzle["entries"] for sq in cells(e)}
    printed = {name: (x, y) for y, row in enumerate(puzzle["squareLabels"]) for x, name in enumerate(row) if name}
    if odd := sorted(set(printed) - set(names)):
        return [f"openGrid isosceles: printed numbers with no clue: {odd[:5]}"]
    out = []
    if odd := [item["label"] for item in lines if (word := item.get("solution")) and (len(word) % 4 != 3 or len(word) < 7)]:
        return [f"openGrid isosceles: a base is one short of its two sides together, so these solutions are no triangle: {odd[:5]}"]
    if not all("solution" in item for item in (*lines, *puzzle["entries"])):
        return out
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    laid, own = [], []
    for item in lines:
        word, side = item["solution"], (len(item["solution"]) + 1) // 4
        apexes = [printed[item["label"]]] if item["label"] in printed else sorted(squares - set(printed.values()))
        open_ones = [run for at in apexes for down in (1, -1) if squares.issuperset(run := triangle(at, side, down))]
        if not (reads := [run for run in open_ones if all(letters[sq] == ch for sq, ch in zip(run, word))]):
            out.append(f"openGrid isosceles: {item['label']}: {word} does not read round a triangle"
                       + (" from its number" if item["label"] in printed else ""))
            continue
        laid.append([set(run) for run in reads])
        own.append(log2(len(open_ones)))
    if out:
        return out
    if (chosen := covering(laid, squares)) is None:
        odd = sorted(squares - set().union(*(reads[0] for reads in laid)))
        return [f"openGrid isosceles: squares on no triangle, and the preamble fills them all: {odd[:5]}"]
    return unproved(names, chosen, sum(own), own)


#: Listeners 2015, 2039: a back row of chessmen crosses an elongated board, one word a move, to the like squares at the other end.
CHESSMEN_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\bback\s+row\s+of\s+a\s+set\s+of\s+white\s+chessmen\b", r"\bmoves\s+in\s+the\s+orthodox\s+fashion\b",
    r"\blast\s+letter\s+of\s+one\s+word\s+being\s+the\s+first\s+of\s+the\s+next\b",
    r"\bcorresponding\s+position\s+[io]n\s+the\s+bottom\s+row\b", r"\bKnights\W\s*moves\s+are\s+all\s+of\s+four\s+letters\b"))
#: "The King's journey, which follows the numbered squares in sequence"
KING_NUMBERED = re.compile(r"\bKing\W?s\s+journey,\s+which\s+follows\s+the\s+numbered\s+squares\s+in\s+sequence\b", re.I)
#: The pieces of a back row, from one side, as the lines' headings name them.
CHESSMEN = ("KR", "KKt", "KB", "K", "Q", "QB", "QKt", "QR")
STRAIGHT, SLANT = ((1, 0), (-1, 0), (0, 1), (0, -1)), ((1, 1), (-1, 1), (1, -1), (-1, -1))


def man_moves(piece, run, size):
    """The bits of choice the word of `piece` along `run` took from its first square, or None where the piece cannot go so. The
    King's journey takes no square of `size` twice, so each step chooses among the squares about him still untrodden."""
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(run, run[1:])]
    if piece == "K":
        bits = 0.0
        for i, (a, b) in enumerate(zip(run, run[1:])):
            free = [sq for dx, dy in STRAIGHT + SLANT if 0 <= (sq := (a[0] + dx, a[1] + dy))[0] < size[0]
                    and 0 <= sq[1] < size[1] and sq not in run[:i + 1]]
            if b not in free:
                return None
            bits += log2(len(free))
        return bits if steps else None
    if piece.endswith("Kt"):
        turned = len(steps) == 3 and set(steps) <= set(STRAIGHT) and sorted(Counter(steps).values()) == [1, 2]
        a, b = sorted(Counter(steps), key=steps.count) if turned else (None, None)
        return 4 if turned and steps[1] == b and a[0] * b[0] + a[1] * b[1] == 0 else None
    ways = {"R": STRAIGHT, "B": SLANT, "Q": STRAIGHT + SLANT}[piece[-1]]
    return log2(len(ways)) if len(set(steps)) == 1 and steps[0] in ways else None


def chessmen_faults(puzzle):
    """What is wrong with a `chessmen` page, solved or not: its preamble says CHESSMEN_WORDS, and two lines for the top and bottom
    rows come before those headed by CHESSMEN. Once solved, the two read along their rows, and each piece's words follow one
    another from its own square of the top row to a square of its kind in the bottom one, each starting on the square the last
    ended on and lying as the piece moves (man_moves); together the lines fill the grid. Where the page numbers the King's journey
    (KING_NUMBERED) his path is the numbers in order, from his square in the top row to the bottom one. So the proof (unproved)
    pays for which side the King's Rook stands, unless the King's number tells it, and which way each word went."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in CHESSMEN_WORDS):
        return ["openGrid chessmen: the preamble does not give the chessmen's back row and how their words follow one another"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid chessmen: takes no `{odd[0]}`"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines = [item for _, item in off_grid(puzzle)]
    men, piece = [], None
    for k, item in enumerate(lines, 1):
        piece = item["heading"] if item.get("heading") in CHESSMEN else piece
        men.append((k, piece, item))
    if cols != 8 or [piece for _, piece, _ in men].count(None) != 2 or sorted({p for _, p, _ in men if p}) != sorted(CHESSMEN):
        return ["openGrid chessmen: the lines are not two for the rows and then some for each of " + ", ".join(CHESSMEN)]
    journey = []
    if KING_NUMBERED.search(preamble):
        marks = sorted((int(m["text"]), (m["x"], m["y"])) for m in puzzle.get("marked") or [] if str(m.get("text")).isdigit())
        journey = [sq for _, sq in marks]
        if [n for n, _ in marks] != list(range(1, len(marks) + 1)) or len(marks) < 2 or man_moves("K", journey, (cols, rows)) is None \
                or [journey[0][1], journey[-1][1]] != [0, rows - 1] or journey[0][0] not in (3, 4):
            return ["openGrid chessmen: the numbered squares are not a King's journey from his square in the top row to the bottom one"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    laid, own, called, walks, walked = [], [], [], {}, []
    for k, piece, item in men:
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            return [f"openGrid chessmen: line {k}: {word or 'no answer'} does not read along its `path`"]
        if piece is None:
            bits = 0 if run == [(x, (rows - 1) * (k - 1)) for x in range(cols)] else None
        else:
            bits = man_moves(piece, run, (cols, rows))
            if piece in walks and walks[piece][1] != run[0]:
                return [f"openGrid chessmen: line {k}: {word} does not start where the last word of {piece} ended"]
            walks[piece] = walks.get(piece, (run[0],))[0], run[-1]
            if piece == "K":
                walked = walked[:-1] + run
                bits = 0 if journey and bits is not None else bits
        if bits is None:
            return [f"openGrid chessmen: line {k}: {word} does not go as {piece or 'a row'} goes"]
        laid.append(run)
        own.append(bits)
        called.append(f"line {k} {word}")
    side = [walks[piece][0][0] for piece in CHESSMEN]
    # "a corresponding position": a square where a man of its kind stands, for a bishop keeps to its colour.
    kind = {x: piece.lstrip("KQ") or piece for x, piece in zip(side, CHESSMEN)}
    ends = [walks[piece][1] for piece in CHESSMEN]
    if side not in (list(range(8)), list(range(7, -1, -1))) or any(walks[piece][0] != (x, 0) for x, piece in zip(side, CHESSMEN)) \
            or len(set(ends)) != 8 or any(y != rows - 1 or kind.get(x) != kind[at] for at, (x, y) in zip(side, ends)):
        return ["openGrid chessmen: the pieces do not go from their back row to the squares of their kind in the bottom row"]
    if journey and walked != journey:
        return ["openGrid chessmen: the King does not follow the numbered squares in sequence"]
    if len({sq for run in laid for sq in run}) != cols * rows:
        return ["openGrid chessmen: the lines leave squares empty"]
    return unproved(called, laid, sum(own) + (not journey), own)


def doublemoves_faults(puzzle):
    """What is wrong with a `doublemoves` page (chess_lights.double_lines), solved or not. Once solved, each line's `path` is one of its
    piece's double moves and its answer reads along it, and the crossings pay for the choice among them (unproved)."""
    out, ways = chess_lights.double_lines(puzzle)
    if out or not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in puzzle["offGrid"]):
        return out
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    called, laid, own = [], [], []
    for k, (item, runs) in enumerate(zip(puzzle["offGrid"], ways), 1):
        word = item.get("solution") or ""
        run = tuple(tuple(map(int, square.split(","))) for square in item.get("path", "").split())
        if run not in runs:
            out.append(f"openGrid doublemoves: line {k}: the `path` of {word or 'no answer'} is no double move of its piece to its square")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid doublemoves: line {k}: {word} does not read along its `path`")
        else:
            called.append(f"line {k} {word}")
            laid.append(list(dict.fromkeys(run)))
            own.append(log2(len(runs)))
    return out or unproved(called, laid, sum(own), own)


def chessboard_faults(puzzle):
    """What is wrong with a `chessboard` page (chess_lights), solved or not. Once solved, the proof (unproved) pays for which of its
    legal moves each piece made, and for nothing else: the page says where each starts."""
    if (out := chess_lights.page_faults(puzzle)) or not all(e.get("solution") for e in puzzle["entries"]) \
            or not any(item.get("solution") for _, item in off_grid(puzzle)):
        return out
    out, called, laid, own = chess_lights.laid(puzzle, {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))})
    return out or unproved(called, laid, sum(own), own)


def tour_faults(puzzle):
    """What is wrong with a `tours` page (knight_tours), solved or not. Once solved, every letter is read by both knights, and the proof
    (unproved) pays for the ways each could have gone between his printed numbers."""
    if (out := knight_tours.page_faults(puzzle, cube_laid)) or not all(e.get("solution") for e in puzzle["entries"]) \
            or not any(item.get("solution") for _, item in off_grid(puzzle)):
        return out
    out, called, laid, own, total = knight_tours.laid(puzzle, {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}, cube_laid)
    return out or unproved(called, laid, total, own)


def garden_faults(puzzle):
    """What is wrong with a solved page of a queen and her dog (garden_walk): every letter is read by both, and the proof (unproved) pays for
    the ways each could have gone."""
    out, called, laid, own, total = garden_walk.laid(puzzle, {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e)) if part})
    return out or unproved(called, laid, total, own)


#: Listener 3086: each row and column of the diagram is three holes of one round of golf, each hole clued once a round.
ROUNDS_WORDS = tuple(re.compile(said, re.I | re.S) for said in (
    r"\beach\s+line\s+of\s+the\s+diagram,\s*across\s+and\s+down,\s*represents\s+three\s+holes\s+in\s+correct\s+order\b",
    r"\bfor\s+each\s+of\s+the\s+18\s+holes\s+there\s+are\s+four\s+normal\s+clues,\s*one\s+for\s+each\s+round\b"))


def rounds_faults(puzzle):
    """What is wrong with a `rounds` page, solved or not: its preamble says ROUNDS_WORDS, and it has four lines for each hole, in
    hole order. Once solved, each row and column holds three lines end to end, reading right or down, for three holes in order:
    1 to 3, 4 to 6 and so on, each three taking four of the rows and columns. The starts are the tiling's, so the proof
    (unproved) pays for which rows and columns each three holes take and which round's line goes in each."""
    preamble = preamble_grants.stated(puzzle)
    if not all(words.search(preamble) for words in ROUNDS_WORDS):
        return ["openGrid rounds: the preamble does not say each row and column is three holes in order, each clued once a round"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid rounds: takes no `{odd[0]}`"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines = [item for _, item in off_grid(puzzle)]
    if (cols, rows, len(lines)) != (12, 12, 72):
        return ["openGrid rounds: 18 holes played four times fill 12 rows and 12 columns with 72 lines"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    laid, called, strips = [], [], {}
    for k, item in enumerate(lines):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or [letters.get(sq) for sq in run] != list(word):
            return [f"openGrid rounds: line {k + 1}: {word or 'no answer'} does not read along its `path`"]
        x, y = run[0]
        down = len(run) > 1 and run[1] == (x, y + 1)
        if run != [(x, y + i) if down else (x + i, y) for i in range(len(run))]:
            return [f"openGrid rounds: line {k + 1}: {word} does not read straight across or down"]
        strips.setdefault((down, x if down else y), []).append((y if down else x, k // 4, len(run)))
        laid.append(run)
        called.append(f"line {k + 1} {word}")
    threes = Counter()
    for (down, at), held in strips.items():
        held.sort()
        starts = [start for start, _, _ in held]
        holes = [hole for _, hole, _ in held]
        if starts != [sum(length for _, _, length in held[:i]) for i in range(len(held))] or sum(n for _, _, n in held) != 12 \
                or holes != list(range(holes[0], holes[0] + 3)) or holes[0] % 3:
            return [f"openGrid rounds: {'column' if down else 'row'} {at + 1} is not three holes in order, end to end"]
        threes[holes[0]] += 1
    if len(strips) != 24 or set(threes.values()) != {4}:
        return ["openGrid rounds: each three holes are not played in four of the rows and columns"]
    choice = log2(factorial(24) // factorial(4) ** 6) + 18 * log2(factorial(4))
    return unproved(called, laid, choice, [log2(24)] * len(laid))


def maze_faults(puzzle):
    """What is wrong with a `maze` page (Listener 2717), solved or not: its preamble says MAZE_WORDS and its diagram has bars, the maze's walls.
    Once solved, each line's `path` is one of maze_walks from its number's square, and reads its answer; at most one line, the way out, goes no
    dead end, and it finishes at the bottom right; every letter is on a line. The bars leave few walks, so the proof (unproved) pays only for
    which of them each line took."""
    preamble, names, bars = preamble_grants.stated(puzzle), puzzle["squareLabels"], puzzle.get("bars")
    if lost := [said for said, words in MAZE_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid maze: the preamble does not say that {lost[0]}"]
    if not bars:
        return ["openGrid maze: the diagram has no bars for the maze's walls"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid maze: takes no `{odd[0]}`"]
    lines = [item for _, item in off_grid(puzzle)]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    numbered = {name: (x, y) for y, row in enumerate(names) for x, name in enumerate(row) if name}
    out, called, laid, own, through = [], [], [], [], []
    for k, item in enumerate(lines, 1):
        word, label = item.get("solution") or "", re.match(r"\d+", item.get("label") or "")
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        start = numbered.get(label[0]) if label else None
        walks = maze_walks([start], len(word), size, bars) if start and word else []
        if run not in walks:
            out.append(f"openGrid maze: line {k}: {word or 'no answer'} does not go by its `path` from its number, sideways and down through "
                       "no bar, to a dead end or the way out")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid maze: line {k}: {word} does not read along its `path`")
        else:
            called.append(f"line {k} {word}")
            laid.append(run)
            own.append(log2(len(walks)))
            if any(to not in run for to in maze_steps(run[-1], size, bars)):
                through.append(k)
    if out:
        return out
    if len(through) > 1:
        out.append(f"openGrid maze: only the way out finishes short of a dead end, and lines {through[:5]} do")
    if bare := sorted(letters.keys() - {sq for run in laid for sq in run}):
        out.append(f"openGrid maze: no line runs through {bare[0][0]},{bare[0][1]}, whose letter nothing shows")
    return out or unproved(called, laid, sum(own), own)


#: What a `walk` page (Listener 2614) has to say, each with the words that say it.
WALK_WORDS = {
    "a path starts in each corner": re.compile(r"\bstarting in each corner is a\b[^.]*\bpath\b", re.I),
    "only one path leads to the square marked X": re.compile(r"\bmarked X\b.*?\bonly one path leads to\b", re.I | re.S),
    "it moves in any direction but diagonally": re.compile(r"\bmove in any direction \(except diagonally\)", re.I),
    "it stands still twice and otherwise keeps moving": re.compile(r"\bmust stand still twice but at all other times must keep moving\b", re.I),
    "each square but the central one is covered exactly twice": re.compile(r"\beach square, apart from the central one, is covered exactly twice\b",
                                                                          re.I)}


def walk_ways(begin, moves, ends, squares):
    """How many walks of `moves` steps, across or down from square to touching square, lead from `begin` to one of `ends`."""
    at = Counter([begin])
    for _ in range(moves):
        then = Counter()
        for (x, y), n in at.items():
            for sq in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if sq in squares:
                    then[sq] += n
        at = then
    return sum(at[sq] for sq in set(ends))


def walk_faults(puzzle):
    """What is wrong with a `walk` page (Listener 2614), solved or not: its preamble says WALK_WORDS, every line has its number printed once, and
    four lines start in the corners, the first of each path. Once solved, each line's `path` starts at its number, and the lines of a path, end to
    end, are one walk; one of the four ends on the X of the central square, which no other step covers. The four stand still twice between them, and
    cover every other square exactly twice.
    The proof pays for every walk that the letters' count allows from a number to beside the next one (walk_ways), and for where the two stand-stills
    come. A letter had to agree at each square's second visit, by the same line too: nothing but the walk chose to come back there."""
    preamble, names = preamble_grants.stated(puzzle), puzzle["squareLabels"]
    if lost := [said for said, words in WALK_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid walk: the preamble does not say that {lost[0]}"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid walk: takes no `{odd[0]}`"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    squares = {sq for e in puzzle["entries"] for sq in cells(e)}
    if len(squares) != cols * rows or not cols % 2 or not rows % 2:
        return ["openGrid walk: its grid is no full one with a central square"]
    middle = cols // 2, rows // 2
    printed = {}
    for y, row in enumerate(names):
        for x, name in enumerate(row):
            if name:
                printed.setdefault(name, []).append((x, y))
    lines = [item for _, item in off_grid(puzzle)]
    if sorted(printed) != sorted(str(item.get("label")) for item in lines) or any(len(at) != 1 for at in printed.values()):
        return ["openGrid walk: its lines are not the numbers that the grid prints, each once"]
    begin = [printed[item["label"]][0] for item in lines]
    corners = {(x, y) for x in (0, cols - 1) for y in (0, rows - 1)}
    if begin[0] not in corners or sorted(sq for sq in begin if sq in corners) != sorted(corners):
        return ["openGrid walk: its list is not four paths, the first line of each starting in a corner"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid = [], [], []
    for k, (item, first) in enumerate(zip(lines, begin), 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or len(run) != len(word) or run[0] != first or not set(run) <= squares:
            out.append(f"openGrid walk: line {k}: {word or 'no answer'} does not go from its number, a square to a letter, by its `path`")
        elif [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid walk: line {k}: {word} does not read along its `path`")
        called.append(f"line {k} {word}")
        laid.append(run)
    if out:
        return out
    own, stills, steps = [], 0, 0
    for k, run in enumerate(laid):
        full = [*run] if k + 1 == len(laid) or begin[k + 1] in corners else [*run, begin[k + 1]]
        far = [abs(x - u) + abs(y - v) for (x, y), (u, v) in zip(full, full[1:])]
        if max(far, default=0) > 1:
            out.append(f"openGrid walk: {called[k]} is no walk from its number on to the next line's")
        stills, steps = stills + far.count(0), steps + len(far)
        # nothing says where the last line of a path ends
        own.append(log2(max(walk_ways(run[0], len(far) - far.count(0), squares if len(full) == len(run) else full[-1:], squares), 1)))
    if out:
        return out
    if stills != 2:
        out.append(f"openGrid walk: it stands still {stills} times, and the preamble says twice")
    visits = Counter(sq for run in laid for sq in run)
    finishes = [run[-1] for k, run in enumerate(laid) if k + 1 == len(laid) or begin[k + 1] in corners]
    if visits[middle] != 1 or middle not in finishes or letters[middle] != "X":
        out.append("openGrid walk: no one path, and one alone, ends on the X of the central square")
    if odd := sorted(sq for sq in squares - {middle} if visits[sq] != 2):
        out.append(f"openGrid walk: the page covers each square exactly twice, and the lines do not cover these so: {odd[:5]}")
    if out:
        return out
    # of a square the line itself covers twice, the second visit alone had to agree
    out = [f"openGrid walk: {name} agrees at {len(set(run))} of its squares, too few to check where it was laid"
           for name, run, bits in zip(called, laid, own) if AGREE * len(set(run)) <= bits]
    total, agreed = sum(own) + log2(comb(steps, 2)), visits.total() - len(visits)
    if AGREE * agreed < total + SURE:
        out.append(f"openGrid walk: {agreed} second visits agree, worth {AGREE * agreed:.0f} bits, too few to prove walks of {total:.0f} bits of choice")
    return out


#: What a `kings` page (Listener 3279) has to say, each with the words that say it.
KING_WORDS = {
    "the clues name the two ends of each path": re.compile(
        r"\bentered along a path through the grid, the ends of which are\b[^;.]*\bindicated in the clue labels\b", re.I),
    "each move of a path is to a square that touches, aslant too": re.compile(
        r"\beach move along the path is to an adjacent (?:cell|square), horizontally, vertically or diagonally\b", re.I)}

#: And that the two ends of each path are two knight's moves apart.
TWO_LEAPS = re.compile(r"\bthe ends of which are two knight's moves (?:a)?part\b", re.I)

#: The moves of a king, and of a knight.
KING_STEPS = tuple(move for move in product((-1, 0, 1), repeat=2) if any(move))
KNIGHT_STEPS = tuple(move for move in product((-2, -1, 1, 2), repeat=2) if abs(move[0]) != abs(move[1]))


def barred_run(puzzle, at, to):
    """The squares from `at` on `to` across or down as far as the next printed bar or the edge; None where no bar or edge is behind `at`, so
    that no light starts there."""
    bars, bar, (dx, dy) = puzzle.get("bars"), *(("r+", (1, 0)) if to == "across" else ("b+", (0, 1)))
    size, (x, y) = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), at
    if inside((x - dx, y - dy), size) and not (bars and bars[y - dy][x - dx] in bar):
        return None
    run = [at]
    while inside((x + dx, y + dy), size) and not (bars and bars[y][x] in bar):
        x, y = x + dx, y + dy
        run.append((x, y))
    return run


def king_ways(size, first, last, n):
    """How many walks of `n` squares a king has from `first` to `last` on a board of `size`, no fewer than the paths a line may take."""
    at = Counter([first])
    for _ in range(n - 1):
        on = Counter()
        for (x, y), many in at.items():
            for dx, dy in KING_STEPS:
                if inside((x + dx, y + dy), size):
                    on[x + dx, y + dy] += many
        at = on
    return at[last]


def king_faults(puzzle):
    """What is wrong with a `kings` page (Listener 3279), solved or not: its preamble says KING_WORDS, and its clues name squares by the page's
    `edgeLabels`. One under Across or Down names the first square of a run between the printed bars, which is its light. Any other names the two ends
    of a path, TWO_LEAPS apart where the preamble says so, and far enough in the letters it counts. Once solved, each line's `path` is that run, or goes
    from the one end to the other by a king's moves, no square twice; every letter is on some line; and the lights prove themselves by their
    crossings (unproved), each path for as many bits as there are ways between its ends."""
    preamble = preamble_grants.stated(puzzle).replace("\u2019", "'")
    if lost := [said for said, words in KING_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid kings: the preamble does not say that {lost[0]}"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid kings: takes no `{odd[0]}`"]
    if any(map(any, puzzle["squareLabels"])):
        return ["openGrid kings: the squares of its clues are named by the edges of the grid, and none prints a name"]
    size, out, lit = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), [], []
    for item, to in headings(puzzle):
        name, first, last = item.get("label"), square_of(item, "starts"), square_of(item, "ends")
        if not first or bool(last) == bool(to):
            out.append(f"openGrid kings: {name}: a clue under Across or Down names one square, and any other the two ends of its path")
            continue
        run, count = barred_run(puzzle, first, to) if to else None, str(item["clue"].get("enumeration") or "")
        if to and (not run or len(run) < 2):
            out.append(f"openGrid kings: {name} {to}: no light runs {to} from that square, by the printed bars")
        elif to and count.isdigit() and int(count) != len(run):
            out.append(f"openGrid kings: {name} {to}: its clue counts {count} letters, and its light has {len(run)} squares")
        elif last and TWO_LEAPS.search(preamble) and not any(
                (first[0] + a + c, first[1] + b + d) == last for (a, b), (c, d) in product(KNIGHT_STEPS, repeat=2)):
            out.append(f"openGrid kings: {name}: its two squares are not two knight's moves apart")
        elif last and count.isdigit() and not king_ways(size, first, last, int(count)):
            out.append(f"openGrid kings: {name}: no path of {count} squares joins its two ends")
        lit.append((item, to, first, last, run))
    if not any(last for _, _, _, last, _ in lit):
        out.append("openGrid kings: no clue names the two ends of a path")
    if out or not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item, *_ in lit):
        return out
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    called, laid, own = [], [], []
    for item, to, first, last, run in lit:
        word, name = item.get("solution") or "", f"{item.get('label')}{' ' + to if to else ''}"
        path = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or [letters.get(sq) for sq in path] != list(word):
            out.append(f"openGrid kings: {name}: {word or 'no answer'} does not read along its `path`")
        elif to and path != run:
            out.append(f"openGrid kings: {name}: the `path` of {word} is not the light from its square, {len(run)} squares long")
        elif last and (path[0] != first or path[-1] != last):
            out.append(f"openGrid kings: {name}: the `path` of {word} does not go from the one square its clue names to the other")
        elif last and (len(set(path)) != len(path) or any((c - a, d - b) not in KING_STEPS for (a, b), (c, d) in zip(path, path[1:]))):
            out.append(f"openGrid kings: {name}: the `path` of {word} uses a square twice, or steps to one that does not touch")
        else:
            called.append(f"{name} {word}")
            laid.append(path)
            own.append(log2(king_ways(size, first, last, len(path))) if last else 0.0)
    if not out and (bare := sorted({sq for sq, part in letters.items() if part} - {sq for path in laid for sq in path})):
        out.append(f"openGrid kings: letters in squares that no line runs through: {bare[:5]}")
    return out or unproved(called, laid, sum(own), own)


#: The words of a `cube` page whose lettered clues have answers of eight letters (Listener 2316), each of which gives its face its heart, the four
#: in the middle, or the four about it.
CUBE_HEARTS = re.compile(r"\bfaces of the spread-eagled cube are completed by the letters heartlessly or heartily provided by the eight-letter "
                         r"solutions to the appropriate lettered clues\b", re.I)

#: What a `cube` page (Listeners 2165 and 2316) has to say, each with the words that say it.
CUBE_WORDS = {
    "the numbered clues' lights are the diagonal ones": re.compile(r"\bnumbered clues relate to (?:the )?diagonal lights\b", re.I),
    "a lettered clue's letters complete each face of the spread cube": re.compile(
        r"\bcomplete each face of the spread-eagled cube\b.*?\bmust use the letters of the\b.*?\brelevant lettered clue\b|" + CUBE_HEARTS.pattern,
        re.I | re.S),
    "neighbouring faces have the same letters along their borders": re.compile(r"\badjacent border letters of neighbouring faces are the same\b", re.I)}

#: The one light of a `cube` page that no list of words need hold: "All lights, except the poet's name, are in Chambers's".
CUBE_NAME = re.compile(r"\ball lights, except the poet's name, are in chambers", re.I)


def cube_laid(faces):
    """{face: (right, down, out)}, which way each of the six squares `faces`, (column, row), of a net points once it folds to a cube. None where it
    folds to none."""
    def back(v):
        return tuple(-c for c in v)
    first = min(faces)
    laid, todo = {first: ((1, 0, 0), (0, 1, 0), (0, 0, 1))}, [first]
    while todo:
        x, y = todo.pop()
        right, down, out = laid[x, y]
        for at, turned_to in (((x + 1, y), (back(out), down, right)), ((x - 1, y), (out, down, back(right))),
                              ((x, y + 1), (right, back(out), down)), ((x, y - 1), (right, out, back(down)))):
            if at in faces and at not in laid:
                laid[at] = turned_to
                todo.append(at)
    return laid if len(faces) == 6 and len({out for _, _, out in laid.values()}) == 6 else None


def cube_edges(faces, side):
    """The groups of squares that lie together when the net of `faces`, (column, row) of six squares of `side`, folds to a cube: each square on a
    border with those of the other faces there. None where the net folds to no cube."""
    if not (laid := cube_laid(faces)):
        return None
    met, half = {}, side - 1
    for (x, y), (right, down, out) in laid.items():
        for i, j in product(range(side), repeat=2):
            if {i, j} & {0, half}:
                point = tuple((2 * i - half) * r + (2 * j - half) * d + half * o for r, d, o in zip(right, down, out))
                met.setdefault(point, []).append((x * side + i, y * side + j))
    return list(met.values())


def fold_run(faces, side, square, step, n):
    """The `n` squares from `square` by the step (x, y), straight or aslant, that go on over the edges of the cube that the net folds to, as they would
    with the next face laid flat beside this one. One that comes to a corner of the cube goes straight on in the net as printed, to the face that
    touches this one corner to corner there (Listener 3124's SIX, b5-c4-d3). None where the net has no face there, as no one face lies beyond."""
    laid, half = cube_laid(faces), side - 1
    # a square is the face it is on, by the way that points out, and its middle from that face's own, in halves of a square
    on = {(out, tuple((2 * i - half) * r + (2 * j - half) * d for r, d in zip(right, down))): (x * side + i, y * side + j)
          for (x, y), (right, down, out) in laid.items() for i, j in product(range(side), repeat=2)}
    out, at = next(place for place, sq in on.items() if sq == square)
    right, down, _ = laid[square[0] // side, square[1] // side]
    by, run = tuple(step[0] * r + step[1] * d for r, d in zip(right, down)), [square]
    while len(run) < n:
        at = tuple(a + 2 * b for a, b in zip(at, by))
        over = [k for k in range(3) if abs(at[k]) > half]
        if len(over) > 1:
            x, y = run[-1]
            right, down, _ = laid[x // side, y // side]
            x, y = x + sum(map(mul, by, right)), y + sum(map(mul, by, down))
            if (x // side, y // side) not in laid:
                return None
            by = tuple(sum(map(mul, by, right)) * r + sum(map(mul, by, down)) * d for r, d in zip(*laid[x // side, y // side][:2]))
            out, at = next(place for place, sq in on.items() if sq == (x, y))
            run.append((x, y))
            continue
        if over:
            beyond = tuple((1 if at[k] > 0 else -1) if k == over[0] else 0 for k in range(3))
            at = tuple(0 if k == over[0] else at[k] + half * out[k] for k in range(3))
            by = tuple(b - e - o for b, e, o in zip(by, beyond, out))
            out = beyond
        run.append(on[out, at])
    return run


#: What a `folds` page (Listener 3124) has to say, each with the words that say it.
FOLD_WORDS = {
    "its diagram is a cube": re.compile(r"\bdiagram represents a (?:\w+ ){0,3}cube\b", re.I),
    "its lights begin in the squares that the clues name, and the solver finds which way they run": re.compile(
        r"\blights begin in the squares indicated, their direction of entry must be decided by cross[- ]checking\b", re.I),
    "the two figures after a clue are no count of letters": re.compile(
        r"\bnumber of different colours the light passes through and the sum of their values is given for each clue\b", re.I)}

#: How many lights a `folds` page has of each length: "Lights are 1, 2, 3 or 4 letters in length in the ratio (1:11:23:6)".
FOLD_LENGTHS = re.compile(r"\blights are ((?:\d+, )*\d+ or \d+) letters in length in the ratio \((\d+(?::\d+)+)\)", re.I)

#: The clues of a `folds` page that are of no light: "The six colours are clued in the order in which the faces must be read".
FOLD_COLOURS = re.compile(r"\bthe six colours are clued\b", re.I)

#: The lists of a `folds` page, and the steps that a light of each sets out by.
FOLD_STEPS = {"horizontal": ((1, 0), (-1, 0)), "vertical": ((0, 1), (0, -1)), "diagonal": ((1, 1), (1, -1), (-1, 1), (-1, -1))}

#: The two figures that a `folds` page prints after a clue: how many colours its light passes through, and what they add to.
FOLD_FIGURES = re.compile(r"\((\d+), ?(\d+)\)$")


def fold_faults(puzzle):
    """What is wrong with a `folds` page (Listener 3124), solved or not: its preamble says FOLD_WORDS, its squares are the net of a cube, each face full, and its
    lists Horizontal, Vertical and Diagonal name by the page's `edgeLabels` the square where each light starts. Each clue ends in the count of its
    light's colours and their sum, which is no enumeration, and there are as many as FOLD_LENGTHS adds to; the six clues of FOLD_COLOURS come last, in
    a list of their own, with no square and no such figures. Once solved, each light's `path` is a run from its square by a step of its list, which goes on over
    the cube's edges (fold_run), no shorter than its count of colours; there are as many of each length as the preamble says; and the lights prove themselves by
    their crossings (unproved). A light of one square is left out of that proof: its place is the square that its clue names, so it took no choice."""
    preamble = preamble_grants.stated(puzzle).replace("\u2019", "'")
    if lost := [said for said, words in FOLD_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid folds: the preamble does not say that {lost[0]}"]
    told = FOLD_LENGTHS.search(preamble)
    wanted = dict(zip(map(int, re.findall(r"\d+", told[1])), map(int, told[2].split(":")))) if told else {}
    if not told or len(wanted) != len(told[2].split(":")):
        return ["openGrid folds: the preamble does not say how many lights there are of each length"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid folds: takes no `{odd[0]}`"]
    if any(map(any, puzzle["squareLabels"])):
        return ["openGrid folds: the squares where its lights start are named by the edges of the grid, and none prints a name"]
    squares = {sq for e in puzzle["entries"] for sq in cells(e)}
    side = gcd(puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"])
    faces = {(x // side, y // side) for x, y in squares}
    if not cube_laid(faces) or len(squares) != 6 * side * side:
        return ["openGrid folds: its squares are no net of six full faces that folds to a cube"]
    lines, under, lit, others = [item for _, item in off_grid(puzzle)], None, [], []
    for k, item in enumerate(lines, 1):
        under, text = (item.get("heading") or under or "").rstrip(":"), item["clue"].get("text") or ""
        steps, figures = FOLD_STEPS.get(under.casefold()), FOLD_FIGURES.search(text)
        if "enumeration" in item["clue"]:
            return [f"openGrid folds: line {k}: the figures after its clue count colours, and are part of its words"]
        if steps and (not square_of(item, "starts") or square_of(item, "ends") or not figures or others):
            return [f"openGrid folds: line {k}: a clue under {under} names one square, where its light starts, and ends in two figures"]
        if not steps and (figures or "label" in item or "path" in item):
            return [f"openGrid folds: line {k}: a light stands under none of the lists Horizontal, Vertical and Diagonal"]
        (lit if steps else others).append((k, item, steps, figures))
    if len(lit) != sum(wanted.values()):
        return [f"openGrid folds: {len(lit)} clues of lights, and the preamble counts {sum(wanted.values())}"]
    if len(others) != (6 if FOLD_COLOURS.search(preamble) else 0):
        return [f"openGrid folds: {len(others)} clues of no light, and the preamble says six colours are clued, or none"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid, own, lengths = [], [], [], [], Counter()
    for k, item, steps, figures in lit:
        word, run = item.get("solution") or "", [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid folds: line {k}: {word or 'no answer'} does not read along its `path`")
            continue
        ways = {tuple(way) for step in steps if (way := fold_run(faces, side, square_of(item, "starts"), step, len(word)))}
        if tuple(run) not in ways:
            out.append(f"openGrid folds: line {k}: {word} is no run from its square by a step of its list")
        elif len(word) < int(figures[1]):
            out.append(f"openGrid folds: line {k}: {word} has fewer squares than colours")
        else:
            lengths[len(run)] += 1
            if run != [square_of(item, "starts")]:
                called.append(f"line {k} {word}")
                laid.append(run)
                own.append(log2(len(ways)))
    if out:
        return out
    if lengths != Counter(wanted):
        return [f"openGrid folds: its lights are of the lengths {dict(sorted(lengths.items()))}, and the preamble says {wanted}"]
    return unproved(called, laid, sum(own), own)


def cube_faults(puzzle):
    """What is wrong with a `cube` page (Listener 2165), solved or not: its preamble says CUBE_WORDS, its squares are on the six faces of a cube's
    net, its numbers are `marked`, and its list gives each face its numbered lines and then one lettered one. Once solved, each numbered line's
    `path` is the one diagonal across its face from its number, or to it where the list adds R (reversed); the lettered line's is the squares of
    the face that no diagonal crosses, in the order of its letters; and squares that the folded cube brings together hold one letter. The
    diagonals prove themselves by their crossings (unproved). Nothing crosses a lettered line but the page's unclued lights across and down, so its
    letters have to make more listed words of those than any other order of them would. Another order may make as many in one face alone, where a light
    is the name that the preamble excepts (CUBE_NAME). Where the preamble says CUBE_HEARTS, the word that a lettered line comes from (`alteration.from`)
    has eight letters, and the line is its heart or the rest of it."""
    preamble = preamble_grants.stated(puzzle).replace("\u2019", "'")
    if lost := [said for said, words in CUBE_WORDS.items() if not words.search(preamble)]:
        return [f"openGrid cube: the preamble does not say that {lost[0]}"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid cube: takes no `{odd[0]}`"]
    if any(map(any, puzzle["squareLabels"])):
        return ["openGrid cube: its numbers are `marked`, not the names of its squares"]
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    side = gcd(cols, rows)
    squares = {sq for e in puzzle["entries"] for sq in cells(e)}
    faces = {(x // side, y // side) for x, y in squares}
    if not (edges := cube_edges(faces, side)):
        return ["openGrid cube: its squares are no net of six faces that folds to a cube"]
    if any(len({sq in squares for sq in group}) > 1 for group in edges):
        return ["openGrid cube: the folded cube brings a square together with none"]
    marks = Counter(mark.get("text") for mark in puzzle.get("marked") or ())
    at = {mark["text"]: (mark["x"], mark["y"]) for mark in puzzle.get("marked") or () if mark.get("text")}
    lines, face_of, here = [item for _, item in off_grid(puzzle)], [], None
    for item in lines:
        label = item.get("label") or ""
        if number := re.fullmatch(r"(\d+)R?", label):
            if marks[number[1]] != 1 or at[number[1]] not in squares:
                return [f"openGrid cube: {label} is not `marked` once in a square"]
            face = tuple(c // side for c in at[number[1]])
            if here not in (None, face):
                return [f"openGrid cube: {label} is of another face than the lines before it, which no lettered clue has closed"]
            here = face
        elif not re.fullmatch(r"[A-Z]", label) or here is None:
            return [f"openGrid cube: {label or 'a line with no name'} is no number, and no letter after the numbers of a face"]
        face_of.append(here)
        here = here if number else None
    lettered = [face for item, face in zip(lines, face_of) if item["label"].isalpha()]
    if here or len(lettered) != 6 or set(lettered) != faces or len(lines) - 6 != len(marks):
        return ["openGrid cube: its list does not give each face its numbers and then one letter"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    letters = {sq: part for e in puzzle["entries"] for sq, part in zip(cells(e), parts(e))}
    out, called, laid, own, jumbled = [], [], [], [], []
    for k, (item, face) in enumerate(zip(lines, face_of), 1):
        word, label = item.get("solution") or "", item["label"]
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        if not word or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid cube: line {k}: {word or 'no answer'} does not read along its `path`")
        elif label.isalpha():
            jumbled.append((k, word, run, face))
            whole = re.sub(r"[^A-Z]", "", ((item.get("alteration") or {}).get("from") or "").upper())
            if CUBE_HEARTS.search(preamble) and (len(whole) != 8 or word not in (whole[2:6], whole[:2] + whole[6:])):
                out.append(f"openGrid cube: line {k}: {word} is neither the heart of an eight-letter answer nor the rest of one")
        else:
            x, y = at[label.rstrip("R")]
            ways = [[(x + i * dx, y + i * dy) for i in range(len(word))] for dx, dy in product((1, -1), repeat=2)]
            ways = [one for one in ways if all(sq in squares and (sq[0] // side, sq[1] // side) == face for sq in one)]
            if (run[::-1] if label.endswith("R") else run) not in ways:
                out.append(f"openGrid cube: line {k}: {word} is no diagonal across its face {'to' if label.endswith('R') else 'from'} its number")
            else:
                called.append(f"line {k} {word}")
                laid.append(run)
                own.append(log2(len(ways)))
    if out:
        return out
    if odd := [group for group in edges if len({letters.get(sq) for sq in group}) > 1]:
        out.append(f"openGrid cube: squares that the folded cube brings together have different letters: {odd[:3]}")
    crossed, listed, spare = {sq for run in laid for sq in run}, full_squares._words(), bool(CUBE_NAME.search(preamble))
    for k, word, run, face in jumbled:
        mine = {sq for sq in squares if (sq[0] // side, sq[1] // side) == face}
        if sorted(run) != sorted(mine - crossed):
            out.append(f"openGrid cube: line {k}: {word} does not complete its face, a letter to each square that no diagonal crosses")
            continue
        left, top = face[0] * side, face[1] * side
        lights = [[(left + i, top + j) for i in range(side)] for j in range(side)] + [[(left + j, top + i) for i in range(side)] for j in range(side)]
        lights = [light for light in lights if set(light) <= mine]
        made = {order: sum("".join(held[sq] for sq in light) in listed for light in lights)
                for order in set(permutations(word)) for held in [{**letters, **dict(zip(run, order))}]}
        mine_made, best = made.pop(tuple(word)), max(made.values(), default=0)
        if spare and best == mine_made == len(lights) - 1:
            spare = False
        elif made and best >= mine_made:
            out.append(f"openGrid cube: line {k}: another order of {word} makes as many words of its face's lights across and down")
    return out or unproved(called, laid, sum(own), own)


def pieces_taken(letters, run, answer):
    """How `answer` reads along just the squares `run`, each time as [(square, from, to)], the letters it takes of each: the one
    of a square of one letter, and one or more in a row of a square of several."""
    if not run or len(answer) < len(run):
        return [[]] if not run and not answer else []
    held = letters.get(run[0], "")
    return [[(run[0], a, b), *more] for a in range(len(held)) for b in range(a + 1, len(held) + 1) if answer.startswith(held[a:b])
            for more in pieces_taken(letters, run[1:], answer[b - a:])]


def cuts(known, run, answer):
    """How many ways there are to cut `answer` over the squares `run`, one or more letters in each, where only the `known` are told."""
    if not run or not answer:
        return int(not run and not answer)
    pieces = {answer[:k] for k in range(1, len(answer) + 1)}
    if run[0] in known:
        pieces = {piece for piece in pieces if piece in known[run[0]]}
    return sum(cuts(known, run[1:], answer[len(piece):]) for piece in pieces)


def part_faults(puzzle, letters):
    """What is wrong with the solved lines of a `cardinal` or `sixways` page whose lines take parts of its full squares (takes_parts): its
    preamble counts squares and says those words; each line reads from its number over just as many squares as its clue
    counts; and every letter of a full square is one some line takes. Two lines run
    through each full square; or one does, whose count and crossings leave no other way to cut it (cuts). Where the clues count
    letters (Listener 3638) a line reads over any number of squares, and the full squares are proved by the list they hold (member_faults);
    the lines through one of a list SHARED_OUT make its name between them, and those of clumps() by clump_faults. A line that crosses an
    `offset` goes on in another row."""
    size, start = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), starts(puzzle)
    if why := part_page_faults(puzzle) + offset_page_faults(puzzle):
        return why
    squares = counts_squares(puzzle)
    if not squares and not clumps(puzzle) and (why := member_faults(puzzle, letters)):
        return why
    way_on = way_of(puzzle)
    steps = ring_lights.SIX if way_on == "sixways" else [by for by in STEPS if not by[0] * by[1]]
    out, taken, laid, alone, shares, read = [], {}, [], [], {}, []
    for item, _ in headings(puzzle):
        if unlaid(item) or not (answer := item.get("solution")):
            continue
        beside = WORDS_BESIDE.search(item["clue"].get("text") or "")
        count = str(item["clue"].get("enumeration") or (beside[1] if beside else ""))
        if squares and not count.isdigit():
            out.append(f"openGrid: {item['label']} {answer}: no count of its squares")
            continue
        found = [way for by, straight in zip(steps, rays(way_on, start[item["label"]][0], size, stops(puzzle) or way_on == "sixways"))
                 for ray in [offset_ray(straight, by, size, offset_of(puzzle))]
                 for n in ([int(count)] if squares else range(1, len(answer) + 1)) if len(ray) >= n
                 for way in pieces_taken(letters, ray[:n], answer)]
        if not found:
            out.append(f"openGrid: {item['label']}: {answer} does not read from its number" + (f" over {count} squares" if squares else " in the grid"))
        else:       # a line that reads two ways shows only the squares of both
            read.append((item, found))
            sure = set.intersection(*({sq for sq, _, _ in way} for way in found))
            laid.append(sure)
            alone += [([sq for sq, _, _ in way], answer) for way in found[:1]]
            for sq, k in {(sq, k) for way in found for sq, a, b in way if sq in sure for k in range(a, b)}:
                taken.setdefault(sq, set()).add(k)
            for sq in sure:
                shares.setdefault(sq, []).append({(a, b) for way in found for at, a, b in way if at == sq})
    if out:
        return out
    through = Counter(sq for run in laid for sq in run)
    for (x, y), part in sorted(letters.items()):
        if len(part) > 1 and len(taken.get((x, y), ())) < len(part):
            out.append(f"openGrid: the square {x},{y} holds {part}, not every letter of which a line takes")
        elif squares and len(part) > 1 and through[x, y] < 2 and any(
                cuts({sq: part for sq, part in letters.items() if through[sq] > 1}, run, answer) != 1 for run, answer in alone if (x, y) in run):
            out.append(f"openGrid: the square {x},{y} holds {part} by one line, which may be cut another way over its squares")
        elif len(part) > 1 and listed_squares(puzzle) in SHARED_OUT and not any(
                sorted(k for a, b in one for k in range(a, b)) == list(range(len(part))) for one in product(*shares[x, y]) if len(one) > 1):
            out.append(f"openGrid: the square {x},{y} holds {part}, which the lines through it do not make between them, each letter by one of them")
    return out or (clump_faults(puzzle, letters, read) if clumps(puzzle) else [])


#: The count of the unclued entries an `uncluedChoices` page's doubles lie in: "three unclued grid entries".
CHOICE_COUNT = re.compile(rf"\b{unclued_counts.COUNT}\s+un-?clued\s+(?:grid\s+)?{unclued_counts.LIGHTS}\b", re.I)


def aslant_of(puzzle):
    """How many lines of the page its `openGrid` says run aslant (`aslant`), 0 for none."""
    said = puzzle.get("openGrid")
    return said.get("aslant", 0) if isinstance(said, dict) else 0


def aslant_lines(puzzle):
    """The lines that state the diagonal they run along, on a page that has `aslant`."""
    if not aslant_of(puzzle) or way_of(puzzle) != "heading":
        return []
    return [item for item, at in headings(puzzle) if not unlaid(item) and "path" in item and not free(puzzle, item, at)]


def aslant_run(puzzle, item, letters):
    """(the squares of the aslant line `item`, None), or (None, why its `path` does not stand): it starts at the line's number,
    goes on square by square along one diagonal, and its squares hold the answer's letters in turn."""
    run = [tuple(map(int, square.split(","))) for square in item["path"].split()]
    if starts(puzzle).get(item.get("label")) != run[:1]:
        return None, "does not start at its number"
    steps = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(run, run[1:])}
    if len(steps) != 1 or not all(abs(d) == 1 for d in next(iter(steps))):
        return None, "does not run along one diagonal, square by square"
    if "".join(letters.get(sq) or " " for sq in run) != item["solution"]:
        return None, "does not read along its path"
    return run, None


#: What a `pairs` page and a `moved` one say, each with its count (Listener 4317).
PAIRS_SAID = re.compile(rf"\b{unclued_counts.COUNT}\s+pairs\s+of\s+answers\s+must\s+have\s+certain\s+letters\s+removed\s+to\s+form\s+the\s+word"
                        r"\s+for\s+entry\b", re.I)
MOVED_SAID = re.compile(rf"\b{unclued_counts.COUNT}\s+down\s+answers\s+must\s+be\s+relocated\b", re.I)


def said_many(puzzle, name, words):
    """The count that the preamble gives by `words` on a page with the option `name`, 0 where it has neither."""
    found = words.search(preamble_grants.stated(puzzle)) if option(puzzle, name) else None
    return unclued_counts.number(found[1]) if found else 0


def paired(puzzle):
    """[(number, "across" or "down", [its lines])] of a `pairs` page: each number that heads more than one line of a list."""
    found = {}
    for item, at in headings(puzzle) if option(puzzle, "pairs") else ():
        if at and not unlaid(item) and not free(puzzle, item, at):
            found.setdefault((item.get("label"), at), []).append(item)
    return [(name, at, lines) for (name, at), lines in found.items() if len(lines) > 1]


def moved_lines(puzzle):
    """The lines of the Down list of a `moved` page that state the squares they were moved to; of a pair, the one that states its word."""
    later = [item for _, _, lines in paired(puzzle) for item in lines[1:]]
    return [item for item, at in headings(puzzle) if option(puzzle, "moved") and at == "down" and "path" in item
            and not unlaid(item) and not free(puzzle, item, at) and not any(item is one for one in later)]


def not_by_count(puzzle):
    """The numbered lines whose count is not of squares from their number: both of a pair, whose one word is shorter than either answer
    may be, and all the Down list of a `moved` page, any of which may be somewhere else."""
    return [item for *_, lines in paired(puzzle) for item in lines] + [
        item for item, at in headings(puzzle) if option(puzzle, "moved") and at == "down" and not unlaid(item) and not free(puzzle, item, at)]


def pairs_page_faults(puzzle):
    """What is wrong with the `pairs` and the `moved` of a page, solved or not: the preamble says each with its count; as many numbers head
    two lines of one list as it counts pairs; and a word that two answers make (`entered`) is the first's of a pair."""
    out, pairs = [], paired(puzzle)
    for name, words in (("pairs", PAIRS_SAID), ("moved", MOVED_SAID)):
        if option(puzzle, name) and not said_many(puzzle, name, words):
            out.append(f"openGrid: `{name}` is of a page whose preamble says so, with a count")
    if not out and option(puzzle, "pairs") and (len(pairs) != (many := said_many(puzzle, "pairs", PAIRS_SAID)) or any(len(lines) != 2 for *_, lines in pairs)):
        out.append(f"openGrid: the preamble counts {many} pairs of answers, and the numbers that head two lines or more of one list are "
                   + (", ".join(f"{name} {at} ({len(lines)})" for name, at, lines in pairs) or "none"))
    if odd := [item.get("label") for item in moved_lines(puzzle) if not item.get("solution")]:
        out.append(f"openGrid: a line with no answer has a `path`: {odd[:5]}")
    if odd := [item.get("label") for _, item in off_grid(puzzle) if "entered" in item and not any(item is lines[0] for *_, lines in pairs)]:
        out.append(f"openGrid: `entered` is the word of a pair of answers, on the first line of the two: {odd[:5]}")
    return out


def pair_faults(puzzle):
    """What is wrong with the words the solved pairs of a `pairs` page enter: each is its two answers end to end, in the order of their
    clues, without some letters, and a letter that goes there goes every time. "Certain letters" are the same ones for every pair: none
    that one pair loses is left in another's word."""
    out, lost, kept = [], {}, {}
    for name, at, lines in paired(puzzle):
        answers, word = [item.get("solution") for item in lines], lines[0].get("entered")
        if not word and not all(answers):
            continue
        said = f"openGrid: {name} {at}"
        if not word or not all(answers):
            out.append(f"{said}: a solved pair has its two answers and the word they make (`entered`)")
            continue
        both = "".join(answers)
        if word == both or word != "".join(ch for ch in both if ch in word):
            out.append(f"{said}: {word} is not {' and '.join(answers)}, end to end, less every one of some letters")
        lost.update(dict.fromkeys(set(both) - set(word), word))
        kept.update(dict.fromkeys(word, word))
    if not out and (odd := sorted(set(lost) & set(kept))):
        out.append(f"openGrid: {odd[0]} goes from the pair that makes {lost[odd[0]]} and stays in {kept[odd[0]]}")
    return out


def moved_run(puzzle, item, letters):
    """(the squares of the line `item` of a `moved` page, None), or (None, why its `path` does not stand): straight down, square by square,
    from a square that is not its number's, through no printed bar, and its squares hold its word's letters in turn."""
    run, word = [tuple(map(int, square.split(","))) for square in item["path"].split()], item.get("entered") or item["solution"]
    if run[:1] == starts(puzzle).get(item.get("label")):
        return None, "starts at its number, so it was not moved"
    if any((x, y + 1) != to for (x, y), to in zip(run, run[1:])):
        return None, "does not run down a column, square by square"
    if (bars := puzzle.get("bars")) and any(bars[y][x] in "b+" for x, y in run[:-1]):
        return None, "runs through a printed bar"
    if len(run) != len(word) or any(letters.get(sq) != ch for sq, ch in zip(run, word)):
        return None, "does not read along its path"
    return run, None


def choice_said(puzzle):
    """How many unclued entries the preamble counts on an `uncluedChoices` page, which says what one choice of letter gives
    and what the other does; 0: none."""
    said = preamble_grants.stated(puzzle)
    found = {unclued_counts.number(m[1]) for m in CHOICE_COUNT.finditer(said)}
    return found.pop() if option(puzzle, "uncluedChoices") and len(found) == 1 and CHOICE_SAID.search(said) else 0


def choice_faults(puzzle, letters):
    """(what is wrong with the `uncluedPaths` of an `uncluedChoices` page, the squares they show): as many runs of a row or
    column as the preamble counts, each read two ways, the two taking the letters of each square between them."""
    given, many, runs = puzzle.get("uncluedPaths") or [], choice_said(puzzle), {}
    if not many:
        return ["openGrid: `uncluedChoices` is of a page whose preamble counts its unclued entries and says what each choice of letter gives"], set()
    for one in given:
        runs.setdefault(one["path"], []).append(one["solution"])
    if len(runs) != many or any(len(words) != 2 for words in runs.values()):
        return [f"openGrid: `uncluedPaths` are two readings of each of {many} paths"], set()
    out, seen = [], set()
    for path, (one, other) in runs.items():
        run = [tuple(map(int, square.split(","))) for square in path.split()]
        steps = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(run, run[1:])}
        if steps not in ({(1, 0)}, {(0, 1)}):
            out.append(f"openGrid: {one}: its path is no run of a row or a column")
        elif len(one) != len(run) or len(other) != len(run) or any(
                len(part := letters.get(sq) or "") not in (1, 2) or sorted(a + b) != sorted(part if len(part) == 2 else part * 2)
                for sq, a, b in zip(run, one, other)):
            out.append(f"openGrid: {one} and {other} do not share out the letters of their squares")
        seen.update(run)
    return out, seen


def laid_faults(puzzle, letters):
    """What is wrong with the solved lines of a LINED page over the grid's `letters` {square: what it holds}. Each reads from
    its number, square by square; on a `heading` page two that run one way share no square, as each stops where the next
    begins; and a square of several letters is on some line, which is what shows it. A `free` line states its `path`, which
    is held to its crossings (unproved), those of a page whose paper printed the solution but for the paths excepted."""
    if takes_parts(puzzle):
        return part_faults(puzzle, letters)
    size, start = (puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]), starts(puzzle)
    out, by_name, loose, laid, sure = [], {}, [], [], []
    aslant, moved = aslant_lines(puzzle), moved_lines(puzzle)
    if why := pair_faults(puzzle):
        return why
    later = [item for _, _, lines in paired(puzzle) for item in lines[1:]]     # what a pair enters is its first line's `entered`
    if (many := said_many(puzzle, "moved", MOVED_SAID)) and (len(moved) > many or len(moved) < many and all(
            item.get("solution") for _, item in off_grid(puzzle) if not unlaid(item))):
        return [f"openGrid: the preamble counts {many} down answers that are moved, and {len(moved)} state the `path` they were moved to"]
    for item, at in headings(puzzle):
        if unlaid(item) or not item.get("solution") or any(item is one for one in (*aslant, *moved, *later)):
            continue
        if free(puzzle, item, at):
            loose.append(item)
        else:
            by_name.setdefault(item["label"], []).append((item.get("entered") or item["solution"], at if way_of(puzzle) == "heading" else None))
    where, why = in_order(puzzle, letters) if option(puzzle, "unprinted") else ({}, None)
    if why:
        return [why]
    for name, lines in by_name.items():
        square = where[number_of(name)] if where else start[name][0]
        ways = placings(letters, square, lines, puzzle)
        if not ways:
            lost = [answer for answer, to in lines if not placings(letters, square, [(answer, to)], puzzle)]
            out += [f"openGrid: {name}: {answer} does not read from its number in the grid" for answer in lost] or [
                f"openGrid: {name}: {' and '.join(answer for answer, _ in lines)} run the same way from one number"]
            continue
        laid += [run for _, run in ways[0]]
        if len(ways) == 1 and not where:
            sure += [(name, k, run) for k, run in ways[0]]
    for item in moved:
        if item.get("solution"):
            run, why = moved_run(puzzle, item, letters)
            if why:
                out.append(f"openGrid: {item['label']} {item.get('entered') or item['solution']}: {why}")
            else:
                laid.append(run)
                sure.append((item["label"], 1, run))
    if out:
        return out
    if way_of(puzzle) == "heading" and not option(puzzle, "overlaps"):
        taken = {}
        for name, k, run in sure:
            if met := next((taken[k, sq] for sq in run if (k, sq) in taken), None):
                out.append(f"openGrid: {met} and {name} run {('across', 'down')[k]} over one square")
            taken.update({(k, sq): name for sq in run})
    seen = {sq for run in laid for sq in run}
    for item in aslant:
        if item.get("solution"):
            run, why = aslant_run(puzzle, item, letters)
            out += [f"openGrid: {item['label']} {item['solution']}: {why}"] if why else []
            seen.update(run or ())
    if option(puzzle, "uncluedChoices"):
        why, shown = choice_faults(puzzle, letters)
        out, seen = out + why, seen | shown
    if bare := sorted(sq for sq, part in letters.items() if len(part) > 1 and sq not in seen):
        out.append(f"openGrid: squares of several letters that no line runs through to show it: {bare[:5]}")
    if out or not any("path" in item for item in loose):
        return out
    names, told = [], []
    for item in loose:
        run, word, why = stated_path(puzzle, item, None)
        if not why and any(letters.get(sq) != ch for sq, ch in zip(run, word)):
            why = "does not read along its path"
        names.append(f"{item.get('label') or 'a line'} {item['solution']}")
        told.append((run, word, next(iter(run), None)))
        if why:
            out.append(f"openGrid: {names[-1]}: {why}")
    if out:
        return out
    # lists the page enters by methods of their own (SETS_APART) are priced one by one
    lists = [[id(item) for item in items] for _, items in loose_lists(puzzle)] if SETS_APART.search(preamble_grants.stated(puzzle)) else [
        [id(item) for item in loose]]
    priced = [path_choices([line for item, line in zip(loose, told) if id(item) in ids], size) for ids in lists]
    total, own = sum(bits for bits, _ in priced), [bits for _, each in priced for bits in each]
    # which mark each starts at: a choice of them all together, but of one line alone, told where every other starts, none is left
    marks = {id(item) for item in starred(puzzle)[0]}
    where = [0 if id(item) in marks else log2(len(letters)) for item in loose]      # any other line, at any square
    total += log2(factorial(len(marks))) + log2(len(letters)) * (len(loose) - len(marks))
    return unproved(names, [run for run, _, _ in told], total, [bits + more for bits, more in zip(own, where)], laid)


def stride(puzzle, item, to):
    """The squares of the line `item` of a `strides` page: from its number's square, on along its row (`to` "across") or its
    column by as many squares as its number, each row and column a loop."""
    (x, y), n = starts(puzzle)[item["label"]][0], number_of(item["label"])
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return [((x + k * n) % cols, y) if to == "across" else (x, (y + k * n) % rows) for k in range(len(item["solution"]))]


def stride_faults(puzzle, letters):
    """The solved lines of a `strides` page (Listener 3800) that do not read along their squares in the grid's `letters`."""
    return [f"openGrid: {item['label']} {to}: {item['solution']} does not read in strides of its number"
            for item, to in headings(puzzle) if item.get("solution") and not unlaid(item) and any(
                letters.get(sq) != ch for sq, ch in zip(stride(puzzle, item, to), item["solution"]))]


def proved_way(puzzle):
    """The way of a solved `openGrid` that says none: the one of PROVABLE by which every line reads from its number, where
    the lines cross as much as once each. Lines that are all `diagonal` are `straight` too, and the narrower way is theirs.
    None where no way fits, two others do, a letter or an answer is missing, or the lines cross too little to check one
    another."""
    lines = [item.get("solution") for _, item in off_grid(puzzle) if not unlaid(item)]
    if way_of(puzzle) or not lines or not all(lines) \
            or any(len(e.get("solution") or "") != e["length"] for e in puzzle["entries"]) \
            or sum(map(len, lines)) - sum(e["length"] for e in puzzle["entries"]) < len(lines):
        return None
    fits = [way for way in PROVABLE if not faults({**puzzle, "openGrid": {"way": way}})]
    if "diagonal" in fits:
        fits = [way for way in fits if way != "straight"]
    return fits[0] if len(fits) == 1 else None


def heading_faults(puzzle):
    """The numbers of a `heading` page that head two lines one way: one across and one down at most, or two under no heading. Those
    of a `pairs` page are counted by pairs_page_faults."""
    many = Counter((item.get("label"), at) for item, at in headings(puzzle)
                   if not unlaid(item) and not free(puzzle, item, at))
    return [f"openGrid heading: {n} lines at {name}" + (f" {at}" if at else "") for (name, at), n in many.items()
            if n > (1 if at else 2) and not (at and option(puzzle, "pairs"))]


#: What a `rows` page says (Listener 1604): which columns read an answer down, and that each clue holds its answer's letters, mixed.
ROW_COLUMNS = re.compile(r"\bif\s+the\s+(\w+)\s+were\s+arranged\s+in\s+a\s+certain\s+way\s+one\s+of\s+the\s+names\s+appeared\s+reading\s+downwards\s+in\s+a"
                         r"\s+column\s+between\s+(\d+)\s+and\s+(\d+),\s+another\s+between\s+(\d+)\s+and\s+(\d+)\s+and\s+another\s+between\s+(\d+)\s+and\s+(\d+)\b", re.I)
ROW_ANAGRAMS = re.compile(r"\balso\s+an\s+anagram\s+of\s+the\s+full\s+name\s+beginning\s+at\s+the\s+beginning\s+of\s+a\s+word\s+or\s+ending\s+at\s+the"
                          r"\s+end\s+of\s+one\b", re.I)


def mixed_in(word, text):
    """Whether the letters of `word` stand together in `text`, in any order, from the start of one of its words or up to the end of one."""
    words = [re.sub(r"[^A-Z]", "", part) for part in text.upper().split()]
    run, n, ends = "".join(words), len(word), {0}
    for part in words:
        ends.add(max(ends) + len(part))
    return any(sorted(run[at:at + n]) == sorted(word) for at in range(len(run) - n + 1) if at in ends or at + n in ends)


def row_orders(words, bands):
    """How many orders of `words`, one to a row, have a column in each of `bands` [(first, last)], counted from 1, that reads one of them down."""
    held = [sorted(column) for column in zip(*words)]
    orders = 0
    for picked in product(*([(x, word) for x in range(first - 1, last) for word in sorted(set(words)) if held[x] == sorted(word)]
                            for first, last in bands)):
        asked = Counter(zip(*(word for _, word in picked)))
        if asked == Counter(tuple(word[x] for x, _ in picked) for word in words):
            orders += prod(factorial(n) for n in asked.values())
    return orders


def row_faults(puzzle):
    """What is wrong with a `rows` page (Listener 1604), solved or not: its preamble says ROW_COLUMNS and ROW_ANAGRAMS, and it has a line for
    each whole row of a square with no black. Once solved, each line's `path` is a row of its own, left to right; its letters stand mixed in its clue
    (mixed_in); and the order of the rows is the only one with an answer down a column of each band (row_orders), which is its proof."""
    preamble = preamble_grants.stated(puzzle)
    told = ROW_COLUMNS.search(preamble)
    if not told or not ROW_ANAGRAMS.search(preamble):
        return ["openGrid rows: the preamble does not say which columns read an answer down, and that each clue holds an anagram of its answer"]
    if isinstance(puzzle["openGrid"], dict) and (odd := sorted(set(puzzle["openGrid"]) - {"way"})):
        return [f"openGrid rows: takes no `{odd[0]}`"]
    lines, cols, rows = [item for _, item in off_grid(puzzle)], puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    bands = [(int(told[k]), int(told[k + 1])) for k in (2, 4, 6)]
    if not 1 <= bands[0][0] <= bands[0][1] < bands[1][0] <= bands[1][1] < bands[2][0] <= bands[2][1] <= cols:
        return ["openGrid rows: the columns the preamble names are not in the grid, each group right of the one before"]
    if cols != rows or len(lines) != rows or [e["length"] for e in puzzle["entries"]] != [cols] * rows:
        return ["openGrid rows: the page has not one line for each row of a square with no black"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not any(item.get("solution") for item in lines):
        return []
    out, taken = [], {}
    for k, item in enumerate(lines, 1):
        word = item.get("solution") or ""
        y = next((y for y in range(rows) if item.get("path", "").split() == [f"{x},{y}" for x in range(cols)]), None)
        if y is None or y in taken:
            out.append(f"openGrid rows: line {k}: the `path` of {word or 'no answer'} is not a whole row, left to right, that no other line has")
        elif puzzle["entries"][y]["solution"] != word:
            out.append(f"openGrid rows: line {k}: {word} is not what row {y + 1} reads")
        elif not mixed_in(word, item["clue"]["text"]):
            out.append(f"openGrid rows: line {k}: the clue holds no anagram of {word} that starts or ends with a word")
        taken.setdefault(y, word)
    if out:
        return out
    words = [taken[y] for y in range(rows)]
    down = ["".join(column) for column in zip(*words)]
    if bare := [f"{first}-{last}" for first, last in bands if not set(down[first - 1:last]) & set(words)]:
        return [f"openGrid rows: no answer reads down a column of {', '.join(bare)}"]
    if (orders := row_orders(words, bands)) != 1:
        return [f"openGrid rows: {orders} orders of the answers read one down a column of each group, so the order is not proved"]
    return []


#: What a page says of a second grid it gives the clues of and does not print (`apart`, Listener 4230), {} its name.
APART_WORDS = (r"\bonly\s+Grid\s+\w+\s+is\s+shown\b", r"\b{}\s+must\s+be\s+constructed\s+from\s+its\s+clues\s+\(normal\s+and\s+in\s+the\s+usual\s+order\)")


def apart_of(puzzle):
    """The name of the grid the page's preamble has the solver construct from its clues (`apart` of `openGrid`), or None."""
    said = puzzle.get("openGrid")
    return said.get("apart") if isinstance(said, dict) else None


def apart_said(puzzle):
    """Whether the page has an `apart` grid and its preamble says all of APART_WORDS of it."""
    name = apart_of(puzzle)
    return bool(name) and all(re.search(words.format(re.escape(name)), preamble_grants.stated(puzzle), re.IGNORECASE) for words in APART_WORDS)


def apart_lines(puzzle):
    """{"across", "down": the lines of the `apart` grid}: those of the lists headed by its name and the direction."""
    lists, title = {"across": [], "down": []}, ""
    for item in puzzle.get("offGrid") or []:
        title = item.get("heading") or title
        for way, lines in lists.items():
            if title.lower() == f"{apart_of(puzzle)} {way}".lower():
                lines.append(item)
    return lists


def built_grids(across, down, most=2):
    """Up to `most` of the squares of letters, as wide as the longest answer, whose lights are the answers `across` and `down`, each list in
    the order of its lights' first squares, row by row, with every square in a light and no black: a tuple of (rows, where each answer starts)."""
    size, out = max(map(len, [*across, *down])), []

    def lay(k, letters, used, starts):
        if len(out) == most:
            return
        if k == len(across) + len(down):
            if len(letters) == size * size:
                out.append((tuple("".join(letters[x, y] for x in range(size)) for y in range(size)), tuple(starts)))
            return
        level = k < len(across)
        word = across[k] if level else down[k - len(across)]
        after = starts[-1][::-1] if starts and k != len(across) else (-1, -1)
        for y, x in product(range(size if level else size - len(word) + 1), range(size - len(word) + 1 if level else size)):
            run = [(x + i, y) if level else (x, y + i) for i in range(len(word))]
            if (y, x) > after and not any((level, sq) in used for sq in run) and all(letters.get(sq, ch) == ch for sq, ch in zip(run, word)):
                lay(k + 1, {**letters, **dict(zip(run, word))}, used | {(level, sq) for sq in run}, [*starts, (x, y)])

    lay(0, {}, frozenset(), [])
    return out


def apart_faults(puzzle):
    """What is wrong with a page's `apart` grid (Listener 4230), solved or not: its preamble says APART_WORDS, and its lists, headed by its name
    with Across and Down, hold every `notEntered` line and no other line. Once solved, their answers build one grid and no second (built_grids)."""
    if not (name := apart_of(puzzle)):
        return []
    if not apart_said(puzzle):
        return [f"openGrid apart: the preamble does not say that {name} is not shown and is to be constructed from its clues in the usual order"]
    lists = apart_lines(puzzle)
    lines = [item for listed in lists.values() for item in listed]
    if not all(lists.values()) or [item for item in puzzle["offGrid"] if item.get("notEntered")] != lines:
        return [f"openGrid apart: the lines under {name} Across and {name} Down, and no others, are `notEntered`"]
    if not all(item.get("solution") for item in lines):
        return []
    many = len(built_grids(*([item["solution"] for item in listed] for listed in lists.values())))
    return [] if many == 1 else [f"openGrid apart: the answers of {name} build {'no grid' if not many else 'more than one grid'} with its clues in the usual order"]


def faults(puzzle):
    """What is wrong with an `openGrid` puzzle: its entries are the runs of its rows and name no line, its numbered lines
    are printed in the grid, and a solved line reads from its number the `way` the page says."""
    if "openGrid" not in puzzle:
        return []
    names = puzzle.get("squareLabels")
    if puzzle.get("lightPaths") != "line" or puzzle.get("looseClues") is not True or not names:
        return ["openGrid goes with lightPaths line, looseClues and squareLabels"]
    entries, out = puzzle["entries"], []
    # the strips of a board of triangles zigzag over its net of squares, so each of two or more lists its `cells`
    zigzag = way_of(puzzle) == "strips"
    if zigzag != ((puzzle.get("board") or {}).get("shape") == "triangle"):
        out.append("openGrid: strips are of triangles, and lines on a board of triangles run along its strips")
    if (way_of(puzzle) == "sixways") != ((puzzle.get("board") or {}).get("shape") == "hex"):
        out.append("openGrid: `sixways` is the way of the lines on a board of hexagons, and of no other")
    if any((e.get("clue") or {}) != {"lines": []} or e["direction"] != "across" or ("cells" in e) != (zigzag and e["length"] > 1) for e in entries):
        out.append("openGrid: an entry is a row of squares, with no clue and no line")
    if zigzag and not out and (bent := [e["number"] for e in entries if cells(e) not in strips(cells(e)[0], e["length"])]):
        out.append(f"openGrid: rows that are no strip of triangles: {bent[:5]}")
    runs = {}
    for e in entries:
        runs.setdefault(e["position"]["y"], []).append((e["position"]["x"], e["length"]))
    if [e["number"] for e in entries] != list(range(1, len(entries) + 1)) or list(runs) != sorted(runs) \
            or any(x + n > u for row in runs.values() for (x, n), (u, _) in zip(row, row[1:])):
        out.append("openGrid: its rows are not numbered in reading order, each once")
    out += named_faults(puzzle)
    if isinstance(puzzle["openGrid"], dict) and "words" in puzzle["openGrid"] and way_of(puzzle) not in ("sum", label_squares.WAY):
        out.append(f"openGrid: `words` are of a `sum` page or a `{label_squares.WAY}` one")
    if isinstance(puzzle["openGrid"], dict) and "solvedBars" in puzzle["openGrid"] and way_of(puzzle) not in barred_lights.SOLVER_BARS:
        out.append("openGrid: `solvedBars` are of a `joined` or a `spans` page")
    if way_of(puzzle) != barred_lights.SPANS and any(item.get("noCount") for item in puzzle.get("offGrid") or ()):
        out.append("openGrid: `noCount` is of a `spans` page")
    if isinstance(puzzle["openGrid"], dict) and "elided" in puzzle["openGrid"] and way_of(puzzle) != "feet":
        out.append("openGrid: `elided` is of a `feet` page")
    if has_sheets(puzzle) and way_of(puzzle) != "cited":
        out.append("openGrid: `sheets` are of a `cited` page")
    if why := part_page_faults(puzzle) + offset_page_faults(puzzle) + two_fill_page_faults(puzzle) + apart_faults(puzzle):
        return out + why
    if way_of(puzzle) == "cited":
        out += cited_page_faults(puzzle)
        if out or not all("solution" in e for e in entries):      # a row left wholly empty is solved, as ""
            return out
        return cited_faults(puzzle, {sq: part for e in entries for sq, part in zip(cells(e), parts(e))})
    if says_cites(puzzle):
        out.append("openGrid: the preamble says the clues name the squares of their answers, and every line lists them: the way is `cited`")
    if index_marks.stated(puzzle):
        out.append("openGrid: the preamble says the puzzle explains the form its names take, and each label is two squares: the way is `cited`, "
                   "with `labelled`")
    if says_first_last(puzzle):
        out.append("openGrid: the preamble says the clues name the squares of their first and last figures: the way is `cited`, with `firstLast`")
    if arrowed_starts.filed(puzzle):
        return out or arrowed_starts.faults(puzzle, arrowed_starts.grid_letters(puzzle, parts))
    if way_of(puzzle) in EMPTY:
        return out + plain_faults(puzzle)
    if way_of(puzzle) == label_squares.WAY:
        return out or coordinate_faults(puzzle)
    if way_of(puzzle) == batched_rows.WAY:
        return out or batched_rows.faults(puzzle)
    if way_of(puzzle) == "bends":
        return out or bend_faults(puzzle)
    if way_of(puzzle) == "maze":
        return out or maze_faults(puzzle)
    if way_of(puzzle) == "snakes":
        return out or snakes_faults(puzzle)
    if way_of(puzzle) == "rounds":
        return out or rounds_faults(puzzle)
    if way_of(puzzle) == "chessmen":
        return out or chessmen_faults(puzzle)
    if way_of(puzzle) == chess_lights.WAY:
        return out or chessboard_faults(puzzle)
    if way_of(puzzle) == knight_tours.WAY:
        return out or tour_faults(puzzle)
    if way_of(puzzle) == "bricks":
        return out or brick_faults(puzzle)
    if way_of(puzzle) == "series":
        return out or series_faults(puzzle)
    if way_of(puzzle) == "bishops":
        return out or bishop_faults(puzzle)
    if way_of(puzzle) == "isosceles":
        return out or isosceles_faults(puzzle)
    if way_of(puzzle) == "folds":
        return out or fold_faults(puzzle)
    if way_of(puzzle) == "kings":
        return out or king_faults(puzzle)
    if way_of(puzzle) == "golf":
        return out or golf_faults(puzzle)
    if way_of(puzzle) == "chain":
        return out or chain_faults(puzzle)
    if way_of(puzzle) == "chequers":
        return out or chequers_faults(puzzle)
    if way_of(puzzle) == chess_lights.DOUBLE:
        return out or doublemoves_faults(puzzle)


    if way_of(puzzle) == "interlock":
        return out or interlock_faults(puzzle)
    if way_of(puzzle) == "masonry":
        return out or masonry_faults(puzzle)
    if way_of(puzzle) == "arms":
        return out or (arms_faults if puzzle.get("board") else box_arms_faults)(puzzle)
    if way_of(puzzle) == "aslant":
        return out or aslant_faults(puzzle)
    if way_of(puzzle) == "pipes":
        return out or pipes_faults(puzzle)
    if way_of(puzzle) == "turns":
        return out or turns_faults(puzzle)
    if way_of(puzzle) == "courses":
        return out or courses_faults(puzzle)
    if way_of(puzzle) == "elbow":
        return out or elbow_faults(puzzle)
    if way_of(puzzle) == "superimposed":
        return out or superimposed_faults(puzzle)
    if way_of(puzzle) == "boustrophedon":
        return out or boustrophedon_faults(puzzle)
    if way_of(puzzle) == "walk":
        return out or walk_faults(puzzle)
    if way_of(puzzle) == "rows":
        return out or row_faults(puzzle)
    if way_of(puzzle) == "cube":
        return out or cube_faults(puzzle)
    if cuboid.filed(puzzle):
        return out or cuboid.faults(puzzle)
    if isinstance(puzzle["openGrid"], dict) and {"diagrams", "pieces"} & set(puzzle["openGrid"]):
        return out or diagram_faults(puzzle)
    if handed_turns.filed(puzzle) and (why := handed_turns.faults(puzzle, [item for _, item in off_grid(puzzle)], {
            sq: part for e in entries for sq, part in zip(cells(e), parts(e))} if all(e.get("solution") for e in entries) else {})):
        return out + why
    if garden_walk.stated(puzzle):      # the preamble has the rule of its two walks, and a solved line states its path
        out += garden_walk.page_faults(puzzle)
        if out or all("solution" in e for e in entries):
            return out or garden_faults(puzzle)
    way, start = way_of(puzzle), starts(puzzle)
    if (way == "block") != ("numberedParts" in puzzle):
        return [*out, "openGrid: a block, and nothing else, has its layers in numberedParts"]
    if odd := [name for name, ways in OPTIONS.items() if option(puzzle, name) and way not in ways]:
        out.append(f"openGrid {way}: takes no `{odd[0]}`")
    # a page that prints nothing in its squares has names along its edges, and its lines go in away from the squares they name
    if option(puzzle, "ownNames") and (any(map(any, names)) or not (puzzle.get("marked") or puzzle.get("edgeLabels")) or same_names(
            (item.get("label") for _, item in off_grid(puzzle)), (name for m in puzzle.get("marked") or [] for name in two_numbers(m.get("text") or "")))):
        out.append("openGrid: `ownNames` is of a list whose names are not the numbers and letters that the diagram prints, each once, which are `marked`")
    if option(puzzle, "lightRefs") and (odd := [item.get("label") for _, item in off_grid(puzzle) if label_lights(puzzle, item) is None]):
        out.append(f"openGrid: `lightRefs` is of a list whose lines each name lights of the barred diagram: {odd[:3]}")
    loose = free_lines(puzzle)
    if puzzle.get("uncluedPaths") and not unclued_said(puzzle) and not choice_said(puzzle):
        out.append("openGrid: `uncluedPaths` are of a page whose lines state their paths, and whose preamble counts its unclued entries")
    if any("out" in item and "path" not in item for _, item in off_grid(puzzle)):
        out.append("openGrid: only a line that states its `path` has letters `out` of the grid")
    aslant = aslant_lines(puzzle)
    if aslant_of(puzzle) and (way != "heading" or len(aslant) != aslant_of(puzzle)):
        out.append(f"openGrid: `aslant` counts the lines of a `heading` page that state a diagonal `path`: {len(aslant)} of {aslant_of(puzzle)}")
    if way not in STATED and any("path" in item for _, item in off_grid(puzzle) if not any(item is one for one in [*loose, *aslant, *moved_lines(puzzle)])):
        out.append("openGrid: only a line whose page states no rule for its squares has a `path`")
    out += starred_faults(puzzle)
    if steps_by_edges(puzzle):
        out += stepped_faults(puzzle)
    if way == "heading":
        out += heading_faults(puzzle) + pairs_page_faults(puzzle)
        if option(puzzle, "overlaps") and not forced_overlap(puzzle):
            out.append("openGrid: `overlaps` is of a page whose numbers and counts lay two lines of one list over one square")
    if way == "knights" and not dashed_square(puzzle):
        out.append("openGrid knights: the page marks no one square with dashes (`drawn`), or its preamble does not say that answers go on "
                   "by knight's moves from there")
    if way == "strides" and (lost := [item.get("label") for item, at in headings(puzzle) if not at or not re.match(r"\d", item.get("label") or "")]):
        out.append(f"openGrid strides: lines with no number, or in neither an Across nor a Down list: {lost[:5]}")
    start = {name: squares for name, squares in start.items() if not any(item.get("label") == name for item in loose)}
    if way == "centred":    # a line that names two lights has no square of its own (barred_lights.halves_faults)
        start = {name: squares for name, squares in start.items() if not barred_lights.halves(name)}
    if option(puzzle, "unprinted"):
        if not any(map(any, names)):
            out.append("openGrid: `unprinted` is of a diagram that prints some of its numbers")
        # those the list alone gives
        start = {name: squares for name, squares in start.items() if squares or not (name or "").isdigit()}
        if not out and not any(len(squares) != 1 for squares in start.values()) and (why := in_order(puzzle)[1]):
            out.append(why)
    # A page that says no way and prints no number leaves the start of each line to the solver too.
    bare, first = way is None and not any(name for row in names for name in row), begins(puzzle)
    # Under `true` a list with no numbers may stand beside a numbered one (Listener 3398's eight three-letter words).
    if way not in ("jigsaw", "pentominoes", "spiral") and not bare and (lost := list(dict.fromkeys(
            item.get("label") for (_, item), squares in zip(off_grid(puzzle), first)
            if len(squares) != 1 and not unlaid(item) and not (way in (None, "pieces") and "label" not in item) and not any(item is one for one in loose)
            and (squares or item.get("label") in start)))):
        out.append(f"openGrid: lines that read from their number, and none or two such numbers printed: {lost[:5]}")
    if way == "chess" and (lost := [name for name in start if start[name] and not any(
            CHESS.fullmatch(name)[3] in row for row in names)]):
        out.append(f"openGrid: lines that end at a number not printed: {lost[:5]}")
    if way == "pieces":
        out += shape_faults(puzzle)
    if way == "jigsaw":
        out += jigsaw_page_faults(puzzle)
    if way == "pentominoes":
        out += pentomino_page_faults(puzzle)
    if way == "spiral":
        out += spiral_page_faults(puzzle)
    if way == "centred" and not out:
        out += centred_page_faults(puzzle)
    told = way == "own" and any("way" in item for _, item in off_grid(puzzle))     # or no list says which of the two a line is
    if odd := [item.get("label") for _, item in off_grid(puzzle) if (item.get("way") in LINE_WAYS) != told]:
        out.append(f"openGrid: each line has a `way` of its own on a page of the way `own`, or none has, and there alone: {odd[:5]}")
    if out or not all(e.get("solution") for e in entries):
        return out
    letters = {sq: part for e in entries for sq, part in zip(cells(e), parts(e))}
    if way == "centred":
        return centred_faults(puzzle, letters)
    if way == "strides":
        return stride_faults(puzzle, letters)
    if way in CROSSED:
        return crossed_faults(puzzle, letters)
    if way in ("heading", "armorial") or clumps(puzzle) or option(puzzle, "stops") or option(puzzle, "unprinted") or way in LINED and any(
            len(part) != 1 for part in letters.values()):
        return laid_faults(puzzle, letters)
    if way == "value":
        return [f"openGrid: {item['label']}: {item['solution']} works out to {value_letter(item['solution'])}, and its "
                f"square holds {letters.get(start[item['label']][0])}" for _, item in off_grid(puzzle)
                if item.get("solution") and not unlaid(item) and value_letter(item["solution"]) != letters.get(start[item["label"]][0])]
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return [f"openGrid: {item['label']}: {item['solution']} does not read from its number in the grid"
            + (f" to {end[0]},{end[1]}" if (end := square_of(item, "ends")) else "")
            for (_, item), squares in zip(off_grid(puzzle), first)
            if item.get("solution") and not unlaid(item) and not reads(letters, size, squares[0], item["solution"], item.get("way", way), puzzle.get("bars"), square_of(item, "ends"))]
