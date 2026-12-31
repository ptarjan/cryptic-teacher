"""Gale's own title of a newspaper page ("cited" in an edition directory's sources-*.json) as a puzzle's number (CITED_TITLE).

Every Gale page tools/gale_fetch.py laid out was fetched for one article, and Gale's title of that article is a puzzle's heading on the
pages that hold one: "No. 10,386 across" (1940-69 Telegraph), "Crossword Puzzle No. 2,341" / "Daily Telegraph Crossword Puzzle No. 3,616"
(1930s), "Today's Crossword Puzzle. No. 1,022" (1920s; about 40% print no number), "F. T. Crossword Puzzle No. 1,206". Against 418 filed
Telegraph puzzles of 1949-84 the cited number is the filed one in 415; the other three are a misread digit (1982-07-01 cited 17,361 for
17,564; 1984-06-12 13,166 for 18,166) and the Financial Crossword (another puzzle, no number). So a citation is a strong source that one
misread digit can still spoil: it is vouched by the neighbouring issues' own numbers (the series runs one number an issue, Monday to Saturday,
a closed day or two apart), not by any anchored count of dates, which is 40-70 off in 1970 and far off before 1930.

Pure functions only (no OCR, no ledger): the parsing and the vouching are tested by tests/test_gale_citation.py.
"""
import bisect
import datetime
import re

#: The puzzle number in a citation: "No. 12,577 across", "Crossword Puzzle No. 2,341", "Puzzie No. 1.351" (a comma read as a point), "No. 7559".
#: A thousands group must have its three digits ("1,71", a digit lost, is no number) and no more figures may follow.
NUMBER = re.compile(r"\bn[o0]s?\.?\W{0,3}\s*(\d{1,3}(?:[,.]\d{3})+|\d{1,5})(?![\d,]|\.\d)", re.IGNORECASE)
#: A citation that names a crossword page at all; the others ("The First Crossword", "No. 10 Downing Street") number nothing.
CROSSWORD = re.compile(r"cr[o0]ss\s?w[o0]rd|puzz|a\s?cross", re.IGNORECASE)
#: Citations of other puzzles on the page or of another sequence: the Quick, a Concise, Mephisto, the FT's Financial crossword, a Christmas special.
#: The Telegraph Saturday "Children's Crossword Puzzle" (a plain puzzle with its own "Prize Competition No. 91" numbering, 1930-12-06) is one too.
OTHER = re.compile(r"quick|concise|mephisto|financial\W{0,3}cross|christmas|jumbo|eliminator|child", re.IGNORECASE)

#: The word a crossword's own title holds (CROSSWORD also takes "across" and "puzz", which body text is full of).
TITLE_WORD = re.compile(r"cr[o0]ss\s?w[o0]rd", re.IGNORECASE)
#: A printed title is shorter than this; a longer line is prose that mentions one.
TITLE_LEN = 40


def titled_apart(line):
    """Whether page line `line` is the title of a crossword OTHER bars, the Quick left out (it shares the cryptic's page):
    "FINANCIAL CROSSWORD"."""
    return (len(line) < TITLE_LEN and bool(TITLE_WORD.search(line))
            and any(m.group().lower() != "quick" for m in OTHER.finditer(line)))


def another_puzzles_page(lines, numbers):
    """Whether the page of text `lines` is another puzzle's: one of them is its title (titled_apart) and none prints any of
    `numbers`, those the date allows. For a page that would be numbered by its date alone (telegraph_titled: 1971-09-11 and
    07-17, the Saturday "Financial Crossword" filed as No. 14,230 and 14,182)."""
    printed = [re.compile(rf"(?<!\d){n // 1000}\W{{0,2}}{n % 1000:03d}(?!\d)") for n in numbers]
    return any(map(titled_apart, lines)) and not any(p.search(line) for p in printed for line in lines)


#: (date, the daily Telegraph's puzzle number that day): the corners of a
#: straight-line fit to the 14,549 numbered titles Gale gave for 1932-2000,
#: none of which is more than 10 off it (99.9% within 6).
TELEGRAPH_NUMBERS = tuple((datetime.date.fromisoformat(d).toordinal(), n) for d, n in (
    ("1932-02-12", 1980), ("1954-12-17", 9070), ("1955-03-25", 9152), ("1955-04-25", 9156),
    ("1958-10-13", 10233), ("1970-03-12", 13771), ("1971-11-11", 14278), ("1987-02-03", 18983),
    ("1989-07-20", 19750), ("2000-12-30", 23315)))
#: How far a bare number may be from the fit: about two weeks of puzzles.
NUMBER_TOLERANCE = 12
#: A title that is wholly a number, "No. 4,428": the Telegraph's 1939-86 cryptic
#: under half its clue heading. Also how other things are numbered, so it counts
#: only when the number is the date's (bare_puzzle).
BARE_NUMBER = re.compile(r"^\W*no\b\.?\s*(\d{1,2},?\d{3})\W*$", re.IGNORECASE)


