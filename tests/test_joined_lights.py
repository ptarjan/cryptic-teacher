#!/usr/bin/env python3
"""A page whose bars are all to be added, and whose labels name the lights each answer is cut into, some read backwards (Listener 832)."""
import _path  # puts tools/ on sys.path
import open_grid

WORDS = "As all two-letter lights are clued, bars are to be inserted until no such lights remain. B=Across reversed. U=Down reversed."
ROWS = ["ABCDE", "FGHIJ", "KLMNO"]
BARS = [".b.b.", ".r...", "....."]


def page(solved=True):
    """1 ABCDE, 4 FG, 6 HIJ, 8 KLMNO across; 1 AFK, 2 CHM, 3 EJO, 5 GL, 7 IN down."""
    def line(label, count, answer, **more):
        return {**more, "label": label, "clue": {"text": "x", "enumeration": count}, "solution": answer}
    lines = [line("1", "5", "ABCDE", heading="Across"), line("4-5U", "2,2", "FGLG"), line("6B-7D", "3,2", "JIHIN"),
             line("8-2D", "5,3", "KLMNO", group=["4-offgrid", "7-offgrid"]),
             line("1", "3", "AFK", heading="Down"), line("3-4B", "3,2", "EJOGF"), line("2", "3", "CHM")]
    entries = open_grid.row_entries(["." * 5] * 3)
    for e, row in zip(entries, ROWS):
        e["solution"] = row
    p = {"preamble": WORDS, "dimensions": {"cols": 5, "rows": 3}, "lightPaths": "line", "looseClues": True, "barsToAdd": True,
         "openGrid": {"way": "joined", "solvedBars": list(BARS)}, "squareLabels": [[""] * 5 for _ in range(3)],
         "marked": [{"x": 0, "y": 1, "text": "4"}], "entries": entries, "offGrid": lines}
    if not solved:
        del p["openGrid"]["solvedBars"]
        for one in (*entries, *lines):
            del one["solution"]
    return p


def refused(why, change, solved=True):
    p = page(solved)
    change(p)
    found = open_grid.faults(p)
    assert any(why in one for one in found), (why, found)


def test_a_right_page_stands_solved_and_not():
    for solved in (True, False):
        assert open_grid.faults(page(solved)) == [], open_grid.faults(page(solved))


def test_a_label_names_a_light_for_each_part_of_the_count():
    for solved in (True, False):
        refused("does not name a light", lambda p: p["offGrid"][1].update(label="4"), solved)
        refused("does not name a light", lambda p: p["offGrid"][1].update(label="4-5"), solved)      # a later light says its way
        refused("does not name a light", lambda p: p["offGrid"][1].update(label="4-5X"), solved)
        refused("does not name a light", lambda p: p["offGrid"][0].pop("heading"), solved)            # in neither list


def test_a_light_has_one_length():
    refused("4 across has 2 letters in one clue and 3 in another", lambda p: p["offGrid"][5]["clue"].update(enumeration="3,3"), False)


def test_the_page_says_what_its_letters_and_its_bars_mean():
    refused("the preamble does not say", lambda p: p.update(preamble=WORDS.replace("U=Down reversed", "")), False)
    refused("the preamble does not say", lambda p: p.update(preamble=WORDS.replace("two-letter", "")), False)
    refused("every bar is the solver's", lambda p: p.pop("barsToAdd"), False)
    refused("every bar is the solver's", lambda p: p.update(bars=BARS), False)
    refused("no squareLabels", lambda p: p["squareLabels"][0].__setitem__(0, "1"), False)


def test_a_solved_page_has_the_bars():
    refused("has the solver's bars", lambda p: p["openGrid"].pop("solvedBars"))
    refused("has the solver's bars", lambda p: p["openGrid"].update(solvedBars=BARS[:2]))


def test_the_bars_give_the_printed_numbers_and_no_light_without_a_clue():
    refused("squares of the printed numbers 4", lambda p: p["marked"][0].update(x=2))
    refused("that no clue names: 3 down", lambda p: p["offGrid"].pop(5))
    refused("that no clue names", lambda p: p["openGrid"].update(solvedBars=[".b...", ".r...", "....."]))   # a bar left out


def test_the_lights_hold_the_parts_as_the_label_reads_them():
    for k, label in ((1, "4-5D"), (2, "6-7D"), (5, "3U-4B")):
        refused(f"{label} is", lambda p: p["offGrid"][k].update(label=label))
    refused("8-2D is KLMNOCHX", lambda p: p["offGrid"][6].update(solution="CHX"))
    refused("4-5U is FGLX", lambda p: p["offGrid"][1].update(solution="FGLX"))


def test_no_other_way_takes_the_solvers_bars():
    refused("solvedBars", lambda p: p["openGrid"].update(way="plain"))


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
