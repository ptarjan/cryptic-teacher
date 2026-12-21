"""SUB_WORDY + LINE_CONTINUED (fa.pooled_sub_cuts / fa.sub_columns / fa.columns; read-time, cached words only, no scan, solution or key reads it).
Fault (12-21, FT 1966-06-24, ftcryptic-80 26d "Pussy gives a talk although", 4d "Vegetable, the last portion", 5d "Produces Ancient
Roman" filed without their last words): the word-level reading (Tesseract, one box per WORD) has stray figures ("1", "4", "1m", "4",
x 918-947 far down the right window) that number_columns takes for a second column of clue numbers; window_cuts cut the window at x 917, its
own guard (a third of the numbered lines of the column before reaching over the cut) cannot see across word boxes, and SUB_POOLED laid
that cut in every reader's window, so the lines' last words stood in another sub-column. "Roman" was also held to the window's edge as a
speck (it starts nearer the grid's edge than ACROSS_GUTTER and ends 14 px past the window's).
Rule (any paper, any year): a cut only the word-level readings find is dropped where more than a third of the numbered lines of the column
before it, in the line-level readings (ch, en5), reach over it (a cut a line-level reading finds stands; so does one with no numbered
column before it); sub_columns makes none of the dropped cuts either (SUB_DROPPED). A box of two letters or more that follows a box of the
window's print on its line within ACROSS_GUTTER is no speck (LINE_CONTINUED).
Due: only the pages in tools/data/sub_wordy_pages.json (date_number: the cached readings' windows, split at the gutters ch and en5 both find,
whose pooled cuts change), read before REREAD; a row an older, specific reason makes due keeps it.
Filed clues corrected by hand are not overwritten by a reread: file_archive_org_puzzles' filing replaces a held file only when improves()
says so (never a file with solutions.hand lights, nor one a different tool filed, nor one that gives up a clue or answer it holds); a held
file that is whole (heldWhole, acquiredBy this tool, same grid) keeps every clue and takes answers only; keep_held_clues keeps the held
words of a light a source_clue_wrong or setter_error row names (named_lights), and a fuller reading of a held clue (FULLER_READING) is taken while other changes are gated; apply_annotations.mend_clues writes the source_clue_wrong rows over whatever a reread files (superseded_clue)."""
import json
from fix_reasons import Reason

TEXT = "page whose clue window was cut at stray figures only the word-level reading found, its lines' last words lost, read since"
REREAD = "2026-12-31T23:59:00+00:00"  # the placeholder the lander stamps with the push time
PAGES_FILE = "sub_wordy_pages.json"


def pages():
    import file_archive_org_puzzles as fa
    here = fa.Path(__file__).resolve().parent.parent / "data" / PAGES_FILE
    return frozenset(json.loads(here.read_text())["pages"])


def due(row):
    import file_archive_org_puzzles as fa
    rel = row.get("edition") or ""
    if "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    date = fa.Path(rel).name
    held = pages()
    numbers = {v.get("number") for v in row.get("verdicts") or ()}
    numbers |= {p.get("number") for p in (row.get("scan") or {}).get("puzzles", ())}
    if not any(f"{date}_{n}" in held for n in numbers if n is not None):
        return False
    return not fa.specific_fix_reason(row)  # an older, specific reason makes the row due: it keeps the row and its rank


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
