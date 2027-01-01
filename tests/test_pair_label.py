"""A label may open with the number of the pair the clue is printed in."""
import pathlib
import tempfile

import _calls
import _path  # puts tools/ on sys.path
import puzzle_integrity
import typed_forms


def test_the_pair_number_stands_before_the_clue_number():
    assert puzzle_integrity.number_label(7, "(2) 7")
    assert not puzzle_integrity.number_label(7, "(2) 8")
    assert not puzzle_integrity.number_label(7, "(2) 17")


def test_the_pair_number_may_have_a_stop_after_its_bracket():
    assert puzzle_integrity.number_label(1, "(1). 1")
    assert puzzle_integrity.number_label(26, "(13). 26")
    assert not puzzle_integrity.number_label(7, "(2). 8")
    assert not puzzle_integrity.number_label(7, "(2).. 7")


def test_a_name_that_is_only_the_pair_number_takes_the_clue_number():
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for k in ("a", "b"):
            folders[k] = pathlib.Path(tmp, k)
            folders[k].mkdir()
            (folders[k] / "listener-0.txt").write_text("A 7 [(2)] Sea mist (3)\n", encoding="utf-8")
        out, forms, why = typed_forms.taken(folders, "listener-0", pathlib.Path(tmp, "plain"), None)
        assert why is None, why
        assert "(2) 7" in str(forms), forms


if __name__ == "__main__":
    _calls.run(globals())
