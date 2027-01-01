"""The `chessboard` way of an `openGrid`: each line is a chess piece's, and goes in from that piece's home square along three of
its moves (Listeners 1533, 2117 and 2140).

The page prints no number in any square. Its lists are headed White and Black and its labels name the men ("Q.R.P", "QRP"), so the
label says where a line starts and the rules of chess say where it can go: nothing is left to the solver but which legal move
each was. In a solved grid every square is used by two different lines, so each letter is read twice, and the words have to fill the
board in one way only (grids)."""
import functools
import re
from collections import Counter
from math import log2

import preamble_grants

WAY = "chessboard"
#: What the preamble has to say, each in its own words.
SAYS = {name: re.compile(said, re.I) for name, said in {
    "that each piece's letters start on its own square and make three of its moves":
        r"\bon\s+the\s+square\s+proper\s+to\s+the\s+piece\s+named\s+and\s+three\s+(?:consecutive\s+)?moves\s+appropriate\s+to\s+it\b",
    "that there is no castling": r"\bthere\s+is\s+no\s+castling\b",
    "that a pawn keeps to its file": r"\bpawns?\s+moves?\s+only\s+(?:on|in)\s+(?:their|its)\s+own\s+file\b",
    "that two pieces use every square":
        r"\beach\s+square\s+is\s+eventually\s+used\s+(?:by\s+two\s+different\s+pieces\s+for\s+the\s+same\s+letter|for\s+the\s+same\s+letter\s+by\s+two\s+pieces)\b",
}.items()}
#: "the light for Black Q.R. is to be entered in reverse"
REVERSED = re.compile(r"\bthe\s+light\s+for\s+(White|Black)\s+([KQ](?:\.?\s?(?:R|B|Kt))?(?:\.?\s?P)?)\.?\s+is\s+to\s+be\s+entered\s+in\s+reverse\b")
#: "White Q.R. is the only piece which passes twice over any square". It is read of a piece that goes back along its own track
#: (doubles_back): in every way Listener 1533's words can be laid its White Queen crosses her own path at one square, and the words say
#: nothing of her.
RETRACES = re.compile(r"\b(White|Black)\s+([KQ](?:\.?\s?(?:R|B|Kt))?(?:\.?\s?P)?)\.?\s+is\s+the\s+only\s+piece\s+which\s+passes\s+twice\s+over\s+any\s+square\b")
#: "the letters of which also appear ... in a later word. The lights are these four letters in the order in which they first
#: appear in the later word"
ORDERED = re.compile(r"\bthe\s+lights\s+are\s+these\s+four\s+letters\s+in\s+the\s+order\s+in\s+which\s+they\s+first\s+appear\s+in\s+the\s+later\s+word\b", re.I)
#: Steps `grids` takes at the most: a search that long settles nothing. The pages take some hundreds.
MOST_STEPS = 20_000
#: The files from White's left, by the man at home on each.
FILES = ("QR", "QKt", "QB", "Q", "K", "KB", "KKt", "KR")
STRAIGHT, SLANT = ((1, 0), (-1, 0), (0, 1), (0, -1)), ((1, 1), (-1, 1), (1, -1), (-1, -1))
LEAPS = tuple((x * a, y * b) for x, y in ((1, 2), (2, 1)) for a in (1, -1) for b in (1, -1))
MEN = [f"{side} {man}{pawn}" for side in ("White", "Black") for pawn in ("", "P") for man in FILES]


def man(side, label):
    """"White QRP" of a list's `side` and a printed label, its stops and spaces dropped."""
    return f"{side} {re.sub(r'[.\s]', '', label or '')}"


def men(puzzle):
    """The man each clue line belongs to, in order, by the heading it stands under; None where no heading names a side."""
    side, out = None, []
    for item in puzzle.get("offGrid") or []:
        if found := re.search(r"\b(white|black)\b", item.get("heading") or "", re.I):
            side = found[1].capitalize()
        out.append(man(side, item.get("label")) if side else None)
    return out


