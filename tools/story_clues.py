"""Clues inside running text: a page whose story, letter or poem cites its lights by number ("the 23D of 48B (5)") and that
prints no clue apart. Two typists cut the words round a number each their own way, so nothing is cut here: the text both
typed alike in the preamble is filed whole (file_typed_pages.running_puzzle), and every cite in it is held to the grid."""
import collections
import re

import reconstruct_grid as rg

WAYS = {"a": "across", "b": "across", "r": "across", "ac": "across", "d": "down", "u": "down", "dn": "down",
        "ar": "across", "du": "down"}
#: One cite: "48B", "38 ac rev", "1 dns", "61 rev", "8AR", "8DU", "22"; a letter may stand before it ("un23"), never a figure.
ONE = r"\d{1,2}(?!\d)(?:\s?(?:ac|dn)s?\b(?:\s+rev\b)?|(?:AR|DU)\b|\s+rev\b|[ABDRU](?:(?=s\b)|(?![A-Za-z])))?"
#: Cites read on as one answer, "60A+28D (4)", with the count of them all, or of each word, "11U (2, 2, 3)"; and the two numbers a slanting light runs between,
#: "11-59 diag", "'11-67' (3 words diagonal: 1, 4, 8)".
CITE = re.compile(rf"(?<![\d,.])({ONE}(?:[-\u2013+.&]{ONE})*)(?!\d|[.,]\d)"
                  r"(?:([\s'\u2019]*(?:\(\d words )?diag(?:onal)?\b(?:\s?: ?([\d, ]+)\))?)|\s?\((\d+(?:, ?\d+)*)\))?")
#: Answers that are all entered with as many letters left out: their counts are that many more than their squares.
LACK = re.compile(r"\banswers\b[^.;]{0,40}\ball lack (two|three|four) (?:consecutive )?letters\b")
FEW = {"two": 2, "three": 3, "four": 4}
PART = re.compile(r"(\d{1,2})\s?(ac|dn|AR|DU|[ABDRU])?s?(\s*rev)?")
#: The page's own key to its way letters, "B = Back : D = Down : U = Up." The story starts after it.
KEY = re.compile(r"(?<![\w.])[ABDRU]\s*=\s*(?:Across|Back|Down|Up|Revers\w*)\b[.;:,]?\s*")
#: The page's own count of the lights it gives no clue to, "The 23 unclued lights are names of Scottish islands."
UNCLUED = re.compile(r"\b[Tt]he (\d+) unclued lights\b")
SENTENCE = re.compile(r"[.!?][\u2019\u201d'\")]*\s+(?=[^\sa-z])")
#: The least share of a page's numbers its text cites before the page is taken for a story.
SHARE = 0.6


def words(text):
    """The letters and figures of `text`: what two typists of one text must share."""
    return re.sub(r"[\W_]+", "", text or "").lower()


def cites(text):
    """[([(number, way or None, backwards)], count or None, whether it is a slanting light, where)] of `text`."""
    return [([(int(n), WAYS.get((way or "").lower()), bool(rev) or way in ("B", "R", "U", "AR", "DU")) for n, way, rev in PART.findall(m[1])],
             sum(map(int, re.findall(r"\d+", m[4] or m[3] or ""))) or None, bool(m[2]), m.start()) for m in CITE.finditer(text)]


def split(text):
    """(the instructions, the story) of `text`: the story starts at the first sentence after the page's key, or its count of unclued lights, that cites."""
    start = max((m.end() for rule in (KEY, UNCLUED) for m in rule.finditer(text)), default=0)
    first = next((at for *_, at in cites(text[start:])), None)
    if first is None:
        return text, ""
    start += max((m.end() for m in SENTENCE.finditer(text[start:start + first])), default=0)
    return text[:start].strip(), text[start:].strip()


