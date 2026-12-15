"""FULL_ENUMS (fa.full_read_enums: a full read's solution grid is read with the puzzle's own clue enumerations on every paper, as
Gale's Telegraph's was since 11-13 (telegraph_enums) and answers_only's always; read-time, outside read_solution's reach:
solution_key and every scan key unchanged).
12-15 audit of the 1,890 puzzles held one to three answers short with the printed solution read: 1,138/452/300. The stats of the
last read of all but 26 of the 927 FT, Independent and Sunday Times ones show no fitted count: their full read passed the grid
reader no counts, so corroborated_reads could not take a light the recogniser read whole as the run-together of its enumeration's
words (YOUR GRACE, NOT IN IT, VERS LIBRE: known() takes no phrase), nor fitted_reads / unlisted_reads a light its count fits.
A third of their blank lights are multi-word counts (FT 328 of 902, Independent 154 of 448).
Rule (every paper, no year gate, no threshold): the full read gives solved() the enumerations of the puzzle it just read; the
two-reader rule is unchanged (recogniser whole read + classifier or sure letters, the count only checks the words).
Measured on cached crops, the unchanged reader with and without the counts, same crops, 118 sampled puzzles: 11 -> 32 of 178
blank lights accepted, 14 puzzles whole, no light lost, no word changed.
Due: a row's last read (not answers-only, which had the counts) read before the cutoff, of a non-Telegraph paper (its full read
had them), with a verdict whose linked solution grid read short and not refused, the puzzle filed with an answer still blank, no
older specific reason. The reread runs the solution grid again on the cached recogniser outputs."""
from fix_reasons import Reason

TEXT = "short solution grid read again with the puzzle's own enumerations, which a full read gave only Gale's Telegraph"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    if paper.key == fa.GALE_TELEGRAPH.key:
        return False  # its full read had the counts since telegraph_fitted_due's cutoff, which rereads the earlier ones
    for v in row.get("verdicts") or ():
        s = v.get("solution")
        if (not v.get("id") or not v.get("solutionFrom") or v.get("refused") or v.get("pending") or v.get("heldTitle")
                or v.get("wrongGrid") or v.get("answersOnly") or not isinstance(s, dict) or s.get("refused")
                or not s.get("accepted", 0) < s.get("lights", 0)):
            continue
        filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
        if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
            return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, solution=True, due=due)
