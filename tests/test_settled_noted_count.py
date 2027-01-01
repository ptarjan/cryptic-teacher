"""A count printed with a note on its words, "(11, three words)", is the light's printed length (tools/settled_grid.py)."""
import _calls
import _path  # puts tools/ on sys.path
import settled_grid


def test_noted_count_is_the_printed_length():
    assert settled_grid.printed_total(("See preamble (11, three words)", None)) == 11
    assert settled_grid.printed_total(("Break with custom (9, hyphen)", None)) == 9
    assert settled_grid.printed_total(("Paper looks rocky! (12,hyphenated)", None)) == 12
    assert settled_grid.printed_total(("Kind of set (8, two words, with hyphen)", None)) == 8
    assert settled_grid.printed_total(("Guy with muscle (12, 2 words)", None)) == 12
    assert settled_grid.printed_total(("A clue with no count", None)) == 0
    assert settled_grid.printed_total(("A clue", "3,4")) == 7


if __name__ == "__main__":
    _calls.run(globals())
