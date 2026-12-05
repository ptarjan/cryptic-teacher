"""BARRED_MIRROR_COUNT (ios_barred.confirmed_bars): a barred grid's bar read thin that the print counts.
Cause, Beelzebub 865 (13 across, 27 across) and 135 (14 across RUBATO, 31 across ASTERN): the clue lists print (6), the filed light
ran 7 cells. Bars are set as 180-degree mirror pairs and a pair thick on both sides is a bar; 865's pair read thick one side, thin the
other (the paper printed one rule thin; the solution grid of 2006-10-01 shows RECEPT, then a bar), 135's thin on both. Neither was a bar,
so the lights ran on past the printed counts, and the filed count was the grid's length (the print's dropped).
Rule (general, no paper or year gate; any page whose grid is read by ios_barred with clue lists): a bar-less pair is a bar when the
clue listed at each of its two mirror sides names exactly the length of one of the two pieces the bar cuts that light to, and the lights then
lie on the lists better (agreement). One misread count ("(0)" for 10, a neighbour's number) has no mirror clue saying the same, so it
changes nothing. Where the print fits several cuts the pair whose rules read thickest wins. Read-time only, the rest of fit_rows as it was.
Due: the Gale Independent on Sunday editions of tools/data/barred_mirror_editions.json (the puzzles whose two readers' counts disagree with
the filed light), read before the cutoff; the live result decides whether the other Beelzebubs follow."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Independent on Sunday Beelzebub whose printed clue counts name a bar its grid read thin, read since with the mirror-confirmed bars"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "barred_mirror_editions.json"


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if rel not in set(json.loads(EDITIONS.read_text())) or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("wrote") or v.get("unfiled") for v in row.get("verdicts", ()))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