def backward(puzzle, line):
    """Whether the preamble enters the clue line `line` ("17-offgrid") in reverse: the one whose piece it names."""
    opened = (puzzle or {}).get("openGrid")
    said = REVERSED.search(preamble_grants.stated(puzzle)) if isinstance(opened, dict) and opened.get("way") == WAY else None
    at = str(line or "").split("-")[0]
    return bool(said) and at.isdigit() and men(puzzle)[int(at) - 1:int(at)] == [man(said[1], said[2])]


def home(who):
    """The square `who` ("White QRP") starts on, column and row from 0, with Black at the top."""
    side, name = who.split()
    pawn = name.endswith("P")
    return FILES.index(name[:-1] if pawn else name), {"White": 7 - pawn, "Black": 0 + pawn}[side]


def moves(who, at, first):
    """Every square `who` may go to from `at` on a board with no other man on it, each with the squares it passes over on the way
    and the one it lands on. `first`: a pawn's first move may be of two squares. A pawn goes forward and takes nothing."""
    side, name = who.split()
    if name.endswith("P"):
        by = {"White": -1, "Black": 1}[side]
        runs = [[(at[0], at[1] + by * k) for k in range(1, 3 if first else 2)]]
    elif name.endswith("Kt"):
        runs = [[(at[0] + dx, at[1] + dy)] for dx, dy in LEAPS]
    else:
        ways = STRAIGHT if name.endswith("R") else SLANT if name.endswith("B") else STRAIGHT + SLANT
        runs = [[(at[0] + k * dx, at[1] + k * dy) for k in range(1, 2 if name == "K" else 8)] for dx, dy in ways]
    return {run[k]: run[:k + 1] for run in runs for k in range(len(run)) if 0 <= run[k][0] < 8 and 0 <= run[k][1] < 8}


def doubles_back(over):
    """Whether a piece that was on or passed over the squares `over`, in order, goes twice between the same two of them."""
    steps = [frozenset(pair) for pair in zip(over, over[1:])]
    return len(set(steps)) < len(steps)


def walk(who, run):
    """(the bits of choice `who` took among its legal moves to go along `run`, the squares it was on or passed over), or None
    where `run` does not start at home or one of its steps is no move of that piece."""
    if not run or run[0] != home(who):
        return None
    bits, over = 0.0, [run[0]]
    for k, (a, b) in enumerate(zip(run, run[1:])):
        legal = moves(who, a, not k)
        if b not in legal:
            return None
        bits += log2(len(legal))
        over += legal[b]
    return bits, over


@functools.lru_cache(maxsize=64)
def grids(words, twice):
    """How many different boards of letters the (man, word) pairs `words` can make by the page's rules, counted to 2; 0 where
    MOST_STEPS did not settle it. `twice`: the men who go back over their own squares, where the page says who does."""
    lines = []
    for who, word in words:
        runs = [[home(who)]]
        for k in range(1, len(word)):
            runs = [[*run, to] for run in runs for to in moves(who, run[-1], k == 1) if to not in run]
        lines.append((word, [run for run in runs if not twice or doubles_back(walk(who, run)[1]) == (who in twice)]))
    letters, used, found, steps = {}, Counter(), set(), [0]

    def lay(left):
        steps[0] += 1
        if len(found) > 1 or steps[0] > MOST_STEPS:
            return
        if not left:
            found.add(tuple(sorted(letters.items())))
            return
        left = [(word, [run for run in runs if all(used[sq] < 2 and letters.get(sq, ch) == ch for sq, ch in zip(run, word))])
                for word, runs in left]
        reach = Counter(sq for _, runs in left for sq in {sq for run in runs for sq in run})
        if any(used[x, y] + reach[x, y] < 2 for x in range(8) for y in range(8)):
            return
        word, runs = left.pop(min(range(len(left)), key=lambda k: len(left[k][1])))
        for run in runs:
            new = [sq for sq in run if sq not in letters]
            letters.update(zip(run, word))
            used.update(run)
            lay(left)
            used.subtract(run)
            for sq in new:
                del letters[sq]

    lay(lines)
    return 2 if len(found) > 1 else 0 if steps[0] > MOST_STEPS else len(found)


def first_appear(letters, word):
    """`letters` in the order in which they first appear in `word`, or None where it does not hold them all."""
    left, out = Counter(letters), ""
    for ch in word:
        if left[ch]:
            left[ch] -= 1
            out += ch
    return out if len(out) == len(letters) else None


