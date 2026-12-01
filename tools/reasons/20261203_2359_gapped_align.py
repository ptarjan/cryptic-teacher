"""GAPPED_ALIGN + SEE_MANY (fa.lay_loose gapped, fa.gapped_align, fa.see_readings; scan boxes and keys unchanged): a Gale page whose
grid the clues were laid on, lights left "no reading laid a clue on it" though a numberless clue's count fills them (r337: ~200
Gale Times 1930-49 rows).
Cause (cached page text): (a) a list whose clue numbers were lost has more free lights between its laid neighbours than numberless
clues (a clue lost whole), so lay_loose's one-clue-a-light rule laid none of the run; (b) a "See N" clue naming two lights
(tokens [{18},{21}], see 3, Gale 1948-06-28) was skipped because see_readings wanted one token.
Rule (general, read-time): (a) read_page reads the page again with the numberless run laid on the free lights in order when exactly
ONE order-keeping choice of lights gives every clue a light its count fills (gapped_align: none or several is no answer), and keeps
that read only when it leaves fewer blanks than the plain read (after linked_read); (b) a multi-light "See N" clue is the
cross-reference on each light it names. A page that reads whole is never read twice and a retry cannot leave a page worse.
Due: a Gale row read before the cutoff with a verdict blank "no reading laid a clue on it" and no older specific reason."""
import re

from fix_reasons import Reason

TEXT = "Gale page left lights no reading laid a clue on, a numberless clue run or a See clue naming two lights laid since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"Gale\w+?(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(str(why).startswith("no reading laid a clue on it")
               for v in row.get("verdicts") or () for why in (v.get("blank") or {}).values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
