"""The marks a page prints at its clues for how each answer goes in (Listeners 314 and 374, both titled "Greek"): stars for the
letters left off its end, which the preamble explains ("* Last letter omitted ** Last two letters omitted"), "rev." or the light's
number with B (back) or U (up), "(14B)", for one entered from its far end, and "(middle letter missing)". The stars and "rev." may stand in the clue's label instead ("33 rev.**", Listener 161).

A clue may mark the lights that go on from it as well: "(48-53B*, 31U)" at 48 says that 53 across loses a letter and goes in
backwards, and that 31 down goes up. The marks settle what is entered letter for letter, so a fill whose answer (`from`) does not
come to that by them is refused, and one that is both cut and turned needs no word between. Only a page whose preamble
explains its stars is read so.

A light's own `label` may say the way it runs too, with no word of it in the preamble: "9 UP" on a down light (Listener 2017), "33B"
on an across. Such a light, filed as a plain run, takes its answer as the preamble alters it and then turned (labelled_back)."""
import re

import groups
import preamble_grants

NUMBERS = {None: 1, "two": 2, "three": 3, "four": 4}
LEGEND = re.compile(r"(?<!\*)(\*{1,4})\s*last\s+(?:(two|three|four)\s+)?letters?\s+(?:(?:is|are)\s+)?(?:omitted|missing)\b", re.I)
#: The start of a clue: the lights in brackets, the stars, "rev.".
HEAD = re.compile(r"\s*(?:\((?P<lights>[^)]*)\))?\s*(?P<stars>\*{0,4})\s*(?P<back>rev\.)?", re.I)
LIGHT = re.compile(r"\s*(\d+)\s*([BU]?)\s*(\*{0,4})\s*")
#: One light of a clue's printed label with its marks, in either order ("33 rev.**", "8* rev.", "5 *rev.", "29 Ac."). A label of any
#: other words ("34 rev. or otherwise") is not read.
PART = re.compile(r"\W*?(?P<number>\d+)\.?\s*(?P<way>Ac|Dn)?\.?\s*(?P<stars>\*{0,4})\s*(?P<back>rev(?:\.|\b))?\s*(?P<late>\*{0,4})\s*\.?\s*", re.I)
MIDDLE = re.compile(r"\s*\(middle letter (?:missing|omitted)\)", re.I)


#: A label's own number and the way its light runs. A letter alone is close to its number: "11 B" may be a list's. An R is read only
#: with its key, "R=reversed" (Listener 2136), or where it marks lights of both ways (plain_rs), and no letter where the page's labels sort its clues by others (1288's "12U" among "1M", "6M").
LABELLED = re.compile(r"\W*(\d+)(?:\.?(?P<letter>[BUR])\b|\.?\s*\(?(?P<word>UP|BACK|REV)\b)", re.I)


KEYED_R = re.compile(r"\bR\s*=\s*revers", re.I)
SORTED = re.compile(r"\W*\d+\.?[C-QS-TV-Z]\b")


#: How many lights of each direction the page's bare R's have to mark, to be read with no key.
PLAIN_R = 3


def plain_rs(puzzle):
    """Whether the page marks lights R, "12R", with no key to it, in a way that says no more than "reversed" (Listener 2264, on 7
    across and 13 down): PLAIN_R lights or more of each direction, and no label with another letter, which might sort the clues."""
    lettered = [(e["direction"], m[1].upper()) for e in puzzle.get("entries") or [] if (m := re.match(r"\W*\d+\W*([A-Z])", str(e.get("label") or ""), re.I))]
    return {r for _, r in lettered} == {"R"} and all(sum(d == way for d, _ in lettered) >= PLAIN_R for way in ("across", "down"))