def diagonal(rows, at, ends):
    """The squares [(y, x)] from the first of the two printed numbers `ends` to the second, on one diagonal; else None."""
    where = {n: cell for cell, n in at.items()}
    if len(ends) != 2 or not set(ends) <= set(where):
        return None
    (y, x), (v, u) = (where[n] for n in ends)
    far = abs(v - y)
    if not far or abs(u - x) != far:
        return None
    cells = [(y + (v - y) // far * i, x + (u - x) // far * i) for i in range(far + 1)]
    return None if any(rows[r][c] == "#" for r, c in cells) else cells


def read(texts, grids, numbers, over=()):
    """What a page is whose typed preambles are `texts`, its typed grids `grids` and their printed `numbers` ({(y, x): n}), a
    list each by reader: None where it is no story, else ({"preamble", "story", "turned": the lights entered backwards,
    "cited": the numbers the page names, "aslant": {"11-59": the squares of the light between those numbers},
    "uncited": the lights of three squares or more it does not cite}, None) or (None, why it is held). `over`: the lights that two
    readers say have squares of several letters, whose counts are over them (file_typed_pages.lay_counted holds them to it)."""
    if len(texts) < 2 or len(grids) < 2 or len(numbers) < 2:
        return None
    preamble, story = split(texts[0])
    rows, at = grids[0], numbers[0]
    starts = collections.defaultdict(dict)
    for (_, way), cells in rg.light_cells(rows).items():
        if cells[0] in at:
            starts[at[cells[0]]][way] = len(cells)
    lights = {(n, way) for n, ways in starts.items() for way in ways}
    found = cites(story)
    named = {n for chain, *_ in found for n, *_ in chain}
    if not lights or len(named & set(starts)) < SHARE * len(starts):
        return None
    if any(words(t) != words(texts[0]) for t in texts[1:]):
        return None, "held: clues in running text: the readers' texts differ in their words"
    if any(g != rows for g in grids[1:]) or any(n != at for n in numbers[1:]):
        return None, "held: clues in running text want two readers who type the grid and the numbers alike"
    # where the lettered cites name every light, a bare number is a word of the story
    lettered = {(n, way) for chain, _, aslant, _ in found for n, way, _ in chain if way and not aslant}
    bare_too = not lights <= lettered
    ways, bad, short = collections.defaultdict(set), [], FEW[m[1]] if (m := LACK.search(preamble)) else 0
    sloping, lone, ends = {}, set(), {n for chain, _, aslant, _ in cites(texts[0]) if aslant for n, *_ in chain}
    for chain, count, aslant, where in cites(texts[0]):
        if aslant:
            cells = diagonal(rows, at, [n for n, *_ in chain])
            if not cells or count not in (None, len(cells)):
                return None, f"held: clues in running text: no diagonal of the grid is {texts[0][where:where + 24]!r}"
            sloping["-".join(str(n) for n, *_ in chain)] = cells
    for chain, count, aslant, where in found:
        said = story[where:where + 24].split("\n")[0]
        if aslant:
            continue
        if not bare_too and count is None and not any(way for _, way, _ in chain):
            continue
        size, have = 0, [None]
        for n, way, back in chain:
            if not way and n in at.values() and n not in starts:  # a number no light starts at is a light of its one square
                lone.add(n)
                size += 1
                continue
            have = [way] if way in starts.get(n, ()) else [] if way else [*starts.get(n, ())]
            if len(have) != 1:
                bad.append(f"{said!r} ({'two lights' if have else 'no light'} at {n})")
                break
            ways[n, have[0]].add(back)
            size += starts[n][have[0]] + short
        else:
            if count and count != size and not (len(chain) == 1 and count > size and f"{chain[0][0]}-{have[0]}" in over):
                bad.append(f"{said!r} ({size} squares)")
    if bad:
        return None, f"held: clues in running text: {len(bad)} cites do not fit the grid: {'; '.join(bad[:6])}"
    if odd := sorted(ends & lone):
        return None, f"held: clues in running text: {odd} end a diagonal and are cited alone, on no light"
    # The Listener gives no clue "for words of two letters"; a longer light no reader's text cites is the page's own slip, one
    # at most, and told.
    left = sorted(light for light in lights - set(ways) if starts[light[0]][light[1]] > 2)
    # a page that counts its unclued lights has no slip where the lights without a number and those not cited make that count
    bare = sum(cells[0] not in at and len(cells) > 2 for cells in rg.light_cells(rows).values())
    if left and (m := UNCLUED.search(preamble)) and int(m[1]) == bare + len(left):
        left = []
    if len(left) > 1:
        return None, f"held: clues in running text: no cite of {', '.join(f'{n}-{way}' for n, way in left[:8])}"
    # a light cited both ways is one the text also reads backwards: it is entered forwards
    return {"preamble": preamble, "story": story, "cited": {n for chain, *_ in cites(texts[0]) for n, *_ in chain}, "aslant": sloping,
            "uncited": [f"{n} {way}" for n, way in left],
            "turned": {f"{n}-{way}" for (n, way), backs in ways.items() if backs == {True}}}, None
