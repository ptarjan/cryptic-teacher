#!/usr/bin/env python3
# Does every hinted puzzle show a difficulty band, or the reason it has none?
#
#     python3 tests/test_unrated_says_why.py
#
# A puzzle whose clues are printed with no light named (`offGrid`: most jigsaws, Listener 3398) was hinted and had no
# band, because difficulty.py read the entries' own clues alone. The same clues must measure the same wherever they are
# kept. Definition, number and running-text puzzles are left without a band on purpose, and say so
# (puzzle_style.UNRATED). The last check reads the built index, when it has ratings, for any other hinted puzzle with none.
import _path  # puts tools/ on sys.path
import copy
import json
import os
import sys
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import annotation
import build_seo_pages as B
import difficulty as D
import page_puzzle
import puzzle_style as ps
from _check import detailed_below as check, fails

RANK = D.ranks()


def real(pid):
    return annotation.view_puzzle(json.loads(Path(f"tools/fixtures/{pid}.json").read_text(encoding="utf-8")))


def loosened(puz, named):
    """The puzzle with each clue printed beside the grid and no light named; `named`: its entry says which line it takes."""
    puz = copy.deepcopy(puz)
    puz["offGrid"] = []
    for k, e in enumerate(puz["entries"], 1):
        puz["offGrid"].append({"clue": e["clue"], "solution": e["solution"],
                               **({"annotation": e.pop("annotation")} if "annotation" in e else {})})
        e["clue"] = {"lines": [k] if named else []}
    return puz


def rated(puz):
    parts = D.clue_parts(puz, RANK)
    return parts, D.rate(D.with_history(parts, None), bool(puz.get("bars")), D.load_baseline())


own = real("times-29329")
check("the sample has no linked answers, so each entry is one clue", not any(e.get("group") for e in own["entries"]))
parts, rating = rated(own)
check("the sample is rated with its clues in the grid", bool(rating) and parts["checking"] is not None, str(parts))
for named in (True, False):
    loose = loosened(own, named)
    how = "whose lights name their lines" if named else "whose lights name nothing"
    got, band = rated(loose)
    check(f"loose clues {how} measure as the same clues in the grid do", {**got, "checking": None} == {**parts, "checking": None},
          f"{got}\n{parts}")
    check(f"loose clues {how} have no crossing letters to measure", got["checking"] is None, str(got["checking"]))
    check(f"loose clues {how} get a band", bool(band) and band["band"] in [b for _, b in D.BANDS], str(band))
    check(f"loose clues {how} give each answer once",
          sorted(e["solution"] for _, e in D.answered(loose)) == sorted(e["solution"] for e in own["entries"]))
    check(f"loose clues {how} are as cryptic as they were", ps.style(loose) == ps.style(own))
    check(f"loose clues {how} need no reason", ps.unrated(loose) is None, str(ps.unrated(loose)))
    for item in loose["offGrid"]:
        item.pop("annotation", None)
    check(f"loose clues {how} and no hints get no band", rated(loose)[1] is None)

plain = real("listener-1")
check("a definition puzzle says so", ps.unrated(plain) == "plain" and ps.unrated(loosened(plain, True)) == "plain")
check("a puzzle whose wordplay sits in other clues says so, not that its clues are plain",
      ps.unrated({**plain, "wordplayElsewhere": True}) == "elsewhere")
check("a number puzzle says so", ps.unrated({**own, "numeric": True}) == "numbers")
running = {**copy.deepcopy(own), "offGrid": [{"clue": {"text": "One long text."}, "noAnswer": True}]}
for e in running["entries"]:
    e.pop("annotation", None)
    e["clue"] = {"lines": []}
check("a puzzle printed as one running text says so", ps.unrated(running) == "running" and rated(running)[1] is None)

row = {"id": "listener-1", "series": "listener", "number": 1, "date": "1930-04-02", "annotated": True, "difficulty": None}
for why, (label, said) in ps.UNRATED.items():
    pill = f'<span class="badge auto unrated" title="{B.esc(said)}">not rated: {label}</span>'
    check(f"the list says why ({why})", pill in B.hub_row({**row, "unrated": why}), B.hub_row({**row, "unrated": why}))
    facts = " ".join(page_puzzle.page_facts(own, page_puzzle.page_row({**row, "unrated": why})))
    check(f"the puzzle's page says why ({why})", B.esc(said) in facts and "/difficulty/#unrated" in facts, facts)
check("a band is never beside a reason", "not rated" not in B.hub_row({**row, "unrated": "plain", "difficulty": {"band": "Tough"}}))
check("the reason links to a place on /difficulty/",
      'id="unrated"' in Path("tools/difficulty_page.html").read_text(encoding="utf-8"))

# The corpus: every hinted puzzle, off the index a full reindex wrote (an index of a few puzzles holds no ratings).
index = Path("puzzles/index.json")
rows = [r for k in ("puzzles", "unlisted") for r in json.loads(index.read_text(encoding="utf-8")).get(k) or ()] if index.exists() else []
if any(r.get("difficulty") for r in rows):
    blank = [r["id"] for r in rows if r.get("annotated") and not r.get("difficulty") and not r.get("unrated")]
    check("every hinted puzzle has a band or a reason it has none", not blank, f"{len(blank)}: {' '.join(blank[:20])}")
    both = [r["id"] for r in rows if r.get("difficulty") and r.get("unrated")]
    check("no rated puzzle says it is not", not both, f"{len(both)}: {' '.join(both[:20])}")
sys.exit(1 if fails else 0)
