"""TELE_PRIZE_WHOLE (fa.tele_prize_whole_headings / fa.tele_prize_whole: telegraph_prize_headings' reader with the second line's
start loosened; read-time, outside scan(): scan keys and solution_key unchanged).
12-06 gap audit, class D (solution page on disk and scanned, no heading linked), Telegraph Saturday puzzles of 1986-99: the Monday
page (nine days on, or the Monday after) prints "PRIZE Solution Of" over "APRIL 24-No.20,920" and the cached whole-page words of
the host (crops titles/GaleTelegraph<year>UKEnglish_<day>_0_page.ch.json) hold both lines whole, the number exactly the puzzle's,
yet telegraph_prize_headings returned nothing: it takes the second line only if it starts no more than 10 px above the first line's
foot, and the Gale boxes are ~32 px tall, so the lines overlap by 12 px (3558-3590 against 3578). Measured on the cached words of
the 159 unanswered Saturday puzzles whose Monday page printed "PRIZE Solution" with no number read: telegraph_prize_headings
reads 27; the loosened reader 62 (+35: 20 of the 1980s, 42 of the 1990s in all). The other 97 are other shapes (the second line
not in the cached words, or read apart).
The grid is read from the heading's box and checked against the puzzle's blocks, lengths and crossings before an answer files.
Due: a Gale Telegraph scan under a current key with a title and no TELE_PRIZE_WHOLE stamp, of an edition that prints the solution
of a filed Saturday puzzle still lacking answers (solution_serving's lags), read before the cutoff; no older specific reason."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page printing the Saturday prize solution of an unanswered puzzle, its \"PRIZE Solution Of\" heading's second line read since"
REREAD = "2026-12-06T10:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

_MEMO = {}


def hosts():
    """{date} of the Telegraph editions that print the solution of a filed Saturday puzzle lacking answers (solution_serving)."""
    import solution_serving as ss
    days = ss.unanswered_days("telegraph")
    if _MEMO.get("days") is not days:
        sats = [d for d in days if d.weekday() == 5]  # only a Saturday's prize prints this heading
        _MEMO.update(days=days, hosts=set(ss.serving_counts("telegraph", sats)))
    return _MEMO["hosts"]


def rescan(row):
    import datetime

    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (str(row.get("edition") or "").startswith("GaleTelegraph") and "inputs" in row and not scan.get("failed")
            and scan.get("puzzles") and not scan.get(fa.TELE_PRIZE_WHOLE)):
        return False
    try:
        day = datetime.date.fromisoformat(str(scan.get("date")))
    except ValueError:
        return False
    return (row.get("scanKey") in fa.current_keys(fa.GALE_TELEGRAPH) and day in hosts()
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def due(row):
    import file_archive_org_puzzles as fa
    # An older, specific reason keeps the row and its rank.
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, solution=True, due=due, rescan=rescan)
