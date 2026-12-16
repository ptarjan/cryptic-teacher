"""CHECK_NATION (fa.nation_checked: read-time, the Nation's pages only; no scan, solution or key moves): a Nation puzzle's clues are
checked against archive.org's own page text (nation_key.page_check) before it files. A clue the text shows cut, dropped from or
spliced with another's (nation-1245 18 and 21 down, nation-1271 2 and 18 down, nation-1201 14 down: 12-15 audit) takes the reader's
whole text where one of our readers holds the archive's words, else it holds the puzzle (cutClues) for the close-up route.
Due: the pages of nation-1245 and nation-1271 (their saved clues were corrected by hand on master; this reread shows the check
holds them again), read before the cutoff, no older specific reason. The rest of the Nation's pages are checked as each is read."""
from fix_reasons import Reason

TEXT = "Nation page whose saved clues archive.org's page text showed cut or dropped, checked against that text before it files"
REREAD = "2026-12-15T20:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
NUMBERS = (1245, 1271)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(row.get("edition", "")).key != fa.NATION.key or fa.specific_fix_reason(row):
        return False
    return any(isinstance(v, dict) and v.get("number") in NUMBERS for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
