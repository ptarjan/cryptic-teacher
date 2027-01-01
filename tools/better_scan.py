"""The puzzles set aside (tools/data/better_scan.tsv; Paul 2027-01-01), counted apart, outside the puzzles left.

Most are those whose only scan cannot be read whole (print cut off, blotted or shown through), set aside until a better
one turns up. One is set aside while it is unfiled and no scan of it is held beyond those judged: then the ledger counts
it as "none/cut-scan" (tools/coverage.py), and the full pass leaves its pages alone (tools/edition_queue.py). Nothing is
removed and no fetcher asks here, so a new scan arrives and is read as any other, which ends the setting aside with
nobody editing the list.

A row whose reason is BY_HAND is a puzzle that has been read and needs a fix of its own, one that would file fewer than
five puzzles: a Listener read twice, or a book's puzzle its text alone does not settle. It is counted as "none/by-hand", and its page is not read again
(tools/gale_listener.py). The filers never ask here, so each run still tries it, and only filing it ends this.
"""
import collections
from pathlib import Path

import series as series_meta

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tools" / "data" / "better_scan.tsv"

#: The reason of a puzzle set aside for work by hand, not for a better scan.
BY_HAND = "needs work by hand"

#: How the reason ends of a puzzle no scan held shows: its issue, or its page of it, was found nowhere.
ELSEWHERE = ": needs another source"

#: One row of LIST: `day` is the puzzle's print date, `scans` the scans judged: a Gale document's id, or another
#: archive.org edition ("<item>/<edition>"). A BY_HAND row names none.
#: One ending ELSEWHERE may name none, where no edition of its day is held: any scan of it then ends the setting aside.
Entry = collections.namedtuple("Entry", "id series reason day scans")


def load(path=LIST):
    """{puzzle id: Entry} of LIST."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            pid, reason, day, scans = (line.split("\t") + [""])[:4]
            out[pid] = Entry(pid, pid.split("-", 1)[0], reason, day, frozenset(scans.split()))
    return out


def number(entry):
    """The puzzle's number, or None for one known by its date."""
    n = entry.id.split("-", 1)[1]
    return int(n) if n.isdigit() else None


def waiting(entries, held):
    """The Entry values set aside still: BY_HAND, or with no scan beyond those judged (`held`, held_scans()'s answer)."""
    return [e for e in entries.values() if e.reason == BY_HAND or not held.get(e.id, set()) - e.scans]


def key_in(unit, entry):
    """`entry`'s key in a ledger of coverage.py counting by `unit`: its number, its print date, or a book's position."""
    if entry.series == "book":
        book, position = divmod(number(entry), series_meta.POSITIONS_PER_BOOK)
        return f"{book}:{position}"
    return number(entry) if unit == "numbers" else entry.day


def by_hand(series, entries=None):
    """{number} of `series`' puzzles set aside for work by hand, filed or not."""
    return {number(e) for e in (load() if entries is None else entries).values()
            if e.reason == BY_HAND and e.series == series}


def held_scans(entries, editions=None, pages=None, fetched=None, read=None):
    """{puzzle id: every scan of it held now, as Entry.scans names them}: the documents of its paper's laid-out Gale editions of its
    print date (`editions`, gale_inbox.edition_history()), its Gale product's documents of that date kept as PDFs
    (`fetched`, gale_fetch.FETCHED's rows), and the pages read as its number (`pages`, the Mephisto reader's
    ledger rows), and the editions of that date the reader knows that are not Gale's (`read`, the names in its
    ledger)."""
    if editions is None:
        import gale_inbox
        editions = gale_inbox.edition_history()
    if pages is None:
        import gale_mephisto_read
        pages = gale_mephisto_read.load_ledger(gale_mephisto_read.STORE).values()
    if fetched is None:
        import gale_fetch
        import gale_log
        fetched = gale_log.rows(gale_fetch.FETCHED)
    if read is None:
        import file_archive_org_puzzles as fa
        read = fa._scans_known(fa.ledger_of(fa.CACHE))
    by_day, by_number = collections.defaultdict(list), {}
    for e in entries.values():
        by_day[e.day].append(e)
        if e.series == "mephisto":
            by_number[str(number(e))] = e.id
    out = collections.defaultdict(set)
    for row in editions:
        item, _, day = row["edition"].rpartition("/")
        for e in by_day.get(day, ()):
            if paper_series(item) == e.series:
                out[e.id].update(s["docId"] for s in row.get("sources") or () if s.get("docId"))
    for rel in read:
        item, _, edition = rel.rpartition("/")
        for e in by_day.get(edition[:10], ()):
            if not gale_item(item) and paper_series(item) == e.series:
                out[e.id].add(rel)
    for doc, row in fetched.items():
        for e in by_day.get(row.get("date"), ()):
            if products().get(e.series) == row.get("prod", "TTDA"):
                out[e.id].add(doc)
    for row in pages:
        if (pid := by_number.get(str(row.get("number")))) and row.get("file"):
            out[pid].add(Path(row["file"]).stem.removeprefix("GALE_"))
    return out


def gale_item(item):
    """Gale's editions are told apart by their documents' ids, every other scan by its edition's name."""
    return item.startswith("Gale")


def products():
    """{series: the Gale product its pages come from}. The Mephisto's are told by its reader's own rows."""
    import gale_inbox
    return {o.series: prod for table in (gale_inbox.OTHERS, gale_inbox.SUNDAYS) for prod, o in table.items()}


def paper_series(item):
    """The series of the paper whose scans `item` (an editions folder) holds, or None. A Sunday Times edition is the
    Sunday Times crossword's: its Mephisto is read from its own page."""
    import file_archive_org_puzzles as fa
    paper = fa.filer_of(item)
    return paper and paper.series


def filed(entry):
    """Is `entry`'s puzzle on the site? One known only by its date is not asked."""
    import puzzle_paths
    n = number(entry)
    return n is not None and puzzle_paths.puzzle_path(entry.series, n).exists()


def reads_wanted(reads):
    """`reads` (the full pass's read units) without the pages of the puzzles set aside."""
    entries = load()
    could = leaves_alone(entries, {}, lambda e: False)  # by the scans judged alone: no fewer than are set aside
    if not any(could(u["rel"]) for u in reads):
        return reads  # the scans held now are listed only for a read that could be one of theirs
    alone = leaves_alone(entries, held_scans(entries), filed)
    return [u for u in reads if not alone(u["rel"])]


def leaves_alone(entries, held, on_site, series_of=paper_series):
    """A test of a plan unit's "rel": is it the page of a puzzle set aside? `on_site` says whether an Entry's puzzle is
    filed. A rel is an edition ("<item>/<date>") or a one-page PDF (its name holds the document id)."""
    aside = [e for e in waiting(entries, held) if e.reason != BY_HAND and not on_site(e)]
    days = {(e.series, e.day) for e in aside}
    judged = {s for e in aside for s in e.scans}
    docs = {d for e in aside if e.series == "mephisto" for d in e.scans}

    def test(rel):
        item, sep, edition = rel.rpartition("/")
        if sep:  # an edition new to us that is not Gale's is another copy: read
            return (gale_item(item) or rel in judged) and (series_of(item), edition[:10]) in days
        return any(d in rel for d in docs)
    return test
