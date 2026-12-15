"""ROUTE_NOTE (fa.route_note, _read_best_windows; read-time, no scan, solution or key reads it).
Fault under diagnosis (independent-326, Gale 1987-10-24): filed clues lose the ends of the ACROSS lines and whole DOWN lines
("It takes us ages when absorb oxygen in its natural" for "... when working to absorb oxygen in its natural state"), the cached
ch/en5 readings and the VLM's reply hold every word, and two rereads (12-14 09:21, 12-15 05:03) on code holding UNDER_THREE_WHITE
filed the same text. Cached words with a first window cut at x 493-513 reproduce the filed 1a exactly; no window choice tried on
cached words gives that cut (over 1428 by overhang(): cuts 560/1049, clean; indy_under_columns on the word-level reader alone: 402/570/758).
This reread makes the live read say how the winning window was chosen: the verdict's "route" (kind, words, over, right, third, split,
window edges) and one unit-log line "route <edition>: window <kind>: ...".
Due: a row read before REREAD with a verdict for a puzzle of tools/data/garbled_route_puzzles.json: independent-326 and the 11 worst
of the 144 other filed Independents whose clues lack whole words that the cached ch and en5 lines hold (unfiled_rounds/garbled_ids.tsv; eye-read precision
23 of 24): enough to name the route, the rest wait for the fix it points to. Reading them again cannot make a clue worse (improves() keeps the held file unless the reread is better)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Independent page whose clue lines lost their ends, read again to log how its window was chosen"
REREAD = "2026-12-31T23:59:00+00:00"
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "garbled_route_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8")))
    return puzzles.set


def due(row):
    if not str((row or {}).get("edition") or "").startswith("GaleIndependent"):
        return False
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
