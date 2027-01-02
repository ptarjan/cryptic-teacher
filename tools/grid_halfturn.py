#!/usr/bin/env python3
"""A scan-read blocked grid whose half-turn symmetry is broken by a white cell filed as black.

The scan reader sometimes drops the first or last cell of a light at the grid's edge (a white cell read as
black), so a light is one or two cells short while its half-turn partner is whole. 12-05 about 33 such
puzzles were sent to the hint-writing model and withdrawn ("the stored grid is wrong"), a session each.

    python3 tools/grid_halfturn.py check ID [ID ...]            # 1, saying why, for the first one that is held
    python3 tools/grid_halfturn.py mend ID [ID ...] [--write]   # correct the self-evident ones, say why not the rest

mend(): the symmetric completion (every white cell's half-turn partner made white) is applied only when the
stored evidence settles it on its own. The completion must (a) leave every printed letter count equal to its
light's length, (b) keep every clue's number on the cell numbering the new grid gives it, and make no light
that has no clue, and (c) be the only way out: blackening the orphan cells instead (the other way to make the
grid symmetric) must be refused by a printed count, a number or a light that would go. A puzzle with an answer
or an annotation on a light that changes, or any other way out, is left alone.

held(): the burn's gate (tools/prereset_backfill.sh pool_launch -> worker_gridcut) holds a scan-read puzzle whose
grid is not symmetric, under a reason naming #cryptic-desktop's scan fix. The reason names this module, so a change
here releases it, and the correction of the grid (the puzzle's hash moves) releases it with no clear. Only series
measured to print asymmetric grids from their own source are exempt (ASYMMETRIC_SERIES); a barred grid is not held.
A puzzle whose file says `asymmetric: true` (its printed grid is itself lopsided, confirmed from the page) is not
held either, and failed_inputs.due releases its held record at once. puzzle_write.write_puzzle_file keeps the
attribute across a rewrite of the same grid (carry()). Nor is a grid the printed counts and numbers prove light
by light (pinned()).
"""
import json
import re
import sys
from pathlib import Path

from groups import cells

#: Series whose own source prints grids that are not half-turn symmetric (12-05, filed corpus, non-scan filers):
#: cyclops 47 of 799 (Private Eye), timesquick 23 of 1500 sampled, nation 5 of 460, genius 1 of 243, indysunday 1 of 730.
ASYMMETRIC_SERIES = frozenset({"cyclops", "timesquick", "nation", "genius", "indysunday"})
#: The filers that read a printed page's grid by eye (the ones that can drop a cell at an edge).
SCAN_READERS = frozenset({"tools/file_archive_org_puzzles.py", "tools/gale_jumbo_read.py", "tools/gale_tls_read.py"})
#: Entry keys that are the light itself; anything else (solution, annotation) is work done on it.
LIGHT_KEYS = frozenset({"number", "direction", "position", "length", "clue"})
HELD = ("grid_halfturn.py: the stored grid is not half-turn symmetric ({n} white cell(s) with a black partner, "
        "e.g. x={x} y={y}): a scan-read cell lost at the edge, so a light is short. Held for #cryptic-desktop's scan "
        "fix; it is released by itself once the grid is corrected")


def series_of(puzzle):
    return re.sub(r"-\d+$", "", str(puzzle.get("id", "")))


def white_of(entries, cols, rows):
    white = set()
    for e in entries:
        white.update(c for c in cells(e) if c[0] < cols and c[1] < rows)
    return white


def orphans(white, cols, rows):
    """The white cells whose half-turn partner is black, in reading order."""
    return sorted((c for c in white if (cols - 1 - c[0], rows - 1 - c[1]) not in white), key=lambda c: (c[1], c[0]))


def lopsided(puzzle, white, cols, rows):
    """orphans() of the grid; of a grid that is several diagrams (`numberedParts`), each diagram's own."""
    parts = puzzle.get("numberedParts") or [{"x": 0, "y": 0, "cols": cols, "rows": rows}]
    return [(x + p["x"], y + p["y"]) for p in parts
            for x, y in orphans({(x - p["x"], y - p["y"]) for x, y in white
                                 if 0 <= x - p["x"] < p["cols"] and 0 <= y - p["y"] < p["rows"]}, p["cols"], p["rows"])]


