"""Clues inside running text: a page whose story, letter or poem cites its lights by number ("the 23D of 48B (5)") and that
prints no clue apart. Two typists cut the words round a number each their own way, so nothing is cut here: the text both
typed alike in the preamble is filed whole (file_typed_pages.running_puzzle), and every cite in it is held to the grid."""
import collections
import re

import reconstruct_grid as rg
from column_words import number_said
from light_cites import WAYS, cites
from paper_notes import MENDS

#: Answers that are all entered with as many letters left out: their counts are that many more than their squares.
LACK = re.compile(r"\banswers\b[^.;]{0,40}\ball lack (two|three|four) (?:consecutive )?letters\b")
FEW = {"two": 2, "three": 3, "four": 4}
#: The page's own key to its way letters, "B = Back : D = Down : U = Up." The story starts after it.
KEY = re.compile(r"(?<![\w.])[ABDRUX]\s*=\s*(?:(?:Across|Back|Down|Up|Revers\w*|anagram)\b|anag\.(?: of\b)?)\)?[.;:,]?\s*")
#: A page's key to a letter after a cite that is no way of a light: "X = anagram.", "15X", "29AX".
ANAGRAM_KEY = re.compile(r"(?<![\w.])X\s*=\s*anag(?:ram\b|\.)")
ANAGRAM_MARK = re.compile(r"(?<![\d,.])(\d{1,2}[ADUBR]?)X(?=s?(?![A-Za-z]))")
#: The page's own word that its lights of two squares have no clue.
NO_PAIRS = re.compile(r"\bNo clues? (?:are|is) given (?:for|to) (?:the )?(?:2|two)[- ]letter\b")
#: The way a page spells after a number where two lights start there, "31ac", "31dn".
SPELT = {"across": "ac", "down": "dn"}
#: The page's own count of the lights it gives no clue to, "The 23 unclued lights are names of Scottish islands", "The twenty-five ...".
UNCLUED = re.compile(r"\b[Tt]he (\d+|[a-z]+(?:-[a-z]+)?) unclued lights\b")
#: A cite with its way spelled out, as the Telegraph's stories give it: "28 across (5)", "6 down reversed (2, 3)".
SPELLED = re.compile(r"(?<![\d,.])(\d{1,2}) (across|down)\b(?: (?:reversed|beheaded))?(?:\s?\((\d+(?:, ?\d+)*)\))?", re.IGNORECASE)
SENTENCE = re.compile(r"[.!?][\u2019\u201d'\")]*\s+(?=[^\sa-z])")
#: Slanting lights listed under their own heading, by the numbers at their ends: "DIAGONALS ... ‘1-60 12-56’".
HEADED_SLANTS = re.compile(r"\bDIAGONALS\b[^‘“'\"]{0,300}[‘“'\"]\s?(\d{1,2}-\d{1,2}(?:\s+\d{1,2}-\d{1,2})*)\s?[’”'\"]")
#: The least share of a page's numbers its text cites before the page is taken for a story.
#: A page with no ordinary clues, whose text hides each answer's letters, mixed, in groups: it cites no light.
HIDDEN = re.compile(r"\bletters of (?:the )?successive answers\b[^:]{0,100}?\bmixed, in groups embedded\b")
#: A page whose lights are words of quoted verse, each replaced by its light's number, lettered or not.
CONTAINED = re.compile(r"\bThe lights are contained in the following\b")
SHARE = 0.6
#: A page whose story has a blank for each answer, and the instructions' own list of the lights the blanks are, in their order:
#: "Missing words are in following order: 13, 14, 23 Ac., ... 30 rev. 42, ... 12 22 18, ... 6 Anag.": a comma parts two blanks.
MISSING = re.compile(r"\b[Mm]issing words are in (?:the )?following order:\s*([^:]+?)\.?\s*$")
LISTED = re.compile(r"(\d{1,2})(?:\s?(Ac|Dn)\b\.?)?(?:\s?(?:rev|Anag)\b\.?)?(?:\s+|$)")
#: A page's key to a letter before a number, "Prefixes: A=Anag.; M=Mixed; ... X=Diagonal", and a cite of such a light.
SLANT_KEY = re.compile(r"\bPrefixes\s*:[^:]*\bX\s*=\s*Diagonal\b")
SLANT = re.compile(r"(?<!\w)X(\d{1,2})(?!\w)")
#: A cell of a page's reference table, a light's number and the letter of the line that cites it, "27. o."
REFERRED = re.compile(r"(\d{1,2})\.?\s*([a-z])\.?")
#: The star a page's footnote explains, between a cite's number and its way, "34**U"; and a chain of bare numbers before one with a way, "27-14-28A".
STARRED = re.compile(r"(?<=\d)\*+(?=[ABDRU](?![A-Za-z]))")
CHAINED = re.compile(r"(?<![\d,.])((?:\d{1,2}-)+\d{1,2})([ABDRU])(?![A-Za-z])")
#: A page's own word that its bracketed counts are of words, not letters: "the numbers in brackets indicate the number of words in the answer".
WORD_COUNTS = re.compile(r"\bnumbers? in brackets (?:indicates?|gives?|is|are) the number of words in (?:the|each) answers?\b")
#: The heading over the clues, which one typist sets in the running text and another leaves out: "Humpty-Dumpty-ish! CLUES Watts Ena Name?"
HEADING = re.compile(r"(?<=[.!?:])\s+(?:CLUES|Clues:)(?=\s+[^\sa-z])")
#: The row of stars between a page's instructions and its story.
STARS = re.compile(r"(?:\*\s*){3}(?=[^\s*])")
BLANK = re.compile(r"\u2026|\.(?:\s?\.){2,3}")


