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
import datetime
import re

#: The puzzle number in a citation: "No. 12,577 across", "Crossword Puzzle No. 2,341", "Puzzie No. 1.351" (a comma read as a point), "No. 7559".
#: A thousands group must have its three digits ("1,71", a digit lost, is no number) and no more figures may follow.
NUMBER = re.compile(r"\bn[o0]s?\.?\W{0,3}\s*(\d{1,3}(?:[,.]\d{3})+|\d{1,5})(?![\d,]|\.\d)", re.IGNORECASE)
#: A citation that names a crossword page at all; the others ("The First Crossword", "No. 10 Downing Street") number nothing.
CROSSWORD = re.compile(r"cr[o0]ss\s?w[o0]rd|puzz|a\s?cross", re.IGNORECASE)
#: Citations of other puzzles on the page or of another sequence: the Quick, a Concise, Mephisto, the FT's Financial crossword, a Christmas special.
OTHER = re.compile(r"quick|concise|mephisto|financial\W{0,3}cross|christmas|jumbo|eliminator", re.IGNORECASE)


def parse(text):
    """The one puzzle number citation `text` prints, else None (no number, two different numbers, or another puzzle's)."""
    text = text or ""
    if not CROSSWORD.search(text) or OTHER.search(text):
        return None
    found = {int(re.sub(r"\D", "", m.group(1))) for m in NUMBER.finditer(text)}
    return found.pop() if len(found) == 1 else None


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
        n = parse(row.get("cited"))
        if n is not None:
            nums.add(n)
    return (next(iter(nums)) if len(nums) == 1 else None), grid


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


def settled(day, cited, near):
    """(number, how) a page of `day` is, or (None, why): the number its neighbours pin ("pinned"; it overrules a citation they contradict,
    the misread digit), else the citation they vouch ("vouched")."""
    pin = pinned(day, near)
    if pin is not None:
        return pin, "pinned"
    if cited is not None and vouched(cited, day, near):
        return cited, "vouched"
    return None, "unvouched" if cited is not None else "no number"


#: {paper key: (cited numbers equal to the number the paper's puzzles file as, of how many compared)}: the measured trust in a paper's
#: citations. galetelegraph: 415 of 418 filed puzzles 1949-84 (r372; the 3 are two misread digits and the Financial Crossword); galeft: 39
#: of 39 pages of a 40-page sample 1966-79 whose citation could be set against the number their neighbours' citations pin (the 40th had
#: none). The Independent's citations ("The Independent Crossword", 0 of 120 sampled) carry no number: no row. The Sunday Times's 1972-74
#: ones are one off: its own rule (file_archive_org_puzzles.gale_cited_number) stands, no row.
TRUST = {"galetelegraph": (415, 418), "galeft": (39, 39)}
#: The share of its compared citations a paper's must agree for them to title its pages.
TRUST_MIN = 0.95
