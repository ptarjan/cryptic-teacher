"""FT_UNCOUNTED_LINE (fa.LOOSE_UNCOUNTED, in lay_loose): a Gale FT page whose ACROSS list lost every clue number to the OCR
(the numbers stand in a face the readers drop, the DOWN list's survive) and carries one more line with no count in it than
the grid has lights, so no clue was laid ("across clue [] names no light the grid numbers after the start", every across
light "no reading laid a clue on it"; r319 FT clusters blanks(4+), blanks(2-3)).
2003-08-25 No 11307, read offline: the left-hand window reads ACROSS as sixteen counted clues in order ("Standard bearing
company brings good luck(6)" ... "Governor for example, splits payment (6)") and a seventeenth line, the price "4 2.53" before
the DOWN heading, which has no count. The grid has sixteen across lights; lay_loose lays a numberless run of clues on the free
lights between its laid neighbours only when the clues are as many as the lights, 17 against 16 laid nothing, and the 16 down
clues alone were laid (looseLaid 16 of 32).
Fix (read-time, lay_loose; scan boxes and keys unchanged, solution_key 432a5818529a9b11): where that count fails and the print's
clues end in counts, the lines with no count are no clues and the counted clues are laid when they are as many as the free
lights, each count still having to fill its light (the same fit every other laid clue passes). Nothing that laid before
changes: the branch is reached only where the old rule laid nothing for the run.
Due: a Gale FT row read before the cutoff with an "... clue [] names no light" disagreement and four or more lights of one
direction "no reading laid a clue on it"."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page whose numberless ACROSS list held one uncounted line too many, the counted clues laid on the lights since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        if not re.match(r"(across|down) clue \[\] names no light", str(v.get("imageDisagrees") or "")):
            continue
        for direction in ("across", "down"):
            if sum("no reading laid" in str(why) and k.endswith("-" + direction)
                   for k, why in (v.get("blank") or {}).items()) >= 4:
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
