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

# The misprint is the write-up's: its correction is credited to the write-up, never listed as the paper's.
def post(origin):
    rec = C.Record("fifteensquared", origin, "https://example.org/post", answers={(1, "across"): "COPE"})
    return [lambda puzzle: [rec]]


filed = {"1-across": ("COPE", "DOPE", WHY)}
check("a write-up's misprint corrected on an unsolved grid is the write-up's, not printed",
      S.credit_typos(unsolved(), {}, {}, filed, post("fifteensquared"))
      == ({}, {"1-across": "fifteensquared"}, "https://example.org/post"))
check("a misprint of the paper's takes its correction among the printed",
      S.credit_typos(unsolved(), {"1-across": "COPE"}, {}, filed, post("fifteensquared"))
      == ({"1-across": "DOPE"}, {}, None))
check("with no write-up to name it is not listed as printed", S.credit_typos(unsolved(), {}, {}, filed, []) == ({}, {}, None))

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

# --- a scan's misread too big to file as a typo, contradicted by a crossing: set aside, the light left blank ---
import provenance


def light(n, direction, x, y, word):
    return {"number": n, "direction": direction, "length": len(word), "solution": word,
            "position": {"x": x, "y": y}, "clue": {"text": "x"}}


def held_wrong(words, crossers=None, **solutions):
    """Across lights at rows 0, 4, 8..., each a scan's (printed, fill's) pair of `words`, crossed by a down light at
    its letter `crossers[i]` (default: the first they differ at), the down word the fill's alone; six more lights
    elsewhere. (puzzle, fill)."""
    printed, entries, fill = {}, [], {}
    for i, (was, now) in enumerate(words):
        x = next(k for k, (a, b) in enumerate(zip(was, now)) if a != b) if crossers is None else crossers[i]
        y = 4 * i
        entries += [light(2 * i + 1, "across", 0, y, was), {**light(2 * i + 2, "down", x, y, now[x] + "AT"), "solution": ""}]
        printed[f"{2 * i + 1}-across"] = was
        why = f"the wordplay builds {now}; the scan's {was} is a misread of the blurred word"
        fill[f"{2 * i + 1}-across"] = {"answer": now, "definition": "x", "answerTypo": [now, why]}
        fill[f"{2 * i + 2}-down"] = {"answer": now[x] + "AT", "definition": "x"}
    for n in range(90, 96):
        entries.append({**light(n, "across", 0, n - 78, "DIG"), "solution": ""})
        fill[f"{n}-across"] = {"answer": "DIG", "definition": "x"}
    return ({"id": "times-99999", "dimensions": {"cols": 20, "rows": 20}, "source": {"retrievedFrom": "newspaper"},
             "solutions": {"model": "test", "printed": printed, **solutions}, "entries": entries}, fill)


def run_aside(p, raw):
    answers, _ = S.split_fill(raw)
    aside = S.set_aside_lights(p)
    typos, problems = S.answer_typos(p, raw, answers, aside=aside)
    return typos, aside, problems + S.check_printed(p, answers, [*typos, *aside])


# The answers that each withdrew a whole solve on 2026-12-24.
for was, now in (("HOOT", "REST"), ("PULA", "MICA"), ("FRAU", "JEHU"), ("MONA", "ARNE"), ("KIND", "KNOT"),
                 ("DANE", "BALI"), ("BRED", "TIES"), ("DELIMIT", "ASPIRIN")):
    typos, aside, problems = run_aside(*held_wrong([(was, now)]))
    check(f"{was} read for {now} is set aside, not filed either way",
          (typos, aside, problems) == ({}, {"1-across": was}, []))

p, raw = held_wrong([("KIND", "KNOT")])
answers, _ = S.split_fill(raw)
check("a caller with no lights to leave blank is refused as before",
      any("at most 2" in x for x in S.answer_typos(p, raw, answers)[1]))
aside = {}
got = S.fill_problems(p, answers, {}, claims=raw, aside=aside)
check("the shared checks set it aside too, asking the fill for no printed word there",
      aside == {"1-across": "KIND"} and got[5] == {}
      and not any("the paper printed" in x or "answerTypo" in x for x in got[2]))

