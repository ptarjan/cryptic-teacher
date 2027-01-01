#!/usr/bin/env python3
# A clue that is not solved from the words printed at its number (`clue.reads`): in code (Listener 1503) or with its
# second part printed at another number (Listener 779). The print proves each reading, only a preamble read as saying so
# (`clueReads`) lets it stand, and the hints quote what the clue reads as while `text` stays as printed.
import copy

import _path  # puts tools/ on sys.path
import annotate_check
import annotation
import apply_solution
import clue_reads
import definitions
import groups
import preamble_grants
import puzzle_integrity
import puzzle_io
import puzzle_schema
import puzzle_tags
import solve_packet
import validate_annotations
from _check import want_got_args as check, fails

EXAMPLE = "Kate takes a liberty just like her"
check("the page's own example is what the code makes", "AEESHEATLRTLYIAIJKTSRTEKKBUE", clue_reads.encoded(EXAMPLE, "WARDEN"))
check("equal letters of the code word are read from the left", "ACBD", clue_reads.encoded("ABCD", "NN"))


def entry(n, text, solution, reads=None, tail=None, way="across"):
    clue = {"text": text, "enumeration": str(len(solution))}
    if reads:
        clue["reads"] = {"text": reads, **({"tailAt": tail} if tail else {})}
    return {"number": n, "direction": way, "position": {"x": 0, "y": n}, "length": len(solution), "clue": clue,
            "solution": solution}


def puzzle(entries, words="The clues are not as printed", **top):
    return {"id": "listener-1", "preamble": "The clues are not as printed.", "dimensions": {"cols": 9, "rows": 9},
            "preambleGrants": [{"grants": ["clueReads"], "words": words}], "entries": entries, **top}


CODED = puzzle([entry(1, "AEESH EATLR TLYIA IJKTS RTEKK BUE", "SHREWISH", EXAMPLE), entry(2, "Dance", "HULA")], clueCode="WARDEN")
CUT = puzzle([entry(1, "Old birch", "AAA", "Old man", "2-across"), entry(2, "Blue man", "BBB", "Blue cap", "3-across"),
              entry(3, "Silver cap", "CCC", "Silver birch", "1-across"), entry(4, "Medes", "OLLA", "Medley", "5-across"),
              entry(5, "Roley", "OVA", "Roes", "4-across"), entry(6, "Tight party", "TAUT")])


def said(held, change=None):
    p = copy.deepcopy(held)
    if change:
        change(p, p["entries"])
    return "; ".join(f"{i}: {why}" for i, why in clue_reads.problems(p))


def reads(n, **to):
    return lambda p, e: e[n]["clue"]["reads"].update(to)


check("a decoded clue stands", "", said(CODED))
check("halves that make a round stand, a cut inside a word too", "", said(CUT))
for what, held, change, want in (
        ("a clue decoded a letter wrong", CODED, reads(0, text=EXAMPLE.replace("Kate", "Cate")), "and the page prints"),
        ("another code word", CODED, lambda p, e: p.update(clueCode="GARDEN"), "and the page prints"),
        ("a reading with no code word", CODED, lambda p, e: p.pop("clueCode"), "neither the puzzle's clueCode"),
        ("a code word nothing is read by", CODED, lambda p, e: e[0]["clue"].pop("reads"), "but no clue `reads` out of it"),
        ("a preamble that says no such thing", CODED, lambda p, e: p.update(preambleGrants=[]), "as read in preambleGrants"),
        ("a half that is not at that number", CUT, reads(0, tailAt="3-across"), "is not the start of"),
        ("a clue's own number", CUT, reads(0, tailAt="1-across"), "is not another clue of its list"),
        ("a number in the other list", CUT, lambda p, e: e[1].update(direction="down"), "is not another clue of its list"),
        ("one half used twice", CUT, reads(1, text="Blue man", tailAt="2-across"), "is not another clue"),
        ("a half taken from a clue that keeps it", CUT, lambda p, e: e[1]["clue"].pop("reads"), "as if it kept it"),
        ("words of the print left over", CUT, reads(2, text="Silver irch"), "not all that is printed"),
        ("a line with no light", CUT, lambda p, e: p.update(offGrid=[{"clue": {"text": "a", "reads": {"text": "b"}}}]),
         "no grant says they are"),
        ("a second clue of one light", CUT,
         lambda p, e: e[0].update(alsoClued=[{"clue": {"text": "a", "reads": {"text": "b"}}}]), "only for a clue printed")):
    got = said(held, change)
    check(f"refused: {what}", True, want in got or got)

