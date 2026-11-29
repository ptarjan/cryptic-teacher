"""TELE_HEAD_RISE (fa.tele_head_top, loose): a Gale Telegraph 1970-89 page whose title box lies on a clue line only a little under the
cryptic's own heading row, so the lists' first clues (1-across, 1-down, 2-down) stood over the window's top (r328: ~45 of 107 rows
"blanks(1)/(2-3): no reading laid a clue on it", 1977-89; 1978-09-07: title box [141,2833,951,2873], heading "No.16.387 ACROSS / DOWN"
at y 2763, clue 1's first line at y 2792, the window from y 2823).
Cause: tele_early_heading (loose) finds that heading, but tele_head_top refused any rise under TELE_EARLY_RISE's 100 px (70 here), so
the "heading" window was never offered.
Fix (read-time; scan boxes and keys unchanged): in the loose read the heading need only stand over the title box's top by more than the
box's own height (a measured rise, no fixed px). _read_best tries the window only when the default read is poor and keeps it only if it
scores better, so a filed page cannot read worse.
Due: a Gale Telegraph 1970-89 row read before the cutoff with an unfinished verdict whose lights no reading laid a clue on include one
numbered 1-3 (the lists' first clues)."""
import re
from fix_reasons import Reason

TEXT = "Gale Telegraph 1970-89 page whose title box lay on a clue line just under its heading row, the first clues cut off, the heading tried as the columns' top since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleTelegraph") or not ("1970" <= rel.split("UKEnglish/")[-1][:4] <= "1989") or "inputs" not in row:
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
