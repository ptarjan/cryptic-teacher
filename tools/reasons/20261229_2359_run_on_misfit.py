"""RUN_ON_MISFIT (fa.lay_loose, NUMBERLESS_FIT; fa.interleaved_clues' edge_run_in check; read-time, no scan key moves).
Fault: a page filer laid a neighbouring clue's whole text in front of a clue (independent-2207 4-down filed 12-04: "Appropriate
Eastern garment Bung rudely loosened, spilling the Spanish wine", 3-down's own text then the clue's). 17 of 19 known cases were wrong
in the commit that first filed them.
Cause (cached en5 words of 1993-11-15, parse and lay_loose called on them): the print's clue "3 Appropriate Eastern garment (4)"
lost its count and the next clue's number ("4" is set in a face the readers drop, as five of the page's down numbers are), so the
list parsed one clue 3 = "Appropriate Eastern garment Bung rudely loosened, spilling the Spanish wine" with the count (8). That
count fills no 3-down (4 cells), so lay_loose called it a misfit and NUMBERLESS_FIT (MISFIT_ALONE) laid it by its count alone on the
one free light of 8 cells, 4-down. The VLM merge then supplied the clean 3-down and left the readers' 4-down.
Rule (general, no paper or year): a clue whose own number names a light still free that its count does not fill, and whose count
fills a light no clue of the list is numbered for, is a run-on of two clues, not a clue whose number was misread: it is laid
nowhere and both lights are left to the other readings. interleaved_clues also calls a clue that opens or ends on the whole of
another light's clue glue (clue_repair.edge_run_in), as the write gate does, so the read blanks it and asks the other windows.
Not covered: independent-138 17-down (en5 read 19's number as "1", at or under the clue's own 17, which split_run_on never splits
at); the gate still refuses that text.
Due: a row read before the cutoff with a verdict laid clue by clue (looseLaid) whose count disagrees with a light's length
("enumeration reads as"), the shape a misfit leaves, or one naming a puzzle of tools/data/run_on_clues_unmended.tsv."""
from fix_reasons import Reason

TEXT = "page whose clue lost its count and the next clue's number was laid whole on the neighbouring light by its count, left to the other readings since"
REREAD = "2026-12-05T14:23:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    listed = None
    for v in row.get("verdicts") or ():
        if not isinstance(v, dict):
            continue
        if v.get("looseLaid") and "enumeration reads as" in str(v.get("imageDisagrees") or ""):
            return True
        if listed is None:
            listed = frozenset(i for i, _ in fa.run_on_listed())
        if v.get("id") in listed and v.get("looseLaid"):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
