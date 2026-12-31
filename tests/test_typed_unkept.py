#!/usr/bin/env python3
# tools/typed_forms.py unkept(): a puzzle whose preamble needs italics, verse or marks its clues have lost is not filed.
import _path  # puts tools/ on sys.path

import typed_forms


def puzzle(preamble="", **entry):
    return {"preamble": preamble, "entries": [{"clue": {"text": "Some words", "enumeration": "4"}, **entry}]}


def test_italic_clues_of_the_preamble_must_be_filed_so():
    assert "italics" in typed_forms.unkept(puzzle("Of the 29 clues in italics, six lead to names."))
    some = puzzle("Clues in italics lead to names.")
    some["entries"][0]["clue"]["italics"] = [{"at": 0, "length": 4}]
    assert typed_forms.unkept(some) is None


def test_italics_said_in_other_words():
    for said in ("This new word is clued in each case in italics.",
                 "Each of the nineteen items is clued (in italics) simply by the name of a region.",
                 "Each of the nineteen items is clued, in italics, simply by the name of a region.",
                 "The sixteen items are clued (in italics) simply by the names of the regions.",
                 "Answers to five clues, in italics, are to be inserted in the diagram in code."):
        assert "italics" in typed_forms.unkept(puzzle(said)), said


def test_italics_that_are_not_the_clues():
    for said in ("The italicised words in this piece of nonsense are to be decoded.",
                 "The example shows the parts in italic being clues to the hidden word.",
                 "One letter in italics in each answer is to be moved.",
                 "Solvers should reproduce the italic style in the diagram."):
        assert typed_forms.unkept(puzzle(said)) is None, said


def test_verse_of_the_preamble_must_keep_its_line_ends():
    assert "verse" in typed_forms.unkept(puzzle("In the verse below, each line holds a word."))
    assert typed_forms.unkept(puzzle("The unclued lights form a couplet.")) is None


def test_way_letters_of_the_preamble_must_stand_in_a_label():
    assert "B" in typed_forms.unkept(puzzle("B = Back ; D = Down"))
    assert typed_forms.unkept(puzzle("B = Back ; D = Down", label="24B")) is None


def test_a_mark_our_reading_shows_must_be_carried():
    assert "7 anag" in typed_forms.unkept(puzzle(), "certain to return. (7anagO).")
    assert typed_forms.unkept(puzzle(label="6 (7 anag)"), "(7 anag)") is None
    assert typed_forms.unkept(puzzle(), "(7) (4, 4)") is None


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
