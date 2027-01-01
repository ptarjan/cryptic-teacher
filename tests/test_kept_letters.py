#!/usr/bin/env python3
"""An open grid whose lines enter only the letters the preamble keeps, and whose bars are all the solver's (Listener 3587:
"every letter other than AEIOU must be deleted"): what a line enters is worked out from its answer, and the lines have to cut
every row and column whole. The grid is made up."""
import _path  # puts tools/ on sys.path
import apply_solution
import kept_letters
import open_grid
import solve_packet
import source_rows
from _check import want_got_args as check, fails

SAID = "Before entry in the grid, every letter other than AEIOU must be deleted. Solvers should add the bar pattern which exhibits 180 degree symmetry."
real = source_rows.counts_altered
source_rows.counts_altered = lambda pid, preamble, *a: {"across": {"fewer"}, "down": {"fewer"}, "changed": None, "most": None}

#  A E I     ACETIC and TOUCAN across, CARGO, REBUT and FINAL down
#  O U A
ROWS = {"1-across": "AEI", "2-across": "OUA"}
LOST = "Every answer goes into the grid without the letters N, E, S and W."
WORDS = [("AEI", "ACETIC"), ("OUA", "TOUCAN"), ("AO", "CARGO"), ("EU", "REBUT"), ("IA", "FINAL")]


def refusals(words=WORDS, preamble=SAID, counts=None, rows=ROWS, **more):
    counts = counts or [len(whole) for _, whole in words]
    page = {"id": "x-1", "preamble": preamble, "dimensions": {"cols": 3, "rows": 2}, "lightPaths": "line", "openGrid": {"way": "either"},
            "looseClues": True, "squareLabels": [[""] * 3] * 2, "entries": open_grid.row_entries(["..."] * 2),
            "offGrid": [{"clue": {"text": "A clue", "enumeration": str(n)}} for n in counts], **more}
    fill = {**{k: {"answer": v} for k, v in rows.items()},
            **{f"{k}-offgrid": {"answer": a, **({"from": w} if w != a else {})} for k, (a, w) in enumerate(words, 1)}}
    _, why = apply_solution.loose_fill(page, fill)
    return why + apply_solution.check_off_grid(page, {k: v["answer"] for k, v in fill.items()}, {k: v["from"] for k, v in fill.items() if "from" in v})


def swapped(k, *word):
    return [word if n == k else one for n, one in enumerate(WORDS)]


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


check("the lines that fill the grid pass", [], refusals())
refused("letters the preamble deletes, or keeps, are not as entered", refusals(swapped(4, "IA", "FINALE")), "FINALE is entered as IAE, by the letters")
refused("an answer that reads in the grid and leaves a column without its own", refusals(swapped(3, "EI", "RELIC")), "do not cut the rows and the columns")
refused("too few letters for the grid", refusals(swapped(3, "E", "THEN")), "enter 11 letters, and the 6 squares")
refused("an answer that is not the count's", refusals(counts=[6, 6, 5, 5, 6]), "its clue counts 6")
LOPSIDED = [("AE", "LATE"), ("I", "THIN"), *WORDS[1:]]
refused("bars that are not symmetric, where the preamble says they are", refusals(LOPSIDED), "by bars of half-turn symmetry")
check("the same bars where it does not say so", [], refusals(LOPSIDED, SAID.split(" Solvers")[0]))

for said, kept in ((SAID, "AEIOU"), ("All letters except vowels are omitted.", "AEIOU"), ("Every letter but NESW is to be dropped.", "NESW"),
                   (LOST, "ABCDFGHIJKLMOPQRTUVXYZ"), ("Each answer is entered without its first letter.", None),
                   ("One letter must be deleted from each answer.", None), ("Every letter other than the first is changed.", None)):
    check(f"the letters kept by {said[:40]!r}", kept and set(kept), kept_letters.stated({"openGrid": True, "preamble": said}))
check("a page of ordinary lights has none", None, kept_letters.stated({"preamble": SAID}))

# Listener 2817: the setter left the rule to be found, so our report beside the printed preamble says it. WENS enters nothing, and the
# bars may leave a square in one entry only.
#  A B T
#  O U G
PRINTED = "The diagram, with bars, is symmetrical when rotated through 180° in its own plane."
LONE = "Some squares are part of one entry only."
ABT = {"1-across": "ABT", "2-across": "OUG"}


def unsaid(words, text=f"{LOST} {LONE}", preamble=PRINTED):
    return refusals(words, preamble, None, ABT, preambleReport={"from": "answers", "beside": True, "text": text})


POINTLESS = [("ABT", "ABSENT"), ("OUG", "SOUNG"), ("AO", "WEASON"), ("BU", "SBUN"), ("TG", "STENG"), ("WENS", "WENS")]
ALONE = [("AB", "SABEN"), ("UG", "SUNG"), *POINTLESS[2:]]     # T and O are in no row entry, and a half turn puts one on the other
check("a rule only our report says, and an answer that enters nothing", [], unsaid(POINTLESS))
check("squares in one entry only, where it says there are some", [], unsaid(ALONE))
refused("the same where it does not say so", unsaid(ALONE, LOST), "enter 10 letters, and the 6 squares")
refused("a square that no entry holds", unsaid([*ALONE[:2], ("A", "SEWAN"), ("BU", "SBUN"), ("G", "GEN")]), "do not cut the rows and the columns")
refused("lone squares that a half turn does not match", unsaid([("AB", "SABEN"), ("OU", "SOUN"), *ALONE[2:]]), "by bars of half-turn symmetry")
refused("an answer entered with a letter that goes", unsaid([("ABST", "ABST"), *POINTLESS[1:]]), "ABST is entered as ABT")
check("a printed preamble alone does not say it", None, kept_letters.stated({"openGrid": True, "preamble": PRINTED}))

source_rows.counts_altered = real
filed = {"id": "listener-3587", "preamble": SAID, "openGrid": {"way": "either"}, "looseClues": True, "offGrid": [{"clue": {"text": "A clue"}}], "entries": []}
check("the solver is told to give both words", True, '"from": "<the whole answer>"' in " ".join(solve_packet.line_lines(filed)))
check("Listener 3587's preamble has its row", True, source_rows.counts_altered("listener-3587", SAID) is not None)

if fails:
    raise SystemExit(len(fails))
print("all kept-letter checks passed")
