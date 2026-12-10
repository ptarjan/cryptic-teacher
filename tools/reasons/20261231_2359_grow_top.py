"""GROW_TOP (fa.window_touch / window_grown "T", any paper; read-time only, no scan, solution or key moves).
Cause (88 Gale Telegraph 1930-59 first reads left with blank lights, 12-10; cached words of the window the lists were read from): the
window's top is the title box's foot, and a title box that sits low (the scan's "across heading beside a ruled lattice block" on
1958-09-27 lay 700 px under the real heading) cuts the lists at their top. Print runs to the window's top edge (no room for another
line over it) on 71 of the 88 pages, and the blank lights are the first numbers of both lists (across 1 9 10 11 12 13 .., down 2 3 4 5
6 7 8 ..: the lists' heads over the window); on the 1958-09-27 crop the lists start 700 px over the window.
GROW_EDGE moved only the left, right and foot edges, so 1960s pages read after it still ended 9-22 blank (1963-08-27, -10-11).
Rule (general, the window's own words): window_touch names the top edge when the print has no room for another line over it, and
window_grown moves it up by the print's height (as the foot goes down), a step further while it still touches with page beyond;
kept only if the best-window score is better, so a page cannot read worse.
Due (ledger row only, no file opened): a row read before the stamp whose verdict (not refused, not skipped) left 3 or more
consecutive-numbered lights of one direction blank for "no reading laid a clue on it"."""
import re

from fix_reasons import Reason

TEXT = "page with a run of clue lights no reading laid, its window's print cut at the top, read since with the window grown there"
REREAD = "2026-12-10T20:00:00+00:00"  # placeholder land_batch.sh stamps with the push time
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
