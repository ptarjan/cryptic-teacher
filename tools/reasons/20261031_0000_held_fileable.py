"""HELD_FILEABLE: held pages whose stored copy, joined with the page's last cached reading, already files whole.
Found 12-19: of 3,440 held pages, 308 are whole on reading_whole, and 149 of those also pass every gate of fetch_puzzle.write_puzzle_file
(dry run: integrity, date, near-duplicate). 135 of the 149 were already due, 121 of them under JOIN_UNFILED, where they stand among pages
that may not file and share its one or two slots (88 of its last 130 rereads wrote a whole puzzle, one read at a time); 14 were due by nothing.
Rule: the listed pages (tools/data/held_fileable_ids.tsv) are read once more, claimed ahead of every other reason (this file sorts first) so
that the queue measures them as a class of their own and gives it the slots its yield earns. A list, not a rule over the ledger: judging
one copy costs about a second, the 3,440 held rows about an hour a plan. Left out: refused copies of filed puzzles, integrity refusals,
pages filed under a renamed id.
Due: a row with a verdict for a listed puzzle that is not filed, read before the stamp. A row is read once after the stamp.
MORE (12-19, later): the list is refreshed with the held pages that file whole on that day's code and were not listed ("whole": 13bbcc1cad5
held() keeps the pick over a stray letter, 53bbaf83574 REFERENCE_NUMBER) and the pages UNION_READS (fa.union_reads) makes whole ("union": a
light the reading leaves bad takes the stored copy's clue where a cached reader prints the same words; join_copy, so the reread files it).
A row of those two kinds has its own stamp (MORE_REREAD), so the pages already read once since REREAD are not asked twice.
ZERO (12-19): the held pages the ledger lists with no bad light (494 of 5,077 held pages with a copy and a last reading; 301 whole on that
day's code, 304 with UNION_READS). 252 of the 304 are refused by the write_puzzle_file dry run as a copy ("requested X but the page served the
clues of Y"): 142 Beelzebubs the Independent on Sunday copy of which is filed as beelzebub, 100 the clues of a stored book puzzle, the rest
another series' number. 21 pass; 16 not listed or filed; 7 read through for sense (9 left out: a stray letter or word, a bled line of print)."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "held page whose stored copy and last reading together already file whole, read again to file it"
REREAD = "2026-12-19T12:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MORE_REREAD = "2026-12-19T23:08:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
ZERO_REREAD = "2026-12-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
#: The second column of tools/data/held_fileable_ids.tsv names the batch a row was added in; each batch is asked once after its own stamp
#: ("union", "whole": MORE; "zero": held pages whose ledger lists no bad light, "many": more than three, 12-19), the first 149 after REREAD.
STAMPS = {"union": MORE_REREAD, "whole": MORE_REREAD, "zero": ZERO_REREAD, "many": ZERO_REREAD}
_IDS = None


def ids():
    """{listed puzzle id: the reason that already held it, or the batch it was added in (STAMPS)} (tools/data/held_fileable_ids.tsv: id, that reason)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "held_fileable_ids.tsv"
        try:
            _IDS = {f[0]: f[1] if len(f) > 1 else "" for f in (line.split("\t") for line in path.read_text().splitlines()[1:] if line.strip())}
        except OSError:
            _IDS = {}
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row:
        return False
    listed = [v for v in row.get("verdicts") or () if isinstance(v, dict) and v.get("id") in ids() and v.get("number") is not None]
    if not listed:
        return False
    series = fa.filing_series(fa.paper_of(row.get("edition") or ""))
    for v in listed:
        stamp = STAMPS.get(ids()[v["id"]], REREAD)
        if fa.scan_queue.read_before(row, fa.scan_queue.when(stamp)) and fa.filed_state(series, v["number"]) is None:
            return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