def words(text):
    """The letters and figures of `text`: what two typists of one text must share."""
    return re.sub(r"[\W_]+", "", text or "").lower()


#: A cite's count, "fell from 30A (2) at Paddington".
CITE_COUNT = re.compile(r"\(\d{1,2}(?:[,-] ?\d{1,2})*\)")


def quoted(clue, text):
    """Whether the typed `clue` is a stretch of the running `text`, word for word. A typist who cuts a clue sets its count after
    it, so the bracketed counts of both are out: read() has held each of them, where the text prints it, to the grid."""
    said, whole = (words(CITE_COUNT.sub(" ", t or "")) for t in (clue, text))
    return bool(said) and said in whole


def blanks(head, lines, rows, at):
    """None for instructions `head` that do not list the lights the blanks of the story `lines` are (MISSING). Else why the list
    is not the page's, or "": each comma's part is one blank, each number in it one light of the grid (the way said where two
    of three squares or more start there), and every light is listed once, save one of two squares, which a paper gives no clue."""
    if not (said := MISSING.search(head or "")):
        return None
    starts, listed = {}, []
    for (_, way), cells in rg.light_cells(rows).items():
        if cells[0] in at:
            starts.setdefault(at[cells[0]], {})[way] = len(cells)
        elif len(cells) > 2:
            return f"a light starts at {cells[0]}, which prints no number"
    parts = [part.strip() for part in said[1].split(",")]
    for part in parts:
        if not part or LISTED.sub("", part):
            return f"{part!r} is no list of lights"
        for n, way in LISTED.findall(part):
            ways = {w: size for w, size in starts.get(int(n), {}).items() if not way or w == WAYS[way.lower()]}
            if len(ways) > 1:
                ways = {w: size for w, size in ways.items() if size > 2}
            if len(ways) != 1:
                return f"{n} {way}".strip() + (" is two lights" if ways else " is no light")
            listed.append(f"{n}-{min(ways)}")
    if twice := sorted(k for k, n in collections.Counter(listed).items() if n > 1):
        return f"{', '.join(twice)} listed twice"
    if left := sorted({f"{n}-{way}" for n, ways in starts.items() for way, size in ways.items() if size > 2} - set(listed)):
        return f"{', '.join(left)} not listed"
    gaps = sum(len(BLANK.findall(line)) for line in lines)
    return "" if gaps == len(parts) else f"{gaps} blanks and {len(parts)} missing words listed"


