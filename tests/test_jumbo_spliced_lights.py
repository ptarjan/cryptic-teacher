"""gale_jumbo_read.spliced_lights / held_mended: a held Jumbo whose clues swapped a column's second lines takes the reread's."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import gale_jumbo_read as jr


def entry(n, way, text):
    return {"number": n, "direction": way, "length": 6, "clue": {"text": text}}


def main():
    old = {"entries": [entry(1, "across", "Chairman who works padding upsetting auntie (6)"),
                       entry(1, "down", "Member of Christian community auntie"),
                       entry(2, "down", "Is one both attractive and lucky?"),
                       entry(3, "down", "Dogmatic reader set fire to period")]}
    now = {(1, "across"): {"text": "Chairman who works padding around?"},
           (1, "down"): {"text": "Member of Christian community upsetting auntie"},
           (2, "down"): {"text": "Is one both attractive and lucky?"},
           (3, "down"): {"text": "Dogmatic reader set fire to period record"}}
    got = jr.spliced_lights(old, now)
    assert got == {(1, "across"), (1, "down"), (3, "down")}, got
    # no move of words between clues: nothing is taken for a splice, a cut-short clue alone is not one
    old2 = {"entries": [entry(3, "down", "Dogmatic reader set fire to period")]}
    assert jr.spliced_lights(old2, {(3, "down"): {"text": "Dogmatic reader set fire to period record"}}) == set()
    # one common word misread in two unrelated clues is no move: each held clue keeps its own text
    old3 = {"entries": [entry(4, "across", "Drink the wine (5)"), entry(5, "down", "Sailor in boat")]}
    now3 = {(4, "across"): {"text": "Drink wine"}, (5, "down"): {"text": "Sailor in the boat"}}
    assert jr.spliced_lights(old3, now3) == set()
    # a printed tail that left one clue and arrived at the end of another, the rest of each agreeing
    old5 = {"entries": [entry(6, "across", "Pitch black before the sun rises (5)"), entry(7, "down", "Gloomy cellar")]}
    now5 = {(6, "across"): {"text": "Pitch black"}, (7, "down"): {"text": "Gloomy cellar before the sun rises"}}
    assert jr.spliced_lights(old5, now5) == {(6, "across"), (7, "down")}
    # the same run arriving mid-clue, or the other clue's own words changed besides: not a move
    now6 = {(6, "across"): {"text": "Pitch black"}, (7, "down"): {"text": "Gloomy before the sun rises cellar"}}
    assert jr.spliced_lights(old5, now6) == set()
    print("ok")


if __name__ == "__main__":
    main()
