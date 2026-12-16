"""HELD_WHOLE (ocr_clues.suspect honours asPrinted for a repeated word; crop_window.clipped_edge finds no clip where the clear gutter starts at the
window's own edge; decide() links the answers its counts prove (linked_by_count) and judges the cut lights again once the unfiled copy's clues
replace them (cut_rejudged); read-time, no scan, solution or key reads any of it).
Fault (12-16, 301 pages held unfiled with every clue read): a repeated word the readers print alike (the setter's pun) was refused by suspect()
though asPrinted keeps it; a widened window ending in the gutter was flagged clipped again; a linked clue's count over several lights was measured
against its own light (no group laid); a cut verdict judged the fresh reading's clue, then keep_held_clues laid the copy's whole clue under it.
Rule: those four, now each a check of its own owner. A page whose stored unfiled copy passes every check since (fa.unfiled_whole: complete() once
the counts' own links are laid, no clue the cached readers show cut) is read again and files.
Due, by rule (no id list): a row with a verdict that went unfiled with every clue (unfiled 0, no answers-only), whose puzzle is not filed, whose
copy fa.unfiled_whole judges whole. Cached words only; a copy is parsed once while it stands (fa._WHOLE_NOW). A page whose clip flag stands is read
again (the clip is judged by the read): it files only where the read is clean. No older specific reason holds it."""
from fix_reasons import Reason

TEXT = "Page left unfiled with every clue read whose stored copy passes every check since (a repeated word the readers print alike, a clip or cut flag its clues no longer give, a linked clue's count its lights fill), read again and filed"
REREAD = "2026-12-16T22:34:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    series = None
    for v in row.get("verdicts") or ():
        if v.get("unfiled") != 0 or v.get("refused") or v.get("skip") or v.get("answersOnly") or not v.get("id") or v.get("number") is None:
            continue
        series = series or fa.paper_of(rel).series
        if fa.filed_state(series, v["number"]) is not None or not fa.unfiled_whole(v["id"], rel, v["number"]):
            continue
        if fa.specific_fix_reason(row):
            return False  # an older, specific reason makes the row due: it keeps the row and its rank
        return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
