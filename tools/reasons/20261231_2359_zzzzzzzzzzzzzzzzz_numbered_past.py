"""NUMBERED_PAST (the window loop of fa._read_best_windows; read-time, no scan, solution or key reads it; any clues-above paper).
Fault (12-22): a Gale Telegraph weekday of the 1960s prints its two clue lists side by side over the grid with its title BESIDE the
grid, under them. Every window built on the title reads under the lists ("no ACROSS and DOWN lists under the grid"). The window
"numbered", on the lists' own heading row, holds them, but it is the last alternate and the loop ended before it on the optional
share or the VLM cap: of 510 refused "no reading parses" Telegraph rows, 485 never listed it.
Measure (pure calls on cached words): the heading row is found over the title on about 22 of 31 such pages; from the window's
cached reads 1964-04-02 and 1968-12-17 parse with every number, 1967-04-07 with all but one. The others have reading faults
(a clue number lost), which this does not mend.
Rule: while no window read so far gives a puzzle, "numbered" is passed to like the ringed window.
Due: refused "no reading parses" with a reading that found no ACROSS and DOWN lists, some alternate window tried and "numbered" not."""
from fix_reasons import Reason

TEXT = "Page refused with no ACROSS and DOWN lists, the window on its heading row over the title never reached, read since with it"
REREAD = "2026-12-22T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not any(
            isinstance(v, dict) and v.get("refused") and v.get("cause") == "no-reading-parses"
            and v.get("windowsRefused") and "numbered" not in v["windowsRefused"]
            and any(str(why).startswith("no ACROSS and DOWN lists") for why in (v.get("unparsed") or {}).values())
            for v in row.get("verdicts") or ()):
        return False
    paper = fa.paper_of(row.get("edition") or "")
    return paper is not None and fa.clues_above_page(paper) \
        and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
