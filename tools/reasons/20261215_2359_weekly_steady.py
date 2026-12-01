"""WEEKLY_STEADY (fa.filed_number read-time, after scan(): no scan key moves, solution_key unchanged).
r348 Gale Sunday Times refusals, 64 rows tallied: "No N is not near the N the date implies" 30 (1993-99 15 titles 275..601 are the
Concise's own series box, correct refusals; 1972-84 titles "2", "11", "28", "16064" truncated or garbled digits, left refused),
"breaks the weekly run" 19 (1965-85; the one-under titles are WEEKLY_RUN_FIXED; 4 of 1977-78 are one OVER the run, 1984-09-30 one
under with its solution heading agreeing: left refused, neighbours not proven) and "out of date order" 15 (1994 x8, 1974 x4, 1981,
1985, 1960). The 1994-02..06 eight are right titles (3535 on 02-13 .. 3552 on 06-12, the unbroken count from 3532 on 01-23) refused
against ONE stray filed neighbour: sundaytimes-3533 is dated 1994-06-19 (the page's 3553 read 3533 on a second box), so every page
from 01-30 to 06-12 sat "between 3532 and 3533". Same stray on 1994-01-30 ("3533 is already filed for 1994-06-19"). Suspected
misfiled: sundaytimes-3533 (date 1994-06-19); sundaytimes-2557 (1974-02-24) and 2245 (1968-02-25) strand the four 1974 titles.
Rule (general, every weekly Gale paper: Sunday Times, Sunday Telegraph, Independent on Sunday): a title refused as out of date order
or already filed is placed again among the filed puzzles that keep step with their neighbours' offsets from the paper's count (Held.steady:
a lone number off both flanks' offsets is a misfiled stray, not a witness), as the FT, Telegraph and Independent already were; and the Sunday
Times count test (sunday_count_off: the weekly run and its slack) counts from those steady puzzles alone. A page that only fits
after the stray is set aside files; with no stray the rule changes nothing.
Due: a Gale weekly paper's row read before the cutoff refused "out of date order", "already filed for" or "breaks the weekly run"
(number-date-mismatch), no specific fix due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale weekly page refused as out of date order / already filed / off the weekly run against one stray filed neighbour, placed among the steady filed puzzles"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
WEEKLY = ("galesundaytimes", "galesundaytelegraph", "galeindysunday")
SHAPES = (" breaks the weekly run ", " is out of date order with ", " is already filed for ")


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.paper_of(Path(rel)).key not in WEEKLY or fa.specific_fix_reason(row):
        return False
    return any(v.get("cause") == "number-date-mismatch" and any(s in str(v.get("refused")) for s in SHAPES)
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
