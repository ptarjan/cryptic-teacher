"""The solution printed for a page whose starred answers clump letters in one square (open_grid.clumps, Listener 3527, "See You Later").

The print is the submitted diagram: one letter in each square, and in place of a clump the letter an unclued entry has there. So the letters
clumped are not in the grid. The note beside it lists them, under each such letter the answers that meet in its square with the part each
puts there in brackets: "B: 2 (TUSS)LE, 9 BL(OCK)." A filing keeps that list in `solutions.clumps`, and it is held against the grid on every
check (open_grid.clump_faults)."""
import re
from collections import Counter

KEY = "clumps"

#: One listed answer, "9 BL(OCK)": its clue's number, and the word with the letters it clumps in brackets. A bracket opened once too often
#: before the word, "(HA(SSOCK)", says nothing.
LINE = re.compile(r"(\d+)\s+([A-Z()]+\)[A-Z]*)")
PARTS = re.compile(r"\(?([A-Z]*)\(([A-Z]+)\)([A-Z]*)")
#: The answers of one square, after the letter the diagram has there.
GROUP = re.compile(rf"\b([A-Z]):\s*({LINE.pattern}(?:,\s*{LINE.pattern})*)")


def listed(note):
    """[[letter, ["2 (TUSS)LE", ...]], ...] the `note` beside a printed solution lists, in its order."""
    return [[m[1], [f"{number} {word}" for number, word in LINE.findall(m[2])]] for m in GROUP.finditer(note or "")]


def typed(readings):
    """The list that two or more of `readings` ({reader: [grid]}) have alike, no reader having another, or None."""
    lists = [listed(grids[0].get("note")) for grids in readings.values() if grids and grids[0].get("note")]
    return lists[0] if len(lists) > 1 and lists[0] and all(one == lists[0] for one in lists) else None


def less_one(part, squares):
    """What is left of `part` without one of its letters, where that is a run of letters of a square of `squares` and `part` itself is of none."""
    if any(part in held for held in squares):
        return set()
    return {cut for k in range(len(part)) for cut in [part[:k] + part[k + 1:]] if cut and any(cut in held for held in squares)}


def faults(puzzle, letters, lines, shown):
    """What is wrong with the list the file keeps of the print, {"listed": listed()'s, "misprint": the one line with a letter too many}:
    `letters` are the squares' full contents, `lines` [(line, the ways it reads, as open_grid.pieces_taken has them)] and `shown` the
    submitted diagram. Each listed answer is a starred line of its number, and takes the letters in brackets of one full square; the answers
    listed together meet in one square whose letter in the diagram is theirs; and the list has every starred line and every such square once."""
    kept = (puzzle.get("solutions") or {}).get(KEY)
    if not isinstance(kept, dict) or not kept.get("listed") or set(kept) - {"listed", "misprint"}:
        return [f"solutions.{KEY} holds the printed list of the clumped answers, and the one misprint in it"]
    many = {sq: part for sq, part in letters.items() if len(part) > 1}
    starred = [(item, found) for item, found in lines if (item["clue"].get("text") or "").lstrip().startswith("*")]
    out, used, squares, slips = [], Counter(), Counter(), 0
    for letter, answers in kept["listed"]:
        meet = {sq for sq in many if shown[sq] == letter}
        for said in answers:
            number, word = said.split(" ", 1)
            cut = PARTS.fullmatch(word)
            if not cut:
                out.append(f"{said} does not say which letters it clumps")
                continue
            before, part, after = cut.groups()
            wanted = {part}
            if said == kept.get("misprint"):
                slips += 1
                wanted = less_one(part, many.values())
            at = {(k, sq) for k, (item, found) in enumerate(starred) if item["label"] == number for way in found
                  for n, (sq, a, b) in enumerate(way) if sq in many and many[sq][a:b] in wanted
                  and item["solution"] == before + many[sq][a:b] + after and sum(d - c for _, c, d in way[:n]) == len(before)}
            if len({k for k, _ in at}) != 1:
                out.append(f"{said} is no starred answer held, with those letters in one square")
                continue
            used.update({k for k, _ in at})
            meet &= {sq for _, sq in at}
        if len(meet) != 1:
            out.append(f"the answers listed under {letter} do not meet in one square that shows it")
        squares.update(meet)
    if "misprint" in kept and slips != 1:
        out.append(f"{kept['misprint']}, named as the misprint, is not in the list once")
    if not out and (len(used) < len(starred) or set(used.values()) != {1}):
        out.append(f"it has {len(used)} of the {len(starred)} starred answers, each to be listed once")
    if not out and (set(squares) != set(many) or set(squares.values()) != {1}):
        out.append(f"it has {len(squares)} of the {len(many)} clumped squares, each to be listed once")
    return [f"solutions.{KEY}: {why}" for why in out]


def laid(puzzle, letters, shown):
    """({square: letters} of the solved page, or None; why not): `letters` are the print's, one a square, `shown` the submitted diagram
    worked out of the solve, and the print has to be that diagram. The full squares are then the solve's."""
    if off := [f"row {y + 1} column {x + 1} is {shown.get((x, y), 'nothing')}, and the print has {letters.get((x, y), 'nothing')}"
               for y, x in sorted((y, x) for x, y in set(letters) | set(shown)) if letters.get((x, y)) != shown.get((x, y))]:
        return None, f"the print is not the diagram the solve submits: {len(off)} squares, {'; '.join(off[:3])}"
    held = {(s["x"], s["y"]): s["holds"] for s in puzzle.get("fullSquares") or () if s.get("holds")}
    return {**letters, **held}, None
