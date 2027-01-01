#!/usr/bin/env python3
"""The squares a torn or blurred print of a sum puzzle leaves unread, proved from the sums of their lights.

Only for a puzzle whose answers are numbers written in letters (`sums.in` "letters", its instructions giving A=1 to Z=0),
and only for a square where a reader typed "?" or the readers disagree. A proof gives a light's whole number:

    {"34-across": {"is": "(WORLD - END) / 26", "why": "Progression to infinity divided by 26"}}

A word is the number it spells, a figure is itself, `6-down` is the number read in that light, and + - * / ** and brackets
join them. As each sum has one value, a square has one letter; hand_answers.py --proofs refuses unless every open square is
in a proved light and proved() finds none of these:

- a sum that is no whole number, or is not as many letters long as its light;
- a letter that is not the one read there, or not the one another proof gives;
- a letter two readers typed otherwise;
- a sum that could fit by luck. A light's checks are its letters that were read or that another proof gives, less one for
  each reader who typed another letter there. 26 ** checks, times what the sums show of themselves (below), must be 100 for
  each way the light's sums could have been chosen:
    a word the clue does not print                                100 (what a clue may stand for)
    a figure the clue does not print or say                        one more than it
    a light it names                                              the number of lights
    each join                                                     2 (read the other way about)
    a `phrase`: a stock phrase that says words and their joins    1,000, for all of them
  Proofs that share open squares lean on each other, so together, no square counted twice, they need the product of what
  each needs.

A proof may show more than its letters. A sum or difference divided by a figure is whole one time in that figure. And a clue
that says its number twice gives a second sum, in `also`, which must share no word or light with the first and come to the same
number: that counts as one letter less than the light has, as words picked for one light may well start alike:

    {"34-down": {"is": "WAX + 3", "also": "WEE - 82", "why": "It must wax, 3 less, by 82 to become wee"},
     "34-across": {"is": "(WORLD - END) / 26", "phrase": "WORLD WITHOUT END", "why": "..."}}

These prices were set after the first version counted words as free: on Listener 287 TAX + 3 for "Must 3 less", JET + BAD, and
any of 68 pairs like (THESE - RUE) / 26 passed it together, and gave wrong letters. Of the 13,202,999 sums of that last shape
in tools/data/lexicon.tsv's words 1 in 695,000 fits its light; of 8,631,840 like BASE + HENRY / 3 one does, itself.

What it cannot judge is whether the clue says the sum: `why` says how it does, for the reviewer and the file.

The squares that the print covers because two words clash there have a proof of their own: clashes().
"""
import ast
import collections
import math
import operator
import re
from fractions import Fraction

from groups import cells, entry_id

DIGITS = "ZABCDEFGHIJKLMNOPQRSTUVWXY"
#: What each choice in a sum costs, and how many times over the letters must pay for them all.
WORD, PHRASE, JOIN, MARGIN = 100, 1000, 2, 100
#: The words of a phrase that say a join.
SAYS = {"+": {"AND", "PLUS", "WITH"}, "-": {"WITHOUT", "LESS", "MINUS"}, "*": {"TIMES"}, "/": {"OVER"}}
#: The figures a clue prints in words ("Five-sixths", "one-twelfth", "twice as much").
IN_WORDS = [r"one\b|once", r"two\b|twice|hal(?:f|ves)|second|doubl", "three|thrice|third|trebl|tripl", "four|quarter", "five|fifth", "six", "seven",
            "eight", "nine|ninth", r"ten\b|tenth", "eleven", "twel(?:ve|fth)"]
LIGHT = re.compile(r"\b(\d+)-(across|down)\b")
JOINS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def number(word):
    """The number `word` spells, A=1 to Y=25 and Z=0."""
    value = 0
    for ch in word:
        value = value * 26 + DIGITS.index(ch)
    return value


def spell(value):
    word = ""
    while value:
        value, digit = divmod(value, 26)
        word = DIGITS[digit] + word
    return word


