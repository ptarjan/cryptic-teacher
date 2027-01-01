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

#: stage: the page's stage the pile is dated by (page_progress.STAGES). kind: the KINDS key the page counts and
#: colours it under; None only for a pile out of the target. state: one of STATES. owner: the room that works the
#: pile, one of OWNERS, never shown on the page; tools/pile_track.py wakes it when the pile stands still
#: for an hour. text: what is being done, one or two short sentences. A paper's line for a pile shows it
#: only where it says more than its kind's.
Plan = collections.namedtuple("Plan", "stage kind state owner text")

#: One kind of work left, as the page's table and bars name it: a short name, and what is being done about it.
Kind = collections.namedtuple("Kind", "name text")

#: In the order the bars are drawn.
KINDS = {
    "hints": Kind("Hints to write", "Hints are written every day."),
    "answers": Kind("Answers to find", "The answers are looked for in later papers, or worked out from the clues."),
    "read": Kind("Waiting to be read", "The pages are downloaded. These go first."),
    "download": Kind("To download", "The pages are in free newspaper archives. They are downloaded, then read."),
    "page": Kind("Page to find", "The page with the crossword is being looked for."),
    "badread": Kind("Read badly", "Clues or the grid came out unclear. The reader is being improved, then the pages "
                    "are read again."),
    "number": Kind("Number or date to sort out", "The puzzle\u2019s number or date does not fit the paper\u2019s. This is "
                   "being sorted out."),
    "grid": Kind("Grid to work out", "The grid is being worked out."),
    "new": Kind("Newly counted", "Sorted into a pile on the next nightly count."),
}


def _plan(stage, kind, state, owner, more=None):
    """A Plan of a kind of work; `more` where this pile's plan says more than its kind's."""
    return Plan(stage, kind, state, owner, more or KINDS[kind].text)


#: The room that reads scans, and the one that fetches, files and runs the site.
SCANS, SITE = OWNERS = ("cryptic-desktop", "cryptic-crosswords")

STATES = {"running": "Running now", "next": "Next", "fix": "Being fixed", "none": "No free copy yet"}

#: What is done about every pile left out of the target (outside()); its own plan says why it is there.
OUTSIDE_PLAN = ("Every night a search looks for new free sources. When one turns up, its puzzles "
                "move into the target by themselves.")

