"""CROSSED_COLS_HELD (fa.neighbour_words_dropped and fa.joined_replaced's glued run, via keep_held_clues and corrected_clues; merge-time, no scan
key moves, no code written: this reread reason only makes the pages due that those rules repair).
Fault (independent-7554, 2011-01-01: 1D "Crumpled fold, bent in to reverse former style" for "... bent in former style", 2D "left in It's" for
"left in pubs", 21D "in promise" for "in cast", 18D, 19A, 23A, 4D, 16D): the clue lists stand in two columns right of the grid and the first
filing (a VLM page read, every recogniser refusing "no ACROSS and DOWN lists under the grid") laid the neighbouring column's line at the same
height in the clue. The later RapidOCR reads parse the columns apart (the raw text in archiveorg-source/<id>.json is whole), but the held
file kept the old text: the pages were not read again after neighbour_words_dropped (b798e1b4d4b, due only for 12 Times editions) and the
glued-run replacement could take the reread's clean clue. bcb2826df62 (under-grid columns) does not touch it: its under windows show no
overhang here (fa.under_overhang_cached is None) and the page's readers were clean already.
Census (12-06, held files the filer wrote against the last archiveorg-source text, 56,000 of 101,033 puzzle files in path order,
the rest NOT scanned; counting only a clue the reread has with the held words taken out, nothing gained, count kept, not annotated, no
source_clue_wrong / setter_error row): 410 puzzles, 749 lights; 161 letter-only differences and 19 clues the reread adds words to
are left out (OCR slips, the reread often the worse: "Jove"/"love", "ship"/"slip"). Of the 569 clues with words taken out, those whose
reread is the held text minus whole whitespace tokens, none of them a bracket, are 415 lights in 248 puzzles (Independent 158, FT cryptic 65,
Telegraph 11, Sunday Times 7, Beelzebub 2, Sunday Telegraph 2, Cryptic 3); the list is /data/home/.cache/unfiled_rounds/crossed_cols_1206.tsv. Checked
by eye on 15 random clues against the page crops: 13 were the print (stray letters of the grid, a neighbour's "more", "terrible noise,
brought", "initial", "Tuesday's solute"); 2 were not (ftcryptic-3267 6d "former S. American" and ftcryptic-13398 4a "(A for American?)" are
printed, the reread cut them), and those two are what the whole-token and no-bracket test removes. That test was written after seeing the two.
Rule (any paper, no year gate): no new code; the pages are read again so the merge's own checks (reread_clean, count, annotations, correction
rows) decide each clue.
Due: a row whose edition is in tools/data/crossed_cols_editions.json (237 editions whose last read was before the 12-05 02:25 UTC neighbour-words
rule) and that was read before REREAD, no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page whose held clues hold a neighbouring column's lines at the same height that the reread's clean clue lacks, the reread's clue taken over them since, for every paper"
REREAD = "2026-12-06T18:57:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "crossed_cols_editions.json"


def editions():
    if not hasattr(editions, "set"):
        editions.set = frozenset(json.loads(EDITIONS.read_text(encoding="utf-8")))
    return editions.set


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or row["edition"] not in editions():
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