flags = []
puzzle_integrity.check_clue_sources({**CODED, "preambleGrants": []}, flags)
check("the write gate asks", ["SWAPPED"], [f[0] for f in flags])

# The hints quote what the clue reads as; the file keeps the print.
one = CODED["entries"][0]
check("the clue as it is solved", {"text": EXAMPLE, "enumeration": "8"}, annotation.as_read(one, CODED)["clue"])
check("what the file says of the print is not said of the reading", {"text": EXAMPLE, "enumeration": "8"}, clue_reads.clue_of(
    {"clue": {**one["clue"], "asPrinted": ["AEESH"], "italics": [{"at": 0, "length": 5}]}}))
check("the whole puzzle read so", [EXAMPLE, "Dance"], [e["clue"]["text"] for e in annotation.puzzle_as_read(CODED)["entries"]])
check("a clue with none is itself", True, annotation.as_read(CODED["entries"][1], CODED) is CODED["entries"][1])
hint = annotation.from_model({"def": "just like her", "wp": "cd([just like her])", "notes": {"just like her": "a Kate"}}, one, CODED)
check("a definition's place is in the reading", [{"text": "just like her", "at": EXAMPLE.index("just")}],
      [{k: d[k] for k in ("text", "at")} for d in hint["definitions"]])
held = {**one, "annotation": hint}
moved = copy.deepcopy(held)
definitions.set_clue_text(moved, "AEESH EATLR TLYIA IJKTS RTEKK BU")
check("a mended print leaves the hint alone", hint, moved["annotation"])
check("the hint draws on the grant", {"clueReads"}, preamble_grants.used(CODED, held))
check("a hint run is shown the reading", True, annotate_check.view_line(one, {}).endswith(f"| {EXAMPLE} (8)"))

# A fill gives the readings; the number of a second half is worked out.
blank = copy.deepcopy(CUT)
for e in blank["entries"]:
    e["clue"].pop("reads", None)
fill = {f"{e['number']}-across": {"answer": e["solution"], **({"reads": e["clue"]["reads"]["text"]} if "reads" in e["clue"] else {})}
        for e in CUT["entries"]}
check("every half is found", [], clue_reads.filed(blank, fill))
check("... at its number", CUT["entries"], blank["entries"])
two = copy.deepcopy(CUT)
two["entries"][5]["clue"]["text"] = "Tight man"
two["entries"][0]["clue"].pop("reads")
check("a half printed twice is asked about", True, "say which" in clue_reads.filed(two, {"1-across": {"reads": "Old man"}})[0])
coded = copy.deepcopy(CODED)
del coded["clueCode"], coded["entries"][0]["clue"]["reads"]
given = {"clueCode": "warden", "1-across": {"answer": "SHREWISH", "reads": EXAMPLE, "definition": "just like her"},
         "2-across": {"answer": "HULA", "definition": "Dance"}}
check("a code word is filed", ([], "WARDEN"), (clue_reads.filed(coded, given), coded["clueCode"]))
check("... and the fill holds entries alone", {"1-across", "2-across"}, set(given))
answers, defs = apply_solution.split_fill(given)
check("the definition is words of the reading", [], apply_solution.check_definitions(annotation.puzzle_as_read(coded), defs, answers=answers))
check("... never of the print", 1, len(apply_solution.check_definitions(coded, defs, answers=answers)))

# A code that changes letter for letter: a map, which two clues must share.
MAP = {"A": "X", "B": "C", "C": "D", "D": "D", "T": "R"}
MAPPED = puzzle([entry(1, "DXR", "TOM", "Cat"), entry(2, "CXR (XD)", "OWL", "Bat (ad)")], clueCode=MAP)
check("two clues read by one map", [], clue_reads.problems(MAPPED))
check("a letter the map lacks is not guessed", "D?R", clue_reads.encoded("Cot", MAP))
wrong = copy.deepcopy(MAPPED)
wrong["entries"][0]["clue"]["reads"]["text"] = "Bat"
check("a reading the map does not print is refused", True, "and the page prints DXR" in str(clue_reads.problems(wrong)))
lone = copy.deepcopy(MAPPED)
del lone["entries"][1]["clue"]["reads"]
check("one clue alone proves no map", True, "proves nothing" in str(clue_reads.problems(lone)))
unread = copy.deepcopy(lone)
del unread["clueCode"], unread["entries"][0]["clue"]["reads"]
check("a map is filed from a fill", ([], MAP), (clue_reads.filed(unread, {
    "clueCode": {a.lower(): b for a, b in MAP.items()}, "1-across": {"reads": "Cat"}, "2-across": {"reads": "Bat (ad)"}}), unread["clueCode"]))

