"""A whole direction whose lights have no clue because the preamble says what they are, in words other than "unclued".

"The across lights are the names of out-of-this-world plant forms ..." (Listeners 1788, 1871), "The across lights are
names of persons ..." (1435), "Across is a continuous substantival phrase ..." (953). The words alone would also fit a
page whose across clues both readers lost, so the page's numbers must bear them out (laid): it numbers the lights of the
other direction only, each of which has its clue, so it has no number a clue of this one could be printed by.
"""
import re

import reconstruct_grid

WAYS = {"across": "down", "down": "across"}
_KINDS = r"(?:names|surnames|titles)"
_TEXT = r"(?:phrase|sentence|quotation|passage|verse|poem)"
#: The sentence that says what all the lights one way are: names of something, or together one text. It starts with them:
#: "six of the across lights are names of ..." is of some alone.
WHOLE = re.compile(rf"(?:^|(?<=[.;:!?])\s+)(?:all\s+(?:of\s+)?)?(?:the\s+)?(across|down)\s+(?:(?:lights|answers|entries|words)\s+"
                   rf"are\s+(?:all\s+)?(?:the\s+)?{_KINDS}\s+of|(?:is|(?:lights|answers|entries|words)\s+(?:are|form|make))\s+"
                   rf"(?:an?|one)\s+(?:[\w-]+\s+){{0,3}}?{_TEXT})\b(?P<rest>.*?)(?=[.;!?](?:\s|$)|$)", re.IGNORECASE)
#: Words that leave some of them out.
SOME = re.compile(r"\b(?:except|excluding|excepting|save|but|apart\s+from|other\s+than|unless|mostly)\b", re.IGNORECASE)


def said(preamble):
    """The one direction ("across" or "down") all of whose lights `preamble` describes (WHOLE), or None: where it describes
    both, leaves some out, or speaks anywhere of a clue, or of some, of that direction."""
    text = " ".join(str(preamble or "").split())
    found = [*WHOLE.finditer(text)]
    ways = {m[1].lower() for m in found}
    if len(ways) != 1 or any(SOME.search(m["rest"]) for m in found):
        return None
    way = ways.pop()
    clue = rf"\b{way}\s+clues?\b|\bclues?\W+(?:(?:to|for|of)\s+)?(?:(?:the|an|each|every|all)\s+)*{way}\b"
    part = rf"\b(?:some|other|others|remaining|rest|most|many|several|few|of)\s+(?:of\s+)?(?:the\s+)?{way}\b"
    return None if re.search(rf"{clue}|{part}", text, re.IGNORECASE) else way


def laid(rows, numbers, clued, preambles, typed=()):
    """The lights ("number-direction", reconstruct_grid.light_cells') of the typed grid `rows` that the page says have no
    clue: all those of one direction, or none at all. `numbers`: {square: printed number}; `clued`: the lights, by those
    numbers, a clue is settled for; `preambles`: the one to file and two readers' or more; `typed`: every light any
    reader has a line for. Each preamble describes that direction (said), no line is typed for it, every printed number
    starts a clued light of the other direction, every light of which has one, and most lights of this one start
    at no number, where a page that clues them numbers each."""
    ways = {said(p) for p in preambles}
    if len(preambles) < 3 or len(ways) != 1 or not (way := ways.pop()) \
            or any(k.endswith(f"-{way}") for k in {*clued, *typed}):
        return set()
    lights = reconstruct_grid.light_cells(rows)
    here, other = ({tuple(c[0]): f"{n}-{d}" for (n, d), c in lights.items() if d == one} for one in (way, WAYS[way]))
    numbered = {tuple(c) for c in numbers}
    if numbered != set(other) or {f"{n}-{WAYS[way]}" for n in numbers.values()} != set(clued):
        return set()
    return set(here.values()) if 2 * len(numbered & set(here)) < len(here) else set()


#: One text that runs on from light to light, so that no bar parts its words.
RUNS_ON = re.compile(rf"^(?:the\s+)?(?:across|down)\b.*?\bcontinuous\s+(?:[\w-]+\s+)?{_TEXT}\b", re.IGNORECASE)


def unbarred(rows, clued, preamble):
    """Whether the typed grid `rows` is rightly without a bar or block (Listener 953): `preamble` says the lights one way
    are one continuous text, and the lights a clue is typed for, `clued` by the grid's own numbers, are all those the
    other way, each the grid's whole width or height. A bar across one of those left out of the typing would start
    a light more, with a clue of its own."""
    text = " ".join(str(preamble or "").split())
    way = said(text)
    if not way or {ch for row in rows for ch in row} != {"."} or not any(RUNS_ON.search(m[0].strip()) for m in WHOLE.finditer(text)):
        return False
    return set(clued) == {f"{n}-{d}" for n, d in reconstruct_grid.light_cells(rows) if d == WAYS[way]}
