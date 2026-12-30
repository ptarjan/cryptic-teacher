# An answer that reads one light several times (FT 9,383's SOMETHING OLD, SOMETHING NEW ...) is linked in the label's order.
#
#     python3 tests/test_label_repeats_its_light.py
import _calls
import _path  # puts tools/ on sys.path
import file_held_copies as held


CELLS = {"26-across": 9, "7-across": 3, "7-down": 6, "28-across": 3, "10-across": 9}
CLUES = {"26-across": (",7,26,28 A little gold leaf novelty", "9,3,9,3"), "7-across": ("A flag", "3"), "7-down": ("Nervous", "2,4"),
         "28-across": ("(28, 10) Altered will written in Greek", "3,9"), "10-across": ("See 28", None)}


def linked(clues):
    entries = [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": n} for k, n in CELLS.items()]
    said, laid = held.label_links({"id": "x", "entries": entries}, clues)
    return said, {held.light_of(e): e for e in laid["entries"]}


def test_a_label_that_names_its_own_light_again_is_a_group_that_repeats_it():
    said, by = linked(CLUES)
    assert said["26-across"] == ("A little gold leaf novelty", "9,3,9,3")
    assert by["26-across"]["group"] == ["26-across", "7-across", "26-across", "28-across"]
    assert by["26-across"]["selfClued"] == ["7-across", "28-across"]
    assert by["28-across"]["group"] == ["28-across", "10-across"]


def test_a_count_that_does_not_give_each_light_its_part_links_nothing():
    said, by = linked({**CLUES, "26-across": (CLUES["26-across"][0], "9,3,8,4")})
    assert "group" not in by["26-across"] and said["26-across"][0].startswith(",7,26")


if __name__ == "__main__":
    _calls.run(globals())