PLANS = {
    # On the site already.
    "hints": _plan("solved", "hints", "running", SITE),
    "answers": _plan("filed", "answers", "running", SITE),
    # Not on the site yet.
    "read": _plan("queued", "read", "running", SCANS),
    "reread": _plan("reread", "badread", "fix", SCANS),
    "wrong-page": _plan("reread", "page", "fix", SCANS, "We have pages of that day\u2019s paper, "
                        "but the crossword was not found on them. They are looked at by eye, or the right page is asked for."),
    "mismatch": _plan("reread", "number", "fix", SCANS),
    "clue-checks": _plan("reread", "badread", "fix", SCANS, "Every clue was read, but some words look cut or wrong. "
                         "They are checked against the page."),
    "landing": _plan("reread", "badread", "fix", SCANS, "It was read, but has not passed the last checks before it goes "
                     "on the site."),
    "download": _plan("reread", "download", "next", SITE),
    "unlisted": _plan("reread", "page", "next", SITE, "The paper\u2019s contents list names no crossword that day. "
                      "The likely pages are tried next."),
    "grid": _plan("reread", "grid", "fix", SITE),
    "blog": _plan("reread", "grid", "fix", SITE, "A solvers\u2019 blog has the clues, but no grid that fits them yet."),
    # The Canberra Times series' own pages: read, and what stopped each (file_trove_puzzles.CAUSES).
    "reprint": _plan("reread", "badread", "fix", SCANS, "The Canberra Times\u2019 page was read, but its grid and clues do "
                     "not agree. Each is settled by hand."),
    "clue-list": _plan("reread", "badread", "fix", SCANS, "The Canberra Times\u2019 clue list came out too broken to split "
                       "into clues. It needs typing from the page."),
    "canberra": _plan("reread", "page", "fix", SCANS, "The Canberra Times is thought to have reprinted it. "
                      "That copy is still to be confirmed."),
    "own-page": _plan("reread", "badread", "fix", SITE, "On the paper\u2019s own page, clues and grid do not agree yet."),
    "found": _plan("reread", "download", "running", SITE, "A free copy was found. It is being added."),
    "copy": _plan("reread", "badread", "fix", SITE, "A free copy came out with a wrong clue list or grid."),
    "form": _plan("reread", "grid", "fix", SITE, "A special puzzle whose diagram or clues we do not lay out yet."),
    "book": _plan("reread", "grid", "fix", SITE, "In a book we have. It is still to be split into puzzles, or its clues "
                  "matched to a grid."),
    # State "none" is out of the target.
    "no-source": Plan("known", None, "none", SITE, "No free copy has been found."),
    "no-issue": Plan("known", None, "none", SITE, "No issue printed or held: mostly a public holiday or a strike."),
    "no-reprint-page": Plan("known", None, "none", SITE, "The Canberra Times reprinted it, but that day\u2019s crossword "
                            "page is missing from the free archive."),
    "not-in-gale": Plan("known", None, "none", SITE, "The archive\u2019s copy of that day\u2019s paper lists no such "
                        "crossword."),
    "no-free-book": Plan("known", None, "none", SITE, "It is in a book with no free copy."),
    "cut-scan": Plan("known", None, "none", SITE, "The only scan cannot be read whole: waiting for a better one."),
    "by-hand": Plan("known", None, "none", SITE, "Its page is read, but it needs a fix of its own: set aside."),
    "no-form": Plan("known", None, "none", SITE, "Waiting for a new puzzle form: number puzzles, round grids and so on."),
    "no-clues": Plan("known", None, "none", SITE, "We have found its answers or a few clues at most, not the whole puzzle."),
    "unsorted": _plan("known", "new", "next", SITE),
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
        "read-not-filed": "landing", "clue-checks": "clue-checks",
        "filed-other-date": "mismatch", "number-date-mismatch": "mismatch"}.items()},
    **{(s, c): "no-clues" for s in ("timesforthetimes", "bigdave44") for c in ("answers-only", "partial-post", "no-clue")},
    ("timesforthetimes", "filed"): "found", ("bigdave44", "filed"): "found",
    ("times-feed", "cached-not-filed"): "found", ("times-feed", "not-in-feed"): "no-clues",
    ("wayback", "answers-only"): "no-clues", ("wayback", "no-capture"): "no-clues", ("wayback", "not-read"): "found",
    ("andlit", "not-fetched"): "found", ("andlit", "not-read"): "found",
    # Dead at source: only another copy helps. A form is ours to build.
    **{("andlit", c): "no-clues" for c in ("not-text", "other-puzzle", "copy-of-another")},
    **{("andlit", c): "form" for c in ("form", "no-clue-list")},
    ("ft-pdf", "not-fetched"): "download", ("ft-pdf", "not-read"): "read",
    ("trove", "canberra-reprint"): "canberra", ("trove", "written-not-filed"): "landing",
    **{("trove", c): "read" for c in ("not-read", "zones-arrived")},
    **{("trove", c): "download" for c in ("zones-not-fetched", "zones-partial")},
    **{("trove", c): "clue-list" for c in ("clues-dont-parse", "no-clue-lists")},
    ("none", "no-issue"): "no-issue", ("none", "no-issue-holiday"): "no-issue", ("none", "no-form"): "no-form",
    ("none", "cut-scan"): "cut-scan", ("none", "by-hand"): "by-hand",
    ("none", "not-in-gale"): "not-in-gale", ("none", "reprint-page-missing"): "no-reprint-page",
    # A book whose text is not held and only a loan would show: lent books are not copied.
    **{("book", c): "no-free-book" for c in ("no-saved-text", "no-credentials", "borrow-refused", "lending-limit",
                                             "text-not-public", "loan-only", "not-lendable")},
}

#: (series, plan key) whose plan reads differently for one paper.
PAPER = {
    ("indysunday", "download"): _plan("reread", "download", "running", SITE, "Each Sunday\u2019s page is being "
                                      "downloaded from the free archive, then it is read."),
}


def plan_key(source, cause):
    """The PLANS key of a bucket, or None when it has no plan."""
    return BUCKETS.get((source, cause)) or SOURCES.get(source)


#: The papers whose read pages SCANS finishes. Every other paper's leftovers are SITE's; SCANS still reads
#: new pages ("read") for all of them.
SCANS_PAPERS = ("listener", "canberra", "telegraph")


def plan(series, key):
    """The Plan of pile `key` of `series`; KeyError when it has none."""
    found = PAPER.get((series, key)) or PLANS[key]
    if found.stage == "reread" and found.owner == SCANS and series not in SCANS_PAPERS:
        return found._replace(owner=SITE)
    return found


def outside(source, cause):
    """Whether a bucket is left out of the target: no free copy of its puzzles is known, or the site cannot
    show their form. The nightly source search takes the former (coverage.no_source)."""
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