def labelled_back(puzzle, eid):
    """Whether the page's label on the light `eid` says it is entered from its far end, and the file has it as a plain run: one with
    `cells` is laid that way already. "Up" is of a down light and "back" of an across; a letter that a square prints beside that
    number names the square (Listener 1054's "11B, 12B")."""
    e = next((e for e in puzzle.get("entries") or [] if groups.entry_id(e) == eid), None)
    m = e and "cells" not in e and LABELLED.match(str(e.get("label") or ""))
    if not m or int(m[1]) != e["number"]:
        return False
    at = e.get("position") or {}
    if m["letter"] and any(q.get("text") == m["letter"].upper() and (q["x"], q["y"]) == (at.get("x"), at.get("y")) for q in puzzle.get("marked") or []):
        return False
    if m["letter"] and any(SORTED.match(str(q.get("label") or "").replace("D", "")) for q in puzzle["entries"]):
        return False
    said = (m["letter"] or m["word"]).upper()
    return said == "REV" or said in {"across": ("B", "BACK"), "down": ("U", "UP")}[e["direction"]] or said == "R" and (bool(KEYED_R.search(preamble_grants.stated(puzzle))) or plain_rs(puzzle))


def legend(puzzle):
    """{how many stars: how many letters go}, as the preamble explains one star or more, or {}."""
    return {len(m[1]): NUMBERS[m[2] and m[2].lower()] for m in LEGEND.finditer(preamble_grants.stated(puzzle or {}))}


def label_marks(e, ids):
    """[(entry id, its stars, whether "rev.")] of the lights the label of the light `e` names with a mark ("4* rev. & 21 rev.", "18 & 23*
    rev."), each the light of that number that runs the way of `e` unless there is none, or the label says "Ac." or "Dn."."""
    parts = [PART.fullmatch(part) for part in re.split(r"&", str(e.get("label") or ""))]
    if not all(parts) or int(parts[0]["number"]) != e["number"]:
        return []
    out = []
    for m in parts:
        ways = [{"ac": "across", "dn": "down"}[m["way"].lower()]] if m["way"] else [e["direction"], "down" if e["direction"] == "across" else "across"]
        eid = next((i for way in ways if (i := f"{m['number']}-{way}") in ids), None)
        if eid and (m["stars"] or m["late"] or m["back"]):
            out.append((eid, m["stars"] or m["late"], bool(m["back"])))
    return out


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
        for i, stars, back in label_marks(e, ids):
            mark(i, stars, back=back)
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


#: Another step stated in words beside a light's "rev.": "(two letters missing)" in its clue, "and 2 letters transposed" in its label
#: (Listener 49).
MORE = re.compile(r"\bletters?\s+(?:(?:is|are)\s+)?(?:missing|omitted|transposed|mixed)\b", re.I)


def says_more(puzzle, eid):
    """Whether the page states, in the words of the light `eid`'s label or clue, a step its marks do not give."""
    e = next(e for e in puzzle["entries"] if groups.entry_id(e) == eid)
    return any(MORE.search(str(said or "")) for said in (e.get("label"), (e.get("clue") or {}).get("text")))


def steps(puzzle, eid, answer, held):
    """(the alteration steps that the page's marks make of `answer`, None), (None, why `held` is not what they make of it), or
    (None, None) where the light has no mark, or marks of one step alone, which any fill may give."""
    marks = of(puzzle).get(eid)
    if not marks:
        return None, None
    left, goes_in = entered(answer, marks)
    if marks == (0, False, True) and held not in (goes_in, answer) and says_more(puzzle, eid):
        return None, None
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
    out = ["The page marks how these answers go in: " + "; ".join(f"{eid} {' and '.join(how)}" for eid, how in names.items())
            + '. Give each "answer" as entered and the whole answer as "from".', ""] if names else []
    if turned := [i for e in puzzle.get("entries") or [] if (i := groups.entry_id(e)) not in names and not e.get("group") and labelled_back(puzzle, i)]:
        out += [f"The page's labels say these lights are entered from their far end: {', '.join(turned)}. Give each \"answer\" as its squares "
                'read across or down, and the whole answer, forwards, as "from".', ""]
    return out
