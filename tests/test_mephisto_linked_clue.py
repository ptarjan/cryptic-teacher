"""A Mephisto linked clue ("12, 13 ... (13, two words)") goes to its lights only where its count fills them."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


LENGTHS = {"12-across": 7, "13-across": 6, "25-across": 6, "25-down": 6, "3-down": 5}
CLUES = {"12-across": ("(12, 13) Crept round river (13, two words)", None), "13-across": ("See 12", None),
         "25-across": ("(25, 25D) Doubled custom", "12"), "25-down": ("See 25 across", None), "3-down": ("Plain", "5")}


def test_a_linked_clue_goes_to_its_lights_where_its_count_fills_them():
    clues, groups, why = typed.mephisto_linked(LENGTHS, CLUES)
    assert why is None and groups == {"12-across": ["12-across", "13-across"], "25-across": ["25-across", "25-down"]}
    assert clues["12-across"] == ("Crept round river (13, two words)", None) and clues["25-across"] == ("Doubled custom", "12")


def test_a_count_that_does_not_fill_the_lights_is_held():
    assert "count at 12-across" in typed.mephisto_linked({**LENGTHS, "13-across": 5}, CLUES)[2]
    assert typed.mephisto_linked(LENGTHS, {**CLUES, "13-across": ("Words of its own", "6")})[2].startswith("held: ")


if __name__ == "__main__":
    _calls.run(globals())
