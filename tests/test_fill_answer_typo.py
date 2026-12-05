#!/usr/bin/env python3
# A solver's fill may correct a held answer read wrong off a scan.
#
#     python3 tests/test_fill_answer_typo.py
#
# apply_solution.answer_typos judges a fill entry's `answerTypo` with the same
# judge as an annotation's (answer_typo.judge); check_printed lets that one
# printed answer differ. Nothing here writes a table or a puzzle file.
import _path  # puts tools/ on sys.path
import apply_solution as S
import fetch_puzzle as F

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


WHY = "the clue's wordplay builds DOPE (drug); the scan prints COPE, a misread D"


def puzzle(source="newspaper"):
    """COPE across, crossed at its first letter by a blank down light; a model's
    solve around the printed COPE."""
    def entry(n, direction, length, solution):
        return {"number": n, "direction": direction, "length": length, "solution": solution,
                "position": {"x": 0, "y": 0}, "clue": {"text": "x"}}
    return {"id": "times-99999", "source": {"retrievedFrom": source},
            "solutions": {"model": "test", "printed": {"1-across": "COPE"}},
            "entries": [entry(1, "across", 4, "COPE"), entry(1, "down", 3, "")]}


def fill(across="DOPE", down="DIG", typo=("DOPE", WHY), **extra):
    value = {"answer": across, "definition": "drug"}
    if typo:
        value["answerTypo"] = typo if isinstance(typo, str) else list(typo)
    return {"1-across": {**value, **extra}, "1-down": {"answer": down, "definition": "x"}}


def run(p, raw):
    answers, _ = S.split_fill(raw)
    typos, problems = S.answer_typos(p, raw, answers)
    return typos, problems + S.check_printed(p, answers, typos)


typos, problems = run(puzzle(), fill())
check("a one-letter misread corrected in the fill is accepted", problems == [] and list(typos) == ["1-across"])
check("its row is [printed, corrected, evidence]", typos["1-across"] == ("COPE", "DOPE", WHY))

before = dict(F.SOURCE_ANSWER_WRONG)
p = puzzle()
S.file_typos(p, typos)
check("filing puts the corrected letters in the grid", p["entries"][0]["solution"] == "DOPE")
check("and the row in this process's table", F.SOURCE_ANSWER_WRONG[("times-99999", "1-across")][:2] == ("COPE", "DOPE"))
F.SOURCE_ANSWER_WRONG.clear()
F.SOURCE_ANSWER_WRONG.update(before)

typos, problems = run(puzzle(), fill(typo=()))
check("the corrected answer without answerTypo is refused as before",
      not typos and any("the paper printed COPE" in x for x in problems))

typos, problems = run(puzzle(), fill(across="COPE"))
check("an answerTypo whose answer is not the correction is refused",
      not typos and any("not its answerTypo's DOPE" in x for x in problems))

typos, problems = run(puzzle(), fill(across="MALE", typo=("MALE", WHY)))
check("a rewrite of more than a slip is refused", not typos and any("at most 2" in x for x in problems))

typos, problems = run(puzzle(), fill(down="CAT"))
check("a correction the fill's blank crossing contradicts is refused",
      not typos and any("crossing 1-down has C there" in x for x in problems))

typos, problems = run(puzzle(), fill(typo=("DOPE", "OCR misread")))
check("evidence under 40 characters is refused", not typos and any("40 characters" in x for x in problems))

typos, problems = run(puzzle(), fill(typo="DOPE"))
check("a bare string is refused", not typos and any("must be" in x for x in problems))

typos, problems = run(puzzle("blog"), fill())
check("a source that is not a scan is refused", not typos and any("misread off a scan" in x for x in problems))

check("a fill that keeps the printed answer is untouched",
      run(puzzle(), {"1-across": {"answer": "COPE", "definition": "drug"},
                     "1-down": {"answer": "CAT", "definition": "x"}})[1] == [])

def stored_down(letters):
    """The same puzzle after an earlier model fill gave the crossing light `letters` (not printed)."""
    p = puzzle()
    p["entries"][1]["solution"] = letters
    return p


typos, problems = run(stored_down("CAT"), fill(down="DIG"))
check("a crossing light held from an earlier model fill is judged by the new fill's letters",
      problems == [] and list(typos) == ["1-across"])

typos, problems = run(stored_down("DIG"), fill(down="CAT"))
check("a new fill that contradicts the correction is refused even when the stored light agrees",
      not typos and any("crossing 1-down has C there" in x for x in problems))

p = stored_down("CAT")
p["solutions"]["printed"]["1-down"] = "CAT"
typos, problems = run(p, fill(down="DIG"))
check("a crossing light the paper printed keeps its printed letters",
      not typos and any("crossing 1-down has C there" in x for x in problems))

raise SystemExit(1 if fails else 0)
