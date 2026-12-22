"""TELE_NUMBERED_MID_LIST (fa._read_best_windows, "numbered" alt; read-time only, scan keys and solution_key unchanged; Gale Telegraph pages whose
lists stand over the grid, mostly 1950-59).
Cause (12-22 census of the first reads since 12-21: 364 1950s lights "no reading laid a clue on it" with no line opening, 240 of them, 66%, on
pages whose cached window's leftmost clue column opens on a clue numbered above 2): the window is cut at the pinned title box's top, a clue line
(78-127 px under the heading on 16 of the 19 pages with 11 or more blanks; 1956-01-24: box top y 4083, window top 4003, heading "No. 9389 ACROSS"
at y 3521, lists to y 4408), so the lists' first clues, 270-600 px higher, were in no window. The window "numbered" (the lists from the cryptic's
heading down) is offered only where tele_title_under_quick holds, a measure on the coarse cached whole-page reads: false on 284 of the 313 lights
of those pages, though tele_numbered_found finds the heading on the 5 of 6 pages whose strips over the box are cached.
Rule (any paper with clues over its grid, any year): where that measure misses and the page's layout is not the title over its grid, the "numbered"
window is offered as the last alternate, and first of them (opens_mid_list) where every cached window that shows a clue column opens it above
clue 2: no window read yet starts at the lists' head. Kept only if it scores better (_read_best), its own heading search decides. The reader's
"ACKOSS" misreads are not mended: TELE_NUMBER_ACROSS and the heading words belong to the scan's titling, so a change there would move its keys.
Due: a row whose verdict is not complete, not refused, not read by a title-over-grid window, holds a light no reading laid a clue on, and whose
cached windows show a clue column and none opening on clue 1 or 2 (numbered_miss), read before REREAD."""
from fix_reasons import Reason

TEXT = "Telegraph page whose clue lists begin over the window read (the first clues in no window) read from the cryptic's numbered heading since"
REREAD = "2026-12-22T08:45:00+00:00"


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or "inputs" not in row:
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    d = fa.CACHE / rel
    return any(fa.numbered_miss(v, d) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
