"""A count the paper prints inside a clue's words, kept in `asPrinted`, survives every mend of the write."""
import _calls
import _path  # puts tools/ on sys.path
import count_leak
import source_rows


LINE = "Little girl (10), outwardly brash and determined"


def written(**kept):
    entry = {"number": 27, "direction": "across", "length": 10, "position": {"x": 0, "y": 0}, "clue": {"text": LINE, "enumeration": "10", **kept}}
    puzzle = {"id": "indysunday-298", "source": {"retrievedFrom": "newspaper"}, "entries": [entry]}
    return source_rows.mend_left_counts(puzzle)["entries"][0]["clue"]["text"]


def test_a_count_the_paper_prints_inside_the_words_stays():
    assert written(asPrinted=["(10),"]) == LINE
    assert count_leak.inside(LINE, "10", ["(10),"]) is None


def test_a_count_the_reader_ran_into_the_words_goes():
    assert count_leak.inside(LINE, "10") == "Little girl outwardly brash and determined"
    assert written() == "Little girl outwardly brash and determined"


if __name__ == "__main__":
    _calls.run(globals())