# Several ciphers, each clue printed by one of them (Listener 3302).
ONE, TWO = {"A": "X", "B": "C", "C": "D", "T": "R", "O": "O"}, {"A": "E", "B": "C", "C": "K", "T": "S", "O": "O"}
EVEN = ("Simple ciphers. One of the \"ciphers\" is trivial, leaving every letter of the alphabet unchanged. "
        "Each cipher has been used on the same number of clues.")
SHARED = {**puzzle([entry(1, "DXR", "TOM", "Cat"), entry(2, "CXR", "OWL", "Bat"), entry(3, "KES", "MOG", "Cat"), entry(4, "KOS", "BED", "Cot"),
                    entry(5, "Dance", "HULA"), entry(6, "Tree", "ELM")], clueCode=[ONE, TWO]), "preamble": EVEN}


def shared(change):
    page = copy.deepcopy(SHARED)
    change(page)
    return str(clue_reads.problems(page))


check("each clue read by one of two ciphers", [], clue_reads.problems(SHARED))
check("a reading neither cipher prints", True, "by 0 of the 2" in shared(lambda p: p["entries"][0]["clue"]["reads"].update(text="Bat")))
check("a reading both ciphers print", True, "by 2 of the 2" in shared(lambda p: p["entries"][0]["clue"].update(text="CO", reads={"text": "Bo"})))
check("a cipher prints no two letters alike", True, "two letters alike" in shared(lambda p: p["clueCode"][0].update(E="X")))
check("the clues are shared out evenly, those in clear too", True, "same number" in shared(lambda p: p["entries"].pop()))
check("... only where the preamble says so", "[]", shared(lambda p: (p["entries"].pop(), p.update(preamble="Simple ciphers."))))
check("several maps are filed from a fill", [ONE, TWO], (lambda p: (clue_reads.filed(p, {"clueCode": [ONE, TWO]}), p["clueCode"])[1])(copy.deepcopy(unread)))

# "Each of the remaining across clues has had its words cyclically rotated" (Listener 4243), on a page whose clues are loose lines.
TURNED = {**puzzle([], "Each across clue has had its words cyclically rotated"), "openGrid": True, "looseClues": True, "offGrid": [
    {"heading": "Across", "clue": {"text": "skirt, shorter for local Work", "enumeration": "3"}},
    {"clue": {"text": "times confounded Heartless foolery in (6, two words)"}},
    {"heading": "Down", "clue": {"text": "Drum up a tenor", "enumeration": "5"}}]}
TURNED["preambleGrants"][0]["clues"] = ["across"]


def turned(line, words, **change):
    p = {**copy.deepcopy(TURNED), **change}
    p["offGrid"][line - 1]["clue"]["reads"] = {"text": words}
    return [i for i, _ in clue_reads.problems(p)]


check("a line may read as its own words begun at another", [], turned(1, "Work skirt, shorter for local"))
check("a count in words is no part of them", [], turned(2, "Heartless foolery in times confounded"))
check("no word may be moved out of turn", ["1-offgrid"], turned(1, "Work skirt, for shorter local"))
check("nor all of them left where they are", ["1-offgrid"], turned(1, "skirt, shorter for local Work"))
check("nor a line of the other list turned", ["3-offgrid"], turned(3, "up a tenor Drum"))
check("nor any where the grant says no more than that clues are changed", ["1-offgrid"], turned(
    1, "Work skirt, shorter for local", preambleGrants=[{"grants": ["clueReads"], "words": "The clues are not as printed"}]))
filed = copy.deepcopy(TURNED)
check("a fill gives it", ([], {"text": "Work skirt, shorter for local"}), (clue_reads.filed(filed, {
    "1-offgrid": {"answer": "TUT", "reads": "Work skirt, shorter for local"}}), filed["offGrid"][0]["clue"]["reads"]))

# Every check of a hint reads the line turned, as the hint writer did: its definition is placed in what the line reads as.
hinted = copy.deepcopy(filed)
hinted["offGrid"][0].update(solution="TUT", annotation={"definitions": [{"text": "local Work", "at": 19}]})
hinted["offGrid"][0]["clue"] = {"text": "Work skirt, shorter for local", "enumeration": "3", "reads": {"text": "skirt, shorter for local Work"}}
line = annotation.puzzle_as_read(hinted)["offGrid"]
check("a line is checked by what it reads as", {"text": "skirt, shorter for local Work", "enumeration": "3"}, line[0]["clue"])
check("and one that reads as printed is left", hinted["offGrid"][1:], line[1:])
check("the file keeps the print", "Work skirt, shorter for local", hinted["offGrid"][0]["clue"]["text"])