def misordered(item):
    """Why the letters of a line are not those of its answer in the order some later word of its clue has them, or None."""
    whole, word = (item.get("alteration") or {}).get("from"), item.get("solution") or ""
    if not whole:
        return f"{word} is letters in a clue word's order: give the answer they spell as `from`"
    later = re.sub(r"['’]", "", item["clue"]["text"]).upper()
    if any(first_appear(whole, one) == word for one in re.findall(r"[A-Z]+", later.split(",", 1)[-1])):
        return None
    return f"{word} is not {whole} in the order its letters first appear in a later word of the clue"


def page_faults(puzzle):
    """What is wrong with a `chessboard` page, solved or not."""
    said = preamble_grants.stated(puzzle)
    if missing := [name for name, words in SAYS.items() if not words.search(said)]:
        return [f"openGrid {WAY}: the preamble does not say {missing[0]}"]
    if odd := sorted(set(puzzle["openGrid"]) - {"way"}):
        return [f"openGrid {WAY}: takes no `{odd[0]}`"]
    if puzzle["dimensions"] != {"cols": 8, "rows": 8} or any(e["length"] != 8 for e in puzzle["entries"]):
        return [f"openGrid {WAY}: a chess board is eight rows of eight squares"]
    if sorted(map(str, men(puzzle))) != sorted(MEN):
        return [f"openGrid {WAY}: the lines are not one for each of the 32 men, under White and Black"]
    return []


