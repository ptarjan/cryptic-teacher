"""Lights named by the letters of the squares they begin and end in (tools/end_letters.py; Listener 1328)."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import dashes
import end_letters as el
import enumeration
import source_rows

PREAMBLE = ("F (x, y) is a function of x and y such that F (11,3) = 0. Each of the lights A, B, etc., is a number of two digits and is entered in the "
            "diagram, its position being indicated in the second column below by the reference letter of its first and last digits respectively.")
ROWS, LETTERS = ["..", ".."], {(0, 0): "a", (0, 1): "b", (1, 0): "c", (1, 1): "d"}


def lines(*texts):
    return [{"label": "ABCDEF"[n], "clue": {"text": text}} for n, text in enumerate(texts)]


def puzzle(*texts):
    return el.puzzle_of({"id": "x", "dimensions": {"cols": 2, "rows": 2}}, ROWS, lines(*texts), LETTERS, PREAMBLE)


def test_the_lights_run_between_their_letters():
    got, why = puzzle("a \u2014 b F (3, 1)", "d \u2014 c F (6, 1)", "c \u2014 b 4")
    assert why is None and el.faults(got) == []
    assert [e.get("cells") for e in got["entries"]] == [
        None, [{"x": 1, "y": 1}, {"x": 0, "y": 1}], [{"x": 0, "y": 1}, {"x": 1, "y": 0}]]
    assert got["squareLabels"] == [["a", "b"], ["c", "d"]] and [e["label"] for e in got["entries"]] == ["A", "B", "C"]
    moved = copy.deepcopy(got)
    moved["entries"][1]["cells"].reverse()
    assert el.faults(moved)


def test_a_wrong_page_is_refused():
    for texts in (("a \u2014 e 1", "c \u2014 d 2"), ("a \u2014 b 1", "b \u2014 a 2", "c \u2014 d 3"), ("a \u2014 b 1",), ("F (3, 1)", "c \u2014 d 2")):
        assert puzzle(*texts)[1], texts
    three = [["a", "b", "c"]]
    assert "3 squares" in el.laid(three, lines("a \u2014 c 1"), PREAMBLE)[1]
    assert el.laid([["a", "a"]], lines("a \u2014 b 1"), PREAMBLE)[1]
    assert not el.said("Each light is a number of two digits.") and not el.faults({"preamble": "", "entries": []})


def test_the_value_of_a_function_is_no_count():
    assert enumeration.ends_on_function("d \u2014 c F (6, 1)", PREAMBLE) and enumeration.ends_on_function("\u221a[1 + F (10, 1)]", PREAMBLE)
    assert not enumeration.ends_on_function("Words (6, 1)", PREAMBLE) and not enumeration.ends_on_function("F (6, 1)", "A puzzle.")
    assert enumeration.disagrees({"text": "[Words (10, 1)]"}, {2}) == "10, 1"     # not seen printed so


def test_its_numbers_and_dashes():
    got, _ = puzzle("a \u2014 b F (3, 1)", "d \u2014 c 7")
    assert source_rows.numbers_stated(got)
    assert dashes.normalise({**got, "numeric": True})["entries"][0]["clue"]["text"] == "a \u2014 b F (3, 1)"
    assert "\u2212" in dashes.normalise({**got, "numeric": True, "preamble": ""})["entries"][0]["clue"]["text"]


if __name__ == "__main__":
    test_the_lights_run_between_their_letters()
    test_a_wrong_page_is_refused()
    test_the_value_of_a_function_is_no_count()
    test_its_numbers_and_dashes()
    print("ok: lights named by the letters of their ends")
