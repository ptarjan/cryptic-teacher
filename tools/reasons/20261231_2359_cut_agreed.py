"""CUT_AGREED and TIMES_SIGN (read-time: ocr_clues.suspect's lone-letter rule and the cut mend's choice of a reader's line; no scan, solution or key reads either).
Fault (12-18, 15 pages written "incomplete: 0 blank, unfiled"): a clue "Vision of 500 x 500 sheets" was held for a stray letter, its "x" the
multiplication sign every reader prints; a clue cut at a line's end ("... can be wind purposes") stayed cut though both readers' other windows print
the missing words alike ("reversed for"), the mend taking each reader's longest line, the one whose tail a window misread.
Rule: a lone x between two figures is no stray letter; the cut mend lays the tail two readers print alike from any of their windows' lines.
Due, by rule (no id list): as HELD_WHOLE's, a row with a verdict that went unfiled with every clue (unfiled 0), whose puzzle is not filed, whose
stored copy fa.unfiled_whole judges whole, now with the cut clues the cached words lay whole (fa.cut_mended_text) laid. Cached words only; a row is
read once after the stamp. No older specific reason holds it."""
from fix_reasons import Reason

TEXT = "Page left unfiled with every clue read, a clue held for the multiplication sign between figures or cut at a line's end whose words two readers print alike, read again and filed"
REREAD = "2026-12-18T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
