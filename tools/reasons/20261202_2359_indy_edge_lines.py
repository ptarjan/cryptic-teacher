"""INDY_EDGE_LINES (fa.EDGE_SLACK in columns(), the "thirdtop" window): a Gale Independent page with one to three lights left blank,
"no reading laid a clue on it", their clue lines dropped by the column cut though the OCR had read them (r336: 215 rows, ~130 of them
1995-2004 pages whose first DOWN clues, 2-7 down, stood blank).
Shapes traced offline: (1) right-edge overshoot, 2001-03-29: 5 down's line box ends x 1286, the window's edge is x 1285, and the test
w[2] <= right dropped the line, leaving the bare "5" (another reader boxed it at 1283; 2003-02-13, 1997-03-24 and 2003-08-26 overshoot
by 8-12 px); (2) the third column starting above the plain window's top, 2003-06-17: it begins at y 4193 beside the grid's foot (grid
y1 4250), so 6 down was cut off; INDY_THIRD_TOP already reached up such a column, but only for 2004 and 2010-13.
General rules (no year gate): (1) a line that STARTS inside a window may end past the window's right edge by EDGE_SLACK (half) of the
page's median line height, so box jitter does not drop it; (2) after a poor default read, an extra window "thirdtop" (the plain
window's overhang with indy_third_window's third column reaching up its chain of lines) is tried in any year and kept only if it
scores better (_read_best, as "deepover" and "plain"); the 2004 and 2010-13 pages read it by default as before.
Read-time only: scan keys and solution_key (432a5818529a9b11) unchanged (r180 keys2.py, same output as HEAD~1).
Due: a Gale Independent (daily) row whose last verdict has one to three blank lights, one "no reading laid a clue on it", read before
the push, no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale Independent page with lights left blank for clue lines the column cut dropped (box past the window's edge, third column over its top), read since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not (fa.GALE_INDEPENDENT.item.match(rel.split("/")[0]) and "inputs" in row and row.get("verdicts")):
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    v = row["verdicts"][-1]
    blank = v.get("blank")
    if not isinstance(blank, dict) or v.get("refused") or not 1 <= len(blank) <= 3:
        return False
    return any("no reading laid a clue" in str(why) for why in blank.values())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
