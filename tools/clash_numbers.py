"""A grid whose crossing answers clash by design, the squares taking the difference of their letters' numbers (Listener 4028, a golf
scorecard: "Solvers must enter single digits in a region of 36 cells, using A=1, B=2 ...; where letters from crossing answers
conflict, enter the difference").

The preamble says how many squares hold what (stated): one digit, in a region; a number of two digits that is the letter's or the
difference and a multiple of 26 more, the sum of the line of digits it stands at the end of; or a shape, SHAPE, that stands for one of its names, HOLE or BALL, shared between the two answers that
cross there as `sharedSigns` has it. Every other crossing agrees. An entry's `solution` is what its squares hold and its
`alteration` a `letterValue` step from the answer the clue gives, under the `lettersAsDigits` grant; the squares of two digits are
`fullSquares`. faults() works each square out from the two whole answers, so the fill chooses nothing but the answers."""
import re

import enumeration
import groups
import preamble_grants
from full_squares import parts

#: "where letters from crossing answers conflict, enter the difference".
STATED = re.compile(r"\bletters\b[^.;]*\bcrossing\b[^.;]*\b(?:conflict|clash|disagree|differ)\w*\b[^.;]*\bdifference\b", re.I)
_MANY = {word: n for n, word in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
_N = r"(\d+|" + "|".join(_MANY) + ")"
REGION = re.compile(rf"\bsingle\s+digits?\b[^.;]*?\b{_N}\s+(?:cells?|squares?)\b", re.I)
DOUBLE = re.compile(rf"\b{_N}\s+(?:\w+\s+)?(?:cells?|squares?)\s+a\s+two-digit\s+number\b[^.]*\bexceeds\b[^.]*\bmultiple\s+of\s+26\b", re.I)
SHAPES = re.compile(rf"\b{_N}\s+(?:\w+\s+)?(?:cells?|squares?)\s+the\s+same\s+[^.;]*\bshape\b", re.I)
#: "for each clue affecting these two cells, the number in parentheses does not match the answer's length".
MISCOUNTED = re.compile(r"\bnumber\s+in\s+parentheses\s+does\s+not\s+match\s+the\s+answer[’']s\s+length\b", re.I)
#: The outline shape, a circle, and the names whose letters two crossing answers share in its square.
SHAPE = "\u25cb"
SHAPE_NAMES = ("HOLE", "BALL")


def stated(puzzle):
    """{"region", "double", "shape": how many squares hold one digit, two, a shape} as the preamble counts them, or None where
    it does not have crossing letters give way to their difference in a region it counts."""
    said = preamble_grants.stated(puzzle or {})
    if not STATED.search(said) or not (region := REGION.search(said)):
        return None

    def count(m):
        return (_MANY.get(m[1].lower()) or int(m[1])) if m else 0
    return {"region": count(region), "double": count(DOUBLE.search(said)), "shape": count(SHAPES.search(said))}


def split(answer, held):
    """The letters of `answer` that each square of `held`, a list of what its squares hold, stands for: one, or, under the one shape,
    all that the others leave. None where they are not the answer entered so."""
    if held.count(SHAPE) > 1 or not all(held):
        return None
    many, out, at = len(answer) - len(held) + 1, [], 0
    if SHAPE not in held and many != 1 or many < 1:
        return None
    for part in held:
        piece = answer[at:at + (many if part == SHAPE else 1)]
        if not (part == SHAPE or re.fullmatch(r"\d{1,2}", part) or part == piece):
            return None
        out.append(piece)
        at += len(piece)
    return out


def enters(before, after):
    """The `letterValue` op of such a puzzle: `after` is `before` with some letters as numbers of one digit or two, and a run of
    them, at most, as the shape. Which numbers they are is faults()'s to say, as it needs the crossing answers."""
    def go(i, j, shaped):
        if j == len(after):
            return i == len(before)
        if i == len(before):
            return False
        if after[j] == SHAPE:
            return not shaped and any(go(k, j + 1, True) for k in range(i + 1, len(before) + 1))
        return (after[j] == before[i] and go(i + 1, j + 1, shaped)
                or any(after[j:j + n].isdigit() and len(after[j:j + n]) == n and go(i + 1, j + n, shaped) for n in (1, 2)))
    return before != after and go(0, 0, False)


def _value(letters):
    """The number a square with these answers' `letters` comes to: the letter's own, or the two's difference."""
    first, *rest = {ord(ch) - ord("A") + 1 for ch in letters}
    return abs(first - rest[0]) if rest else first


def faults(puzzle, held=None, wholes=None):
    """What is wrong with the solved squares of such a puzzle. `held` ({entry id: what each square holds}) and `wholes` (entry id
    -> the answer it was entered from) are a fill's, before the file has them."""
    want = stated(puzzle)
    if not want:
        return []
    out, at, region, double, shapes = [], {}, [], [], []
    for e in puzzle["entries"]:
        eid = groups.entry_id(e)
        mine = held[eid] if held else parts(e)
        whole = (wholes or {}).get(eid) if held else (e.get("alteration") or {}).get("from")
        pieces = split(whole or "".join(mine), list(mine))
        if pieces is None:
            out.append(f"{eid}: {'/'.join(mine)} is not {whole or 'an answer'} with a letter, its number or a shape in each square")
            continue
        for square, part, piece in zip(groups.cells(e), mine, pieces):
            at.setdefault(square, []).append((eid, part, piece))
        count = sum(enumeration.counts((e.get("clue") or {}).get("enumeration"))) or e["length"]
        if SHAPE in mine and MISCOUNTED.search(preamble_grants.stated(puzzle)) and count == len(whole or ""):
            out.append(f"{eid}: a shape is in it, and the preamble says its clue's number is not its answer's length")
    if out:
        return out
    for square, lights in sorted(at.items(), key=lambda kv: kv[0][::-1]):
        names, holds, pieces = " and ".join(eid for eid, _, _ in lights), {part for _, part, _ in lights}, [piece for _, _, piece in lights]
        if len(holds) > 1:
            if held:        # of a filed puzzle the CROSS check says it
                out.append(f"crossing letters disagree at {square}, {', '.join(f'{eid}={part}' for eid, part, _ in lights)}")
            continue
        part, = holds
        if part == SHAPE:
            shapes.append(square)
            if len(pieces) != 2 or not {"".join(pieces), "".join(pieces[::-1])} & set(SHAPE_NAMES):
                out.append(f"{names}: {' and '.join(pieces)} at {square} are no name of the shape between them ({', '.join(SHAPE_NAMES)})")
        elif part.isdigit():
            (region if len(part) == 1 else double).append(square)
            n, more = _value(pieces), int(part) - _value(pieces)
            if more if len(part) == 1 else more <= 0 or more % 26:
                out.append(f"{names}: {' and '.join(pieces)} at {square} come to {n}, not {part}")
        elif len(set(pieces)) > 1:
            out.append(f"{names}: {' and '.join(pieces)} at {square} are not {part}")
    for name, squares, many in (("one digit", region, want["region"]), ("two digits", double, want["double"]), ("a shape", shapes, want["shape"])):
        if len(squares) != many:
            out.append(f"{len(squares)} squares hold {name}, and the preamble says {many}")
    if region and not out:
        xs, ys = zip(*region)
        if (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1) != len(region):
            out.append("the squares of one digit are no one region, a block of rows and columns")
        # A multiple of 26 is any: what says which is the line of digits that the number ends, or heads, which adds up to it.
        digits = {square: int(at[square][0][1]) for square in region}
        for x, y in double if not out else ():
            sums = {sum(n for sq, n in digits.items() if sq[k] == (x, y)[k]) for k in (0, 1)} - {0}
            if int(at[x, y][0][1]) not in sums:
                out.append(f"{at[x, y][0][0]}: {at[x, y][0][1]} at {(x, y)} is not the sum of the digits in line with it, {' or '.join(map(str, sorted(sums)))}")
    return out


def claimed(puzzle, entered):
    """(whether a fill's `entered` answers hold a digit, whether one holds the shape) on a page that has them; (False, False) on any
    other."""
    text = "".join(str(v) for v in entered.values()) if stated(puzzle) else ""
    return bool(re.search(r"\d", text)), SHAPE in text


def told(puzzle):
    """What the solver's packet says of such a page, [] for any other."""
    want = stated(puzzle)
    return [f"How to give such answers: solve every clue as printed, then put in each square what the preamble has there: a number in "
            f"{want['region']} squares that make one block, two digits in {want['double']}, each the sum of the digits in line with it, {SHAPE} for the shape in {want['shape']}. Give each altered \"answer\" "
            f"with its whole word as \"from\", and with strokes between its squares where one holds two digits: "
            f"{{\"answer\": \"7/5/4/36\", \"from\": \"ROPE\"}}. {SHAPE} stands for as many letters as the count is short, and the two "
            f"answers that cross there make its name between them. The check works every number out from the crossing answers.", ""] if want else []
