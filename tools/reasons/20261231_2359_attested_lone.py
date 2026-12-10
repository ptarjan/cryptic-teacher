"""ATTESTED_LONE (fa.attested_stands, called by checked_answers; outside read_solution's reach: solution_key, solved()'s code and every
scan key unchanged, checked by codes.py and keys2.py on master and this tree): a word the grid's own reader gave for a light with a
letter nothing checks (uncrossed, held_blank_unchecked) was left out whenever the cell classifier named a listed word one such letter
off (misread_rival), whatever the word.
12-10 audit of the 998 Times and Independent puzzles whose solution page is held and read and which still hold no whole answer set
(solutions_wanted status c, "edition read; solution due"): 54 Times puzzles' kept readings (solved(), CROPS/solution_reads) held a word
the verdict's "uncrossed" left out for 58 lights; 16 of those were corpus answers whose classifier rival was no corpus answer (ALIGHTED
for ALIGHTER, STRING for SYRING, RAIDER for SAIDER, LAWYER for LAWVER, KELPIES for KELLIES, GAFFED for GUNNED, MARS for MALS, POOP
for POOF), every one right by its clue; the classifier read the other letter at 0.0005-0.4 (a 1930s print's V for Y), and
vlm_stands' VLM_RIVAL_OWN floor, made for the VLM's words, kept 4 of the 16. The classifier-free path already keeps a corpus answer
(unsure_lone: 2,212 of 2,228 right).
Rule (every paper, no year gate, no threshold): the word stands when it is an attested answer (corpus answer or another puzzle's filed
one) and the rival is no corpus answer, or both are and the clue favours the word alone (definition linked, or its wordplay spelling
it). A word that is no attested answer, or whose rival is one the clue does not set aside, goes as before.
Due: a row (the edition's last full read) read before the cutoff with a linked solution reading whose stats name such lights, kept
reading holding a word for one (fa.attested_scope), the puzzle filed with answers still blank, no older specific reason. The reread
runs checked_answers on the kept reading again: no solution OCR."""
from fix_reasons import Reason

TEXT = "answers a lone letter's classifier rival left out of a solution grid's reading, kept where the word is an attested answer and the rival is none"
REREAD = "2026-12-10T16:09:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    for v in row.get("verdicts") or ():
        s = v.get("solution")
        if not v.get("solutionFrom") or not v.get("id") or v.get("refused") or not isinstance(s, dict):
            continue
        lights = fa.attested_lights(s)
        if not lights:
            continue
        name = str(v["solutionFrom"]).split(" leaf ")[0]
        filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
        if filed is not None and not filed[0] and fa.attested_scope(name, v.get("number"), lights) \
                and not fa.specific_fix_reason(row):
            return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
