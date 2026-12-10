"""GROW_EDGE (fa.grow_blank / grow_alts / window_grown, any paper; read-time only, no scan, solution or key moves).
Cause (45 unfiled Gale Telegraph 1930-58 pages, cached words of the window the lists were read from, 12-10): 87% of their blank
lights are "no reading laid a clue on it" and 71% sit in runs of 3 or more consecutive lights, whole stretches of a clue list. The
print of the window the lists were read from runs to its edge on 42 of the 45 pages (left edge 22, foot 21: a DOWN list read to the
window's foot, 1941-10-01 / 1941-02-25 / 1953-04-25; a first column's clue numbers lost to the left edge, 1930-12-17 and most of
1930-36), while a neighbouring column's clue number glued mid-line (the gutter cause) shows on about one blank light in ten.
Rule (general, measured on the window's own words): a page read with a light blank, a cached window of which holds print running to
its edge (no room for another character beside it, or another line under it), is read again from that window moved out at those
edges by its own measure (print height under, a clue number and its space left, a line's width right), a step further while it
still runs to an edge the page has room beyond; kept only if the best-window score is better, so a page cannot read worse.
Due (ledger row only, no file opened): a row read before the stamp whose verdict (not refused, not skipped) left 3 or more
consecutive-numbered lights of one direction blank for "no reading laid a clue on it", the shape the cause makes."""
import re

from fix_reasons import Reason

TEXT = "page with a run of clue lights no reading laid, its window's print cut at an edge, read since with the window grown there"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
LIGHT = re.compile(r"^(\d+)-(across|down)$")


def run_blank(blank):
    """Whether `blank` ({light: reason}) holds 3 consecutive numbers of one direction laid by no reading."""
    seen = {"across": set(), "down": set()}
    for light, why in blank.items():
        m = LIGHT.match(str(light))
        if m and str(why).startswith("no reading laid a clue on it"):
            seen[m.group(2)].add(int(m.group(1)))
    return any(n + 1 in nums and n + 2 in nums for nums in seen.values() for n in nums)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for v in row.get("verdicts") or ():
        if isinstance(v, dict) and not v.get("refused") and not v.get("skip") and isinstance(v.get("blank"), dict) \
                and run_blank(v["blank"]):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
