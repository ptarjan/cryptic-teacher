"""A count followed by "as 12" is the clue's own words, not another clue run on (Listener 831)."""
import _calls
import _path  # puts tools/ on sys.path
import mend_run_on_clues


def test_as_light_is_kept():
    text = "Fell through a trap-door at Cumnor Place (3) as 12"
    assert mend_run_on_clues.closed_range(text, "3", 3) is None


if __name__ == "__main__":
    _calls.run(globals())
