"""A clue's printed counts and references, and a strip under the grid (Listeners 831, 776, 4322, 2423, 1499)."""
import _calls
import _path  # puts tools/ on sys.path
import count_leak
import file_typed_pages as typed
import file_held_copies as held_copies
import interleaved
import puzzle_integrity


def test_an_inner_count_equal_to_the_last_stays(tmp_path):
    page = tmp_path / "x.txt"
    page.write_text("A 16 A variety of ring, not enough for a sorceress (4) as 16 (4)\n", encoding="utf-8")
    clues, why = held_copies.typed_clues([page])
    assert why is None or not why
    assert clues["16-across"] == ("A variety of ring, not enough for a sorceress (4) as 16", "4")


def test_one_lettered_reference_carries_a_bare_one():
    lights = {"1-across", "1-down", "4-down"}
    assert puzzle_integrity.names_lights("Introduced 1A taking 4 up", lights)
    assert not puzzle_integrity.names_lights("Introduced 1A taking 5 up", lights)
    assert not puzzle_integrity.names_lights("Introduced 1 taking 4 up", lights)


def test_the_counts_of_two_answers_are_a_count():
    assert not interleaved.interleaved_clues({"1-across": "Scots long to black active knight (8; 8, two words)"})
    assert interleaved.interleaved_clues({"1-across": "They would only in Yorkshire (two notice a food short words)"})


def test_the_last_variations_count_stays_in_the_words():
    table = {"x-1": {"14-across": 'seen: the line reads "Theme-word B(6). Variations: 35(6), 50(6)" with no count after it'}}
    for said in (("Theme-word B(6). Variations: 35(6), 50", "6"),
                 ("Theme-word B. Variations: 35(6), 50(6)", "6"), ("Another clue 50", "6")):
        got = typed.last_variation("x-1", {"14-across": said}, table)["14-across"]
        assert got == (("Theme-word B(6). Variations: 35(6), 50(6)", None) if "Theme" in said[0] else said)


def test_a_strip_under_the_grid_is_no_unclued_light():
    said = ["enter it in the space provided at the bottom of the diagram"] * 3
    lights = {(1, "across"): [(0, 0), (0, 1), (0, 2)], (2, "across"): [(1, 0), (1, 1)]}
    assert typed.strip_light(["...", "..#"], lights, ["2-across"], said) == {"2-across"}
    assert typed.strip_light(["...", "..#"], lights, ["2-across"], ["no such words"] * 3) == set()
    assert typed.strip_light(["...", "..."], lights, ["2-across"], said) == set()


INVISIBLE = ("Half the across and half the down entries have normal clues and their answers must be encoded. The remaining clues have been encoded. "
             "However, this latter set of coded clues has been written in invisible ink.")


def test_lights_whose_clues_are_in_invisible_ink_are_half_of_each_way():
    lights = dict.fromkeys([(1, "across"), (4, "across"), (1, "down"), (2, "down"), (3, "down"), (5, "down")])
    blank = ["1-across", "2-down", "5-down"]
    assert typed.half_lights(lights, blank, [INVISIBLE] * 3) == set(blank)
    assert not typed.half_lights(lights, blank[:2], [INVISIBLE] * 3) and not typed.half_lights(lights, [*blank, "3-down"], [INVISIBLE] * 3)
    assert not typed.half_lights(lights, ["1-down", "2-down", "5-down"], [INVISIBLE] * 3)   # one across clue lost, one down too many
    assert not typed.half_lights(lights, blank, [INVISIBLE] * 2)
    assert not typed.half_lights(lights, blank, [INVISIBLE, INVISIBLE, INVISIBLE.replace("invisible ink", "capitals")])
    assert not typed.half_lights(lights, blank, [INVISIBLE, INVISIBLE, INVISIBLE.replace("Half the across", "All the across")])


def test_a_number_printed_alone_is_filed_by_the_light_it_heads(tmp_path):
    puzzle = {"id": "x-1", "preamble": INVISIBLE, "entries": [
        {"number": n, "direction": way, "clue": {"text": text}} for n, way, text in
        ((11, "across", "Seen"), (14, "across", ""), (11, "down", ""), (12, "down", "Read"))]}
    (tmp_path / "x.txt").write_text("A 11 Seen (4)\nA 14\nD 11\nD 12 Read (4)\n", encoding="utf-8")
    assert typed.unfiled_lines(puzzle, {"one": tmp_path}, "x", {}) is None
    assert "A 14" in typed.unfiled_lines({**puzzle, "preamble": "Solve the clues."}, {"one": tmp_path}, "x", {})
    puzzle["entries"][3]["clue"]["text"] = ""
    assert "A 14" in typed.unfiled_lines(puzzle, {"one": tmp_path}, "x", {})    # one clue more is lost than the page hides


def test_a_first_answers_count_stays_before_its_light():
    assert count_leak.inside("A variety of ring, not enough for a sorceress (4) as 16", "4") is None
    assert count_leak.inside("Wooded hill (3,4). area", "3,4") == "Wooded hill area"


def test_a_rev_one_reader_typed_against_the_number_is_not_lost():
    puzzle = {"entries": [{"number": 17, "direction": "across", "clue": {"text": "The poet's black!"}}]}
    typings = {"opus": {"17-across": ("rev. The poet's black!", "4")}, "sonnet": {"17-across": ("The poet's black!", "4")}}
    assert typed.marks_said("17rev. The poet's black!")["rev"] == 1
    assert "17-across" in typed.lost_print(puzzle, typings, "")
    puzzle["entries"][0]["label"] = "17rev."
    assert typed.lost_print(puzzle, typings, "") is None


if __name__ == "__main__":
    _calls.run(globals())
