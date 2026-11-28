"""IOS_UNDER (fa._read_window "iosunder" window): a Gale Independent on Sunday page of 2000 and before refused "no reading
parses", every reader saying "no ACROSS and DOWN lists under the grid" (r321: 43 rows, 39 of 2000-02..2000-12, titled by IOS_TITLE).
Cause: the page is the prize Beelzebub with its story left of the grid and the clue lists in two print columns UNDER the
grid (2000-10-01: grid x 992-1714, ACROSS at x 980 and the second column from x 1359, y 2526 down). The years up to 2000 were
read as the 1990s layout (ios_columns.four_layout "left", indy_sunday_beside): a crop a grid wide left of the grid, which held
the story's prose, so no list parsed.
Rule (read-time only, scan boxes and keys unchanged): after a poor layout read, a page with room under its grid is read once
more from the default windows under the grid (no four-column fit, no left crop); kept only where _read_best scores it better
than the layout's read, so a page that files is untouched.
Due: a Gale Independent on Sunday row of 2000 or before refused "no reading parses" with a reader's "no ACROSS and DOWN lists"
among its unparsed values, read before the cutoff."""
from fix_reasons import Reason

TEXT = "Independent on Sunday page whose clue lists stood in two columns under its grid, read from the columns under it since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependentSunday") or "inputs" not in row or rel.split("/")[-1][:4] > fa.INDY_SUNDAY_BARRED_END:
        return False
    if not any(v.get("refused") == "no reading parses"
               and any(str(u).startswith("no ACROSS and DOWN lists") for u in (v.get("unparsed") or {}).values())
               for v in row.get("verdicts") or ()):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
