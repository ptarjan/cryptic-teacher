"""A sentence speaking of this puzzle's clues as a set is the setter's instruction, no erratum (Listener 2368, 3273, 3695, 3802)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import errata


def test_instructions_are_not_errata():
    for text in ("With one exception, the definitions in these clues have been modified, and are offered with the setter's "
                 "complements (sic).",
                 "The clue for each entry is its digits sorted into ascending order, but some or all of the digits in the "
                 "clue have been replaced by underscores ( _ ).",
                 "Each of the 13 items of food or drink is clued (in italics) simply by the name of the area in which it is "
                 "normally found.",
                 'Churchill said in 1940: "the _Battle of France_ is over". The words in italics, divided as above, are to be '
                 "fitted into the solution square.",
                 "Round the edge is a stage direction, in which three consecutive words have been replaced by an x."):
        puzzle = {"preamble": text, "entries": []}
        assert errata.find(text) == [] and errata.apply(puzzle) == set() and puzzle["preamble"] == text
    assert errata.find("The clue for 5 down has been modified.")
    assert errata.find("In 5 down two words have been replaced by an X.")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
