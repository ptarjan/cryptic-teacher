"""One clue the page prints for two lights is filed once, the second light pointing at the first."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


def test_second_light_points_at_the_first():
    words = "Remonstratory end of possible Virgines."
    got = ft.paired_clues({"36-down": (words, None), "37-down": (f"(36 and 37 rev.) {words}", None)})
    assert got["36-down"] == (f"(36 and 37 rev.) {words}", None)
    assert got["37-down"] == ("See 36", None)


def test_the_pointer_carries_the_heads_mark():
    filed = {"36-down": "(36 and 37 rev.) Words.", "37-down": "See 36", "38-down": "See 36"}
    assert ft.paired_head("37-down", filed) == filed["36-down"]
    assert ft.paired_head("38-down", filed) == ""


def test_other_words_are_left():
    clues = {"36-down": ("One thing.", None), "37-down": ("(36 and 37 rev.) Another.", None)}
    assert ft.paired_clues(clues) == clues


if __name__ == "__main__":
    import _calls


if __name__ == "__main__":
    _calls.run(globals())
