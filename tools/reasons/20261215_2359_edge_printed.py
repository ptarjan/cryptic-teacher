"""EDGE_PRINTED (read-time, fa.edge_extended; scan keys and solution_key unchanged: it only carries a clue's asPrinted): the write
gate refused whole pages over "SHAPE N-down: clue.asPrinted ['speec'] is no token of the clue text 'Yet this sort of speech ...'".
Cause (12-15 census of the ledgers: SHAPE refusals 12-08..12-15 on 18 puzzles, Telegraph 13, TLS 2, FT 2, Nation 1; 17 of the 18
verdicts also name "edgeExtended"): a clue line a window cut at its right edge ends in a word piece the readers printed alike ("speec", "ty", "recol",
"gre", "contri"), which tail() keeps as the clue's asPrinted; EDGE_EXTENDED then laid the whole line from a wider window ("speech",
"tyres"), and the clue's text no longer held the token. build() filters asPrinted by the text it is given, so it never saw this.
Rule (general, every paper): the tokens asPrinted keeps are those the clue text still holds, each once (ocr_clues.printed_in), in
edge_extended where the text is rewritten, and in scan_queue.file_puzzle for any other rewrite after build (verdict "printedDropped").
The older SCHEMA "asPrinted: repeats an item" refusals (Times 8105, 17475, 15935, FT 3696, 10-22..11-13) are this rule's twin
(build's dedupe is the same helper now) and are due too.
Due: a row of any paper read before the cutoff whose verdict was refused at the write over clue.asPrinted (SHAPE no token, or
SCHEMA repeats an item), the puzzle not held, no specific fix due."""
from fix_reasons import Reason

TEXT = "page whose write the gate refused over a clue's asPrinted (a cut word's piece the longer line made whole, or a token twice), for every paper"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def refused_over_printed(why):
    """Whether the refusal message `why` names a clue.asPrinted finding."""
    why = str(why or "")
    return "refusing to write" in why and "clue.asPrinted" in why


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if not isinstance(v, dict) or not v.get("id") or not refused_over_printed(v.get("refusedWrite")):
            continue
        if not (fa.filed_state(v["id"].rsplit("-", 1)[0], v.get("number")) or (False, False))[1]:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
