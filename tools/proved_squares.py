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
  each reader who typed another letter there. 26 ** checks must be at least 1,000 for each way the sum could have been
  chosen: one more than each figure in it that the light's clue does not print, times the number of lights for each
  light it names. Proofs that share open squares lean on each other,
  so together, with no open square counted twice, they need 100 a light, times those ways, as well.

What it cannot judge is whether the clue says the sum: `why` says how it does, for the reviewer and the file.
"""
import ast
import collections
import operator
import re
from fractions import Fraction

from groups import cells, entry_id

DIGITS = "ZABCDEFGHIJKLMNOPQRSTUVWXY"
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


def proved(puzzle, letters, unread, proofs):
    """({(x, y): letter}, None) of the squares of `unread` ({(x, y): what each reader typed}) that `proofs` prove, or
    (None, why); `letters` is {(x, y): the letter settled there by reading}."""
    sums = puzzle.get("sums") or {}
    if sums.get("in") != "letters" or not re.search(r"\bA\s*=\s*1\b.*\bZ\s*=\s*0\b", sums.get("words") or ""):
        return None, "its answers are not numbers written in letters, A=1 to Z=0"
    lights = {entry_id(e): list(cells(e)) for e in puzzle["entries"]}
    read = {lid: "".join(letters[c] for c in at) for lid, at in lights.items() if all(c in letters for c in at)}
    printed = {entry_id(e): re.findall(r"\d+", (e.get("clue") or {}).get("text") or "") for e in puzzle["entries"]}
    given, ways = collections.defaultdict(dict), {}
    for lid, proof in proofs.items():
        if set(proof) != {"is", "why"} or not all(isinstance(v, str) and v.strip() for v in proof.values()):
            return None, f"the proof of {lid} needs `is` and `why`"
        if not set(lights.get(lid, ())) & set(unread):
            return None, f"{lid} is no light with a square to prove"
        try:
            value, figures = worked(proof["is"], read)
        except ValueError as err:
            return None, f"the proof of {lid}: {err}"
        word = spell(int(value)) if value.denominator == 1 and value > 0 else None
        if word is None or len(word) != len(lights[lid]):
            return None, f"{lid} is {word or value} by its proof, and the light has {len(lights[lid])} squares"
        ways[lid] = len(lights) ** len(LIGHT.findall(proof["is"]))
        for figure in figures:
            ways[lid] *= 1 if str(figure) in printed[lid] else figure + 1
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
            if 26 ** max(checks, 0) < 1000 * ways[lid]:
                return None, f"the proof of {lid} could fit by luck: {checks} letters check it"
        squares = {at for lid in group for at in lights[lid]} & set(unread)
        checks = sum(len(lights[lid]) for lid in group) - len(squares) - sum(against[at] for at in squares)
        need = 1
        for lid in group:
            need *= 100 * ways[lid]
        if 26 ** max(checks, 0) < need:
            return None, f"the proofs of {', '.join(sorted(group))} could fit by luck: {checks} letters check them together"
    return out, None
