"""read_stretched_or_raw's second picture: two scans of one edition read at once wrote and moved one `<crop>.stretched.png`, so the
later read "crashed: FileNotFoundError" (queue log 12-15: GaleFT 1979-04-27, 1979-04-26, 1980-09-19, 1981-11-11). Fix: the file is
named by process. Due: a row of any paper whose verdict crashed on that file, read before the cutoff."""
from fix_reasons import Reason

TEXT = "page crashed on a solution crop its other scan was reading too, each read keeping its own file since"
REREAD = "2026-12-16T01:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    if "inputs" not in (row or {}):
        return False
    if not any(v.get("cause") == "crashed" and ".stretched.png" in str(v.get("refused") or "") for v in row.get("verdicts") or ()):
        return False
    import file_archive_org_puzzles as fa
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
