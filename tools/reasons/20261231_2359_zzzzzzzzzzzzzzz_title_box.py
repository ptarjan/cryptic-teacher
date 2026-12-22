"""CITED_APART (fa.apart_blocks / fa.cited_box, fa.cited_apart_stale; scan stamp citedApart, outside scan(): scan keys and solution_key unchanged).
Fault (12-22, the 185-page census: 29 pages "citation number pinned, no title box"): a Gale Telegraph page prints its Quick's grid a few pixels under the cryptic's, and
lattice_blocks' least dilation (LATTICE_JOIN 5) joins the two into one patch that is no square, so cited_box found no block and the page ended with no puzzle. Of the 29,
16 showed the cryptic's grid as its own 15x15 block at dilations 1 and 3 (14 of them then located under the title; the other 13: six with no such block, five 1930
pages with no block at all, the one looked at holding no crossword, 1933-05-13 a scan that failed on a ValueError, 1935-03-22 with blocks already).
Rule (any paper that reaches cited_box, no year): where neither lattice_blocks nor closed_lattice_blocks finds a block, the blocks at LATTICE_APART that trove_grid
reads as 15x15 (apart_blocks), so the Quick's 13x13 is never titled for the cryptic.
Due: a Gale row of a CITED paper scanned under a current key, looked over by cited_titled with no title and no verdict, whose number the neighbouring issues settle:
scanned again once (the citedApart stamp ends the rescan), and stays due until read at or after REREAD."""
from fix_reasons import Reason

TEXT = "Gale page whose cryptic grid was joined to the grid printed under it and so never found, the two taken apart since"
REREAD = "2026-12-22T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.cited_apart_stale(row)


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    scan = row.get("scan") or {}
    titled = scan.get(fa.CITED_APART) and scan.get("puzzles") and not any(v.get("complete") for v in row.get("verdicts") or ())
    return bool(titled) or rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
