"""WEEKLY_RELOOK (fa.weekly_on, read-time): an archive.org Guardian Weekly page looked at (WEEKLY_LOOKED) before the puzzle it
reprints was filed. r326 census, TheGuardian "no verdict/no puzzle found": 87 open rows (r325: 69), 74 of them Guardian Weekly
("Guardian Supplement") pages and 13 daily pages. Tallied from the pages' own text (pages.json headings, djvu clue segments,
the ledger): 1 Weekly page matches a held puzzle today (1997-12-14, cryptic-21130: 24 of 28 clues, a filed Nov 25 daily; the
daily was filed after the page's look, so its reprintOf was never recorded); 39+2 Weeklies carry a cryptic heading and
clues that match no held puzzle, 27 of the 41 matching a daily page 13-22 days before by clue segments (0.25-0.80 of that
page's clue word pairs; noise <0.10) whose own read left a light blank (blank 1-3, "no reading parses") so the puzzle is not
held yet; 24 Weeklies print the Quick only (heading "Quick crossword no. N", one puzzle's enums, no cryptic heading), 6 more
no heading; 13 daily pages hold a Quick or a solution, no cryptic. A look is done once (WEEKLY_LOOKED), so a Weekly whose daily
is filed later by any other fix stays "no puzzle found" for ever, though weekly_on would now match it.
Fix: a Weekly row already looked at whose window (WEEKLY_REACH) holds a held puzzle written after the row was read is looked
at again (text only), and recorded reprintOf when that puzzle's clues are on the page; the match is weekly_on, the rule of the
first look. A page that matches nothing stays as it was. Memoised per (row, held listing).
Due: an archive.org Guardian row with no verdict, a stored scan (not failed) holding no puzzle, no reprintOf, weeklyLooked, a
current key, read before REREAD, a held puzzle in reach written after its readAt, and weekly_on on that puzzle true."""
from fix_reasons import Reason

TEXT = "archive.org Guardian Weekly page whose reprinted cryptic was filed after the page was looked at, looked at again since"
REREAD = "2026-11-29T10:05:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

_MEMO = {}


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(scan.get("item", "")).startswith("TheGuardian") and "inputs" in row and not row.get("verdicts")
            and not scan.get("failed") and not scan.get("puzzles") and scan.get(fa.WEEKLY_LOOKED)
            and not scan.get(fa.REPRINT_OF)):
        return False
    if row.get("scanKey") not in fa.current_keys(fa.GUARDIAN) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    rel = row.get("edition") or ""
    at = row.get("readAt")
    if not at or not rel:
        return False
    key = (rel, at, id(fa.held_dates(fa.GUARDIAN.series)))
    if key not in _MEMO:
        _MEMO.clear() if len(_MEMO) > 4000 else None
        _MEMO[key] = False
        try:
            day = fa.datetime.date.fromisoformat(str(scan.get("date")))
            fresh = fa.weekly_fresh(day, fa.scan_queue.when(at).timestamp())
            if fresh:
                d = fa.downloads.ARCHIVE_ORG / rel
                leaves = {p["leaf"] for p in fa.json.loads((d / "pages.json").read_text()).get("crossword_pages", ())}
                text = fa.leaf_lines(d / "djvu.xml.gz", leaves)
                _MEMO[key] = bool(text) and bool(fa.weekly_on(day, fa.weekly_pairs(text), fresh))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return _MEMO[key]


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
