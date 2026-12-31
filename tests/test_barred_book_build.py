#!/usr/bin/env python3
# Does a barred book's held clue list, its printed numbers kept, become the one
# barred grid its answers settle, and nothing where they do not settle one?
#
#     python3 tests/test_barred_book_build.py
import sys

import _path  # puts tools/ on sys.path
import clues_only
from _check import got_want_expected_brackets as check, fails
from reconstruct_grid import light_cells

# Two of the book's grids, their squares filled with made-up letters. The second is not quite its own half turn, so
# a list for it that is not known whole could be short of a clue.
DNB = ["....b.+..b..", "....b....+r.", "rrrrb....b..", "...bbrrr.b.b", "rrrrb.b..bb.", "..b.++bb.b..",
       ".bb..+rb....", "b.b....++rr.", "..brrr.b....", "..b....+rrr.", "rrb..b.b....", "....r......."]
CIPHER = [".b..br.b..b.", ".b..b..+rrr.", "rrrrb..b....", "..b.+rrb....", "..bbb..b.rr.", "+.b.b+bb.b.b",
          "..b.br.bbbr.", "rr..b..b.b..", "....+rrb....", "....b..+rr+.", "r+rrb..b..b.", ".....r......"]


def held(pid, bars):
    """(record, answers): the held list of a book puzzle with this grid, and the letters its squares hold."""
    cells = light_cells(bars)
    lights = {d: sorted(n for n, way in cells if way == d) for d in clues_only.DIRECTIONS}
    record = {"id": pid, "number": int(pid.split("-")[1]), "series": "book", "name": "Listener crossword", "year": 2002,
              "dimensions": {"cols": 12, "rows": 12}, "preamble": "Every answer is entered in code.",
              "source": {"url": "https://archive.org/details/listenercrosswor0000unse",
                         "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-06"},
              "clues": {d: [{"number": n, "length": len(cells[n, d]),
                             "clue": {"text": f"Clue {n} {d}", "enumeration": str(len(cells[n, d]))}} for n in ns]
                        for d, ns in lights.items()}}
    return record, {d: ["".join(chr(65 + (y * 41 + x * 17 + y * x * 5) % 26) for y, x in cells[n, d]) for n in ns]
                    for d, ns in lights.items()}


def built(record, answers, **bound):
    """(the grid built or None, the reasons it was not)."""
    puzzle, problems = clues_only.promote(record, answers, **bound)
    return puzzle and puzzle.get("bars"), problems


record, answers = held("book-31044", DNB)
puzzle, problems = clues_only.promote(record, answers)
check("the answers settle the grid", (problems, puzzle and puzzle.get("bars")), ([], DNB))
if puzzle:
    check("each clue is on its printed number", [e["clue"]["text"] for e in puzzle["entries"]],
          [f"Clue {e['number']} {e['direction']}" for e in puzzle["entries"]])
    check("the instructions stay", puzzle.get("preamble"), record["preamble"])
check("one answer unknown, its count and crossings place it",
      built(record, {**answers, "across": [None, *answers["across"][1:]]}), (DNB, []))
wrong = "Q" * len(answers["across"][0])
check("a wrong answer settles nothing", built(record, {**answers, "across": [wrong, *answers["across"][1:]]})[0], None)
grid, problems = built(record, {d: [None] * len(answers[d]) for d in answers}, max_nodes=2000)
check("a search that ends on its bound settles nothing", (grid, "stopped" in " ".join(problems)), (None, True))

loose, letters = held("book-31044", CIPHER)
grid, problems = built(loose, letters)
check("a grid with room for a lost clue is not settled", (grid, "clue would be lost" in " ".join(problems)), (None, True))
check("the same list, its page proving it whole, is", built({**loose, "id": "book-31029"}, letters), (CIPHER, []))

# The page draws one down light with neither number nor clue, and numbers the rest as if it were not there.
short, given = held("book-31044", DNB)
at = next(i for i, light in enumerate(short["clues"]["down"])
          if light["number"] not in {n["number"] for n in short["clues"]["across"]} and light["length"] > 4)
