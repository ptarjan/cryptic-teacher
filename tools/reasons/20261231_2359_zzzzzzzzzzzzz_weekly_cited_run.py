"""WEEKLY_CITED_RUN (fa.weekly_cited_run in filed_number; read-time only, no scan or solution key reads it).
Fault (12-20, st30b_NOTES.md): five Gale Sunday Times pages of 1930-39 had their clean heading refused "number-date-mismatch": 1930-12-28 read
318 (printed 313), 1935-11-10 "1" (567), 1936-10-04 "6" (614), 1938-08-21 "71" (712), 1939-11-05 "75" (775). The filed puzzles either side run one a
week unbroken (sunday_implied: 313, 567, 614, 712, 775) and Gale's citation of each page names that very number. bracketed_number could not settle
them: its `implied` counts a daily's six issues a week (issues_between), so it is None for every weekly page; and "1" / "318" are no lost-figure
reading of the run's number. The end-of-function gale_cited_number override comes after placed(), which had refused the misread title first.
Rule (no paper or year named in the test): a title that is another number than the one the filed weekly run either side leaves the page, where
Gale's citation names the run's number, no filed puzzle holds it for another day and no printed solution heading vouches the title (names n - 1), is the run's
number. Two independent facts agree against the title.
Control: filed_number old vs new on 88 filed Sunday Times (1930s-2000s) and 74 filed Telegraph pages, hit read as the filed number: 162 of 162 unchanged;
a misread hit (n//10): Telegraph 74 of 74 unchanged, Sunday Times 26 of 88 newly numbered, each the filed number (none another number).
Due: a Gale Sunday Times row, current scan key, one title, every verdict number-date-mismatch, that weekly_cited_run would number; read before the cutoff."""
from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose misread heading number the filed weekly run and Gale's citation both correct, read again"
REREAD = "2026-12-21T01:50:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    return fa.weekly_cited_stale(row) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
