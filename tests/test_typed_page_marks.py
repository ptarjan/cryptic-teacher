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


def test_a_first_answers_count_stays_before_its_light():
    assert count_leak.inside("A variety of ring, not enough for a sorceress (4) as 16", "4") is None
    assert count_leak.inside("Wooded hill (3,4). area", "3,4") == "Wooded hill area"


if __name__ == "__main__":
    _calls.run(globals())
