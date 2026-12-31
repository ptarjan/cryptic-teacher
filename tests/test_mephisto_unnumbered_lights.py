"""The lights a Mephisto leaves unnumbered are told from a clue the readers lost."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


# rows 1 and 3 across, row 2 across and the four columns cut under row 1: the usual numbers are 1 (r1), 2-6 (r2, r3)
ROWS = ["bbbb", "bbbb", "...."]
AT = {(0, 0): 1, (2, 0): 2}   # the page numbers rows 1 and 3, and not row 2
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