def placed(p):
    return [m for m in validate_annotations.validate_puzzle(p, {})[1] if "definition 'local Work'" in m]


check("a definition over the turn stands", [], placed(hinted))
hinted["offGrid"][0]["annotation"]["definitions"][0].update(text="for skirt", at=0)
check("one that is not in the turned words is refused", True, any(
    "for skirt" in m for m in validate_annotations.validate_puzzle(hinted, {})[1]))

NOTED = puzzle([entry(1, "Hsld drgs hrm (anag.)", "WISHTONWISH", "Show with sin (anag.)"), entry(2, "Wzmxv", "HULA", "Dance")],
               clueCode={chr(65 + i): chr(90 - i) for i in range(26)})
check("a note the page prints in clear after a coded clue stays in clear", "", said(NOTED))
for what, to in (("the note left out of the reading", "Show with sin"), ("the words before the note decoded wrong", "Shop with sin (anag.)")):
    check(f"refused: {what}", False, said(NOTED, reads(0, text=to)) == "")

SAID = "bring part of each clue into juxtaposition with part of another"


def lit(n, word, lines, text):
    return {**entry(n, "", word), "clue": {"lines": lines, "reads": {"text": text}}}


TORN = puzzle([lit(1, "TABBY", [1, 2], "Striped pet with a long tail"), lit(2, "OTTER", [2, 1], "River swimmer in the house")], words=SAID,
              looseClues=True, offGrid=[{"clue": {"text": "Striped pet in the house", "enumeration": "5 5"}},
                                        {"clue": {"text": "River swimmer with a long tail", "enumeration": "5 5"}}])
check("each line's start and end make one light's clue each", "", said(TORN))
for what, change, want in (
        ("a part no line prints", reads(0, text="Striped cat with a long tail"), "is not a start or end"),
        ("the same end of a line taken twice", reads(1, text="Striped pet with a long tail"), "no cut of the lines"),
        ("a count that is not the light's", lambda p, e: p["offGrid"][0]["clue"].update(enumeration="4 5"), "is not a start or end")):
    check(f"refused: {what}", True, want in said(TORN, change))
check("a part's count of several words is their sum", "",
      said(TORN, lambda p, e: p["offGrid"][0]["clue"].update(enumeration="3,2 1-4")))
check("refused where the grant's words do not say the clues are torn", True,
      "neither the puzzle's clueCode" in said(TORN, lambda p, e: p["preambleGrants"][0].update(words="The clues are not as printed")))
alone = lambda p: [w for w in puzzle_integrity.loose_faults(p) if "stands alone" in w]
check("a torn light's reads stands beside its lines", [], alone(TORN))
check("no other reads does", 2, len(alone({**TORN, "preambleGrants": []})))

check("a torn line is owed no hint of its own", [], groups.line_clues(TORN))
check("a line no torn light reads is owed one", 2, len(groups.line_clues({**TORN, "preambleGrants": []})))

check("the search finds it", True, "coded-clues" in puzzle_tags.tags(CUT))
check("a solver of it is told", True, any('"reads"' in line for line in solve_packet.preamble_lines(CUT)))

def refused_code(code):
    return any("$.clueCode" in why for why in puzzle_schema.validate({**MAPPED, "clueCode": code}))


check("a letter of a code may be printed as a group", False, refused_code({"V": "CACHA", "D": "C"}))
check("... but as capitals only, and at least one", [True, True], [refused_code({"V": "cacha", "D": "C"}), refused_code({"V": "", "D": "C"})])
check("a group is put in for its letter", "CACHAAC", clue_reads.encoded("Vad", {"V": "CACHA", "A": "A", "D": "C"}))

held = entry(1, "AEESHEAT", "LIBERTY", reads="Takes a liberty")
held["annotationWithheld"] = puzzle_io.withheld_note("no word defines it", held)
stale = {**held, "annotationWithheld": {**held["annotationWithheld"], "clue": "OTHER WORDS"}}
check("a coded clue withheld as printed is still withheld as read, and one withheld for other words is not", [True, False],
      [puzzle_io.withheld_recorded(annotation.puzzle_as_read({"entries": [e]})["entries"][0]) for e in (held, stale)])

if fails:
    raise SystemExit(len(fails))
print("all clue reading checks passed")
