"""HEAD_OVER (fa.HEAD_OVER, fa.head_over; the alternate windows "heads", "titleheads", "titlequartersheads"): a list heading centred over the two
columns its list runs through is kept in the first of them.
Cause, Telegraph 1932-36 first reads (the 20 pages with a light "no reading laid a clue on it", 177 lights): columns() takes a word by its left edge and
drops one whose box ends past the column's right edge, and a heading centred over two columns does (1932-10-17: ACROSS x 2241-2310 over the gutter at
2275, DOWN x 2632-2690 over the one at 2660, every reader). en5's list then had no heading to parse by ("no ACROSS and DOWN lists under the grid"), so the
vote had ch alone and 12 of the page's lights stood blank though both readers had read their numbers and words; 1936-11-26's lists "do not parse:
cannot find a clue number" the same way (22 lights, none agreed before). Where the list parses headless, a kept heading can parse worse (a heading over a
first line no reader gave: 1932-10-12, -15, 1934-10-26, -30 lost 8-20 agreed lights in a replay), so the kept-heading window is only an alternate,
read after the same window read poor and kept only if _read_best scores it better.
Rule (any paper, measured on the box, no year or paper gate): a box that is a list heading (clue_text.heading_of) and starts in a clue column stays in
it though it ends past the column's edge; the title-over-grid windows are offered with and without it, and any other layout when a reader's heading box
stands across a gutter between its windows.
Replay on cached words (columns(), parse and lay_loose on the three readers, the page's own window; a light counts when two readers lay it): the 20
pages' 177 blank lights: 39 lights newly laid by two readers, on 4 pages (1932-10-17 12, 1932-10-24 1, 1934-10-22 4, 1936-11-26 22), 1 light's text
changed (1932-10-24), none lost with the window kept only if it agrees more lights; 28 already-whole pages of Gale Times, Telegraph, FT and
Independent 1946-2015: 0 lights filled or changed (12 of them reproduced a whole page in the replay).
Due: any paper's page read before the cutoff, last verdict not refused, unfiled, with a blank light "no reading laid a clue on it" and a reader whose
list did not parse for want of lists or a clue number (the ledger's "unparsed"); the live result decides how many of them follow."""
import functools

from fix_reasons import Reason

TEXT = "page unfiled with lights no reading laid a clue on and a reader whose lists did not parse, its columns read again with a heading centred over two columns kept"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
SHAPES = ("no ACROSS and DOWN lists", "across clues do not parse: cannot find a clue number", "down clues do not parse: cannot find a clue number")


@functools.lru_cache(maxsize=None)
def _fa():
    import file_archive_org_puzzles as fa
    return fa


def due(row):
    if "inputs" not in (row or {}):
        return False
    fa = _fa()
    if fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    if not any("no reading laid a clue" in str(w) for w in blank.values()):
        return False
    unparsed = v.get("unparsed") if isinstance(v.get("unparsed"), dict) else {}
    return any(str(why).startswith(SHAPES) for why in unparsed.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
