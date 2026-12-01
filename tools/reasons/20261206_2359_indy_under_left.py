"""INDY_UNDER_LEFT (the "underleft" window, now also the Gale Independent's): a Gale Independent page refused "no reading parses" whose
grid stands at the left under a wide headline (locate_grid's side "left") with its clue columns BENEATH the grid (r340: 1994-02-17
No 2287: grid x 202-920, title x 215-2533, ACROSS at x 226 under the grid and DOWN at x 208 further down the same column, the second
column from x 593, a "Yesterday's solution" box and article text right of x 1000; the same shape 1994-02-18, -02-24, -03-10, -03-31,
-04-11). The layout read the strip left of the grid (x 0-187, no print: "no reading parses"); the INDY_SIDE_RIGHT window wants the
columns right of the grid and INDY_HEAD_LEFT/WIDE the headings left of it.
General rule (no year or paper gate beyond the Independent): after a poor default read, a page whose grid stands left of its title
and whose layout found no columns right of it is read as the page's ordinary under-grid layout (two columns from the grid's left
edge, ending at its right edge, so the solution box and article beside the columns are outside the window), the window FT_UNDER_LEFT
already tried for the Financial Times. Kept only if _read_best scores it better than the default read, so a page that files is
untouched. Read-time only: scan keys and solution_key (432a5818529a9b11) unchanged.
Offline (nothing filed, VLM off): 1994-02-17 0 -> 18 agreed of 32 lights, -02-18 23/28, -02-24 23/28, -03-31 21/28, -04-11 25/32,
-03-10 12/28, all previously "no reading parses".
Due: a Gale Independent daily row whose last verdict refused "no reading parses", read before the cutoff, no specific fix due."""
from fix_reasons import Reason

TEXT = "Independent page whose clue columns stood under a grid left of its title, read from the columns under the grid since"
REREAD = "2026-12-01T06:41:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or rel.startswith("GaleIndependentSunday") or "inputs" not in row:
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts or verdicts[-1].get("refused") != "no reading parses":
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
