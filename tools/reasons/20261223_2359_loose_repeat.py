"""LOOSE_REPEAT (read-time only; scan keys and solution_key 432a5818529a9b11 unchanged): MISFIT_DUPLICATE checked a misfit clue
against its own reading's laid clues only, but the loose merge lays clues from several readings: one reading's numberless pass
put a clue on a free light that another reading had already laid, by number, on a different light, so one clue stood on two lights
and one_light_each blanked both ("the same clue as N-down").
r358 tally (Gale rows, blank shapes): not a word 42, stray mark 31, stray letter 29, clue number and text 28, same clue 23 (Times
14 of them: 1944-02-11, 1948-02-09, 1948-03-22, 1948-05-28, 1948-09-30, 1974-06-05 flipped from other blanks to a "same clue" pair
in reads of 12-01, after MISFIT_ALONE/ORDER_PLACED landed; the cause is the merge, not those reasons' rules).
Rule (general, every paper whose page takes the loose merge): a clue a later reading lays by count on a free light is not laid when
its words (letters and digits, six at least) lie inside, or contain, a clue the merge already laid on another light of the same
direction; the light stays free for the readers, as before MISFIT_ALONE.
Due: a Gale row read before the cutoff whose last verdict is unfiled with a blank "the same clue as", looseLaid set, no specific fix."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a clue on two lights after two readings laid one clue, the later reading's repeat left unlaid, for every paper"
REREAD = "2026-12-02T10:09:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
