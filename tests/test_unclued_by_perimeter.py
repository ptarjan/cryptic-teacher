"""Loose clue pages whose preamble, and no count, says how the clue lines make the lights (Listeners 1612, 3535, 3615, 3655)."""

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


if __name__ == "__main__":
    _calls.run(globals())
