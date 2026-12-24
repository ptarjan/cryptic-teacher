"""RUN_ON_FOOT (fa.run_on_foot): the Gale Sunday Telegraph Two-in-One (1995-2000) prints the Quick's clues run on under the cryptic's
two columns ("ACROSS 1 Incessantly (3,3,4) 6", "DOWN 1 Too (4) 2"), inside the columns' window: the page was refused "quick-set"
or filed with the cryptic's Across and the Quick's Down. Every reader's words from the first such line down are now left out.
Due: a Gale Sunday Telegraph 1993-2000 row read before the stamp whose verdict was refused "quick-set" or is one of HELD."""
from fix_reasons import Reason

TEXT = "a Gale Sunday Telegraph page read with the Quick's clues run on under the cryptic's columns, cut off at their first line since"
REREAD = "2026-12-24T10:01:00+00:00"

#: The filed Sunday Telegraphs of 1995-2000 holding the Quick's Down clues (census 12-24).
HELD = frozenset((
    1787, 1800, 1803, 1804, 1807, 1809, 1819, 1820, 1821, 1825, 1830, 1833, 1836, 1846, 1847, 1858, 1884, 1885, 1886, 1889,
    1911, 1914, 1918, 1932, 1962, 1967, 1970, 1976, 1987, 1991, 1999, 2049))


def due(row):
    """A Gale Sunday Telegraph row of 1993-2000 read before REREAD with a verdict refused "quick-set" or of a HELD number."""
    rel = row.get("edition") or ""
    if not rel.startswith("GaleSundayTelegraph") or "inputs" not in row or not "1993" <= rel.rsplit("/", 1)[-1][:4] <= "2000":
        return False
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("cause") == "quick-set" or v.get("number") in HELD for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
