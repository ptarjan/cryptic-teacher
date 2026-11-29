"""GATE_STEADY_ORDER (puzzle_integrity.check_new_date orders a write against Held.steady's neighbours, r326): a page whose write
the gate refused as "DATE dated D, not after/before <series>-<n>'s D2" because of one misnumbered stray file.
Cause: filed_number orders titles against Held.steady (LONE_ORDER_NEIGHBOUR drops a filed number far off both flank medians),
but the write gate counted every file on disk, so telegraph-18237 (filed 1984-09-26, really ~18257), telegraph-17834
(1983-06-10) and telegraph-13718 (1970-02-13) each refused the writes of the correct numbers around them (r326: 32 of the 37
DATE-refused rows; the other 5 are same-day neighbours that stay refused).
Fix: one function (fa.steady_held) serves both; the gate re-judges a would-be refusal against the steady neighbours only.
The stray file is neither rewritten nor deleted.
Due: a row whose last refusedWrite names one of those strays as the blocker (committed list; read before the cutoff)."""
import re

from fix_reasons import Reason

TEXT = "write refused for date order by a lone misnumbered stray file, now judged against the series' steady neighbours (Held.steady) as the filing is"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

#: The blockers Held.steady discards (r326 census, offline against the held puzzles).
STRAYS = frozenset({"telegraph-13718", "telegraph-17834", "telegraph-18237"})
BLOCKER = re.compile(r"DATE dated \S+, not (?:after|before) (\S+-\d+)'s ")


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        m = BLOCKER.search(str(v.get("refusedWrite") or ""))
        if m and m.group(1) in STRAYS:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
