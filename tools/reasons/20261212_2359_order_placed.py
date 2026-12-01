"""ORDER_PLACED (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): a clue laid on two lights of one direction
and filed blank on both ("the same clue as N-down"), though the readings' own order says which light it is.
Census r345 (unfiled rows, all papers): "the same clue as" 83 rows (Gale Times 26, Indy 20, FT 13, Sunday Telegraph 9, Telegraph 5,
Sunday Times 3, Indy Sunday 3, Guardian 2, FT 2), "'..': not a word" 91 (a lone reader's garbled word), "no other reading has" 133 (a
lone word). Of the Gale Times rows, 1930-49: 17 duplicate pairs, 25 non-words, 26 lone words. A pair is one reading's misread clue
number ("1" for "7") laid beside the true one; one_light_each kept neither unless exactly one light's count fitted.
The duplicate is the one whole-clue blank a measured property of the list settles; the other two are single garbled words with no
second reader's word to take (the two-reader rule stands).
Rule (general, any paper): the clues of a list print in number order, so a reading holding the clue's words under any number still has
it between its neighbours' numbers. The light of the duplicate group strictly between the nearest single-numbered clue before and after
it in that reading is where it belongs; when two readings at least agree on that one light, and none names another, fa.order_placed
puts it in one_light_each's `fits`, so that light keeps the clue and the others stay blank as before (fewer blanks, never more; no
lone reading is trusted). A group the count fit already settles is left to it.
Due: a Gale row read before the cutoff whose last verdict is unfiled, one of its blanks "the same clue as", no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a clue blank on two lights as the same clue, laid on the light the readings' list order gives it, for every paper"
REREAD = "2026-12-01T17:09:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return any(str(w).startswith("the same clue as") for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
