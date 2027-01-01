"""The setter a crossword's title prints beside its number, read from OCR words (read time only).

Measured per paper and era (tools/data/setter_unprinted.json holds the eras that print no name):
"Set by DANTE" (FT 1988 on), "No.5466 Saturday 24 April by Phi" / "CRYPTIC CROSSWORD 7344 BY PHI" /
"The Friday Crossword by Phi No 5992" (Independent weekdays, 1996 on), "TLS Crossword 946 by Tantalus"
(TLS No 894 on). A name is taken only from the title's own neighbourhood and never from clue text."""
import datetime
import json
import re
from pathlib import Path

#: "Set by X", "by X", "BY X": the name is one capitalised word (the Independent's "Quixote", "Hypnos").
BYLINE = re.compile(r"(?i:set\s+by|compiled\s+by|\bby)\s+([A-Z][A-Za-z'’-]{2,20})\b")
#: Words that follow "by" in the title line without being a setter ("by Friday", the weekday and month names).
NOT_NAMES = frozenset(w.lower() for w in (
    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July "
    "August September October November December Solution Solutions Across Down Crossword Entries Answers "
    "The Mr Mrs").split())
UNPRINTED = Path(__file__).with_name("data") / "setter_unprinted.json"


def name_in(text):
    """The title-case setter the first "by X" of `text` names, or None."""
    for m in BYLINE.finditer(text):
        if m.group(1).lower() not in NOT_NAMES:
            return m.group(1).title()
    return None


def unprinted():
    """{paper: [{"from": date or None, "to": date or None, ...}]} the eras measured to print no setter."""
    return json.loads(UNPRINTED.read_text())["eras"]


def is_unprinted(paper, date):
    """Whether `paper` is measured to print no setter on `date` (ISO)."""
    for e in unprinted().get(paper, ()):
        if (e.get("from") is None or date >= e["from"]) and (e.get("to") is None or date <= e["to"]):
            return True
    return False


#: The words a typed note's setter line may carry ahead of the name.
NOTED = re.compile(r"^\W*(?:(?:set|compiled)\s+)?by\s+", re.IGNORECASE)


def of_typed_page(fa, copy_, page, noted=()):
    """The setter a typed filing of `copy_` takes from its page where the copy names none, for every paper: the one
    fa.byline reads at the title our scan found (`page`: edition, verdict, read_at, hit), as our own reader files it; else
    the one the typists' notes give (`noted`), only where they agree on a name the series' files already give (a misread
    names none). None else: the name is never worked out from anything but the page."""
    if copy_.get("setter"):
        return None
    series, day = copy_["id"].rsplit("-", 1)[0], str(copy_.get("date") or "")[:10]
    if page and page[3] and page[3].get("box"):
        d = fa.CACHE / page[0]
        try:
            # the leaf the title's box was measured on, which a verdict older than the scan need not name
            img = fa.page(d, page[1].get("leaf") if page[3].get("leaf") is None else page[3]["leaf"])
        except OSError:  # no picture here: a name the files or the dictionary know needs none
            img = None
        try:
            name = fa.byline(img, page[3], series, datetime.date.fromisoformat(day) if day else None)
        except AttributeError:  # the name wants a second look at the picture
            name = None
        if name:
            return name
    said = [NOTED.sub("", n).strip(" .*_").casefold() for n in noted if n]
    if not said or len(set(said)) > 1:
        return None
    return next((n for n in sorted(filter(None, fa.setters(series))) if n.casefold() == said[0]), None)
