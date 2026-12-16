"""SECOND_LOOK_FLAGGED (fa.second_look, fa.flagged_lights, in full_read_answers): a light misread_word flags in the full read of
a paper outside CELLS_CLASSIFIED (every paper but the Times and Gale's Times: FT, Telegraph, Independent, Sunday papers, the
Guardian, TLS) is asked of the VLM once, as late_strips asks a blank light, instead of standing unchecked: checked_answers
never ran for such a paper, so misread_word (no word one letter off listed) judged nothing there and only lone_answers did.
12-16, run over the saved FT puzzles an archive filer wrote (11,861 puzzles, 325,137 lights): misread_word flags 400; 45 of them
judged by clue were about 9 wrong (TRAYELLER, RAMSKIN, HONECOMING, UPSNOT, SAREER), about 30 right (TARTARIN, TRUMPER, STRESA,
HOAD, KENSAL, CELSUS, ILION, SINON), the rest unclear. Refusing a flagged light loses more right answers than it catches, so none is refused.
Fix (read-time, full_read_answers' non-classified branch; scan boxes and keys unchanged, solution_key 432a5818529a9b11): each
flagged light with its own count, outside a linked answer, takes a strip ask (vlm_lights, the crossings' letters known). The word read
stands where the VLM spells it; the VLM's word replaces it where vlm_word took it (a listed word fitting the pattern) and it agrees with
every answer it crosses; any other word stands and is recorded in the read's stats as "doubtful" (also "secondLook", "secondTook").
Due: a row with a verdict of a puzzle in tools/data/second_look_flagged.json (stored data only: 864 filed puzzles of papers outside
CELLS_CLASSIFIED whose saved answers hold a light misread_word flags with its own count: Telegraph 352, Independent on Sunday 165,
Independent 156, Sunday Times 71, Guardian 33, TLS 33, Sunday Telegraph 26, FT 24, Nation 3; the other 305 FT pages' flagged lights were
judged by clue and are settled by ft_second_look/fixes.tsv or stand), read before the fix. A hand-read light (solutions.hand) is never
changed. Outside read_solution and scan(): no solution or scan key moves."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "answers a paper's grid reading gave that no word one letter off makes listed, asked of the VLM once instead of left unchecked"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = Path(__file__).resolve().parent.parent / "data" / "second_look_flagged.json"


def ids():
    if not hasattr(ids, "set"):
        ids.set = frozenset(json.loads(IDS.read_text()))
    return ids.set


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in ids() for v in row.get("verdicts", ())):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def waits(pid, row):
    """Listed, and its edition not read since REREAD (a slim ledger row: readAt only)."""
    import scan_queue
    return pid in ids() and scan_queue.read_before(row, scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, corrects=True, solution_fix=True, kept=True, due=due,
                waits=waits)
