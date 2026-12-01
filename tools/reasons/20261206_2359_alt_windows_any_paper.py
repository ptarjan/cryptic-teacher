"""ALT_WINDOWS_ANY_PAPER (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): the alternate clue windows tried after a poor
default read and kept only if _read_best scores them better (underleft, neargrid, deepover, thirdtop, headleft/headwide, sideright) were each
gated to the one paper they were found on (deepover, thirdtop, headleft, neargrid, sideright: the Independent; underleft: FT and Independent).
General rule: each is offered to every Gale daily/Sunday cryptic paper (fa.ALT_WINDOW_PAPERS) whose page MEASURES the layout it reads (grid side,
overhang, gutter, heading position, the checks each window already makes). Kept only if better, so a filed page cannot get worse. Gates kept:
iosunder/iosframe (the IoS barred-grid reader), above (the Telegraph clues-over-grid reader), farright (papers that already read right by default),
plainunder (a decade ordering of the same windows), the Mephisto/Listener/Jumbo/TLS readers.
Due: a row of a paper newly offered a window (a Gale paper but the Independent daily) read before the cutoff whose last verdict is a parse or
blank refusal ("no reading parses", "no ACROSS and DOWN lists", 4+ blank lights), no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page refused or left blank, read again with the alternate clue windows its measured layout calls for, offered to every Gale paper since"
REREAD = "2026-12-01T07:03:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
REFUSALS = ("no reading parses", "no ACROSS and DOWN lists")
BLANK_LIGHTS = 4


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(Path(rel))
    if paper.key not in fa.ALT_WINDOW_PAPERS or paper.key == "galeindependent":
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    last = verdicts[-1]
    if last.get("refused") not in REFUSALS and len(last.get("blank") or {}) < BLANK_LIGHTS:
        return False
    return not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
