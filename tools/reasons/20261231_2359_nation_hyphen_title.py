"""nation_hyphen_titled: a Nation heading spelt "Cross-Word" (NATION_HYPHEN_TITLE; scan_anywhere's chain, outside scan(): no scan key and no solution_key moves).
Follows the first reads of the never-read Nation pages: the queue's first read of 31 NationScans194x editions (1943-49) ended "nothing filed"
with `puzzles: [], wholeUntitled` and no verdict. The cached title bands of 28 of them read the heading whole in both readers, "Cross-Word
Puzzle No. 28" (1943-09-04, 29 on 09-11, 31 on 09-25, ...), a number on its date's line of nation_anchors (1943-09-18 is No 30); NATION_TITLE
spelt the word `cr[o0]ss\\s?w[o0]rd`, which a hyphen does not match, so no heading was found on 1943-44 pages and their clue text (22-31 clue
lines with counts cached on 26 of them) stayed unread. nation_hyphen_titled reads the cached whole-page reads of both page readers with
`cr[o0]ss[\\s-]?w[o0]rd` (no year or paper gate): a line opening on that word, "Puzzle" and a small number that both readers read, within
the paper's slack of nation_expected_number, titles the page; one reader's line titles nothing.
Cached words only (no OCR run): title bands of the 31 pages: 28 matched only once the hyphen is allowed, 2 print another line ("The Crossword
Puzzle will appear", "Lewis's crossword puzzle has been"), 1 already matched.
Due: a Nation page whose scan found no puzzle and read the page whole (wholeUntitled) with no verdict, read before the cutoff, with no older
specific reason (decided by the row's own scan: no year gate); a page the fix cannot title is scanned and read as before."""
from fix_reasons import Reason

TEXT = "Nation page read with no title found (wholeUntitled, no verdict), whose heading prints Cross-Word with a hyphen, titled again"
REREAD = "2026-12-19T15:43:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (fa.paper_of(row.get("edition", "")).key == fa.NATION.key and "inputs" in row and not row.get("verdicts")
            and not scan.get("failed") and scan.get(fa.WHOLE_UNTITLED) and not scan.get("puzzles")
            and not scan.get(fa.NATION_HYPHEN_READ)):
        return False
    return row.get("scanKey") in fa.current_keys(fa.NATION) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
