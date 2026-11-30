"""LINKED_HEAD (fa.lay_loose LINKED_RUNS, read-time; r336 GaleTimes 1930-49 cluster "blanks: no reading laid a clue on it"):
a Gale Times page whose one linked clue lost its comma ("12 14 Alfred's company goes short in the open (8)" over 12 and 14
across, 4 + 4 letters) was filed with ONE light blank: the clue's head carried a count its light does not hold
("12-across: the enumeration reads as ['8'], the grid holds 4 letters") and its tail light "no reading laid a clue on it".
LINKED_RUNS (20261201) lays exactly this run as one linked clue, but its due() wanted two or more blank lights of one
direction, so the one-blank pages (127 of the 212 open rows, 38 with the head and tail in one direction) were never reread.
Tally of the 180 open Gale Times 1930-49 rows by verdict: 1 blank + a count that misses its light in the blank's direction 38,
in the other direction 37, a clue with no number naming no light 53, no disagreement at all 32, other 20.
Fix (read-time; scan boxes and keys unchanged, solution_key 432a5818529a9b11): lay_loose's linked run drops from the clue's
text the numbers of the run's tail lights that open it (the head's number was read as the clue's, the tail's stayed as the
first "word": "14 Alfred's company ..."), so the filed clue reads as the print's.
Due: a Gale Times row read before the cutoff with a light of one direction "no reading laid a clue on it" and a clue of the same
direction whose count misses its light ("N-across: the enumeration reads as [...], the grid holds M letters"), that no older,
specific reason makes due."""
import re

from fix_reasons import Reason

TEXT = "Gale Times page with one blank tail light of a linked clue whose comma was lost, laid as a linked run and its tail number cut from the words"
REREAD = "2026-11-30T22:36:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

MISS = re.compile(r"^\d+-(across|down): the enumeration reads as \[.*\], the grid holds \d+ letters")


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleTimes\d{4}UKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        miss = MISS.match(str(v.get("imageDisagrees") or ""))
        if not miss:
            continue
        if any("no reading laid" in str(why) and k.endswith("-" + miss.group(1))
               for k, why in (v.get("blank") or {}).items()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
