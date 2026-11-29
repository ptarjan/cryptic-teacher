"""TELE_ABOVE_LISTS (fa._read_window alt "above"): a Gale Telegraph 1970-89 page whose cryptic clue lists stand over its grid and
whose Quick crossword's lists stand beside and under the grid, read as the cryptic's (r325: 1970-74 "blanks(4+): no reading laid a
clue on it", 41 rows, 1975-79 10 more, 1971-02-17 22 clues of 28 lights, 28 blank; 1971-02-23 20 of 32, 31 blank).
Cause: the page's title box is the Quick's ACROSS (under the cryptic lists, level with the grid), so sides_columns found the grid
"between its columns" and cut the window a LEFT_RISE over the grid: the Quick's lists were laid on the cryptic's lights (1-across
"(5,6)", 12-across "See 5") and the cryptic's own lists, from their heading ~900 px over the grid, were never in the window.
Fix (read-time; scan boxes and keys unchanged): when the default window is a sides window and the cryptic's heading (the TELE_HEAD_WIDE
measure) stands over that window's top, an extra window with the columns from that heading down to the grid (no sides) is offered
(alt "above"); _read_best tries it only if the default read is poor and keeps it only if it scores better.
Due: a Gale Telegraph 1970-89 row read before the cutoff with an unfinished verdict holding 4 or more lights no reading laid a clue on."""
from fix_reasons import Reason

TEXT = "Gale Telegraph 1970-89 page whose cryptic clue lists stood over its grid under the Quick's, those lists read as a window of their own since"
REREAD = "2026-11-29T08:20:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
        if sum(1 for why in blank.values() if str(why).startswith("no reading laid a clue on it")) >= 4:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
