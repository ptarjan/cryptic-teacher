"""TELE_HEAD_WIDE (fa.tele_head_top loose, fa._read_window "heading" window): a Gale Telegraph 1970s page whose clue columns were
cut mid-list, the Quick crossword's lists read as the page's (r321: 1970-74 "blanks(4+): no reading laid a clue on it", 17 rows; of
the 17, 15 read with the window's first heading the Quick's "QUICK CROSSWORD / ACROSS", 14-22 of 28-32 lights blank, Quick clues
laid on cryptic lights by number; 2 more (1972-05-17, 1973-01-31) are the same cut).
Cause: tele_early_heading finds the cryptic's own ACROSS/DOWN row over the Quick (cached head band: DOWN alone over the Quick caption,
its ACROSS 436-494 px left), but wants the pair TELE_OVER_PAIR (330-430, the 1980s print) apart and tele_head_top refuses a rise
over 1.6 grid widths (the 1970s lists stand ~950 px over the Quick, twice its grid): no heading was found, the window kept its
mid-list top under the title box.
Fix (read-time; scan boxes and keys unchanged): when that window stays mid-list, an extra window from the measured heading is
offered (alt "heading"), tried only if the default read is poor (_read_best) and kept only if it scores better. The heading: the one
DOWN word over the Quick caption (the Quick's own DOWN is not counted), its ACROSS the word left of it on its row at whatever
distance; the rise has no share-of-grid cap, only the TELE_EARLY_RISE minimum.
Due: a Gale Telegraph 1970-89 row read before the cutoff with an unfinished, unwritten-or-unfiled verdict holding 4 or more lights
no reading laid a clue on."""
from fix_reasons import Reason

TEXT = "Gale Telegraph 1970-89 page whose clue columns stood mid-list under the Quick crossword's heading, the cryptic's own heading row tried as the columns' top since"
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
        if sum(1 for why in blank.values() if str(why).startswith("no reading laid a clue on it")) >= 4:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