typos, aside, problems = run_aside(*held_wrong([("KIND", "KNOT")], crossers=[0]))
check("a held answer no crossing contradicts is still refused",
      aside == {} and any("at most 2" in x for x in problems) and any("the paper printed KIND" in x for x in problems))

typos, aside, problems = run_aside(*held_wrong([("KIND", "KNOT"), ("DANE", "BALI")]))
check("two misreads each contradicted by an answer the fill files are both set aside",
      problems == [] and aside == {"1-across": "KIND", "3-across": "DANE"})

typos, aside, problems = run_aside(*held_wrong([("KIND", "KNOT"), ("DANE", "BALI"), ("BRED", "TIES")]))
check("more than two is a grid read wrong: none is set aside",
      aside == {} and sum("at most 2" in x for x in problems) == 3)


def only_each_other():
    """KIND across and AXLE down from its second letter, both misread, nothing else crossing either."""
    p, raw = held_wrong([("KIND", "KNOT")])
    p["entries"][1] = light(2, "down", 1, 0, "AXLE")
    p["solutions"]["printed"]["2-down"] = "AXLE"
    raw["2-down"] = {"answer": "NOTE", "definition": "x", "answerTypo": ["NOTE", WHY]}
    return p, raw


typos, aside, problems = run_aside(*only_each_other())
check("two set-aside words are no evidence against each other", aside == {} and problems)

for name, detail in (("a hand-read answer", {"hand": {"1-across": "2026-12-01"}}),
                     ("a write-up's answer", {"blog": "fifteensquared"})):
    typos, aside, problems = run_aside(*held_wrong([("KIND", "KNOT")], **detail))
    check(f"{name} is never set aside", aside == {} and problems)

p, raw = held_wrong([("KIND", "KNOT")])
raw["1-across"]["answerTypo"] = ["KNOT", "OCR misread"]
typos, aside, problems = run_aside(p, raw)
check("nor is one claimed on no evidence", aside == {} and problems)

# Set aside once, the light stays blank whatever a later fill says of it.
p, raw = held_wrong([("KIND", "KNOT")], setAside={"1-across": "KIND"})
p["entries"][0]["solution"] = ""
del p["solutions"]["printed"]["1-across"]
check("a blank set-aside light is known", S.set_aside_lights(p) == {"1-across": "KIND"})
typos, aside, problems = run_aside(p, raw)
check("and a later fill's claim on it is not judged", (typos, aside, problems) == ({}, {"1-across": "KIND"}, []))
p["entries"][0]["solution"] = "KNOT"
check("until a hint has answered it", S.set_aside_lights(p) == {})
check("the validator refuses the misread back in its light",
      any("setAside" in f for f in provenance.check_answer_detail(
          {**p, "entries": [{**p["entries"][0], "solution": "KIND"}, *p["entries"][1:]]})))
check("and passes the light answered otherwise", not any("setAside" in f for f in provenance.check_answer_detail(p)))

# A correction on file already (ftcryptic-153's REST, filed by hand off the print) is repeated, not judged again.
p, raw = held_wrong([("KIND", "KNOT")])
p["entries"][0]["solution"] = p["solutions"]["printed"]["1-across"] = "KNOT"
of_puzzle = S.sharded_table.of_puzzle
S.sharded_table.of_puzzle = lambda *a, **k: {"times-99999/1-across": ["KIND", "KNOT", WHY]}
try:
    typos, aside, problems = run_aside(p, raw)
finally:
    S.sharded_table.of_puzzle = of_puzzle
check("a filed correction of any length passes when repeated",
      problems == [] and aside == {} and typos == {"1-across": ("KIND", "KNOT", WHY)})

check("the check note says why each light is blank",
      S.blank_note(["24-across", "3-down"], {"3-down": "BRED"})
      == ", 24-across left blank (its definition is mid-clue), 3-down left blank (the scan's answer is misread)")

raise SystemExit(1 if fails else 0)
