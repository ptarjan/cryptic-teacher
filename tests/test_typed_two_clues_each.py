"""A page that prints two clues under each across number, the second's light a down left to find, beside another crossword (made up)."""
import _calls
import _path  # puts tools/ on sys.path

import file_typed_pages as typed
import interleaved

SAID = ("Each clue is really two clues side by side. One answer is to be entered at the across number given and the other as an "
        "intersecting down.")
LIGHTS = {"1-across", "4-across", "1-down", "2-down"}


def test_the_down_lights_are_those_of_the_second_answers():
    down = {"1-down", "2-down"}
    assert typed.second_answers(SAID, LIGHTS, down) and typed.accounts_for(SAID, down, LIGHTS)
    # one down light clued, an across light with no clue, or more down lights than clues to give them answers
    assert not typed.second_answers(SAID, LIGHTS, {"1-down"})
    assert not typed.second_answers(SAID, LIGHTS, down | {"4-across"})
    assert not typed.second_answers(SAID, LIGHTS | {"3-down"}, down | {"3-down"})
    # a page that says nothing of where the second answer goes
    assert not typed.second_answers("Each clue is really two clues side by side.", LIGHTS, down)


OURS = {f"{n}-across": (words, "5") for n, words in enumerate(
    ["Pale yellow", "Small boat", "Garden tool", "Musical note", "Roman garment", "River mouth"], 1)}
THEIRS = {f"{n}-across": (words, "5") for n, words in enumerate(
    ["Sailor trips over hidden treasure", "Doctor takes back old painting", "Nothing left in empty kettle",
     "Strange noise upset teacher", "Queen follows soldier round", "Fish swimming under bridge"], 1)}


def test_our_reading_is_of_the_crossword_beside_it():
    two = {"opus": THEIRS, "sonnet": dict(THEIRS)}
    assert typed.anothers_reading(OURS, two)
    # one reader alone, or too few lights with words in both
    assert not typed.anothers_reading(OURS, {"opus": THEIRS})
    few = dict(list(OURS.items())[:typed.ANOTHERS_SHARED - 1])
    assert not typed.anothers_reading(few, two)
    # one clue of ours that either reader typed, if under another light, is this page's
    assert not typed.anothers_reading({**OURS, "3-across": ("Strange noise upset the teacher", "5")}, two)
    assert not typed.anothers_reading(OURS, {**two, "sonnet": {**THEIRS, "9-down": ("Small boat", "5")}})


def test_a_count_of_one_word_of_two_is_no_other_columns_line():
    clue = "Watch over contract to find cathedral (6; one of two words)"
    assert not interleaved._COUNT_WITH_WORDS.search(clue)
    assert interleaved._COUNT_WITH_WORDS.search("Watch over contract (6; find one of the words)")
    assert interleaved._COUNT_WITH_WORDS.search("Watch over contract (two notice a food short words)")


if __name__ == "__main__":
    _calls.run(globals())
