"""The `columnWords` page (Listener 1192): a grid with bars across only and no printed number. Its across lights take one of each
pair of homonyms a narrative clues; a second, numbered list clues words that lie somewhere down the columns, in the columns' order.

A whole column is no light, and the page does not say where a word lies, so each numbered clue is a line of `offGrid` under the
label it prints, and no light names it. What the preamble says of them is worked out here once, for tools/file_typed_pages.py to file
and tools/puzzle_integrity.py to hold a puzzle to:

- as many across lights as pairs, a light of one square among them, each of a length the preamble allows;
- one word at least in each column, in the columns named the number told (`columnWords`), and in no other column that many;
- the squares are the words' letters and those of the sentence the letters left over make;
- once solved, the words lie in the columns so, in their order down each, none on another, one whose label says "rev." reading up, and the letters left over
  are the sentence's."""
import collections
import copy
import functools
import re

import enumeration
import groups
from inserts import runs

#: The preamble's words for the form, with the columns that hold more words than one and the sentence the letters left over make.
SAYS = re.compile(r"\bwords which read downwards\. There is at least one of these in each column \(there are (\w+) in each of columns ([^)]+)\), "
                  r"and they are clued as they occur column by column from left to right\b")
LEFT = re.compile(r"\bunclued letters in each column do not form words but may be arranged as follows: ((?:[A-Z]{2,}\b\s*)+)")
PAIRS = re.compile(r"\bprovide ([\w-]+) pairs of homonyms of from (\w+) to (\w+) letters\b")
UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split()
#: A clue's label: its number, that of the clue it is linked to, and whether its word reads up.
LABEL = re.compile(r"(\d+)(?: and (\d+))?\.?( rev\.?)?")
SEE = re.compile(r"See (\d+)\.?")


def number_said(word):
    """The number a `word` of the preamble says ("twenty-seven"), or None."""
    if word.isdigit():
        return int(word)
    tens, _, unit = word.lower().partition("-")
    if tens in ("twenty", "thirty", "forty"):
        n = 10 * (2 + ("twenty", "thirty", "forty").index(tens))
        return n + UNITS.index(unit) if unit in UNITS[1:10] else None if unit else n
    return UNITS.index(word.lower()) if word.lower() in UNITS else None


def said(preamble):
    """({"columns": {column from 1: its words}, "left": the letters left over, "pairs": n, "sizes": (least, most)}, None), or
    (None, why) where the preamble does not say it all."""
    text = " ".join((preamble or "").split())
    form, left, pairs = SAYS.search(text), LEFT.search(text), PAIRS.search(text)
    if not (form and left and pairs):
        return None, "the preamble does not say how the words down the columns are laid out"
    columns = [number_said(w) for w in re.split(r",?\s+and\s+|,\s*", form[2])]
    told = {"columns": dict.fromkeys(columns, number_said(form[1])), "left": "".join(left[1].split()), "pairs": number_said(pairs[1]),
            "sizes": (number_said(pairs[2]), number_said(pairs[3]))}
    if None in (*columns, *told["columns"].values(), told["pairs"], *told["sizes"]):
        return None, "a number in the preamble cannot be read"
    return told, None


def words(lines):
    """([(its number, its length, whether it reads up, the line it is in, where it starts in that line's answer)] in the order of the
    numbers, None), or (None, why): the words of the numbered `lines`, two where a label links them ("10 and 2")."""
    out, sees = {}, {}
    for line in lines:
        label, clue = LABEL.fullmatch(line.get("label") or ""), line.get("clue") or {}
        if not label:
            return None, f"a clue line labelled {line.get('label')!r}"
        numbers = [int(n) for n in label.group(1, 2) if n]
        if see := SEE.fullmatch(clue.get("text") or ""):
            if not line.get("noAnswer"):
                return None, f"{label[0]} has its answer at {see[1]}, so its line has none (noAnswer)"
            sees[numbers[0]] = int(see[1])
            continue
        sizes = enumeration.counts(clue.get("enumeration") or "")
        if line.get("noAnswer") or len(sizes) != len(numbers):
            return None, f"{label[0]} has not one count for each of its words"
        for k, n in enumerate(numbers):
            if n in out:
                return None, f"two clues for {n}"
            out[n] = (n, sizes[k], bool(label[3]), line, sum(sizes[:k]))
    if sorted(out) != list(range(1, len(out) + 1)):
        return None, "the clues are not numbered 1, 2, 3 ..."
    linked = {n: w[3]["label"] for n, w in out.items() if w[4]}
    if linked.keys() != sees.keys() or any(int(LABEL.fullmatch(linked[n])[1]) != head for n, head in sees.items()):
        return None, "a clue \"See 10\" is not that of a word linked there"
    return [out[n] for n in sorted(out)], None


def misfit(told, across, lines, size):
    """Why the `across` lights (their lengths) and the clue `lines`, on `size` (cols, rows), are not what the preamble has `told`, or
    None."""
    cols, rows = size
    story, numbered = [li for li in lines if "label" not in li], [li for li in lines if "label" in li]
    if len(story) != 1 or not story[0].get("noAnswer") or lines[0] is not story[0]:
        return "the narrative is not one line, before the numbered clues"
    if len(across) != told["pairs"] or not all(told["sizes"][0] <= n <= told["sizes"][1] for n in across):
        return f"{len(across)} across lights of {min(across)} to {max(across)} squares, where the preamble has {told['pairs']} of {told['sizes']}"
    found, why = words(numbered)
    if why:
        return why
    most, others = max(told["columns"].values()), cols - len(told["columns"])
    if not all(1 <= c <= cols for c in told["columns"]) \
            or not others <= len(found) - sum(told["columns"].values()) <= others * (most - 1):
        return f"{len(found)} words do not go into {cols} columns as the preamble has them"
    if (n := sum(w[1] for w in found) + len(told["left"])) != cols * rows:
        return f"the words and the letters left over are {n}, and the grid has {cols * rows} squares"
    return None


