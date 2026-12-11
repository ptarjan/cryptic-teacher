"""TELE_PAIR_CAPTION (fa.tele_numbered_hit, fa.tele_page_captions; 22 Gale Telegraph weekdays 1999-10-06 .. 2000-11-17 whose Quick crossword
was filed under the cryptic's number, "the clue list is the straightforward (Quickie) set, not the cryptic").
Cause: the scan's title box is the Quick's ACROSS heading, level with its "Quick Crossword" caption. The "numbered" window (the cryptic's
heading found over that box and the lists read from it) reads a band that ends at the box's top, and the caption's top lies a few px
UNDER it (4738 against 4735; 5736 against 5730), so the band held no Quick caption and tele_pair_heads, which names the cryptic's ACROSS as
the one over a caption, found none: the window fell back to the default read, the Quick's list, refused again.
Rule (any clues-above Gale paper, any year): tele_numbered_found takes the page's own Quick captions (tele_page_captions, the cached
whole-page reads tele_title_under_quick already measures) as the captions the band's heading rows stand over. Offline on cached reads:
8 of the 22 find the cryptic's heading now (their bands cached); the 12 others' bands are read at the reread.
Due: a Gale Telegraph row read before the cutoff holding a puzzle refused as the Quick set whose title box lies under the cryptic's lists."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page whose Quick set was refused as the cryptic's, the cryptic's heading found over the Quick's caption since"
REREAD = "2026-12-11T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    puzzles = {p.get("number"): p for p in (row.get("scan") or {}).get("puzzles") or () if p.get("box")}
    d = fa.CACHE / rel
    return any(v.get("cause") == "quick-set" and not v.get("wrote") and v.get("number") in puzzles
               and fa.tele_title_under_quick(d, puzzles[v["number"]]) for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
