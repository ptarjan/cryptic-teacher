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



def misread(printed, answer, crossings):
    """The fill `answer` over the scan's `printed`, crossed by the down lights `crossings` ({cell: word})."""
    def entry(n, direction, x, word, solution):
        return {"number": n, "direction": direction, "length": len(word), "solution": solution,
                "position": {"x": x, "y": 0}, "clue": {"text": "x"}}
    p = {"id": "times-99999", "source": {"retrievedFrom": "newspaper"},
         "solutions": {"model": "test", "printed": {"1-across": printed}},
         "entries": [entry(1, "across", 0, printed, printed)]
         + [entry(i + 1, "down", i, w, "") for i, w in crossings.items()]}
    why = f"the wordplay builds {answer}; the scan's {printed} is a misread of the blurred word"
    return run(p, {"1-across": {"answer": answer, "definition": "x", "answerTypo": [answer, why]},
                   **{f"{i + 1}-down": {"answer": w, "definition": "x"} for i, w in crossings.items()}})


typos, problems = misread("HANOI", "MAHDI", {0: "MET", 2: "HEN", 4: "INK"})
check("a three-letter misread two crossings contradict is accepted", problems == [] and list(typos) == ["1-across"])
typos, problems = misread("ARAKING", "DRIVING", {1: "RED", 3: "VAT", 5: "NIL"})
check("so is one a single crossing contradicts with most letters kept", problems == [] and list(typos) == ["1-across"])
typos, problems = misread("REEMERGE", "REELECTS", {1: "EEL", 3: "LAD", 4: "EAT"})
check("so is one a single crossing contradicts with exactly half the letters kept (telegraph-12484)",
      problems == [] and list(typos) == ["1-across"])
typos, problems = misread("HANOI", "MAHDI", {4: "INK"})
check("a three-letter change no crossing asks for is refused", not typos and any("at most 2" in x for x in problems))
typos, problems = misread("HANOI", "MAHDI", {0: "MET", 2: "NET", 4: "INK"})
check("nor may a crossing hold another letter", not typos and problems != [])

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

# An unsolved grid prints nothing: the typo to correct is a cached write-up's.
import corroborate as C


def unsolved():
    """COPE across over a free DIG across; no key, no model solve yet."""
    def entry(n, y, length):
        return {"number": n, "direction": "across", "length": length, "position": {"x": 0, "y": y},
                "clue": {"text": "x"}}
    return {"id": "independent-99999", "source": {"retrievedFrom": "newspaper"}, "solutions": {"origin": "unsolved"},
            "entries": [entry(1, 0, 4), entry(2, 2, 3), entry(3, 4, 3)]}


def blog(first="COPE"):
    rec = C.Record("fifteensquared", "blog", answers={(1, "across"): first, (2, "across"): "DIG", (3, "across"): "EAT"})
    return [lambda puzzle: [rec]]


def blog_run(raw, first="COPE"):
    p = unsolved()
    answers, _ = S.split_fill(raw)
    return S.answer_typos(p, raw, answers, blog(first)), p, answers


raw = {"1-across": {"answer": "DOPE", "definition": "drug", "answerTypo": ["DOPE", WHY]},
       "2-across": {"answer": "DIG", "definition": "x"}, "3-across": {"answer": "EAT", "definition": "x"}}
(typos, problems), p, answers = blog_run(raw)
check("a blog's typo on an unsolved grid is accepted as [blog's, corrected, evidence]",
      problems == [] and typos == {"1-across": ("COPE", "DOPE", WHY)})
check("the fill's answer then passes the blog check", S.check_sources(p, answers, blog(), typos) == [])
check("and without the accepted typo the blog still refuses it", S.check_sources(p, answers, blog()) != [])

p = {**unsolved(), "solutions": {"model": "test", "printed": {"1-across": "DOPE"}}}
p["entries"][0]["solution"] = "DOPE"
typos, problems = S.answer_typos(p, raw, answers, blog())
check("a printed answer a blog mistypes (independent-6725 CREOLISE) is claimed against the blog",
      problems == [] and typos == {"1-across": ("COPE", "DOPE", WHY)}
      and S.check_sources(p, answers, blog(), typos) == [] and S.check_printed(p, answers, typos) == [])
check("and where the blog agrees there is nothing to file", S.answer_typos(p, raw, answers, blog("DOPE")) == ({}, []))

(typos, problems), _, _ = blog_run({**raw, "1-across": {**raw["1-across"], "answerTypo": ["DOPE", "OCR misread"]}})
check("the evidence floor holds for a blog's typo", not typos and any("40 characters" in x for x in problems))

(typos, problems), _, _ = blog_run({**raw, "1-across": {"answer": "MALE", "definition": "x", "answerTypo": ["MALE", WHY]}})
check("more than a slip from the blog's answer is refused", not typos and any("at most 2" in x for x in problems))

(typos, problems), _, _ = blog_run(raw, first="DOPE")
check("a blog that agrees has no typo to file", not typos and problems)

raise SystemExit(1 if fails else 0)
