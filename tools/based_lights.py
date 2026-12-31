"""Lights entered as numbers to the base another light names: "UNCLUED lights are all square. They, and the answers to the
starred clues, are to be entered in _1ac_ fashion", where 1 across is HEXADECIMAL (Listener 3213).

The preamble says which lights (`lights`), the fill says to what base (BASES), and each such light must then be a number to
that base, a square one where the preamble says so. No base here has a figure I or O, so in these lights an I is the figure 1
and an O the figure 0, which the print draws alike (`entered`). A word that crosses there goes in with the figure, by the
`symbol` step that writes 1 for I and 0 for O (`words`)."""
import math
import re

from groups import cells, entry_id

#: What a base is called, and its figures: 0-9, then A, B ... None has an I or an O.
BASES = {"BINARY": 2, "TERNARY": 3, "OCTAL": 8, "DUODECIMAL": 12, "HEXADECIMAL": 16}
FIGURES = "0123456789ABCDEF"

#: "entered in 1ac fashion", after the sentence (or the sentence and the one before it) that says which lights.
STATED = re.compile(r"(?P<before>[^.]*\.)?(?P<who>[^.]*)\bto be entered in _?(?P<number>\d+)\s*(?P<way>across|down|ac|dn)(?![a-z])\.?_? "
                    r"(?:fashion|form|style|notation)\b", re.I)


def stated(puzzle):
    """{"light": the id of the light that names the base, "unclued", "starred", "square": bool}, or None where the preamble
    has no such words. "They" takes its lights from the sentence before."""
    said = STATED.search((puzzle or {}).get("preamble") or "")
    if not said:
        return None
    who = said["who"].lower()
    if re.match(r"\s*they\b", who):
        who = (said["before"] or "").lower() + who
    unclued, starred = bool(re.search(r"\bunclued (?:lights|entries|answers)\b", who)), bool(re.search(r"\bstarred (?:clues|lights|entries|answers)\b", who))
    if not unclued and not starred:
        return None
    return {"light": f"{said['number']}-{'across' if said['way'].lower().startswith('a') else 'down'}", "unclued": unclued, "starred": starred,
            "square": bool(re.search(r"\bunclued (?:lights|entries|answers) are (?:all )?(?:perfect )?squares?\b", who))}


def lights(puzzle):
    """({ids of the lights entered to the base}, {those of them with no clue})."""
    said = stated(puzzle)
    if not said:
        return set(), set()
    bare = {entry_id(e) for e in puzzle["entries"] if (e.get("clue") or {}).get("missing")} if said["unclued"] else set()
    return bare | {entry_id(e) for e in puzzle["entries"] if said["starred"] and str(e.get("label") or "").endswith("*")}, bare


def plain(word):
    """`word` with the letters I and O its figures 1 and 0 are drawn as."""
    return word.replace("1", "I").replace("0", "O")


def entered(puzzle, letters):
    """`letters` ({(x, y): character}) with the figures 1 and 0 where a light entered to a base was read as I and O."""
    based = lights(puzzle)[0]
    squares = {c for e in puzzle["entries"] if entry_id(e) in based for c in cells(e)}
    return {c: {"I": "1", "O": "0"}.get(ch, ch) if c in squares else ch for c, ch in letters.items()}


def faults(puzzle, answers):
    """What is wrong with `answers` ({entry id: ANSWER}, all of them) of a puzzle whose preamble has such lights."""
    said = stated(puzzle)
    if not said:
        return []
    based, bare = lights(puzzle)
    if not based:
        return ["the preamble has lights entered to a base, and no light is unclued or starred"]
    name = plain(answers.get(said["light"]) or "")
    if name not in BASES:
        return [f"{said['light']} should name the base the lights are entered in, and is {name or 'no light'}"]
    out = []
    for lid, answer in answers.items():
        if lid not in based:
            if re.search("[2-9]", answer):
                out.append(f"{lid} {answer}: a figure in a word")
        elif answer.startswith("0") or set(answer) - set(FIGURES[:BASES[name]]):
            out.append(f"{lid} {answer} is no {name.lower()} number")
        elif lid in bare and said["square"] and math.isqrt(int(answer, BASES[name])) ** 2 != int(answer, BASES[name]):
            out.append(f"{lid} {answer} is {int(answer, BASES[name])}, no square")
    return out


def words(puzzle, answers):
    """{entry id: alteration} of the words that go in with a figure 1 for their I or 0 for their O."""
    based = lights(puzzle)[0]
    return {lid: {"from": plain(answer), "steps": [{"op": "symbol"}]} for lid, answer in answers.items()
            if based and lid not in based and re.search("[01]", answer)}
