"""TELE_HEAD_EARLIER (fa.tele_head_top, loose): a Gale Telegraph page from before 1970 whose clue lists were cut under their first
clues (r330: 28 rows "blanks(4+): no reading laid a clue on it", all 1969-07..12, 1-across / 1-down / 2-down and more blank, 9-12 of
28-36 clues laid; 1969-09-10: title box [311,4175,449,4215), the cryptic's ACROSS/DOWN row at y 3060 over it).
Regression check: not one. All 28 were "the ink under the title is ~610x600, not a grid" (or "no reading parses") refusals on 11-27;
the 11-29 TELE_CROP_CRASH / grid fixes let them read, and they now stand unfinished: a gain, the lists' top the one thing left.
Cause: tele_head_top took the early (tele_early_heading) heading read only for TELE_EARLY_YEARS (1970-89), so the 1969 pages, whose
lists stand over the title box the same way, never had the heading window offered (_read_best's first_clue_cut asks for it).
Fix (read-time; scan boxes and keys unchanged): the loose, measured read serves every year before 1990 (no lower bound); it is tried only
when the default read is poor and kept only if it scores better, so a filed page cannot read worse.
Due: a Gale Telegraph page dated before 1970, read before the cutoff, unfinished and unrefused, with a light numbered 1-3 that no
reading laid a clue on."""
import re
from fix_reasons import Reason

TEXT = "Gale Telegraph page from before 1970 whose clue lists were cut under their first clues, the cryptic's heading row tried as the columns' top since"
REREAD = "2026-11-29T15:06:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or rel.split("UKEnglish/")[-1][:4] >= "1970" or "inputs" not in row:
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if not isinstance(blank, dict) or v.get("complete") or v.get("refused") or not v.get("lights"):
            continue
        if any(re.match(r"[123]-", k) and str(why).startswith("no reading laid a clue on it") for k, why in blank.items()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
