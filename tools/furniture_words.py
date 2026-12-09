"""Page furniture a reader ran onto a clue: the issue's dateline, a running head, a solution grid's letters.

A page prints its own date and title ("THE NATION/June 27,1966", "December 24,1960"), a head over the day's
solution ("Solution 11,292", "Yesterday's solution 24,902") or over the clue list ("CROSS-WORD No."), and a
solution grid beside the clues, each in boxes of its own. A scan that reads a line across the page, or one
column's foot into the next column's head, files them in the middle or at the end of a clue. A clue can print
a date, "solution" or spaced single letters itself ("Sometime during June 7, 1944?", "A B C D F or G"), so the
words never decide it: the readers' cached words (word boxes in page coordinates, see heading_words.readings)
do. A run in a clue is cut when

  dateline: it is a date (month, day, year) that is the puzzle's own date, and a box of its own holds that date
      and nothing but the page's title in capitals before it (or a weekday), and no box holds the date among
      words the clue also holds ("Stye ready to be operated on on October 1, 1975" is a line of the clue);
  head: it is a "Solution N" / "Yesterday's solution N" / "CROSS-WORD No." run, and a box of its own holds
      exactly that head (the clue's run, a number cut short, is the opening of the box's) and no box holds it
      among words the clue also holds;
  letters: it is two or more single letters in a row, and one reading's boxes hold each of them alone, in
      that order along one printed row with no single letter between, and no box of that reading holds the
      run's letters together (a line that prints "A B C D F or G" is one box).

A clue left with no words stands as filed. The scan filer's read_puzzle runs this on each puzzle it reads
(scan() and the OCR modules are untouched, so no page is scanned again), and tools can run `cut` on a filed
clue and the page's cached words."""
import re

import heading_words
import label_words

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

#: A date as a page prints it: month (or its OCR slip), day, year.
DATE = re.compile(r"(?P<mon>[A-Za-z]{3,10})\.?\s*(?P<day>\d{1,2})\s*[,.]?\s*(?P<year>\d{4})(?!\d)")
#: A running head with a number: the day's solution, or the clue list's title with its "No.".
_NUM = r"\d+(?:,\s?\d{3})*"
HEAD = re.compile(r"(?:yesterday['’]?s\s*solution|solution(?:\s*to)?(?:\s*puzzle)?(?:\s*no\.?)?)\s*" + _NUM
                  + r"|cross-?\s?word\s*no\.?(?:\s*" + _NUM + ")?", re.I)
#: A solution grid prints capitals: a lower-case "a" in a clue is its article, never a cell's letter.
_SINGLE = re.compile(r"[A-Z]")
_WORDS = re.compile(r"[A-Za-z]{3,}")


def alnum(text):
    """The letters and digits of `text`, lower case: spacing, marks and case do not count."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _near(a, b):
    """Whether OCR slips of a month's name: `a` is a prefix of `b` (an abbreviation) or within two edits of it."""
    a, b = a.lower(), b.lower()
    if len(a) >= 3 and b.startswith(a):
        return True
    if abs(len(a) - len(b)) > 2:
        return False
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1] <= 2


def own_dates(text, date):
    """[(start, end)] of each date in `text` that is `date` (the puzzle's "YYYY-MM-DD"): its month a slip of that
    month's name, its day and year exact."""
    try:
        year, month, day = (int(x) for x in str(date).split("-")[:3])
    except ValueError:
        return []
    if not 1 <= month <= 12:
        return []
    out = []
    for m in DATE.finditer(text or ""):
        if int(m["year"]) == year and int(m["day"]) == day and _near(m["mon"], MONTHS[month - 1]):
            out.append(m.span())
    return out


def _title(before):
    """Whether `before`, the text left of a date in a box, is only the page's title: capitals (or a weekday)."""
    for w in re.findall(r"[A-Za-z]+", before):
        if not (w.isupper() or w.lower() in WEEKDAYS):
            return False
    return True


def _prose(text):
    """The words of `text` of three letters or more, lower case."""
    return {w.lower() for w in _WORDS.findall(text)}


