"""A whole direction whose lights have no clue because the preamble says what they are, in words other than "unclued".

"The across lights are the names of out-of-this-world plant forms ..." (Listeners 1788, 1871), "The across lights are
names of persons ..." (1435), "Across is a continuous substantival phrase ..." (953), "Many science fiction characters
might ... The across lights are such characters" (1326). The words alone would also fit a page whose across clues both
readers lost, so the page's numbers must bear them out (laid): it numbers the lights of the other direction only, each of
which has its clue, so it has no number a clue of this one could be printed by.

Or it counts a chain of them: "the word chain (Nos. 1-27) made up of thirty ... four-letter across words ... these unclued
words" (Listener 857). The chain's own number may then stand where no other light starts, as its last one does there, and
the count must be the grid's (chained).
"""
import re

import reconstruct_grid
import unclued_counts

WAYS = {"across": "down", "down": "across"}
_KINDS = r"(?:names|surnames|titles)"
#: "such characters", of what the preamble has told of before (told_before).
_SUCH = r"such\s+(?P<such>[a-z]+)"
_TEXT = r"(?:phrase|sentence|quotation|passage|verse|poem)"
#: The sentence that says what all the lights one way are: names of something, or together one text. It starts with them:
#: "six of the across lights are names of ..." is of some alone.
WHOLE = re.compile(rf"(?:^|(?<=[.;:!?])\s+)(?:all\s+(?:of\s+)?)?(?:the\s+)?(across|down)\s+(?:(?:lights|answers|entries|words)\s+"
                   rf"are\s+(?:all\s+)?(?:(?:the\s+)?{_KINDS}\s+of|{_SUCH})|(?:is|(?:lights|answers|entries|words)\s+(?:are|form|make))\s+"
                   rf"(?:an?|one)\s+(?:[\w-]+\s+){{0,3}}?{_TEXT})\b(?P<rest>.*?)(?=[.;!?](?:\s|$)|$)", re.IGNORECASE)
#: Words that leave some of them out.
SOME = re.compile(r"\b(?:except|excluding|excepting|save|but|apart\s+from|other\s+than|unless|mostly)\b", re.IGNORECASE)
#: What any light holds: "such words" says how the answers are treated, and not what they are, and they may have clues.
ANY_LIGHT = re.compile(r"(?:clue|light|answer|entr(?:y|ie)|solution|word|letter|one)s?", re.IGNORECASE)


def told_before(text, m):
    """Whether the sentence `m` (WHOLE) of `text` says what its lights are: outright, or as "such" things, of a kind
    (not ANY_LIGHT) the words before it name by that very noun."""
    such = m["such"]
    return not such or not ANY_LIGHT.fullmatch(such) and bool(re.search(rf"\b{such}\b", text[:m.start()], re.IGNORECASE))


def said(preamble):
    """The one direction ("across" or "down") all of whose lights `preamble` describes (WHOLE), or None: where it describes
    both, leaves some out, or speaks anywhere of a clue, or of some, of that direction."""
    text = " ".join(str(preamble or "").split())
    found = [*WHOLE.finditer(text)]
    ways = {m[1].lower() for m in found}
    if len(ways) != 1 or not all(told_before(text, m) for m in found) or any(SOME.search(m["rest"]) for m in found):
        return None
    way = ways.pop()
    clue = rf"\b{way}\s+clues?\b|\bclues?\W+(?:(?:to|for|of)\s+)?(?:(?:the|an|each|every|all)\s+)*{way}\b"
    part = rf"\b(?:some|other|others|remaining|rest|most|many|several|few|of)\s+(?:of\s+)?(?:the\s+)?{way}\b"
    return None if re.search(rf"{clue}|{part}", text, re.IGNORECASE) else way


def agreed(preambles):
    """The direction every one of `preambles`, the one to file and two readers' or more, describes (said), or None."""
    ways = {said(p) for p in preambles}
    return ways.pop() if len(preambles) >= 3 and len(ways) == 1 else None


def laid(rows, numbers, clued, preambles, typed=()):
    """The lights ("number-direction", reconstruct_grid.light_cells') of the typed grid `rows` that the page says have no
    clue: all those of one direction, or none at all. `numbers`: {square: printed number}; `clued`: the lights, by those
    numbers, a clue is settled for; `preambles`: the one to file and two readers' or more; `typed`: every light any
    reader has a line for. Each preamble describes that direction (said), no line is typed for it, every printed number
    starts a clued light of the other direction, every light of which has one, and most lights of this one start
    at no number, where a page that clues them numbers each. Or the lights of a chain they count (chained): every clued
    light is of the other direction, all whose lights are clued, and a number that starts none of those starts a word of the chain."""
    chain, links, _ = chained(rows, numbers, preambles)
    if chain:
        return links if chain_laid(rows, numbers, clued, chain, links, typed) else set()
    if not (way := agreed(preambles)) or any(k.endswith(f"-{way}") for k in {*clued, *typed}):
        return set()
    lights = reconstruct_grid.light_cells(rows)
    here, other = ({tuple(c[0]): f"{n}-{d}" for (n, d), c in lights.items() if d == one} for one in (way, WAYS[way]))
    numbered = {tuple(c) for c in numbers}
    if numbered != set(other) or {f"{n}-{WAYS[way]}" for n in numbers.values()} != set(clued):
        return set()
    return set(here.values()) if 2 * len(numbered & set(here)) < len(here) else set()


