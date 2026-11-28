"""INDY_ALT_PARSED (fa.verdict_refused_blank, _read_best): a Gale Independent page whose layout window parsed nothing ("no
reading parses": every reader "no ACROSS and DOWN lists under the grid") while an alternate window did parse the clue columns,
poorly, was refused all the same.
2003-07-03 No 5213, traced: the layout's window refused; the plain window (the room under the grid) read 19 clues of the grid's
lights, score (1, -12) against the layout's (0, 0), but poor, so no window "settled" and the readers' pass handed the VLM pass
no window: it read the layout's window again, refused, and nothing was asked. The same shape stands in the 2002-03 and
2006-11 daily pages (2002-09-20, 2002-11-28, 2006-06-03, 2008-01-22, 2010-01-14, 2011-05-27: an alternate window with an
ACROSS and a DOWN heading and 25-30 counted clues beside a layout window that held article print).
Rule (read-time, no scan or key change): when the layout's window gave no puzzle at all, the best-scoring alternate window is the
page's reading and the window the VLM is shown first (the "_alt" the readers' pass hands on, as for SUB_HALVES), and is
kept as the page's window if it still scores above the layout's. A page whose layout window read anything is untouched.
Not fixed here (no window holds the clue columns; the print read is article or advert text, a Jigsaw's unnumbered clues, a
chess column): 2009-04-16, 2009-07-09, 2010-01-20/26, 2010-03-02, 2010-04-16, 2010-11-24/29, 2003-01-06, 2011-10-28, 2011-02-16.
Due: a Gale Independent daily row refused "no reading parses" with a reader's "no ACROSS and DOWN lists" among its unparsed
values, read before the cutoff, that the INDY_SIDE_HEAD and stray-starts rereads do not take."""
from fix_reasons import Reason, registered

TEXT = "Independent page whose layout window parsed nothing, the best alternate window that did parse read first by the VLM since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or rel.startswith("GaleIndependentSunday") or "inputs" not in row:
        return False
    if not any(v.get("refused") == "no reading parses"
               and any(str(u).startswith("no ACROSS and DOWN lists") for u in (v.get("unparsed") or {}).values())
               for v in row.get("verdicts") or ()):
        return False
    if registered()["20261128_2359_indy_stray_starts"].due(row) or registered()["20261128_2359_indy_side_head"].due(row):
        return False  # those rereads come first; a page they leave refused comes here after
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
