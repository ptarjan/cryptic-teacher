#!/usr/bin/env python3
"""An answer that says how it is entered, BL UNDER ED (Listener 3286, tools/entry_instructions.py), rests on that and not on its bends;
one whose words do not say it, or that is laid another way, is refused as before. The page is made up."""
import _path  # puts tools/ on sys.path
import apply_solution
import entry_instructions
import open_grid
from test_open_grid import lattice, traced

SAYS = "Twelve lights have to be entered unconventionally, according to indications contained in the answers to their clues."
UNDER = [(3, 1), (4, 1), (3, 0), (4, 0)]
FEW = "crosses other lines at 3 of its squares, too few"


def page(whole="JKUNDERDF", run=UNDER, preamble=SAYS):
    """A line of four squares on a page where no other line runs through 4,0, so that three of its letters are checked."""
    others = [line for line in lattice() if (4, 0) not in line[0]]
    p = {**traced("path", [*others, (run, "")]), "preamble": preamble}
    if whole:
        p["offGrid"][-1]["alteration"] = {"from": whole}
    return p


def refused(p):
    return any(FEW in why for why in open_grid.faults(p))


def test_the_word_in_the_answer_lays_the_line():
    assert open_grid.faults(page()) == []
    assert entry_instructions.laid("RECOVERIES", (6, 0)) == [("RECIES", [(6, 0), (7, 0), (8, 0), (6, 1), (7, 1), (8, 1)])]
    assert entry_instructions.laid("YONI", (6, 11)) == [("YI", [(6, 11), (6, 12)])]


def test_a_made_up_instruction_earns_nothing():
    for whole in ("JKBESIDEDF", "JKDF", "JKOVERDF", "JKUNDERFD", "JKDFUNDER", "UNDERJKDF", None):
        assert refused(page(whole)), whole


def test_another_laying_or_a_page_that_says_nothing_of_it_earns_nothing():
    assert refused(page("JKUNDERFD", [(3, 1), (4, 1), (4, 0), (3, 0)]))
    assert refused(page(preamble="Twelve lights have to be entered unconventionally."))
    assert refused(page(preamble=""))


def test_the_filer_hands_the_whole_answer_to_the_check():
    def few(preamble, whole):
        p = page(None, preamble=preamble)
        fill = {f"{k}-offgrid": {"answer": item.pop("solution"), "path": item.pop("path")} for k, item in enumerate(p["offGrid"], 1)}
        fill |= {f"{e['number']}-{e['direction']}": {"answer": e.pop("solution")} for e in p["entries"]}
        fill[f"{len(p['offGrid'])}-offgrid"]["from"] = whole
        return any(FEW in why for why in apply_solution.loose_fill(p, fill)[1])
    assert not few(SAYS, "JKUNDERDF")
    assert few(SAYS, "JKBESIDEDF")
    assert few("", "JKUNDERDF")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
