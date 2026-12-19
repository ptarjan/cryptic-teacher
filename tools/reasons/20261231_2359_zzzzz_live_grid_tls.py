"""LIVE_GRID (fa.live_lattice, _read_page's "livegrid" window; read-time only, scan keys and solution_key unchanged): the TLS
2002-09 to 2009 page prints the day's grid LEFT of its title and the previous issue's solution grid (a third to half as wide) right
of or under the title. locate_grid's `right` looked only right of the title, so the located grid was the solution (2003-05-30
No 508: cached grid 421 px, the live grid 720 left of the title, 409 against 720 by lattice_blocks; 2008-09-05 No 754: 307
against 720), and every clue window was cut against it: "no reading parses" on 131 of the 244 TLS 2000s editions (89 with a
ruled lattice block beside the title, 42 with clue lines "on the grid").
Rule (any paper whose page measures it, no year or paper gate): a page that read nothing is read again from the widest lattice block
left of its title, level with it, LIVE_OVER_SOLUTION (1.5, locate_grid's own) times as wide as the grid it read, the clues right of it
where right_columns finds them, else under it; kept only where _read_best scores it better.
Due: the TLS rows with a verdict refused "no reading parses" whose puzzle number no puzzle file holds (34 pages: 97 of the 131
already have a whole file from tools/gale_tls_read.py). Another paper's page that
measures the same shape is offered the window by the read itself when it is read again, nothing in a verdict can name it."""
from fix_reasons import Reason

TEXT = "TLS page refused no reading parses, its grid left of the title (the larger lattice) read as the grid since"
REREAD = "2026-12-19T18:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    if "inputs" not in row or not fa.GALE_TLS.item.match(edition.split("/", 1)[0]):
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    held = fa.held_dates(fa.filing_series(fa.GALE_TLS))
    return any(v.get("refused") == "no reading parses" and not v.get("imageUnread") and v.get("number") not in held
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
