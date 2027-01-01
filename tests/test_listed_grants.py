#!/usr/bin/env python3
# Grants that name their clues some way the lights can be held to: by the labels of two diagrams (Guardian 20740), and by the
# letters each clue gives its light at one step (Listener 1644). And the two preambles' words for a definition and a mixture.
import _path  # puts tools/ on sys.path
import copy
import sys

import definitions
import preamble_grants as pg
import wordplay_values
from _check import fails, quiet as check


def light(number, direction, label=None, text="", solution=None):
    return {"number": number, "direction": direction, "length": len(solution or "CAT"), **({"label": label} if label else {}),
            "clue": {"text": text}, **({"solution": solution} if solution else {})}


says = ("Solutions include every item from the works; their clues (which are partial), grouped in order, are:— 16ac(A), 2(B) 13(B); "
        "and 18d(B). Some clues at the same number are run together.")
two = {"id": "x-1", "preamble": says, "entries": [
    light(31, "across", "16A A"), light(16, "down", "16D A"), light(10, "down", "2D B"), light(28, "across", "13A B"),
    light(36, "across", "18A B"), light(36, "down", "18D B"), light(13, "down", "5D B")]}
want = ["31-across", "10-down", "28-across", "36-down"]
listed = pg.listed_partial(two)
check("the printed labels are read as the lights that carry them", listed and listed["clues"] == want)
guess = {"grants": ["noDefinition"], "clues": ["16-down", "13-down"], "words": "their clues (which are partial)"}
other = {"grants": ["partnerClue"], "words": "Some clues at the same number are run together"}
reader = {"grants": ["noDefinition"], "clues": ["16-down"], "words": "clues (which are partial), grouped in order, are:— 16ac(A)"}
check("a reader's guess gives way, and its other grants stay", pg.with_squares_read(two, [reader, other]) == [other, listed])
check("the guess is refused", "labels printed" in " ".join(pg.problems({**two, "preambleGrants": [reader]})))
check("the reading is not", pg.problems({**two, "preambleGrants": [listed]}) == [])
check("nothing is read where a label is two lights'", pg.listed_partial({**two, "preamble": says.replace("16ac(A)", "16(A)")}) is None)
linked = {**two, "preamble": says.replace("16ac(A), 2(B)", "16(A) 2(B), 2(B)"),
          "entries": [{**e, "group": ["16-down", "10-down"]} if e["number"] == 16 else e for e in two["entries"]]}
check("but where it is linked to the answer's other light, that one is", (pg.listed_partial(linked) or {}).get("clues") == ["16-down", *want[1:]])
check("nor where it is none's", pg.listed_partial({**two, "preamble": says.replace("16ac(A)", "17(A)")}) is None)

WORDS = "The other kind of clue is, on the face of it, entirely otiose"
SPELT = "Oaks by the nine are"
step = "OAKSBYTHENINEARE"[::5]
otiose = {"id": "x-2", "preamble": WORDS + ".", "entries": [light(1, "across", text=SPELT, solution=step),
                                                           light(2, "across", text="A plain clue for a cat", solution="CAT")],
          "preambleGrants": [{"grants": ["noDefinition", "regular"], "clues": ["1-across"], "words": WORDS}]}
check("letters at one step pass", pg.problems(otiose) == [])


def with_(**change):
    new = copy.deepcopy(otiose)
    new["entries"][0].update(change.get("first", {}))
    new["preambleGrants"][0].update(change.get("grant", {}))
    return " ".join(pg.problems(new))


check("a wrong answer is refused", "do not spell" in with_(first={"solution": "OYNX"}))
check("a clue that is no such clue is refused", "do not spell" in with_(grant={"clues": ["1-across", "2-across"]}))
check("one left out is refused", "leaves out 1-across" in " ".join(pg.problems({**otiose, "entries": otiose["entries"] + [
    light(3, "across", text=SPELT, solution=step)], "preambleGrants": [{**otiose["preambleGrants"][0], "clues": ["3-across"]}]})))
check("every clue is named", "names by id" in with_(grant={"clues": ["across"]}))
pick = {"op": "regular", "parts": [{"words": SPELT}]}
check("a step of five is the preamble's alone", step not in wordplay_values.values(pick) and step in wordplay_values.values({**pick, "device": True}))

for said in ("include a definition which consists mostly of one word, but may have up to six consecutive words, and a mixture of the letters of the light",
             "which include a definition (generally of two or more words) and a ‘hidden mixture’", "each contain a definition and a letter mixture"):
    check(f"a mixture clue: {said}", definitions.MIXTURE_CLUE.search(said))
for said in ("include a definition which is misprinted, and a mixture of entries", "include a definition (or two) and a normal wordplay",
             "include a definition which is normal; and a mixture of the letters of the light"):
    check(f"none: {said}", not definitions.MIXTURE_CLUE.search(said))
check("two clues joined together", pg.TWO_CLUES.search("One kind consists of two clues joined together consecutively"))

sys.exit(1 if fails else 0)
