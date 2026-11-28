"""INDY_PLAIN_DEEP: a Gale Independent page whose Down list's third column stood under a box beside the grid, on a page whose
layout read a strip right of the grid, so the deep window never came (r318 cluster, 1996-2004: 1996-06-12 No 3012 read 23 of
28 clues, 15, 16, 18, 19, 20 and 23 down blank "no reading laid a clue on it").
Measured on the cached leaf's ink, not an image read: the solution box right of the grid made right_or_over() hand back a
strip beside the grid, so INDY_DEEP_OVER's window (tried only where no right strip and no overhang stand) was never added,
and the plain window, the one read after a poor layout, found overhang() None: the third column began 0.9 of the grid's
width under its foot (y 4664 of a grid ending 4277, 726 wide), beside the foot the band was clean. The plain window ended at
the grid's edge + 30 px and cut the column (x 925-1284) off.
Fix (read-time, _read_window's plain window; scan boxes and keys unchanged): general rule, no year gate, no fixed px: where
overhang() finds no third column under the grid and overhang_deep() (the same band test and column end, one grid-width
band lower) does, the plain window reads the three columns to that end. The plain window is read only after the layout's
read was poor and is kept only if _read_best scores it better, so a page that files is untouched by construction.
Due: a Gale Independent daily row with 4+ lights "no reading laid a clue on it", all down, read before the cutoff."""
from fix_reasons import Reason

TEXT = "Independent page whose Down list's third column stood lower under the grid than the plain window's band looked at, read from a window with it since"
REREAD = "2026-11-28T18:55:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or rel.startswith("GaleIndependentSunday") or "inputs" not in row:
        return False
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or not isinstance(blank, dict):
            continue
        lights = [k for k, why in blank.items() if "no reading laid a clue" in str(why)]
        if len(lights) >= 4 and all(k.endswith("-down") for k in lights):
            return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
