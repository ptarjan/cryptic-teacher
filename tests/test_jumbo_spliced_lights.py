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
    print("ok")


if __name__ == "__main__":
    main()
