"""LINKED_RUNS (file_archive_org_puzzles.lay_loose, read-time): a Gale Times page whose numberless clue run has more free
lights than clues because one clue is a LINKED clue ("1, 5 Did it indicate the right time on the old sailing ships? (9, 5)")
whose comma was lost, so its numbers read "1 5" and no number at all; lay_loose lays a numberless run only one clue a light,
so the run laid nothing and both lights stood blank "no reading laid a clue on it" (r335 GaleTimes cluster, 1930-49; sample
1947-11-22: 1 and 5 across, 9 + 5 letters, the readers' own list "Did it indicate ... (9, 5)" with no number laid).
Fix (general; no paper or year gate; scan boxes and keys unchanged, solution_key 432a5818529a9b11): in lay_loose's gap between
two laid neighbours, where the free lights of the direction outnumber the numberless clues, the clues take the free lights in
order, a clue one light or several neighbouring ones, when every clue's count is the total length of the lights it takes and
exactly ONE such split exists. A clue over several lights is laid as a linked clue on its first light (its tails read "See N"),
as lay_loose lays a numbered linked clue. Nothing that laid before changes: the branch is reached only where the older
equal-count rule found no free lights to match the clues.
Due: a Gale Times row read before the cutoff with two or more lights of one direction "no reading laid a clue on it"."""
import re

from fix_reasons import Reason

TEXT = "Gale Times page whose numberless clue run held a linked clue (its comma lost) over two lights, now laid as one linked clue"
REREAD = "2026-11-30T21:06:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleTimes\d{4}UKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        for direction in ("across", "down"):
            if sum("no reading laid" in str(why) and k.endswith("-" + direction)
                   for k, why in (v.get("blank") or {}).items()) >= 2:
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
