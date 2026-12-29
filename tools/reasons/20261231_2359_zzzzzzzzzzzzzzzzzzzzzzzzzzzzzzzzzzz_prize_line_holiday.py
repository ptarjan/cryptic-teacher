"""PRIZE_LINE_HOLIDAY (fa_titles.tele_prize_line_numbers, outside scan(): no scan key moves; 12-29, telegraph-13086 had no ledger
row). The prize line's number counts six issues a week (issues_between), so across a day of no issue (25 and 26 December, Good
Friday) it came out too high: 1967-12-27 titled 13088 for the 13086 its heading prints, 1966-12-28 12779 for 12777, 1966-04-11
12556 for 12555. Such a line now stands for nothing and the page's numbered heading (tele_across_titled) titles it.
Due: a Gale Telegraph row titled by the prize line within two weeks after a day of no issue: scanned again, then read."""
import datetime

from fix_reasons import Reason

TEXT = "Gale Telegraph page numbered too high by the prize line across a holiday, not counting it since"
REREAD = "2026-12-29T12:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import fa_titles
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not str(scan.get("item", "")).startswith("GaleTelegraph"):
        return False
    if not any("prizeline" in (p.get("titleReadBy") or ()) for p in scan.get("puzzles") or ()):
        return False
    try:
        day = datetime.date.fromisoformat(str(row.get("edition", "")).rsplit("/", 1)[-1][:10])
    except ValueError:
        return False
    return fa_titles.no_paper_between(day - datetime.timedelta(days=14), day) \\
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
