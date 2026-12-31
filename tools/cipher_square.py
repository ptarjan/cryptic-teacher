"""A page that has some answers entered in cipher, two letters for each (Listener 3258: "A 5x5 cipher-square consists of an eleven-letter
key-word followed by the rest of the alphabet in alphabetical order. The letter I does service for both I and J. The cipher uses two-letter
combinations of A,B,C,D and E to identify each letter's row and column").

The puzzle files `cipher`: {"key": "ENDOPLASMIC", "words": the preamble's own}. The key-word is the solver's to find, so it comes with the
solve and is held to what the page prints of it: how many letters it has, no letter twice, and an answer in cipher at every light of two
squares to a letter of its clue's count, and at no other. An `encipher` step is then worked out letter by letter.

Another page marks with a star the clues whose answers go in in a code that it does not describe, two letters for each (Listener 3240, "the
answers to the four asterisked clues must be entered in code"; its printed solution has "A=TH; N=IS; D=GR; L=EA; E=TA; T=CC; U=OM; S=PT").
It files `cipher`: {"pairs": {"A": "TH", ...}, "words": the preamble's own}. The answers in code are then those of the starred clues, as many
as the preamble says and no other, and every pair is one that an answer uses, unless the puzzle is not solved."""
import re

import enumeration
import groups
import preamble_grants

_MANY = {word: n for n, word in enumerate("five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split(), 5)}
STATED = re.compile(r"\b(?:5x5|five-by-five) cipher-square consists of an? (?P<many>" + "|".join(_MANY) + r")-letter key-?word followed by the rest of "
                    r"the alphabet in alphabetical order\b.*\bI does service for both I and J\b.*\btwo-letter combinations of A, ?B, ?C, ?D and E "
                    r"to identify each letter[’']s row and column\b", re.I | re.S)
SIDE = "ABCDE"
_STARS = {word: n for n, word in enumerate("two three four five six seven eight nine ten eleven twelve".split(), 2)}
STARRED = re.compile(r"\banswers to the (?P<many>" + "|".join(_STARS) + r") (?:asterisked|starred) clues must be entered in code\b", re.I)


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
    if pairs := puzzle["cipher"].get("pairs"):
        return lambda before, after: after == "".join(pairs.get(ch, "?") for ch in before)
    places = square(puzzle["cipher"]["key"])
    return lambda before, after: after == "".join(places.get("I" if ch == "J" else ch, "?") for ch in before)


def pair_faults(puzzle):
    """What is wrong with a `cipher` of `pairs`, but for the lights' lengths."""
    said, pairs = STARRED.search(preamble_grants.stated(puzzle)), puzzle["cipher"]["pairs"]
    if not said or "key" in puzzle["cipher"]:
        return ["cipher: the preamble has no answers to starred clues entered in code"]
    out = []
    if not all(re.fullmatch("[A-Z]", ch) and re.fullmatch("[A-Z]{2}", two) for ch, two in pairs.items()) or len(set(pairs.values())) != len(pairs):
        out.append("cipher: `pairs` does not give each letter two letters of its own")
    entries = puzzle.get("entries") or []
    starred = {groups.entry_id(e): e for e in entries if ((e.get("clue") or {}).get("text") or "").startswith("*")}
    if len(starred) != _STARS[said["many"].lower()]:
        out.append(f"cipher: the preamble has {said['many']} answers in code, and the clues with a star are {sorted(starred)}")
    coded = {groups.entry_id(e): e["alteration"].get("from") or "" for e in entries
             if {"op": "encipher"} in ((e.get("alteration") or {}).get("steps") or [])}
    if stray := {groups.entry_id(e) for e in entries if e.get("solution") and (groups.entry_id(e) in starred) != (groups.entry_id(e) in coded)}:
        out.append(f"cipher: the answers in code are those of the clues with a star, and {sorted(stray)} are one and not the other")
    if entries and all(e.get("solution") for e in entries) and (idle := sorted(set(pairs) - set("".join(coded.values())))):
        out.append(f"cipher: no answer in code has the letters {idle}, so nothing in the grid shows their pairs")
    return out


def faults(puzzle):
    """What is wrong with the `cipher` a puzzle files, and with which of its solved lights are in it."""
    if "cipher" not in puzzle:
        return []
    paired = "pairs" in puzzle["cipher"]
    key, many = puzzle["cipher"].get("key") or "", key_length(puzzle)
    if not many and not paired:
        return ["cipher: the preamble describes no square of a key-word and the rest of the alphabet"]
    out = pair_faults(puzzle) if paired else []
    if " ".join(puzzle["cipher"]["words"].split()) not in " ".join(preamble_grants.stated(puzzle).split()):
        out.append("cipher: its `words` are not in the preamble")
    if not paired and (len(key) != many or len(set(key)) != many or not re.fullmatch("[A-IK-Z]+", key)):
        out.append(f"cipher: the key-word has {many} letters, no two alike and none a J, and {key} is not that")
    for e in puzzle.get("entries") or []:
        count = sum(enumeration.counts((e.get("clue") or {}).get("enumeration")))
        steps = (e.get("alteration") or {}).get("steps") or []
        if e.get("solution") and count and (e["length"] == 2 * count) != (steps == [{"op": "encipher"}]):
            out.append(f"{groups.entry_id(e)}: an answer in cipher takes two squares a letter, and its clue counts {count} for {e['length']} squares")
    return out
