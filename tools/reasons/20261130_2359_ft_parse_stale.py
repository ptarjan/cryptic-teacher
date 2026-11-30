"""FT_PARSE_STALE (reread only; no reader code changes): a Gale FT row last read BEFORE the Gale FT column fixes of 11-28/29
(FT_LEFT_HANG, FT_THREE_COLUMNS, FT_STRAY_HEAD, FT_UNCOUNTED_LINE, ONE_MISFIT, the tolerant/own/sol title reads) whose every
reader refused its clue lists "across/down clues do not parse: cannot find a clue number at: ..." (r333: 35 such rows, last read
11-14 to 11-27, none due under any reason: each landing's due() names a narrower verdict shape).
Census r332 -> r333 "refused: no reading parses" 41 -> 119 is NOT a regression: all 78 new rows were reread on 11-30 (by the
FT_STRAY_HEAD / FT_UNCOUNTED_LINE / FT_ONE_MISFIT / FT_SOL_TITLE reasons that made them due, so r332 dropped them) and refuse as
before (69 of 78 the same verdict class as their previous read; the rest were untitled/other-refusal rows now titled or read).
Evidence for the stale group, offline with the cached VLM replies (dry read of the page, no write): of 9 rows read again,
2006-11-08 No 12301 and 2008-11-12 No 12923 now parse and complete (the 11-20 / 11-15 rows refused "cannot find a clue number at:
'may lack further definition ACROSS 1 Com'" / "'and26 13 Hypnotises'"), 2003-02-14 No 11144 now parses (one blank clue), 6 refuse
as before (1974-07-25, 1984-03-26, 1990-05-23, 2005-02-14, 2008-12-24, 2004-04-21). A filed page cannot get worse by a reread.
Due: a Gale FT row read before the cutoff, refused "no reading parses" with every reader's message "(across|down) clues do not
parse: cannot find a clue number"."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page refused its clue lists unparsed (cannot find a clue number), read again since the FT column fixes"
REREAD = "2026-11-30T17:12:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

SHAPE = re.compile(r"(across|down) clues do not parse: cannot find a clue number")


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleFT(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        un = v.get("unparsed")
        if v.get("refused") == "no reading parses" and isinstance(un, dict) and un \
                and all(SHAPE.match(str(m)) for m in un.values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
