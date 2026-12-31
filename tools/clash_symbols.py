"""Squares where two answers clash, printed with a sign for the word that their letters there make up (Listener 3300, "Hangover").

The preamble has each clash "resolved symbolically" in its square. The printed solution draws a sign there, crossed swords, and the note
beside it lists the words that the signs stand for: IVRY is the end of MAR(RY) and then the middle of MISL(IV)E. So each word on the list
fills one such square, cut in two: one part in the across answer, the other in the down one, in either order.

The print says neither which word is in which square nor where it is cut. `settled` tries every way that fits the counts the clues print,
and takes one only when it is proved: fewer of its answers are missing from the word list (tools/data/lexicon.tsv) than of any other's,
those few are answers a person worked out from the clues (--altered, without steps), at most ONE_IN of the answers that meet a sign, and
with them known too, every other way still leaves two answers or more that are no word. `faults` holds a filed page to the form."""
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import full_squares
from groups import cells, entry_id

STATED = re.compile(r"\bClashes will be found in some squares and are to be resolved[\W_]+symbolically[\W_]+within the squares\b", re.I)
#: The list beside the printed solution: battles with their years, and what the squares show for them.
NOTED = re.compile(r"((?:[A-Z]{3,} \d{4}(?:/\d+)? ){2,})entered as symbolically\b")
SIGN = "*"
#: One answer in this many, of those that meet a sign, may be missing from the word list.
ONE_IN = 4


def stated(puzzle):
    return bool(STATED.search((puzzle or {}).get("preamble") or ""))


def noted(readings):
    """The words of the list two of `readings` ({reader: [grid]}) or more typed alike in a grid's `note`, or []."""
    typed = [m[1] for grids in readings.values()
             for m in [NOTED.search(" ".join(" ".join(g.get("note") or "" for g in grids).split()))] if m]
    return re.findall(r"[A-Z]+", next((words for words in typed if typed.count(words) > 1), ""))


@lru_cache(maxsize=1)
def lexicon():
    data = Path(__file__).resolve().parent / "data"
    return frozenset(line.split("\t")[0] for name in ("lexicon.tsv", "lexicon_extra.tsv")
                     for line in (data / name).read_text(encoding="utf-8").splitlines() if line and line[0] != "#")


def _count(entry):
    """How many letters the clue of `entry` prints for its answer, or None."""
    said = re.findall(r"\d+", (entry.get("clue") or {}).get("enumeration") or "")
    return sum(map(int, said)) if said else None


def _ways(lights, squares, names, unknown, most):
    """[(the answers `unknown` calls so, {square: (across part, down part)}, {square: name})] of every way to put `names`, one each, in
    `squares` that fits `lights` ([(entry id, whether across, its squares, their letters, its count)]) with at most `most` of those."""
    parts = [(name, *cut) for name in names for i in range(1, len(name)) for cut in ((name[:i], name[i:]), (name[i:], name[:i]))]
    out = []

    def spell(light, laid):
        _, across, path, letters, _ = light
        return ["".join(laid[at][not across]) if at in laid else None if ch == SIGN else ch for at, ch in zip(path, letters)]

    def lay(laid, named, off):
        if len(laid) == len(squares):
            out.append((off, dict(laid), dict(named)))
            return
        at = squares[len(laid)]
        for name, across, down in parts:
            if name in named.values():
                continue
            now, more, fits = {**laid, at: (across, down)}, list(off), True
            for light in lights:
                if at in light[2]:
                    got = spell(light, now)
                    size = sum(len(p) if p else 1 for p in got)
                    if light[4] and (size > light[4] or None not in got and size != light[4]):
                        fits = False
                        break
                    if None not in got and unknown("".join(got)):
                        more.append((light[0], "".join(got)))
            if fits and len(more) <= most:
                lay(now, {**named, at: name}, more)
    lay({}, {}, [])
    return out


