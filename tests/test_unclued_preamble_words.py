"""A light printed only "See preamble (three words)" is unclued: those are its own words, not a pointer."""
import _calls
import _path  # puts tools/ on sys.path
import file_trove_puzzles


def test_see_preamble_with_a_word_count_is_unclued():
    for printed in ("See preamble (three words)", "See preamble.", "See preamble (two words)"):
        assert file_trove_puzzles.UNCLUED.match(printed)
    assert not file_trove_puzzles.UNCLUED.match("See preamble and 5 (7)")


if __name__ == "__main__":
    _calls.run(globals())
