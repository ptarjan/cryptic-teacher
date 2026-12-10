"""SECOND_VOTE (trove_solution_ocr.corroborated_reads, enum_split_word; read_framed): a solution grid read short of lights whose lights the
recogniser read whole but not surely.
Cause (Gale FT 1999-2010, 757 filed puzzles with the grid found, 310 of them one or two answers short, ftcryptic-10256 ODDDATES,
ftcryptic-7405 DENARIUS): a light needs every cell read surely (two reads at p >= 0.9, none differing) or an accepted crossing, and
the cell classifier, which could have been the second reader, ran only where trusted() (90% of 40+ accepted cells agreeing: FT is no
CELLS_CLASSIFIED print, and it passed on 40 of the 757). A light of sure letters that is the run-together of its enumeration's words
was refused by known() for a piece of three letters or fewer (ODD + ONE).
Rule (general, every paper, no year or paper gate, no new threshold): a light none of the older rules accepts is taken when the
recogniser read it whole as exactly the word, the word is one the dictionary lists (answer(), a listed word that is no surname only
cmudict holds, or its enumeration's own words), every cell read surely (or held by an accepted crossing) keeps its letter, and
each cell not read surely, or holding a clue number, is the cell classifier's top letter: two readers name the letter, the
dictionary only checks the word. The classifier need not be trusted(): on 29 FT grids (3,943 cells in lights read surely) its top
letter equals the sure one in 58%, which makes it a poor decoder but a fair second vote: where the recogniser's whole reads name
it as well, the word is a listed one and no other listed word the recogniser read whole fits the letters held (a rival: 18% wrong
against 0.7% with none), 1,902 of 1,915 cells were right. A light dropped by vetoed() or bounded() is never taken again. Never a
letter from a dictionary alone: NUPTIAIS (one piece, not listed) stays refused.
Keys: read_solution's code moved (solution_key raw d923c6c5a48968cd, solved's 5418ef30b2e78943), pinned to the keys they stood at
(432a5818529a9b11, 7b8626d90cfd4f57): no row is due by key; scan keys unchanged.
Due (every paper and year, no sample): a row read before the stamp with a linked solution grid whose blocks are the puzzle's
(SURE_BLOCKS) and a light the recogniser read whole left unaccepted (fullReads over accepted), before the rule ran (the reading's
stats carry no "corroborated" count), for a puzzle filed with answers still blank (filed_state; whole puzzles skipped), no specific fix
due, whose kept reading (CROPS/solution_reads) has no "voted" mark. solved() reads such a kept reading again once
(second_vote_stale); the rest of its kept readings stand."""
from fix_reasons import Reason

TEXT = "solution grid read short of lights the recogniser read whole, completed where the cell classifier is the second reader of each open cell or the enumeration splits a run-together"
REREAD = "2026-12-31T23:59:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    full = edition_commit.full_row(row) or row
    for r in (row, full):
        for v in r.get("verdicts") or ():
            s = v.get("solution")
            if not v.get("solutionFrom") or not v.get("id") or v.get("refused") or not isinstance(s, dict) \
                    or not fa.second_vote_short(s):
                continue
            name = str(v["solutionFrom"]).split(" leaf ")[0]
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row) \
                    and fa.second_vote_scope(name, v.get("number")):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
