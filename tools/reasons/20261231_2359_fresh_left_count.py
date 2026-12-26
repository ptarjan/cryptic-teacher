"""FRESH_LEFT_COUNT (puzzle_write.write_puzzle_file passes its generator to mend_left_counts; a write-time rule, no scan key moves).
Fault (12-10, first reads: independent-1997 "A quarter should come to nothing (0)", 2008 "... unfinished ()", 2041, 2042, 2050, telegraph-14407,
sundaytimes-597): a clue read with a lost count ("()" or "(0)") left on its words made the SHAPE gate of puzzle_integrity refuse the WHOLE new
puzzle ("ends in a count the scan's reader left on its words; cut it (source_rows.mend_left_counts)"). The writer is meant to cut it first
("run on every write, any filer"), but mend_left_counts looks at source.retrievedFrom, which a puzzle built fresh from a page does not carry
until provenance.stamp, later in write_puzzle_file: the mend did nothing for every first filing (a held file's reread got it by chance).
Rule (any paper, no year gate): the generator's channel stands for a fresh puzzle's missing retrievedFrom, so the count is cut and the rest of
the clues are filed.
Due: a row whose last verdict was refused for a count left on a clue's words (or a count the clue text ends in) and read before REREAD.
From the verdicts only."""
from fix_reasons import Reason

TEXT = ("Page whose first filing was refused whole because one clue kept a lost count ('()' or '(0)') on its words: the writer now cuts it "
        "before the SHAPE gate looks, for every paper")
REREAD = "2026-12-10T22:02:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
# The verdicts hold the gate's own words, so those written before mend_left_counts moved name fetch_puzzle.
WORDS = ("left on its words; cut it (fetch_puzzle.mend_left_counts)", "left on its words; cut it (source_rows.mend_left_counts)",
         "ends in its enumeration; enumeration.split()")


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any(w in (v.get("refusedWrite") or "") for v in row.get("verdicts") or () if isinstance(v, dict) for w in WORDS):
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
