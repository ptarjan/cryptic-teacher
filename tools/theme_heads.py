"""Headings that name lights with no clue, "THEME-WORD 3: 34D (4)" over the clues that lead to it (Listener 3112): the light
at 34 down is the theme-word, whose four letters are deduced, and no clue is printed for it."""
import re

#: The words, the heading's place in the page's order, the light's number, its way where the page prints it, its count, and a
#: stray letter of the press ("1 (5)r").
HEAD = re.compile(r"(?P<words>\D*[^\W\d])\s*(?P<at>\d+)\s*[:.]\s*(?P<number>\d+)\s*(?P<way>[AD])?\s*"
                  r"\((?P<count>\d+(?:[-,]\s*\d+)*)(?:,\s*[a-z]+ words)?\)[a-z]?")
WAYS = {"A": "across", "D": "down"}


def named(groups, cells, spoken):
    """{the light a heading names: the heading's place in `groups`}, [(heading, [light id])], of a page whose every heading is
    of the one form, numbered 1, 2, 3 ..., and names a light the page prints no clue for, its count that light's squares
    (`cells`: {light id: how many}, by the printed numbers; `spoken`: the lights that have a clue). {} unless they are all the
    lights with no clue: a clue both readers lost is then no theme-word."""
    heads = [HEAD.fullmatch((heading or "").strip()) for heading, _ in groups]
    if len(heads) < 2 or None in heads or len({m["words"].casefold() for m in heads}) != 1 \
            or [int(m["at"]) for m in heads] != [*range(1, len(heads) + 1)]:
        return {}
    bare, found = set(cells) - set(spoken), {}
    for place, m in enumerate(heads):
        ways = [WAYS[m["way"]]] if m["way"] else WAYS.values()
        lights = [k for k in (f"{int(m['number'])}-{way}" for way in ways) if k in bare]
        if len(lights) != 1 or cells[lights[0]] != sum(map(int, re.findall(r"\d+", m["count"]))):
            return {}
        found[lights[0]] = place
    return found if set(found) == bare and len(found) == len(heads) else {}


def listed(groups, found):
    """`groups` with each light of `found` (named) first under the heading that names it."""
    first = {place: light for light, place in found.items()}
    return [(heading, [*([first[k]] if k in first else []), *(light for light in lights if light not in found)])
            for k, (heading, lights) in enumerate(groups)]
