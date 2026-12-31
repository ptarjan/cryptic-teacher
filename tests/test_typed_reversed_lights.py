"""file_typed_pages: a clue printed as reversed ("43B", "22R") is a turned light, numbered where the page numbers it."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


EXPLAINED = "R=Reversed, but only applies to the actual lights."


def puzzle(numbers):
    entries = [{"number": n, "direction": "across", "length": 4, "position": {"x": 0, "y": y}, "clue": {"text": "Words"}}
               for y, n in enumerate(numbers)]
    return {"dimensions": {"cols": 4, "rows": 2}, "entries": entries}


def test_which_lights_a_label_turns():
    lights = {"22-across", "34-down", "9-across", "9-down", "38-down"}
    def turned(labels, preamble=""):
        return typed.turned_lights(labels, lights, preamble)
    assert turned({"22-across": "22B", "34-down": "34U"}) == ({"22-across", "34-down"}, None)
    assert turned({"22-across": "22R", "34-down": "34 (R)"}, EXPLAINED) == ({"22-across", "34-down"}, None)
    assert turned({"22-across": "22 & 38R"}, EXPLAINED) == ({"38-down"}, None)
    assert turned({"34-down": "34 (R)"}, "All answers are words.") == (set(), None)
    assert turned({"22-across": "22 & 9R"}, EXPLAINED)[1].startswith("held: ")


def test_letter_printed_in_the_square_turns_nothing():
    squares = typed.square_letters([{"x": 0, "y": 1, "text": "B"}, {"x": 2, "y": 1, "shaded": True}], {(1, 0): 5, (0, 0): 4})
    assert squares == {(5, "B")}
    lights = {"4-across", "5-across"}
    assert typed.turned_lights({"5-across": "5B, 4B"}, lights, "", squares) == ({"4-across"}, None)
    laid = puzzle((4, 5)) | {"marked": [{"x": 0, "y": 1, "text": "B"}]}
    assert typed.label_clues(laid, {"5-across": "5B"}) is None
    assert "cells" not in laid["entries"][1] and laid["entries"][1]["label"] == "5B"


def test_number_at_the_far_end():
    rows = ["....", "...."]
    downs = {f"{n}-down" for n in range(1, 5)}
    numbers = {(0, x): x + 1 for x in range(4)} | {(1, 0): 5}
    clued = {"4-across", "5-across", *downs}
    assert typed.printed_lights(rows, numbers, clued, "", [])[2].startswith("clues whose light does not start")
    usual, blank, why = typed.printed_lights(rows, numbers, clued, "", [], turned={"4-across"})
    assert (usual["4-across"], blank, why) == ("1-across", [], None)
    twice = typed.printed_lights(rows, numbers, clued | {"1-across"}, "", [], turned={"4-across"})
    assert twice[2].startswith("clues whose light does not start")


def test_turned_light_keeps_the_printed_numbers():
    laid = puzzle((4, 5))
    laid |= {"squareLabels": [["", "", "", "4"], ["5", "", "", ""]], "numbersInside": True}
    assert typed.label_clues(laid, {"4-across": "4B"}) is None
    turned, plain = laid["entries"]
    assert turned["position"] == {"x": 3, "y": 0} and [c["x"] for c in turned["cells"]] == [3, 2, 1, 0]
    assert "cells" not in plain and laid["squareLabels"][0] == ["", "", "", "4"] and "numbersInside" not in laid


def test_bare_linked_number_is_the_light_that_points_back():
    clues = {"70-down": ("(70U, 21) Chief priest", "8"), "21-across": ("See 70U.", None), "21-down": ("See 19.", None)}
    cells = {"70-down": 3, "21-across": 5, "21-down": 4}
    assert typed.resolved_tails("70-down", clues, cells) == ["21-across"]


def test_italic_words_of_a_clue():
    laid = puzzle((4, 5))
    laid["entries"][0]["clue"]["text"] = "His ghost was here"
    assert typed.slope_clues(laid, {"4-across": "was"}) is None
    assert laid["entries"][0]["clue"]["italics"] == [{"at": 10, "length": 3}]
    assert typed.slope_clues(laid, {"4-across": "is"}).startswith("held: ")
    assert typed.slope_clues(laid, ["5-across"]) is None
    assert laid["entries"][1]["clue"]["italics"] == [{"at": 0, "length": 5}]


def test_two_runs_of_italics_in_one_clue():
    laid = puzzle((4, 5))
    laid["entries"][0]["clue"]["text"] = "Perhaps è troppo raro — and that's troppo!"
    assert typed.slope_clues(laid, {"4-across": ["è troppo raro", "troppo"]}) is None
    assert laid["entries"][0]["clue"]["italics"] == [{"at": 8, "length": 13}, {"at": 35, "length": 6}]
    assert typed.slope_clues(laid, {"4-across": ["troppo"]}).startswith("held: ")
    assert typed.slope_clues(laid, {"4-across": ["raro", "è"]}).startswith("held: ")


def test_one_italic_word_twice_in_a_clue():
    laid = puzzle((4, 5))
    laid["entries"][0]["clue"]["text"] = "The reviewer seen by z walking - z."
    assert typed.slope_clues(laid, {"4-across": ["z", "z"]}) is None
    assert laid["entries"][0]["clue"]["italics"] == [{"at": 21, "length": 1}, {"at": 33, "length": 1}]
    laid["entries"][1]["clue"]["text"] = "The poisoner and dyer in 44z"
    assert typed.slope_clues(laid, {"5-across": ["The", "z"]}) is None
    assert laid["entries"][1]["clue"]["italics"] == [{"at": 0, "length": 3}, {"at": 27, "length": 1}]
    assert typed.slope_clues(laid, {"5-across": "4z"}).startswith("held: ")
    for runs in ("z", ["z"], ["z", "z", "z"], ["walking", "z", "z"]):
        assert typed.slope_clues(laid, {"4-across": runs}).startswith("held: ")


if __name__ == "__main__":
    _calls.run(globals())