number, bare = short["clues"]["down"].pop(at)["number"], given["down"].pop(at)
for light in short["clues"]["across"] + short["clues"]["down"]:
    light["number"] -= light["number"] > number
check("without word of it the list settles nothing", built(short, given)[0], None)
puzzle, problems = clues_only.promote({**short, "unnumbered": True}, {**given, "unnumbered": bare})
check("a light with neither number nor clue is placed", (problems, puzzle and puzzle.get("bars")), ([], DNB))
if puzzle:
    check("it is held as an unclued run", ([light["solution"] for light in puzzle["unclued"]], puzzle["unnumberedRuns"][0]["length"],
                                           len(puzzle["entries"])), ([bare], len(bare), len(light_cells(DNB)) - 1))

# With the page's own bars on the record, its `unnumberedRuns` places any number of such lights (book-31003 has twelve).
many, given = held("book-31044", DNB)
starts, runs, bare = {}, [], []
for (number, way), cells in light_cells(DNB).items():
    starts.setdefault(number, []).append((way, cells))
gone = [n for n, lights in sorted(starts.items()) if len(lights) == 1 and len(lights[0][1]) > 4][:3]
for n in gone:
    way, cells = starts[n][0]
    at = next(i for i, light in enumerate(many["clues"][way]) if light["number"] == n)
    many["clues"][way].pop(at)
    bare.append(given[way].pop(at))
    runs.append({"x": cells[0][1], "y": cells[0][0], "direction": way, "length": len(cells)})
for light in many["clues"]["across"] + many["clues"]["down"]:
    light["number"] -= sum(n < light["number"] for n in gone)
many["bars"] = DNB
check("the bars draw lights the list leaves out", "its clue list leaves out" in (clues_only.implausible(many) or ""), True)
many["unnumberedRuns"] = runs
check("each run named, the list is whole", clues_only.implausible(many), None)
puzzle, problems = clues_only.promote(many, {**given, "unnumbered": bare})
check("three lights with neither number nor clue are held", (problems, puzzle and (
    puzzle["unnumberedRuns"], [light["solution"] for light in puzzle["unclued"]], puzzle["bars"],
    sorted({e["number"] for e in puzzle["entries"]})[-1])), ([], (runs, bare, DNB, len(starts) - 3)))
check("an answer short is refused", clues_only.promote(many, {**given, "unnumbered": bare[:2]})[0], None)
check("a letter that does not cross is refused",
      clues_only.promote(many, {**given, "unnumbered": ["?" * len(bare[0]), *bare[1:]]})[0], None)
check("a run that is no light is refused", clues_only.promote(
    {**many, "unnumberedRuns": [{**runs[0], "length": runs[0]["length"] - 1}, *runs[1:]]}, {**given, "unnumbered": bare})[0], None)

# A barred list is not held to a blocked grid's symmetry: book-31025 leaves out ten lights its setter did not clue.
part = {**record, "clues": {"across": record["clues"]["across"][1:], "down": record["clues"]["down"]}}
check("the list is out of mirror", clues_only.implausible({**part, "id": "book-8001", "number": 8001}) is None, False)
check("a barred one is no worse for it", clues_only.implausible(part), None)

# book-31046's counts are its answers'; the four its preamble says are entered in code take two squares a letter.
coded, squares = held("book-31046", DNB)
even = [light for d in clues_only.DIRECTIONS for light in coded["clues"][d] if light["length"] % 2 == 0]
for light in even[:4]:
    light["length"] //= 2
    light["clue"]["enumeration"] = str(light["length"])
check("a count its light does not keep to settles nothing", built(coded, squares)[0], None)
coded["preamble"] = "The answers to the four asterisked clues must be entered in code."
check("the preamble's own word for it lets the four differ", built(coded, squares), (DNB, []))
even[4]["length"] //= 2
check("a fifth is refused", built(coded, squares)[0], None)

check("a numbered list is solvable cold", clues_only.cold_solvable(record), True)
for light in record["clues"]["down"]:
    light.pop("number")
check("a list with numbers one way only has no builder", clues_only.builder(record), None)

print("FAIL" if fails else "ok   a barred book's numbered list becomes the one grid its answers settle")
sys.exit(1 if fails else 0)
