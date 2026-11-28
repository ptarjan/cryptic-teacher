"""FT_THREE_COLUMNS (fa.ft_three_columns): a Gale FT page whose window holds three print columns of clues read as two (r319 clusters
"blanks(4+)" 89 rows and "blanks(2-3)" 55 rows, "no reading laid a clue on it").
Shape tally of the 144 rows by where each blank light's clue line went (cached reader text and boxes, none due or planned): 87 have
no third-column read at all (the window already reaches past two columns or the layout is another one), 54 a third-column read with
no rising numbered lines (the grid's solution letters, a masthead), 3 a third column dropped for one stray number-like line
(2004-11-26: "a 50 by member before run" among 19, 20, 21, 23: left open, ft_third_numbered wants every number rising), and in the 87
and the 54 together 13 windows that hold THREE evenly pitched print columns (clue numbers at x 1029, 1427 and 1812 of 2004-12-15
No 11713, pitch 385-398, the window to 2180): right_gutter's single gutter (x 1411) left its second window two columns, their rows
read across ("27 Cream that's low in food" and "20 Besmirched celebrity with" on one row, the neighbour column's lines spliced into
the list), so 2-down and 20-26 down were laid by no reading, and ft_third_column found no room right of the window.
Fix (read-time, _read_puzzle; scan boxes and keys unchanged): where the window's clue numbers (INDY_COLUMN_MIN starts or more, over
every reading) stand in exactly three evenly pitched print columns, the old gutter between the first and third and the third whole in
the window (FT_THREE_FIT of a pitch past its head), the gutters go between the columns and the third is read as a window of its own
(indy_columns, whose measures are pitches and line heights). It is the window AFTER the layout's ("threecols", first of the alternatives
_read_best tries when the default read is poor, kept only if it scores better), so a page that files is untouched. A first version that
replaced the default read broke a filed 1982 page and 2004-09-22 / 10-29 (third column cut by the window's edge): both are why the
alternative and the fit test. Offline (default vs fix on): 2004-01-02 (16 blank), 2001-11-07 (4), 2001-11-21 (clues 33 on 32 lights)
whole; 2004-12-15 9 blank to 0; 2004-12-23 2 to 3 blank with 3 more clues; the rest unchanged.
Due: a Gale FT row read before the cutoff with a down or across light no reading laid whose cached line readings hold three evenly
pitched columns of clue numbers."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page whose window holds three print columns of clues, the gutters set between them and read since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def three(words, box):
    """Whether `words` (a window's (x0, y0, x1, y1, text) boxes, `box` its crop) hold three evenly pitched columns of clue numbers, the third whole in it."""
    import file_archive_org_puzzles as fa
    heads = [g[len(g) // 2] for g in fa.indy_starts(words, box[0], box[2], box[1], box[3], texty=True) if len(g) >= fa.INDY_COLUMN_MIN]
    return len(heads) == 3 and fa.pitch_even(heads) and box[2] - heads[2] >= fa.FT_THREE_FIT * (heads[2] - heads[1])


def due(row):
    import glob
    import json
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        if not any("no reading laid" in str(w) for w in (v.get("blank") or {}).values()):
            continue
        words, box = [], None
        for f in glob.glob(str(fa.CROPS / "rapid" / f"{rel.split('/')[-1]}_{v.get('number')}.*.json")):
            if f.endswith(".third.json") or ".times" in f:
                continue
            try:
                d = json.load(open(f))
                box = d["box"]
                words += [tuple(w) for w in d["words"]]
            except (OSError, ValueError, KeyError):
                continue
        if box and three(words, box):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