def ruled(lines, rows, at, letters):
    """(the lines' texts with every doubtful "?" settled, the X cites {"X1": [(y, x)]}), or why not. For a page whose key has
    "X=Diagonal" and whose numbered squares print beside the number the letters of clues that use it (`letters`, {number: "cj"}, `lines` [(letter, text)]).
    "X1" is the diagonal from the corner square 1 to the far corner, through no block. A "?" a reader typed for a broken
    figure before another is the one figure, or none, for which the line cites each number that prints its letter, and no other reading does."""
    where, sizes, aslant = {n: cell for cell, n in at.items()}, (len(rows), len(rows[0])), {}
    for n in sorted({int(n) for _, text in lines for n in SLANT.findall(text)}):
        y, x = where.get(n, (None, None))
        cells = [(k if y == 0 else sizes[0] - 1 - k, k if x == 0 else sizes[1] - 1 - k) for k in range(sizes[0])]
        if sizes[0] != sizes[1] or y not in (0, sizes[0] - 1) or x not in (0, sizes[1] - 1) or any(rows[v][u] == "#" for v, u in cells):
            return f"no diagonal runs from corner to corner at X{n}"
        aslant[f"X{n}"] = cells
    used = {}
    for letter, text in lines:
        names = {n for n, signs in letters.items() if letter in signs}
        fits = {}
        for figure in ("", *"123456789") if "?" in text else ("",):
            tried = text.replace("?", figure, 1)
            cited = {n for chain, *_ in cites(SLANT.sub("", tried)) for n, *_ in chain} | {int(n) for n in SLANT.findall(tried)}
            if names <= cited <= set(where):
                fits[tried] = cited
        if len(fits) != 1 or "?" in next(iter(fits)):
            return f"line {letter} does not cite the numbers that print its letter, {sorted(names)}" if not fits else f"line {letter} can be read two ways"
        used[letter], = fits.items()
    if len(used) != len(lines):
        return "two lines have one letter"
    if stray := sorted(set("".join(letters.values())) - set(used)):
        return f"the squares print {', '.join(stray)}, no line's letter"
    if bare := sorted(set().union(*(cited for _, cited in used.values())) - {n for n, signs in letters.items() if signs}):
        return f"{bare} are cited and print no line's letter"
    return [text for text, _ in used.values()], aslant


def reference(table):
    """{(number, way): letter} of a printed table (`preambleTable`) that names beside every light the lettered line its cite is
    in, "1. g." down its columns under ACROSS and DOWN (Listener 192); None for any other table."""
    rows, out, way = table["rows"], {}, None
    for cell in (row[x].strip() for x in range(max(map(len, rows))) for row in rows if x < len(row)):
        if cell.lower() in ("across", "down"):
            way = cell.lower()
        elif cell:
            if not way or not (m := REFERRED.fullmatch(cell)) or (int(m[1]), way) in out:
                return None
            out[int(m[1]), way] = m[2]
    return out if {way for _, way in out} == {"across", "down"} else None


def referred(lines, table, rows, at, head):
    """The texts of `lines` [(letter, text)] as their cites read, or why they are not the page's. Each line cites the lights its
    letter stands beside in `table` (reference), all of them and no other, and a light the table leaves out has two squares.
    A star the instructions `head` explain ("* Last letter missing.") parts a number from its way, "29*D"; a bare number
    in a chain has the way of the next that says one, "27-14-28A"."""
    texts, used = [], collections.defaultdict(set)
    if len({letter for letter, _ in lines}) != len(lines):
        return "two lines have one letter"
    for letter, text in lines:
        for stars in {m[0] for m in STARRED.finditer(text)}:
            if not re.search(rf"(?<!\*){re.escape(stars)} ?[A-Z]", head):
                return f"the instructions do not say what {stars} is"
        text = CHAINED.sub(lambda m: re.sub(r"\d+(?=-)", lambda n: n[0] + m[2], m[1]) + m[2], STARRED.sub("", text))
        used[letter] = {(n, way) for chain, *_ in cites(text) for n, way, _ in chain}
        texts.append(text)
    for letter in sorted({*used, *table.values()}):
        want = {light for light, said in table.items() if said == letter}
        if odd := sorted(f"{n} {way or ''}".strip() for n, way in want ^ used[letter]):
            return f"line {letter} and the reference table differ on {', '.join(odd)}"
    lights = {(at.get(cells[0]), way): len(cells) for (_, way), cells in rg.light_cells(rows).items()}
    if odd := sorted(f"{n} {way}" for n, way in set(table) - set(lights)):
        return f"the reference table has {', '.join(odd)}, no light"
    if odd := sorted(f"{n or 'an unnumbered'} {way}" for (n, way), size in lights.items() if size > 2 and (n, way) not in table):
        return f"the reference table leaves out {', '.join(odd)}"
    return texts


def split(text):
    """(the instructions, the story) of `text`: the story starts at the first sentence after the page's key, or its count of unclued lights, that cites.
    A key with no cite after it is printed at the story's foot and stays in it: "... any further 23A. A=Across, D=Down, R=Reversed, U=Up."."""
    start = max((m.end() for rule in (KEY, UNCLUED) for m in rule.finditer(text) if cites(text[m.end():])), default=0)
    first = next((at for *_, at in cites(text[start:])), None)
    if first is None:
        return text, ""
    start += max((m.end() for m in SENTENCE.finditer(text[start:start + first])), default=0)
    return text[:start].strip(), re.sub(rf"^{STARS.pattern}", "", text[start:].strip())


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


