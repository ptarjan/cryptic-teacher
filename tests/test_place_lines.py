#!/usr/bin/env python3
"""tools/place_lines.py on a made-up 4x4 page of four directions, each square in one across line and one down line."""
import _path  # puts tools/ on sys.path
import open_grid
import place_lines
import solve_packet
from _check import want_got_args as check, fails

GRID = ("STAR", "PINE", "ACTS", "TEEM")
# label: (its square, its way, its length); two lines a row and a column tile it, or one of four letters.
LINES = {"1": ((0, 0), "right", 4), "2": ((3, 1), "left", 4), "3": ((1, 2), "right", 4), "4": ((2, 3), "left", 4),
         "6": ((0, 3), "up", 4), "7": ((1, 0), "down", 4), "8": ((2, 1), "down", 2), "9": ((2, 0), "up", 2), "10": ((3, 2), "up", 4)}
BY = {"right": (1, 0), "left": (-1, 0), "down": (0, 1), "up": (0, -1)}


def words():
    out = {}
    for name, ((x, y), way, n) in LINES.items():
        dx, dy = BY[way]
        out[name] = "".join(GRID[(y + k * dy) % 4][(x + k * dx) % 4] for k in range(n))
    return out


WORDS = words()


def page(way="cardinal", counts=True):
    names = [[""] * 4 for _ in range(4)]
    for name, ((x, y), _, _) in LINES.items():
        names[y][x] = name
    return {"id": "made-1", "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": way},
            "squareLabels": names, "entries": open_grid.row_entries(["...."] * 4),
            "offGrid": [{"label": name, "clue": {"text": "x", **({"enumeration": str(len(w))} if counts else {})}} for name, w in WORDS.items()]}


def said(known, **kw):
    ids = {f"{list(WORDS).index(name) + 1}-offgrid": w for name, w in known.items()}
    return "\n".join(place_lines.report(page(**kw), ids))


def has(what, text, *words_, no=()):
    check(what, True, (all(w in text for w in words_) and not any(w in text for w in no)) or text)


has("the counts alone settle a line of part of a row", said({}), "twice the squares", "[4] (4): left ....; right ....", "[8] (2): down ..", "[9] (2): up ..")
has("every answer stands, and gives the rows", said(WORDS), "16 of 16", "  STAR\n  PINE\n  ACTS\n  TEEM", "Every line is solved", no=["CONTRA"])
some = {n: w for n, w in WORDS.items() if n not in ("8", "4")}
has("the crossings of what is known are the pattern of what is not", said(some), f"[8] (2): down {WORDS['8']}", f"[4] (4): left {WORDS['4']}")
wrong = {**WORDS, "7": "TOZE"}
has("one wrong answer is told by the rest", said(wrong), "CONTRADICTION", "speak against 6-offgrid [7] TOZE", "(you gave TOZE)", f"down {WORDS['7']}")
has("two answers that clash alone: neither is picked", said({"1": WORDS["1"], "7": "OICE"}), "do not tell which", "[1] (4) (you gave STAR)")
has("an answer of the wrong length", said({**some, "8": "NOT"}), "WRONG LENGTH: 7-offgrid [8] NOT has 3 letters, its clue says 2")
bare = page()
del bare["offGrid"][1]["clue"]["enumeration"]
has("a line with no count takes what is left", "\n".join(place_lines.report(bare, {})), "[2] prints no count; 4 letters are left for it")
has("with eight directions no square is asked to be in two lines", said(some, way="straight"), no=["twice the squares"])
has("a way that bends anywhere is left alone", said({}, way="touching"), "no finite list")

# The four directions of a `cardinal` page are not `straight`'s eight.
letters = {(x, y): ch for y, row in enumerate(GRID) for x, ch in enumerate(row)}
check("a diagonal reads on a page of eight", True, open_grid.reads(letters, (4, 4), (0, 0), "SITM", "straight"))
check("and not on one of four", False, open_grid.reads(letters, (4, 4), (0, 0), "SITM", "cardinal"))
check("over the edge on both", [True, True], [open_grid.reads(letters, (4, 4), (2, 0), "ARST", way) for way in ("cardinal", "straight")])
for way in ("cardinal", "touching"):
    packet = "\n".join(solve_packet.line_lines(page(way)))
    check(f"the packet of a {way} page names the tool where it can help", way == "cardinal", "tools/place_lines.py made-1 --fill" in packet)

# A `heading` page: each line goes the way of its list, no further than the edge or a printed bar.
names = [["1", "", "", "2"], [""] * 4, ["3", "", "", ""], [""] * 4]
headed = {"id": "made-2", "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "heading"},
          "squareLabels": names, "entries": open_grid.row_entries(["...."] * 4),
          "offGrid": [{"label": n, **({"heading": at} if at else {}), "clue": {"text": "x", "enumeration": count}}
                      for at, n, count in (("Across", "1", "4"), (None, "3", "3"), ("Down", "1", "4"), (None, "2", "4"))]}
has("a line of a list goes its way", "\n".join(place_lines.report(headed, {"1-offgrid": "STAR", "3-offgrid": "SPAT"})),
    "SPAT down", "[3] (3): right A..", "[2] (4): down R...", no=["CONTRA"])
has("and through no bar", "\n".join(place_lines.report({**headed, "bars": ["....", "....", ".r..", "...."]}, {})), "No answers at all fit")
has("a page whose list alone has the numbers is left alone", "\n".join(place_lines.report(
    {**headed, "openGrid": {"way": "heading", "unprinted": True}}, {})), "no finite list")

if fails:
    raise SystemExit(len(fails))
print("all placement checks passed")
