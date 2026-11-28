"""SUNDAY_STAGGER (fa.sunday_times_stagger): a Gale Sunday Times page whose cryptic grid stands right of its title banner, the two clue
columns left of the grid under the banner (the DOWN column's head inside the banner band, so the lead window that began at the banner's
foot lost its first clues) with a second puzzle (Mephisto) stacked under the grid, the lead window running on through that puzzle's lists
("16 of 54 counted clues lie on the grid", r320: 12 rows 1983-04 to 1983-10, the caption-title variants not changed).
Rule (measured geometry only, no year gate): the columns are the two groups of numbered lines left of the grid (at least
SUNDAY_PAIR_LINES each, 0.2 grids' widths apart), read from the banner's top down to the first ACROSS heading under the grid's foot;
no such heading or groups: no change. Read time, scan boxes and keys unchanged.
Due: the editions of tools/data/sunday_stagger.json (the r320 rows whose cached windows give both groups), read before the cutoff."""
import json
from pathlib import Path
from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose clue columns stand under its banner left of its grid with a second puzzle under the grid, read to that puzzle's ACROSS heading since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleSundayTimes") or "inputs" not in row:
        return False
    names = json.loads((Path(__file__).resolve().parent.parent / "data" / "sunday_stagger.json").read_text())
    if rel not in names:
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
