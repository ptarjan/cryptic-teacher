#!/usr/bin/env python3
"""An answer split over two clue lines (offGrid): "See 10" links to line 10, which is then one clue with the whole answer."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import groups
import puzzle_io
from validate_answers import check_every_clue_is_annotated
from validate_committed import check_line_groups
from _check import indented as check, fails


def line(label, text, word=None, heading=None):
    out = {"label": label, "clue": {"text": text}, **({"heading": heading} if heading else {})}
    if word:
        out.update(solution=word[::-1], alteration={"from": word, "steps": [{"op": "reversal"}]})
    return out


def refusals(puzzle):
    errors = []
    check_line_groups(puzzle, errors)
    return errors


pair = {"id": "x", "entries": [], "offGrid": [
    line("10", "Invention for keeping one's hair on?", "UPRIGHT", "Down"),
    line("11", "Anklets protect one's horse", "SHARKS"),
    line("32", "See 10", "STICK")]}

check("an unlinked pointer line is refused", any("3-offgrid" in e for e in refusals(pair)))
check("the pointer is linked to its one line", groups.link_pointed_lines(pair) == ["1-offgrid"]
      and pair["offGrid"][0]["group"] == ["1-offgrid", "3-offgrid"])
check("the linked pair passes", refusals(pair) == [])
check("the pointer line owes no hint of its own", [c for c, _ in groups.line_clues(pair)] == ["1-offgrid", "2-offgrid"])
whole = groups.line_entry(pair, "1-offgrid")
check("the leader reads as the whole answer", whole["solution"] == "THGIRPUKCITS" and whole["length"] == 12
      and whole["alteration"]["from"] == "UPRIGHT STICK" and "group" not in whole)
check("with a word break between the lines", whole["clue"]["separators"] == [{"at": 7, "mark": ","}])
check("the stored lines keep their own words", pair["offGrid"][0]["solution"] == "THGIRPU"
      and "separators" not in pair["offGrid"][0]["clue"])
held = copy.deepcopy(pair)
held["offGrid"][2]["annotation"] = {}
check("a hint on the pointer line is refused", any("1-offgrid" in e for e in refusals(held)))

both = {"id": "x", "entries": [], "offGrid": [
    line("10", "A clue across", "CAT", "Across"),
    line("10", "A clue down", "DOG", "Down"),
    line("32", "See 10", "RAT")]}
links, unclear = groups.pointed_lines(both)
check("a number under both lists is left unlinked and listed", links == {} and [c for c, _ in unclear] == ["3-offgrid"])
check("and is not refused", refusals(both) == [] and groups.link_pointed_lines(both) == [])
both["offGrid"][2]["clue"]["text"] = "See 10 down"
check("a direction settles it", groups.pointed_lines(both)[0] == {"2-offgrid": ["2-offgrid", "3-offgrid"]})

plain = {"id": "x", "entries": [], "offGrid": [line("1", "See 2 if confused about final parts", "CAT"), line("2", "Pet", "DOG")]}
check("an ordinary line is left as it was", groups.link_pointed_lines(plain) == [] and refusals(plain) == []
      and [c for c, _ in groups.line_clues(plain)] == ["1-offgrid", "2-offgrid"]
      and groups.line_entry(plain, "2-offgrid")["solution"] == "GOD")

noted = copy.deepcopy(pair)
del noted["offGrid"][0]["group"]
noted["offGrid"][0]["annotationWithheld"] = {"why": "half an answer"}
check("a line with a withheld note is left to whoever clears it", groups.link_pointed_lines(noted) == [] and refusals(noted) == [])

# Listener 1238: the clue's own label names both lines and each holds the whole answer, so they are not linked as halves.
twice = {"id": "x", "entries": [], "offGrid": [
    {**line("22R. & 26", "Negotiation as prayer ends"), "solution": "TREATY", "annotation": {"definition": "Negotiation"}},
    {**line("26", "See 22R."), "solution": "TREATY"}]}
check("a line that only points at a hinted line is not counted as missing a hint",
      puzzle_io.unannotated(twice) == [] and puzzle_io.puzzle_is_annotated(twice))
check("but is listed for a reader that sorts them itself", [c for c, _ in puzzle_io.unannotated(twice, every=True)] == ["2-offgrid"])
del twice["offGrid"][0]["annotation"]
check("with no hint on the line it points at, both are still waiting",
      [c for c, _ in puzzle_io.unannotated(twice)] == ["1-offgrid", "2-offgrid"])
twice["offGrid"][1]["clue"]["text"] = "See 22 if confused"
check("a clue that goes on after the pointer is owed one too", len(puzzle_io.unannotated(twice)) == 2)


# The same for a light's own clue (Listener 3213's 15-across "See 11ac"), in any paper.
def paper(text, hinted=("11-across",), **leader):
    def light(number, direction, words, **more):
        eid = f"{number}-{direction}"
        return {"number": number, "direction": direction, "length": 3, "position": {"x": 0, "y": number}, "clue": {"text": words},
                **({"annotation": {"definition": "x"}} if eid in hinted else {}), **more}
    lights = [light(11, "across", "Some clue", **leader), light(11, "down", "Another clue"), light(12, "down", "A third"),
              light(15, "across", text)]
    return {"id": "cryptic-1", "entries": lights}


def waiting(text, hinted=("11-across",), **leader):
    return "15-across" in [c for c, _ in puzzle_io.unannotated(paper(text, hinted, **leader))]


check("a light that only points at a hinted one is not missing a hint",
      not any(waiting(t) for t in ("See 11ac", "See 11 Across.", "See 11", "See 11 (3)", "(See 11 across)")))
check("... but waits while the one it names has none, or is not there",
      all(waiting(t) for t in ("See 11 down", "See 12", "See 40", "See 11 and 12")) and waiting("See 11ac", hinted=()))
check("one that names two hinted clues does not wait", not waiting("See 11 and 12 down", hinted=("11-across", "12-down")))
check("a part of a linked answer has its leader's hint", not waiting("See 12", group=["11-across", "12-down"]))
check("a light's clue that goes on after the pointer is owed a hint", waiting("See 11 if confused"))


def blanks(text, hinted):
    errors = []
    check_every_clue_is_annotated(paper(text, hinted)["entries"], errors, [])
    return errors[0].split(":")[0] if errors else ""


others = ("11-across", "11-down", "12-down")
check("the validator asks no hint of it either", blanks("See 11ac", others) == "" and blanks("Some fourth", others) == "15A"
      and blanks("See 11ac", others[1:]) == "11A,15A")
for text, points in (("See 7.", True), ("See 76u", True), ("See 8d and 30b", True), ("See 2 (6)", True), ("See 7up", False),
                     ("Sea 7", False), ("See", False), (None, False)):
    check(f"{text!r} {'only points' if points else 'does not only point'}", groups.points_on(text) is points)

sys.exit(1 if fails else 0)
