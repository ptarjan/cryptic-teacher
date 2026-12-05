"""DECODE_UNBACKED (read-time; solution_key and solved()'s key pinned, scan keys unchanged): a solution grid's light filed as
a word the cell classifier did not read.
Fault (times-2700 19-down DEARDEAR for REAPPEAR, times-581 12-across SECERNENT for LODGEMENT, times-3073 1-down ISAACER for
LEANDER, telegraph-12890 28-down PULE for STYE; the print checked on small crops of each light): classified_reads takes the
likeliest listed word its cells' probabilities make when it leads every other listed word by CLASS_MARGIN, each letter at
CLASS_FLOOR (1%): a relative test only, so a grid whose cells read weakly was completed from the word list (DEARDEAR: D at
0.01; SECERNENT: R at 0.04, N at 0.03; replayed on the cached probabilities, margins 4.1 and 4.3 over the 3.9 bar). read_framed's
take() let a lattice at blocks 0.80 file PULE (one recogniser rendering of eleven) against the lead lattice's four sure letters
S, T, V, E (unsettled() lets a word in whenever the lead's letters spell no word, its Y read V).
Rule (any paper, no year or edition gate): a word classified_reads decodes must lie under VETO_MARGIN (the margin vetoed() asks
of a light's own cells) from the classifier's likeliest letters in the cells no accepted light holds (unbacked_decode); and
another lattice's word is taken only where the lead lattice's sure letters differ from it in fewer than CLASH_MAX = 2 cells
(sure_clashes), two sure readers against one. A light the evidence cannot settle stays blank. On 80 cached Times readings 9 of
2,233 lights the classifier decodes alike (0.4%) lie over the margin, all words; 12 of the 80 hold an unbacked light by decode_stale.
Due: a Gale or Times row read before the cutoff whose last full read classified a cell (solution stats "classified"), an answer
held, no specific fix due; its kept reading is read again only where decode_stale finds an unbacked light (solved())."""
from fix_reasons import Reason

TEXT = "solution grid whose cells the classifier read, a light of which was filed as the listed word its weak cells came nearest instead of left blank, the classifier's own letters now asked to back it"
REREAD = "2026-11-19T23:59:00+00:00"


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        st = v.get("solution")
        if isinstance(st, dict) and (st.get("classified") or 0) >= 1 and v.get("answers"):
            return True
    return False


REASON = Reason(TEXT, rank=3, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