def chain_laid(rows, numbers, clued, way, links, typed):
    """Whether the lights of `rows` beside the chain `links` are all of the other direction than `way`, each with a clue, no
    line is typed for one of the chain's direction, and each printed number starts a light of either."""
    lights = reconstruct_grid.light_cells(rows)
    others = {tuple(c[0]): numbers.get(tuple(c[0])) for (n, d), c in lights.items() if f"{n}-{d}" not in links}
    firsts = {tuple(c[0]) for (n, d), c in lights.items() if f"{n}-{d}" in links}
    return (all(d != way for (n, d) in lights if f"{n}-{d}" not in links) and not any(k.endswith(f"-{way}") for k in {*clued, *typed})
            and {f"{n}-{WAYS[way]}" for n in others.values()} == set(clued) and {tuple(c) for c in numbers} <= {*others, *firsts})


#: A chain of words counted by their length and direction: "the word chain (Nos. 1-27) made up of thirty contiguous though
#: not necessarily successive four-letter across words".
CHAIN = re.compile(r"\bchain\b(?:\s*\((?:Nos?\.?|numbers)\s*(?P<first>\d+)\s*[-\u2013\u2014]\s*(?P<last>\d+)\))?,?\s+(?:made\s+up|composed|consisting)\s+of\s+"
                   rf"(?P<count>{unclued_counts.COUNT})\s+(?:[\w-]+\s+){{0,6}}?(?P<size>{unclued_counts.COUNT})-letter\s+(?P<way>across|down)\s+"
                   rf"{unclued_counts.LIGHTS}\b", re.IGNORECASE)
#: That chain's words said to have no clue.
CHAIN_UNCLUED = re.compile(r"\b(?:these|the|all|such)\s+un-?clued\s+words\b|\bwords\s+(?:are|is)\s+(?:all\s+)?un-?clued\b", re.IGNORECASE)


def chain_said(preamble):
    """(direction, number of words, their length, first and last number or None) of the one chain `preamble` counts
    (CHAIN) and calls unclued, or None: also where it speaks of a clue of that direction."""
    text = " ".join(str(preamble or "").split())
    found = [*CHAIN.finditer(text)]
    if len(found) != 1 or not CHAIN_UNCLUED.search(text[found[0].end():]):
        return None
    m = found[0]
    way = m["way"].lower()
    if re.search(rf"\b{way}\s+clues?\b|\bclues?\s+(?:to|for|of)\s+(?:the\s+)?{way}\b", text, re.IGNORECASE):
        return None
    return (way, unclued_counts.number(m["count"]), unclued_counts.number(m["size"]),
            (int(m["first"]), int(m["last"])) if m["first"] else None)


def chained(rows, numbers, preambles):
    """(direction, its lights that make the chain, None) where every one of `preambles`, as agreed's, counts the same chain
    (chain_said) and the typed grid `rows` bears it out: just so many lights of that direction have its length, every other
    run of it is of two squares, and the printed `numbers` ({square: number}) run as it says. (None, set(), why not)
    where they count one the grid does not have, and (None, set(), None) where they count none."""
    said_ = {chain_said(p) for p in preambles}
    if len(preambles) < 3 or len(said_) != 1 or None in said_:
        return None, set(), None
    way, count, size, span = said_.pop()
    runs = {f"{n}-{d}": len(c) for (n, d), c in reconstruct_grid.light_cells(rows).items() if d == way}
    links = {k for k, n in runs.items() if n == size}
    if len(links) != count:
        return None, set(), f"the preamble counts a chain of {count} {way} words of {size} letters, and the grid has {len(links)}"
    if odd := sorted({n for n in runs.values() if n not in (2, size)}):
        return None, set(), f"the preamble counts a chain of {way} words of {size} letters, and the grid has {way} lights of {odd}"
    if span and span != (min(numbers.values(), default=0), max(numbers.values(), default=0)):
        return None, set(), f"the preamble numbers its chain {span[0]} to {span[1]}, and the printed numbers do not run so"
    return way, links, None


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
