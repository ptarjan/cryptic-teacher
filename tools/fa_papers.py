"""The papers whose scans are read: each Paper's items, title and solution-heading patterns, the number a date
implies, and the series its puzzles file as (paper_of_series).

Split off tools/file_archive_org_puzzles.py unchanged, which imports every name back. It imports no OCR and nothing
of the filer, so a check of a date or a series (puzzle_integrity) can ask it without loading the reader.

scan_keys() (file_archive_org_puzzles) reads the Papers from this file: a new one goes here, and an edit to a
pattern here moves its paper's scan key as it did there.
"""
import datetime
import re
import threading
from difflib import SequenceMatcher

import clue_text
import nation_anchors
from clue_text import NUMBERED_HEADING, heading_of, number_digits

SERIES = "times"
#: archive.org's Times items.
ITEM = re.compile(r"NewsUK(19\d\d)UKEnglish$")
#: The Gale page images tools/gale_inbox.py lays out as Times editions of the
#: same shape (GaleTimes<year>UKEnglish/<date>), read as a paper of their own
#: (GALE).
GALE_ITEM = re.compile(r"GaleTimes((?:19|20)\d\d)UKEnglish$")
#: The Times's numbers ran 4 digits ("8,565") until No 10,000 in May 1962.
NUMBER = r"(\d{1,2}[,.\s]?\d{3})"
#: The daily cryptic's title: not the Concise, the Jumbo, Times Two, the
#: Listener or a solution heading (none of those words before "Crossword").
#: The OCR garbles the words before "Crossword" ("Tfee Th:es", "THETIMES",
#: "I he l imes"), puts a mark before or after it ("Crossword . No."), runs
#: "No" on ("PuzzleNo") and "Times" into it ("TimesCrossword"), garbles
#: "Puzzle" before a "No" ("Pnzzle No", "Pu/zle No"), splits "Crossword" ("Or ossword"), drops "No",
#: triples its s (1983-01-12's "The Times Crosssword Puzzle No 16,025", so printed: Gale's text reads it so too),
#: splits the number ("1 8,862", "17,1 11"),
#: reads its comma as any mark ("21*065") and its 1 as i ("i.5,543"); the
#: number is four digits before No 10,000 (1962: "No. 8,565");
#: read_puzzle checks the number against the date.
TITLE = re.compile(r"^\W*(?:(?!(?:sunday|conc\w*|jumbo|two|quick|\w*stener|solutions?|to|of)\b)\S{1,8}\s+){0,4}?"
                   r"(?:(?:the)?\s?t[il1]mes)?\W{0,3}[co0]r\s?os{2,3}word\W{0,3}"
                   r"(?:puzzle\W{0,3}|[^\s\d]{4,7}?\s*(?=n[o0]\b))?(?:n[o0]\W{0,3})?\s*"
                   r"([\dTIil][.,]?\s?\d[^\w\s]{0,2}\s?\d\s?\d(?:\s?\d)?)(?!\d)", re.IGNORECASE)
#: The previous puzzle's solution, printed under the clues ("to" read "tn").
SOLUTION = re.compile(r"^\W*solution\s+(?:t[o0n]|o[fl])\s+puzzle\s+n[o0]\.?\s*" + NUMBER, re.I)
#: How many puzzles before a page's title the solutions under it are: the day
#: before's, and on a Saturday also the prize from the Saturday before.
SOLUTION_LAGS = (1, 6)
#: How many puzzles before a Saturday's title the Saturday before's prize is
#: in a week a holiday took one or two issues from (Christmas: 16,618 under
#: 16,622).
HOLIDAY_LAGS = (4, 5)
#: A solution heading as the OCR garbles it ("Solution of Push No. 15,645",
#: "Solution to Tuzzle No I5.13S", 1986's "Solution to No 16,983"): a word, a
#: connective, a word ("Puzzle"; none when the first is "Solution"), maybe "No",
#: the connective run into the word where the OCR lost the space between
#: ("Solution ofPtazfe No 15,761", "Solution oTPnzzle No 16.147": a lowercase
#: letter, then a capital),
#: then the number, maybe read in pieces ("15 ,751", "19,7 1 1", "1 9.037",
#: ". 15, 244", the 1960s' "No. 1 10,530": a speck before the whole number, its piece six marks), and
#: the dot leader the 1940s-60s heading runs on into read glued to it ("SOLUTION OF PUZZLE No. 10,052....",
#: 1962-07-28: ten marks, past the seven a number takes; "PUZZLE.No.-10,308..-");
#: solution_number() decides.
LOOSE_NUMBER = r"(?:[nm][^\s\d]{0,2}\s*)?(\S{1,7}(?:\s\S{1,6}){0,2})[-.,:;]{0,8}$"
#: A heading's number read whole and clean after a speck of one or two marks ("1 10,530", ".1 10,846"):
#: solution_at takes it where it is one expected, the speck's digit read on making it none.
SPECKED_NUMBER = re.compile(r"^\S{1,2}\s+(\d{1,2}[,.]\d{3})\W{0,8}$")
#: How many puzzles before a Monday's title the Saturday prize it prints the solution of is
#: (2006-10-23's 23,427: "Solution to Prize Crossword 23,420"): the Gale Times of 2000-2012
#: printed a Saturday's prize solution on the Monday week after, nine days on, headed "Solution
#: to Prize Crossword N" (2006) or "Prize solution N" (2009).
PRIZE_LAG = 7
#: That heading: maybe "Solution to", then "Prize" and "Crossword" or "Solution", then the
#: number (LOOSE_NUMBER); prize_words() judges the words.
PRIZE_SOLUTION = re.compile(r"^\W*(?:(\S{4,11})\s+(\S{1,3})\s+)?(\S{4,7})\s+(\S{5,10})\W*\s+" + r"(?:[nm][^\s\d]{0,2}\s*)?"
                            r"(\S{1,7}(?:\s\S{1,5}){0,2})$", re.IGNORECASE)
#: The 2006-07 Gale Times Monday's heading of the Saturday prize's solution: "Competition Solution 23,450"
#: (2006-11-27; no "Prize" word, so no PRIZE_SOLUTION): its words like "competition" and "solution".
COMPETITION_SOLUTION = re.compile(r"^\W*(\S{9,13})\s+(\S{6,10})\W*\s+(\S{1,7}(?:\s\S{1,5}){0,2})$", re.IGNORECASE)
#: How many titles before its host's a championship puzzle (WEEK_ON_SOLUTIONS) is: six a week on, seven
#: eight days on (2011-14), nine eleven days on (1988-91's qualifiers).
CHAMPIONSHIP_LAGS = (6, 7, 9)
#: A championship puzzle's solution heading: "Solution to Eliminator Puzzle No 17,907", "Solution to the
#: Qualifying Puzzle No 21,156", "Solution to Championship Qualifying Puzzle No 17,565", "Solution to Second
#: Qualifying puzzle 25,786", "Solution to qualifier No 25,762", 1988-01-25's "Solution to The Times Collins" over
#: "Dictionaries Crossword Champ-" over "ionship Qualifying Puzzle No 17,565" (when read joined: its lines set too tight for
#: host_heading_lines and column_headings to join, 1988-01-25 and 1991-01-28 read none yet),
#: 2012's "1st Qualifier 25,116" (no "Solution"): maybe "Solution to", up to eight words (the sponsor's name, an
#: ordinal), the word (championship_number judges them), maybe "Puzzle", maybe "No", the number.
CHAMPIONSHIP_SOLUTION = re.compile(r"^\W*(?:(\S{4,11})\s+(\S{1,3})\s+)?((?:\S+\s+){0,8}?)"
                                   r"(\S{8,11})\s+(?:p\S{3,5}\s+)?(?:\S?n[o0]\W{0,2}\s*)?(\d\S{1,6}(?:\s\S{1,4})?)$",
                                   re.IGNORECASE)
#: The ordinal a CHAMPIONSHIP_SOLUTION with no "Solution" word must open on.
CHAMPIONSHIP_ORDINAL = re.compile(r"^(?:1st|2nd|3rd|4th|first|second|third|fourth|final)$", re.IGNORECASE)


def championship_number(text, expected):
    """The number of `expected` (solution_number) heading `text` reads as a CHAMPIONSHIP_SOLUTION, or None:
    its word like "eliminator", "qualifier" or "qualifying", opened by a word like "solution" or by an ordinal
    alone (CHAMPIONSHIP_ORDINAL), no word between naming a day ("The solution to yesterday's eliminator puzzle
    17,595 will appear", the next day's deferral, is none) or holding a digit (bar an ordinal), a number of four
    digits or more. A word run into the next ("toQualifyingPuzzle23,357") is parted and a speck dropped
    (unspecked) first."""
    text = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)", " ", unspecked(text))
    m = CHAMPIONSHIP_SOLUTION.match(text)
    if not m or re.search(r"\d", m[4]) or not any(like(re.sub(r"[^a-z]", "", m[4].lower()), w)
                                                  for w in ("eliminator", "qualifier", "qualifying")):
        return None
    lead, between = m[1], m[3].split()
    if lead and (not like(lead, "solution") or re.search(r"\d", lead)) \
            or not lead and not (len(between) == 1 and CHAMPIONSHIP_ORDINAL.match(between[0])):
        return None
    if any(re.search(r"day", w, re.IGNORECASE) or re.search(r"\d", w) and not CHAMPIONSHIP_ORDINAL.match(w)
           for w in between) or len(re.findall(r"\d", m[5])) < 4:
        return None
    return solution_number(m[5], expected)


def prize_words(m):
    """Whether PRIZE_SOLUTION match `m`'s words read as "Solution to Prize Crossword" or "Prize
    solution"."""
    lead, _, prize, word = m.groups()[:4]
    if not like(prize, "prize"):
        return False
    if lead:
        return like(lead, "solution") and (like(word, "crossword") or like(word, "puzzle"))
    return like(word, "solution")


YESTERDAY_SOLUTION = re.compile(r"^\W*yesterday\W?s\s+s[o0]l\w{3,5}\s+" + LOOSE_NUMBER, re.IGNORECASE)
LOOSE_SOLUTION = re.compile(r"^\W*(\S{4,11})\s+(\S{1,3})(?:\s+|(?-i:(?<=[a-z])(?=[A-Z])))(?:(\S{3,9})\s+)?" + LOOSE_NUMBER,
                            re.IGNORECASE)
#: The 1980s-90s heading: "The Solution" over "No 16,219".
SOLUTION_OVER = re.compile(r"^\W*(?:the\s+)?(\S{6,10})\W*$", re.IGNORECASE)
NUMBER_UNDER = re.compile(r"^\W*" + LOOSE_NUMBER, re.IGNORECASE)
#: What each digit reads as: letters and marks first; a digit misread as
#: another (8 as 3) costs half a wrong one.
DIGIT_READS = {"0": ("ODQUoucC()", "689"), "1": ("IilLTtJj|!/]", "7"), "2": ("Zz", "7"), "3": ("B", "85"),
               "4": ("Aa", "1"), "5": ("Ss$", "63"), "6": ("Gb", "580"), "7": ("?", "12"),
               "8": ("BS&", "3605"), "9": ("gq", "0")}
#: What each side of a 0 the OCR reads as two marks ("211443" for 20,443,
#: "2IL287" for 20,287) reads as: a 0 read so costs a digit-for-digit misread.
ZERO_HALVES = "1IilL|!()[]"
#: The most a misread number may cost (solution_number: a wrong digit 2, a
#: digit-for-digit misread 1, one dropped or extra 2).
REPAIR_COST = 2


def read_cost(read, want):
    """What it costs to read the digits `want` as `read` (separators gone)."""
    def at(r, w):
        letters, digits_ = DIGIT_READS[w]
        return 0 if r == w or r in letters else 1 if r in digits_ else 2
    if len(read) == len(want):
        return sum(at(r, w) for r, w in zip(read, want))
    if len(read) == len(want) - 1:
        return 2 + min(read_cost(read, want[:k] + want[k + 1:]) for k in range(len(want)))
    if len(read) == len(want) + 1:
        split = [1 + read_cost(read[:k] + w + read[k + 2:], want) for k, w in enumerate(want)
                 if w == "0" and read[k] in ZERO_HALVES and read[k + 1] in ZERO_HALVES]
        return min([2 + min(read_cost(read[:k] + read[k + 1:], want) for k in range(len(read)))] + split)
    return REPAIR_COST + 1


def solution_number(text, expected):
    """The number of `expected` a heading's misread number `text` is, or
    None: the one it costs least to read as (read_cost, at most
    REPAIR_COST), and no other as cheap. A clean read near one expected
    but not it ("15,683" under the title 15,683) is the title or the
    heading misread, and which is unknowable: None."""
    read = clue_text.number_figures(text)
    if read.isdigit() and int(read) in expected:
        return int(read)
    if read.isdigit() and any(abs(int(read) - e) < 10 for e in expected):
        return None
    costs = sorted((read_cost(read, str(e)), e) for e in expected if e > 0)
    if costs and costs[0][0] <= REPAIR_COST and (len(costs) == 1 or costs[1][0] > costs[0][0]):
        return costs[0][1]
    return None


def like(word, model):
    return SequenceMatcher(None, word.lower(), model).ratio() >= 0.6


def solution_headings(lines, titles):
    """[(number, box)] of the solution headings on a leaf whose titles are
    `titles`: each line, or its tail past a clue column the OCR ran it on
    from, reading as LOOSE_SOLUTION with "solution" or "puzzle" like
    itself, whose number is one SOLUTION_LAGS before a title
    (solution_number), or read clean as one HOLIDAY_LAGS before (a week
    short of an issue: linked_solutions keeps it only where the filed
    dates say a prize was), or one CHAMPIONSHIP_LAGS before (a championship
    puzzle's, its heading's word read, or the plain "Solution to 25,451" of
    2013-04-25 read clean: linked_solutions keeps it only where hosted
    names it, WEEK_ON_SOLUTIONS or a prize Monday's). With no title read, SOLUTION's exact headings."""
    if not titles:
        return headings(lines, SOLUTION)
    expected = {t - lag for t in titles for lag in SOLUTION_LAGS}
    champion = {t - lag for t in titles for lag in CHAMPIONSHIP_LAGS}
    clean = ({t - lag for t in titles for lag in HOLIDAY_LAGS} | champion) - expected
    prize = {t - PRIZE_LAG for t in titles}
    found = []
    for ws in lines:
        k = 0
        while k < len(ws):
            end = solution_at(ws, k, expected, clean, prize, champion)
            if end is None:
                k += 1
                continue
            n, j = end
            part = ws[k:j + 1]
            found.append((n, (min(v[0] for v in part), min(v[1] for v in part),
                              max(v[2] for v in part), max(v[3] for v in part))))
            k = j + 1
    return found + solutions_over(lines, expected)