def laid(puzzle, letters):
    """(faults, the name of each line, its squares, its bits of choice) of a solved page whose grid holds `letters`, {square: letter}."""
    said = preamble_grants.stated(puzzle)
    twice = frozenset(man(m[1], m[2]) for m in RETRACES.finditer(said))
    called, runs, own, out = [], [], [], []
    for k, (who, item) in enumerate(zip(men(puzzle), puzzle["offGrid"]), 1):
        word = item.get("solution") or ""
        run = [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        name = f"line {k} {word}"
        if len(word) != 4 or len(run) != 4 or [letters.get(sq) for sq in run] != list(word):
            out.append(f"openGrid {WAY}: line {k}: {word or 'no answer'} does not read along its `path` of four squares")
            continue
        if not (gone := walk(who, run)):
            out.append(f"openGrid {WAY}: {name} does not go from the square of {who} by three of its moves")
            continue
        if twice and doubles_back(gone[1]) != (who in twice):
            out.append(f"openGrid {WAY}: {name}: the preamble says {min(twice)} and no other goes back over its squares")
        if ORDERED.search(said) and (why := misordered(item)):
            out.append(f"openGrid {WAY}: line {k}: {why}")
        called.append(name)
        runs.append(run)
        own.append(gone[0])
    if out:
        return out, called, runs, own
    used = Counter(sq for run in runs for sq in set(run))
    if odd := [f"{x},{y}" for y in range(8) for x in range(8) if used[x, y] != 2]:
        out.append(f"openGrid {WAY}: two different pieces use each square, and not so at {' '.join(odd[:6])}")
    elif (found := grids(tuple((who, item["solution"]) for who, item in zip(men(puzzle), puzzle["offGrid"])), twice)) != 1:
        out.append(f"openGrid {WAY}: " + ("these words can fill the board in more than one way" if found else
                                         "whether these words fill the board in one way only was not settled"))
    return out, called, runs, own


# --- two lights for each piece of a board set without pawns, by double moves (Listener 687) -------------------------------

DOUBLE = "doublemoves"
DOUBLE_SAYS = {name: re.compile(said, re.I) for name, said in {
    "that the board is set without pawns": r"\bboard\s+set\s+for\s+a\s+game\s+without\s+pawns\b",
    "that each piece makes two lights, each by a double move":
        r"\beach\s+piece\s+traces\s+the\s+course\s+of\s+two\s+lights\s+by\s+making\s+\(on\s+each\s+occasion\)\s+a\s+double\s+move\b",
    "that the square each double move ends at is given": r"\bsquares\s+reached\s+at\s+the\s+end\s+of\s+these\s+double\s+moves\s+are\s+indicated\b",
    "that no piece moves along its first rank": r"\bno\s+piece\s+ever\s+moves\s+along\s+its\s+first\s+rank\b",
    "that a knight passes over a square beside or aslant of him":
        r"\bdiagonal\s+step\s+may\s+either\s+precede\s+or\s+follow\s+his\s+straight\s+step\b",
}.items()}
#: "5. QB to QB3. (via Kt2)": the number of the clue, the piece, the square its double move ends at, and one its first move ends at.
DOUBLE_LABEL = re.compile(r"(?:\d+\. )?(QR|QKt|QB|Q|K|KB|KKt|KR) to (QR|QKt|QB|Q|K|KB|KKt|KR)([1-8])(?:\.? \(via ([QK]?(?:R|Kt|B)|Q|K)([1-8])\.?\))?\.?")


def double_moves(piece, at):
    """Every move of `piece` from the square `at`, each the squares it goes over and lands on. A knight's goes over the square beside him
    or the one aslant of him that touches where he lands."""
    if not piece.endswith("Kt"):
        return list(moves(f"White {piece}", at, False).values())
    ends = [((at[0] + x, at[1] + y), (at[0] + (x > 0) - (x < 0), at[1] + (y > 0) - (y < 0)),
             (at[0] + (x if abs(x) == 2 else 0) // 2, at[1] + (y if abs(y) == 2 else 0) // 2)) for x, y in LEAPS]
    return [[over, end] for end, aslant, beside in ends if 0 <= end[0] < 8 and 0 <= end[1] < 8 for over in (aslant, beside)]


def double_routes(side, label):
    """(the piece, the ways it can go): each the squares from home, by two moves on an empty board, to the square `label` names as `side`
    does, the first rank its own, and none on that rank after the first; a way of other moves over the same squares is no other way.
    None where the label is no such name."""
    if not side or not (said := DOUBLE_LABEL.fullmatch((label or "").strip())):
        return None
    piece, file, rank, via, by = said.groups()
    first = {"White": 7, "Black": 0}[side]
    row = lambda n: abs(first - (int(n) - 1))
    start, end = (FILES.index(piece), first), (FILES.index(file), row(rank))
    turns = {(k, row(by)) for k, name in enumerate(FILES) if via in (name, name[1:])} if via else None
    out = {(start, *a, *b) for a in double_moves(piece, start) if not turns or a[-1] in turns for b in double_moves(piece, a[-1]) if b[-1] == end}
    return f"{side} {piece}", sorted(way for way in out if all(y != first for _, y in way[1:]))


def double_lines(puzzle):
    """(the faults of a `doublemoves` page, solved or not; the squares each line can go over, in order, by its clue's count)."""
    said = preamble_grants.stated(puzzle)
    if missing := [name for name, words in DOUBLE_SAYS.items() if not words.search(said)]:
        return [f"openGrid {DOUBLE}: the preamble does not say {missing[0]}"], []
    if odd := sorted(set(puzzle["openGrid"]) - {"way", "ownNames"}):
        return [f"openGrid {DOUBLE}: takes no `{odd[0]}`"], []
    if puzzle["dimensions"] != {"cols": 8, "rows": 8}:
        return [f"openGrid {DOUBLE}: a chess board is eight rows of eight squares"], []
    side, pieces, out = None, Counter(), []
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        if found := re.search(r"\b(white|black)\b", item.get("heading") or "", re.I):
            side = found[1].capitalize()
        if not (known := double_routes(side, item.get("label"))):
            return [f"openGrid {DOUBLE}: line {k}: {item.get('label') or 'no name'} is no piece of White or Black and the square it reaches"], []
        count = ((item.get("clue") or {}).get("enumeration") or "").strip()
        ways = [way for way in known[1] if not count or len(way) == sum(map(int, re.findall(r"\d+", count)))]
        if not ways:
            return [f"openGrid {DOUBLE}: line {k}: no double move of {known[0]} to there goes over ({count}) squares"], []
        pieces[known[0]] += 1
        out.append(ways)
    if pieces != Counter({f"{one} {piece}": 2 for one in ("White", "Black") for piece in FILES}):
        return [f"openGrid {DOUBLE}: the lines are not two for each of the 16 pieces, under White and Black"], []
    return [], out
