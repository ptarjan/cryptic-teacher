"""A number printed after a quoted clue is a clue number where the clue's own count, after it, fills the light."""
import _calls
import _path  # puts tools/ on sys.path
import enumeration


def test_a_clue_number_after_a_quotation_is_no_count():
    clue = {"text": '"Some words to say" (15).', "enumeration": "7,2,4"}
    assert enumeration.disagrees(clue, {13}) is None


if __name__ == "__main__":
    _calls.run(globals())
