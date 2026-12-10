"""SPLICED_PIECES (fa.interleaved_clues, clue_repair.shares_blocks; faults(), improves() and mend_held() in the write gate; no scan key moves).
Fault (times-940, 1933-02-10: 5d "China town, to find bred in the.", 20d "Broadcasts may foregather in this but not eggs, district of Europe.",
11a "Garment that Chan- 26It would be out of 12 net swimmers do, place at so"): the reread laid such clues blank (interleaved_clues'
five-word run finds 5d; the pieces of 20d and the hyphen number of 11a were missed), but the held file kept its old text, because a held
spliced clue passed faults() and improves() wants every held clue still there: a plain reread never replaced it.
Rule (any paper, no year gate): a clue holding two or more runs of three words of another light's clue, six words together (each with a plain
word of four letters or more), or a clue number after a line-end hyphen ("argy- 14R argument"), is a neighbouring column's line laid in it:
blank when read, a fault in a held file (faults(), so keep_held_clues and mend_held take the reread's clue or blank it), and no clue the held
file has when improves() asks that nothing go blank.
SUB_NUMBERED (columns(), 12-09): a window of narrow print sub-columns is cut at its clue-number clusters before merge_rows, so the reread lays
the clean clues; HALVES_DROPPED lets drops_orphans/neighbour_words_dropped take out the halves of a word another clue holds whole ("war-" / "ren").
SUB_BANDS, PROSE_WINDOWS, NUMBER_LEVEL, CLAIMED_RUN (12-10; times-940, 1933-02-10, and times-2042, 1936-08-31, from their cached words): the
clue lists under a 1930s Times grid are four print sub-columns with DOWN centred over the first two, and three things still put a
neighbouring column's words in a clue after the number-cluster cuts. (1) The sub-columns of a window were laid one after the other, so the
ACROSS list's second half (16-28, the second sub-column over the heading) stood after DOWN's first (1-6): band_order reads the print between
two headings that overhang the next sub-column, sub-column by sub-column. (2) The prose windows left of the grid (a column of the page's
text) were read with the clue text: en5's "down Park IRish TEMiPlE ..." became the DOWN heading and it parsed no lists; column_text leaves
a window vlm_reader.prose names. (3) A clue number boxed apart ("23", y 3163-3181) whose middle fell on the edge of the line above's band
joined that row ("Broadcasts may 23 but not eggs."): number_levelled takes its band from the line right of it. (4) The write gate kept a
held clue whose reread was clean when the file held fewer than COLUMN_GLUE_FILE weak runs: a run of two words that stands whole in another
clue's letters ("gests conviction", 7 down of 2042, in 1 down's "suggests conviction") is that clue's printed line, strong.
Due: a row read before the cutoff, one of whose verdicts is a puzzle in tools/data/spliced_pieces_puzzles.json (the 165 filed puzzles
the 12-09 census found with a neighbouring column's words in pieces, times-940 and times-2042: 167); no specific fix due. The cutoff is
the placeholder land_batch.sh stamps with the push time (as 63f61cdb21b did): until it is stamped the reason is due for every such row,
whenever it was read. scan_key and solution_key are unchanged by these edits (scan_keys over HEAD's text and the new)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose held clues hold a neighbouring column's words in pieces or after a line-end hyphen, read again so the clean clue replaces them, for every paper"
REREAD = "2026-12-10T22:24:00+00:00"  # placeholder land_batch.sh stamps with the push time: the rows read under the old reader come round again
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "spliced_pieces_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8")))
    return puzzles.set


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
