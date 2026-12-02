"""HANG_BLANK (read-time alternate in file_archive_org_puzzles._read_best_windows; scan keys and solution_key unchanged): a
clue window cut at a gutter that runs through the numbers hanging left of its first print column loses that column's clue
numbers, and its clues lay on no light ("no reading laid a clue on it"), run into the clue before ("starts mid-clue", "holds a
clue number and text") or tear at the column head ("holds a bracket it never pairs": a wrapped "(two" / "words) (5, 4)").
HANG_ANY already reads the window moved left by the measured hang, but only for a page whose default read was poor
(crop_window.poor), and a page with one to three lights blank is not poor. 1940-10-07 No 3315: window from x 1635, its first
column's text at 1637 (numbers at about 1590), the second's numbers at 2081 over text at 2126: 9 across blank, 10 across
holding the tail of its count. r353: 109 of the 130 Gale Times 1930-49 rows held for blank lights show a hang in their cached
windows (hang_alts).
Rule (general, every Gale paper offered alternate windows: ALT_WINDOW_PAPERS): a default read with any light blank whose cached
windows measure a hang is read again from the hang windows, and one is kept only if it scores better than the default read
(crop_window.score); a page that reads whole is never read twice, and a filed page cannot read worse.
Due: a row of any such paper read before the cutoff with a verdict not refused, not skipped, with a blank light, its number
unfiled, whose cached windows measure a hang, and no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page with a light blank read again from the window moved left by the hang of numbers its first column lost, for every Gale paper"
REREAD = "2026-12-02T02:35:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(Path(rel))
    if not fa.alt_window_paper(paper) or fa.specific_fix_reason(row):
        return False
    series = fa.filing_series(paper)

    class _Dir:
        name = Path(rel).name

    for v in row.get("verdicts") or ():
        if v.get("refused") or v.get("skip") or v.get("number") is None or not v.get("blank"):
            continue
        if fa.filed_state(series, v.get("number")) is None and fa.hang_alts(_Dir, {"number": v.get("number")}):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