def _lie(column, parts):
    """Whether the `parts` lie in the `column` of letters in their order down it, none on another."""
    at = 0
    for word in parts:
        if (at := column.find(word, at)) < 0:
            return False
        at += len(word)
    return True


def unlaid(told, columns, found):
    """Why the answers of the words `found` do not lie down the `columns` (strings) of the solved grid as the preamble has
    `told`, or None."""
    if bare := [w[3]["label"] for w in found if not w[3].get("solution")]:
        return f"the puzzle is solved and these clues have no answer: {', '.join(bare)}"
    answers = []
    for n, size, up, line, start in found:
        if len(line["solution"]) != sum(enumeration.counts(line["clue"]["enumeration"])):
            return f"{line['label']}: {line['solution']} is not as long as its count"
        answer = line["solution"][start:start + size]
        answers.append(answer[::-1] if up else answer)
    most = max(told["columns"].values())

    @functools.cache
    def fits(c, k):
        if c == len(columns):
            return k == len(answers)
        sizes = [told["columns"][c + 1]] if c + 1 in told["columns"] else range(1, most)
        return any(k + n <= len(answers) and _lie(columns[c], answers[k:k + n]) and fits(c + 1, k + n) for n in sizes)
    if not fits(0, 0):
        return "the answers do not lie down the columns in the order of their clues, as many in each as the preamble says"
    left = collections.Counter("".join(columns))
    left.subtract("".join(answers))
    if +left != collections.Counter(told["left"]) or -left:
        return "the letters left over are not those of the sentence in the preamble"
    return None


def tried(rows, lines, preamble):
    """Whether the grid `rows` is tried by the page's own counts, and fits: its across lights and its squares are as many as the
    `preamble` and the clue `lines` make them (misfit)."""
    told, _ = said(preamble)
    return bool(rows and lines and told) and misfit(told, [*map(len, runs(rows))], lines, (len(rows[0]), len(rows))) is None


def puzzle_of(built, rows, lines, numbers, preamble):
    """(the unsolved puzzle, None) of such a page, or (None, why). `built`: the puzzle of its grid with its own numbering, whose date,
    bars and the rest are the page's; `numbers`: the numbers printed in the grid, of which it has none."""
    told, why = said(preamble)
    if not why and numbers:
        why = "a printed number in the grid"
    if why:
        return None, why
    across = runs(rows)
    if why := misfit(told, [*map(len, across)], lines, (len(rows[0]), len(rows))):
        return None, why
    return {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, "lightPaths": "line", "noNumbers": True,
            "looseClues": True, "columnWords": {str(c): n for c, n in told["columns"].items()}, "preamble": preamble,
            "entries": [{"number": n, "direction": "across", "position": {"x": cells[0][1], "y": cells[0][0]}, "length": len(cells),
                         "clue": {"lines": []}, "solution": None} for n, cells in enumerate(across, 1)],
            "offGrid": lines}, None


def faults(puzzle, rows):
    """What is wrong with a `columnWords` puzzle whose grid is `rows`: its lights and lines are those the bars and the preamble make,
    and, once it is solved, its words lie down the columns as the preamble says."""
    if "columnWords" not in puzzle:
        return []
    if puzzle.get("lightPaths") != "line" or puzzle.get("noNumbers") is not True or puzzle.get("looseClues") is not True:
        return ["columnWords is on a puzzle of `lightPaths` line, `noNumbers` and `looseClues`"]
    told, why = said(puzzle.get("preamble"))
    if why:
        return [f"columnWords: {why}"]
    entries, lines = puzzle.get("entries") or [], puzzle.get("offGrid") or []
    out = [] if puzzle["columnWords"] == {str(c): n for c, n in told["columns"].items()} else ["columnWords is not the columns the preamble names"]
    held = [(e["direction"], [(y, x) for x, y in groups.cells(e)]) for e in entries]
    if held != [("across", list(cells)) for cells in runs(rows)]:
        out.append("columnWords: the entries are not the across lights between the bars")
    if any((e.get("clue") or {}) != {"lines": []} for e in entries):
        out.append("columnWords: a light names a clue line, and the page does not say which clue is a light's")
    if why := misfit(told, [e["length"] for e in entries], lines, (len(rows[0]), len(rows))):
        return [*out, f"columnWords: {why}"]
    if not out and all(e.get("solution") and len(e["solution"]) == e["length"] for e in entries):
        letters = {cell: c for e in entries for cell, c in zip(groups.cells(e), e["solution"])}
        columns = ["".join(letters.get((x, y), "#") for y in range(len(rows))) for x in range(len(rows[0]))]
        if why := unlaid(told, columns, words([li for li in lines if "label" in li])[0]):
            out.append(f"columnWords: {why}")
    return out


def answered(puzzle, rows, lights, told):
    """(`puzzle` with the letters `lights` ({entry id: ANSWER}) and each clue line's own answer `told` ({line id: ANSWER}), [why they
    cannot be]). No light names a line here, so a printed solution's reader gives the lines' answers, and the columns hold them."""
    owed = [cid for cid, _ in groups.off_grid(puzzle)]
    if set(told) != set(owed):
        return puzzle, ["--lines does not give the answer of each clue line of a page of words down its columns"]
    solved = copy.deepcopy(puzzle)
    for cid, item in groups.clue_holders(solved):
        item["solution"] = told[cid] if cid in told else lights[cid]
    return solved, faults(solved, rows)
