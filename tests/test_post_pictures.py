#!/usr/bin/env python3
# Does tools/post_pictures.py take a post's pictured grid only when the post's
# answers fill it, and does an FT holiday jumbo reach the 23x23 search at all?
#
#     python3 tests/test_post_pictures.py
import datetime
import io
import sys
import urllib.error
from unittest import mock

import _path  # puts tools/ on sys.path
from _check import got_want_below_repr as same, fails
from PIL import Image, ImageDraw

import downloads
import file_blog_puzzles
import ft_puzzles as F
import post_pictures as P
import reconstruct_grid as rg
import times_grids as tg

CELL = 30


def drawn(grid):
    """A PNG of `grid`, ruled as a solving site draws it."""
    n = len(grid)
    img = Image.new("L", (n * CELL + 1, n * CELL + 1), 255)
    pen = ImageDraw.Draw(img)
    for y, row in enumerate(grid):
        for x, c in enumerate(row):
            pen.rectangle([x * CELL, y * CELL, (x + 1) * CELL, (y + 1) * CELL], fill=0 if c == "#" else 255, outline=0)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


# A real lopsided grid, ftcryptic-18566's; its letters are made up, so every crossing agrees.
GRID = [".........#.....", ".#.#.#.#.#.#.#.", ".......#.......", ".#.###.#.#.#.#.", "...#...........",
        ".#.##.#.###.##.", "...#.....#.....", ".#.#.#.#.#.###.", ".........#.....", "##.#.#.#.#.#.#.",
        "...........#...", ".#.#.#.#.#.#.#.", ".......#.......", ".#.#.#.#.#.#.#.", ".....#........."]
PICTURE = "https://x/a.png"


def letter(y, x):
    return chr(65 + (y * 7 + x * 3 + y * x) % 26)


def record():
    """GRID's post: a clue and answer for each light, 11-across and 14-down printed as one linked answer."""
    lights = {k: "".join(letter(*c) for c in cells) for k, cells in rg.light_cells(GRID).items()}
    linked = [(11, "across"), (14, "down")]
    a, b = (lights[k] for k in linked)
    return {"post_id": "fifteensquared-1", "series": "FT", "number": 18566, "date": "2026-12-23",
            "link": "https://fifteensquared.net/2026/12/23/x/", "pictures": [PICTURE],
            "entries": [{"number": n, "direction": d, "answer": w, "clue": f"Clue ({len(w)})", "enumeration": str(len(w))}
                        for (n, d), w in sorted(lights.items(), key=lambda kv: (kv[0][1], kv[0][0]))
                        if (n, d) not in linked],
            "unsplit": [{"lights": [[11, "across"], [14, None]], "answer_printed": f"{a} {b}",
                         "clue": f"Linked ({len(a)},{len(b)})", "enumeration": f"{len(a)},{len(b)}"}]}


def solve(rec, data):
    """What P.solve says of `rec` whose picture is `data`, the search behind it left out."""
    with mock.patch.object(tg, "solve", lambda rec, max_nodes: ([], "searched")):
        return P.solve(rec, get=lambda url: data)


rec = record()
grids, why = solve(rec, drawn(GRID))
same("a lopsided grid the post pictures is taken, its linked answer shared out",
     [["".join(r) for r in g] for g in grids] + [why, len(rec["entries"]), rec.get("pictured")],
     [GRID, "unique, the grid the post pictures", len(rg.light_cells(GRID)), PICTURE])

row = {"grid": GRID, "number": 18566, "how": why, "pictured": PICTURE}
puzzle, refused = file_blog_puzzles.build(record(), row, "ftcryptic", None, "Monk")
same("and the puzzle built on it is marked asymmetric, its picture named",
     [refused, puzzle and puzzle.get("asymmetric"), puzzle and PICTURE in puzzle["solutions"]["check"]],
     [None, True, True])

wrong = [GRID[0][:4] + "#" + GRID[0][5:], *GRID[1:]]
for what, data in (("one block off", drawn(wrong)), ("no picture at all", b"not a picture"), ("gone", None)):
    rec = record()
    same(f"a picture that is {what} settles nothing", [solve(rec, data), rec.get("pictured")], [([], "searched"), None])

rec = record()
rec["entries"][0]["answer"] = "?" + rec["entries"][0]["answer"][1:]
same("nor does one an answer crosses wrongly", solve(rec, drawn(GRID)), ([], "searched"))
rec = record()
del rec["entries"][3]
same("nor one with a light the post gives no clue for", solve(rec, drawn(GRID)), ([], "searched"))

with mock.patch.object(P.http_fetch, "polite_bytes", side_effect=urllib.error.URLError("no route")):
    try:
        P.solve(record())
        said = "solved"
    except downloads.SourceUnavailable:
        said = "deferred"
same("an unreachable picture defers the post", said, "deferred")

UPLOADS = "https://fifteensquared.net/wp-content/uploads/2026/12/"
same("only the blog's own uploads, each once at full size",
     P.urls(f'<a href="{UPLOADS}A_1.jpeg"><img src="{UPLOADS}A_1-300x300.jpeg"></a>'
            '<img src="https://elsewhere.net/wp-content/uploads/2026/12/B.png">'), [f"{UPLOADS}A_1.jpeg"])
bare = record()
del bare["pictures"]
same("a post's picture makes a failed search due again", tg.light_key(record()) == tg.light_key(bare), False)


def half(way, first):
    """One direction of a holiday jumbo's table: every other number to 55, 35's answer typed with an underscore."""
    cells = {35: ("CUTTING_EDGE", "Newest part (7,4)")}
    return f"<tr><td>{way}</td></tr>" + "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td></tr>".format(n, *cells.get(n, ("STEAKHOUSE", "Restaurant takes off (10)")))
        for n in range(first, 56, 2))


rec = F.parse_post({"id": 1, "date": "2026-12-26T00:00:00", "categories": [6],
                    "title": {"rendered": "Financial Times 18,562 / Leonidas"},
                    "content": {"rendered": f"<table>{half('ACROSS', 1)}{half('DOWN', 2)}</table>"}}, 6)
same("an FT jumbo is read past clue 40, plausible, and a 23x23",
     [F.light_count(rec), rec["entries"][-1]["number"], F.plausible(rec), tg.size(rec)], [55, 54, True, 23])
same("an underscore in an answer is a word break",
     [e["answer"] for e in rec["entries"] if e["number"] == 35], ["CUTTINGEDGE"])
days = {561: datetime.date(2026, 12, 18), 563: datetime.date(2026, 12, 19), 564: datetime.date(2026, 12, 21)}
same("a jumbo has the day of the Saturday prize numbered after it, and none without one",
     F.jumbo_dates([dict(rec, number=562), dict(rec, number=563), dict(rec, number=700)], days),
     {562: datetime.date(2026, 12, 19), 563: None, 700: None})
rec["entries"] = rec["entries"][:30]
same("a weekday FT is a 15x15", [F.plausible(rec), tg.size(rec)], [True, 15])

sys.exit(1 if fails else 0)
