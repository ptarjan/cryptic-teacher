"""The marks a page prints at its clues for how each answer goes in (Listeners 314 and 374, both titled "Greek"): stars for the
letters left off its end, which the preamble explains ("* Last letter omitted ** Last two letters omitted"), "rev." or the light's
number with B (back) or U (up), "(14B)", for one entered from its far end, and "(middle letter missing)".

A clue may mark the lights that go on from it as well: "(48-53B*, 31U)" at 48 says that 53 across loses a letter and goes in
backwards, and that 31 down goes up. The marks settle what is entered letter for letter, so a fill whose answer (`from`) does not
come to that by them is refused, and one that is both cut and turned needs no word between. Only a page whose preamble
explains its stars is read so."""
import re

import groups
import preamble_grants

NUMBERS = {None: 1, "two": 2, "three": 3, "four": 4}
LEGEND = re.compile(r"(?<!\*)(\*{1,4})\s*last\s+(?:(two|three|four)\s+)?letters?\s+(?:(?:is|are)\s+)?omitted\b", re.I)
#: The start of a clue: the lights in brackets, the stars, "rev.".
HEAD = re.compile(r"\s*(?:\((?P<lights>[^)]*)\))?\s*(?P<stars>\*{0,4})\s*(?P<back>rev\.)?", re.I)
LIGHT = re.compile(r"\s*(\d+)\s*([BU]?)\s*(\*{0,4})\s*")
MIDDLE = re.compile(r"\s*\(middle letter (?:missing|omitted)\)", re.I)


def legend(puzzle):
    """{how many stars: how many letters go}, as the preamble explains one star or more, or {}."""
    return {len(m[1]): NUMBERS[m[2] and m[2].lower()] for m in LEGEND.finditer(preamble_grants.stated(puzzle or {}))}


def of(puzzle):
    """{entry id: (letters left off the end, whether the middle letter goes, whether it is entered backwards)} of the lights the
    page marks. More stars than the preamble explains are as many letters, where one is one."""
    said = legend(puzzle)
    if not said:
        return {}
    out, ids = {}, {groups.entry_id(e): e for e in puzzle.get("entries") or []}

    def mark(eid, stars="", middle=False, back=False):
        if eid in ids and (stars or middle or back) and (not stars or len(stars) in said or said.get(1) == 1):
            cut, mid, turned = out.get(eid, (0, False, False))
            out[eid] = max(cut, said.get(len(stars), len(stars))), mid or middle, turned or back
    for eid, e in ids.items():
        text = (e.get("clue") or {}).get("text") or ""
        head = HEAD.match(text)
        listed = [LIGHT.fullmatch(part) for part in re.split(r"[-,]", head["lights"] or "")] if head["lights"] else []
        if not all(listed):
            listed = []
        for m in listed:
            mark(f"{m[1]}-{'across' if m[2] == 'B' else 'down' if m[2] == 'U' else e['direction']}", m[3], back=bool(m[2]))
        # What stands after the brackets is of the clue's own light, unless they name several.
        mark(eid, head["stars"] if len(listed) < 2 else "", bool(MIDDLE.search(text)), bool(head["back"]) and len(listed) < 2)
    return out


def entered(answer, marks):
    """(what `answer` is less the letters its `marks` leave out, what then goes in its light)."""
    cut, middle, back = marks
    if middle:
        half = len(answer) // 2
        answer = answer[:half] + answer[half + 1:]
    left = answer[:len(answer) - cut]
    return left, left[::-1] if back else left


def steps(puzzle, eid, answer, held):
    """(the alteration steps that the page's marks make of `answer`, None), (None, why `held` is not what they make of it), or
    (None, None) where the light has no mark, or marks of one step alone, which any fill may give."""
    marks = of(puzzle).get(eid)
    if not marks:
        return None, None
    left, goes_in = entered(answer, marks)
    if goes_in != held:
        return None, f"{eid}: by the marks the page prints for it, {answer} goes in as {goes_in or 'nothing'}, not {held}"
    return ([{"op": "deletion", "gives": left}, {"op": "reversal"}] if left not in (answer, held) else None), None


def unstated(puzzle, froms, held):
    """Problems of a fill that gives a marked light an answer and no `from`: it is never what goes in. A linked light's mark
    may be of the whole answer, so it is not asked."""
    marks, by_id = of(puzzle), {groups.entry_id(e): e for e in puzzle.get("entries") or []}
    return [f"{eid}: the page marks its answer as altered before entry, so give the whole answer as \"from\"" for eid in marks
            if held.get(eid) and not froms.get(eid) and not by_id[eid].get("group")]


def told(puzzle):
    """What the solver's packet says of the marks, [] for a page without them."""
    names = {eid: ["less its last letter" if cut == 1 else f"less its last {cut} letters"] * bool(cut) + ["less its middle letter"] * middle + ["backwards"] * back
             for eid, (cut, middle, back) in of(puzzle).items()}
    return ["The page marks how these answers go in: " + "; ".join(f"{eid} {' and '.join(how)}" for eid, how in names.items())
            + '. Give each "answer" as entered and the whole answer as "from".', ""] if names else []
