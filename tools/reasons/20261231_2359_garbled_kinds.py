"""GARBLED_KIND (fa.garbled_kind in fa.garbled_blank, and fa.cols_cut in fa.garbled_band; read-time, outside scan(): scan keys and
solution_key unchanged, checked with keys2.py on master and this tree).
Fault (Gale Telegraph 1930s-40s, the near-whole unfiled pages): GARBLED_LINE (the clue's own line band read again) took a page only
when every blank was a quoted flagged word ("'bk': not a word"). Cached verdicts of 396 Telegraph 1930-49 pages (last full read of each
edition): 100 have 1-3 blank lights and 10 of those were shaped for the reread; 17 more are blank only with the vote's "no other
reading has 'w'", bled()'s "holds a bracket it never pairs: '...'" or "starts mid-clue" (27 lights: 8 bracket, 7 lone word, 7 opening,
5 flagged word on pages that hold one of these) and never got it. Those reasons name a flaw in a clue the readers printed, the same kind
as the flagged word; the reread's gates (leads with the light's number, closes on a count that fills the light, passes unfit_held, reads
like the readers' line) are unchanged, so a refused reread leaves the blank as it was.
Also: garbled_band found no band where no reader's line opens on the light's number, the number standing inside a box joined across a
gutter; it now takes the line cols_cut (CROP_CUT) cuts there, and the band is the cut piece's width.
Rule (any paper whose page has its clue columns' lines, no year gate, no threshold): garbled_blank takes GARBLED_KIND's reasons too.
Due: a row read before the cutoff, no older specific reason, with an unfiled numbered verdict whose 1-3 blanks are all garbled_blank
and one is a GARBLED_KIND reason, or whose number stands inside a cached window's box (fa.lost_cut_due with garbled_blank)."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left blank with only clues the readers printed flawed (a lone word, an unpaired bracket, a lost opening, a flagged word), read again from the clue's own line band, the band cut at a number a joined box holds"
REREAD = "2026-12-14T14:17:00+00:00"  # land_batch stamps the push time


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    spec = importlib.util.spec_from_file_location("garbled_line_reason", Path(__file__).with_name("20261225_2359_garbled_line.py"))
    shape = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shape)  # GARBLED_LINE's own verdict test: numbered, 1-3 blanks, all garbled_blank
    series = fa.filing_series(fa.paper_of(Path(rel)))
    for v in row.get("verdicts") or ():
        if not shape.garbled_verdict(v, fa.garbled_blank) or fa.filed_state(series, v.get("number")) is not None:
            continue
        if any(fa.garbled_kind(why) for why in v["blank"].values()) or fa.lost_cut_due({"edition": rel, "verdicts": [v]}, fa.garbled_blank):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
