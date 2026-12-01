"""LATTICE_TITLED (fa.lattice_titled in scan_anywhere, generalising FT_LATTICE's ft_lattice_titled; read-time, outside scan(), scan keys and
solution_key unchanged): r347 cluster "no verdict/no puzzle found" (Gale Telegraph 112, Sunday Times 88, FT 49, Independent 26, Sunday
Telegraph 17, Independent on Sunday 17 ...).
Cause: many such pages are right pages where the crossword is a small block among full newspaper columns (FT Saturdays bottom-left, Sunday
Times 1965-85 a small block, 1983-08-14 top-right), whose grid's ink the print round it joins, so whole-page OCR and grids_on find no grid
and no title. FT_LATTICE's answer (the page's own ruled-line lattice block, the title bands round it read) was gated to Gale FT, though it
measures a page property, not a paper.
Rule (general, no paper or year gate beyond "a Gale paper's whole newspaper page"): a page of any Gale paper (not the Times, whose pages
have their own rescans) scan() and the title rescans titled none on has the title bands round each ruled lattice block (lattice_blocks:
rules a cell long, mended, square, 0.08-0.4 of the page's width, box_lattice) read as the paper reads its titles (paper.headings,
title_heights, slack; the FT's through ft_tolerant_lines), the number kept when half the readers agree and it is within the paper's slack of
the date's. Only a page with no puzzle is moved; pages with no lattice block stay as they were (stamped LATTICE_READ, not re-due).
Due: a Gale-paper row (not the Times) read before the cutoff with no verdict, a scan (not failed) under a current key holding no puzzle and
not stamped, no older specific reason."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page of a Gale paper with no title read, its crossword block found by the page's ruled lattice and titled round it since"
REREAD = "2026-12-01T19:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (row and "inputs" in row and not row.get("verdicts") and not scan.get("failed")
            and not scan.get(fa.LATTICE_READ) and not scan.get("puzzles")):
        return False
    paper = fa.paper_of(Path(row.get("edition") or "x/x"))
    if not fa.lattice_paper(paper) or row.get("scanKey") not in fa.current_keys(paper):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