def in_scope(puzzle):
    """Whether the half-turn rule is one this puzzle's grid is held to."""
    if puzzle.get("bars") or puzzle.get("unclued") or not puzzle.get("entries") or not puzzle.get("dimensions"):
        return False
    if series_of(puzzle) in ASYMMETRIC_SERIES or puzzle.get("asymmetric") is True:
        return False
    return (puzzle.get("source") or {}).get("acquiredBy") in SCAN_READERS


def grid_of(puzzle):
    """(cols, rows, white cells), the unclued lights' squares among them; None without a grid."""
    size = puzzle.get("dimensions")
    if not size or not puzzle.get("entries"):
        return None
    cols, rows = size["cols"], size["rows"]
    white = white_of(puzzle["entries"], cols, rows)
    white.update((c["x"], c["y"]) for light in puzzle.get("unclued") or () for c in light["cells"])
    return cols, rows, white


def symmetric(puzzle):
    """Whether this is a blocked grid that is in fact half-turn symmetric."""
    grid = grid_of(puzzle)
    return bool(grid) and not puzzle.get("bars") and not lopsided(puzzle, grid[2], grid[0], grid[1])


def carry(old, puzzle, record=None):
    """Keep `asymmetric` right on `puzzle`, about to be written over the file `old` (None for a new one, then
    `record` is its clues-only record, if any). The confirmation is of one grid: a rewrite of that grid keeps it,
    a changed or a symmetric grid loses it."""
    if old is not None and old.get("asymmetric") is True:
        if grid_of(old) == grid_of(puzzle):
            puzzle["asymmetric"] = True
        else:
            puzzle.pop("asymmetric", None)
    elif old is None and record and record.get("asymmetric") is True:
        puzzle["asymmetric"] = True
    if puzzle.get("asymmetric") is True and symmetric(puzzle):
        del puzzle["asymmetric"]


def broken(puzzle):
    """The orphan cells of an in-scope puzzle, else []."""
    if not in_scope(puzzle):
        return []
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return lopsided(puzzle, white_of(puzzle["entries"], cols, rows), cols, rows)


def held(puzzle):
    """The reason the burn must not send this puzzle to the model, else None."""
    bad = broken(puzzle)
    if not bad or pinned(puzzle):
        return None
    return HELD.format(n=len(bad), x=bad[0][0], y=bad[0][1])


def enum_total(entry):
    text = (entry.get("clue") or {}).get("enumeration") or ""
    nums = [int(n) for n in re.findall(r"\d+", text)]
    return sum(nums) if nums else None


def numbering(white, cols, rows):
    """{(x, y): (number, starts across, starts down)} for a blocked grid: numbers in reading order."""
    out, n = {}, 0
    for y in range(rows):
        for x in range(cols):
            if (x, y) not in white:
                continue
            a = (x - 1, y) not in white and (x + 1, y) in white
            d = (x, y - 1) not in white and (x, y + 1) in white
            if a or d:
                n += 1
                out[(x, y)] = (n, a, d)
    return out


def relight(entries, white, cols, rows):
    """(entries re-read off `white`, None), or (None, why) when a light changes in a way no clue vouches for: a number
    moves, a light has no clue, a printed count breaks, or work stored on a light would be left wrong."""
    nums = numbering(white, cols, rows)
    out, seen = [], set()
    for e in entries:
        x, y = e["position"]["x"], e["position"]["y"]
        across = e["direction"] == "across"
        dx, dy = (1, 0) if across else (0, 1)
        if (x, y) not in white:
            return None, f"{e['number']}-{e['direction']} lost its first cell"
        while (x - dx, y - dy) in white:
            x, y = x - dx, y - dy
        n = 0
        while (x + dx * n, y + dy * n) in white:
            n += 1
        start = nums.get((x, y))
        if n < 2 or start is None or start[0] != e["number"] or not start[1 if across else 2]:
            return None, f"{e['number']}-{e['direction']} no longer starts at its number"
        total = enum_total(e)
        if total is not None and total != n:
            return None, f"{e['number']}-{e['direction']} is printed ({total}) but its light is {n}"
        if (x, y, n) != (e["position"]["x"], e["position"]["y"], e["length"]) and (set(e) - LIGHT_KEYS):
            return None, f"{e['number']}-{e['direction']} changes and holds {sorted(set(e) - LIGHT_KEYS)}"
        seen.add((x, y, e["direction"]))
        out.append(dict(e, position={"x": x, "y": y}, length=n))
    for (x, y), (_, a, d) in nums.items():
        if (a and (x, y, "across") not in seen) or (d and (x, y, "down") not in seen):
            return None, f"a light starts at x={x} y={y} that no clue names"
    return out, None