def settled(puzzle, letters, names, vouched):
    """({entry id: its answer, cut a part a square where one has several letters}, {square: its name}, None) of the lights that meet a sign, from the `letters` {(x, y):
    what the print shows}, the `names` of the note and the answers a person worked out (`vouched`, {entry id: ANSWER}); ({}, {}, why)
    when no one way is proved, and ({}, {}, None) for a page of another kind."""
    if not stated(puzzle):
        return {}, {}, None
    squares = sorted((at for at, ch in letters.items() if ch == SIGN), key=lambda at: at[::-1])
    if not squares or len(names) != len(squares) or len(set(names)) != len(names):
        return {}, {}, f"{len(squares)} squares show a sign, and two readers typed alike a note of {len(names)} words for them (`note`)"
    lights = [(entry_id(e), e["direction"] == "across", path, [letters[at] for at in path], _count(e))
              for e in puzzle["entries"] for path in [cells(e)] if set(path) & set(squares)]
    if lone := [at for at in squares if sum(at in light[2] for light in lights) != 2]:
        return {}, {}, f"no two answers clash at {lone[0]}"
    if off := [lid for lid, _, path, _, count in lights if count and count < len(path)]:
        return {}, {}, f"{off[0]} meets a sign, and its clue counts fewer letters than its squares"
    if long := [entry_id(e) for e in puzzle["entries"] if (_count(e) or 0) > e["length"] and entry_id(e) not in {light[0] for light in lights}]:
        return {}, {}, f"{long[0]} meets no sign, and its clue counts more letters than its squares"
    most = len(lights) // ONE_IN
    if len(bare := [light[0] for light in lights if not light[4]]) > most:
        return {}, {}, f"{len(bare)} answers that meet a sign have no count to hold them to: {', '.join(bare)}"
    ways = sorted(_ways(lights, squares, names, lambda word: word not in lexicon(), most), key=lambda way: len(way[0]))
    if not ways:
        return {}, {}, f"no way to put the {len(names)} words in the squares leaves {len(lights) - most} of {len(lights)} answers in the word list"
    off, laid, named = ways[0]
    if len(ways) > 1 and len(ways[1][0]) == len(off):
        return {}, {}, f"two ways to put the words in the squares leave {len(off)} answers out of the word list"
    if own := [f"{lid} {word}" for lid, word in off if vouched.get(lid) != word]:
        return {}, {}, f"not in the word list, nor worked out from its clue in --altered: {', '.join(own)}"
    said = {word for _, word in off}
    near = [way for way in _ways(lights, squares, names, lambda word: word not in lexicon() and word not in said, 1) if way[1] != laid]
    if near:
        return {}, {}, f"another way to put the words in the squares leaves only {len(near[0][0])} answer out of the word list: {near[0][0]}"
    cut = {lid: [laid[at][not across] if at in laid else ch for at, ch in zip(path, shown)] for lid, across, path, shown, _ in lights}
    return {lid: ("" if all(len(p) == 1 for p in got) else "/").join(got) for lid, got in cut.items()}, named, None


def listed(puzzle, answers, names):
    """The `fullSquares` items of a page whose `answers` ({entry id: ANSWER, a cut one with its strokes}) settled gave."""
    held = defaultdict(list)
    for e in puzzle["entries"]:
        for at, part in zip(cells(e), answers[entry_id(e)].split("/") if "/" in answers[entry_id(e)] else answers[entry_id(e)]):
            held[at].append(part)
    return [{"x": x, "y": y, "holds": word} for (x, y), two in sorted(held.items(), key=lambda kv: kv[0][::-1])
            for word in ("".join(two), "".join(two[::-1])) if len(two) == 2 and word in names and len(word) > 2]


def faults(puzzle):
    """What is wrong with a solved page of this kind: a square that holds several letters holds the across part and the down part of one
    word, one after the other, and no two squares hold the same word."""
    if not stated(puzzle) or not puzzle.get("entries") or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    held, full = defaultdict(list), full_squares.listed(puzzle)
    for e in puzzle["entries"]:
        for at, part in zip(cells(e), full_squares.parts(e)):
            held[at].append(part)
    out = [f"({x}, {y}) holds {square.get('holds')}, and its two answers put {' and '.join(held[x, y]) or 'nothing'} there"
           for (x, y), square in full.items()
           if len(held[x, y]) != 2 or square.get("holds") not in ("".join(held[x, y]), "".join(held[x, y][::-1]))]
    names = [square.get("holds") for square in full.values()]
    if twice := sorted({str(name) for name in names if names.count(name) > 1}):
        out.append(f"{', '.join(twice)} in two squares, and each clash is a word of its own")
    return out if full else ["the preamble has answers clash in some squares, and none is listed"]