def headed_slants(text):
    """[(from, to)]: the numbers at the ends of the slanting lights `text` lists under a DIAGONALS heading."""
    return [tuple(map(int, pair.split("-"))) for m in HEADED_SLANTS.finditer(text or "") for pair in m[1].split()]


def mended(story, note, starts):
    """`story` as its cites are held to the grid: each cite that `note` quotes as wrong (MENDS) and that fits no light of
    `starts` ({number: {way: length}}) reads as the note says, where that one does fit. The filed words stay as printed."""
    fits = lambda said: (found := cites(said)) and all(
        n in starts and (not way or way in starts[n]) for chain, *_ in found for n, way, _ in chain)
    # a bare number where two lights start names neither
    bare = lambda said: any(not way and len(starts.get(n, ())) > 1 for chain, *_ in cites(said) for n, way, _ in chain)
    for wrong, right in MENDS.findall(note or ""):
        if cites(wrong) and (not fits(wrong) or bare(wrong)) and fits(right) and not bare(right):
            story = re.sub(rf"(?<![\d,.]){re.escape(wrong.rstrip('.'))}(?![\w])", lambda _: right.rstrip("."), story)
    return story


def spelled_misfit(text, lengths, note=None):
    """Why the cites of `text`, a story that spells each way out (SPELLED), are not the lights of `lengths` ({light:
    squares}), or None: every cite names a light, its count fills it, and every light is cited. `note`: the page's row
    of paper_error_notes.json, each cite it quotes as wrong (MENDS) read as it says."""
    for wrong, right in MENDS.findall(note or ""):
        text = re.sub(rf"(?<!\d){re.escape(wrong)}", lambda _, right=right: right, text)
    bad, cited = [], set()
    for m in SPELLED.finditer(text):
        light = f"{int(m[1])}-{m[2].lower()}"
        cited.add(light)
        if light not in lengths:
            bad.append(f"{m[0]!r} (no such light)")
        elif m[3] and sum(map(int, re.findall(r"\d+", m[3]))) != lengths[light]:
            bad.append(f"{m[0]!r} ({lengths[light]} squares)")
    if bad:
        return f"held: clues in running text: {len(bad)} cites do not fit the grid: {'; '.join(bad[:6])}"
    if left := sorted(set(lengths) - cited):
        return f"held: clues in running text: no cite of {', '.join(left[:8])}"
    return None


def joined(found, story, starts):
    """`found` (cites of `story`) with the lights one count is printed after read as one cite, "34U, 44U(4)", "in the 37A,
    36A(5) of": cites with a way letter, commas alone between them, where the count is not its own light's and is the sum
    of theirs. `starts`: {number: {way: length}}."""
    size = lambda cite: sum(starts.get(n, {}).get(way, 99) for n, way, _ in cite[0])
    out = []
    for cite in found:
        chain, count, aslant, where = cite
        if out and count and not aslant and size(cite) != count:
            before, uncounted, sloping, start = out[-1]
            if (uncounted is None and not sloping and all(way for _, way, _ in before + chain)
                    and re.fullmatch(r"\d+\s?[A-Za-z]+, ?", story[start:where]) and size(out[-1]) + size(cite) == count):
                out[-1] = before + chain, count, False, start
                continue
        out.append(cite)
    return out


