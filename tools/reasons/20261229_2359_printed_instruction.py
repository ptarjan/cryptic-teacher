"""PREAMBLE_OVER / STAR_LEAD (clue_preamble; any paper whose clue column opens on lines over its ACROSS heading).
Cause (FT No 13,359, 2010-04-14, Gale HS2307277037): columns() drops every line over a column's first heading, so the instruction a
crossword prints between its title and ACROSS ("Asterisked clues have something in common and are not further defined", x 1008-1368 of
the clue window) was never filed, and ocr_clues.clean / SYMBOL_JUNK cut the "*" after a clue's number ("1 * 5 in 2 and 100 more").
Rule (page's own words): the unbroken stack of lines over the ACROSS heading, flush with its left edge, of the clue lines' size and
line pitch, ended by the title, a setter's name, a prize notice, an address, a clue; kept where two engines agree word for word
(gale_preamble.vote). A star after a clue's number stays where two readers read it. A held preamble is never replaced (keep_held_preamble).
Due: a row read before the cutoff whose cached clue-window words (CROPS/rapid, either reader) show such a stack over ACROSS."""
from fix_reasons import Reason

TEXT = "newspaper crossword printing an instruction over its ACROSS list and stars after clue numbers, read with them since"
REREAD = "2026-12-05T20:21:00+00:00"  # cutoff placeholder: the lander stamps the real minute


_PAGES = []


def pages():
    """The set of "edition:number" keys of tools/data/printed_instruction_pages.json (every page of CROPS/rapid whose cached
    clue-window words hold a voted instruction over ACROSS, clue_preamble.cached), loaded once."""
    if not _PAGES:
        import json
        from pathlib import Path
        _PAGES.append(frozenset(json.loads((Path(__file__).resolve().parents[1] / "data" / "printed_instruction_pages.json").read_text())))
    return _PAGES[0]


def due(row):
    """A Gale row (edition "GaleFT2010UKEnglish/2010-04-14", verdicts [{"number": 13359, ...}]) read before the cutoff, a verdict of
    which is not refused and whose page is in the list: no page file is opened here."""
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("Gale") or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    held = pages()
    return any(isinstance(v, dict) and v.get("number") and not v.get("refused") and f"{rel}:{v['number']}" in held
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