def solution_at(ws, k, expected, clean=(), prize=(), champion=()):
    """(number, last word's index) of the shortest LOOSE_SOLUTION heading
    opening at word `k` of a line whose number is one of `expected`
    (solution_number), or read digit for digit as one of `clean`, or a
    PRIZE_SOLUTION heading numbered one of `prize`, or a championship puzzle's
    (championship_number) numbered one of `expected` or `champion`, or None. A line may hold two ("Solution to Puzzle
    No 19,243 Solution to Punk No 19.248"): solution_headings reads on past
    the first."""
    text = ""
    for j in range(k, len(ws)):
        text = (text + " " + ws[j][4]).strip()
        if re.search(r"(?i)l[il1]m[il1]n|ual[il1]f", text):  # (a cheap test first: most lines name none)
            n = championship_number(text, set(expected) | set(champion))
            if n is not None:
                return n, j
        if prize:
            p = PRIZE_SOLUTION.match(text)
            if p and prize_words(p) and not re.search(r"\d", "".join(g or "" for g in p.groups()[:4])):
                n = solution_number(p[5], prize)
                if n is not None:
                    return n, j
            c = COMPETITION_SOLUTION.match(text)
            if c and like(c[1], "competition") and like(c[2], "solution") and not re.search(r"\d", c[1] + c[2]) \
                    and re.fullmatch(r"\d{1,2}[,.]\d{3}\W?", c[3]) and number_of(c[3].rstrip(".,:;")) in prize:
                return number_of(c[3].rstrip(".,:;")), j  # read clean, no repair: one reader's "23, 530"
                # beside the others' "23,539" (2007-03-12) is no number of its own
        y = YESTERDAY_SOLUTION.match(text)
        if y:  # the 2009-10 Gale Times: "Yesterday's solution 24,378" over its grid
            n = solution_number(y[1], expected)
            if n is not None:
                return n, j
            continue
        m = LOOSE_SOLUTION.match(text) or LOOSE_SOLUTION.match(unspecked(text))
        if not m or not (like(m[1], "solution") or m[3] and like(m[3], "puzzle")) \
                or re.search(r"\d", m[1] + (m[3] or "")) or len(re.findall(r"\d", m[4])) < 2:
            continue  # (a number of fewer than two digits is a word: "SoL.uTioN OF Puzzt" read
            # its "Puzzt" as 10221, u 0, z 2, t 1, and linked 1964-02-12's grid of 10,530 to it)
        n = solution_number(m[4], expected)
        s = n is None and SPECKED_NUMBER.match(m[4])
        if s and number_of(s[1]) in expected:
            n = number_of(s[1])
        read = re.sub(r"[\s,.]", "", m[4])
        if n is None and read.isdigit() and int(read) in clean:
            n = int(read)
        if n is not None:
            return n, j
    return None


#: Marks the OCR glues between a heading's words ("Solution to.Puzzle",
#: "Solution-to", "Puzzle:No"), or between its last word and the number ("Solution to Crossword.21,677",
#: "Crossword. 21,677": 2001-03-17).
GLUED_MARKS = re.compile(r"(?<=[A-Za-z])[.:\-'’`]+(?=[A-Za-z]|\s?\d)")
#: A speck read as a word of its own between a heading's words: marks
#: ("No : 14,276"), or one character before a word ("Solution 1 to Puzzle",
#: RapidOCR's "Solution" + "n of Puzzle" where its second box starts inside
#: the first).
SPECK = re.compile(r"(?<=\s)(?:[^\w\s]+\s+|\w\s+(?=[A-Za-z]))")


def unspecked(text):
    """A heading line's `text` with GLUED_MARKS parted and SPECK words
    dropped: what solution_at reads where the line as read is no
    LOOSE_SOLUTION."""
    return SPECK.sub("", GLUED_MARKS.sub(" ", text))


def solutions_over(lines, expected):
    """[(number, box)] of each "The Solution" line (SOLUTION_OVER) with a
    "No 16,219" line (NUMBER_UNDER, solution_number) next under it, the two
    overlapping across, or under a "Prize Puzzle" line (PRIZE_UNDER) next
    under it (the 1984 Monday's Saturday prize solution)."""
    found = []
    for ws in lines:
        m = SOLUTION_OVER.match(" ".join(w[4] for w in ws))
        if not m or not like(m[1], "solution"):
            continue
        under = lines_under(lines, ws)
        if under and PRIZE_UNDER.match(" ".join(w[4] for w in under[0])):
            under = lines_under(lines, under[0])
        for u in under[:1]:
            num = NUMBER_UNDER.match(" ".join(w[4] for w in u))
            n = num and solution_number(num[1], expected)
            if n:
                found.append((n, box_of(ws + u)))
                continue
            # The number's words alone: the Telegraph's "No.19,965" shares its row with "Yesterday's Quick Solution".
            for j in range(1, min(len(u), 3)):
                num = NUMBER_UNDER.match(" ".join(w[4] for w in u[:j]))
                n = num and solution_number(num[1], expected)
                if n:
                    found.append((n, box_of(ws + u[:j])))
                    break
    return found


def lines_under(lines, ws):
    """The `lines` starting within two of line `ws`'s heights under it and
    overlapping it across, top first."""
    top = box_of(ws)
    return sorted((u for u in lines if u is not ws and top[3] <= box_of(u)[1] <= top[3] + 2 * (top[3] - top[1])
                   and box_of(u)[0] < top[2] and box_of(u)[2] > top[0]), key=lambda u: box_of(u)[1])


#: The line between "The Solution" and its number on a prize puzzle's.
PRIZE_UNDER = re.compile(r"^\W*prize\s+p\S{4,6}\W*$", re.IGNORECASE)


def number_of(text):
    return int(re.sub(r"\D", "", text))


def headings(lines, pattern):
    """[(number, (x0, y0, x1, y1))] of each line opening with `pattern`; the
    box spans the words up to the number, not junk the OCR ran on into."""
    found = []
    for ws in lines:
        text = ""
        for k, w in enumerate(ws):
            text = (text + " " + w[4]).strip()
            m = pattern.match(text)
            if m and not re.search(r"\w", text[m.end():]):
                box = (min(v[0] for v in ws[:k + 1]), min(v[1] for v in ws[:k + 1]),
                       max(v[2] for v in ws[:k + 1]), max(v[3] for v in ws[:k + 1]))
                found.append((number_digits(m.group(1)), box))
                break
    return found


def printed_lines(words):
    """djvu-style lines of OCR words, (x0, y0, x1, y1, text) each: words
    each of whose middles lies within the other's height share a row (a
    column rule read as one tall word joins none), left to right, a row
    split where a gap wider than three heights parts two columns. A word
    no row's first word takes joins a row whose other words left of it are
    all under half its tallest word's height (a title the grid's clue numbers
    beside it opened; a tall heading of another column, right of the number,
    does not part them: Gale's "THE TIMES CROSSWORD" 22,779 beside "Around
    Britain") when it and that tallest word share a row so and it is no
    more than a tenth taller (a number's digits stand a little over a
    title's capitals): the title's number joins the title; a title beside a
    shorter body line, or a body line's run of words, does not."""
    def mid(w):
        return (w[1] + w[3]) / 2

    def height(w):
        return w[3] - w[1]

    def alike(a, b):
        return a[1] <= mid(b) <= a[3] and b[1] <= mid(a) <= b[3]

    def apart(row, w):
        return min(max(x[0] - w[2], w[0] - x[2], 0) for x in row)
    rows, tallest = [], []
    for w in sorted(words, key=mid):
        k = next((k for k, r in enumerate(rows) if alike(r[0], w)), None)
        taller = next((j for j, (r, t) in enumerate(zip(rows, tallest))
                       if 10 * height(w) <= 11 * height(t) and alike(t, w)
                       and all(2 * height(x) < height(t) for x in r if x is not t and x[0] < w[0])), None)
        # A number beside its title joins the title's row, not the row of a
        # speck of another column that shares its height further along.
        if k is None or taller is not None and taller != k and apart(rows[taller], w) < apart(rows[k], w):
            k = taller
        if k is None:
            rows.append([w])
            tallest.append(w)
        else:
            rows[k].append(w)
            tallest[k] = max(tallest[k], w, key=height)
    lines = []
    for row in rows:
        row.sort()
        line = [row[0]]
        for w in row[1:]:
            if w[0] - line[-1][2] > 3 * (w[3] - w[1]):
                lines.append(line)
                line = []
            line.append(w)
        lines.append(line)
    return lines


def row_lines(words):
    """printed_lines() with each row's lines joined: a heading read with a
    wide gap between its words ("Solution tn Puzzle" ... "No 17,245") is one
    line."""
    rows = []
    for ln in printed_lines(words):
        row = next((r for r in rows if r[0][1] <= (ln[0][1] + ln[0][3]) / 2 <= r[0][3]), None)
        if row is None:
            rows.append(list(ln))
        else:
            row.extend(ln)
            row.sort()
    return rows


#: A dated Times cryptic either side of the 1978-79 shutdown, and the run
#: of six a week (none on Sunday) from it.
ANCHORS = ((datetime.date(1974, 5, 1), 13676), (datetime.date(1990, 1, 2), 18180))
RESUMED = datetime.date(1979, 11, 13)
#: How far a number may stray from that run before the edition's date is
#: distrusted.
NUMBER_SLACK = 300


def expected_number(day):
    start, number = ANCHORS[day >= RESUMED]
    return number + round((day - start).days * 6 / 7)


#: Dated FT cryptics read off the scans and our own first ftcryptic file:
#: the number between two is interpolated, outside them run on six a week.
FT_ANCHORS = ((datetime.date(1975, 5, 1), 2766), (datetime.date(1995, 1, 3), 8650),
              (datetime.date(2009, 11, 12), 13232))


def anchored(pts, day):
    """The number a date implies from dated (day, number) anchors in order:
    interpolated between two, run on six a week outside them."""
    if day <= pts[0][0] or day >= pts[-1][0]:
        start, number = pts[0] if day <= pts[0][0] else pts[-1]
        return number + round((day - start).days * 6 / 7)
    (d0, n0), (d1, n1) = next((a, b) for a, b in zip(pts, pts[1:]) if day <= b[0])
    return n0 + round((n1 - n0) * (day - d0).days / (d1 - d0).days)


def ft_expected_number(day):
    return anchored(FT_ANCHORS, day)


#: Dated Guardian cryptics: our own 1970, 1982 and first 1999 files, and
#: 20,538 read off the 2 January 1996 scan.
GUARDIAN_ANCHORS = ((datetime.date(1970, 8, 25), 12575), (datetime.date(1982, 1, 27), 16176),
                    (datetime.date(1996, 1, 2), 20538), (datetime.date(1999, 6, 24), 21620))


def guardian_expected_number(day):
    return anchored(GUARDIAN_ANCHORS, day)


#: The FT's title: "CROSSWORD" (or "MONDAY PRIZE CROSSWORD") over
#: "No. 8,650 Set by DANTE" in the 1990s, "F.T. CROSSWORD" over "PUZZLE
#: No. 5,613" in the 1980s, "CROSSWORD PUZZLE No. 2,766" on one line in
#: the 1970s.
FT_TITLE = re.compile(r"^\W*(?:[a-z.]+\s+){0,2}(?:cross\s?word(?:\s+puzzle)?|cross\s+puzzle)\b\W*(.*)$", re.IGNORECASE)
#: Its number is four digits to 9,999 (Feb 1999), five from 10,000: "No.10,116 Set by ...".
FT_NUMBER = re.compile(r"^\W*(?:puzzle\s+)?no\W{0,2}\s*(\d{1,2}[,.?^]?\d{3})\b(.*)$", re.IGNORECASE)
#: How many leading words of a line ft_headings drops to find a numbered
#: title: the OCR runs the next column's last word into the title's line
#: ("~nTupblfih“parkCtT- CROSSWORD PUZZLE NO. 1,652").
FT_LEAD_JUNK = 2
#: The title word of an FT crossword, as a word of a line the page's columns were read onto; the "No.N" after it.
FT_TITLE_WORD = re.compile(r"^\W*cross\s?word\W*$", re.IGNORECASE)
FT_NUMBER_AFTER = re.compile(r"^(?:[^\d]{0,40}?\s)?(?:puzzle\s+)?no\W{0,2}\s*(\d{1,2}[,.?^]?\d{3})\b(.*)$", re.IGNORECASE)
FT_SETTER = re.compile(r"set\s+by\s+([A-Za-z][A-Za-z'-]+)", re.IGNORECASE)
#: The previous puzzle's solution grid: "Solution 8,650", or in the 1970s
#: "SOLUTION TO PUZZLE" over "No. 2,765".
FT_SOLUTION = re.compile(r"^\W*solution\s+(?:(?:to|of)\s+)?(?:puzzle\b)?\W*(.*)$", re.IGNORECASE)
#: The Saturday prize's heading a week on, 1970s to 1993: "SOLUTION AND WINNERS" over "OF PUZZLE No. 3,346" (or on one
#: line, the winners' notice run on after it: "... No. 3^46 Following are the winners of last Saturday's prize puzzle").
#: Its grid is not under it (the winners' names are) but in the next column, right of it, level with it (ft_winners_box).
FT_WINNERS = re.compile(r"^\W*s[o0]lut[il1][o0]n\s+(?:and|&)\s+w[il1]nners?\b\W*(.*)$", re.IGNORECASE)
#: The winners heading's number on its own line or the one under: "OF PUZZLE No. 3,346", "of Puzzle No 5,738".
FT_WINNERS_NUMBER = re.compile(r"^\W*(?:[o0]f\s+)?(?:puzzle\s+)?n[o0]\W{0,2}\s*(\d{1,2}[,.?^]?\s?\d{3})(?!\d)", re.IGNORECASE)
#: Where the winners heading's grid stands, in heights of the heading's first line (ft_winners_box): its left edge
#: FT_WINNERS_GAP right of the heading's word "WINNERS", its top within FT_WINNERS_RISE over the heading's top. 1977-78
#: (3296px leaves, a 20px line): the grid's left edge 24-40px right of "WINNERS", its top 19px over the heading's to 5px
#: under it, and the day before's solution grid ending 14-54px over that, under 3px apart nowhere (read_solution's ink
#: stays two patches; the larger is the whole grid). The box stands where a heading over that grid would.
FT_WINNERS_GAP = 2
FT_WINNERS_RISE = 3


def ft_winners_box(ws):
    """The box (FT_SOLUTION_SPAN wide) of a heading over the grid of an FT winners heading whose first line is words
    `ws`: in the next column, right of its "WINNERS" word (the line's last word where none reads so: the line may run
    on into that grid's own letters, level with it), its foot FT_WINNERS_RISE heights over the heading's top, so
    read_solution's window under it holds the grid from its top."""
    top = min(w[1] for w in ws)
    h = max(max(w[3] for w in ws) - top, 1)
    word = next((w for w in ws if re.match(r"\W*w[il1]nners?\W*$", w[4], re.IGNORECASE)), ws[-1])
    x0 = word[2] + FT_WINNERS_GAP * h
    foot = max(0, top - FT_WINNERS_RISE * h)
    return (x0, max(0, foot - h), x0 + FT_SOLUTION_SPAN, foot)


#: FT_NOISY_TITLE: the 1985-94 title as the readers print it with noise in it (1985-04-27 "F.T. CROSSWORD PUZZLE E No. 5.704",
#: "F.T.CROSSWORD PUZZLE No. 5,938" glued to its prefix, "F.T. :CROSSWORD: PUZZLE'No. 5 5,725", "PUZZLE No. 5,696" with
#: the title word lost, 1989-94 "No.8,379 Set by CINEPHILE" with it lost): groups (number, the rest of the line), the
#: line from its first word of the title. A stray single digit before the number is dropped.
_FT_NO = r"n[o0][\W:;]{0,3}\s*(?:\d\s)?-?(\d{1,2}[,.?^]?\d{3})(?!\d)(.*)$"
FT_NOISY_TITLES = (
    re.compile(r"^\W*(?:[a-z.:']{1,5}\s*){0,2}(?:cross\s?word|[a-z]*ssword)\W*(?:\w\W+)?"
               r"(?:[a-z]{3,8}\W{0,3}(?:[a-z]\W*)?)?" + _FT_NO, re.IGNORECASE),
    re.compile(r"^\W*(?:[a-z.:']{1,5}\s+){0,2}puzzle\s*" + _FT_NO, re.IGNORECASE),
    re.compile(r"^\W*n[o0f]{1,2}\W{0,3}\s*(?:\d\s)?(\d{1,2}[,.?^]?\d{3})\b\s*(s[eo]t\s+b[yv]\b.*)$", re.IGNORECASE),
)
#: The width of the grid and of the solution grid under an FT heading,
#: which is narrower than either: the box grid_box and read_solution crop
#: around is this wide, centred on the heading.
#: KEPT as pixels (11-25 audit): the FT archive.org leaves are 3296 wide (300 of 300 sampled, 13 not exactly: 3313 or
#: 6592), so a leaf-width share is the same value there; but gale_ft_headings uses both spans on the Gale FT, whose
#: leaves run 3296-5076 (293 of 300 sampled would change), where the grid is 0.098 of the leaf (median) and fits
#: its 360 px box at 340 (239 of 300 within 10%): a wider box admits neighbours' ink, no cache can judge it.
FT_GRID_SPAN = 960
FT_SOLUTION_SPAN = 360