def mend(puzzle):
    """(corrected puzzle, None) when the symmetric completion is the one correction the stored evidence allows, else
    (None, why not). The puzzle is not changed."""
    bad = broken(puzzle)
    if not bad:
        return None, "its grid is half-turn symmetric or not held to it"
    if puzzle.get("numberedParts"):
        return None, "its grid is several diagrams, each numbered on its own"
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    entries = puzzle["entries"]
    if not all(isinstance(e.get("number"), int) for e in entries):
        return None, "a light has no number"
    white = white_of(entries, cols, rows)
    if any(c[0] >= cols or c[1] >= rows for e in entries for c in cells(e)):
        return None, "a light runs off the grid"
    # the stored numbering must be the grid's own, or the numbers prove nothing
    own = numbering(white, cols, rows)
    if any(own.get((e["position"]["x"], e["position"]["y"]), (None,))[0] != e["number"] for e in entries):
        return None, "the stored numbering is not the grid's own"
    fuller = white | {(cols - 1 - x, rows - 1 - y) for x, y in bad}
    new, why = relight(entries, fuller, cols, rows)
    if new is None:
        return None, f"completing it: {why}"
    _, other = relight(entries, white - set(bad), cols, rows)
    if other is None:
        return None, "blackening the cells instead is as good"
    if not [1 for e, n in zip(entries, new) if (e["position"], e["length"]) != (n["position"], n["length"])]:
        return None, "no light changes"
    return dict(puzzle, entries=new), None


def pinned(puzzle):
    """Whether the print itself proves this grid, lopsided or not: the stored numbers are the grid's own, every
    light is clued, and every light is as long as its printed count (a bare "See N" tail that prints none is
    covered by the head's count, which sums the head and its tails). A cell lost or gained by the scan shortens, splits or joins a light.
    A count filled from the grid (`countFrom: grid`) proves nothing."""
    from clue_text import SEE_NUMBER, SEE_WORD, see_number, see_numeral, see_one

    bare_see = re.compile(rf"\(?\s*{SEE_WORD}\s*({SEE_NUMBER}|[lI])\s*(across|down|ac|dn|a|d)?\.?\s*\)?$", re.I)

    cols, rows, white = grid_of(puzzle)
    entries = puzzle["entries"]
    lights = [{k: e[k] for k in ("number", "direction", "position", "length")} for e in entries]
    if relight(lights, white, cols, rows)[0] != lights:
        return False

    def see(e):
        if enum_total(e) == e["length"]:  # "See 9 (3)" counts itself
            return None
        return bare_see.match(see_one(see_numeral((e.get("clue") or {}).get("text") or "")).strip())

    linked = {}  # (head number, direction) -> the letters its tails hold
    for tail in entries:
        ref = see(tail)
        if not ref:
            continue
        heads = [h for h in entries if h["number"] == see_number(ref[1]) and not see(h)
                 and h["direction"].startswith((ref[2] or "")[:1].lower()) and (enum_total(h) or 0) > h["length"]]
        if len(heads) != 1:
            return False
        key = (heads[0]["number"], heads[0]["direction"])
        linked[key] = linked.get(key, 0) + tail["length"]
    return all(see(e) or ((e.get("clue") or {}).get("countFrom") != "grid"
                          and enum_total(e) == e["length"] + linked.get((e["number"], e["direction"]), 0))
               for e in entries)


def main(argv):
    import shims
    import json_merge
    import puzzle_paths
    if len(argv) < 2 or argv[0] not in ("check", "mend"):
        print(__doc__, file=sys.stderr)
        return 2
    write = "--write" in argv
    for pid in [a for a in argv[1:] if not a.startswith("--")]:
        path = puzzle_paths.find(pid)
        if not path:
            continue
        puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
        if argv[0] == "check":
            why = held(puzzle)
            if why:
                print(why)
                return 1
            continue
        new, why = mend(puzzle)
        if new is None:
            print(f"{pid}\tleft\t{why}")
            continue
        diffs = [f"{e['number']}-{e['direction']} ({e['position']['x']},{e['position']['y']})x{e['length']} -> "
                 f"({n['position']['x']},{n['position']['y']})x{n['length']}"
                 for e, n in zip(puzzle["entries"], new["entries"])
                 if (e["position"], e["length"]) != (n["position"], n["length"])]
        print(f"{pid}\tmend\t{'; '.join(diffs)}")
        if write:
            json_merge.save_puzzle(path, new)
            shims.write_shim(Path(path), new)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
