"""EDGE_OWNED: a cut line's tail is laid in a clue that holds only the line's opening words when no other clue holds the line itself."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

PAIRS = [(["girl", "who", "sicke"], ["sickened", "if", "upset"]), (["to", "a", "stop"], ["stop", "with", "ease", "at"])]
OWNERS = [["the", "girl", "who", "sickes"], ["comes", "to", "a", "stop", "with", "ease", "at", "heart"]]


def test_clue_with_same_opening_words_is_left_alone():
    assert fa.edge_laid("The girl who went foreign if curtailed", PAIRS, OWNERS) == "The girl who went foreign if curtailed"
    assert fa.edge_laid("A picture prize but nothing is given to a blemish", PAIRS, OWNERS) == "A picture prize but nothing is given to a blemish"


def test_clue_with_no_other_owner_is_laid_as_before():
    assert fa.edge_laid("The girl who upset", PAIRS) == "The girl who sickened if upset upset"
    assert fa.edge_laid("The girl who upset", PAIRS, [["some", "other", "clue"]]) == "The girl who sickened if upset upset"


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
