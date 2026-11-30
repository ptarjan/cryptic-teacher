"""TELE_HEAD_FIRST (fa._read_window): a Gale Telegraph page whose clues-over start (the title box's top less 10) lay inside a grid taken
wider than the title's own lost its heading read (r333: "blanks(4+): no reading laid a clue on it" 37 -> 111, 1965-74; 1971-10-27:
title box top 4113, grid 4036-4746, the cryptic's heading row ~100 px over both).
Regression check: yes. CLUES_OVER_SPAN (7cf8464bc0f, the inverted-crop crash guard) dropped that start (`top = None`) BEFORE
tele_head_top raised it to the heading row, so the heading read never ran: pages read 11-28/11-29 with clueTop "its heading over the
clue columns" (21 of 28 lights laid, 1971-10-27: 6 blank agreed) were reread 11-29 21:00Z-11-30 06:30Z with the lists read from the
grid's top alone (13 clues laid, 19 blank; 1971-05-21: 22 -> 5 clues). 36 rows had a clueTop on the row before and none on the latest.
Fix (read-time; scan boxes and keys unchanged): the heading rise runs first and the guard (a top at or under the grid's top is no
span to crop) after it, so a heading over the grid is the columns' top and only a top still not over the grid is dropped as before.
Due: a Gale Telegraph row read after the crash guard landed and before the cutoff, with a verdict that names no clueTop and a grid read under its clues, refused "no reading parses" or
left a light no reading laid a clue on with more than a third of its lights blank."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose clues-over start lay inside its grid, the heading row over the clue columns tried before that start was dropped since"
REREAD = "2026-11-30T16:50:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
GUARD = "2026-11-29T08:20:00+00:00"  # CLUES_OVER_SPAN's landing (tele_crop_crash)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or "inputs" not in row:
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    if fa.scan_queue.read_before(row, fa.scan_queue.when(GUARD)):
        return False  # read before the guard: its top was never dropped
    for v in row.get("verdicts") or ():
        if v.get("complete") or v.get("clueTop") or not str(v.get("gridBox") or "").startswith("under its clues"):
            continue  # finished, heading already the top, or not a clues-over-the-grid layout (CLUES_OVER_SPAN's)
        if v.get("refused"):
            if v.get("cause") == "no-reading-parses":
                return True  # the lists were read from the grid's top alone: none parsed
            continue
        blank = v.get("blank")
        if not isinstance(blank, dict) or not v.get("lights"):
            continue
        laid = [k for k, why in blank.items() if str(why).startswith("no reading laid a clue on it")]
        if laid and len(blank) * 3 > v["lights"]:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
