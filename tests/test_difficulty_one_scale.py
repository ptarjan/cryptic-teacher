#!/usr/bin/env python3
# Is every paper scored by the same function on the same scale?
#
#     python3 tests/test_difficulty_one_scale.py
#
# Two identical puzzles under different series ids must measure identically, and
# no function that measures or rates a puzzle may name a series. (The Times'
# SNITCH ranges and comment blend are data only the Times has, and live outside
# these functions; the blend is restandardised onto the series' own clue index.)
import _path  # puts tools/ on sys.path
import inspect
import json
import os
import sys
import types
from unittest import mock
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import difficulty as D
from _check import detailed_below as check, fails

# An all-Latin grid: nothing here is in the lexicon.
RANK = {"THE": 1, "CAT": 2000, "DOG": 3000}


def puzzle(series, words):
    entries = [{"position": {"x": 0, "y": i}, "direction": "across", "length": len(w),
                "solution": w, "clue": {"text": f"Clue {i}", "separators": []}}
               for i, w in enumerate(words)]
    return {"id": f"{series}-1", "series": series, "entries": entries}


latin = ["AMOR", "VINCIT", "OMNIA", "FORTIS", "VERITAS"]
mixed = ["CAT", "DOG", "THE", "FORTIS", "VERITAS"]
common = ["CAT", "DOG", "THE", "CAT", "DOG"]
for label, words in (("an all-Latin grid", latin), ("a mixed grid", mixed)):
    got = {s: D.rarity(puzzle(s, words), RANK)
           for s in ("times", "sundaytimes", "cryptic", "listener", "x")}
    check(f"{label} has one rarity under every series", len(set(got.values())) == 1, str(got))
check("an unlisted majority is rarer than a common grid",
      D.rarity(puzzle("times", latin), RANK) > D.rarity(puzzle("times", common), RANK))

_lead = {"number": 22, "direction": "across", "solution": "INSO", "group": ["22-across", "5-down"],
         "clue": {"text": "Clue", "enumeration": "2,2,3,2"}}
_tail = {"number": 5, "direction": "down", "solution": "FARAS", "clue": {"text": "See 22"}}
_linked = {"id": "times-1", "series": "times", "entries": [_lead, _tail]}
check("a linked lead's answer is the whole joined answer",
      D.answer_words(_lead, _linked) == ("INSOFARAS", ["IN", "SO", "FAR", "AS"]), str(D.answer_words(_lead, _linked)))
check("a linked answer's later lights are continuations", D.continuation_ids(_linked) == {"5-down"})
check("a linked puzzle's rarity scores one answer, not two fragments",
      D.rarity(_linked, RANK) == D.rarity(puzzle("times", ["INSOFARAS"]), RANK))

measured = {"checking": 0.4, "rarity": 5.0, "device": 0.5, "clue_count": 28}
base = {k: {"mean": 0.0, "sd": 1.0} for k in measured} | {"index": {"mean": 0.0, "sd": 1.0}}
check("rate() takes no series", "series" not in inspect.signature(D.rate).parameters)
check("rate() is a pure function of the measurements",
      D.rate(measured, False, base) == D.rate(dict(measured), False, base))



def tripped(*a, **k):
    raise AssertionError("asked for the series, or the SNITCH")


class NoSeries(dict):
    """A puzzle (or its measurements) that raises when its series, or the id that holds it, is asked for."""
    def __getitem__(self, key):
        return tripped() if key in ("series", "id") else super().__getitem__(key)

    def get(self, key, default=None):
        return tripped() if key in ("series", "id") else super().get(key, default)

    def __contains__(self, key):
        return tripped() if key in ("series", "id") else super().__contains__(key)


def annotated(series, bars=False):
    """Five clues with hints, so that every component has something to measure."""
    puz = puzzle(series, ["CAT", "DOG", "THE", "FORTIS", "VERITAS"])
    for n, e in enumerate(puz["entries"], 1):
        e.update(number=n, annotation={"type": ["charade"], "definitions": [{"text": "Clue"}],
                                       "blocks": [{"clueFragment": "Clue", "gives": e["solution"]}]})
        e["clue"]["text"] += "?" if n % 2 else ""
    return {**puz, **({"bars": True} if bars else {})}


names = [n for n in vars(D) if "SNITCH" in n]
index = 0.4
CALLS = {
    "rarity": lambda p: D.rarity(p, RANK), "checking": D.checking, "device": D.device, "machinery": D.machinery,
    "question_marks": D.question_marks, "clue_count": D.clue_count,
    "reference": lambda p: [D.reference(c, p) for c in ("checking", "rarity")],
    "rate": lambda p: D.rate(NoSeries(measured), bool(p.get("bars")), base),
    "band_of": lambda p: D.band_of(index, NoSeries(base)), "banding": lambda p: D.banding(index, NoSeries(base)),
}
with mock.patch.multiple(D, **{n: tripped for n in names}):
    for name, call in CALLS.items():
        try:
            got = [call(NoSeries(annotated("times", bars))) for bars in (False, True)]
        except AssertionError as err:
            got = str(err)
        check(f"{name}() measures a puzzle without its series or the SNITCH", not isinstance(got, str), str(got))
    # These four look the puzzle's own blog facts or clue history up by its id: with none held, every paper measures the same.
    papers = [annotated(s) for s in ("times", "telegraph", "ftcryptic")]
    ctx = types.SimpleNamespace(rank=RANK, base=base, history={})
    for name, call in {"raw": lambda p: D.raw(p, ctx), "score": lambda p: D.score(p, ctx),
                       "clue_parts": lambda p: D.clue_parts(p, RANK), "definition_unrelated": D.definition_unrelated}.items():
        got = [json.dumps(call(p), sort_keys=True, default=str) for p in papers]
        check(f"{name}() is the same for every paper", len(set(got)) == 1, str(got))
sys.exit(1 if fails else 0)
