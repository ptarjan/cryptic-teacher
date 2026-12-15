"""BLANK_AT_WRITE (scan_queue.file_puzzle `blank_flawed`, passed by edition_commit's writer; puzzle_integrity.Finding names the lights;
a write-time rule, no scan key moves).
Fault (12-09..12-15, 373 first filings still unfiled of 519 refused; replayed on the saved readings under archiveorg-source): the write gate
refused a WHOLE reading over one clue it says to "file blank for the re-read" or "leave missing", and the other 20-30 clues never filed:
"one clue read onto 2 lights" (60 puzzles: the VLM merge or a lend laid a clue again on a second light), "one long clue on lights of both
lists with different answers" (47), "holds a stop glued to the next word / two apostrophes for a double quote / two marks in a row / a space
before a comma" (punctuation.faults, 68), "holds a run of N words of another light's clue / ends or opens on the whole of another's clue"
(interleaved columns, 56), and a clue the page's text bled into (ocr_clues.bled). The gate is right about each clue, wrong to throw the rest.
Rule (every paper, no year gate, no threshold): the write is made again with the clues the gate names blank (clue.missing, enumeration kept) and
files the rest: a repeated clue stays on the one light whose printed count fills it, else on none (ocr_clues.one_light_each's rule); a light the
held file holds words for is never blanked; the gate is asked of the puzzle as written, so a puzzle with any other finding is still refused.
The verdict records blank and blankedAtWrite; the blank clues go to the normal blank-clue reread.
Due: a row whose last verdict was refused for these findings ONLY (every finding of refusedWrite one of them) and read before REREAD. From the
verdicts only."""
import re
from fix_reasons import Reason

TEXT = ("Page whose first filing was refused whole over one clue the gate says to file blank (repeated on a second light, holding "
        "another clue's words, a stray mark): the writer now files that clue blank and writes the rest, for every paper")
REREAD = "2026-12-15T11:31:00+00:00"
#: The findings puzzle_integrity.Finding marks, as their text reads in a verdict's refusedWrite.
BLANKABLE = ("one clue read onto", "one long clue on lights of both lists", "file the clue blank for the re-read",
             "(punctuation.faults)", "or file the clue blank")
PIECE = re.compile(r"; (?=(?:[A-Z_]{3,}|\d+-(?:across|down)) )")


def blankable(why):
    """Whether every finding of refusal text `why` is one a write files blank (a clue the page's text bled into has no kind)."""
    body = why.split(": ", 1)[1] if why.startswith("refusing to write") and ": " in why else ""
    pieces = PIECE.split(body)
    return bool(body) and all(re.match(r"\d+-(?:across|down) ", p) or any(w in p for w in BLANKABLE) for p in pieces)


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any(blankable(v.get("refusedWrite") or "") for v in row.get("verdicts") or () if isinstance(v, dict)):
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