def dateline_boxes(windows, date, rest):
    """(titles, held): the title words (alnum) before the date in each box of its own that holds `date` and no
    prose, and whether some box holds `date` among words (three letters or more) `rest` also has."""
    titles = []
    mine = _prose(rest)
    held = False
    for ws in windows:
        for w in ws:
            text = str(w[4])
            for s, e in own_dates(text, date):
                before, after = text[:s], text[e:]
                if _title(before) and not re.search(r"[A-Za-z0-9]", after):
                    titles.append(before)
                elif mine & (_prose(before) | _prose(after)):
                    held = True
    return titles, held


def _extend(text, start, title):
    """`start` moved left over the page's title words (`title`, a box's text before its date) the clue holds
    right before it: the longest run of the title's last words that ends the clue's text before `start`."""
    words = re.findall(r"[A-Za-z0-9]+", title)
    before = alnum(text[:start])
    for k in range(len(words)):
        want = alnum("".join(words[k:]))
        if want and before.endswith(want):
            # walk back over exactly those characters
            n, i = len(want), start
            while n and i > 0:
                i -= 1
                if text[i].isalnum():
                    n -= 1
            return i
    return start


def date_cuts(text, date, windows):
    """[(start, end)] of the issue's own dateline in `text`, page-proved (see the module doc)."""
    cuts = []
    for s, e in own_dates(text, date):
        rest = text[:s] + " " + text[e:]
        titles, held = dateline_boxes(windows, date, rest)
        if titles and not held:
            title = max(titles, key=len)
            cuts.append((_extend(text, s, title), e))
    return cuts


def head_cuts(text, windows):
    """[(start, end)] of each running head in `text` a box of its own holds, page-proved."""
    cuts = []
    for m in HEAD.finditer(text or ""):
        run = alnum(m.group(0))
        rest = text[:m.start()] + " " + text[m.end():]
        mine = _prose(rest)
        whole = held = False
        for ws in windows:
            for w in ws:
                t = str(w[4])
                if alnum(t).startswith(run) and HEAD.fullmatch(t.strip()):
                    whole = True
                elif run in alnum(t) and mine & _prose(HEAD.sub(" ", t)):
                    held = True
        if whole and not held:
            cuts.append(m.span())
    return cuts


def letter_runs(text):
    """[(tokens, spans, neighbours)] of each run of two or more single letters in `text`: the run's tokens and
    their (start, end)s, and the (alnum) words of the tokens right before and after it (those it has)."""
    toks = [(m.group(0), m.span()) for m in re.finditer(r"\S+", text or "")]
    runs, i = [], 0
    while i < len(toks):
        if _SINGLE.fullmatch(toks[i][0]):
            j = i
            while j < len(toks) and _SINGLE.fullmatch(toks[j][0]):
                j += 1
            if j - i >= 2:
                side = [alnum(toks[k][0]) for k in (i - 1, j) if 0 <= k < len(toks)]
                runs.append(([t[0] for t in toks[i:j]], [t[1] for t in toks[i:j]], [w for w in side if len(w) > 1]))
            i = j
        else:
            i += 1
    return runs


def _single(w):
    return len(alnum(w[4])) == 1 and len(str(w[4]).strip()) <= 2


def _reads_lines(text, spans, ws):
    """Whether window `ws` reads this clue in lines: a box of it holds two of the clue's words that stand side by
    side outside the run at `spans` (a word-by-word reader's boxes never do, and they split any line's letters)."""
    toks = [(m.group(0), m.span()) for m in re.finditer(r"\S+", text)]
    inside = lambda sp: spans[0][0] <= sp[0] and sp[1] <= spans[-1][1]
    for (a, sa), (b, sb) in zip(toks, toks[1:]):
        pair = alnum(a) + alnum(b)
        if len(alnum(a)) > 1 and len(alnum(b)) > 1 and not inside(sa) and not inside(sb) \
                and any(pair in alnum(w[4]) for w in ws):
            return True
    return False


