"""Loose clue pages whose preamble, and no count, says how the clue lines make the lights (Listeners 1612, 1753, 3535, 3615, 3655)."""

import _calls
import _path  # puts tools/ on sys.path
import unclued_counts

DOUBLE = ("The perimeter entries (each of two words) are clued normally; two are proper names. Every other clue is really two "
          "clues, side by side, thus helping solvers to complete the six-word phrase at 24 across, 12 down")
QUOTED = ("The perimeter quotation (whose author should be entered in X and Y across) is the reference for the Endangered Species; "
          "these clues contain a hidden jumble of a four-letter solution and a definition of it.")
SINGLE = "Answers to two further clues must be replaced by a single-letter grid entry."


def lines(*counts):
    return [{"clue": {"text": "A clue", **({"enumeration": str(n)} if n else {})}} for n in counts]


def test_double_clues_but_for_the_perimeter():
    plain = lines(*[0] * 24)
    assert unclued_counts.loose_misfit(DOUBLE, plain, [13] * 4 + [6] * 40 + [11] * 2) is None
    assert unclued_counts.loose_misfit(DOUBLE, plain, [13] * 4 + [6] * 40)


def test_a_quotation_round_the_grid_and_its_author():
    some = lines(0, 5, 3)
    assert unclued_counts.loose_misfit(QUOTED, some, [14] * 4 + [7, 7, 4, 5, 3]) is None
    assert unclued_counts.loose_misfit(QUOTED, some, [14] * 4 + [7, 7, 6, 5, 3])
    assert unclued_counts.loose_misfit(QUOTED, some, [14] * 4 + [7, 4, 5, 3])


def test_answers_entered_as_one_letter():
    assert unclued_counts.loose_misfit(SINGLE, lines(0, 0, 0, 0), [5, 6]) is None
    assert unclued_counts.loose_misfit(SINGLE, lines(0, 0, 0, 0), [5, 6, 7, 4])


def test_torn_clues_print_each_length_twice():
    torn = "The fragments were then pasted together, giving three new 'scrambled' clues as below."
    some = lines("5   6", "8   5, 1", "8 5")
    assert unclued_counts.loose_misfit(torn, some, [5, 6, 8]) is None
    assert unclued_counts.loose_misfit(torn, some, [5, 7, 8])

def test_words_run_together_into_the_longer_ones_named():
    joined = ("The following clues to the forty-six five-letter words necessary to complete the diagram are not in order. "
              "Of the two fifteen-letter and four ten-letter words in the solution, half are hyphenated.")
    some = lines(*[0] * 46)
    sizes = [5] * 32 + [10] * 4 + [15] * 2
    assert unclued_counts.loose_misfit(joined, some, sizes) is None
    assert unclued_counts.loose_misfit(joined, some, sizes[1:])
    assert unclued_counts.loose_misfit(joined, some, [5] * 34 + [10] * 3 + [15] * 2)  # not the words it names
    shared = ("Fifty different five-letter words form two ten-letter, two nine-letter and one (urbanised Italianate) "
              "thirteen-letter words.")
    assert unclued_counts.loose_misfit(shared, lines(*[0] * 50), [5] * 39 + [10] * 2 + [9] * 2 + [13]) is None

def test_an_indexing_row_and_column_have_no_clue():
    said = "The indexing row and column (shaded) comprise the 26 letters of the alphabet in an order to be determined."
    assert unclued_counts.unclued_said(said) == (2, None)
    assert unclued_counts.unclued_said("Two letters give the row and column of each clash.") == (0, None)
    assert unclued_counts.unclued_said(f"Four lights are unclued. {said}") == (4, None)


def test_a_numberless_grid_is_borne_out_by_the_words_and_the_longer_ones_they_make():
    said = "Fifty different five-letter words are to be entered in such a way that eight of them form four ten-letter words."
    lights = [(n, "across", size) for n, size in enumerate([5] * 42 + [10] * 4)]
    assert unclued_counts.untallied(said, lines(*[0] * 50), lights) is None
    assert unclued_counts.untallied(said, lines(*[0] * 50), lights[1:])
    assert unclued_counts.untallied(said, lines(*[0] * 49), lights)


if __name__ == "__main__":
    _calls.run(globals())
