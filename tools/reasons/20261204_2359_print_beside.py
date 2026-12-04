"""PRINT_BESIDE (fa.across_notices / notice_dropped / stray_runs in columns(); fa.count_tail_lights via glue_mended; read-time).
Fault: print beside a clue joined its words. The Independent's grey phone-help ad stands under the clue columns across a gutter;
RapidOCR's line boxes of it fell outside the windows but the Tesseract reader's words on the near side of the gutter were laid
as the last clue's words, and a clue that runs on at the top of the next column took them between its halves (independent-5647
18d "Reagan involved Can't wait Single clues 09068 446 001. All A with it", 5676 1d, 7323 23a). A graphic's letter far right of
a line joined it (times-23318 2d "against the current H trend"). Rules, from the page's own layout, no paper or year: a line box
across a gutter that the word-level reading runs on across (no gutter white) is a notice and the words of every reader inside it
leave the clue columns; a run of a row set apart by more than a gutter's reach after the row's longest run is not the clue's
(unless a count), a window of several numbered detached runs is left whole. Merge: a held clue holding its own count with words
after it takes the reread's line before the count, annotation kept (times-21877 24a).
Due: a row read before the cutoff whose verdicts name one of the puzzles below."""
from fix_reasons import Reason

TEXT = "filed clue that took print beside it (an ad, a graphic's letter, words after its count), re-read with that print left out"
REREAD = "2026-12-04T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PUZZLES = frozenset(("times-21877", "times-23264", "times-23318", "independent-5647", "independent-5676", "independent-7323",
                     "ftcryptic-10902", "independent-7497", "telegraph-20503"))


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("id") in PUZZLES for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, fix_landed=True, newest_landed=True, kept=True, due=due)