def _apart(got, ws, side):
    """Whether boxes `got` (one run, left to right on a row) stand clear of the words of their row: every word
    box beside them on that row, there being one, is more than the run's own height away, and one of them
    holds a word (of `side`) the clue has next to the run: the letters stand on the clue's own row. A clue's own
    letters ("to a T", "the E E C") stand a word's space from its words; a solution grid's stand a column away."""
    height = max(w[3] - w[1] for w in got)
    near = [w for w in ws if not _single(w) and heading_words._on_row(w, got[0])]
    left = [got[0][0] - w[2] for w in near if w[2] <= got[0][0]]
    right = [w[0] - got[-1][2] for w in near if w[0] >= got[-1][2]]
    gaps = [min(side) for side in (left, right) if side]
    return (bool(gaps) and all(g > height for g in gaps) and len(near) == len(left) + len(right)
            and any(w in alnum(b[4]) for b in near for w in side))


def _lone(letters, ws, side):
    """The boxes of window `ws` that hold `letters` as single letters next to each other along one printed row,
    standing clear of the row's other boxes (_apart), none of its boxes holding them together as words; else None."""
    want = [c.lower() for c in letters]
    for w in ws:
        if not _single(w) and len(alnum(w[4])) > 1:
            words = [alnum(t) for t in str(w[4]).split()]
            if any(words[k:k + len(want)] == want for k in range(len(words))):
                return None
    singles = [w for w in ws if _single(w)]
    for g in singles:
        if alnum(g[4]) != want[0]:
            continue
        mates = sorted((w for w in singles if heading_words._on_row(w, g)), key=lambda w: w[0])
        k = mates.index(g)
        got = mates[k:k + len(want)]
        if len(got) == len(want) and [alnum(w[4]) for w in got] == want and _apart(got, ws, side):
            return got
    return None


def _column_edge(text, spans, ws):
    """The right edge of the clue's own lines in window `ws`: the furthest right of its boxes that hold two of the
    clue's words side by side outside the cut `spans` (None when none do)."""
    toks = [(m.group(0), m.span()) for m in re.finditer(r"\S+", text)]
    free = lambda sp: not any(s <= sp[0] and sp[1] <= e for s, e in spans)
    edge = None
    for (a, sa), (b, sb) in zip(toks, toks[1:]):
        pair = alnum(a) + alnum(b)
        if len(alnum(a)) > 1 and len(alnum(b)) > 1 and free(sa) and free(sb) and any(c.islower() for c in a + b):
            for w in ws:
                if pair in alnum(w[4]) and (edge is None or w[2] > edge):
                    edge = w[2]
    return edge


def _grid_print(token, ws, proven, edge):
    """Whether window `ws` holds capital `token` (letters only, in capitals) as print of the solution grid the
    proven letters `proven` (boxes) stand in: in a box of capitals only, right of the clue's own lines (`edge`),
    on a row of the proven letters or stacked over them in x. A single letter is a box of its own, stacked
    in x with the proven run; a longer fragment is any part of such a box."""
    px0, px1 = min(w[0] for w in proven), max(w[2] for w in proven)
    want = token.lower()
    for w in ws:
        a = alnum(w[4])
        if not a or not heading_words._caps(w[4]) or w[0] <= edge:
            continue
        stacked = w[0] < px1 and w[2] > px0
        if len(want) == 1:
            ok = a == want and stacked
        else:
            ok = want in a and (stacked or any(heading_words._on_row(w, p) for p in proven))
        if ok:
            return True
    return False


def letter_cuts(text, windows):
    """[(start, end)] of each run of single letters in `text` that one line-reading window's boxes hold as a
    solution grid's letters would stand (see the module doc), and of each capital-only fragment the clue has
    beside them that the same window's boxes hold as the grid's print (_grid_print: "NENPC", "SCAD GLAMOUR",
    a lone "S" over the run; "A" and "I" are words and stay). A dash left between two cuts goes with them."""
    proofs = {}
    for toks, spans, side in letter_runs(text):
        for k, ws in enumerate(windows):
            if _reads_lines(text, spans, ws):
                got = _lone(toks, ws, side)
                if got:
                    held = proofs.setdefault(k, ([], []))
                    held[0].extend(spans)
                    held[1].extend(got)
                    break
    if not proofs:
        return []
    cuts = sorted({sp for held in proofs.values() for sp in held[0]})
    toks = [(m.group(0), m.span()) for m in re.finditer(r"\S+", text)]
    inside = lambda sp: any(s <= sp[0] and sp[1] <= e for s, e in cuts)
    # The page is one in every window's coordinates: a fragment's own box may be in another reading than the letters'.
    page = [w for ws in windows for w in ws]
    for k, (spans, proven) in proofs.items():
        edge = _column_edge(text, cuts, windows[k])
        if edge is None:
            continue
        for tok, sp in toks:
            core = re.sub(r"[^A-Za-z]", "", tok)
            if (core and core.isupper() and not re.search(r"\d", tok) and core not in ("A", "I") and not inside(sp)
                    and _grid_print(core, page, proven, edge)):
                cuts.append(sp)
        cuts.sort()
    # A dash (no letter or digit) between two cuts, or after the last, was the grid's too.
    for i, (tok, sp) in enumerate(toks):
        if not re.search(r"[A-Za-z0-9]", tok) and not inside(sp):
            before = i > 0 and inside(toks[i - 1][1])
            after = i + 1 >= len(toks) or inside(toks[i + 1][1])
            if before and after:
                cuts.append(sp)
    return sorted(set(cuts))


