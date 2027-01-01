"""A linked answer that turns from one light into the other where they cross has one letter in that square, and the print
may count it once: "19 and 20 An embarrassing dependent (11)" over 12 squares light by light (Times 3,491)."""
import copy

import _calls
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as archive
import file_held_copies as held_copies
import file_typed_pages as typed
import groups
import puzzle_integrity


def light(number, way, x, y, length, **more):
    return {"number": number, "direction": way, "position": {"x": x, "y": y}, "length": length, "clue": {}, **more}


#: 1 across ends in the square 2 down starts in; 3 across meets neither.
COPY = {"id": "times-99999", "entries": [light(1, "across", 0, 0, 4), light(2, "down", 3, 0, 5), light(3, "across", 0, 2, 2)]}
CELLS = {"1-across": 4, "2-down": 5, "3-across": 2}


def said(count, label="(1, 2D)"):
    return {"1-across": (f"{label} A made-up dependent", count), "2-down": ("See 1.", None), "3-across": ("Fish", "2")}


def test_squares_two_lights_cross_in():
    assert groups.shared_squares(COPY["entries"][:2]) == 1
    assert groups.shared_squares([COPY["entries"][0], COPY["entries"][2]]) == 0
    unplaced = [{k: v for k, v in e.items() if k != "position"} for e in COPY["entries"][:2]]
    assert groups.shared_squares(unplaced) == 0  # lights no grid has placed yet


def test_a_light_named_twice_crosses_nothing_by_it():
    """Guardian 22,575 links "10,12,10": the repeat is no crossing, so its count is still told."""
    across, down = ({"number": n, "direction": way, "length": 3, "position": {"x": 0, "y": y}}
                    for n, way, y in ((1, "across", 0), (2, "down", 5)))
    assert groups.shared_squares([across, down, across]) == 0


def test_a_label_is_borne_out_by_either_count():
    for count, linked in (("9", True), ("8", True), ("7", False), ("10", False)):
        groups_ = typed.link_groups(copy.deepcopy(COPY), said(count))[1]
        assert groups_ == ({"1-across": ["1-across", "2-down"]} if linked else {}), count


def test_lights_that_do_not_cross_are_counted_light_by_light():
    clues = {"1-across": ("(1, 3) A made-up dependent", "5"), "2-down": ("Fish", "5"), "3-across": ("See 1.", None)}
    assert typed.link_groups(copy.deepcopy(COPY), clues)[1] == {}


def test_the_copy_takes_the_count_as_printed():
    linked = copy.deepcopy(COPY)
    linked["entries"][0]["group"], linked["entries"][1]["clue"] = ["1-across", "2-down"], {"text": "See 1 across"}
    clues = {**said("8"), "1-across": ("A made-up dependent", "8")}
    assert held_copies.linked_tails(linked, clues, CELLS) == {"1-across": ["1-across", "2-down"]}
    assert held_copies.linked_tails(linked, {**clues, "1-across": ("A made-up dependent", "7")}, CELLS) == {}


def faults(count, solutions=()):
    head, tail, other = copy.deepcopy(COPY)["entries"]
    head.update(group=["1-across", "2-down"], clue={"text": "A made-up dependent", "enumeration": count})
    tail["clue"] = {"text": "See 1 across"}
    for e, word in zip((head, tail), solutions):
        e["solution"] = word
    puzzle, flags = {"id": "times-99999", "series": "times", "entries": [head, tail, other]}, []
    if solutions:
        puzzle_integrity.check_length(puzzle, [head, tail], flags)
    return flags


def test_the_solved_answer_is_held_to_either_count():
    assert not faults("8", ("POOR", "RELAT")) and not faults("9", ("POOR", "RELAT"))
    assert faults("7", ("POOR", "RELAT"))


def test_a_copy_is_filed_with_either_count():
    for count, fits in (("8", True), ("9", True), ("7", False)):
        puzzle = copy.deepcopy(COPY)
        puzzle["entries"][0].update(group=["1-across", "2-down"], clue={"text": "A made-up dependent", "enumeration": count})
        puzzle["entries"][1]["clue"] = {"text": "See 1 across"}
        puzzle["entries"][2]["clue"] = {"text": "Fish", "enumeration": "2"}
        assert ("1-across" not in archive.count_faults(puzzle)) == fits, count


if __name__ == "__main__":
    _calls.run(globals())
