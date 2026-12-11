"""STANDS_IN_FILE, OWNED_GAIN, TRIMMED_HELD in corrected_clues (the write gate; read-time, no scan or solution key moves).
Fault (times-940, 1933-02-10, read 12-11 06:15-06:21 and times-842, 1932-10-18, 06:24-06:31, both after EDGE_OVERHANG was live): the
reread's own clues were clean ("City famed for its good temper.", "London lawbreakers used to foregather in this district of Europe.",
"Obviously they stick to their duties.", the VLM's replies the same line by line), but the filed file kept its held clues, the
neighbours' lines laid in ("City famed for its dogs are in the war-good temper, ren already hidden", "London breakers used foregather in
district of Europe, is more without us.", "I am a droll (anag.). Edward.", "He floated the first tain degree, limited company"). The reread
fills no more lights than the file holds, so it does not improves() it and only corrected_clues takes its clues, where (1) 8 down's
"hidden" stood only in the held 2 down (the reread read 2 down short), so mend_lights' drops_orphans counted it lost and kept the spliced
clue; (2) glue_mended's worse() read "to", "this" (18 down) and the note word "anag" (14 down), which stand in several clues, as words
laid in from a neighbour (gains_neighbour); (3) TRIMMED_HELD, written for exactly 940's 8 down, ran only in keep_held_clues, the
improves() gate.
Rule (any paper, no year gate): the words of the other lights' held clues stand in the file too (the clue with the most words taken
out is decided first, and a clue so replaced no longer holds its words: neighbour_words_dropped, mend_lights, trimmed_lights); a gained
run is a neighbour's when exactly ONE other clue has it; corrected_clues takes trimmed_lights' text for a held clue no other rule
replaces; a clue number after a line-end hyphen is a fault of its own (interleaved_lights), whatever run the clue shares with another
(times-1308's 25 across "Nothing gets (5). no- 13 May be seen in the thing in return" was "already held" against the clean reread).
Due: a row read before the cutoff that edge_overhang's lists name (spliced_pieces_puzzles.json, the count_spliced editions still
spliced, 1930s Times rows that joined rows and left lights blank): the reread of 12-11 06:15-06:31 ran the old gate and wrote the old
clues again. It ends when the row is read again."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clean reread was kept out of its file because a neighbouring column's words stood in the held clue (the held words of the other clues, a common gained word, the trimmed clue), read again so the clean clue replaces it"
REREAD = "2026-12-11T13:50:00+00:00"  # placeholder land_batch.sh stamps with the push time: the rows read under the old gate come round again


def sibling():
    """The edge_overhang reason's module: its held_spliced is the owner of which pages hold a neighbouring column's words."""
    if not hasattr(sibling, "mod"):
        spec = importlib.util.spec_from_file_location("reasons_stands_in_file_edge_overhang", Path(__file__).with_name("20261231_2359_edge_overhang.py"))
        sibling.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sibling.mod)
    return sibling.mod


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    edition = (row or {}).get("edition")
    if not edition or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return sibling().held_spliced(edition, [v for v in row.get("verdicts") or () if isinstance(v, dict)])


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
