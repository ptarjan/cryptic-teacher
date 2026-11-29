"""ORDER_BLOCKER_GONE: a Gale page whose write was refused "dated D, not after <series>-N's D2" (puzzle_integrity's DATE
check at write time), read again once the filed puzzle that blocked it is no longer filed for D2.
Cause (r325, Gale Independent 1995-99, 37 rows): placement (Held.steady, LONE_ORDER_NEIGHBOUR) already steps over a lone
misnumbered neighbour, but the write gate counts the files on disk: independent-3522 (really 3552: the page of 1998-03-07,
title and "solution of" heading both read 3522/3521, its neighbours then unfiled so nothing contradicted a vouched title),
independent-2960 (1996-04-20, really 2966) and independent-2608 (1995-03-06, really 2614) each refused every page numbered
between them and their true neighbour, "not after independent-3522's 1998-03-07". independent-3661's 07-20 page was the same
(filed for the page of 1998-07-13 since), its three refused pages never read again. A refusal that names a blocker is stale
the day the blocker is renamed, redated or removed; until then a reread only refuses again.
Rule (no year or paper gate): due when a verdict's refusedWrite names a filed puzzle of this edition's series (N, D2) that the
series no longer holds for D2, read before the cutoff. The misfiled files are renamed by hand (separate commits)."""
import re

from fix_reasons import Reason

TEXT = "page refused out of date order at write with a filed neighbour since renumbered, read again"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

NAMED = re.compile(r"dated \d{4}-\d\d-\d\d, not (?:after|before) ([a-z]+)-(\d+)'s (\d{4}-\d\d-\d\d)")


def blockers(row):
    """[(series, number, date iso)] the refused writes of ledger `row` name."""
    out = []
    for v in (row or {}).get("verdicts") or ():
        out += [(s, int(n), d) for s, n, d in NAMED.findall(str(v.get("refusedWrite") or ""))]
    return out


def gone(named, held, series):
    """Whether any of `named` ([(series, number, date)]) is in `series` no longer filed for its date in `held`."""
    return any(s == series and str(held.get(n)) != d for s, n, d in named)


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    named = blockers(row)
    if not named or "inputs" not in row or not edition.startswith("Gale") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    try:
        paper = fa.paper_of(fa.CACHE / edition)
        series = fa.filing_series(paper)
        return gone(named, fa.held_dates(series), series)
    except (OSError, ValueError, KeyError, TypeError):
        return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
