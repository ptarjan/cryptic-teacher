"""QUICK_FOOT (fa.quick_caption_foot, fa.quick_text_cut, fa.quick_taken): a window that ran past the cryptic's lists into the Quick
crossword under them took its clues by number ("11 To drive" for the cryptic's 11 across; telegraph-11772 filed 14 of 28 lights so,
most from the VLM's reply to the column's crop). Each reading now ends at the Quick's caption where no clue under it prints a count,
and a reread's clue replaces a held one the page prints only under that caption.
Due: a Gale Telegraph row read before the stamp with a verdict on one of HELD: the filed puzzles whose clue the page's cached
words print only under its Quick caption (fa.quick_taken over every filed Telegraph and Sunday Telegraph file, 12-24)."""
from fix_reasons import Reason

TEXT = "a Gale Telegraph puzzle filed with some of the Quick crossword's clues, its page read again cut at the Quick's caption"
REREAD = "2026-12-25T03:38:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

HELD = frozenset("telegraph-%d" % n for n in (
    4578, 4677, 4702, 4721, 4761, 5006, 5007, 5636, 5674, 5758, 5776, 5799, 5963, 6000, 6001, 6006, 6009, 6221, 6424, 6568,
    7379, 7589, 7611, 7755, 8052, 11772, 14331))


def due(row):
    """A Gale Telegraph row read before REREAD with a verdict on one of HELD."""
    rel = row.get("edition") or ""
    if not rel.startswith("GaleTelegraph") or "inputs" not in row \
            or not any(v.get("id") in HELD for v in row.get("verdicts") or ()):
        return False
    import file_archive_org_puzzles as fa
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
