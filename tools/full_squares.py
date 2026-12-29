"""Squares that take more than one letter: a puzzle's `fullSquares` and an entry's `split`.

    "fullSquares": [{"x": 4, "y": 2, "holds": "AJ"}]

The setter meant it (the preamble says so: `preambleGrants` grants `fullSquares`), or the paper slipped and its own
two answers disagree there (`slip`: the source's words and the page they are on). `[]` is a preamble that says some
squares are full, on a puzzle not solved yet. `split` ("DO/U/B/LE") cuts an answer that puts several letters in one
square, a part a square.

Crossings are compared in apply_solution.check_fill, which asks faults() here; the rest of the rules are problems(),
asked of every write (puzzle_integrity.check_puzzle). A puzzle without the key gets nothing from this module.
"""
import re
from collections import Counter

import preamble_grants
import provenance
from groups import cells, entry_id

KEY = "fullSquares"


def listed(puzzle):
    """{(x, y): its item} of the squares the puzzle lists."""
    return {(s["x"], s["y"]): s for s in puzzle.get(KEY) or []}


def parts(entry):
    """The letters `entry`'s answer puts in each of its squares."""
    answer = entry.get("solution") or ""
    return entry["split"].split("/") if answer and entry.get("split") else list(answer)


def laid(puzzle, entry, raw, held):
    """What the answer `raw` puts in each square of `entry`: cut at its own strokes ("DO/U/B/LE") or as the file cuts
    that same answer, else a letter a square. `held` spells an answer as the puzzle holds it."""
    if KEY in puzzle and "/" in str(raw):
        return [held(p) for p in str(raw).split("/")]
    answer = held(raw)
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
            elif not part or Counter(part) - Counter(full[cell]["holds"]):
                out.append(f"cell {cell}: {light} puts {part or 'nothing'} there, and {KEY} says it holds "
                           f"{full[cell]['holds']}")
    return out


def _lights(puzzle):
    """{square: {light: its letters there, or None while it has no answer}}, the unclued lights included."""
    out = {}
    for e in puzzle.get("entries") or []:
        got = parts(e)
        for i, c in enumerate(cells(e)):
            out.setdefault(c, {})[entry_id(e)] = got[i] if i < len(got) else None
    for n, light in enumerate(puzzle.get("unclued") or [], 1):
        for i, c in enumerate(light.get("cells") or []):
            out.setdefault((c["x"], c["y"]), {})[f"unclued light {n}"] = (light.get("solution") or "")[i:i + 1] or None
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
    for e in entries:
        if "split" not in e:
            continue
        got = e["split"].split("/")
        if KEY not in puzzle:
            out.append(f"{entry_id(e)}: split, but the puzzle has no {KEY}")
        if "".join(got) != e.get("solution") or len(got) != e["length"] or not all(got) or max(map(len, got)) < 2:
            out.append(f"{entry_id(e)}: split {e['split']!r} is not {e.get('solution')} cut into its {e['length']} squares, "
                       f"one or more with several letters")
    if KEY not in puzzle:
        return out
    squares = puzzle[KEY]
    meant = [s for s in squares if "slip" not in s]
    grants = [g for g in puzzle.get("preambleGrants") or [] if preamble_grants.FULL_SQUARES in g["grants"]]
    if (meant or not squares) and not grants:
        out.append(f"{KEY}: no words of the preamble say a square takes several letters (preambleGrants), and no slip of "
                   f"the paper's is given")
    for want in {g["count"] for g in grants if "count" in g} if meant else ():
        if want != len(meant):
            out.append(f"{KEY}: {len(meant)} squares listed, the preamble says {want}")
    if not squares and entries and all(e.get("solution") for e in entries):
        out.append(f"{KEY}: [] is for a puzzle not solved yet; list the squares")
    if len(listed(puzzle)) != len(squares):
        out.append(f"{KEY}: a square is listed twice")
    held = _lights(puzzle)
    for cell, square in listed(puzzle).items():
        lights = held.get(cell)
        why = None
        if not lights:
            why = "no light covers it"
        elif "slip" in square:
            why = _slip_fault(puzzle, square, lights)
        if not why and lights and None not in lights.values():
            given = sum((Counter(p) for p in lights.values()), Counter())
            if len(set(lights.values())) == 1 and len(next(iter(lights.values()))) == 1:
                why = "nothing clashes or is split there"
            elif spare := Counter(square["holds"]) - given:
                why = f"no light uses its {''.join(sorted(spare))}"
        if why:
            out.append(f"{KEY}: ({cell[0]}, {cell[1]}) {square['holds']}: {why}")
    return out + faults(puzzle, {c: {k: p for k, p in v.items() if p and k.startswith("unclued")} for c, v in held.items()})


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
    granted = any(preamble_grants.FULL_SQUARES in g["grants"] for g in puzzle.get("preambleGrants") or [])
    if granted and KEY not in puzzle and not all(e.get("solution") for e in puzzle["entries"]):
        puzzle[KEY] = []
    elif not granted and puzzle.get(KEY) == []:
        del puzzle[KEY]
