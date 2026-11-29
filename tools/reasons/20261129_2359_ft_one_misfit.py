"""FT_ONE_MISFIT (fa.ONE_MISFIT, in lay_loose): a Gale FT page whose numberless clue list holds as many clues as its
direction has free lights and every printed count fills its light but one, the whole list left unlaid by that one count
(GaleFT 2000-2009 "blanks(4+): no reading laid a clue on it", the across list; r329).
2000-05-01 No 10283, read offline: the ACROSS list reads as sixteen clues with no numbers in print order and the grid has sixteen
across lights; fifteen counts equal the lights' lengths in order, "Toolshed adapted for use of climbers (7)" stands on 30-across,
which is 8 cells. lay_loose lays a numberless run only when every count fills its light, so the one count (misprinted or misread)
left all sixteen across lights blank ("no reading laid a clue on it") while the down list laid.
Fix (read-time, lay_loose; scan boxes and keys unchanged): where that rule laid nothing for the run, four or more clues, no
printing without counts, exactly one clue whose counts fit no light and every other clue with exactly one count that fits its
own light, the fitting clues are laid and the misfit's light stays blank. Nothing that laid before changes: the branch is
reached only where the old all-fit test failed, and it lays only more.
Due: a Gale FT row read before the cutoff whose verdict has as many clues as lights and four or more lights of one direction
"no reading laid a clue on it"."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page whose numberless clue list had one count that fit no light, the other clues laid on theirs since"
REREAD = "2026-11-29T13:47:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        if not v.get("lights") or v.get("clues") != v.get("lights"):
            continue
        for direction in ("across", "down"):
            if sum("no reading laid" in str(why) and k.endswith("-" + direction)
                   for k, why in (v.get("blank") or {}).items()) >= 4:
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
