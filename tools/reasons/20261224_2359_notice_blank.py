"""NOTICE_BLANK (reason only; no new read code, scan keys and solution_key 432a5818529a9b11 unchanged): the pages NOTICE_TAIL
(20261222_2359_notice_tail.py) was written for were never due, because its due() skipped every verdict that carries a "skip".
A page left with lights "no reading laid a clue on it" is written incomplete with skip "a clue is blank: only a puzzle with every
clue goes to the corpus" (file_archive_org_puzzles, the verdict's skip when a clue is blank), so the blank rows of that shape are
exactly the ones with a skip, and `if v.get("skip")` dropped them all. r359 tally, archive.org TheGuardian 1995-98 dailies, 28
lights "no reading laid a clue on it" in the cached reader lines (ch/en5) of the 30 blank pages: 27 on pages whose cached windows
hold a competition notice line (winners / "28 days" / "solution" / prize) in the clue column (1998-03-02 20, 21, 23 down; 1998-05-04;
1998-09-07 8, 14, 16-24 down; 1998-02-07, 08-12, 08-31, 11-30; 1997-08-25, 09-13, 10-07, 11-13), 22 on pages with no cached window at
all (read before the windows were kept), 16 with the number absent from every reader's line, 4 with the number at a line start left
unlaid, 1 a joint head. Of the 10 "refused: no reading parses" rows, one (1998-04-15) holds a notice; the others' cached windows hold no
heading and no numbered line (the clue column was never cut), a separate shape. None of the 58 rows had any fix_reason.
Rule (every paper, whichever page measures a competition notice among its clue lines; unchanged from NOTICE_TAIL): a poor read that met
that layout is read again with the column restarted at the first line after a gap when a numbered clue follows, kept only if
crop_window.score is better; a filed page cannot read worse.
Due: as NOTICE_TAIL's, but a verdict skipped only because a clue is blank counts: a row read before the cutoff, no specific fix due,
a verdict (not skipped for another reason) with a light "no reading laid a clue on it" or "no reading parses", its number unfiled,
whose cached windows hold a notice line (NOTICE_TAIL's own measure)."""
import importlib.util
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left blank (clue blank, not filed) with lights no reading laid a clue on, whose clue column holds a prize notice, read again from the line after the notice, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
BLANK_SKIP = "a clue is blank"


def _notice_tail():
    spec = importlib.util.spec_from_file_location("notice_tail_measure", Path(__file__).with_name("20261222_2359_notice_tail.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def lost_verdict(v):
    """Whether verdict `v` is one NOTICE_TAIL reads again: refused for no parse, or written with a light no reading laid, its skip
    (if any) only the blank clue's."""
    skip = v.get("skip")
    if v.get("number") is None or (skip and not str(skip).startswith(BLANK_SKIP)):
        return False
    return v.get("refused") == "no reading parses" or any(
        str(why).startswith("no reading laid a clue on it") for why in (v.get("blank") or {}).values())


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    measure = None
    series = fa.filing_series(fa.paper_of(Path(rel)))
    for v in row.get("verdicts") or ():
        if not lost_verdict(v) or fa.filed_state(series, v.get("number")) is not None:
            continue
        measure = measure or _notice_tail()
        if measure.notice_cached(fa.CROPS, Path(rel).name, v.get("number")):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
