"""TITLE_DAY and SAME_DAY_COUNT (fa._filed_number: title_day, the same-day guard; read-time, outside scan(): no scan or
solution key moves): a page whose title and own solution heading agree on a number no filed puzzle holds files under the one
issue day its filed neighbours either side leave that number (not its edition's date, which may be another day's page), and a
page never files as the count of a day another page already holds that number for.
Fault: Gale's 1935 directories 05-14, 05-25 and 05-27 hold the pages of 05-25 (No. 1,648), 05-27 (1,649) and 05-14 (1,638):
05-27's page was filed as 1,649 (now moved to times-1638), 05-25's refused "already filed for 05-27", 05-14's refused out of date
order. 1,647 (05-24) and 1,650 (05-28) leave 05-25 for 1,648 and 05-27 for 1,649. A page one digit off the count of a day that
other page holds would otherwise file a second 1,638.
Due: the editions holding the measured pages: 1935-05-14 (1648), 1935-05-25 (1649), the real ftcryptic-3703 (1978-06-27 #27595,
whose file went with its renumbering to ftcryptic-3729), and the pages carrying the solutions of the renumbered files
(times-1638's heading on 1935-05-15, ftcryptic-3729's on 1978-07-28 #27622)."""
from fix_reasons import Reason

TEXT = "page filed or refused by its edition's date though its title and solution heading name a number whose day the filed neighbours fix, read again"
REREAD = "2026-12-05T06:35:00+00:00"
EDITIONS = frozenset({"GaleTimes1935UKEnglish/1935-05-14", "GaleTimes1935UKEnglish/1935-05-25",
                      "FinancialTimes1978UKEnglish/1978-06-27_27595", "GaleTimes1935UKEnglish/1935-05-15",
                      "FinancialTimes1978UKEnglish/1978-07-28_27622"})


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or row.get("edition") not in EDITIONS \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return True


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
