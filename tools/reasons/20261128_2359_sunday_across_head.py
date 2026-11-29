"""SUNDAY_ACROSS_HEAD (reread of SUNDAY_ABOVE_ANY's read-time window; no reader code changes): r328 cluster, Gale Sunday Telegraph
"blanks(4+): no reading laid a clue on it" (75 open; 1990-94 20, 1980-84 17, 1975-79 9, 1995-99 8). Shape tally by verdict: 20 of
the 20 1990 rows have 9-11 ACROSS lights "no reading laid" and no DOWN one (the DOWN list read whole: 21 clues of 32 lights), the
rest of the cluster has 1-4 lights blank of either direction (a handful of lights, no common shape).
Cause: the ACROSS list starts over the grid's title, outside the first clue window. SUNDAY_ABOVE_ANY (84d18eed550) lifted its year gate
and reads such a page from its own ACROSS heading; offline at HEAD every 1990 row reads whole (1990-02-11 21 -> 32 clues, 0 blank;
1990-01-07 19 -> 28, 1990-03-11 22 -> 31 ...). Those rows were never made due: SUNDAY_ABOVE_ANY's due() judged the cached first
window's head (window_head), and that cache had been overwritten by later reads of the fixed code (head 1), so the rows read
before the fix stayed unplanned.
Due (verdict only, no cache, no year gate): a Gale Sunday Telegraph row (before SUNDAY_SIDES_END) read before SUNDAY_ABOVE_ANY's
push minute, a verdict not refused or complete with at least 4 ACROSS lights "no reading laid a clue on it", a quarter of the
page's lights or more, and no more than half as many DOWN ones (the list that failed is the ACROSS one; measured: 20 1990 rows due,
the 1962-85 rows with 4-8 blank ACROSS lights under a quarter of the lights not). A filed page is untouched: the reread only replaces on a better read."""
from fix_reasons import Reason

TEXT = "Gale Sunday Telegraph page whose ACROSS list was left unread (the DOWN list read) reread with its ACROSS heading sought over the grid since"
REREAD = "2026-11-29T11:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
ABOVE_ANY = "2026-11-28T10:22:00+00:00"  # SUNDAY_ABOVE_ANY's push minute: a row read after it has had the window


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if fa.paper_of(fa.Path(rel)).key != fa.GALE_SUNDAY_TELEGRAPH.key or "inputs" not in row \
            or rel.split("/")[-1][:4] >= fa.SUNDAY_SIDES_END \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(ABOVE_ANY)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or v.get("complete") or not isinstance(blank, dict):
            continue
        lost = [k for k, why in blank.items() if str(why).startswith("no reading laid a clue on it")]
        across = sum(1 for k in lost if k.endswith("-across"))
        if across >= 4 and 2 * (len(lost) - across) <= across and 4 * across >= int(v.get("lights") or 0):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
