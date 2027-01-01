#!/usr/bin/env python3
"""A page with a blank diagram whose bars are all to be added, and whose labels name the light or lights each answer is entered
in, one count for them all, a light of one square among them (openGrid way `spans`, Mephisto 1896)."""
import _path  # puts tools/ on sys.path
import apply_solution
import file_typed_pages
import open_grid

WORDS = "The bars for this puzzle, which are not symmetrical, are to be inserted by solvers. They give a message."
ROWS = ["ABCDE", "FGHIJ", "KLMNO"]
BARS = [".b.b.", ".r...", "....."]


def page(solved=True):
    """1 ABCDE, 5 FG, 7 HIJ, 9 KLMNO across; 1 AFK, 2 B, 3 CHM, 4 EJO, 6 GL, 8 IN down."""
    def line(label, count, answer, **more):
        return {**more, "label": label, "clue": {"text": "x", **({"enumeration": count} if count else {})},
                **({} if count else {"noCount": True}), "solution": answer}
    lines = [line("1", "5", "ABCDE", heading="Across"), line("5 and 6 down", "4", "FGGL"), line("7", "3", "HIJ"),
             line("9", "5", "KLMNO"), line("1", "3", "AFK", heading="Down"), line("2 and 3", "4", "BCHM"), line("4", "3", "EJO"),
             line("8", None, "IN")]
    entries = open_grid.row_entries(["." * 5] * 3)
    for e, row in zip(entries, ROWS, strict=True):
        e["solution"] = row
    p = {"preamble": WORDS, "dimensions": {"cols": 5, "rows": 3}, "lightPaths": "line", "looseClues": True, "barsToAdd": True,
         "openGrid": {"way": "spans", "solvedBars": list(BARS)}, "squareLabels": [[""] * 5 for _ in range(3)],
         "entries": entries, "offGrid": lines}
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


def test_a_label_names_lights_each_once():
    for solved in (True, False):
        refused("names no light", lambda p: p["offGrid"][2].update(label="7a"), solved)
        refused("names no light", lambda p: p["offGrid"][0].pop("heading"), solved)                  # in neither list
        refused("7 across is named twice", lambda p: p["offGrid"][3].update(label="7"), solved)
        refused("no label names two lights", lambda p: [p["offGrid"][k].update(label=v) for k, v in ((1, "5"), (5, "2"))], solved)


def test_a_line_has_its_count_or_says_the_page_prints_none():
    refused("and not both", lambda p: p["offGrid"][7].pop("noCount"), False)
    refused("and not both", lambda p: p["offGrid"][0].update(noCount=True), False)
    refused("counts 1 letters for 2 lights", lambda p: p["offGrid"][5]["clue"].update(enumeration="1"), False)
    refused("`noCount` is of a `spans` page", lambda p: p["openGrid"].update(way="plain"), False)


def test_the_preamble_leaves_the_bars_to_the_solver():
    refused("the preamble does not say", lambda p: p.update(preamble="Insert the bars."), False)
    refused("every bar is the solver's", lambda p: p.pop("barsToAdd"), False)
    refused("every bar is the solver's", lambda p: p.update(bars=BARS), False)
    refused("prints no number", lambda p: p["squareLabels"][0].__setitem__(0, "1"), False)
    refused("prints no number", lambda p: p.update(marked=[{"x": 0, "y": 1, "text": "5"}]), False)


def test_a_solved_page_has_the_bars():
    refused("has the solver's bars", lambda p: p["openGrid"].pop("solvedBars"))
    refused("has the solver's bars", lambda p: p["openGrid"].update(solvedBars=BARS[:2]))
    refused("has the solver's bars", lambda p: p["openGrid"].update(solvedBars=["xxxxx", *BARS[1:]]))


def test_the_bars_leave_no_light_without_a_label():
    refused("no label names", lambda p: p["offGrid"].pop())
    refused("no label names", lambda p: p["openGrid"].update(solvedBars=[".b...", ".r...", "....."]))   # a bar left out
    refused("no label names", lambda p: p["openGrid"].update(solvedBars=[".b.b.", ".rr..", "....."]))   # a bar too many


def test_one_square_is_a_light_only_in_a_label_of_several():
    def parted(p):
        p["offGrid"][5].update(label="2", solution="B", clue={"text": "x", "enumeration": "1"})
        p["offGrid"].insert(6, {"label": "3", "clue": {"text": "x", "enumeration": "3"}, "solution": "CHM"})
    refused("lack one that a label names", parted)


def test_the_lights_hold_the_count_and_the_answer_in_the_labels_order():
    refused("other than its count", lambda p: p["offGrid"][1]["clue"].update(enumeration="5"))
    refused("the letters of its answer", lambda p: p["offGrid"][5].update(solution="BCHX"))
    refused("the letters of its answer", lambda p: p["offGrid"][5].update(label="3 and 2"))


def test_a_fill_gives_the_bars():
    p, fill = page(False), {"solvedBars": BARS, "1-across": "ABCDE"}
    apply_solution.take_bars(p, fill)
    assert p["openGrid"]["solvedBars"] == BARS and "solvedBars" not in fill
    p, fill = page(False), {"solvedBars": BARS}
    p["openGrid"] = {"way": "plain"}
    apply_solution.take_bars(p, fill)
    assert "solvedBars" in fill and "solvedBars" not in p["openGrid"]


def test_the_typed_lines_give_their_labels():
    clues = {"1-across": ("(1, 3) Female animal", "3"), "24-across": ("(24, 47D) Fibre", "5"),
             "49-down": ("Fix to be a machine operator", None)}
    lines, why = file_typed_pages.span_lines(clues, {"49-down"})
    assert not why, why
    assert [(one["label"], one["clue"]["text"], one.get("noCount")) for one in lines] == [
        ("1 and 3", "Female animal", None), ("24 and 47 down", "Fibre", None), ("49", "Fix to be a machine operator", True)], lines
    assert "no count" in file_typed_pages.span_lines(clues, set())[1]
    assert "its own light not first" in file_typed_pages.span_lines({"1-across": ("(3, 1) Female animal", "3")}, set())[1]


def test_the_page_is_built_from_its_words_and_its_size():
    told, sizes = ("are to be inserted by solvers", "spans"), {"a": ["." * 5] * 3, "b": ["." * 5] * 3}
    clues = {"1-across": ("(1, 3) Female animal", "3")}
    body, why = file_typed_pages.spans_puzzle(clues, set(), sizes, [WORDS, WORDS], told)
    assert not why, why
    assert body["openGrid"] == {"way": "spans"} and len(body["entries"]) == 3 and body["dimensions"] == {"cols": 5, "rows": 3}
    for change, why in (((sizes, [WORDS, "Other words."], told), "apart"),
                        ((sizes, [WORDS] * 2, ("are to be drawn", "spans")), "has not the words"),
                        (({**sizes, "b": ["...."] * 3}, [WORDS] * 2, told), "one size"),
                        (({"a": sizes["a"]}, [WORDS] * 2, told), "one size")):
        body, said = file_typed_pages.spans_puzzle(clues, set(), *change)
        assert body is None and why in said, (why, said)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