def box_of(ws):
    return (min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws))


def centred(box, span):
    cx = (box[0] + box[2]) // 2
    return (cx - span // 2, box[1], cx + span // 2, box[3])


#: A line that opens on a title's number: "19,986", "No 3217", "No 6828, 3 September 2008", "#7010".
TITLE_NUMBER_LINE = re.compile(r"^\W*(?:puzzle\s+)?(?:n[o0]\W{0,3}\s*)?(?:#\s*)?[\dTIl]\d?[,.\-\s]?\d{3}(?!\d)",
                               re.IGNORECASE)
#: How many of a title's heights right of it its number may stand, on its row.
JOIN_REACH = 40

#: TITLE_NUMBER_LINE for a paper whose numbers run short (the Independent on Sunday's No 954): 1-4 digits, but
#: only after "No" or "#".
SHORT_NUMBER_LINE = re.compile(r"^\W*(?:puzzle\s+)?(?:n[o0]\W{0,3}\s*|#\s*)\d{1,4}(?!\d)", re.IGNORECASE)


def joined_titles(lines, fits, under=False, number_line=TITLE_NUMBER_LINE):
    """The lines of `lines` ([(x0, y0, x1, y1, text)] each) that are a title with no number (`fits`, which
    answers whether a text is a numbered title, says "Crossword No 1234" would be) joined to the line of its
    number (TITLE_NUMBER_LINE): on its row, at most JOIN_REACH heights right of it, or with `under` the line
    just under it, over it by its width. The page's printed_lines parts them where a gap is wider than three
    heights: Gale's 1990-91 Telegraph "CROSSWORD" over the left clue column and its "19,986" over the right
    (14 heights apart), the 1987-92 Sunday Times's "THE SUNDAY TIMES Crossword" over its "No 3217", the
    Independent's 2008-10 "The Wednesday Crossword by Dac" and its "No 6828, 3 September 2008" (30 apart)."""
    numbers = [ws for ws in lines if number_line.match(" ".join(w[4] for w in ws))]
    joined = []
    for ws in lines if numbers else ():
        text = " ".join(w[4] for w in ws)
        if fits(text) or not fits(text + " No 1234"):
            continue
        box = box_of(ws)
        h = max(box[3] - box[1], 1)
        for v in numbers:
            vb = box_of(v)
            beside = abs((vb[1] + vb[3]) / 2 - (box[1] + box[3]) / 2) <= h / 2 and 0 <= vb[0] - box[2] <= JOIN_REACH * h
            below = under and box[3] - h / 4 <= vb[1] <= box[3] + 3 * h and vb[0] < box[2] and vb[2] > box[0]
            if v is not ws and (beside or below) and fits(text + " " + " ".join(w[4] for w in v)):
                joined.append(list(ws) + list(v))
                break
    return joined


def ft_headings(lines, titles=()):
    """([(number, box, setter)], [(number, box)]): each FT crossword title,
    its number on its own line or the line just under it, and each
    "Solution N" heading; boxes widened to the grid's span."""
    def numbered(ws, rest):
        """(the "No. N" match, the line it is on): on this line, else
        on a line just under it."""
        num = FT_NUMBER.match(rest)
        if num or re.search(r"\d", rest):
            return num, ws
        box = box_of(ws)
        cx = (box[0] + box[2]) / 2
        h = max(box[3] - box[1], 1)
        for v in lines:
            vb = box_of(v)
            # FT_TITLE_TALL: a title in the 1990-91 page's large print has its number line a line's height and a half
            # under it (1990-07-30: "CROSSWORD" y 6028-6102, "No.7,302 Set by PROTEUS" from 6204).
            # FT_NUMBER_ROW: its number line may start inside the title's own height (1983-01-06: title y 3274-3315,
            # "PUZZLE No. 5,064" from 3302; 1994-05-23: 3743-3770, "No.8,460" from 3760), or stand right of the title
            # on its row (1982-01-12: "F.T. CROSSWORD" x 1794-2107, "PUZZLE No. 4,769" x 2125-2438, same top).
            under = box[1] + h / 2 <= vb[1] <= box[3] + max(80, 1.5 * h) and vb[0] - 150 <= cx <= vb[2] + 150
            beside = abs(vb[1] - box[1]) <= h / 2 and 0 <= vb[0] - box[2] <= 2 * (box[2] - box[0])
            if v is not ws and (under or beside):
                num = FT_NUMBER.match(" ".join(w[4] for w in v))
                if num:
                    return num, v
        return None, ws

    def winners_number(ws, rest):
        """FT_WINNERS_NUMBER's match of a winners heading (`rest` the line past "WINNERS"), on its line or the line
        just under it (its top within two heights of the heading's foot, across its span)."""
        num = FT_WINNERS_NUMBER.match(rest)
        if num:
            return num, ws
        box = box_of(ws)
        h = max(box[3] - box[1], 1)
        for v in lines:
            vb = box_of(v)
            if v is not ws and box[1] + h / 2 <= vb[1] <= box[3] + 2 * h and vb[0] < box[2] and vb[2] > box[0]:
                num = FT_WINNERS_NUMBER.match(" ".join(w[4] for w in v))
                if num:
                    return num, v
        return None, ws

    puzzles, solutions = [], []
    # The winners headings first: each one's lines are no title ("OF PUZZLE No. 3,585" reads as FT_NOISY_TITLES' would).
    taken = set()
    for ws in lines:
        win = FT_WINNERS.match(" ".join(w[4] for w in ws))
        if win:
            num, under = winners_number(ws, win.group(1))
            taken |= {id(ws), id(under)}
            if num:
                solutions.append((number_of(num.group(1)), ft_winners_box(ws)))
    for ws in lines:
        if id(ws) in taken:
            continue
        text = " ".join(w[4] for w in ws)
        m = FT_SOLUTION.match(text)
        if m:
            rest = m.group(1)
            num, under = numbered(ws, rest if re.match(r"\W*no\b", rest, re.IGNORECASE) else "no " + rest)
            if num and not num.group(2).strip(" .'"):
                solutions.append((number_of(num.group(1)), centred(box_of(ws + under), FT_SOLUTION_SPAN)))
            continue
        # The whole line, else (numbered only) the line less its first
        # FT_LEAD_JUNK words.
        for k in range(min(FT_LEAD_JUNK, len(ws) - 1) + 1):
            line = ws[k:] if k else ws
            # FT_UNDERSCORE: an underscore run onto the title word ("vo _CROSSWORD") is not a word character here.
            m = FT_TITLE.match(" ".join(w[4] for w in line).replace("_", " "))
            # Words after "CROSSWORD" and no number: prose ("No crossword
            # appears in today's edition"), not a title over its number. A lone mark or letter ("F.T. CROSSWORD R",
            # "CROSSWORD | j*"") is the print's rule or a speck, not prose: it takes a word of three letters.
            prose = m and re.search(r"[a-z]{3}", m.group(1), re.IGNORECASE) and not re.search(r"\d", m.group(1))
            num, under = numbered(line, m.group(1)) if m and not prose else (None, line)
            if num:
                ws = line
                break
        if not num:
            # FT_GLUED_COLUMNS: the 1994 text runs a column's words onto the title's line ("1A Liberal member could
            # MONDAY PRIZE CROSSWORD : e friend (9) cause concern (3) No.8,403 Set by ADAMANT") and the number's
            # line likewise: the title from its own words (up to two before it), its number the first "No.N" after
            # it on the line or on a line just under it, as a suffix of that line from the "No".
            for c, w in enumerate(ws):
                if not FT_TITLE_WORD.match(w[4]) or c == 0:
                    continue
                line = ws[max(0, c - 2):]
                m = FT_TITLE.match(" ".join(x[4] for x in line))
                num, under = (None, line)
                # "No crossword appears in today's" over a line "puzzle. No 5,355, will be pub-" (the solution's number)
                # is prose, no title: a "No" before the word and words after it and no digit, as in the loop above.
                prose = bool(re.match(r"\W*no\s", " ".join(x[4] for x in line), re.IGNORECASE)
                             and m and re.search(r"[a-z]{3}", m.group(1), re.IGNORECASE) and not re.search(r"\d", m.group(1)))
                if m and not prose:
                    num = FT_NUMBER_AFTER.match(m.group(1))
                    box = box_of(line)
                    h = max(box[3] - box[1], 1)
                    for v in () if num else lines:
                        for j in range(len(v)):
                            tail = v[j:]
                            vb = box_of(tail)
                            if v is not ws and box[1] + h / 2 <= vb[1] <= box[3] + max(80, 1.5 * h) \
                                    and vb[0] - 150 <= box[0] + 300 <= vb[2] + 150 and FT_NUMBER.match(" ".join(x[4] for x in tail)):
                                num, under = FT_NUMBER.match(" ".join(x[4] for x in tail)), tail
                                break
                        if num:
                            break
                if num:
                    ws = line
                    break
        if not num:
            # FT_NOISY_TITLE: the title word and "No.N" on one line with the print's noise between them or round them, or
            # the line "PUZZLE No. N" / "No.N Set by X" with the title word lost: the title from the first word of the line
            # a pattern of FT_NOISY_TITLES opens on (not one a "to"/"of" leads: a solution notice's "Puzzle No. 5,695").
            for c in range(len(ws)):
                if c and re.match(r"\W*(?:to|of)\W*$", ws[c - 1][4], re.IGNORECASE):
                    continue
                tail = ws[c:]
                num = next((m for m in (p.match(" ".join(x[4] for x in tail)) for p in FT_NOISY_TITLES) if m), None)
                # Only a number of 1985-94 (under 10,000; a Gale FT's "No.10,116 Set by X" is gale_ft_headings'), and one
                # whose number the title lines found already (its number line read again on its own) is not a second title.
                if num and (number_of(num.group(1)) >= 10000 or any(q[0] == number_of(num.group(1)) for q in puzzles)):
                    num = None
                if num:
                    ws, under = tail, tail
                    break
        if not num:
            continue
        box, whole = box_of(ws), box_of(ws + under)
        setter = FT_SETTER.search(num.group(2))
        puzzles.append((number_of(num.group(1)), centred((box[0], whole[1], box[2], whole[3]), FT_GRID_SPAN),
                        setter.group(1).title() if setter else None))
    return puzzles, solutions


#: The line under an FT cryptic's title word, from 1999 on: "No.10,116 Set by DANTE" (the title word's own line
#: lost to the page read at times: 2000-02, "CROSSWORD" white on black).
FT_SET_LINE = re.compile(r"^\W*no\W{0,2}\s*\d{1,2}[,.?^]?\d{3}\b.*\bs[eo]t\s+b[yv]\b", re.IGNORECASE)
#: The Weekend FT's title, on one line with no "No": "Crossword 12,675 SET BY CINCINNUS" (up to its number).
FT_WEEKEND = re.compile(r"^\W*(?:[a-z.]+\s+){0,2}cross\s?word\s+(?=\d{1,2}[,.?^]?\d{3}\b)", re.IGNORECASE)
#: The word after an FT title word ft_headings reads as part of it: "MONDAY PRIZE Crossword ACROSS".
FT_TITLE_ONLY = re.compile(r"^\W*(?:[a-z.]+\s+){0,2}cross\s?word(?:\s+across)?\W*$", re.IGNORECASE)


def ft_unglued(lines):
    """[line] of each line of `lines` whose words the reader ran together ("CROSSWORDNo.11,738SetbyCINCINNUS",
    "Solution11,726"), as one word of the whole line's box with its spaces put back, where that reads as an FT title,
    solution heading or "No.10,116 Set by DANTE" line (FT_TITLE, FT_SOLUTION, FT_SET_LINE, FT_WEEKEND) and the
    line as read did not. Only the Chinese reader (ch) glues: with it and the times reader's read a title needs two of
    the three readers, and en5 alone read it whole."""
    found = []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        spaced = re.sub(r"(?i)(cross\s?word)(?=no\W|\d)", r"\1 ", text)
        spaced = re.sub(r"(?i)^(\W*solution)(?=\d)", r"\1 ", spaced)
        spaced = re.sub(r"(?i)(\d{3})(?=[a-z])", r"\1 ", spaced)
        spaced = re.sub(r"(?i)\b(s[eo]t)(b[yv])", r"\1 \2 ", spaced)
        spaced = re.sub(r"\s+", " ", spaced).strip()
        if spaced != text and (FT_TITLE.match(spaced) and re.search(r"\d{3}", spaced) or FT_SOLUTION.match(spaced)
                               or FT_SET_LINE.match(spaced) or FT_WEEKEND.match(spaced)):
            found.append([(*box_of(ws), spaced)])
    return found


def gale_ft_headings(lines, titles=()):
    """ft_headings() of a Gale FT page, with each "No.10,116 Set by DANTE" line (FT_SET_LINE) read as the
    title it is, where ft_headings finds none for its number: its title word ("Crossword", FT_TITLE_ONLY) over
    it (its top within a height of the word's foot, as the lines of 2008 stand) or left of it on its row
    (2004-05), the puzzle's box that word's span down its two lines; the line's own box where the word was
    not read. Dated 1999-2010, the numbers five digits (FT_NUMBER) and the lines a column wide of the word.
    A Saturday's "Crossword 12,675 SET BY CINCINNUS" on one line (FT_WEEKEND) is read as the same.
    A line the readers that run words together print glued ("CROSSWORDNo.11,738SetbyCINCINNUS") is read as its
    spaced form (ft_unglued), and with a title read the generic solution_headings add each number FT_SOLUTION
    did not return ("Solution11,726"), their boxes widened to the grid's."""
    glued = ft_unglued(lines)
    lines = lines + glued
    puzzles, solutions = ft_headings(lines, titles)
    if glued:  # (a line read both ways stands once)
        puzzles = [p for k, p in enumerate(puzzles) if p[0] not in {q[0] for q in puzzles[:k]}]
        solutions = [s for k, s in enumerate(solutions) if s[0] not in {q[0] for q in solutions[:k]}]
    if titles:
        have = {n for n, _ in solutions}
        solutions += [(n, centred(b, FT_SOLUTION_SPAN)) for n, b in solution_headings(lines, titles) if n not in have]
    seen = {p[0] for p in puzzles}
    extra = []
    for v in lines:
        text = " ".join(w[4] for w in v)
        vb = box_of(v)
        weekend = FT_WEEKEND.match(text)
        if weekend:
            text = "No. " + text[weekend.end():]
        if not FT_SET_LINE.match(text):
            continue
        h = max(vb[3] - vb[1], 1)
        near = [box_of(ws) for ws in lines if FT_TITLE_ONLY.match(" ".join(w[4] for w in ws))
                and (box_of(ws)[3] - h <= vb[1] <= box_of(ws)[3] + h and box_of(ws)[0] < vb[2] and box_of(ws)[2] > vb[0]
                     or abs((box_of(ws)[1] + box_of(ws)[3]) / 2 - (vb[1] + vb[3]) / 2) <= h / 2
                     and 0 <= vb[0] - box_of(ws)[2] <= JOIN_REACH * h)]
        word = min(near, key=lambda b: abs(b[1] - vb[1])) if near else vb
        extra.append([(word[0], min(word[1], vb[1]), word[2], max(word[3], vb[3]), "Crossword " + text)])
    more = [p for p in ft_headings(extra, titles)[0] if p[0] not in seen]
    return puzzles + more, solutions


#: The Guardian's title, "Guardian Crossword No 20,538" over "Set by
#: Rufus" ("CROSSWORD 17,101" in the 1980s), and the previous puzzle's solution grid, over its label
#: "CROSSWORD SOLUTION 20,537". archive.org reads a comma as "^" at times.
G_NUMBER = r"(\d{2}[,.\s^']?\d{3})"
GUARDIAN_TITLE = re.compile(r"^\W*(?:the\s+)?(?:guardian\s+)?(?:prize\s+)?crossword\s+(?:puzzle\s+)?(?:no\W{0,2}\s*)?"
                            + G_NUMBER + r"\b(.*)$", re.IGNORECASE)
GUARDIAN_SOLUTION = re.compile(r"^\W*(?:guardian\s+)?(?:prize\s+)?crossword\s+\w?o[l1]ut[il1]on\b\W*(.*)$",
                               re.IGNORECASE)
#: The Guardian's third clue column, right of the grid under the solution
#: grid: this wide, from its left edge.
GUARDIAN_THIRD = 360

#: A Guardian title as the OCR garbles it: the words, then what follows them ("No 21 y 167", "21 ,1 68", "20f515",
#: "No2Jj ,209", "TVio 21,133"). GUARDIAN_LOOSE_NUMBER takes its number's digits through the junk the OCR put between them.
GUARDIAN_LOOSE = re.compile(r"^\W*(?:the\s+)?(?:guardian\s+)?(?:prize\s+)?crossword\b(.*)$", re.IGNORECASE)
GUARDIAN_LOOSE_NUMBER = re.compile(r"^\W*(?:[A-Za-z]{1,4}\W{0,3})?(\d(?:\d|\W|(?<=[\d\W])[A-Za-z]{1,2}(?=\W*\d))*)")
#: How many words of a line a Guardian heading may follow: the line's text runs on from the column beside it
#: ("the ,d of the field or =3 .he GUARDIAN CROSSWORD 12,993": 1971-07-23).
GUARDIAN_LEAD = 40


def _guardian_read(lines):
    """([(number, box, setter)], [(number, box)], [(digits, box, setter)]): guardian_headings' two lists, and each
    title whose number the OCR left fewer than five digits of (the digits it kept), none read of it before."""
    puzzles, solutions, partial = [], [], []
    for ws in lines:
        for k in range(min(len(ws), GUARDIAN_LEAD + 1)):
            if k and ws[k - 1][4].strip(" .,:;").lower().endswith("quick"):
                continue
            sub = ws[k:]
            text = " ".join(w[4] for w in sub)
            m = GUARDIAN_SOLUTION.match(text)
            if m:
                num = re.fullmatch(G_NUMBER + r"\W*", m.group(1))
                solutions.append((number_of(num.group(1)) if num else None, box_of(sub)))
                break
            box = box_of(sub)
            m = GUARDIAN_TITLE.match(text)
            digits = None
            if m:
                number, rest = number_of(m.group(1)), m.group(2)
            else:
                loose = GUARDIAN_LOOSE.match(text)
                num = GUARDIAN_LOOSE_NUMBER.match(loose.group(1)) if loose else None
                if not num:
                    continue
                digits, rest = re.sub(r"\D", "", num.group(1)), loose.group(1)[num.end():]
                number = int(digits) if len(digits) == 5 and digits[0] in "12" else None
            setter = FT_SETTER.search(rest)
            if not setter:
                for v in lines:
                    b = box_of(v)
                    if v is not ws and box[3] - 5 <= b[1] <= box[3] + 80 and abs(b[0] - box[0]) <= 150:
                        setter = FT_SETTER.search(" ".join(w[4] for w in v)) or setter
            setter = setter.group(1).title() if setter else None
            if number is not None:
                puzzles.append((number, box, setter))
            elif digits and len(digits) >= 2:
                partial.append((digits, box, setter))
            break
    return puzzles, solutions, partial


def guardian_headings(lines, titles=()):
    """([(number, box, setter)], [(number, box)]): each Guardian crossword
    title with the setter on it or the line under it, and each solution
    label (the solution grid is above it). A label whose number is misread
    ("20^39") is the previous puzzle's, beside the page's one title."""
    puzzles, solutions, _ = _guardian_read(lines)
    solutions = [(n if n is not None else puzzles[0][0] - 1, box) for n, box in solutions
                 if n is not None or len(puzzles) == 1]
    return puzzles, solutions


#: Dated Telegraph cryptics: 18,340 read off the 4 January 1985 scan, and
#: our first telegraph file.
TELEGRAPH_ANCHORS = ((datetime.date(1985, 1, 4), 18340), (datetime.date(2009, 2, 7), 25846))


def telegraph_expected_number(day):
    return anchored(TELEGRAPH_ANCHORS, day)


#: The previous Telegraph puzzle's solution grid, under "SOLUTION No.
#: 18,339", which is narrower than the grid: the box read_solution crops
#: around is this wide, centred on the heading.
TELEGRAPH_SOLUTION = re.compile(r"^\W*s\w?[l1]ut[il1]on\s*n[o0]\W{0,3}\s*([\dTIl]\d?[,.\-\s]?\d{3})\W*$",
                                re.IGNORECASE)
#: KEPT as pixels (11-25 audit): archive.org Telegraph leaves are 3296 wide (11 of 300 not exactly), the Gale Telegraph's
#: and Sunday Telegraph's are not (276 and 281 of 300 sampled would change; grid median 344 of the 380 box, 0.103 of
#: the leaf, 155 of 300 within 10% of the box): same value on one population, a changed window on the others.
TELEGRAPH_SOLUTION_SPAN = 380


def telegraph_headings(lines, titles=()):
    """([(number, box, None)], [(number, box)]): each Telegraph cryptic's
    title, "No. 18,340 ACROSS" over the left clue column, and each
    "SOLUTION No. 18,339" heading, its box widened to the solution grid's."""
    puzzles, solutions = [], []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        m = TELEGRAPH_SOLUTION.match(text)
        if m:
            solutions.append((number_digits(m.group(1)), centred(box_of(ws), TELEGRAPH_SOLUTION_SPAN)))
            continue
        m = NUMBERED_HEADING.match(text)
        if m and heading_of(m.group(1)) == "ACROSS":
            num = re.search(r"[\dTIl]\d?[,.\-\s]?\d{3}", text)
            puzzles.append((number_digits(num.group(0)), box_of(ws), None))
    return puzzles, solutions


#: A Gale Telegraph page's title from ~1990: a banner "CROSSWORD / 21,502"
#: over both clue columns (before it, "No. 15,301 ACROSS": telegraph_headings).
#: The same on Saturday ("PRIZE CROSSWORD / 20,508", every year) and from ~Sep 2000 ("Crossword No 23,246").
TELEGRAPH_BANNER = re.compile(r"^\W*(?:prize\s*)?cr[o0]ssw[o0]rd\W{1,4}(?:n[o0]\W{0,3}\s*)?([\dTIl]\d?[,.\-\s]?\d{3})\W*$",
                              re.IGNORECASE)

#: A Gale Telegraph Monday's heading of the Saturday prize's solution, nine days on (1987-2000): "PRIZE SOLUTION of
#: DECEMBER 3-No.21,423" (the date the puzzle printed, then its number). No "Solution No." follows "Solution", so
#: neither TELEGRAPH_SOLUTION nor solution_headings (SOLUTION_LAGS 1 and 6 before a title) read it: ~700 Saturday
#: puzzles of 1987-2000 had no solution linked.
#: Set on two lines ("PRIZE SOLUTION of" over "DECEMBER 3-No.21,423"), or one: its first half, then the rest.
#: 1986-87 sets the "of" at the head of the second line ("PRIZE SOLUTION" over "of SEPTEMBER 6-No. 18,859"):
#: the first half may end on "Solution" and the rest open on "of".
TELEGRAPH_PRIZE = re.compile(r"s\w?[l1]ut[il1][o0]n(?:\s+[o0][fl])?\W*$", re.IGNORECASE)
TELEGRAPH_PRIZE_REST = re.compile(r"^\W*(?:[o0][fl]\W*\s+)?[a-z]{3,9}\W{0,3}(?:\s*[\dTIl]{1,2}\W{0,2}){1,2}\s*n[o0]\W{0,3}\s*"
                                  r"([\dTIl]\d?[,.\-\s]?\d{3})\W*$", re.IGNORECASE)
#: How far under a heading's first line (px) its second line's top may lie.
TELEGRAPH_PRIZE_DROP = 70
#: How many titles before a Monday's title its Saturday prize is (a week with a holiday, one less or more).
TELEGRAPH_PRIZE_LAGS = (6, 7, 8)


def telegraph_prize_headings(lines, titles):
    """[(number, box)] of each TELEGRAPH_PRIZE heading in `lines` whose number, read clean (digit for digit), is
    TELEGRAPH_PRIZE_LAGS before one of `titles`, its box widened to the solution grid's (TELEGRAPH_SOLUTION_SPAN)."""
    want = {t - lag for t in titles for lag in TELEGRAPH_PRIZE_LAGS}
    found = []
    for ws in lines:
        for k in range(len(ws)):
            if not re.search(r"(?i)s\w?[l1]ut", ws[k][4]):
                continue
            text = ""
            for j in range(k, min(len(ws), k + 4)):
                text = (text + " " + ws[j][4]).strip()
                if not TELEGRAPH_PRIZE.search(text):
                    continue
                head = ws[k:j + 1]
                bottom = max(w[3] for w in head)
                # (1986 sets the second line's "of" first in the row, its top a hair under the first line's foot:
                # printed_lines joined the two rows, the second left of the heading)
                under = [w for w in ws if w not in head and bottom - 10 <= w[1] <= bottom + TELEGRAPH_PRIZE_DROP]
                rests = [ws[j + 1:]] + ([under] if under else []) + \
                    [other for other in lines if other is not ws and other
                     and bottom - 10 <= min(w[1] for w in other) <= bottom + TELEGRAPH_PRIZE_DROP]
                for rest in rests:
                    for s in range(len(rest)):
                        tail = ""
                        for e in range(s, min(len(rest), s + 4)):
                            tail = (tail + " " + rest[e][4]).strip()
                            m = TELEGRAPH_PRIZE_REST.match(tail)
                            if not m:
                                continue
                            read = clue_text.number_figures(m.group(1))
                            if read.isdigit() and int(read) in want:
                                found.append((int(read), centred(box_of(head + rest[s:e + 1]), TELEGRAPH_SOLUTION_SPAN)))
                            break
                break
    return found


def gale_telegraph_headings(lines, titles=(), day=None):
    """telegraph_headings(), and each TELEGRAPH_BANNER title, its number's line joined to "CROSSWORD" where
    the 1990-91 page prints it a column away (joined_titles). With a title read, the generic solution_headings
    add each number TELEGRAPH_SOLUTION did not return ("Sohudon No.22,9e0" is its next-day heading, garbled),
    and telegraph_prize_headings a Monday's Saturday prize solution."""
    puzzles, solutions = telegraph_headings(lines)
    strict = list(solutions)
    if titles:
        have = {n for n, _ in solutions}
        # (a heading narrower than the grid under it, "SOLUTIONS" over "No.19,965", is widened to it)
        solutions += [(n, centred(b, TELEGRAPH_SOLUTION_SPAN) if b[2] - b[0] < TELEGRAPH_SOLUTION_SPAN else b)
                      for n, b in solution_headings(lines, titles) if n not in have]
        # A heading's number one digit off the title's one before it (1999-01-06's "22595" and "22996" for 22,695,
        # the two readers' misreads: solution_number leaves a clean read near an expected one) is that one's.
        want = {t - 1 for t in titles}
        solutions = [(next((e for e in want if len(str(e)) == len(str(n)) and n not in want
                            and sum(a != b2 for a, b2 in zip(str(n), str(e))) == 1
                            and sum(sum(a != b2 for a, b2 in zip(str(n), str(x))) == 1 for x in want) == 1), n), b)
                     for n, b in solutions]
        # (a Monday's prize heading, read clean, is added after the mend: its number is the Saturday's, six to eight
        # titles back, and was one digit off the title's one before it when the title ended in 7 to 9)
        have = {n for n, _ in solutions}
        solutions += [(n, b) for n, b in telegraph_prize_headings(lines, titles) if n not in have]
        solutions = list(dict.fromkeys(solutions))
    for ws in lines + joined_titles(lines, TELEGRAPH_BANNER.match):
        m = TELEGRAPH_BANNER.match(" ".join(w[4] for w in ws))
        if m:
            puzzles.append((number_digits(m.group(1)), box_of(ws), None))
    # No title read, one "SOLUTION No. N" heading and one ACROSS line (1986-90, the Saturdays': the title lost to the
    # page's art): the puzzle is N + 1, its box the ACROSS line's. The filing checks the number against the date.
    if not puzzles and len({n for n, _ in strict}) == 1:
        # (the ACROSS word may share its row with another column's words)
        across = [tuple(w[:4]) for ws in lines for w in ws if ACROSS_LINE.match(w[4])]
        # (a lone ACROSS under the QUICK CROSSWORD caption is the Quick's, not the cryptic's: 1985's pages print the
        # cryptic's heading in art the OCR lost, the title found by the clue block's top)
        quick = [box_of(ws) for ws in lines if QUICK_CAPTION.search(" ".join(w[4] for w in ws))]
        if len(across) == 1 and under_quick(across[0], quick):
            block = clue_block_heading(lines, quick)
            if block is not None:
                puzzles = [(strict[0][0] + 1, block, None)]
        elif len(across) == 1:
            puzzles = [(strict[0][0] + 1, across[0], None)]
        else:
            # (1988-89's Saturdays print both crosswords' ACROSS: the Quick's under its caption is left out, and the one
            # other is the cryptic's)
            free = [a for a in across if not under_quick(a, quick)]
            if len(free) == 1 and quick:
                puzzles = [(strict[0][0] + 1, free[0], None)]
    if not puzzles:
        puzzles = telegraph_winners_title(lines, day) or telegraph_prize_caption_title(lines, day)
    return puzzles, solutions


#: A Gale Telegraph Monday's winners line of the Saturday prize before last (1990-94), "WINNERS OF PRIZE Crossword No
#: 20,080" (words glued, the O of "OF" a zero), under which the Monday's own cryptic prints no number: its title is the
#: winners' number + 7 (the Saturday's six puzzles, then this one), its box the one ACROSS beside the line.
TELEGRAPH_WINNERS = re.compile(r"^\W*winners\s*[o0]\s*[fl]\s*prize\s*cr[o0]ssw[o0]rd\W{0,3}\s*(?:n[o0]\W{0,3}\s*)?"
                               r"([\dTIl]\d?[,.\-\s]?\d{3})(?!\d)", re.IGNORECASE)
TELEGRAPH_WINNERS_SLACK = 12
TELEGRAPH_WINNERS_LEAD = 7
#: Saturdays whose number the Monday after names (its winners line + 7, less one): telegraph_expected_number runs
#: 4-6 high through 1990-94, so the numberless Saturday caption takes its number from these (anchored).
TELEGRAPH_SATURDAY_ANCHORS = tuple((datetime.date.fromisoformat(d), n) for d, n in (
    ("1990-08-18", 20086), ("1990-08-25", 20092), ("1990-09-01", 20098), ("1990-09-08", 20104), ("1990-09-22", 20116),
    ("1990-10-20", 20140), ("1990-11-24", 20170), ("1991-01-05", 20204), ("1991-03-23", 20270), ("1991-04-20", 20294),
    ("1994-02-26", 21183)))
#: How far (px) from the winners line the cryptic's ACROSS lies, and how far under a "Today's Prize Crossword" caption
#: its own ACROSS may lie (the Quick's is some 800 under it, the cryptic's clue columns over it).
TELEGRAPH_WINNERS_REACH = 800
TELEGRAPH_CAPTION_UNDER = 300
TELEGRAPH_CAPTION_OVER = 1400
#: The Saturday's caption, which prints no number ("Today's Prize Crossword", "ST SWITHIN'S DAY PRIZE Crossword").
TELEGRAPH_PRIZE_CAPTION = re.compile(r"^\W*(?:t[o0]day\W?s\s*|[\w' ]{3,24}\s+day\s+)prize\s*cr[o0]ssw[o0]rd\b",
                                     re.IGNORECASE)


def telegraph_winners_title(lines, day=None):
    """[(number, box, None)] of the Gale Telegraph Monday's cryptic whose number its page's TELEGRAPH_WINNERS line
    gives (TELEGRAPH_WINNERS_LEAD on), its box the one ACROSS within TELEGRAPH_WINNERS_REACH of that line. With `day`
    the number stands when within TELEGRAPH_WINNERS_SLACK of the date's; without it only when the page prints one winners number."""
    found = []
    for ws in lines:
        m = TELEGRAPH_WINNERS.match(" ".join(w[4] for w in ws))
        read = clue_text.number_figures(m.group(1)) if m else ""
        if read.isdigit():
            found.append((int(read) + TELEGRAPH_WINNERS_LEAD, box_of(ws)))
    if day is not None:
        want = telegraph_expected_number(day)
        found = [f for f in found if abs(f[0] - want) <= TELEGRAPH_WINNERS_SLACK]
    if len({n for n, _ in found}) != 1:
        return []
    line = found[0][1]
    across = [tuple(w[:4]) for ws in lines for w in ws if ACROSS_LINE.match(w[4])
              and abs(w[1] - line[1]) <= TELEGRAPH_WINNERS_REACH]
    if len(across) != 1:
        return []
    return [(found[0][0], across[0], None)]


def telegraph_prize_caption_title(lines, day=None):
    """[(number, box, None)] of the Gale Telegraph Saturday's cryptic on a page with a TELEGRAPH_PRIZE_CAPTION line
    and no number anywhere: the number TELEGRAPH_SATURDAY_ANCHORS give the date, its box the one ACROSS lying from TELEGRAPH_CAPTION_OVER over the
    caption to TELEGRAPH_CAPTION_UNDER under it. [] without `day`."""
    if day is None:
        return []
    caps = [box_of(ws) for ws in lines if TELEGRAPH_PRIZE_CAPTION.match(" ".join(w[4] for w in ws))]
    if len(caps) != 1:
        return []
    cap = caps[0]
    across = [tuple(w[:4]) for ws in lines for w in ws if ACROSS_LINE.match(w[4])
              and cap[1] - TELEGRAPH_CAPTION_OVER <= w[1] <= cap[3] + TELEGRAPH_CAPTION_UNDER]
    if len(across) != 1:
        return []
    return [(anchored(TELEGRAPH_SATURDAY_ANCHORS, day), across[0], None)]


#: The Quick crossword's caption on a Gale Telegraph page, and how far (px) under its foot its ACROSS heading stands.
QUICK_CAPTION = re.compile(r"\bq\w{0,2}c?k\W*\w{0,2}[o0]ss", re.IGNORECASE)
QUICK_ACROSS_DROP = 60
#: A clue's bracketed count as a word or a line's end ("(4,3)", the full-width brackets too).
CLUE_COUNT_WORD = re.compile(r"[(（]\s*\d[\d,.\-\s]*[)）]\s*$")


def on_quick_row_or_under(box, quick, drop=None):
    """Whether `box` stands on the row of a caption box of `quick` or under it: its foot reaches the caption's top (the rows overlap;
    the Quick's ACROSS stands level with its caption, its top a few px over the caption's: 23026's 11 px, which a fixed slack on
    the tops missed). `drop` (px) bounds it as the Quick's own heading: its top within `drop` under the caption's foot and its left
    edge no more than `drop` left of the caption's; None: any distance under, any column (the box is not over every caption)."""
    return any(box[3] > c[1] and (drop is None or (box[1] <= c[3] + drop and box[0] >= c[0] - drop)) for c in quick)


def under_quick(box, quick):
    """Whether `box` (an ACROSS word's) lies on the row of a caption box of `quick`, or within QUICK_ACROSS_DROP under its foot."""
    return on_quick_row_or_under(box, quick, QUICK_ACROSS_DROP)


def clue_block_heading(lines, quick):
    """The box of a heading standing over the cryptic's clue block of a page with a QUICK_CAPTION in `quick`: the block
    is the first run of six clue counts within 400 px of one another over the caption; the box lies just over the
    first clue line, as wide as the counts' columns. None without such a run."""
    counts = sorted((w[1], w) for ws in lines for w in ws if CLUE_COUNT_WORD.search(w[4])
                    and all(w[3] < c[1] for c in quick))
    for k in range(len(counts) - 5):
        if counts[k + 5][0] - counts[k][0] > 400:
            continue
        run = [w for y, w in counts if counts[k][0] <= y <= counts[k][0] + 1500]
        x0, x1 = min(w[0] for w in run) - 60, max(w[2] for w in run)
        first = counts[k][0]
        top = min([w[1] for ws in lines for w in ws if first - 130 <= w[1] <= first and x0 <= w[0] <= x1] + [first])
        return (x0, top - 45, x1, top - 5)
    return None


#: A number of one to five digits, as the Independent and Sunday Times
#: print theirs ("No. 12", "No 2,345").
SMALL_NUMBER = r"([\dTIl]?\d?[,.]?\d{1,3})(?![\d,])"


def titled_headings(lines, title, solution):
    """([(number, box, setter)], [(number, box)]) of each line opening with
    `title` (its number group 1, any setter after it, "Set by X", in group
    2) and each opening with `solution` (number group 1)."""
    puzzles, solutions = [], []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        m = solution.match(text)
        if m:
            solutions.append((number_digits(m.group(1)), box_of(ws)))
            continue
        m = title.match(text)
        if m:
            setter = FT_SETTER.search(m.group(2))
            puzzles.append((number_digits(m.group(1)), box_of(ws), setter.group(1).title() if setter else None))
    return puzzles, solutions


#: The Independent's title (from its first issue, 7 October 1986): "THE
#: INDEPENDENT CROSSWORD No 1,234", "Saturday Crossword No. 5,678", "Cryptic
#: crossword #9,101", maybe "Set by" its setter after; never the Quick or
#: Concise crossword. Its solution heading: "Solution to No 1,233",
#: "Yesterday's solution No. 1,233", "Saturday's solution to Crossword 5,677".
INDEPENDENT_TITLE = re.compile(r"^\W*(?:the\s+)?(?:independent\s+)?(?:(?:saturday|weekend|tuesday|prize|cryptic)\s+){0,2}"
                               r"cr[o0]ss\s?w[o0]rd\W{0,3}(?:puzzle\W{0,3})?(?:n[o0]\W{0,3}|#)?\s*" + SMALL_NUMBER
                               + r"(.*)$", re.IGNORECASE)
INDEPENDENT_SOLUTION = re.compile(r"^\W*(?:(?:yesterday|saturday|last\s+week)'?s\s+)?s[o0][l1]ut[il1][o0]n\W{0,3}"
                                  r"(?:t[o0]\s+)?(?:(?:cr[o0]ssw[o0]rd|puzzle)\W{0,3})?(?:n[o0]\W{0,3}|#)?\s*"
                                  + SMALL_NUMBER + r"\W*$", re.IGNORECASE)
#: Dated Independent cryptics: No 1 in its first issue, and our first and
#: latest independent files.
INDEPENDENT_ANCHORS = ((datetime.date(1986, 10, 7), 1), (datetime.date(2011, 1, 15), 7566),
                       (datetime.date(2026, 10, 10), 12483))


def independent_expected_number(day):
    return anchored(INDEPENDENT_ANCHORS, day)


#: A line ending in a clue's bracketed count, "crossword puzzle (10)".
INDEPENDENT_COUNTED = re.compile(r"cr[o0]ss\s?w[o0]rd\W{0,3}(?:puzzle\s*)?\(\s*\d[\d,\-\s]*\)\s*$", re.IGNORECASE)
#: The Independent's title from 2008 to early 2010: "The Wednesday Crossword by Dac" over the left clue column and
#: its "No 6828, 3 September 2008" over the right (a line each), or on Saturday "The Saturday Prize Crossword by
#: Bannsider #7010 4 April 2009" (its last digit read "o"); never the Concise.
INDEPENDENT_BY_TITLE = re.compile(r"^\W*(?:the\s+)?(?:independent\s+)?(?:(?:\w+day|weekend|prize|cryptic)\s+){0,2}"
                                  r"cr[o0]ss\s?w[o0]rd\s+by\s+\S+(?:\s+\S+)?\s+(?:n[o0]\W{0,3}|#\s*)"
                                  r"([\dTIl]?\d?[,.]?\d{1,3}[oO]?)(?!\d)", re.IGNORECASE)

#: The Independent's 2004-12 title as the readers that run words together print it ("CrosswordbyVirgilius No 6134",
#: "TheWednesday Crossword byDac No6134,14 June 2006", "CrypticCrossword#7868 ByRaich"): the spaces INDEPENDENT_BY_TITLE
#: and INDEPENDENT_TITLE need are optional, the "by <setter>" too (2004-05: "THE MONDAY Crossword" over "No. 5682
#: Monday 3 January"). Only one reader (en5) read those titles whole, and a title needs half of them.
INDEPENDENT_GLUED_TITLE = re.compile(r"^\W*(?:the\s*)?(?:independent\s*)?(?:(?:\w+day|weekend|prize|cryptic)\s*){0,2}"
                                     r"cr[o0]ss\s?w[o0]rd\s*(?:by\s*[^\d#]{1,40}?\s*)?(?:n[o0]\W{0,3}|#\s*)"
                                     r"([\dTIl]?\d?[,.]?\d{1,3}[oO]?)(?!\d)", re.IGNORECASE)
#: The 2011-12 title with its number straight after the word and the setter after it: "CRYPTIC Crossword 76O3 BY RADIAN".
INDEPENDENT_NUMBER_FIRST = re.compile(r"^\W*(?:the\s*)?(?:independent\s*)?(?:(?:\w+day|weekend|prize|cryptic)\s*){0,2}"
                                      r"cr[o0]ss\s?w[o0]rd\s*#?\s*([\dTIl][\dOo]{3})\s*by\b", re.IGNORECASE)
#: The 2005-15 Independent prints the day before's cryptic solution under "Wednesday's solution" or "Yesterday's
#: solution", never a number ("Last Saturday's solution" on a Saturday: the week before's): singular, the Concise's and
#: the winners' being "solutions". A word run or glued ("Wednesday'ssolution").
INDEPENDENT_DAY_SOLUTION = re.compile(r"^\W*(last\s*)?(?:yesterday|mon|tues|wednes|thurs|fri|satur)(?:day)?\W{0,2}s?\s*"
                                      r"s[o0][l1]ut[il1][o0]n\W*$", re.IGNORECASE)

#: The 2004-05 title: "THE MONDAY Crossword" alone on its line, its "No. 5682 Monday 3 January" on the line just under it,
#: set up to three heights left of the title's span (so joined_titles, which wants it under, does not join them).
INDEPENDENT_BARE_TITLE = re.compile(r"^\W*(?:the\s*)?(?:\w+day\s*)?cr[o0]ss\s?w[o0]rd\W*$", re.IGNORECASE)
INDEPENDENT_DATED_NUMBER = re.compile(r"^\W*n[o0]\W{0,3}\s*([\dTIl]\d{3})(?!\d)", re.IGNORECASE)


def independent_bare_titles(lines):
    """[(number, box, None)] of each INDEPENDENT_BARE_TITLE line with an INDEPENDENT_DATED_NUMBER line starting just
    under it and ending no more than three heights left of its start."""
    found = []
    for ws in lines:
        if not INDEPENDENT_BARE_TITLE.match(" ".join(w[4] for w in ws)):
            continue
        box = box_of(ws)
        h = max(box[3] - box[1], 1)
        for v in lines:
            m = INDEPENDENT_DATED_NUMBER.match(" ".join(w[4] for w in v))
            vb = box_of(v) if m else None
            if m and box[3] - h / 4 <= vb[1] <= box[3] + 3 * h and vb[0] <= box[2] and vb[2] >= box[0] - 3 * h:
                found.append((number_digits(clue_text.zeros_read(m.group(1))), box_of(ws + v), None))
                break
    return found


def independent_fits(text):
    """Whether `text` reads as an Independent title by any of its forms."""
    return bool(INDEPENDENT_BY_TITLE.match(text) or INDEPENDENT_GLUED_TITLE.match(text)
                or INDEPENDENT_NUMBER_FIRST.match(text))


def independent_day_solutions(lines, titles):
    """[(number, box)] of the INDEPENDENT_DAY_SOLUTION headings in `lines` of a page with one to three titles read:
    the title before each one's (SOLUTION_LAGS: a week before for a "Last <day>'s")."""
    found = []
    for ws in lines:
        k = 0
        while k < len(ws):
            for j in range(k, min(len(ws), k + 3)):
                m = INDEPENDENT_DAY_SOLUTION.match(" ".join(v[4] for v in ws[k:j + 1]))
                if m:
                    lag = SOLUTION_LAGS[1] if m.group(1) else SOLUTION_LAGS[0]
                    found += [(t - lag, box_of(ws[k:j + 1])) for t in titles]
                    k = j
                    break
            k += 1
    return found


def independent_headings(lines, titles=()):
    """titled_headings() of an Independent page, and each INDEPENDENT_BY_TITLE title (a number's line
    joined to its title's by joined_titles), as the readers glue it (INDEPENDENT_GLUED_TITLE,
    INDEPENDENT_NUMBER_FIRST), and with one to three titles read the weekday-only solution headings
    (independent_day_solutions) for the numbers the strict INDEPENDENT_SOLUTION did not return."""
    puzzles, solutions = titled_headings(lines, INDEPENDENT_TITLE, INDEPENDENT_SOLUTION)
    for ws in lines + joined_titles(lines, independent_fits, under=True):
        text = " ".join(w[4] for w in ws)
        m = INDEPENDENT_BY_TITLE.match(text)
        if m:
            puzzles.append((number_digits(clue_text.zeros_read(m.group(1))), box_of(ws), None))
            continue
        m = INDEPENDENT_GLUED_TITLE.match(text) or INDEPENDENT_NUMBER_FIRST.match(text)
        if m:
            puzzles.append((number_digits(clue_text.zeros_read(m.group(1))), box_of(ws), None))
    puzzles += independent_bare_titles(lines)
    # A clue ending "crossword puzzle (10)" is no title: the count in brackets is no number (2014-04-26's "No 10"
    # hid its "Prize cryptic crossword #8590").
    counted = {box_of(ws) for ws in lines if INDEPENDENT_COUNTED.search(" ".join(w[4] for w in ws))}
    puzzles = [p for p in puzzles if p[1] not in counted]
    seen = set()
    once = []
    for p in puzzles:
        if p[0] not in seen:
            seen.add(p[0])
            once.append(p)
    puzzles = once
    if titles and len(titles) <= 3:
        have = {n for n, _ in solutions}
        solutions += [(n, b) for n, b in independent_day_solutions(lines, titles) if n not in have]
    return puzzles, solutions


#: The Sunday Times's title: "Cross-word Puzzle—No. 1" (11 January 1925),
#: "THE SUNDAY TIMES CROSSWORD No 2,345", "Prize Crossword No. 3,456"; never
#: Mephisto, the Concise or a solution heading. Its solution heading:
#: "Solution to Cross-word Puzzle No. 1", "SOLUTION TO No 2,344",
#: "Last week's solution No. 3,455". Never a winners entry, "Crossword No.
#: 3530: Ross Bryant": that is last week's number (the 1994-01-23 page
#: is No 3532, its winners box names No 3530), so a number followed by a colon is no title.
SUNDAY_TITLE_WORDS = (r"^\W*(?:the\W{0,3})?(?:(?:sunday\W{0,3})?times\W{0,3})?(?:prize\W{0,3})?(?:c?r?[o0])?(?:\s?s){2,3}\W{0,3}(?:w|iv|vv)[o0]rd?\W{0,3}"
                      r"(?:puzzle\W{0,3})?(?:n[o0]\W{0,3})?")
SUNDAY_TIMES_TITLE = re.compile(SUNDAY_TITLE_WORDS + r"\s*" + SMALL_NUMBER + r"(?!\s*:)(.*)$", re.IGNORECASE)
#: The title's words with no number after them ("THE SUNDAY TIMES Crossword No." over "ACROSS": the reads lost the number).
SUNDAY_TITLE_BARE = re.compile(SUNDAY_TITLE_WORDS + r"\W*$", re.IGNORECASE)
SUNDAY_TIMES_SOLUTION = re.compile(r"^\W*(?:last\s+week'?s\s+)?s[o0][l1]ut[il1][o0]n\W{0,3}(?:(?:t[o0]|of)\s+)?"
                                   r"(?:(?:prize\s+)?cr[o0]ss\W{0,3}w[o0]rd\W{0,3})?(?:puzzle\W{0,3})?(?:n[o0]\W{0,3})?\s*"
                                   + SMALL_NUMBER + r"\W*$", re.IGNORECASE)
#: Dated Sunday Times cryptics: No 1 (11 January 1925), our first
#: sundaytimes file and No 5,000 (27 March 2022); one a week between, less
#: the weeks it was not printed (1978-79), so interpolated.
SUNDAY_TIMES_ANCHORS = ((datetime.date(1925, 1, 11), 1), (datetime.date(2014, 5, 11), 4589),
                        (datetime.date(2022, 3, 27), 5000))
#: How far a Sunday Times title's number may stray from its date's: one a
#: week, so a year is 52.
SUNDAY_TIMES_SLACK = 80


def sunday_times_expected_number(day):
    return anchored(SUNDAY_TIMES_ANCHORS, day)


def sunday_times_headings(lines, titles=()):
    """titled_headings() of a Sunday Times page, its title's number taken from the line under it
    ("THE SUNDAY TIMES Crossword" over "No 3217", 1987-92: joined_titles)."""
    lines = [[(*w[:4], SUNDAY_SEMICOLON.sub(",", w[4])) for w in ln] for ln in lines]
    # "Solution TO, No, 1,890.": a comma read after the "TO" is none of the heading's.
    lines = [[(*w[:4], SOLUTION_TO_COMMA.sub(r"\1", w[4])) for w in ln] for ln in lines]
    rows = [r[k:] for r in row_lines([w for ln in lines for w in ln]) if len(r) > 1
            for k in range(len(r)) if k == 0 or SUNDAY_HEADING_START.match(r[k][4])]
    puzzles, solutions = titled_headings(lines + rows + joined_titles(lines, SUNDAY_TIMES_TITLE.match, under=True),
                                         SUNDAY_TIMES_TITLE, SUNDAY_TIMES_SOLUTION)
    puzzles = list({n: (n, b, s) for n, b, s in reversed(puzzles)}.values())[::-1]
    # A heading seen as a whole line and again as a row's tail (SUNDAY_HEADING_START) is one.
    solutions = list(dict.fromkeys(solutions))
    return (sunday_number_mended(puzzles, solutions) or numbered_across(lines)
            or lost_number_title(lines + rows, solutions)), solutions


#: A ";" between a number's digits ("Solution TO, No, 1;890."), a comma misread.
SUNDAY_SEMICOLON = re.compile(r"(?<=\d);(?=\d)")
SOLUTION_TO_COMMA = re.compile(r"^(t[o0]|of),$", re.IGNORECASE)
#: A word a row's title could open on, split off the words before it (an advertisement's, left of it).
SUNDAY_HEADING_START = re.compile(r"\W*(?:the|sunday|times|prize|\w*ss\s?w[o0]rd\w*|solution)\b", re.IGNORECASE)


def sunday_number_mended(puzzles, solutions):
    """`puzzles` with a title's number the solution heading on its page numbers one before it mended to: a title
    read "No. 022" (1963-11-03's 2,022) under "Solution TO No. 2,021" stands as 2,022. Only when the page holds
    one solution number and the title's under 1,000 (its thousands lost) where the solution's is not."""
    seen = {n for n, _ in solutions}
    if len(seen) != 1:
        return puzzles
    want = seen.pop() + 1
    return [(want if n < 1000 <= want else n, b, s) for n, b, s in puzzles]


def lost_number_title(lines, solutions):
    """[(number, box, None)] of a page that holds one solution heading and a Sunday Times title whose number the
    reads lost (SUNDAY_TITLE_BARE: "THE SUNDAY TIMES Crossword No." over "ACROSS", 1964-05-24), else the
    "ACROSS" line alone (1961-04-30's: the title words lost too): the number is the solution heading's, plus one,
    over that line's box. The date's number is checked by the filing (number-date-mismatch)."""
    seen = {n for n, _ in solutions}
    if len(seen) != 1:
        return []
    for pattern in (SUNDAY_TITLE_BARE, ACROSS_LINE):
        for ws in lines:
            if pattern.match(" ".join(w[4] for w in ws)):
                return [(seen.pop() + 1, box_of(ws), None)]
    return []


#: A line that is only a Sunday Times title's number, "No 3167" (the title words over it lost to the page's art or
#: to the readers: 1987-92's "THE SUNDAY TIMES CROSSWORD" masthead, "SUNDAY" alone, a radio guide's heading laid
#: over it), and the "ACROSS" word that opens the clue list, a line under it and left of it or under it.
SUNDAY_NUMBER_LINE = re.compile(r"^\W*n[o0]\W{0,3}\s*" + SMALL_NUMBER + r"\W*$", re.IGNORECASE)
ACROSS_LINE = re.compile(r"^\W*[a4]cr[o0]ss\W*$", re.IGNORECASE)
#: The least number a numbered_across title may bear: the weekly puzzle's numbers pass 3,000 in 1983, and the page's
#: other "No N" lines stand under it (the Mephisto's 1,7xx, a Clue Writing Contest's two digits).
SUNDAY_NUMBER_FLOOR = 3000


def numbered_across(lines):
    """[(number, box, None)] of each line of `lines` that is only "No N" (SUNDAY_NUMBER_LINE), N from
    SUNDAY_NUMBER_FLOOR, with an "ACROSS" line (ACROSS_LINE) under its first half-height, at most three heights
    below its foot and no more than two widths of it left or right: the heading of a Sunday Times puzzle whose
    title words the reads lost (1987-92: 143 of 154 untitled pages and 166 pages whose winners box was the only
    title, 1987-02-01's "No 3169" over "ACROSS")."""
    found = []
    for ws in lines:
        m = SUNDAY_NUMBER_LINE.match(" ".join(w[4] for w in ws))
        if not m or number_digits(m.group(1)) < SUNDAY_NUMBER_FLOOR:
            continue
        box = box_of(ws)
        h = max(box[3] - box[1], 1)
        width = max(box[2] - box[0], 1)
        if any(v is not ws and ACROSS_LINE.match(" ".join(w[4] for w in v))
               and box[1] + h / 2 <= box_of(v)[1] <= box[3] + 3 * h
               and abs(box_of(v)[0] - box[0]) <= 2 * width for v in lines):
            found.append((number_digits(m.group(1)), box, None))
    return found


#: The Sunday Telegraph's title (Gale TGRH issue series 8RWB, 1961-2000): "Crossword No. 214", later "Two-in-One
#: Crossword No 1,234"; never a winners entry's colon after the number. Its solution heading is the Sunday Times's
#: ("Solution to Crossword No. 213").
SUNDAY_TEL_TITLE = re.compile(r"^\W*(?:the\s+)?(?:sunday\s+telegraph\s+)?(?:two\W?in(?:to)?\W?one\s+)?"
                              r"(?:(?:prize\s+)?cr[o0]ss\W{0,3}w[o0]rd|prize\s*puzzle)\W{0,3}(?:puzzle\W{0,3})?"
                              r"(?:n[o0]\W{0,3})?\s*" + SMALL_NUMBER + r"(?!\s*:)(.*)$", re.IGNORECASE)
#: The 1991-94 Sunday Telegraph's title line as the readers misread it: "Prize Puzzle No.1736 by Nuala Considine"
#: ("Puzzie", "Priee Puzzie", "ze Puzzle", "Pitze Puzzle": the "by" and the number are what stand).
SUNDAY_TEL_BY = re.compile(r"^\W*(?:\w{1,6}\s*)?puzz[il1]e\W{0,3}n[o0]\W{0,3}" + SMALL_NUMBER + r"\s*by\b(.*)$", re.IGNORECASE)
#: The Sunday Telegraph's numberless holiday specials, a giant puzzle printed on a news page in 2000 (the Gale
#: pages hold no other crossword: the weekly one ran in the magazine): "The Sunday Telegraph Prize Cryptic
#: Crossword for Easter" (23 April), "...Bank Holiday Cryptic Crossword", "...New Year Cryptic Crossword" (31
#: December). Numbered by their date (ocr_headings). Read as the readers misread "Telegraph" ("The Sunday Trleae
#: aph New Year Cryptic Crossword:", "TheSundapCrlegraphNewYear Cryptic Crossword"): the words between are free.
SUNDAY_TEL_SPECIAL = re.compile(r"^\W*(?:\w{1,4}\s*)?sund\w*\s*(?:\S+\s*){1,6}?cr\w{2,4}ic\s*cr[o0]ss\W{0,3}w[o0]rd"
                                r"(?:\s*for\s*[\w ]{3,20})?\W*$", re.IGNORECASE)
#: Dated Sunday Telegraph issue numbers, which drift from the week count: No 1 (5 February 1961), 214 (7 March
#: 1965), 2044 (Bank Holiday giant, 27 August 2000) and 2062 (New Year giant, 31 December 2000: both pages print
#: "Envelopes must be sealed and marked ST2044 / ST2062", eighteen weeks apart, so a holiday giant is that Sunday's
#: issue number in the weekly series and files under it; the earlier 2060 for 3 December was two out) and our
#: first sundaytel file, No 2473 (1 March 2009; no sundaytel file of 2000 exists, so no id here meets one).
SUNDAY_TEL_ANCHORS = ((datetime.date(1961, 2, 5), 1), (datetime.date(1965, 3, 7), 214),
                      (datetime.date(2000, 8, 27), 2044), (datetime.date(2000, 12, 31), 2062),
                      (datetime.date(2009, 3, 1), 2473))
#: The Independent on Sunday's title: "The Prize Crossword", "Beelzebub Prize Crossword No 954", "Sunday
#: Crossword #955" (up to three words, the setter's name, before the kind). Its solution heading is the
#: Independent's.
INDY_SUNDAY_TITLE = re.compile(r"^\W*(?:the\s+)?(?:independent\s+on\s+sunday\s+)?(?:[A-Za-z']+\s+){0,3}?"
                               r"(?:(?:sunday|prize|cryptic)\s+){0,2}cr[o0]ss\s?w[o0]rd\W{0,3}(?:puzzle\W{0,3})?"
                               r"(?:n[o0]\W{0,3}|#)?\s*" + SMALL_NUMBER + r"(?!\s*:)(.*)$", re.IGNORECASE)
#: The same title as the readers that run words together and misread digits print it ("BeelzebubPrizeCrossword No760",
#: "Beelzebub Prize Crossword NO 4I0"): the spaces optional, the number's digits read as I, l, O, T or | (clue_text.digits_read).
#: A line it matches is that title, whatever INDY_SUNDAY_TITLE made of it ("No 76" of "No760"; "4" of "4I0").
IOS_BEELZEBUB_TITLE = re.compile(r"^\W*(?:the\s*)?beelzeb\w*\s*(?:prize\s*)?cr[o0]ss\s?w[o0]rd\W{0,3}(?:n[o0]\W{0,3}|#)?\s*"
                                 r"([\dIlOT|]{1,4})(?![\dIlOT|,])", re.IGNORECASE)
#: The entry instruction under the Independent on Sunday's grid, "Mark entries Beelzebub 697 and send ...", its words
#: run together by some readers; and the Beelzebub title line whose number it corrects.
#: The "Mark" may end the line over it (2000-01-02: "Biographical Dictionary. Mark" over "... entriesBeelzebub517andsend").
IOS_ENTRIES = re.compile(r"(?:mark\s*)?entries\s*beelzeb\w*?\s*(\d{3,4})(?!\d)", re.IGNORECASE)
#: The instruction's second line alone, set in a column of its own ("... Beelzebub 524 and send to", 2000-02-20).
IOS_ENTRIES_SEND = re.compile(r"beelzeb\w*?\s*(\d{3,4})(?!\d)\s*and\s*send", re.IGNORECASE)
#: "BeelzebubPrizeCnosswonuNo 695" (2003-06-01, a reader's "Crossword" misread) is the line by its "Beelzebub Prize" alone.
IOS_BEELZEBUB_LINE = re.compile(r"^\W*(?:the\s*)?beelzeb\w*\s*(?:(?:prize\s*)?cr[o0]ss|prize)", re.IGNORECASE)
#: The Independent on Sunday's 2011-15 note over last issue's solution grid ("Solution for last issue").
IOS_LAST_ISSUE = re.compile(r"solution\s*for\s*last\s*issue", re.IGNORECASE)
#: Dated Independent on Sunday numbers: its first issue (28 January 1990) as No 1, "Beelzebub Prize Crossword
#: No 954" (1 June 2008), Beelzebub No 1099 (13 March 2011, the Sunday before the Gale page printing No 1100), and
#: the Prize Crossword No 1913 (25 October 2026, online). From 2008 the paper ran two numbered puzzles, the
#: Beelzebub and the Prize Crossword, their equal numbers a week or two apart (Prize 1071 on 22 August 2010,
#: Beelzebub 1071 on 29 August; Prize 1099 on 6 March 2011): the anchors up to 2011 date the Beelzebub, the
#: one the Gale pages mostly hold, and the slack covers the gap.
INDY_SUNDAY_ANCHORS = ((datetime.date(1990, 1, 28), 1), (datetime.date(2008, 6, 1), 954),
                       (datetime.date(2011, 3, 13), 1099), (datetime.date(2026, 10, 25), 1913))


def weekly_anchored(pts, day):
    """The number a date implies from dated (day, number) anchors in order, for a weekly paper: interpolated
    between two, one a week outside them."""
    if day <= pts[0][0] or day >= pts[-1][0]:
        start, number = pts[0] if day <= pts[0][0] else pts[-1]
        return number + round((day - start).days / 7)
    (d0, n0), (d1, n1) = next((a, b) for a, b in zip(pts, pts[1:]) if day <= b[0])
    return n0 + round((n1 - n0) * (day - d0).days / (d1 - d0).days)


def sunday_tel_expected_number(day):
    return weekly_anchored(SUNDAY_TEL_ANCHORS, day)


def indy_sunday_expected_number(day):
    return weekly_anchored(INDY_SUNDAY_ANCHORS, day)


#: The Gale Sunday Telegraph's solution heading (1961-2000), set over the winners and the text lists of the
#: puzzle printed a week before: "COMPETITION No.1676 WINNERS & SOLUTION", however its words are run together.
SUNDAY_TEL_WINNERS = re.compile(r"c[o0]mpet[il1]t[il1][o0]n\W{0,3}(?:n[o0]\W{0,3})?\s*" + SMALL_NUMBER
                                + r"\W{0,3}w[il1]nn", re.IGNORECASE)

#: SUNTEL_BARE: the 1990-92 Gale Sunday Telegraph's solution heading, "COMPETITION No 1546" bare (not the entry notice
#: "COMPETITION No 1547: Three book tokens", its number a colon past). 11-17: of 153 1990-92 editions 135 had it,
#: its number one under the page's title (101 of 102 with a title), none a WINNERS heading.
SUNDAY_TEL_BARE = re.compile(r"^\W*c[o0]mpet[il1]t[il1][o0]n\W{0,3}(?:n[o0]\W{0,3})?\s*" + SMALL_NUMBER + r"(?!\s*:)",
                             re.IGNORECASE)


def sunday_tel_headings(lines, titles=()):
    """titled_headings() of a Sunday Telegraph page, a title's number joined from the line under or beside it,
    and its "COMPETITION No. N WINNERS & SOLUTION" heading (SUNDAY_TEL_WINNERS) as the solution heading of N."""
    puzzles, solutions = titled_headings(lines + joined_titles(lines, SUNDAY_TEL_TITLE.match, under=True),
                                         SUNDAY_TEL_TITLE, SUNDAY_TIMES_SOLUTION)
    # SUNTEL_BY: "Prize Puzzle No.1736 by Nuala Considine" (1991-94) read "Puzzie", "Priee Puzzie", "ze Puzzle".
    held = {p[0] for p in puzzles}
    puzzles += [p for p in titled_headings(lines, SUNDAY_TEL_BY, SUNDAY_TIMES_SOLUTION)[0] if p[0] not in held]
    for ws in lines:
        m = SUNDAY_TEL_WINNERS.search(" ".join(w[4] for w in ws))
        if m:
            solutions.append((number_digits(m.group(1)), box_of(ws)))
    # SUNTEL_BARE: 1990-92 print "COMPETITION No 1546" (no WINNERS, a "QUICKIE No.1326" or prose after) over the solution
    # of the puzzle a week back: the number one under a title read on the page or in `titles`.
    known = {p[0] for p in puzzles} | set(titles)
    held = {s[0] for s in solutions}
    for line in lines:
        # (a line a heading shares with another column's words: from each word on)
        for ws in (line[k:] for k in range(len(line))):
            m = SUNDAY_TEL_BARE.match(" ".join(w[4] for w in ws))
            if m:
                n = number_digits(m.group(1))
                if n + 1 in known and n not in held:
                    held.add(n)
                    solutions.append((n, box_of(ws)))
    return puzzles, solutions


#: The notice the Independent on Sunday sets by its small headingless solution grid: "... Winners of 315: J E Pert,
#: Bromley; ..." (the number on the line under the words when the print breaks there). The grid is that puzzle's.
#: Before 1995-07-23 the notice names the setter and the competition: "Winners of Beelzebub 234: M H Miller ..." (1994-08-14),
#: "The winners of Beelzebub competition number 114 are: ..." (1992-04-19), the words often run together by the readers
#: ("competitionnumber114are"). 11-13 census of 527 cached 1990-2000 pages: 224 notices, all of 1995-07 on, none before.
IOS_WINNERS = re.compile(r"w[il1]nners\s*[o0]f\s*(?:(?:[A-Za-z]{5,12}\s*)?(?:competition\s*)?(?:n[uo][a-z]{0,5}\.?\s*)?(\d{2,4})(?!\d)|\W*$)",
                         re.IGNORECASE)
#: The most weeks before a page's own title a winners notice names a puzzle (1996: three; four is slack).
IOS_WINNERS_LAG = 6


def ios_winners(lines, titles=()):
    """[(number, box)] of the "Winners of N" notices of `lines`, each the box of its line, kept when N lies 1 to
    IOS_WINNERS_LAG before a title read on the page (any, when none is)."""
    out = []
    for i, ws in enumerate(lines):
        # A line holds the words of every column at its height: the notice's is the word (a column's line) it ends.
        for w in ws:
            m = IOS_WINNERS.search(w[4])
            if not m:
                continue
            digits = m.group(1)
            if not digits:
                # The number opens the next line of the same column (under the notice, by its left edge).
                under = sorted((v[1], re.match(r"^\W*(\d{2,4})\b", v[4])) for row in lines[i:i + 4] for v in row
                               if abs(v[0] - w[0]) < 60 and 0 < v[1] - w[1] < 120)
                digits = next((x.group(1) for _, x in under if x), None)
            if digits and (not titles or any(0 < t - int(digits) <= IOS_WINNERS_LAG for t in titles)):
                out.append((int(digits), tuple(w[:4])))
    return out


def indy_sunday_headings(lines, titles=()):
    """titled_headings() of an Independent on Sunday page, and each INDEPENDENT_BY_TITLE title ("Prize
    Crossword by Beelzebub No 954"), and the solution its "Winners of N" notice sets a headingless grid by."""
    puzzles, solutions = titled_headings(lines + joined_titles(lines, INDY_SUNDAY_TITLE.match, under=True,
                                                          number_line=SHORT_NUMBER_LINE),
                                         INDY_SUNDAY_TITLE, INDEPENDENT_SOLUTION)
    for ws in lines:
        m = IOS_BEELZEBUB_TITLE.match(" ".join(w[4] for w in ws))
        if m:
            box = box_of(ws)
            puzzles[:] = [p for p in puzzles if p[1] != box]
            puzzles.append((number_digits(clue_text.digits_read(m.group(1))), box, None))
    # The page's entry instruction ("Mark entries Beelzebub 697 and send") names the puzzle the title heads: a title
    # read short ("6" for 697) or wrong ("722" for 806) takes that number, two readers agreeing on the line.
    # The instruction may break over two lines ("Mark entries" / "Beelzebub 526 and send", 2000-03-05): read joined too.
    # The line under, in the same column (its left edge within 60, its top within 80), is the next line of the print.
    texts = [" ".join(w[4] for w in ws) for ws in lines]
    below = [ws[-1][4] + " " + v[4] for ws in lines if re.search(r"entries\W*$", ws[-1][4], re.IGNORECASE)
             for row in lines for v in row if abs(v[0] - ws[-1][0]) < 60 and 0 < v[1] - ws[-1][1] < 80]
    entries = {int(m.group(1)) for t in texts + below for m in [IOS_ENTRIES.search(t) or IOS_ENTRIES_SEND.search(t)] if m}
    if len(entries) == 1:
        (entry,) = entries
        puzzles[:] = [(entry, box, setter) if n != entry and IOS_BEELZEBUB_LINE.match(
            " ".join(w[4] for ws in lines if box_of(ws) == box for w in ws)) else (n, box, setter)
            for n, box, setter in puzzles]
        # A reader that could not read the number at all ("Beelzebub Prize Crossword Noee7") still found the title.
        have_boxes = {p[1] for p in puzzles}
        puzzles += [(entry, box_of(ws), None) for ws in lines if box_of(ws) not in have_boxes
                    and IOS_BEELZEBUB_LINE.match(" ".join(w[4] for w in ws))]
        # The title may share its line with another column's text ("thing, and crashed ... BEELZEBUB PRIZE Crossword"):
        # its own chunk of the line is the title.
        have_boxes = {p[1] for p in puzzles}
        puzzles += [(entry, tuple(w[:4]), None) for ws in lines for w in ws if len(ws) > 1 and tuple(w[:4]) not in have_boxes
                    and box_of(ws) not in have_boxes and IOS_BEELZEBUB_LINE.match(w[4])]
    # 2011-16: the Concise's own numbered title is no Beelzebub's. "Solution for last issue" heads the Concise's solution
    # only: a numbered title under it is that solution's, but a Beelzebub title (IOS_BEELZEBUB_LINE) is a fresh puzzle.
    boxes = {box_of(ws): " ".join(w[4] for w in ws) for ws in lines}
    notes = [b for b, t in boxes.items() if IOS_LAST_ISSUE.search(t)]
    for n, box, setter in list(puzzles):
        if re.match(r"^\W*(?:the\s*)?(?:concise|quick)", boxes.get(box, ""), re.IGNORECASE):
            puzzles.remove((n, box, setter))
        elif not IOS_BEELZEBUB_LINE.match(boxes.get(box, "")) \
                and any(0 <= box[1] - b[3] <= 400 and abs(box[0] - b[0]) < 700 for b in notes):
            puzzles.remove((n, box, setter))
            solutions.append((n, box))
    have = {n for n, _ in solutions}
    solutions += [(n, b) for n, b in ios_winners(lines, titles or [p[0] for p in puzzles]) if n not in have]
    for ws in lines + joined_titles(lines, INDEPENDENT_BY_TITLE.match):
        m = INDEPENDENT_BY_TITLE.match(" ".join(w[4] for w in ws))
        if m:
            puzzles.append((number_digits(clue_text.zeros_read(m.group(1))), box_of(ws), None))
    return puzzles, solutions


#: The Independent on Sunday's Beelzebub heading wherever its line starts, as the readers give it ("BEELZEBUBPRIZECrosswordNo28",
#: "BEEIZEBUBPRIZECrosswordNO217", "BEELZEBUB PRIZE Crossword No 8"): the page's other columns' words (a page number, a bridge
#: column's last words) stand before it on the same row, which is why no line opens on it.
IOS_HEAD_BEELZEBUB = re.compile(r"b[eil1]{2,3}[zl]\w{0,3}b\w{0,3}\W{0,2}(?:prize\W{0,2})?cr[o0]ss\s?w[o0]rd\W{0,3}"
                                r"(?:n[o0]\W{0,3})?\s*([\dIlOT|]{1,4})(?![\dIlOT|,])", re.IGNORECASE)
#: The Prize Crossword's own title line, "The Prize Crossword No 1084".
INDY_PRIZE_TITLE = re.compile(r"^\W*(?:t?he\s*)?(?:independent\s+on\s+sunday\s+)?prize\s*cr[o0]ss", re.IGNORECASE)
#: What may end a numbered heading line of the cryptic: nothing, its setter (never the second puzzle's "Mass") or its
#: date ("No 270. Sunday 9 April 1995"). The Mass puzzle's number has its own name after it ('No. 2 "New World"') and
#: an entry instruction runs on ('No 124\' and send it to').
_INDY_PRIZE_TAIL = r"(?:\W*by\s*(?!mass)[a-z]+)?(?:\W*sunday\s*\d.*)?[\s.,:;|]*$"
#: 1990-91's "Prize Puzzle No. 2", under a heading that spans both of the page's puzzles.
INDY_PRIZE_PUZZLE = re.compile(r"^\W*prize\s*puzzle\W{0,3}n[o0]\W{0,3}(\d{1,4})" + _INDY_PRIZE_TAIL, re.IGNORECASE)
#: The number's own line under or beside the crossword heading: "No 124", "NO. 313. Sunday 4 February".
INDY_PRIZE_NUMBER = re.compile(r"^\W*n[o0]\W{0,3}(\d{1,4})" + _INDY_PRIZE_TAIL, re.IGNORECASE)
#: A number's line that goes on to its Sunday's date needs no heading read over it.
INDY_PRIZE_DATED = re.compile(r"\d\W*sunday\s*\d", re.IGNORECASE)
#: The heading with no number: "The Independent on Sunday Crosswords", "Sunday Crosswords", "Crosswords", "Cryptic
#: Crossword", "THE PRIZE Crossword". Never the Concise's or the Jumbo's.
INDY_PRIZE_HEADER = re.compile(r"(?:(?:sunday|cryptic|prize)\s*|^\W*)cr[o0]ss\s?w[o0]rds?\W*$", re.IGNORECASE)


def beelzebub_page(lines):
    """Whether a line of `lines` is a Beelzebub heading."""
    return any(IOS_BEELZEBUB_LINE.match(t) or IOS_HEAD_BEELZEBUB.search(t)
               for t in (" ".join(str(w[4]) for w in ws) for ws in lines))


def indy_prize_headings(lines, titles=()):
    """The cryptic's title on a page of a Prize item (the folder says which paper it is, so the heading need not say
    "Prize"): the "Prize Crossword No N" or "Prize Puzzle No N" heading, else the number's own line under or beside the
    page's crossword heading. The second, smaller puzzle (the Concise, or Mass's) is neither. Nothing at all off a page
    with a Beelzebub heading (the fetcher's matched page can be the Beelzebub's): it is left untitled."""
    if beelzebub_page(lines):
        return [], []
    puzzles, solutions = indy_sunday_headings(lines, titles)
    joined = lines + joined_titles(lines, INDY_SUNDAY_TITLE.match, under=True, number_line=SHORT_NUMBER_LINE)
    own = {box_of(ws) for ws in joined if INDY_PRIZE_TITLE.match(" ".join(str(w[4]) for w in ws))}
    found = [p for p in puzzles if p[1] in own]
    # A row runs both puzzles' headings together ('No.2 "New World" | By Mass | Prize Puzzle No.2'): each piece too.
    pieces = [list(ws) for ws in lines] + [[w] for ws in lines if len(ws) > 1 for w in ws]
    texts = [(" ".join(str(w[4]) for w in ws), box_of(ws)) for ws in pieces]
    have = {p[0] for p in found}

    def numbered(pattern, fits=lambda box: True):
        for text, box in texts:
            m = pattern.match(text)
            if m and fits(box) and int(m.group(1)) not in have:
                have.add(int(m.group(1)))
                found.append((int(m.group(1)), box, None))

    numbered(INDY_PRIZE_PUZZLE)
    if not found:
        heads = [box for text, box in texts if INDY_PRIZE_HEADER.search(text)]
        dated = {box for text, box in texts if INDY_PRIZE_DATED.search(text)}  # its date says it is a heading
        numbered(INDY_PRIZE_NUMBER, lambda box: box in dated or any(box[3] >= head[1] for head in heads))
    return found, solutions


#: The TLS's title: "TLS CROSSWORD 835" over its clues (an unbylined weekly
#: prize puzzle), never its entry address's "TLS Crossword 835," or "The
#: winner of Crossword 831". Its solution heading, four weeks on, under the
#: solution grid left of the clues: "SOLUTION TO CROSSWORD 831".
TLS_TITLE = re.compile(r"^\W*(?:t\W?l\W?s\W{0,3})?cr[o0]ss\W{0,3}w[o0]rd\W{0,3}(?:n[o0]\W{0,3})?\s*" + SMALL_NUMBER
                       + r"(.*)$", re.IGNORECASE)
TLS_SOLUTION = re.compile(r"^\W*s[o0][l1]ut[il1][o0]n\W{0,3}(?:(?:t[o0]|of)\s+)?(?:(?:tls\s+)?cr[o0]ss\W{0,3}w[o0]rd\W{0,3})?"
                          r"(?:n[o0]\W{0,3})?\s*" + SMALL_NUMBER + r"\W{0,3}\w?\W*$", re.IGNORECASE)
#: Dated TLS crosswords, read off Gale's contents (2026-10-12) and our own
#: tls files: weekly, less the double issues, and sparse before 1995. 1982-91 (the 11-15 census: 70 Gale
#: pages refused "not near the -379 the date implies", No 1 on 1982-10-22 to No 97 on 1991-12-06) it ran one
#: every 4-6 weeks, not one a week: the anchors are the clean titles of those pages.
TLS_ANCHORS = ((datetime.date(1982, 10, 22), 1), (datetime.date(1983, 12, 23), 16), (datetime.date(1984, 6, 15), 22),
               (datetime.date(1985, 3, 1), 30), (datetime.date(1986, 5, 16), 41), (datetime.date(1988, 3, 25), 55),
               (datetime.date(1989, 1, 27), 65), (datetime.date(1989, 12, 29), 75), (datetime.date(1990, 12, 28), 87),
               (datetime.date(1991, 12, 6), 97),
               (datetime.date(1992, 6, 5), 102), (datetime.date(1995, 1, 6), 128),
               (datetime.date(1996, 6, 7), 168), (datetime.date(2000, 6, 2), 363),
               (datetime.date(2010, 6, 4), 835), (datetime.date(2014, 12, 26), 1055),
               (datetime.date(2017, 5, 19), 1176))
#: How far a TLS title's number may stray from its date's.
TLS_SLACK = 30


def tls_expected_number(day):
    """anchored(TLS_ANCHORS), one a week outside them."""
    first, last = TLS_ANCHORS[0], TLS_ANCHORS[-1]
    if first[0] < day < last[0]:
        return anchored(TLS_ANCHORS, day)
    start, number = first if day <= first[0] else last
    return number + round((day - start).days / 7)


def tls_headings(lines, titles=()):
    """titled_headings() of a TLS page."""
    return titled_headings(lines, TLS_TITLE, TLS_SOLUTION)


#: The Nation's weekly cryptic (archive.org's page scans of the magazine, tools/fetch_nation_scans.py lays out one
#: crossword page an issue): "Crossword Puzzle No. 187" over "By JACK BARRETT" and a numbered 15x15 grid, the clues
#: under it in two columns with no counts, and in the second column's foot the week before's answers as one run-on
#: list, "SOLUTION TO PUZZLE No. 186 / ACROSS:--1 ATMOSPHERE; 6 SMUT; ... DOWN:--1 ATTA; ...".
NATION_TITLE = re.compile(r"^\W*cr[o0]ss\s?w[o0]rd\s+puzz\w{1,3}\W{0,3}(?:n[o0c]\W{0,3})?\s*" + SMALL_NUMBER + r"(.*)$",
                          re.IGNORECASE)
NATION_SOLUTION = re.compile(r"^\W*s[o0][l1]ut[il1][o0]n\W{0,3}(?:(?:t[o0]|of)\s+)?(?:puzz\w{1,3}\W{0,3})?"
                             r"(?:n[o0c]\W{0,3})?\s*" + SMALL_NUMBER + r"\W{0,3}\w?\W*$", re.IGNORECASE)
#: Dated printed numbers (tools/nation_anchors.py: read off the issues' own text 1943-11 to 1949-12, two a week for a month, and
#: the bound volumes' puzzle pages 1953-69): the count is
#: weekly with a week now and then skipped (No 244 is 1948-01-03), so a date's number is interpolated between two.
NATION_ANCHORS = nation_anchors.ANCHORS
#: How far a Nation title's number may stray from its date's: a skipped week or two between anchors a month or
#: two apart, a misread digit lands further off.
NATION_SLACK = 4


def nation_expected_number(day):
    """anchored(NATION_ANCHORS), one a week outside them."""
    first, last = NATION_ANCHORS[0], NATION_ANCHORS[-1]
    if first[0] < day < last[0]:
        return anchored(NATION_ANCHORS, day)
    start, number = first if day <= first[0] else last
    return number + round((day - start).days / 7)


def nation_headings(lines, titles=()):
    """titled_headings() of a Nation page."""
    return titled_headings(lines, NATION_TITLE, NATION_SOLUTION)


#: The Times crossword's first day, No 1 (a Saturday); it ran six days a
#: week, none on a day the paper was not printed.
TIMES_1930_FIRST = datetime.date(1930, 2, 1)
TIMES_1930_CLOSED = {datetime.date(1930, 4, 18)}  # Good Friday
#: How far a 1930 title's 1-3 digit number may stray from its date's: a
#: misread digit ("200" for 209) lands further off.
TIMES_1930_SLACK = 3


def times1930_expected_number(day):
    n, d = 1, TIMES_1930_FIRST
    while d < day:
        d += datetime.timedelta(days=1)
        n += d.weekday() != 6 and d not in TIMES_1930_CLOSED and (d.month, d.day) != (12, 25)
    return n


#: "THE TIMES CROSSWORD PUZZLE No. 27"; the OCR often reads the number apart
#: from the words, or not at all, splits "CROSS WORD" or "PUZ ZLE", reads
#: "PUBZLE", or runs the next column's words on ahead of "TIMES" (split
#: "TIM ES"); after TIMES any one word stands for CROSSWORD ("ROBSWORD").
_HEAD_1930 = (r"(?:^\W*(?:\S{1,8}\s+){0,3}?cross\s?word|\btim\s?es\W{0,3}\s*(?:cross\s?word|\S{6,10}))"
              r"\W{0,3}\s*pu[zb]\s?[zb]le\W{0,3}")
TITLE_1930 = re.compile(_HEAD_1930 + r"\s*n[o0]\W{0,3}\s*(\d{1,3})(?!\d)", re.IGNORECASE)
TITLE_1930_BARE = re.compile(_HEAD_1930 + r"\s*(?:n[o0]\W{0,3})?\s*\S{0,4}$", re.IGNORECASE)
#: "SOLUTION OF PUZZLE No. 26", under the clues.
SOLUTION_1930 = re.compile(r"^\W*(?:\S{1,2}\s+)?solution\s+(?:of|to)\s+puzzle\s+n[o0]\W{0,3}\s*(\d{1,3})(?!\d)", re.IGNORECASE)


def times1930_headings(lines, titles=()):
    """([(number, box, None)], [(number, box)]) of the 1930 titles and
    solution headings in `lines`. A title whose number was not read takes
    the number after the page's solution heading's; with none, the page
    has no title read here (ocr_titles() reads it)."""
    titles, sols, bare = [], [], []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        m = SOLUTION_1930.match(text)
        if m:
            sols.append((int(m[1]), box_of(ws)))
            continue
        m = TITLE_1930.search(text)
        if m:
            at = [len(" ".join(w[4] for w in ws[:k])) + (k > 0) for k in range(len(ws))]
            titles.append((int(m[1]), box_of([w for w, a in zip(ws, at) if a >= m.start()]), None))
        elif TITLE_1930_BARE.search(text):
            bare.append(box_of(ws))
    if not titles and bare and len(sols) == 1:
        titles = [(sols[0][0] + 1, bare[0], None)]
    return titles, sols


#: A line that is only "NO 21,610", the number the Gale Times of 2000 (from
#: 2000-03-13) prints on its own row under "THE TIMES CROSSWORD".
BARE_NUMBER = re.compile(r"^\W*n[o0]\W{0,3}\s*([\dTIil][.,]?\s?\d[^\w\s]{0,2}\s?\d\s?\d(?:\s?\d)?)\W*$", re.IGNORECASE)
#: The words of a "THE TIMES CROSSWORD" line, up to "CROSSWORD".
CROSSWORD_END = re.compile(r"[co0]r\s?ossword\W*$", re.IGNORECASE)


def joined_numbers(lines):
    """`lines` with each bare "NO n,nnn" row (BARE_NUMBER) joined to the
    "THE TIMES CROSSWORD" row just over it, starting at the same x, as one
    line (the title's words up to "CROSSWORD", then the number's)."""
    out = list(lines)
    for bare in lines:
        if not BARE_NUMBER.match(" ".join(w[4] for w in bare)):
            continue
        bx0, by0 = bare[0][0], bare[0][1]
        height = max(w[3] for w in bare) - min(w[1] for w in bare)
        for ws in lines:
            if ws is bare or not (-height / 2 <= by0 - ws[0][3] <= height) or abs(ws[0][0] - bx0) > 3 * height:
                continue
            text = ""
            for k, w in enumerate(ws):
                text = (text + " " + w[4]).strip()
                if CROSSWORD_END.search(text):
                    out.append(list(ws[:k + 1]) + list(bare))
                    break
    return out


def times_headings(lines, titles=()):
    """headings() of a Times page: TITLE, and solution headings read against
    its titles and `titles`."""
    found = headings(joined_numbers(lines), TITLE)
    return [(n, box, None) for n, box in found], solution_headings(lines, [n for n, _ in found] + list(titles))


class Paper:
    """One newspaper's run of archive.org items: where its editions are, how
    its titles and solution headings read, the number its date implies, and
    the series its puzzles file as."""

    def __init__(self, key, series, item, name, expected, parse=None, third=0, solution_above=False, margin=40,
                 clues_above=False, shrink=1, slack=None, four=False, title_heights=1, special=None):
        self.key, self.series, self.item, self.name, self.expected = key, series, item, name, expected
        #: A regex of the numberless title of a holiday special ("The Sunday Telegraph New Year Cryptic
        #: Crossword"), which ocr_headings numbers by the date; None: the paper has none.
        self.special = special
        #: Its headings parser, (lines, titles) -> headings(): the Times's
        #: (times_headings) unless named.
        self.parse = parse or times_headings
        #: The width of a clue column right of the grid (0: none), whether
        #: the solution grid is printed above its heading, how far left
        #: of the grid the clue numbers may start, and whether the clues are
        #: printed over the grid, the title heading the left column.
        self.third, self.solution_above, self.margin = third, solution_above, margin
        self.clues_above = clues_above
        #: How many times the scans' SCAN_WIDTH its pages are scanned at
        #: (page() and leaf_lines() shrink them to it), and how far a
        #: title's number may stray from the one its date implies.
        self.shrink, self.slack = shrink, NUMBER_SLACK if slack is None else slack
        #: Four clue columns under the grid and no counts printed (the 1930
        #: Times): columns_of_four() reads them, the grid gives the counts.
        self.four = four
        #: How many of a grid's heights over it a title is looked for on a
        #: page with no text (title_bands' far band).
        self.title_heights = title_heights

    def headings(self, lines, titles=(), day=None):
        """([(number, box, setter)], [(number, box)]) of the titles and
        solution headings in `lines`; a solution heading is read against
        those titles and `titles`, read elsewhere on the page (a solution
        band holds no title). The Gale Telegraph's parser takes the edition's
        `day` too (a numberless Saturday title is the date's)."""
        if day is not None and self.parse is gale_telegraph_headings:
            return self.parse(lines, titles, day)
        return self.parse(lines, titles)

    @property
    def also(self):
        """The papers of the same series in other items whose editions a
        run of this one reads too (ALSO)."""
        return ALSO.get(self.key, ())


#: The 1930 Times: archive.org's pub_times, one item an issue
#: ("per_times_the-times_1930-03-04_45452"), each page scanned 13663px wide.
TIMES_1930 = Paper("times1930", SERIES, re.compile(r"per_times_the-times_(19\d\d)-\d\d-\d\d_\d+$"),
                   "Times crossword puzzle No {:,}", times1930_expected_number, times1930_headings, margin=15,
                   shrink=4, slack=TIMES_1930_SLACK, four=True)
TIMES = Paper("times", SERIES, ITEM, "Times cryptic crossword No {:,}", expected_number)
FT = Paper("ft", "ftcryptic", re.compile(r"FinancialTimes(19\d\d)UKEnglish$"),
           "Financial Times cryptic crossword No {:,}", ft_expected_number, ft_headings)
GUARDIAN = Paper("guardian", "cryptic", re.compile(r"TheGuardian(19\d\d)UKEnglish$"),
                 "Cryptic crossword No {:,}", guardian_expected_number, guardian_headings, third=GUARDIAN_THIRD,
                 solution_above=True, margin=15)
TELEGRAPH = Paper("telegraph", "telegraph", re.compile(r"(?:TheDaily|Sunday)Telegraph(19\d\d)UKEnglish$"),
                  "Telegraph cryptic crossword No {:,}", telegraph_expected_number, telegraph_headings, margin=15,
                  clues_above=True)
#: The Times pages Paul saves from Gale (tools/gale_inbox.py), under a ledger
#: of their own: a run of them, minutes after a page lands, never waits on the
#: full pass holding filed.jsonl for an hour-long slice, and the full pass's
#: Times runs never read them.
GALE = Paper("gale", SERIES, GALE_ITEM, "Times cryptic crossword No {:,}", expected_number)
#: The other papers' Gale pages tools/gale_fetch.py lays out
#: (gale_inbox.OTHERS: Gale<Paper><year>UKEnglish/<date>), one page each.
GALE_TELEGRAPH = Paper("galetelegraph", "telegraph", re.compile(r"GaleTelegraph((?:19|20)\d\d)UKEnglish$"),
                       "Telegraph cryptic crossword No {:,}", telegraph_expected_number, gale_telegraph_headings,
                       margin=15, clues_above=True, title_heights=2)
GALE_FT = Paper("galeft", "ftcryptic", re.compile(r"GaleFT((?:19|20)\d\d)UKEnglish$"),
                "Financial Times cryptic crossword No {:,}", ft_expected_number, gale_ft_headings)
GALE_INDEPENDENT = Paper("galeindependent", "independent", re.compile(r"GaleIndependent((?:19|20)\d\d)UKEnglish$"),
                         "Independent cryptic crossword No {:,}", independent_expected_number, independent_headings)
GALE_SUNDAY_TIMES = Paper("galesundaytimes", "sundaytimes", re.compile(r"GaleSundayTimes((?:19|20)\d\d)UKEnglish$"),
                          "Sunday Times cryptic crossword No {:,}", sunday_times_expected_number,
                          sunday_times_headings, slack=SUNDAY_TIMES_SLACK)
#: The Sunday papers inside two Gale archives (gale_inbox.SUNDAYS), items of their own; the Independent's
#: regex needs digits after "GaleIndependent", so GaleIndependentSunday<year> is none of GALE_INDEPENDENT's.
GALE_SUNDAY_TELEGRAPH = Paper("galesundaytelegraph", "sundaytel",
                              re.compile(r"GaleSundayTelegraph((?:19|20)\d\d)UKEnglish$"),
                              "Sunday Telegraph cryptic crossword No {:,}", sunday_tel_expected_number,
                              sunday_tel_headings, slack=SUNDAY_TIMES_SLACK, special=SUNDAY_TEL_SPECIAL)
GALE_INDY_SUNDAY = Paper("galeindysunday", "indysunday", re.compile(r"GaleIndependentSunday((?:19|20)\d\d)UKEnglish$"),
                         "Independent on Sunday cryptic crossword No {:,}", indy_sunday_expected_number,
                         indy_sunday_headings, slack=SUNDAY_TIMES_SLACK)
#: The same Sundays' Prize Crossword page (gale_inbox.PRIZE), the plain cryptic with the Concise beside it: items of its
#: own, filed as `indysunday`. A number already held is the blog's or the publisher's and is not rewritten.
GALE_INDY_PRIZE = Paper("galeindyprize", "indysunday",
                        re.compile(r"GaleIndependentSundayPrize((?:19|20)\d\d)UKEnglish$"),
                        "Independent on Sunday Prize crossword No {:,}", indy_sunday_expected_number,
                        indy_prize_headings, slack=SUNDAY_TIMES_SLACK)
GALE_TLS = Paper("galetls", "tls", re.compile(r"GaleTLS((?:19|20)\d\d)UKEnglish$"), "TLS crossword No {:,}",
                 tls_expected_number, tls_headings, slack=TLS_SLACK)
#: The Nation's page scans (archive.org's pub_nation issues), one edition a dated issue under NationScans<year>
#: (tools/fetch_nation_scans.py): the crossword page laid out with white to its right (NATION_PAD), a grid that
#: is under half the page's width read as shaped_on's grid, and no text of archive.org's (whole-page OCR).
NATION = Paper("nationmag", "nation", re.compile(r"NationScans((?:19|20)\d\d)$"), "Nation crossword puzzle No {:,}",
               nation_expected_number, nation_headings, slack=NATION_SLACK)
#: The archive.org papers (coverage counts each series once, off these).
PAPERS = {p.key: p for p in (TIMES, FT, GUARDIAN, TELEGRAPH)}
#: Every --paper a run can read: each ledger's editions.
FILERS = {**PAPERS, GALE.key: GALE, GALE_INDEPENDENT.key: GALE_INDEPENDENT,
          GALE_SUNDAY_TIMES.key: GALE_SUNDAY_TIMES, GALE_TLS.key: GALE_TLS,
          GALE_SUNDAY_TELEGRAPH.key: GALE_SUNDAY_TELEGRAPH, GALE_INDY_SUNDAY.key: GALE_INDY_SUNDAY,
          GALE_INDY_PRIZE.key: GALE_INDY_PRIZE, NATION.key: NATION}
#: The papers of the same series in other items whose editions a run of
#: FILERS[key] reads too.
ALSO = {TIMES.key: (TIMES_1930,), TELEGRAPH.key: (GALE_TELEGRAPH,), FT.key: (GALE_FT,)}
#: {paper key: the series its puzzles file as} where that is not the series its Paper names. The Gale Independent
#: on Sunday pages hold the barred Beelzebub (12x12, its own numbering, which the Prize Crossword shares a week or
#: two apart): its puzzles file as `beelzebub`, the Prize as `indysunday` from the blog and the publisher's feed.
#: A Paper's own definition is part of its scan key, so the series is read here, outside what scan() reaches.
FILED_AS = {"galeindysunday": "beelzebub"}

#: IOS_PRIZE_ROUTE: whether the Gale Independent on Sunday page being read (per thread) is one whose heading is the Prize
#: Crossword's and whose number no held indysunday file holds: its puzzle files as the Prize (`indysunday`, the paper's own
#: series), not as the Beelzebub the other Gale pages hold.
_PRIZE_ROUTE = threading.local()


def filing_series(paper):
    """The series `paper`'s puzzles file as: held, looked up and written under (FILED_AS, else its own). A Gale
    Independent on Sunday page read under prize_route() files as the Prize Crossword (the paper's own series)."""
    if paper.key == GALE_INDY_SUNDAY.key and getattr(_PRIZE_ROUTE, "on", False):
        return paper.series
    return FILED_AS.get(paper.key, paper.series)


def paper_of_series(series):
    """The Paper whose puzzles file as `series` (the first of FILERS and ALSO's), or None for a series with no count."""
    for q in (*FILERS.values(), *(x for v in ALSO.values() for x in v)):
        if filing_series(q) == series:
            return q
    return None
