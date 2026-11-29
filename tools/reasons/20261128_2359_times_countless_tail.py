"""TIMES_COUNTLESS_TAIL (fa.countless_tail, read-time): a Gale Times page unfiled for one or two lights "no reading laid a
clue on it" whose clue line opens on its number but has no count closing it (the last clue of a list before the next
heading, its count lost; r324: 112 of 189 blank lights in the 128 GaleTimes 1930-34 rows with 1-3 blanks).
Cause: a clue is laid only when a count closes it, so a count-less tail is never laid, though every reader prints its words.
Fix: a lenient pass, tried only for a light the strict votes left blank. It lays the clue line opening on that light's
number, to the next clue number, with the count the grid's light length, when the light is the only unlaid one of its
direction, its number names no light of the other direction, two readings spell the same words (8+ letters) and no laid
light holds them. A page that reads whole is untouched.
Due: a Gale Times row with a verdict blank "no reading laid a clue on it" (no other kind of blank, at most 3 lights),
read before REREAD; a row an older, specific reason makes due keeps it."""
from fix_reasons import Reason

TEXT = "Gale Times page with a light no reading laid, its clue line open on its number with no count, laid from two agreeing readings since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if fa.paper_of(rel).key != "gale" or not rel.startswith("GaleTimes") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if isinstance(blank, dict) and 0 < len(blank) <= 3 and not v.get("complete") and not v.get("refused") \
                and all("no reading laid a clue" in str(w) for w in blank.values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
