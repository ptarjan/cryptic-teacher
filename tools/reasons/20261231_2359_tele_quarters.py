"""TELE_QUARTERS (fa.uncounted_print, the "titlequarters" window; gale_citation.OTHER "child"; Gale Telegraph 1930-12 and 1932-10 pages).
Cause, of the 73 tried Gale Telegraph 1925-39 editions in filed.jsonl (read once, 12-04): about 54 are 1925-27 pages (one 1933 page: no citation read) whose index citation is "Today's
Crossword Puzzle" with no number (cited_settled gives None, the filed neighbours too few to count them: left, see below); of the 18 titled
1930-32 pages 7 have a verdict, 2 filed. The 5 that did not: 1930-12-04, -08 (refused "no reading parses"), 1930-12-05 (12 clues, every light
blank), 1932-10-19 (grid read "only 13 white cells": not this fix) and 1930-12-06, whose held page is the Saturday Children's Crossword (its
own "Weekly Prize Competition No. 91"), titled 1619 by the neighbours. The three clue-column failures are one layout, the Times' 1930 one (the
page's own crop, 12-04/-08/1932-10-18/-19): the lists in four narrow columns under the grid, ACROSS down the first two, "DOWN" printed across
them and the DOWN lists on through the third and fourth, no counts printed. The Telegraph's title-over window (TITLE_OVER_GRID) cut them in two
columns and took a stray digit beside a clue's number for its count ("1-across: the enumeration reads as ['8'], the grid holds 12 letters",
1932-10-18, -20), and the four-column "quarters" window, the no-counts lay_loose (PLAIN_LAID) and the VLM columns were Times-only (paper.key
== "gale", plain_print's years).
Rule (general, measured, no year or paper gate): (a) a clues-above page whose title heads a grid with the three gutters of four clue columns
under it (quarter_gutters) is read in those four columns first of the other windows ("titlequarters", kept only if it scores better than the
windows after it); the "quarters" window is offered to every ALT_WINDOW_PAPERS paper by the same measure; (b) a page whose parsed lists have
more clues with no count than with one is a print with no counts (uncounted_print), so lay_loose lays a clue on the light its number names
and solo_vlm_laid/crop_laid take it as plain; (c) a citation naming a Children's crossword is another puzzle's (OTHER), so its page is titled
from no neighbour and its neighbours' numbers are no longer vouched by it.
Ruled out: 1925-27 pages (no printed number; a date id is not built for them, 12-04 landing note); 1930-12-06 and every Saturday page whose
held page is the Children's crossword (the cryptic is on a page not held); 1932-10-19's grid.
Due: a Gale Telegraph row read before the cutoff, no older specific reason, with a verdict refused or with a blank light or an image that
disagrees; or (rescan) a Saturday row titled by its citation whose page no longer cites a grid (Children's)."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose clue lists are four count-less columns under the grid, read in four columns and laid by number since"
REREAD = "2026-12-04T03:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def children(row):
    import datetime
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    scan = row.get("scan") or {}
    puzzles = scan.get("puzzles") or []
    if not rel.startswith("GaleTelegraph") or not puzzles or scan.get("failed") \
            or any(p.get("titleReadBy") != ["cited"] for p in puzzles):
        return False
    try:
        if datetime.date.fromisoformat(rel.rsplit("/", 1)[-1]).weekday() != 5:
            return False
        return not fa.page_citation(fa.CACHE / rel)[1]
    except (OSError, ValueError):
        return False


def rescan(row):
    import file_archive_org_puzzles as fa
    return children(row) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or fa.specific_fix_reason(row):
        return False
    if rescan(row):
        return True
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("refused") or v.get("blank") or v.get("imageDisagrees") for v in row.get("verdicts") or ()
               if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