def read(texts, grids, numbers, over=(), head=None, note=None):
    """What a page is whose typed preambles are `texts`, its typed grids `grids` and their printed `numbers` ({(y, x): n}), a
    list each by reader: None where it is no story, else ({"preamble", "story", "turned": the lights entered backwards,
    "cited": the numbers the page names, "aslant": {"11-59": the squares of the light between those numbers},
    "uncited": the lights of three squares or more it does not cite}, None) or (None, why it is held). `over`: the lights that two
    readers say have squares of several letters, whose counts are over them (file_typed_pages.lay_counted holds them to it).
    `head`: the instructions of a page whose `texts` are typed apart from them and are the story alone. `note`: the page's
    row of paper_error_notes.json, for a cite the paper misprinted (mended)."""
    if len(texts) < 2 or len(grids) < 2 or len(numbers) < 2:
        return None
    # where one typist set the heading, the story starts under it: the pages' words are then held to one another without it
    headed = next((parts for t in texts if head is None and len(parts := HEADING.split(t)) == 2 and cites(parts[1])), None)
    texts = [HEADING.sub(" ", t) for t in texts] if headed else texts
    # the anagram mark says nothing of the light: the cites are read without it, the filed words keep it
    unmarked = (lambda t: ANAGRAM_MARK.sub(r"\1", t)) if ANAGRAM_KEY.search(f"{head or ''} {texts[0]}") else lambda t: t
    preamble, story = [part.strip() for part in headed] if headed else split(texts[0]) if head is None else (head, texts[0])
    rows, at = grids[0], numbers[0]
    starts, through = collections.defaultdict(dict), set()
    for (_, way), cells in rg.light_cells(rows).items():
        through.update((at[cell], way) for cell in cells if cell in at)
        if cells[0] in at:
            starts[at[cells[0]]][way] = len(cells)
    lights = {(n, way) for n, ways in starts.items() for way in ways}
    printed, story = story, mended(unmarked(story), note, starts)
    said_text = unmarked(texts[0])
    worded = bool(WORD_COUNTS.search(preamble))  # its counts are of words, and hold a light to that many squares at least
    found = cites(story) if worded else joined(cites(story), story, starts)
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
    sloping, lone, ends = {}, set(), {n for chain, _, aslant, _ in cites(said_text) if aslant for n, *_ in chain}
    # on a page that writes no "B" for a light entered backwards, its "R" is backwards whichever way the light runs
    either = not re.search(r"\d\s?B(?![A-Za-z])", said_text)
    for chain, count, aslant, where in cites(said_text):
        if aslant:
            cells = diagonal(rows, at, [n for n, *_ in chain])
            if not cells or count not in (None, len(cells)):
                return None, f"held: clues in running text: no diagonal of the grid is {texts[0][where:where + 24]!r}"
            sloping["-".join(str(n) for n, *_ in chain)] = cells
    for pair in headed_slants(said_text):
        if not (cells := diagonal(rows, at, [*pair])):
            return None, f"held: clues in running text: no diagonal of the grid runs {pair[0]}-{pair[1]}"
        sloping[f"{pair[0]}-{pair[1]}"] = cells
    for chain, count, aslant, where in found:
        said = story[where:where + 24].split("\n")[0]
        if aslant:
            continue
        if not bare_too and count is None and not any(way for _, way, _ in chain):
            continue
        size, have = 0, [None]
        for n, way, back in chain:
            # a number no light starts at is a light of its one square, "34D" where only an across light runs through it
            if n in at.values() and n not in starts and (n, way) not in through:
                lone.add(n)
                size += 1
                continue
            have = [way] if way in starts.get(n, ()) else [] if way else [*starts.get(n, ())]
            if not have and back and way == "across" and either and "down" in starts.get(n, ()):
                have = ["down"]
            # a bare number where two lights start, one of which the text cites elsewhere as "31dn", is the other
            if len(have) > 1:
                spelt = {w for w in have if re.search(rf"(?<![\d,.]){n}\s?{SPELT[w]}", said_text)}
                have = [w for w in have if w not in spelt] if len(spelt) == 1 else have
            # the down letter set small, "them of 25d", where two lights start: elsewhere a "d" is the word's ending, "X49d"
            if len(have) > 1 and re.match(rf"{n}d(?![A-Za-z])", story[where:]):
                have = ["down"]
            # where the page gives no clue to a light of two squares, the clue is the longer light's
            if len(have) > 1 and NO_PAIRS.search(f"{preamble} {said_text}"):
                have = [w for w in have if starts[n][w] > 2] or have
            if len(have) != 1:
                bad.append(f"{said!r} ({'two lights' if have else 'no light'} at {n})")
                break
            ways[n, have[0]].add(back)
            size += starts[n][have[0]] + short
        else:
            if count and (count > size if worded else count != size) and not (len(chain) == 1 and count > size and f"{chain[0][0]}-{have[0]}" in over):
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
    if left and (m := UNCLUED.search(preamble)) and number_said(m[1]) == bare + len(left):
        left = []
    if len(left) > 1:
        return None, f"held: clues in running text: no cite of {', '.join(f'{n}-{way}' for n, way in left[:8])}"
    # a light cited both ways is one the text also reads backwards: it is entered forwards
    return {"preamble": preamble, "story": printed,
            "cited": {n for chain, *_ in cites(mended(said_text, note, starts)) for n, *_ in chain}, "aslant": sloping,
            "uncited": [f"{n} {way}" for n, way in left],
            "turned": {f"{n}-{way}" for (n, way), backs in ways.items() if backs == {True}}}, None
