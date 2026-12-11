"""EDGE_OVERHANG (columns(); read-time, no scan or solution key moves).
Fault (times-2400, 1937-10-26, reread 12-11 04:44 after the sub-column fixes, and still filed 4 down "French life brought in or to an
Italian Irish heirs", 19 across "Hamlet's sort of slave remarks more imposing of poetic", 24 across "Sort of poetic the affections"): the
Gale Times 1930-39 sets its clue lists in four narrow print columns 4-6 px apart (a line of the second ends x 2385, the third's start x 2392).
The default read cuts the four columns at under_quarters' gutters, and opening_cut puts the second's right edge one px left of the
next column's leftmost box (a rule's bracket opens one at 2383): x 2382, inside the print. columns() took a word only when it ended by that
edge, so every line of the column that ended 1-3 px past it ("19 Hamlet's sort of", "in or to an Italian", "More imposing", ch and en5 alike) was
dropped whole, leaving "slave (7).", "town (7)." and the word-level reader's narrower lines ("20 Cutting remarks", to x 2380). With no two
readers agreeing, the votes and relaid laid those pieces in the neighbouring clues. The VLM's replies for the page were clean line by line.
Rule (any paper, no year gate): a box that starts in a window with its middle in it and ends past its inner edge by no more than a line
belongs to that window (centred_lines' rule, which only the "centred" alternative applied). The last window's edge is unchanged.
Due: a row read before the cutoff, one of whose verdicts is a puzzle in tools/data/spliced_pieces_puzzles.json or times-940/times-2042, or
whose edition is one of tools/data/count_spliced_editions.json whose filed puzzle still holds a spelled count with another column's words in
it (the sub_across reason's own lists, read again because the reread of 12-11 04:39-04:50 ran under the old edge), or one of whose Times 1930s
verdicts joined rows (joinedRows: the four-column read) and still left lights blank or unfiled; no specific fix due. It ends when the row is read again.
Rank: it corrects held clues and fills blanks of pages whose columns were cut short, like sub_across, so it follows the solution reads."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page of four narrow print columns whose lines overhang a window edge by a few pixels (dropped whole, their pieces laid in the neighbouring clues), read again with the overhang kept in its column"
REREAD = "2026-12-11T11:20:00+00:00"  # placeholder land_batch.sh stamps with the push time: the rows read under the old edge come round again


def sibling():
    """The sub_across reason's module: its lists of the spliced pages and its still_spliced check are the owners."""
    if not hasattr(sibling, "mod"):
        path = Path(__file__).with_name("20261231_2359_sub_across.py")
        spec = importlib.util.spec_from_file_location("reasons_edge_overhang_sub_across", path)
        sibling.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sibling.mod)
    return sibling.mod


def held_spliced(edition, verdicts):
    """Whether the edition's page is one whose filed puzzle holds a neighbouring column's words: its verdicts' puzzle is in
    spliced_pieces_puzzles.json, the edition is a count_spliced one still spliced, or a Times 1930s read joined rows and left
    lights blank or unfiled."""
    mod = sibling()
    if any(v.get("id") in mod.pieces() for v in verdicts):
        return True
    if edition in mod.counted():
        rel = mod.counted()[edition]
        if rel is None or mod.still_spliced(rel):
            return True
    return str(edition).startswith("GaleTimes19") and any(
        v.get("joinedRows") and (v.get("blank") or v.get("unfiled") is not None) for v in verdicts)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    edition = (row or {}).get("edition")
    if not edition or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return held_spliced(edition, [v for v in row.get("verdicts") or () if isinstance(v, dict)])


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