def _joined(before, after):
    """`before` and `after` (the clue's text either side of a cut) as one text, a word the cut broke made whole:
    "set-" and "tles" are "settles" (ocr_clues.line_end_hyphen, the scan's own rule for a hyphen at a line's
    end); with no hyphen, two pieces that are no words and make one ("ani", "mal")."""
    before, after = before.rstrip(), after.lstrip()
    if not before or not after:
        return before + after
    import ocr_clues
    tail, head = re.search(r"([A-Za-z]+)(-?)$", before), re.match(r"[a-z]+", after)
    if tail and head:
        if tail.group(2):
            m = re.search(r"([A-Za-z]+)- ([a-z]+)$", before + " " + head.group(0))
            if m:
                return before[:m.start()] + ocr_clues.line_end_hyphen(m) + after[head.end():]
        elif not ocr_clues.is_word(tail.group(1)) and not ocr_clues.is_word(head.group(0)) \
                and ocr_clues.is_word(tail.group(1) + head.group(0)):
            return before + after
    return before + " " + after


def cut(text, windows, date):
    """`text` without the page furniture the cached `windows` prove it holds (a word the cut broke made whole),
    else None. None too when nothing would be left of it."""
    if not text or not windows:
        return None
    cuts = date_cuts(text, date, windows) + head_cuts(text, windows) + letter_cuts(text, windows)
    if not cuts:
        return None
    pieces, at = [], 0
    for s, e in sorted(cuts):
        if s < at:
            continue
        pieces.append(text[at:s])
        at = e
    pieces.append(text[at:])
    left = ""
    for piece in pieces:
        left = _joined(left, piece)
    left = re.sub(r"\s+", " ", left).strip()
    return left if re.search(r"[A-Za-z]{2}", left) else None


def stripped(text):
    """`text` without each run this module recognises by its shape alone (a date, a running head with its number,
    two or more capital letters in a row): what validate_committed measures a furniture cut's correction
    against, so the cut is no reworded clue. The page is what proves a cut; this only sizes an edit."""
    text = text or ""
    spans = [m.span() for m in HEAD.finditer(text)] + [m.span() for m in DATE.finditer(text)]
    spans += [(sp[0][0], sp[-1][1]) for _, sp, _ in letter_runs(text)]
    out, at = [], 0
    for s, e in sorted(spans):
        if s >= at:
            out.append(text[at:s])
            at = e
    out.append(text[at:])
    return re.sub(r"\s+", " ", " ".join(out)).strip()


def mended(puzzle, windows, refused=None):
    """`puzzle` with each clue stripped of the page furniture the cached `windows` prove it holds, its hint
    offsets moved with the cut; `puzzle` itself when none. A cut label_words.swapped refuses (it would change
    what the annotation quotes, or the schema faults the puzzle) leaves its clue as filed and its index in `refused`."""
    entries = puzzle.get("entries") or []
    date = puzzle.get("date")
    out = None
    for i, e in enumerate(entries):
        clue = e.get("clue")
        if not isinstance(clue, dict):
            continue
        words = cut(clue.get("text"), windows, date)
        if words is None or words == clue.get("text"):
            continue
        got = label_words.swapped(puzzle, out or entries, i, words)
        if got is None:
            if refused is not None:
                refused.append(i)
            continue
        out = got
    return puzzle if out is None else {**puzzle, "entries": out}
