"""WEEKLY_LOOSE_TITLE (fa.weekly_loose_titled, outside scan(): no scan key moves): TELE_LOOSE_TITLE's rule (fa.loose_titled) run for
every Gale weekly paper that prints a solution heading, with each paper's own numbering. r343 clusters "no verdict/no puzzle found":
Gale Sunday Times (1965-69 10, 1970-74 43, 1975-79 20, 1980-84 10) and Gale Sunday Telegraph (1990-94 17); ledger rows read whole
with no title and no verdict: Sunday Times 120, Sunday Telegraph 100 (about 100 of the Sunday Times are 1960s-70s TV pages, wrong
fetches no reader can title; the rest print a solution heading).
Rule (general): when EVERY page reader prints exactly one solution heading (a word like "solution", No, a number), all give the same
number, the puzzle one more lies within the paper's slack of its date's number (Sunday Times: tools/data/sunday_times_anchors.json;
Sunday Telegraph: its own expected number) AND the filed weekly run allows it (Sunday Times: the unbroken run sunday_implied gives,
one number a week; Sunday Telegraph: suntel_run_fits' bounds between the filed neighbours), and the page holds a clue count and a
cryptic anchor under no Quick caption, the page is titled by it. Never by date alone. Stamped WEEKLY_LOOSE_LOOKED.
Due: a Gale Sunday Times / Sunday Telegraph row read whole with no title, no verdict, current scan key, not looked over by
weekly_loose_titled, which would title it off the cached reads; scanned again, then read, before the cutoff. Gale Telegraph rows are
tele_loose_title's (this reason never takes them)."""
from fix_reasons import Reason

TEXT = "Gale Sunday paper page with no title found, the solution heading every reader prints titling it since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def rescan(row):
    import file_archive_org_puzzles as fa
    if str(((row or {}).get("scan") or {}).get("item", "")).startswith("GaleTelegraph") or not fa.weekly_loose_stale(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    return rescan(row) and fa.specific_fix_reason(row) is None


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
