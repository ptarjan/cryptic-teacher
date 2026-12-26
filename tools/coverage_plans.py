"""What gets each missing puzzle done, in a reader's words: one plan for every
(source, cause) bucket of the coverage ledger (tools/coverage.py CAUSES), and
for the steps after a puzzle is on the site. /progress/ shows these and holds
no list of its own, so a pile that moves bucket moves plan by itself.

The page's target is every puzzle but those outside(): no free copy of them is
known. Membership is the bucket's plan alone, so a pile that is only hard to read stays in. A bucket nothing here names has no plan
(plan_key() is None): tests/test_coverage_plans.py refuses one, and the nightly
ledger wakes the room about one (coverage.unplanned).

The text is public: plain words, no tool, machine or person, and no paid archive.
It imports nothing, since the page build reads it with no ledger or corpus.
"""
import collections

#: stage: the page's stage the pile is drawn in (page_progress.STAGES).
#: state: one of STATES. owner: the room that works the pile, one of OWNERS, never shown on the page; the nightly
#: ledger wakes it when the pile stands still (coverage.stalled). text: what is being done, one or two short sentences.
Plan = collections.namedtuple("Plan", "stage state owner text")

#: The room that reads scans, and the one that fetches, files and runs the site.
SCANS, SITE = OWNERS = ("cryptic-desktop", "cryptic-crosswords")

STATES = {"running": "Running now", "next": "Next", "fix": "Being fixed", "none": "No free copy yet"}

#: What is done about every pile left out of the target (outside()); its own plan says why it is there.
OUTSIDE_PLAN = ("Every night a search looks for new free sources. When one turns up, its puzzles "
                "move into the target by themselves.")

PLANS = {
    # On the site already.
    "hints": Plan("solved", "running", SITE, "On the site. Hints are written every day."),
    "answers": Plan("filed", "running", SITE, "On the site. The answers are looked for in later papers, or worked out from the clues."),
    # Not on the site yet.
    "read": Plan("queued", "running", SCANS, "The page is downloaded and waiting to be read. These go first."),
    "reread": Plan("reread", "fix", SCANS, "The page was read, but some clues or the grid came out unclear. "
                   "The reader is being improved, then the page is read again."),
    "wrong-page": Plan("reread", "fix", SCANS, "We have that day's paper, but not the page with this crossword. The right page is being looked for."),
    "mismatch": Plan("reread", "fix", SCANS, "The puzzle was read, but its number or date does not fit the paper's. This is being sorted out."),
    "download": Plan("reread", "next", SITE, "The page is in a free newspaper archive. It is to be downloaded, then read."),
    "unlisted": Plan("reread", "next", SITE, "The free archive has the paper, but its contents list names no crossword that day. "
                     "The likely pages are tried next."),
    "grid": Plan("reread", "fix", SITE, "We have the clues, but not the grid. The grid is being worked out."),
    "blog": Plan("reread", "fix", SITE, "A solvers' blog has the clues, but no grid that fits them yet. The grid is being worked out."),
    "reprint": Plan("reread", "fix", SCANS, "Another paper reprinted it, and that page was read with gaps. It is to be read again."),
    "own-page": Plan("reread", "fix", SITE, "We have the paper's own page, but its clues and grid do not agree yet. This is being fixed."),
    "found": Plan("reread", "running", SITE, "A free copy was found. It is being added."),
    "copy": Plan("reread", "fix", SITE, "A free copy was found, but its clue list or grid came out wrong. The reader is being fixed."),
    "form": Plan("known", "none", SITE, "It is a special puzzle of a kind whose diagram or clues we do not lay out yet."),
    "book": Plan("reread", "fix", SITE, "It is in a book we have. Its pages still have to be split into puzzles, or its clues matched to a grid."),
    "loan": Plan("reread", "next", SITE, "It is in a library book that is waiting to be borrowed."),
    # State "none" is out of the target.
    "no-source": Plan("known", "none", SITE, "No free copy has been found."),
    "no-loan": Plan("known", "none", SITE, "It is in a book that no free library lends out."),
    "no-clues": Plan("known", "none", SITE, "We have found its answers or a few clues at most, not the whole puzzle."),
    "unsorted": Plan("known", "next", SITE, "Newly counted. It is sorted into a pile on the next nightly count."),
}

#: Every bucket of a source, but for the (source, cause) ones in BUCKETS.
SOURCES = {"gale": "reread", "archive.org": "reread", "trove": "reprint", "timesforthetimes": "blog",
           "bigdave44": "blog", "andlit": "copy", "ft-pdf": "own-page", "book": "book", "discovered": "found",
           "guardian": "no-clues", "none": "no-source", "crosswordclub": "no-clues", "wayback": "copy"}

BUCKETS = {
    **{(s, c): p for s in ("gale", "archive.org") for c, p in {
        "not-read": "read", "downloaded": "read", "by-hand-only": "download", "not-listed": "unlisted",
        "not-fetched": "download", "fetch-failed": "download", "no-listing": "download",
        "no-crossword-found": "wrong-page", "quick-set": "wrong-page", "prize-heading": "wrong-page",
        "read-not-filed": "mismatch", "filed-other-date": "mismatch", "number-date-mismatch": "mismatch"}.items()},
    **{(s, c): "no-clues" for s in ("timesforthetimes", "bigdave44") for c in ("answers-only", "partial-post", "no-clue")},
    ("timesforthetimes", "filed"): "found", ("bigdave44", "filed"): "found",
    ("times-feed", "cached-not-filed"): "found", ("times-feed", "not-in-feed"): "no-clues",
    ("wayback", "answers-only"): "no-clues", ("wayback", "no-capture"): "no-clues", ("wayback", "not-read"): "found",
    ("andlit", "not-fetched"): "found", ("andlit", "not-read"): "found",
    # Dead at source: only another copy helps. A form is ours to build.
    **{("andlit", c): "no-clues" for c in ("not-text", "other-puzzle", "copy-of-another")},
    **{("andlit", c): "form" for c in ("form", "no-clue-list")},
    ("ft-pdf", "not-fetched"): "download", ("ft-pdf", "not-read"): "read",
    ("trove", "canberra-reprint"): "found",
    ("guardian", "post-held"): "copy",
    **{("book", c): "loan" for c in ("no-saved-text", "no-credentials", "borrow-refused", "lending-limit",
                                     "text-not-public", "borrow-queued")},
    ("book", "not-lendable"): "no-loan",
}

#: (series, plan key) whose plan reads differently for one paper.
PAPER = {
    ("indysunday", "download"): Plan("reread", "next", SITE, "Its pages are in a free newspaper archive, so far used only for the "
                                     "paper's other Sunday crossword. They are to be downloaded, then read."),
}


def plan_key(source, cause):
    """The PLANS key of a bucket, or None when it has no plan."""
    return BUCKETS.get((source, cause)) or SOURCES.get(source)


def plan(series, key):
    """The Plan of pile `key` of `series`; KeyError when it has none."""
    return PAPER.get((series, key)) or PLANS[key]


def outside(source, cause):
    """Whether a bucket is left out of the target: no free copy of its puzzles is known. The nightly source
    search takes these (coverage.no_source)."""
    key = plan_key(source, cause)
    return key in PLANS and PLANS[key].state == "none"


def last_fell(nights):
    """{key: the day its number last fell} for the keys of the last of [(day, {key: number})], oldest first; the
    first night a key was seen where it never fell."""
    last, before = {}, {}
    for day, now in nights:
        last = {k: day if k not in before or n < before[k] else last[k] for k, n in now.items()}
        before = now
    return last
