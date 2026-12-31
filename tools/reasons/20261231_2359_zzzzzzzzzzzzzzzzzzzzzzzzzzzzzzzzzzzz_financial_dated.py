"""gale_citation.another_puzzles_page in telegraph_titled: the Saturday "Financial Crossword" (unnumbered, another
puzzle) was numbered by its date and filed as the day's cryptic: telegraph-14182 (1971-07-17) and telegraph-14230
(1971-09-11), both since replaced with the numbered prize puzzle.
The cached scans of these two editions still name the refused leaf, "dated". They are scanned again, after which
1971-07-17 names leaf 21 (the page headed "PRIZE COMPETITION-No. 14,182"), not leaf 13."""
from fix_reasons import Reason

TEXT = "Telegraph scan that numbered the Financial Crossword's page by its date, scanned again for the numbered puzzle's page"
REREAD = "2026-12-31T21:00:00+00:00"  # hand-stamped past the push
#: edition: the leaf its old scan named.
EDITIONS = {
    "TheDailyTelegraph1971UKEnglish/1971-07-17_36139": 13,
    "TheDailyTelegraph1971UKEnglish/1971-09-11_36187": 20,
}


def _before(row):
    import file_archive_org_puzzles as fa
    return bool(row) and "inputs" in row and row.get("edition") in EDITIONS \
        and bool(fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not _before(row) or scan.get("failed"):
        return False
    if not any(p.get("leaf") == EDITIONS[row["edition"]] and p.get("titleReadBy") == ["dated"]
               for p in scan.get("puzzles") or ()):
        return False
    return row.get("scanKey") in fa.current_keys(fa.TELEGRAPH)


def due(row):
    return _before(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due, rescan=rescan)
