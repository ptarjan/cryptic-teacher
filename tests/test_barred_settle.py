#!/usr/bin/env python3
# Does tools/barred_settle.py settle a typed pack's open grids only when the
# page proves them, and send every other one out open with its reason?
#
#     python3 tests/test_barred_settle.py
#
# The pack is one real Listener grid under several ids, each with its two
# readings or its clue lists spoiled in another way.
import io
import json
import os
import sys
import tarfile
import tempfile

import _path  # puts tools/ on sys.path
import barred_settle as bs
import reconstruct_grid as rg
from _check import got_want_expected_brackets as check, fails

# Listener No 2979.
GRID = ["....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
        ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r......."]
COUNTS = {light: len(cells) for light, cells in rg.light_cells(GRID).items()}


def flipped(*sides):
    """GRID with each side (row, column, "r" or "b") read the other way."""
    rows = [list(row) for row in GRID]
    for y, x, side in sides:
        shut = {"+": "rb", ".": ""}.get(rows[y][x], rows[y][x])
        shut = shut.replace(side, "") if side in shut else "".join(sorted(shut + side, reverse=True))
        rows[y][x] = {"": ".", "rb": "+"}.get(shut, shut)
    return ["".join(row) for row in rows]


def clue_text(counts):
    return "".join(f"{d[0].upper()} {n} A clue ({c})\n" if c else f"{d[0].upper()} {n} A clue\n"
                   for (n, d), c in counts.items())


one, other = flipped((2, 3, "r"), (5, 5, "b")), flipped((9, 5, "r"), (0, 6, "r"))
miscounted = {**COUNTS, (1, "down"): COUNTS[1, "down"] + 1}
check("a count adds its words up", [bs.count(e) for e in ("3,4", "2 words, 9", "", None)], [7, 9, None, None])
check("a reader's saved answer gives the same list as the typed one",
      bs.read_list({"text": json.dumps({"clues": {f"{n}-{d}": {"clue": "A clue", "enum": str(c)}
                                                  for (n, d), c in COUNTS.items()}})}), bs.typed_list(clue_text(COUNTS)))
check("an answer that is no JSON gives no list", bs.read_list({"text": "sorry"}), {})
check("the grid turns, a spoiled one does not", (bs.half_turn(GRID), bs.half_turn(one)), (True, False))
check("its numbers fall where the grid's own lights start", bs.numbers_at(GRID, COUNTS),
      {n: list(cells[0]) for (n, _), cells in rg.light_cells(GRID).items()})

# id: the two typings, the two clue lists
PACK = {"paper-1": ((one, other), (COUNTS, COUNTS)),
        "paper-2": ((one, other), (COUNTS, miscounted)),
        "paper-3": ((GRID, GRID), (miscounted, miscounted)),
        "paper-4": ((one,), (COUNTS, COUNTS)),
        "paper-6": ((flipped((2, 3, "r")),) * 2, (COUNTS, COUNTS)),
        "paper-7": ((GRID, GRID), (COUNTS, COUNTS))}


def tar_of(path, files):
    with tarfile.open(path, "w") as tar:
        for name, text in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(text)
            tar.addfile(member, io.BytesIO(text.encode()))


with tempfile.TemporaryDirectory() as tmp:
    pack, clues, out = (os.path.join(tmp, name) for name in ("pack.tar", "clues.tar", "out.tar"))
    records = [{"id": i, "page": i, "size": [12, 12], "settled": i == "paper-7", "rows": reads[0], "why": "open"}
               for i, (reads, _) in PACK.items()]
    records.append({**records[0], "id": "paper-8", "black": [[0, 0]]})
    tar_of(pack, {"bars.jsonl": "".join(json.dumps(r) + "\n" for r in records),
                  **{f"typed/{who}/{i}.grid": "\n".join(rows) + "\n" for i, (reads, _) in PACK.items()
                     for who, rows in zip(("a", "b"), reads)}})
    tar_of(clues, {f"typed/{who}/{i}.txt": clue_text(counts) for i, (_, lists) in PACK.items()
                   for who, counts in zip(("a", "b"), lists)})
    told = bs.settle_pack(pack, clues, out, say=lambda *a, **k: None)
    files = bs.contents(out)
    got = {r["id"]: r for r in map(json.loads, files["bars.jsonl"].decode().splitlines())}
    check("the typings go out as they came", {k: v for k, v in files.items() if k != "bars.jsonl"},
          {k: v for k, v in bs.contents(pack).items() if k != "bars.jsonl"})
check("it says how many it settled of how many open", told, (2, 6))
check("readings wrong at different sides are settled",
      [got["paper-1"][k] for k in ("settled", "settled_by", "rows")], [True, "logic", GRID])
check("a count the clue readings differ on is let go",
      [got["paper-2"][k] for k in ("settled", "rows", "clue_readings_differ")], [True, GRID, ["1 down"]])
check("a wrong count both give settles nothing", got["paper-3"]["settled"], False)
check("one reading settles nothing", (got["paper-4"]["settled"], got["paper-4"]["why_open"]),
      (False, "the bars were not read twice"))
check("a side both read wrong settles nothing", got["paper-6"]["settled"], False)
check("a grid already settled is left alone", got["paper-7"], records[-2])
check("a grid with a black square is no barred one", got["paper-8"]["settled"], False)

# What to look at on the page, for a grid nothing proves.
wrong = "the count of 1 down, read as " + str(miscounted[1, "down"]) + ", is wrong"
check("letting one count go names it", (wrong, GRID) in bs.repairs(
    [(*light, c) for light, c in miscounted.items()], (12, 12), [GRID, GRID]), True)
twice = flipped((2, 3, "r"))
check("so does letting one side go that both read alike",
      ("both readings are wrong right of row 3 column 4", GRID) in bs.repairs(
          [(*light, c) for light, c in COUNTS.items()], (12, 12), [twice, twice]), True)
sys.exit(len(fails))
