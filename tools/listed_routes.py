"""Squares exchanged between two lights of a page that lists each light's squares (`lightPaths` "listed"): rows of
tools/data/listed_route_wrong.json, each settled by what the finished diagram says.

In Listener 2688 the lists of 16 and 32 across have Mc and Me the wrong way round. Each square is still in two lists, so nothing shows
before the solve; after it, the two squares are the only ones of 143 where answers disagree. The clash alone cannot say which pair of
lists to mend, as the other two lights through those squares would do as well. What says it is the preamble's own promise of the
finished diagram, here "a quotation (together with its source)", which reads through both squares:

    {"listener-2688": {"routes": {"16-across": ["<as held before>", "<as it is>"], ...}, "words": "<the preamble's promise>",
                       "reads": "Ca-Da-...", "text": "<what those squares spell>", "seen": "<who worked it out, and when>"}}

mend() puts the lists right at every write, so a page typed again keeps them. faults() holds the row: two lights and no others, one name of
each list exchanged for the other's, two names that differ in one character; the reading goes from square to neighbouring square
through both; and once the puzzle is solved its squares spell it.

A page also misprints one number of one list (Listener 1443: 15 across prints 109 for 100). Its row has that one list and
`"misprint": true`, and is held to the same proof: the reading goes through both the number printed and the number meant."""
import json
import re
from functools import cache
from pathlib import Path

from groups import entry_id


@cache
def rows():
    return json.loads((Path(__file__).resolve().parent / "data" / "listed_route_wrong.json").read_text(encoding="utf-8"))


def _row(puzzle):
    """The puzzle's row, or None: only a page of lists is looked up."""
    return rows().get(puzzle.get("id")) if puzzle.get("lightPaths") == "listed" else None


def _where(puzzle):
    return {name: (x, y) for y, row in enumerate(puzzle.get("squareLabels") or []) for x, name in enumerate(row) if name}


def mend(puzzle):
    """Put the lists of squares of `puzzle` as its row has them, where they stand as the row says they were held."""
    row = _row(puzzle)
    at = _where(puzzle) if row else {}
    for e in puzzle.get("entries") or [] if row else ():
        was, now = row["routes"].get(entry_id(e), (None, None))
        if was and e.get("route") == was:
            e["route"], e["cells"] = now, [{"x": at[n][0], "y": at[n][1]} for n in names(now)]
            e["position"] = dict(e["cells"][0])
    return puzzle


def names(route):
    """The squares a list names, in order, whatever stands between them."""
    return re.findall(r"[A-Za-z0-9]+", route)


def alike(a, b):
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1


def changes(routes):
    """The (was, now) names each list of `routes` ({light: [was, now]}) changes, a set each; None for lists of two lengths."""
    return [{(a, b) for a, b in zip(names(was), names(now)) if a != b} if len(names(was)) == len(names(now)) else set()
            for was, now in routes.values()]


def misprinted(routes):
    """The two names, printed and meant, of the one list that `routes` mends, or None: not one list with one name changed for one
    alike but for one character."""
    moves = changes(routes)
    if len(moves) != 1 or len(moves[0]) != 1:
        return None
    a, b = next(iter(moves[0]))
    return (a, b) if alike(a, b) else None


def exchanged(routes):
    """The two names that the lists `routes` ({light: [was, now]}) exchange, or None: not two lists with one name of each changed for
    the other's, alike but for one character."""
    moves = changes(routes)
    if len(moves) != 2 or any(len(m) != 1 for m in moves):
        return None
    (a, b), (c, d) = (next(iter(m)) for m in moves)
    return (a, b) if (a, b) == (d, c) and alike(a, b) else None


def faults(puzzle, row=None):
    """What is wrong with the puzzle's row, or with its lists by it: [] for one with no row."""
    row = row or _row(puzzle)
    if not row:
        return []
    at, lists = _where(puzzle), {entry_id(e): e.get("route") for e in puzzle.get("entries") or []}
    out = [f"{light}: its list of squares is {lists.get(light)}, and listed_route_wrong has {now}"
           for light, (_, now) in row["routes"].items() if lists.get(light) != now]
    swap, path = (misprinted if row.get("misprint") else exchanged)(row["routes"]), row["reads"].split("-")
    if not swap:
        out.append("listed_route_wrong: a row exchanges one square between two lights' lists, or with `misprint` changes one square of "
                   "one list, their names alike but for one character")
    if row["words"] not in " ".join(str(puzzle.get("preamble") or "").split()):
        out.append("listed_route_wrong: its `words` are not in the preamble")
    text = "".join(ch for ch in row["text"].upper() if ch.isalpha())
    if not set(path) <= set(at) or len(set(path)) != len(text) or len(path) != len(text) or not set(swap or ()) <= set(path) or any(
            max(abs(at[a][0] - at[b][0]), abs(at[a][1] - at[b][1])) != 1 for a, b in zip(path, path[1:])):
        out.append("listed_route_wrong: `reads` goes from square to neighbouring square, through both the squares named, a letter each")
        return out
    held = {(c["x"], c["y"]): ch for e in puzzle.get("entries") or [] if len(e.get("solution") or "") == len(e.get("cells") or ())
            for c, ch in zip(e["cells"], e["solution"])}
    if wrong := [n for n, ch in zip(path, text) if held.get(at[n], ch) != ch]:
        out.append(f"listed_route_wrong: the diagram does not read {row['text']} at {', '.join(wrong)}")
    return out


def advice(puzzle, clashes):
    """What a refused fill is told where two squares alone disagree (`clashes`: {square: {light: letter}}) and exchanging their names between
    two lists mends both: [] for any other fill."""
    names = {at: name for name, at in _where(puzzle).items()}
    if puzzle.get("lightPaths") != "listed" or len(clashes) != 2 or any(len(set(v.values())) != 2 or len(v) != 2 for v in clashes.values()):
        return []
    (a, there), (b, here) = clashes.items()
    if set(there.values()) != set(here.values()):
        return []
    pairs = [f"{i} and {j}" for i, ch in there.items() for j, other in here.items() if ch != other]
    return [f"Only {names[a]} and {names[b]} disagree, and exchanging the two in the lists of {' or of '.join(pairs)} mends both: a slip in the lists of "
            f"squares, not in an answer, if every clue is sure. Say what the finished diagram reads through them, by the preamble; a person files a "
            f"row of tools/data/listed_route_wrong.json."]
