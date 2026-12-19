"""IOS_WORDS_LAST: Independent on Sunday pages whose only blocker was a count of words ("(12, 2 words)" read "12,2" on a light of 12).
12-19: of 37 such pages (all read before IOS_WORDS_COUNT, 11-15), 29 have every other light whole in their last reading (no blank, suspect
word, cut clue, count fault or clue read twice), the count light's text read, IOS_WORDS_COUNT matching its cached words and the parse giving
the light's length, and pass fetch_puzzle.write_puzzle_file's dry run. The broad reason that makes them due ("clue lost its count and the
next clue's number") wrote nothing in its last 8 indysunday reads, so the queue held them back: a list of their own is measured as a class.
Rule: the listed pages (tools/data/ios_words_last_ids.tsv) are read once more, claimed ahead of the broad reasons.
Due: a row with a verdict for a listed puzzle that is not filed, read before the stamp. Read once after the stamp."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Independent on Sunday page whose only blocker was a count of words in its enumeration (12, 2 words), read again to file it"
REREAD = "2026-12-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/ios_words_last_ids.tsv: id, shape)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "ios_words_last_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row:
        return False
    listed = [v for v in row.get("verdicts") or () if isinstance(v, dict) and v.get("id") in ids() and v.get("number") is not None]
    if not listed or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    series = fa.filing_series(fa.paper_of(row.get("edition") or ""))
    return any(fa.filed_state(series, v["number"]) is None for v in listed)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
