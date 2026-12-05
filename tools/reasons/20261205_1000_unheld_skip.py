"""UNHELD_SKIP (read-time only; scan keys and solution_key unchanged): a page whose read skipped "already held" for a number that no file holds now.
Cause: a page filed under a number it does not print (ftcryptic-2287 off a Monday 1 Oct 1973 page printing No. 2,288; ftcryptic-5331 off the
Tuesday 31 Jan 1984 page printing No. 5,330; times-14506 off Saturday's reprint of Friday's No 14,505) held the number of the page that does
print it, and that page's read skipped as "already held" (or heldSkip: no VLM ask). Once the wrong file is dropped the right page stands
read and unfiled, and no reason names it: a skip verdict is a finished read, LOST_WRITE only tells a written verdict's file gone.
Rule (general, every paper): a verdict that skipped as already held (or took heldSkip) and was not refused or written unfiled, whose number
no file holds now, while the series holds no puzzle of the edition's date (the page's puzzle filed under another number is not lost), is read
again. It ends itself: the re-read files the page, refuses it, or writes it unfiled, and none of those is a skip of a held number.
Due: such a row, any read time."""
from fix_reasons import Reason

TEXT = "page whose read skipped its puzzle as already held, the file of that number since dropped as another page's, read to file it"


def due(row):
    import file_archive_org_puzzles as fa
    day = None
    for v in (row or {}).get("verdicts") or ():
        if v.get("refused") or not v.get("id") or v.get("number") is None or v.get("unfiled") is not None:
            continue
        if not (str(v.get("skip") or "").startswith("already held") or v.get("heldSkip")):
            continue
        series = v["id"].rsplit("-", 1)[0]
        if fa.filed_state(series, v["number"]) is not None:
            continue
        if (fa.CROPS / "unfiled" / f"{v['id']}.json").exists():
            continue
        day = day or fa._row_day(row)
        if day and day in fa._held_days(series):
            continue
        return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
