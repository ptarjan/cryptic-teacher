"""PREAMBLE_COLUMN (clue_preamble.stack_over; any paper). Cause (FT No 11,303, 2003-08-20): the note stands one clue column wide, flush
with the clue numbers, over an ACROSS heading centred over the column, and the rule wanted it flush with the heading, in a column a
third of the window wide. Rule: flush with the clue column, ending at the next column's clue numbers; two engines agree.
Due: a row read before the cutoff whose page is in the list (cached clue-window words hold such a note; the filed puzzle none)."""
from fix_reasons import Reason

TEXT = "newspaper crossword printing an instruction one clue column wide over its ACROSS heading, read with it since"
REREAD = "2026-12-21T01:11:00+00:00"


_PAGES = []


def pages():
    """The set of "edition:number" keys of tools/data/printed_instruction_column_pages.json (every page of CROPS/rapid whose cached
    clue-window words hold a voted instruction over ACROSS, clue_preamble.cached), loaded once."""
    if not _PAGES:
        import json
        from pathlib import Path
        _PAGES.append(frozenset(json.loads((Path(__file__).resolve().parents[1] / "data" / "printed_instruction_column_pages.json").read_text())))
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
