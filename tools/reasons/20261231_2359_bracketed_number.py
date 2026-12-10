"""BRACKETED_NUMBER (file_archive_org_puzzles.bracketed_number, in _filed_number after mended_digit; a read-time rule, no scan key moves).
Fault (12-10, Gale Independent 1993-01..02 first reads: "No 224 is not near the 1972 the date 1993-02-02 implies", "No 2 ... 1962 ... 1993-01-21",
"No 0 ... 1993-01-20", "No 4 ... 1993-02-08"): the title's figure was read as a stump of the number, no digit slip of the date's count
(mended_digit), so the read stopped after 12-20 s and the puzzle was lost, though its filed neighbours (1993-02-01 No 1961, 02-03 No 1963) leave
that day exactly one number.
Rule (any paper, no year gate): a title far from its date's count is the one number the nearest filed neighbours either side leave the day when
they run unbroken one number an issue, the title's figures being that number's with some lost or doubled, that no filed puzzle holds for another day, with the day not held under another number, and no credible
solution heading on the page naming another puzzle; otherwise refused as before.
Due: a row with a verdict refused "is not near the" (no puzzle id) read before REREAD, whose date the filed neighbours bracket now.
From the verdicts and the filed run."""
import datetime

from fix_reasons import Reason

TEXT = ("Page whose title was refused as no number near its date's, though the filed neighbours either side leave the day exactly "
        "one number: that number is taken (Independent 1993-01..02 and any paper)")
REREAD = "2026-12-10T23:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def day_of(row):
    text = str(((row.get("scan") or {}).get("date")) or str(row.get("edition") or "").split("/")[-1])[:10]
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    titles = [v["number"] for v in row.get("verdicts") or () if isinstance(v, dict) and not v.get("id") and v.get("number") is not None
              and v.get("cause") == "number-date-mismatch" and " is not near the " in str(v.get("refused"))]
    if not titles:
        return False
    day = day_of(row)
    paper = fa.paper_of(row["edition"])
    if day is None or paper is None or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    held = fa.held_dates(fa.filing_series(paper))
    if day in held.on_day or all(fa.bracketed_number(n, day, held, paper) is None for n in titles):
        return False
    return not fa.deferring_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
