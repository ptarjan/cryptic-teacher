"""FT_LEFT_HANG (fa.ft_hang, fa.ft_hang_edge, _read_best): a Gale FT page whose lead window starts at the gap between its first
print column's hanging numbers and its text, so the first column (the ACROSS list) shows no clue number (GaleFT 2000-2009
"blanks(4+): no reading laid a clue on it", about 30 of 65 rows of that cluster and "no reading parses"; verdicts with
looseLaid 13-17, cropFrom gutter, "across clue [] names no light").
Cause (cached reader text, 2003-05-05 No 11211 and 2003-09-15 No 11325): the window [290..1068] / [254..1032] holds two print
columns; the second column's numbers stand at x 656 over text at 695, the first column's lines all start at x 295 / 268 with no
digit, its numbers hanging ~40 px left of the window's edge (cut by it). lay_loose can place a numberless across list only
when it is a clean run, so every across light stayed blank.
Rule (read-time, scan keys unchanged): after a lead window read poor, the hang (the second column's number-to-text distance,
measured on its own lines, under half the column pitch and under FT_HANG_LINES line heights, first column showing no number
within half a pitch) moves the window's left edge that far left, read as the next alternative and kept only if crop_window.score
is better, so a page that files is untouched.
Due: a Gale FT row read before the cutoff with a blank across light no reading laid, cropFrom gutter, and "names no light" in
imageDisagrees, whose cached windows give a hang."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page whose first clue column's hanging numbers were cut by the window's left edge, read with the edge moved left since"
REREAD = "2026-11-28T23:25:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def _edges(d, number):
    """The left edges of the page's cached windows (each reader's file and its extra windows)."""
    import glob
    import json
    import file_archive_org_puzzles as fa
    out = set()
    for f in glob.glob(str(fa.CROPS / "rapid" / f"{d.name}_{number}.*.json")):
        if f.endswith(".third.json") or ".times" in f:
            continue
        try:
            held = json.load(open(f))
            out.update(w["box"][0] for w in [held] + list(held.get("more") or ()))
        except (OSError, ValueError, KeyError):
            continue
    return out


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    d = type("D", (), {"name": rel.split("/")[-1]})
    for v in row.get("verdicts") or ():
        blank = v.get("blank") or {}
        if v.get("cropFrom") != "gutter" or "names no light" not in str(v.get("imageDisagrees")) \
                or not any(k.endswith("-across") and "no reading laid" in str(w) for k, w in blank.items()):
            continue
        if any(fa.ft_hang_edge(d, v, x) is not None for x in _edges(d, v.get("number"))):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
