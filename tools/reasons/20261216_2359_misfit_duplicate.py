"""MISFIT_DUPLICATE (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): MISFIT_ALONE laid a duplicate of a
laid clue on a free light by count alone, putting one clue on two lights and blanking both ("the same clue as N-down").
Ledger rows (r349 census, Gale Times, rows reread 12-01 after MISFIT_ALONE landed at 07:53): 9 pages worsened with a new "the same
clue as" pair and looseLaid one or two higher (1974-06-05, 1952-02-08, 1948-03-22, 1948-02-09, 1952-07-11, 1948-09-30, 1945-04-09,
1963-10-01 and the like); the other newly counted rows were unchanged rereads (116 same, 3 better, 2 worse by blank count).
Rule (general, any paper whose page lay_loose serves): a clue read as numberless because its number names no free light its count
fills is not laid when its words (letters and digits, six at least) lie inside, or contain, a clue the list already laid by its
number: the same print read twice stays unlaid, as before MISFIT_ALONE, so the pair is not blanked.
Due: a Gale row read before the cutoff whose last verdict is unfiled with a blank "the same clue as", looseLaid set, no specific fix."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a clue on two lights after a misfit duplicate was laid by count, the repeat left unlaid, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
    if v.get("refused") or v.get("skip") or not v.get("unfiled") or not v.get("looseLaid"):
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return any(str(w).startswith("the same clue as") for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
