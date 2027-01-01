#!/usr/bin/env python3
"""The order of the nightly's annotation queue (prereset_plan.nightly_annotate), and that no picker and no
count offers a numerical (puzzle_io.takes_no_hints)."""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import annotate_check
import prereset_plan
import progress
import puzzle_integrity
import puzzle_io
from _check import detailed_got as check, fails

TODAY = dt.date(2030, 6, 15)


def row(pid, date, **more):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": date, "annotated": False, "hasSolutions": True, **more}


rows = [row("cryptic-9002", "2030-06-14"),                      # fresh
        row("cryptic-9001", "2030-06-13"),                      # fresh: two days old
        row("cryptic-8000", "2001-01-01"),                      # its answers just landed
        row("cryptic-8001", "2029-01-01"),
        row("cryptic-8002", "2029-02-01", unannotated=3),
        row("cryptic-8003", "2029-03-01", unannotated=1),
        row("quiptic-1", "1999-11-23"),                         # a series' first puzzle
        row("metro-5000", "2020-01-01"),                        # priority series
        row("cryptic-8004", "2029-12-01", style="quick"),       # not a cryptic: last
        row("cryptic-8005", "2029-12-02", awaitsPreamble=True),
        row("cryptic-8006", "2029-12-03", hasSolutions=False),
        row("cryptic-8007", "2029-12-04", annotated=True),
        row("cryptic-8008", "2029-12-05"),                      # blocked
        row("listener-3776", "2030-06-14", numeric=True),       # a numerical: no hints, however new
        row("listener-1396", "2030-06-14", quotations=True)]    # a quotation quiz: none either

with tempfile.TemporaryDirectory() as sand:
    (Path(sand) / "puzzles").mkdir()
    (Path(sand) / "puzzles" / "index.json").write_text(json.dumps({"puzzles": rows}))
    os.chdir(sand)
    prereset_plan.small_series = lambda: []
    fresh, older, keyed = prereset_plan.nightly_annotate(99, {"cryptic-8008"}, {"cryptic-8000"}, today=TODAY)
    check("new arrivals and just-keyed puzzles, newest first",
          fresh == ["cryptic-9002", "cryptic-9001", "cryptic-8000"], fresh)
    check("priority, first puzzle, partly hinted (fewest missing), rest newest first, non-cryptic last",
          older == ["metro-5000", "quiptic-1", "cryptic-8003", "cryptic-8002", "cryptic-8001", "cryptic-8004"], older)
    check("only the old just-keyed ones are named as keyed", keyed == ["cryptic-8000"], keyed)
    _, capped, _ = prereset_plan.nightly_annotate(2, set(), set(), today=TODAY)
    check("the backlog is capped", len(capped) == 2, capped)
    os.chdir("/")

numerical = {"id": "listener-3776", "series": "listener", "numeric": True,
             "entries": [{"number": 1, "direction": "across", "length": 4, "position": {"x": 0, "y": 0},
                          "solution": "1024", "clue": {"text": "(N, 5)"}}]}
check("the burn parks it", prereset_plan.row_hold(numerical) == "numerical, parked", prereset_plan.row_hold(numerical))
check("--unhinted counts none of its clues", not annotate_check.unhinted(numerical), annotate_check.unhinted(numerical))
check("a run has nothing due on it, hinted or not", annotate_check.nothing_due(numerical))
words = {k: v for k, v in numerical.items() if k != "numeric"}
check("the same clue without `numeric` is owed a hint",
      annotate_check.unhinted(words) == {"1-across"} and not annotate_check.nothing_due(words),
      annotate_check.unhinted(words))
bare = {**numerical, "entries": [{**numerical["entries"][0], "clue": {"text": "(13)"}}]}
check("a bare number is a numerical's clue, so its puzzle is not done (Listener 1916)",
      not puzzle_io.puzzle_is_annotated(bare) and puzzle_io.puzzle_is_annotated({k: v for k, v in bare.items() if k != "numeric"}))

