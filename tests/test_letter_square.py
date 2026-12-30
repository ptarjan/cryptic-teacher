# A number in a square of its own, at which the preamble has one letter entered, wants no clue (Listener 3664's 30); an "R"
# in a joint head turns the light that points back to it (Listener 1497's "65 & 60R").
#
#     python3 tests/test_letter_square.py
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


SAID = "solvers should enter at 30 the one letter which has not started a name."


def test_a_letter_entered_at_a_lone_square():
    lights = {(1, "across"): [(0, 0), (0, 1)]}
    assert typed.letter_squares(SAID, {1: (0, 0), 30: (2, 2)}, lights) == {30}
    assert typed.letter_squares(SAID, {1: (0, 0), 30: (0, 1)}, lights) == set()
    assert typed.letter_squares("Enter at 30 the answer.", {30: (2, 2)}, lights) == set()


def test_a_joint_heads_r_turns_the_pointer():
    lights = {"60-across": {"clue": {"text": "Clothes cast off"}}, "60-down": {"clue": {"text": "See 65"}},
              "65-down": {"clue": {"text": "Puts the lid on"}}}
    assert typed.turned_lights({"65-down": "65 & 60R"}, lights, "R = reversed") == ({"60-down"}, None)
    lights["60-down"]["clue"]["text"] = "Another"
    assert typed.turned_lights({"65-down": "65 & 60R"}, lights, "R = reversed")[0] is None


def test_a_typed_head_is_not_kept_beside_its_label():
    entry = {"number": 6, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}, "clue": {"text": "(6, 45) Turn up"}}
    laid = {"dimensions": {"cols": 1, "rows": 3}, "entries": [entry]}
    assert typed.label_clues(laid, {"6-down": "6 & 45"}) is None
    assert entry["clue"]["text"] == "Turn up"


if __name__ == "__main__":
    _calls.run(globals())