def telegraph_number(day):
    """About the number of the daily Telegraph's puzzle of `day`, or None
    outside the years TELEGRAPH_NUMBERS covers."""
    x = day.toordinal()
    for (a, na), (b, nb) in zip(TELEGRAPH_NUMBERS, TELEGRAPH_NUMBERS[1:]):
        if a <= x <= b:
            return na + (nb - na) * (x - a) / (b - a)
    return None


def bare_puzzle(title, day):
    """Whether `title` is wholly the number of `day`'s Telegraph puzzle."""
    m = BARE_NUMBER.search(title)
    expected = m and day and telegraph_number(day)
    return bool(expected) and abs(int(m.group(1).replace(",", "")) - expected) <= NUMBER_TOLERANCE


def parse(text, day=None):
    """The one puzzle number citation `text` prints, else None (no number, two different numbers, or another puzzle's).
    `day`, a daily Telegraph (TGRH) page's date: a citation that is wholly "No. N" is its number when N is that date's (bare_puzzle)."""
    text = text or ""
    if day and bare_puzzle(text, day):
        return int(BARE_NUMBER.search(text).group(1).replace(",", ""))
    if not CROSSWORD.search(text) or OTHER.search(text):
        return None
    found = {int(re.sub(r"\D", "", m.group(1))) for m in NUMBER.finditer(text)}
    return found.pop() if len(found) == 1 else None


def telegraph_day(row):
    """The date of a sources row of a daily Telegraph page, else None (parse's `day`)."""
    if row.get("prod") != "TGRH" or not row.get("date"):
        return None
    day = datetime.date.fromisoformat(row["date"])
    return day if day.weekday() != 6 else None


def of_rows(rows):
    """(number or None, has_grid) for the page `rows` (the content of a sources-*.json) cite: the number every row with a grid agrees on,
    None where none or two disagree; has_grid whether any row says it holds a grid that is not cited as another puzzle's (OTHER: the
    Saturday "Financial Crossword"), which must never take the day's number from its neighbours."""
    nums, grid = set(), False
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict):
            continue
        if not row.get("grid", True) or OTHER.search(row.get("cited") or ""):
            continue
        grid = True
        n = parse(row.get("cited"), telegraph_day(row))
        if n is not None:
            nums.add(n)
    return (next(iter(nums)) if len(nums) == 1 else None), grid


def grid_rows(rows):
    """How many crosswords with a grid the page `rows` (a sources-*.json) cite, not counting another puzzle's (OTHER)."""
    return sum(1 for row in rows if isinstance(row, dict) and row.get("grid", True) and not OTHER.search(row.get("cited") or ""))


