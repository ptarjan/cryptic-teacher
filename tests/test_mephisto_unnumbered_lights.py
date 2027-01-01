"""The lights a Mephisto leaves unnumbered are told from a clue the readers lost."""
import types

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


# rows 1 and 3 across, row 2 across and the four columns cut under row 1: the usual numbers are 1 (r1), 2-6 (r2, r3)
ROWS = ["bbbb", "bbbb", "...."]
AT = {(0, 0): 1, (2, 0): 2}   # the page numbers rows 1 and 3, and not row 2
USUAL = {(0, 0): 1, (1, 0): 2, (2, 0): 3}
CLUED = {"1-across", "2-across"}


def test_the_lights_a_page_leaves_unnumbered():
    to_usual, blank, why = typed.unnumbered_solutions(ROWS, [AT, AT], CLUED, "One unclued solution is the theme.")
    assert why is None and to_usual == {"1-across": "1-across", "2-across": "3-across"} and blank == ["2-across"]


def test_a_lost_clue_is_never_an_unclued_light():
    held = lambda *a, **k: typed.unnumbered_solutions(ROWS, *a, **k)[2]
    text = "One unclued solution is the theme."
    assert "no row that the page prints none" in held([AT, AT], {"1-across"}, text)
    assert "not as many as the preamble counts" in held([AT, AT], {"1-across"}, text, {"2-across"})
    assert held([AT, AT], {"1-across"}, "Two unclued solutions are linked.", {"2-across"}) is None
    assert "do not see them alike" in held([AT, {**AT, (1, 0): 2}], CLUED, text)
    assert "do not see them alike" in held([AT], CLUED, text)
    assert "speaks of none unclued" in held([AT, AT], CLUED, "")


def test_a_preamble_that_names_the_unclued_lights():
    three = {"26-down", "7-down", "11-across"}
    text = "It starts on a diagonal and continues at 26 down, 7 down, and 11 across."
    assert typed.names_lights(text, three)
    assert not typed.names_lights(text, three | {"3-down"}) and not typed.names_lights(text, three - {"7-down"})
    assert typed.names_lights("The unclued answers at 23 and 26 across; he died 400 years ago.", {"23-across", "26-across"})
    assert typed.names_lights("For no 40 8, that 23 is 40 5 or a 8 30s.", {"40-across", "8-down", "23-down", "5-down", "30-across"})
    assert not typed.names_lights("For no 40 8.", {"40-across"}) and not typed.names_lights("", {"4-down"})
    grid = lambda said, clued: typed.unnumbered_solutions(ROWS, [USUAL, USUAL], clued, said, {"2-across"})[2]
    assert grid("The answer at 2 across is the theme.", {"1-across", "3-across"}) is None
    assert "does not count" in grid("The answer at 3 across is the theme.", {"1-across", "3-across"})


def test_a_clue_the_page_leaves_out():
    clues = {"1-across": ("One", "4"), "3-across": ("Three", "4")}
    asked, typed.mephisto_built = typed.mephisto_built, lambda gm, row, rows, *a: ("built", None)
    gm = types.SimpleNamespace(wanted_of=lambda laid: None)
    out = lambda clues, silent: typed.mephisto_puzzle(gm, {"number": 0}, clues, (), typed={"a": ROWS, "b": ROWS}, silent=silent,
                                                      preamble="", read_barred=lambda wanted: (None, None, "unread"))
    try:
        assert out(clues, {"2-across"}) == ("built", None)
        assert out(clues, set())[0] is None                                # no row: a clue the readers lost
        assert out({"1-across": clues["1-across"]}, {"2-across"})[0] is None  # and one row does not cover another light
        assert out(clues, {"3-across"})[0] is None and out(clues, {"2-across", "9-down"})[0] is None
    finally:
        typed.mephisto_built = asked


def test_a_mephisto_takes_the_italics_of_its_clues():
    slope, routes = {("italics", "18-down"): [(1, 2)]}, {"mephisto": 1, "timesjumbo": 1, "listener": 1}
    assert typed.lays_italics("mephisto", slope, routes) and typed.lays_italics("cryptic", slope, routes)
    assert typed.lays_italics("timesjumbo", slope, routes) and not typed.lays_italics("listener", slope, routes)
    assert not typed.lays_italics("mephisto", {**slope, "setting": "verse"}, routes)


def test_the_counts_of_a_preamble():
    said = lambda text: [typed.unclued_counts.number(next(filter(None, m.groups()))) for m in typed.UNCLUED_SOLUTIONS.finditer(text)]
    assert said("Four unclued solutions reveal a set; the other four remain") == [4]
    assert said("All eight are otherwise unclued.") == said("one of the eight otherwise unclued solutions") == [8]
    assert said("Its first word may precede four of the unclued solutions") == [4]
    assert said("Solutions that could have been unclued") == []


def test_a_number_the_cut_edge_takes():
    assert typed.edge_numbers(ROWS, {(0, 1): 1}, {1}) == {(0, 1): 1}
    assert typed.edge_numbers(ROWS, {(2, 0): 3, (0, 0): 1}, {1, 2, 3}) == {(2, 0): 3, (0, 0): 1, (1, 0): 2}


if __name__ == "__main__":
    _calls.run(globals())
