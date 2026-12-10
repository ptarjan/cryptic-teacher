"""PRINTED_SECOND_LOOKS (fetch_puzzle.write_puzzle_file: provenance.drop_second_looks; a write-time rule, no scan key moves).
Fault (12-10, 14 refusals from 11:30: ftcryptic-9836, 9447, 9158, independent-7431, telegraph-17855, times-20779): a re-read that brings the
paper's printed answers to a model-solved held puzzle put the light in solutions.printed while the held file still listed it in
solutions.looked (second-solved) or solutions.reopened (re-solve ticket); provenance.check refuses both on a printed light, so the WHOLE
reread was refused ("PROV solutions.looked second-solved <light>, whose answer the paper printed"). The marking tools (nation_key,
mark_printed_from_readings) took the light out of both lists by hand; the filers' own write path did not.
Rule (any paper, no year gate): write_puzzle_file takes every light solutions.printed lists out of solutions.looked and solutions.reopened,
the print settling what those records doubted, so the reread is written.
Due: a row whose last verdict was refused for that finding (refusedWrite names it), read before REREAD. From the verdicts only."""
from fix_reasons import Reason

TEXT = ("Page whose reread was refused whole because a light the paper printed was still listed as second-solved or to be solved "
        "again: the writer now takes printed lights out of those lists, for every paper")
REREAD = "2026-12-10T23:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def refused(v):
    why = v.get("refusedWrite") or ""
    return "whose answer the paper printed" in why or "but the paper printed its answer" in why


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row:
        return False
    if not any(refused(v) for v in row.get("verdicts") or () if isinstance(v, dict)):
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