def another_puzzles_citation(rows):
    """Whether the page `rows` (a sources-*.json) cite is another puzzle's: a citation is OTHER's (the Quick left out: it shares
    the cryptic's page) and no crossword with a grid is left (grid_rows). A "Solution to No. N" printed on such a page is not
    that page's own number, so N + 1 must not title it."""
    cited = [str(row.get("cited") or "") for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    return grid_rows(rows or []) == 0 and any(m.group().lower() != "quick" for c in cited for m in OTHER.finditer(c))


def names_no_puzzle(rows):
    """Whether the page `rows` (a sources-*.json) cite no crossword to read: some citation, none of them a crossword with a grid (grid_rows
    0: Gale's "grid" false, or another puzzle's, the Children's) and none a numbered one ("Crossword Puzzle No. 2,109" under a wrong
    "grid": false is a puzzle's). The page is a crossword article, a letter or a book advertisement, or the Saturday Children's puzzle.
    12-19: 43 of the 72 empty-scan first reads of Gale Telegraph 1930s were such pages, 0 of 724 filed ones (0 of 529 Telegraph pages
    sampled from all years; 1 of 1,500 pages of every Gale paper)."""
    cited = [row for row in rows if isinstance(row, dict) and row.get("cited")] if isinstance(rows, list) else []
    return bool(cited) and grid_rows(rows) == 0 and all(parse(row.get("cited"), telegraph_day(row)) is None for row in cited)


#: The fixed day issues are counted from (any: only differences count).
EPOCH = datetime.date(1920, 1, 5)


def issue_index(day):
    """How many issues (six a week, none on Sunday) stand between EPOCH and `day`."""
    weeks, rest = divmod((day - EPOCH).days, 7)
    return weeks * 6 + sum((EPOCH + datetime.timedelta(days=i)).weekday() != 6 for i in range(1, rest + 1))


def offset(number, day):
    """The number less the issues counted to `day`: steady along a run of one number an issue, one lower after each closed day."""
    return number - issue_index(day)


#: How many closed days (an issue the count has and the paper had not: Christmas Day, Good Friday) lie among the few neighbours either side
#: a citation is weighed by: the offsets of neighbours may differ by this much, in date order, from the vouched number's.
CLOSED_DAYS = 2
#: How many neighbours must agree with a citation, and outnumber those that do not, for it to be vouched.
VOUCH_MIN = 2


def agrees(number, day, near_day, near_number):
    """Whether the neighbour (near_day, near_number) is in step with No `number` of `day`: its offset, in date order, no more than
    CLOSED_DAYS from the number's (a later issue's offset is the same or lower, an earlier one's the same or higher)."""
    step = offset(near_number, near_day) - offset(number, day)
    return 0 <= step <= CLOSED_DAYS if near_day < day else -CLOSED_DAYS <= step <= 0


def vouched(number, day, near):
    """Whether citation `number` for `day` is vouched by `near`, [(day, number)] of the other issues round it (their citations, the filed
    puzzles' numbers): at least VOUCH_MIN of them in step with it (agrees) and more than those not."""
    near = [(d, n) for d, n in near if d != day and d.weekday() != 6]
    ok = sum(1 for d, n in near if agrees(number, day, d, n))
    return ok >= VOUCH_MIN and ok > len(near) - ok


def pinned(day, near):
    """The number `day`'s issue must have when its neighbours pin it, else None: the nearest issue before and the nearest after (of `near`)
    stand at the same offset, no closed day or skipped number between them, and one more neighbour (VOUCH_MIN) stands there too."""
    near = sorted((d, n) for d, n in near if d != day and d.weekday() != 6)
    before = [(d, offset(n, d)) for d, n in near if d < day]
    after = [(d, offset(n, d)) for d, n in near if d > day]
    if not before or not after or before[-1][1] != after[0][1]:
        return None
    off = before[-1][1]
    if sum(1 for _, o in before + after if o == off) < VOUCH_MIN + 1:
        return None
    return off + issue_index(day)


#: How many filed puzzles each side of an issue must count exactly (bracketed): the pair nearest it, and the pair beyond each.
BRACKET_EACH_SIDE = 2


def counts(pub, first, second):
    """Whether the issues in `pub` (sorted days) standing in (first day, second day] number as many as the numbers of the filed puzzles
    `first` and `second`, (day, number), differ by: no number skipped or repeated between them."""
    return bisect.bisect_right(pub, second[0]) - bisect.bisect_right(pub, first[0]) == second[1] - first[1] > 0


def bracketed(day, filed, pub):
    """The number `day`'s issue must have when the filed puzzles either side of it count it exactly, else None. `filed` is [(day, number)]
    of the series' filed puzzles (sorted), `pub` the sorted days an issue exists (the paper's editions held and the filed days), `day` among them.
    The nearest filed puzzle before and the nearest after bracket it when the issues standing in (before, after] number as many as the
    numbers differ, and the filed pair before them and the pair after them count likewise (BRACKET_EACH_SIDE: one misfiled neighbour, or an
    edition not held among two filed days, shows as a pair that does not count): no number was skipped or repeated, so each issue between
    has one possible number, counted from the earlier. No tolerance, no calendar: a closed day the editions do not hold breaks the count."""
    at = bisect.bisect_left(pub, day)
    if at == len(pub) or pub[at] != day:
        return None
    i, j = bisect.bisect_left(filed, (day,)), bisect.bisect_right(filed, (day, float("inf")))
    if i != j:
        return None
    before, after = filed[max(0, i - BRACKET_EACH_SIDE):i], filed[j:j + BRACKET_EACH_SIDE]
    if len(before) < BRACKET_EACH_SIDE or len(after) < BRACKET_EACH_SIDE:
        return None
    chain = before + after
    if not all(counts(pub, x, y) for x, y in zip(chain, chain[1:])):
        return None
    return before[-1][1] + bisect.bisect_right(pub, day) - bisect.bisect_right(pub, before[-1][0])


def settled(day, cited, near, filed=None, pub=None):
    """(number, how) a page of `day` is, or (None, why): the number its neighbours pin ("pinned"; it overrules a citation they contradict,
    the misread digit), else the citation they vouch ("vouched"), else, with `filed` and `pub` (bracketed), the number the filed puzzles
    either side count to ("bracketed"): a citation that names another number refuses the page ("contradicted")."""
    pin = pinned(day, near)
    if pin is not None:
        return pin, "pinned"
    if cited is not None and vouched(cited, day, near):
        return cited, "vouched"
    counted = bracketed(day, filed, pub) if filed is not None and pub is not None else None
    if counted is not None:
        return (counted, "bracketed") if cited in (None, counted) else (None, "contradicted")
    return None, "unvouched" if cited is not None else "no number"


#: {paper key: (cited numbers equal to the number the paper's puzzles file as, of how many compared)}: the measured trust in a paper's
#: citations. galetelegraph: 415 of 418 filed puzzles 1949-84 (r372; the 3 are two misread digits and the Financial Crossword); galeft: 39
#: of 39 pages of a 40-page sample 1966-79 whose citation could be set against the number their neighbours' citations pin (the 40th had
#: none). The Independent's citations ("The Independent Crossword", 0 of 120 sampled) carry no number: no row. The Sunday Times's 1972-74
#: ones are one off: its own rule (file_archive_org_puzzles.gale_cited_number) stands, no row.
TRUST = {"galetelegraph": (415, 418), "galeft": (39, 39)}
#: The share of its compared citations a paper's must agree for them to title its pages.
TRUST_MIN = 0.95
