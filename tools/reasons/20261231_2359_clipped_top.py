"""CLIPPED_TOP and STRADDLE_NUMBER (fa.top_lifted, fa.clipped_top_strips, fa.split_across's straddling number).
Cause (cached RapidOCR words and boxes, 12-05): (1) a clue window whose top edge cuts a column's first line lost that column's lead lines
(independent-3868: window top 4165, third column's first line "no way out" at 4166, "book of useful hints" and "Accused left in a pickle"
above it in another window's reading), so the clue before it was short and the half line joined the wrong clue; (2) a row of two columns'
first lines read as one box ("4 Done by turnspits ? 22 i.e., three ells ...", `6 Riot rule might in-"'22 Joseph ...`) was cut at a number
only when a capital followed it after a space, so the left clue was lost and its light kept the clue before it (times-9843, times-10283).
Rule (any paper, measured on the page's own words): a column the window's top edge cuts is read again with the strip above it
(top_lifted); a row that opens on a clue number and holds a second at the gutter is cut there whatever the case after it.
Due: a page filed with a light whose clue begins with (or equals) another light's clue of the same puzzle (what both causes left: the light
kept the clue before it), read from the filed puzzle itself. Missing clues are not asked for: other reasons re-read incomplete pages.
Ends by itself: a row read at or after REREAD is no longer due."""
from fix_reasons import Reason

TEXT = "a light filed with the clue before it (a clue window that cut a column's first line, or two columns' first lines read as one row), read again since"
REREAD = "2026-12-05T14:02:00+00:00"  # land_batch stamps the push time


def copied(puzzle):
    """The lights of `puzzle` whose clue begins with, or is, another light's clue (its words: letters and digits, ORDER_PLACED_MIN or more)."""
    import file_archive_org_puzzles as fa
    from fetch_puzzle import clue_words
    words = {}
    for e in puzzle.get("entries") or ():
        w = clue_words(((e.get("clue") or {}).get("text")) or "")
        if len(w) >= fa.ORDER_PLACED_MIN:
            words[(e.get("number"), e.get("direction"))] = w
    return {k for k, w in words.items() if any(o != k and w.startswith(u) for o, u in words.items())}


def due(row):
    import file_archive_org_puzzles as fa
    from fetch_puzzle import read_puzzle_file
    from puzzle_paths import find
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for v in row.get("verdicts") or ():
        if isinstance(v, dict) and v.get("wrote") and not v.get("refused") and v.get("id"):
            try:
                path = find(v["id"])
                if path and copied(read_puzzle_file(path)):
                    return True
            except (OSError, ValueError, KeyError):
                continue
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=False, newest_landed=True, blanket=True, kept=True, due=due)
