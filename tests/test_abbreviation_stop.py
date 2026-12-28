import sys

import _path  # puts tools/ on sys.path
import ocr_clues


def test_the_last_stop_of_an_abbreviation_stands():
    for clue in ("Does his B. A. give one this title?", "What O. P. A. used for a run on the bank?",
                 "This goes in to W. P. A. thinking."):
        assert ocr_clues.clean(clue) == clue
    assert ocr_clues.clean("A. junction") == "A junction"


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
