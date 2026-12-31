"""A page that has some answers entered in cipher, two letters for each (Listener 3258: "A 5x5 cipher-square consists of an eleven-letter
key-word followed by the rest of the alphabet in alphabetical order. The letter I does service for both I and J. The cipher uses two-letter
combinations of A,B,C,D and E to identify each letter's row and column").

The puzzle files `cipher`: {"key": "ENDOPLASMIC", "words": the preamble's own}. The key-word is the solver's to find, so it comes with the
solve and is held to what the page prints of it: how many letters it has, no letter twice, and an answer in cipher at every light of two
squares to a letter of its clue's count, and at no other. An `encipher` step is then worked out letter by letter."""
import re

import enumeration
import groups
import preamble_grants

_MANY = {word: n for n, word in enumerate("five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split(), 5)}
STATED = re.compile(r"\b(?:5x5|five-by-five) cipher-square consists of an? (?P<many>" + "|".join(_MANY) + r")-letter key-?word followed by the rest of "
                    r"the alphabet in alphabetical order\b.*\bI does service for both I and J\b.*\btwo-letter combinations of A, ?B, ?C, ?D and E "
                    r"to identify each letter[’']s row and column\b", re.I | re.S)
SIDE = "ABCDE"


def key_length(puzzle):
    """How many letters the preamble says the key-word has, or None on a page of no such square."""
    said = STATED.search(preamble_grants.stated(puzzle or {}))
    return said and _MANY[said["many"].lower()]


def square(key):
    """{letter: its row and column} of the square of the key-word `key`, whose letters differ and are not J."""
    letters = key + "".join(ch for ch in "ABCDEFGHIKLMNOPQRSTUVWXYZ" if ch not in key)
    return {ch: SIDE[n // 5] + SIDE[n % 5] for n, ch in enumerate(letters)}


def enciphers(puzzle):
    """The `encipher` op of a puzzle that files `cipher`."""
    places = square(puzzle["cipher"]["key"])
    return lambda before, after: after == "".join(places.get("I" if ch == "J" else ch, "?") for ch in before)


def faults(puzzle):
    """What is wrong with the `cipher` a puzzle files, and with which of its solved lights are in it."""
    if "cipher" not in puzzle:
        return []
    key, many = puzzle["cipher"]["key"], key_length(puzzle)
    if not many:
        return ["cipher: the preamble describes no square of a key-word and the rest of the alphabet"]
    out = []
    if " ".join(puzzle["cipher"]["words"].split()) not in " ".join(preamble_grants.stated(puzzle).split()):
        out.append("cipher: its `words` are not in the preamble")
    if len(key) != many or len(set(key)) != many or not re.fullmatch("[A-IK-Z]+", key):
        out.append(f"cipher: the key-word has {many} letters, no two alike and none a J, and {key} is not that")
    for e in puzzle.get("entries") or []:
        count = sum(enumeration.counts((e.get("clue") or {}).get("enumeration")))
        steps = (e.get("alteration") or {}).get("steps") or []
        if e.get("solution") and count and (e["length"] == 2 * count) != (steps == [{"op": "encipher"}]):
            out.append(f"{groups.entry_id(e)}: an answer in cipher takes two squares a letter, and its clue counts {count} for {e['length']} squares")
    return out