def worked(sum_, read):
    """(the value of `sum_`, the figures in it); `read` is {entry id: the word read there}. ValueError says what is wrong."""
    figures = []

    def of(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            power = node.right.value if isinstance(node.right, ast.Constant) else None
            if type(power) is not int or not 2 <= power <= 9:
                raise ValueError("a power is a figure from 2 to 9")
            figures.append(power)
            return of(node.left) ** power
        if isinstance(node, ast.BinOp) and type(node.op) in JOINS:
            return JOINS[type(node.op)](of(node.left), of(node.right))
        if isinstance(node, ast.Constant) and type(node.value) is int:
            figures.append(node.value)
            return Fraction(node.value)
        if isinstance(node, ast.Name) and re.fullmatch("[A-Z]+", node.id):
            return Fraction(number(node.id))
        if isinstance(node, ast.Name) and re.fullmatch(r"light_\d+_(across|down)", node.id):
            lid = node.id[6:].replace("_", "-")
            if lid not in read:
                raise ValueError(f"{lid} is not a light read whole")
            return Fraction(number(read[lid]))
        raise ValueError("a sum holds words, figures, lights and + - * / **")
    try:
        return of(ast.parse(LIGHT.sub(r"light_\1_\2", sum_), mode="eval").body), figures
    except (SyntaxError, ZeroDivisionError) as err:
        raise ValueError(f"no sum: {err}") from None


def shares(tree):
    """The figure that divides a sum or difference and need not have (1: nothing does): a product may be made to divide."""
    if not (isinstance(tree, ast.BinOp) and isinstance(tree.op, ast.Div) and isinstance(tree.right, ast.Constant)):
        return 1
    made = any(isinstance(n, ast.BinOp) and not isinstance(n.op, (ast.Add, ast.Sub)) for n in ast.walk(tree.left))
    return 1 if made else tree.right.value


def choices(sum_, figures, clue, lights, phrase=None):
    """The ways `sum_`, with `figures` in it, could have been chosen for a light clued `clue`, of a grid of `lights`; ValueError
    where `phrase` does not say a part of it."""
    ways, bare = 1, re.sub(r"\s+", "", sum_).upper()
    if phrase:
        said = "".join(next((join for join, words in SAYS.items() if w in words), w) for w in re.findall("[A-Z]+", phrase.upper()))
        if said not in bare or not re.search(r"[A-Z][-+*/][A-Z]", said):
            raise ValueError(f"no part of {sum_} is what {phrase!r} says")
        ways, bare = PHRASE, bare.replace(said, "0", 1)
    ways *= lights ** len(LIGHT.findall(bare.lower()))
    bare = LIGHT.sub("0", bare.lower()).upper()
    printed = set(map(int, re.findall(r"\d+", clue)))
    printed |= {n for n, word in enumerate(IN_WORDS, 1) if re.search(rf"\b(?:{word})", clue, re.I)}
    for figure in figures:
        ways *= 1 if figure in printed else figure + 1
    for word in re.findall("[A-Z]+", bare):
        ways *= 1 if len(word) > 2 and re.search(rf"\b{word}", clue.upper()) else WORD
    return ways * JOIN ** len(re.findall(r"(?<=[A-Z0-9)])(?:\*\*|[-+*/])", bare))


def proved(puzzle, letters, unread, proofs):
    """({(x, y): letter}, None) of the squares of `unread` ({(x, y): what each reader typed}) that `proofs` prove, or
    (None, why); `letters` is {(x, y): the letter settled there by reading}."""
    sums = puzzle.get("sums") or {}
    if sums.get("in") != "letters" or not re.search(r"\bA\s*=\s*1\b.*\bZ\s*=\s*0\b", sums.get("words") or ""):
        return None, "its answers are not numbers written in letters, A=1 to Z=0"
    lights = {entry_id(e): list(cells(e)) for e in puzzle["entries"]}
    read = {lid: "".join(letters[c] for c in at) for lid, at in lights.items() if all(c in letters for c in at)}
    clues = {entry_id(e): (e.get("clue") or {}).get("text") or "" for e in puzzle["entries"]}
    given, ways, shown = collections.defaultdict(dict), {}, {}
    for lid, proof in proofs.items():
        if not {"is", "why"} <= set(proof) <= {"is", "why", "also", "phrase"} or not all(isinstance(v, str) and v.strip() for v in proof.values()):
            return None, f"the proof of {lid} needs `is` and `why`"
        if not set(lights.get(lid, ())) & set(unread):
            return None, f"{lid} is no light with a square to prove"
        try:
            value, figures = worked(proof["is"], read)
            ways[lid] = choices(proof["is"], figures, clues.get(lid, ""), len(lights), proof.get("phrase"))
            shown[lid] = shares(ast.parse(LIGHT.sub("0", proof["is"]), mode="eval").body)
            if "also" in proof:
                again, figures = worked(proof["also"], read)
                ways[lid] *= choices(proof["also"], figures, clues.get(lid, ""), len(lights))
                shown[lid] *= 26 ** (len(lights[lid]) - 1)
                parts = [set(re.findall(r"\d+-(?:across|down)|[A-Z]+", proof[key])) for key in ("is", "also")]
                if again != value or parts[0] & parts[1] or not parts[1]:
                    return None, f"the second sum of {lid} is not another sum of the same number"
        except ValueError as err:
            return None, f"the proof of {lid}: {err}"
        word = spell(int(value)) if value.denominator == 1 and value > 0 else None
        if word is None or len(word) != len(lights[lid]):
            return None, f"{lid} is {word or value} by its proof, and the light has {len(lights[lid])} squares"
        for at, ch in zip(lights[lid], word):
            if at in letters and letters[at] != ch:
                return None, f"{lid} is {word} by its proof, and row {at[1] + 1} column {at[0] + 1} is read {letters[at]}"
            if at not in letters and at not in unread:
                return None, f"row {at[1] + 1} column {at[0] + 1} of {lid} is read alike, by too few readers"
            given[at][lid] = ch
    out, against = {}, {}
    for at, said in unread.items():
        where = f"row {at[1] + 1} column {at[0] + 1}"
        if len(set(given[at].values())) != 1:
            return None, f"{where} is {'/'.join(sorted(set(given[at].values()))) or 'in no light'} by the proofs"
        out[at] = next(iter(given[at].values()))
        other = collections.Counter(ch for ch in said if ch not in ("?", out[at]))
        if other and max(other.values()) > 1:
            return None, f"{where} is {out[at]} by its proof, and two readers typed {other.most_common(1)[0][0]}"
        against[at] = sum(other.values())
    left = set(ways)
    while left:
        group, grown = set(), {min(left)}
        while grown != group:       # the lights whose proofs share open squares, straight or through others
            group = grown
            grown = group | {lid for at in unread if group & set(given[at]) for lid in given[at]}
        left -= group
        for lid in sorted(group):
            checks = sum((at in letters or len(given[at]) > 1) - against.get(at, 0) for at in lights[lid])
            if 26 ** max(checks, 0) * shown[lid] < MARGIN * ways[lid]:
                return None, f"the proof of {lid} could fit by luck: {checks} letters check it"
        squares = {at for lid in group for at in lights[lid]} & set(unread)
        checks = sum(len(lights[lid]) for lid in group) - len(squares) - sum(against[at] for at in squares)
        need = math.prod(MARGIN * ways[lid] for lid in group)
        if 26 ** max(checks, 0) * math.prod(shown[lid] for lid in group) < need:
            return None, f"the proofs of {', '.join(sorted(group))} could fit by luck: {checks} letters check them together"
    return out, None


def clashing(puzzle):
    """How many squares the preamble says take the clashing letters of two words (its `fullSquares` grant counts them), or None."""
    counts = {g["count"] for g in puzzle.get("preambleGrants") or () if "fullSquares" in g["grants"] and "count" in g
              and re.search(r"\bclash", g.get("words") or "", re.I)}
    return counts.pop() if len(counts) == 1 and "sums" not in puzzle else None


def clashes(puzzle, letters, unread, proofs):
    """({(x, y): the across letter and the down one}, {entry id: its answer}, None) of the squares of `unread` that the print covers
    where answers clash (Listener 4294 prints the first and last letters of a town on each, over each other), or ({}, {}, why).
    `proofs` gives, of each light through such a square and no other, the letters entered (`is`) and how its clue leads to them (`why`).
    They agree with every letter read, two answers differ in every covered square, and the squares are as many as the preamble says.
    An answer wrong only in a covered square passes: `why` is for the reviewer, as in proved()."""
    lights = {entry_id(e): (list(cells(e)), e["direction"]) for e in puzzle["entries"]}
    if read := [at for at, said in sorted(unread.items()) if set(said) != {"?"}]:
        return {}, {}, f"row {read[0][1] + 1} column {read[0][0] + 1} is read by one reader and not by another"
    if len(unread) != clashing(puzzle):
        return {}, {}, f"{len(unread)} squares are covered, and the preamble has answers clash in {clashing(puzzle)}"
    if odd := sorted(set(proofs) ^ {lid for lid, (at, _) in lights.items() if set(at) & set(unread)}):
        return {}, {}, f"the proofs are of the lights through a covered square, and of no other: {', '.join(odd)}"
    held = {at: {} for at in unread}
    for lid, proof in proofs.items():
        if set(proof) != {"is", "why"} or not re.fullmatch("[A-Z]+", str(proof["is"])) or not str(proof["why"]).strip():
            return {}, {}, f"the proof of {lid} needs `is`, its letters, and `why`"
        path, way = lights[lid]
        if len(path) != len(proof["is"]):
            return {}, {}, f"{lid} is {proof['is']} by its proof, and the light has {len(path)} squares"
        for at, ch in zip(path, proof["is"]):
            if at in unread:
                held[at][way] = ch
            elif letters.get(at) != ch:
                return {}, {}, f"{lid} is {proof['is']} by its proof, and row {at[1] + 1} column {at[0] + 1} is read {letters.get(at)}"
    for (x, y), two in sorted(held.items()):
        if set(two) != {"across", "down"} or two["across"] == two["down"]:
            return {}, {}, f"no two answers clash at row {y + 1} column {x + 1}"
    return {at: two["across"] + two["down"] for at, two in held.items()}, {lid: proof["is"] for lid, proof in proofs.items()}, None