quiz = {**words, "quotations": True, "entries": [{**words["entries"][0], "solution": "ARMA", "clue": {"text": "\u2014\u2014 virumque cano."}}]}
check("the burn leaves a quotation quiz out", prereset_plan.row_hold(quiz) == "a quotation quiz, which takes no hints", prereset_plan.row_hold(quiz))
check("a quotation quiz owes no hint", annotate_check.nothing_due(quiz) and not annotate_check.unhinted(quiz))
check("and is complete without one, though no hint is shown for it",
      puzzle_io.hints_complete(quiz) and not puzzle_io.puzzle_is_annotated(quiz))
unmarked = {k: v for k, v in quiz.items() if k != "quotations"}
check("the same quotation unmarked is not complete", not puzzle_io.hints_complete(unmarked) and annotate_check.unhinted(unmarked) == {"1-across"})
solved = {"series": "listener", "hasSolutions": True, "annotated": False}
check("the progress page counts a quiz's and a number puzzle's row done, and no other unhinted row",
      progress.index_counts([{**solved, "quotations": True}, solved, {**solved, "numeric": True}]) == {"listener": [3, 3, 2]})
# A number puzzle whose clues are all loose lines leaves no clue waiting, and is still never annotated.
loose = {**numerical, "entries": [{**numerical["entries"][0], "clue": {"text": ""}}]}
check("a numerical with no clue to hint is not annotated, so it says answers only",
      not puzzle_io.unannotated_clues(loose) and not puzzle_io.puzzle_is_annotated(loose), puzzle_io.unannotated_clues(loose))
check("and is finished for the progress page once solved", puzzle_io.hints_complete(loose))
check("an unsolved one stays in the answers pile",
      progress.index_counts([{**solved, "hasSolutions": False, "numeric": True}]) == {"listener": [1, 0, 0]})


def quotation_flags(puzzle):
    flags = []
    puzzle_integrity.check_quotations(puzzle, flags)
    return [why for _, _, why in flags]


def reclued(text, **more):
    return {**quiz, "entries": quiz["entries"] + [{**quiz["entries"][0], "number": 2, "clue": {"text": text}, **more}]}


check("a dash, or the light's squares at the head of the quotation, is its gap",
      not quotation_flags(quiz) and not quotation_flags(reclued("virumque cano.", route="13, 3, 41, 30")), quotation_flags(quiz))


def one_of(count, text):
    """The quiz with `count` clues, the last of them `text`."""
    light = quiz["entries"][0]
    return {**quiz, "entries": [{**light, "number": n, **({"clue": {"text": text}} if n == count else {})} for n in range(1, count + 1)]}


DOTS = "'Only lightning beats it for the lace of \u2026 On parties'"
check("so are dots inside one quotation where the rest print dashes", not quotation_flags(one_of(10, DOTS)) and not quotation_flags(
    one_of(10, "the lace of . . . On parties")), quotation_flags(one_of(10, DOTS)))
for what, wrong in (("dots that open the quotation", one_of(10, "\u2026 and the lace on parties")), ("dots that close it", one_of(10, "the lace of...")),
                    ("dots in more than a tenth of the clues", one_of(9, DOTS))):
    got = quotation_flags(wrong)
    check(f"`quotations` finds no gap in {what}", len(got) == 1 and "shows no gap" in got[0], got)
for what, wrong, said in (("a clue with no gap", reclued("Limb in a mob of people"), "2-across shows no gap"),
                          ("a hinted clue", reclued("\u2014 cano", annotation={"wp": "x"}), "2-across has an annotation"),
                          ("a numerical", {**quiz, "numeric": True}, "beside numeric"),
                          ("a puzzle with no clues", {**quiz, "entries": []}, "no clue has words"),
                          ("a mark that is not true", {**quiz, "quotations": "Virgil"}, "true or absent")):
    got = quotation_flags(wrong)
    check(f"`quotations` is refused on {what}", len(got) == 1 and said in got[0], got)

sys.exit(1 if fails else 0)
