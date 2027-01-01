#!/usr/bin/env python3
"""The one table that says what each crossword series IS.

Every series fact the tools need — who publishes it, what to call it, what to do
when the feed ships no setter name — lives here and nowhere else. Import it;
don't re-declare it.

Adding a series is one entry below plus, if it needs a new fetcher, one
module; no tool grows its own `== "quiptic"` branch.

The one deliberate exception is the badge tooltip in app.js: that is prose
written for a solver deciding what to attempt next, not a machine fact, and it
lives next to the code that renders it. An unlisted series there simply goes
unbadged.

The scanned books are not here either, and for the opposite reason: there are
dozens of them and the difference between two is data, not code.
tools/data/books.json is one row per physical book and this module reads it —
see the books section below.
"""
import datetime
import json
import pathlib
import re

# No series-priority field. The backfill queues by date across every series at
# once (tools/prereset_backfill.sh), and puzzle difficulty is measured per puzzle
# in tools/difficulty.py — a per-series ranking here would be a third opinion
# nothing asks for.
# setter — used only when the source publishes no byline. Absent means the
#   puzzle's setter is null: nobody is known to have set it.
# group — the heading the puzzle picker files this series under. Absent means
#   the publisher. A Sunday sister paper sets its weekday paper's, so the
#   Sunday Times sits with the Times while its publisher stays "Sunday Times".
# bylined — the source names the setter on every puzzle, so a null setter is
#   one the fetcher failed to read (tools/puzzle_integrity.py SETTER). Not
#   claimed for a puzzle read off a newspaper scan, whose page may print none.
# unbylined — {number: why} for the puzzles of a bylined series that no source
#   names a setter for (page, picture and blog all checked): they file with no
#   setter key instead of being held (Genius 84).
# unbylinedUnsolved — a puzzle of a bylined series filed unsolved (no blog post
#   to read answers or a setter from) whose article page names no setter files
#   with none: "no source names one" is a recorded state for the class, not a
#   parser miss. A puzzle some source does name a setter for still needs it.
# renumberedBelow — the series started its numbering again: numbers below this
#   are the newer run, and each run is its own sequence.
# datedFromNeighbours — the source prints no date, so the filer derives each
#   from the numbers either side and may be unable to yet. Every other series
#   must carry a date (tools/puzzle_integrity.py SHAPE and DATE).
# numberIsDate — the paper prints no number, so the stored number is the print
#   date, YYYYMMDD once this prefix is put in front of it ("" for a YYYYMMDD
#   number, "19" for YYMMDD). Every reader-facing name shows the day instead
#   (number_date()); "No 20,260,922" is a date with thousands separators.
# numberIsDayCount — the paper prints no number, so we number it ourselves:
#   the day this names is No 1 and every calendar day after it is the next
#   number (day_count_number()). It reads like any other series ("Metro Cryptic
#   No 10,072"), new fetches reproduce it from the print date alone, and it has
#   no first issue to go looking for (first_number() is None).
# dateIdsUntil — the series was once numberIsDate: each puzzle printed up to
#   this day also answers to <series>-YYYYMMDD (legacy_ids()).
# firstIssue — the number the series' first puzzle printed under, when that is
#   not 1. first_number() reads it. On a numberIsDayCount series it is the
#   oldest puzzle any source holds, where the ledger starts counting.
# formerIds — [{"prefix", "upTo"}: the puzzles numbered up to `upTo` also answer to <prefix>-<same number>;
#   {"prefix", "from", "to", "less"}: a number in from..to also answers to <prefix>-<number - less>] the ids
#   the series' puzzles had before a renumbering (legacy_ids(); ids.js legacyIds() reads the index's copy).
# lastIssue — the series has ended: this is its last number, and the coverage
#   ledger counts it as existing up to here and no further (tools/coverage.py
#   number_runs). A series without it is still running, so the ledger counts
#   it up to the number today's paper is due to carry.
# noArchive — the paper keeps no archive and every source has been swept, so
#   only the puzzles we hold are known to exist: the ledger counts those and no
#   unobtainable back catalogue (number_runs). Metro: its 481 earlier days
#   are settled as unobtainable (memory cryptic-metro-archive-ceiling).
# issuesPerWeek / knownIssue — the series prints this many numbers a week, and
#   [number, "YYYY-MM-DD"] is the newest one we know the date of beyond our
#   files (a blog's). The ledger counts forward from the later of that and the
#   highest held number, at the weekly rate (coverage.due_number), not at a
#   pace fitted over a run with wartime gaps.
# renumberedFrom — with renumberedBelow: the first number of the newer run.
# printDays — the weekdays the paper prints this series on, 0 = Monday. Measured over every filed puzzle
#   2026-12-27; a series left out (Cyclops, Genius, Listener, ...) prints on no fixed set, or its source moves
#   the odd issue. No writer may date a puzzle on another day (tools/integrity_dates.py), and no filer fits one there.
# offDays — {number: why} for the puzzles of a printDays series that really carry another weekday's date.
# specialsFrom — numbers from here up are the paper's own one-off specials
#   (the Telegraph's Christmas puzzles, 100001 on), outside the running
#   sequence: nothing counts them as the newest, a gap or a date's neighbour
#   (is_special()).
# printedTwice — {number: {"printed": P, "after": A, "date": D}}: the paper
#   printed P over two puzzles. One keeps P; the other, of day D, is filed at
#   100000 + P, is shown under P as the paper printed it (printed_number()), and
#   stands in order just after A (place()). A page of D reading P files there
#   (printed_twice_on()). It counts as a special (is_special()): the sequence holds P once.
# coverDateLead — the paper dates each issue by its cover, and the puzzle is
#   online up to this many days before that day: a file dated that far ahead
#   of today is the true print date, not a misread (tools/puzzle_integrity.py
#   SHAPE). Read through cover_date_lead(); absent means 0.
MON_TO_SAT = (0, 1, 2, 3, 4, 5)
SUNDAYS = (6,)

SERIES = {
    "cryptic": {
        "printDays": MON_TO_SAT,
        "kind": "Cryptic",
        "publisher": "Guardian",
        # The key is the Guardian's. Solvers read the label, and
        # "cryptic" names the genre rather than the paper.
        "badge": "guardian",
    },
    "quiptic": {
        "kind": "Quiptic",
        "publisher": "Guardian",
    },
    "everyman": {
        "printDays": SUNDAYS,
        "offDays": {2994: "the Guardian's site dates it Saturday 2004-02-14, between the Sundays of 2993 and 2995"},
        "kind": "Everyman",
        "publisher": "Observer",
        # The Guardian's sister paper, and published on the Guardian's site.
        "group": "Guardian",
        "bylined": True,
        # "Everyman" IS the byline — the Observer has kept the setter anonymous
        # since 1945 — so the feed ships no creator. Without this every one of
        # them has a null setter, which hides a byline the paper really prints.
        "setter": "Everyman",
    },
    # Ours. Not a paper, so it has no publisher's numbering and no feed — it is
    # here because "did we write this?" decides which rules a validator applies,
    # and that has to be a field rather than a guess about how an id is spelled.
    "authored": {
        "kind": "Cryptic",
        "publisher": "Cryptic Teacher",
        "setter": "Cryptic Teacher",
        # Reachable at ?p=<id> but listed nowhere (see unlisted()).
        "unlisted": True,
    },
    "independent": {
        "printDays": MON_TO_SAT,
        "kind": "Cryptic",
        "publisher": "Independent",
        "bylined": True,
        # The paper's cryptic ended with No 12,501; its setters moved to the
        # i Paper ("ipaper"), which numbers them in its own sequence.
        "lastIssue": 12501,
        # Wednesday 23 November 1994 (Aquila) and Thursday 24 November (Spurius)
        # both print "No. 2527"; the 25th is 2528, and 2526 is the 22nd's.
        "printedTwice": {102527: {"printed": 2527, "after": 2526, "date": "1994-11-23"}},
    },
    # The i Paper's cryptic, set by the Independent's former team: Monday to
    # Saturday, in the i's own numbering. The feed (tools/fetch_ipaper.py)
    # prints no number and no setter: the number is counted from knownIssue,
    # and fifteensquared's post title names both and wins where it exists.
    "ipaper": {
        "printDays": MON_TO_SAT,
        "kind": "Cryptic",
        "publisher": "The i Paper",
        "badge": "i paper",
        "issuesPerWeek": 6,
        "knownIssue": [4934, "2026-11-28"],
        # No paper on Christmas Day, so no number is used up.
        "noIssueOn": ["12-25"],
        # The first original puzzle; the i's earlier numbers were reprints
        # of old Independent ones, held under "independent".
        "firstIssue": 4934,
    },
    "metro": {
        # Supplied to Metro by Puzzler Digital and printed with no byline at
        # all. The paper is not a setter: unlike "Everyman" it is no byline
        # anyone signs, so these have a null setter and no byline is shown.
        "kind": "Cryptic",
        "publisher": "Metro",
        "badge": "metro",
        # Neither Metro nor Puzzler prints a number: the feed's `seqnum` is
        # empty, its image files are named by date (XC-20261011_grid.png) and
        # its pml_id is a database key that runs backwards (Sep 2026 weekdays
        # carry 1086xxx, below Oct 2025's 1080xxx-1085xxx). Metro runs the
        # cryptic every day of the week, so No N is the Nth day since Metro's
        # first edition, 16 March 1999 = No 1: 3 Apr 2025 is No 9,516 and
        # 11 Oct 2026 No 10,072. Our number, not the paper's.
        "numberIsDayCount": "1999-03-16",
        # The oldest Metro cryptic any source holds: the puzzle page's first
        # Wayback capture, 3 Apr 2025. No archive of Metro's printed puzzles
        # is known, so the ledger counts from here, not from 1999.
        "firstIssue": 9516,
        "noArchive": True,
        # Until 2026-10-11 these were numberIsDate, ids metro-YYYYMMDD.
        "dateIdsUntil": "2026-10-11",
    },
    "cyclops": {
        # Private Eye ships the grid and the clues but strips the answers -- the
        # .puz solution grid is one repeated letter -- so these are filled from
        # fifteensquared's write-ups and carry solutions.blog saying so. The
        # setter is named in the file, hence no default here.
        "kind": "Cryptic",
        "publisher": "Private Eye",
        "bylined": True,
        # Dated off the Eye's covers and its fortnightly cadence.
        "datedFromNeighbours": True,
        # Every issue is dated to a Friday and on sale from the Wednesday, the
        # .puz with it (tools/fetch_privateeye.py cover_date).
        "coverDateLead": 3,
        "badge": "cyclops",
        # A linked clue's count covers its own light, not the whole answer
        # (group_repair.PER_LIGHT_ENUMERATION).
        "perLightEnumeration": True,
    },
    # The Nation's weekly cryptic (US), 1943 to April 2020: Frank W. Lewis set
    # it for over sixty years, Joshua Kosman and Henri Picciotto from No 3197
    # (2011) to the last, No 3529. One count, the magazine's printed "Crossword
    # Puzzle No. N" (tools/nation_anchors.py dates it). Clues from the magazine's
    # article pages, which also reprinted Lewis puzzles under their original
    # numbers (the 1947-48 "Crossword Classic #N" pages are Nos N+232); the grid
    # rebuilt from the clue list, no answers (tools/fetch_nation.py); the
    # 1943-69 issues also from archive.org's page scans (tools/file_archive_org_puzzles.py
    # NATION: the per-issue items of 1943-49 and the bound half-year volumes of
    # 1943-47 and 1951-69, tools/fetch_nation_scans.py).
    "nation": {
        "kind": "Cryptic",
        "publisher": "The Nation",
        "bylined": True,
        "badge": "nation",
        "lastIssue": 3529,  # 13 April 2020
        # The ids this series' puzzles had before it was one count (legacy_ids()): the archive.org scans were
        # "nationmag-N" (every N, the same printed number), and thenation.com's "Crossword Classic #N" pages
        # (Nos 233-257) were "nation-N" from 1 to 25.
        "formerIds": [{"prefix": "nationmag", "upTo": 1327},
                      {"prefix": "nation", "from": 233, "to": 257, "less": 232}],
    },
    "globeandmail": {
        # The Globe and Mail prints it, but the byline arrives stamped
        # "©News Licensing/Times Media Limited" — it is a Times of London
        # syndication, 13x13 rather than the Times' own 15x15. Publisher is the
        # masthead a solver sees; the setter name that comes with it is real.
        "kind": "Cryptic",
        "publisher": "Globe and Mail",
        "bylined": True,
        "badge": "globe & mail",
        # It is the Times Quick Cryptic under the same number, about seven
        # weeks later, so it holds no files: each print is recorded on the
        # Quick it reprints (tools/reprints.py).
        "reprints": "timesquick",
    },
    "canberra": {
        # Read off Trove's scans of the Canberra Times (tools/fetch_trove.py,
        # tools/file_trove_puzzles.py): the London Times cryptic it reprinted
        # ~1967-85 and the Guardian's ~1986-95 ("English cryptic 715C By
        # SHED"). Neither paper's number survives in print, so the number is
        # the print date, YYMMDD; the paper's own label is in the name.
        "kind": "Cryptic",
        "publisher": "Canberra Times",
        "badge": "canberra times",
        "numberIsDate": "19",
        # Each of its puzzles is another paper's, named by source.reprintOf
        # and folded into it (tools/fold_reprints.py): see carries_reprints.
        "carriesReprints": True,
    },
    "indysunday": {
        "printDays": SUNDAYS,
        # The Independent on Sunday's own weekly sequence, ~1,900 and climbing
        # by one a week, served from the same feed as the daily (see
        # fetch_independent.py). A separate series because it is a separate
        # numbering: sharing "independent" would have put No 1,903 and No 12,438
        # in one sequence, and prev/next would have walked between them.
        #
        # Publisher stays "Independent" — the Sunday title folded into the daily
        # in 2016, and splitting it would make the archive page say "Guardian,
        # Independent, Independent on Sunday and Observer" for what a reader
        # thinks of as three papers. The kind carries the difference instead.
        "kind": "Sunday Cryptic",
        "publisher": "Independent",
        "bylined": True,
        "badge": "indy sunday",
    },
    # The Independent on Sunday's barred 12x12 puzzle (1990-2016), read off the
    # Gale pages (tools/file_archive_org_puzzles.py). Its numbers are the Prize
    # Crossword's (indysunday) a week or two later, so it is a series of its own:
    # in one, prev/next and the dates would walk between two puzzles a number.
    "beelzebub": {
        "printDays": SUNDAYS,
        "kind": "Beelzebub",
        "publisher": "Independent",
        "bylined": True,
        # Filed from fifteensquared's posts, none of which names a setter; no page held is one of these.
        "unbylined": dict.fromkeys((1106, 1110, 1124, 1148, 1331), "no name in fifteensquared's post, and no page of it is held"),
        "badge": "beelzebub",
    },
    # The Independent on Sunday's Concise, a straight (not cryptic) puzzle the
    # Gale reader filed as the cryptic before its heading was read. Kept under
    # its own numbering, opened only by a direct link: it is not a cryptic.
    "iosconcise": {
        "printDays": SUNDAYS,
        "kind": "Concise",
        "publisher": "Independent",
        "badge": "ios concise",
        "unlisted": True,
    },
    # The Times publishes no grid and no answer key online, so these are
    # filed by tools/file_times_puzzles.py from the times-for-the-times blog:
    # the clue list and answers are the blog's, the grid is rebuilt from them.
    # `blog` is the host that route reads, and what makes provenance call the
    # geometry reconstructed and the answers a write-up.
    #
    # Saturday's cryptic shares the daily's number sequence, so it files under
    # "times" the way the Guardian's prize does under "cryptic".
    "times": {
        "printDays": MON_TO_SAT,
        "kind": "Cryptic",
        "publisher": "Times",
        # The daily cryptic prints no setter's name, so the setter is null
        # and not the paper's name.
        "badge": "times",
        "blog": "timesforthetimes.co.uk",
        # The blog counts a linked clue over its own light, as Private Eye does.
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
    },
    "timesquick": {
        "printDays": MON_TO_SAT,
        "kind": "Quick Cryptic",
        "publisher": "Times",
        "badge": "times quick",
        "blog": "timesforthetimes.co.uk",
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
    },
    "timesjumbo": {
        "kind": "Jumbo Cryptic",
        "publisher": "Times",
        "badge": "times jumbo",
        "blog": "timesforthetimes.co.uk",
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
    },
    # A separate paper with its own weekly sequence, ~5,200 against the
    # daily's ~29,600.
    "sundaytimes": {
        "printDays": SUNDAYS,
        "kind": "Cryptic",
        "publisher": "Sunday Times",
        "group": "Times",
        "badge": "sunday times",
        "blog": "timesforthetimes.co.uk",
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
    },
    # The Times Crossword Club's monthly puzzle, numbered from 20,000 on its
    # own and harder than the daily. A blocked 15x15 like the daily, filed
    # from the same blog; it prints no date, so it is dated by its post.
    "timesclub": {
        "kind": "Club Monthly Special",
        "publisher": "Times",
        "badge": "times club",
        # It ran from 20,000 to 20,279 (the post of January 2024); from 270
        # (February 2024, the next month) it is numbered afresh, one run with
        # no month missing. Each numbering's dates rise on their own.
        "renumberedBelow": 20000,
        "renumberedFrom": 270,
        "firstIssue": 20000,
        "blog": "timesforthetimes.co.uk",
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
    },
    # The Times Literary Supplement's weekly crossword, a sister title of the
    # Times, bylined, and blogged on the same site.
    "tls": {
        "printDays": (4,),
        "kind": "Cryptic",
        "publisher": "Times Literary Supplement",
        "group": "Times",
        "badge": "TLS",
        "blog": "timesforthetimes.co.uk",
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
        # Posted on the-tls.com on the Wednesday, dated by the Friday issue it
        # prints in (1620: posted 2026-09-30, dated 10-02; 1621: 10-14, 10-16).
        "coverDateLead": 3,
    },
    # The Sunday Times's barred puzzle, numbered on its own: the grid's bars
    # rebuilt from the blog's numbered answers (tools/barred_grid.py).
    "mephisto": {
        "printDays": SUNDAYS,
        "kind": "Mephisto",
        "publisher": "Sunday Times",
        "group": "Times",
        "badge": "mephisto",
        "blog": "timesforthetimes.co.uk",
        "perLightEnumeration": True,
        "datedFromNeighbours": True,
    },
    # The Observer's barred Sunday puzzle, numbered on its own and always set
    # by Azed: read from the Guardian's printable copies, grid and all
    # (tools/andlit_azed.py), else the bars rebuilt from fifteensquared's
    # numbered answers (tools/azed_puzzles.py), as the Mephisto's are.
    "azed": {
        "printDays": SUNDAYS,
        "kind": "Azed",
        "publisher": "Observer",
        "group": "Guardian",
        "bylined": True,
        "setter": "Azed",
        "badge": "azed",
        "blog": "fifteensquared.net",
    },
    # The Guardian's monthly prize puzzle, a blocked grid with a trick its
    # preamble states. Clues and grid from the Guardian's printable PDF, the
    # answers from fifteensquared (tools/genius_puzzles.py).
    "genius": {
        "kind": "Genius",
        "publisher": "Guardian",
        "bylined": True,
        # The article page's byline is "Guardian staff reporter", its grid
        # picture prints none, and fifteensquared's post names nobody.
        "unbylined": {84: "no byline on the article, its grid picture or fifteensquared's post"},
        # The early puzzles with no post: the page names nobody, so they file
        # unsolved with no setter (tools/genius_puzzles.py unsolved()).
        "unbylinedUnsolved": True,
        "badge": "genius",
    },
    # The Listener: barred and thematic, its trick in a preamble, printed by
    # the BBC's magazine from 1930 and by the Times since 1991. Filed from the
    # Listener Team's archive PDFs and Wayback copies of the Times' pages
    # (tools/listener_puzzles.py); an entry that goes in altered files what is
    # entered, the clue's own word in its `alteration`.
    "listener": {
        "kind": "Listener",
        "publisher": "Listener",
        "group": "Times",
        # fifteensquared's write-up of No 4,930.
        "issuesPerWeek": 1,
        "knownIssue": [4930, "2026-08-14"],
        "badge": "listener",
    },
    # The FT prints no grid a script can reach, so tools/ft_puzzles.py files
    # these from fifteensquared's write-ups, the grid rebuilt from their clue
    # numbers as the Times' is. Saturday's prize shares the weekday numbering.
    "ftcryptic": {
        "printDays": MON_TO_SAT,
        "kind": "Cryptic",
        "publisher": "Financial Times",
        "bylined": True,
        # Dated off the blog's post days (tools/ft_puzzles.py print_dates).
        "datedFromNeighbours": True,
        "badge": "FT",
        "blog": "fifteensquared.net",
    },
    # The Telegraph's archive is paywalled, so these four are filed by
    # tools/file_telegraph_puzzles.py from bigdave44.com the way the Times's
    # are from its blog. The back-page cryptic prints no setter's name, so its
    # setter is null; the Toughies are always bylined, and the blog names them.
    # Saturday's prize cryptic shares the daily's number sequence. A prize
    # puzzle whose hints post is missing is dated off its neighbours.
    "telegraph": {
        "printDays": MON_TO_SAT,
        "kind": "Cryptic",
        "publisher": "Telegraph",
        "badge": "telegraph",
        "datedFromNeighbours": True,
        "specialsFrom": 100000,
        "blog": "bigdave44.com",
    },
    "toughie": {
        "printDays": (1, 2, 3, 4),
        "offDays": {1106: "Saturday 2013-12-21, the crossword's hundredth birthday: bigdave44.com's post of that day "
                          "says \"exactly 100 years ago today\""},
        "kind": "Toughie",
        "publisher": "Telegraph",
        "badge": "toughie",
        "bylined": True,
        "unbylined": {2875: "Telegraph bucket byline empty; bigdave44.com posted no Toughie on "
                            "2022-06-23; no web page names its setter (searched 2026-10-12)"},
        "datedFromNeighbours": True,
        "specialsFrom": 100000,
        "blog": "bigdave44.com",
    },
    # The Sunday Telegraph's two have their own weekly sequences, ~3,400 and
    # ~240 against the daily's ~31,300. A separate paper, picked beside the
    # daily's.
    "sundaytel": {
        "printDays": SUNDAYS,
        "kind": "Cryptic",
        "publisher": "Sunday Telegraph",
        "group": "Telegraph",
        "badge": "sunday telegraph",
        "datedFromNeighbours": True,
        "specialsFrom": 100000,
        "blog": "bigdave44.com",
    },
    "sundaytough": {
        "printDays": SUNDAYS,
        "kind": "Toughie",
        "publisher": "Sunday Telegraph",
        "group": "Telegraph",
        "badge": "sunday toughie",
        "bylined": True,
        "datedFromNeighbours": True,
        "blog": "bigdave44.com",
    },
}

# --------------------------------------------------------------------- books
#
# THE WHOLE SHELF IS ONE SERIES. `book` covers every scanned printed book here
# — one key, one badge, one pill and one colour however many books arrive —
# and WHICH book a puzzle came out of lives in its number:
# book_index * 1000 + position. book-3018 is the eighteenth puzzle of the
# book registered as index 3, and display_number() prints it as "Penguin book
# 5 No 18" off the registry. A key per book would hand a reader choosing what to
# solve next a list of publishers' imprints rather than a list of crosswords.
#
# THE BOOKS ARE NOT IN THIS FILE. tools/data/books.json is the registry: one
# row per PHYSICAL BOOK, carrying its archive.org identifier, the volume number
# its own cover prints, the shelf label a reader sees, the publisher, the
# printed title, the lead its puzzles are named with, and a stable book_index.
# This module reads it, and app.js reads it too through the copy
# tools/fetch_puzzle.py --reindex writes into puzzles/index.json.
#
# NOTHING HAND-COPIES A ROW. Two copies of one fact is how a shelf comes to
# be spelled two ways — one of them on the page a reader is looking at.
#
# THE INDEX IS NOT THE VOLUME. A book_index is this repo's, permanent and never
# reused; a volume is the number the BOOK prints on itself, and two publishers'
# volume 2 are different books. The index is in the number so that one key can
# cover the shelf; the volume is on the page so that a reader can find the
# book. Neither is ever read as the other — volume_of() goes through the row.
#
# The books still have to be kept apart: every book numbers its own puzzles
# from 1, so one flat sequence would put dozens of different puzzles at No 3 and
# walk prev/next from the Herald into the Daily Mail. The NUMBER does that, and
# nothing else has to.
#
# AN INTEGER, NOT A DECIMAL. `number` is a JSON number and String(5.10) is
# "5.1", so a book's puzzles 1 and 10 would collide in app.js's BY_NUMBER
# resolver and in build_seo_pages.legacy_redirects(). The integer also leaves
# every \d+ regex, int() and String() key in the repo working untouched:
# parse_id() below, tools/smoke_test.js's /^[a-z0-9]+-\d+\.json$/ over every
# filename, sync/ids.js's grammar (generated from ID_* below) over every vote id.
POSITIONS_PER_BOOK = 1000

# How a book's grids end their lights, a row's `grid`: black squares, or bars
# between letter cells (the Listener's).
GRIDS = ("blocked", "barred")

BOOKS_FILE = pathlib.Path(__file__).resolve().parent / "data" / "books.json"


def _load_books():
    """The registry, checked on the way in.

    Every rule here is one a wrong row would otherwise break silently and a
    long way from the row: a reused book_index points a saved grid, a vote and
    an indexed URL at another book's crossword, and a volume that has drifted
    out of the title beside it names the wrong book on a page that exists to
    say which book it is. Checked at import, which is the cheapest moment —
    before anything has filed a puzzle against a bad row.
    """
    rows = json.loads(BOOKS_FILE.read_text(encoding="utf-8"))["books"]
    by_index, by_identifier = {}, {}
    for row in rows:
        index, identifier = row["book_index"], row["identifier"]
        where = f"tools/data/books.json: book_index {index} ({identifier})"
        if index < 1:
            raise ValueError(f"{where}: a book_index starts at 1")
        if index in by_index:
            raise ValueError(
                f"{where} is already {by_index[index]['identifier']}. A "
                f"book_index is the high half of every puzzle number in its "
                f"book, so it is never reused — retire it with the book")
        if identifier in by_identifier:
            raise ValueError(
                f"{where} is registered twice, as book_index "
                f"{by_identifier[identifier]['book_index']} as well. One scan "
                f"is one book")
        # The volume is the number the BOOK prints on itself, and shelf and
        # kind have it written into them by the accessors below rather than
        # carried beside them a second time. `title` and `name` cannot be
        # built that way — a title is the publisher's own sentence, and the
        # papers that print several lines word theirs differently — so the two
        # that do hold it spelled out are checked against it instead.
        # A STANDALONE book prints no number and has no `volume` (nor `was`:
        # no id was ever issued under a per-book key); its title and name
        # carry no number either. A row that has a volume is checked as ever.
        if "volume" in row:
            volume = str(row["volume"])
            if volume not in row["title"]:
                raise ValueError(f"{where}: volume {volume} is nowhere in its "
                                 f"title {row['title']!r}; one of the two is wrong")
            if not row["name"].endswith(volume):
                raise ValueError(f"{where}: name {row['name']!r} has to end in "
                                 f"volume {volume} — puzzle_name() appends "
                                 f"\" No <position>\" to it")
        elif "was" in row:
            raise ValueError(f"{where}: `was` is the legacy id key of a numbered "
                             f"book; a standalone book (no volume) has none")
        if not (isinstance(row.get("published"), int)
                and 1000 <= row["published"] <= 9999):
            raise ValueError(f"{where}: published {row.get('published')!r} has "
                             f"to be the imprint page's year as an integer — "
                             f"it becomes every puzzle's `year`")
        if row.get("grid") not in GRIDS:
            raise ValueError(f"{where}: grid {row.get('grid')!r} has to be one of "
                             f"{', '.join(GRIDS)} — it decides which builder can "
                             f"place the book's puzzles from their answers")
        by_index[index] = row
        by_identifier[identifier] = row
    return by_index


# A puzzle holds `date`, the calendar day its paper printed it as "YYYY-MM-DD"
# in the paper's own timezone, or `year`, an integer, for a book whose imprint page prints only
# the year; never both. A paper puzzle not yet dated off its neighbours holds
# neither. Readers that need its day or its year ask here.


def puzzle_day(puzzle):
    """The puzzle's calendar day as a datetime.date: its `date` ("YYYY-MM-DD"),
    or a book puzzle's `year` as its 1 January. None when it holds neither.
    Every reader of a puzzle's date goes through here; sort with
    `puzzle_day(p) or datetime.date.min`."""
    if "year" in puzzle:
        return datetime.date(puzzle["year"], 1, 1)
    if not puzzle.get("date"):
        return None
    return datetime.date.fromisoformat(puzzle["date"])


def puzzle_year(puzzle):
    """The puzzle's year: its `year`, or the year of its `date`. None when it
    holds neither."""
    day = puzzle_day(puzzle)
    return day.year if day else None


BOOKS = _load_books()
BOOK_BY_IDENTIFIER = {row["identifier"]: row for row in BOOKS.values()}

# ONE ENTRY FOR THE SHELF. A publisher's printed lines — Pan's "Cryptic
# Crossword Book" and Pan's "Big Book" — are a real distinction, but it belongs
# on the row that names the book and not on a key that also decides a badge, a colour
# and a chip in the picker. tools/data/books.json carries it, in the title and
# in the shelf label, where a reader can see it.
#
# `book` is not a key any feed could take, and it does not have to be: is_book()
# is asked of this table, never pattern-matched off the key.
#
# KEYS ARE 2-12 LETTERS OR DIGITS (ID_SERIES): sync/ids.js matches a vote id
# with the same grammar, and puzzle_id() asserts it, so a key outside that shape
# fails loudly instead of quietly dropping this shelf's votes on the floor.
BOOK_SERIES = "book"
SERIES[BOOK_SERIES] = {
    # No "kind" and no "publisher": both are the BOOK's, and kind() and
    # publisher() read them off the row. The crawlable page's heading is
    # "{publisher} {kind} Crossword No {position}", so a shelf-wide answer to
    # either would put the wrong paper or the wrong book on every book's pages.
    "badge": "book",
    # officialKey is "never" for the whole shelf: these are out-of-print
    # reprint collections that number their puzzles from 1 in the book, so a
    # puzzle here carries no paper number and no date and there is nothing a
    # publisher could ever serve an answer key AGAINST. The book's own printed
    # answer grids are page images no job can read (see file_penguin_puzzle.py). Stated once and copied
    # onto each puzzle as solutions.officialKey by whichever route fills
    # the grid — a puzzle that lost it would have tools/build_seo_pages.py
    # promise a reader that official answers replace ours "as soon as those
    # appear", which is a promise nothing can keep.
    "officialKey": "never",
    # What makes this a book series, asked of the table rather than of the key.
    "books": True,
}

# Unlisted falls back to the Guardian cryptic, which is right both for the daily
# and for the Saturday prize that shares its number sequence and is recorded
# under the same series name.
DEFAULT = SERIES["cryptic"]


def meta(series):
    return SERIES.get(series or "cryptic", DEFAULT)


def unlisted(series):
    """Whether this series' puzzles open only by a direct ?p=<id> link.

    index_build.reindex() files them under the index's `unlisted` key instead
    of `puzzles`, so every page, sitemap, listing, picker and notification that
    walks `puzzles` never sees them; build_seo_pages.py writes them no page, and
    app.js marks them noindex when one is open.
    """
    return bool(meta(series).get("unlisted"))


#: Series kinds whose puzzles are straight (definition-only) crosswords.
NON_CRYPTIC_KINDS = {"Concise"}


def is_cryptic(series):
    """Whether this series' puzzles are cryptics, by its `kind`: a Concise has
    definitions and no wordplay, so there is nothing to annotate or rate."""
    return meta(series).get("kind") not in NON_CRYPTIC_KINDS


def print_days(series):
    """The weekdays `series` prints on (`printDays`), or None where it keeps to no fixed set."""
    return meta(series).get("printDays")


def prints_on(series, number, day):
    """Whether the paper can have printed `series` `number` on `day`'s weekday. A special (is_special), a puzzle
    of offDays and a series without printDays may carry any day."""
    days = print_days(series)
    return (days is None or day.weekday() in days or is_special(series, number)
            or number in meta(series).get("offDays", {}))


def is_special(series, number):
    """Whether `number` is one of `series`' one-off specials (`specialsFrom`) or
    the second puzzle of a number the paper printed twice (`printedTwice`),
    outside its running sequence. A puzzle whose number is not known is not a special."""
    if number in meta(series).get("printedTwice", {}):
        return True
    low = meta(series).get("specialsFrom")
    return series in SERIES and low is not None and number is not None and number >= low


def printed_number(series, number):
    """The number the paper printed over this puzzle: its own, but for the
    second puzzle of a number printed twice (`printedTwice`)."""
    row = meta(series).get("printedTwice", {}).get(int(number))
    return row["printed"] if row else int(number)


def printed_twice_on(series, number, day):
    """The number the second puzzle of a number printed twice is filed at, for a page of `day` that reads `number`
    (the printed one, or that puzzle's own); None for every other page."""
    for own, row in meta(series).get("printedTwice", {}).items():
        if row["date"] == str(day) and number in (own, row["printed"]):
            return own
    return None


def first_number(series):
    """The number the series' first puzzle printed under: `firstIssue`, else
    1. None where the series has no first issue of its own: a number that is a
    date or our own day count, a reprint under another series' numbers, the book shelf (each book is
    a run of positions) and our own unlisted puzzles."""
    m = meta(series)
    if (series not in SERIES or is_book(series) or "numberIsDate" in m
            or "numberIsDayCount" in m or m.get("reprints") or m.get("unlisted")):
        return None
    return m.get("firstIssue", 1)


def is_first_issue(pid):
    """Whether the id names its series' first puzzle. False for anything that
    is not <series>-<number>."""
    m = re.fullmatch(r"([a-z0-9]+)-(\d+)", str(pid))
    return bool(m) and int(m.group(2)) == first_number(m.group(1))


def kind(series, number=None):
    """The noun for this puzzle: "Cryptic", "Quiptic", "Penguin Book 5 Cryptic".

    A book series needs the number, because the book is in it and the book is
    what the heading has to name. Refusing rather than defaulting: a caller
    that forgot the number would otherwise name a different book on a page
    whose whole job is saying which puzzle it is.
    """
    if not is_book(series):
        return meta(series)["kind"]
    row = book_row(series, _require_number(series, number, "kind"))
    if "volume" not in row:
        return f"{row['kind']} Cryptic"
    return f"{row['kind']} {row['volume']} Cryptic"


def publisher(series, number=None):
    """The paper whose puzzle it is — NOT necessarily the site we fetched it
    from. Everyman is the Observer's, only syndicated onto the Guardian's.

    A book's paper is the BOOK's, so it comes from the registry and needs the
    number. Without one the answer is "", not a guess: one shelf reprints a
    dozen papers, and "" is what puzzles/index.json's `papers` table wants
    anyway — the push fan-out prefixes a notification title with it, and every
    book puzzle's own name already opens with the paper that printed it.
    """
    if is_book(series):
        return book_row(series, number)["publisher"] if number is not None else ""
    return meta(series)["publisher"]


def is_ended(series):
    """Whether the series has stopped printing (it has a `lastIssue`)."""
    return not is_book(series) and meta(series).get("lastIssue") is not None


def group(series):
    """The picker heading this series is filed under: its `group`, else its
    publisher. A book series answers "", as publisher() does without a number.
    """
    if is_book(series):
        return ""
    return meta(series).get("group", meta(series)["publisher"])


def default_setter(series, number=None):
    """Used only where the source publishes no byline; None when nobody is known.

    Per BOOK for a book: the Araucaria and Morse collections are one setter
    from cover to cover, and a blank byline in either is anonymity of the
    Everyman kind rather than a scraping failure. What the book prints over an
    individual puzzle still wins — this is the fallback, not an override.
    """
    if is_book(series) and number is not None:
        return book_row(series, number).get("setter")
    return meta(series).get("setter")


def badge(series):
    """What the picker chip and the archive row call this series.

    The key is a storage token and need not read as a word ("indysunday"),
    so the label is a field. The index's `series` carries it to the app, with
    the prose of tools/data/series_blurbs.json.

    Per SERIES, and the shelf is one series: a chip per book would be a list
    of publishers' imprints and not a list of crosswords. The
    book is named where it is useful — display_number() prints "Penguin book 5
    No 18" beside the chip that says "book".
    """
    return meta(series).get("badge", series or "cryptic")


def paper_kind(series, number=None):
    """"{publisher} {kind}" as prose, never saying the same word twice.

    The Listener is its own publisher and its own kind, so the plain join reads
    "Listener Listener Crossword No 3,974". Every heading, description and
    name that joins the two goes through here, so the doubling is not something
    a new series' row can reintroduce at a call site.
    """
    pub, kind_ = publisher(series, number), kind(series, number)
    return pub if kind_.lower() == pub.lower() else f"{pub} {kind_}"


def date_numbered():
    """{series: the name its picker and archive rows print in the title slot},
    for every numberIsDate series.

    Such a paper prints no number, so a row's date column carries the day and
    the title slot names the puzzle instead. It is the publisher ("Canberra
    Times"), never the kind alone: "Cryptic" is what half the corpus is, so a
    list of them reads as one puzzle repeated with no paper on it. Not the
    publisher AND kind ("Canberra Times Cryptic", which the answer page's
    prev/next says): the title slot is the first, content-sized column of every
    list, and at 22 characters that one row made the column twice as wide as
    "No 30,089" on the showcase and archive pages, squeezing every other row.
    tools/fetch_puzzle.py copies this into the index for app.js's
    pickerRow, and build_seo_pages.hub_row reads it, so the two rows agree.
    """
    return {s: publisher(s) for s in sorted(SERIES) if "numberIsDate" in meta(s)}

def official_key(series):
    """"never" where no publisher will ever print an answer key for this series.

    Absent everywhere else, which means "a key may yet arrive" — the Saturday
    prize whose answers land a week later is the whole reason the field is not a
    boolean on every series.
    """
    return meta(series).get("officialKey")


# ---------- books ----------
# Everything below takes the NUMBER as well as the series, because for a book
# the number is where the book lives. A book series with no number is an
# error, never a default: the accessors that print — kind, book_title,
# puzzle_name, scan_identifier — would otherwise name the wrong book, and
# naming the wrong book is the one failure this registry exists to prevent.

def is_book(series):
    """Whether this series' puzzles were read out of a scanned printed book.

    Asked of the table, never pattern-matched off the key.
    """
    return "books" in meta(series)


def cover_date_lead(series):
    """How many days ahead of today a puzzle of this series may be dated:
    its cover date when the issue is online before it (`coverDateLead`),
    else 0. A series no longer in the table gets 0."""
    return int(meta(series).get("coverDateLead", 0))


def carries_reprints(series):
    """Whether this series prints other series' puzzles: a paper that reprints
    one (`reprints`, the Globe and Mail) or several (`carriesReprints`, the
    Canberra Times), or the book shelf. Its puzzle filed as the original it
    reprints stays listed and counted under it (renamed_ids.reprinted_in).
    False for a series no longer in the table (herald, penguin)."""
    m = meta(series)
    return series in SERIES and bool(is_book(series) or m.get("reprints")
                                     or m.get("carriesReprints"))


def book_row(series, number):
    """The registry row for the book this puzzle was read out of.

    The one lookup. Every book fact a page prints — the shelf label, the
    volume, the publisher, the title, the scan, the puzzle's own name — comes
    through here, so a puzzle cannot cite one book in its heading and another
    in its provenance.
    """
    index, _ = split_number(series, _require_number(series, number, "book_row"))
    return BOOKS[index]


def grid(series, number):
    """GRIDS' word for the book puzzle's grid: its book's `grid`."""
    return book_row(series, number)["grid"]


def _require_number(series, number, what):
    if number is None:
        raise ValueError(
            f"{series} is a book series, so {what} needs the puzzle's number "
            f"as well: the book is in it (book_index * "
            f"{POSITIONS_PER_BOOK} + position)")
    return number


def book_number(identifier, position):
    """The stored number for one puzzle, by the scan it was read out of.

    The one place the arithmetic is written, and the archive.org identifier is
    the only thing a caller may name the book with. A free identifier beside a
    free --volume is exactly how a puzzle came to cite one book in its
    source.url and another in its source.book: the run reads one item's text, so
    that item decides the number, the title and the scan alike, and there is no
    second argument for it to disagree with.
    """
    row = BOOK_BY_IDENTIFIER.get(identifier)
    if row is None:
        raise ValueError(
            f"archive.org item {identifier} is not in tools/data/books.json — "
            f"register the book there, with the volume its cover prints and "
            f"the shelf it belongs on, before filing a puzzle out of it")
    if not 1 <= position < POSITIONS_PER_BOOK:
        raise ValueError(
            f"{row['title']}: position {position} is outside "
            f"1..{POSITIONS_PER_BOOK - 1}; no book here prints that many")
    return row["book_index"] * POSITIONS_PER_BOOK + position


def split_number(series, number):
    """(17, 23) out of book-17023's number: the book_index and the position.

    The FIRST half is this repo's index for the book, not the volume its cover
    prints — volume_of() reads that off the row. Raises on an index no row
    registers and on position 0, so a number that names no puzzle cannot be
    read back as if it did.
    """
    if not is_book(series):
        raise ValueError(f"{series} is not a book series, so its number is a "
                         f"publisher's number and holds no book")
    index, position = divmod(int(number), POSITIONS_PER_BOOK)
    if position == 0:
        raise ValueError(f"{series}-{number} has position 0; positions start at 1")
    if index not in BOOKS:
        raise ValueError(
            f"{series}-{number} is book_index {index}, which no row of "
            f"tools/data/books.json registers — add the book and its "
            f"archive.org identifier there")
    return index, position


def volume_of(series, number):
    """Which volume of its book this puzzle is: 5, for book-3018.

    The number the BOOK prints on its own spine, and two publishers' volume 2
    are different books, which is why a volume is never a key and never an index.
    """
    return book_row(series, number).get("volume")


#: A numberIsDate paper can print two puzzles of one series on one day (the
#: Canberra Times of 27 May 1990: a Sunday cryptic and an English one). The
#: day's second takes the date with this added to its day of the month:
#: canberra-900577 is the second of 27 May 1990, sorting after canberra-900527
#: and inside May. Still six digits, so ID_NUMBER and the sync worker's copy
#: of it (sync/ids.js) read it as it stands.
SECOND_OF_DAY = 50


def place(series, number):
    """Where `number` stands in `series`' order, as a sort key: (number, False), but a date's second puzzle
    (SECOND_OF_DAY) stands directly after that date's first, (the first's number, True). Two numbers with one [0] are
    one day's two puzzles (tools/integrity_dates.py). The second of a number printed twice (printedTwice) stands
    directly after the puzzle before it in print."""
    number = int(number)
    if row := meta(series).get("printedTwice", {}).get(number):
        return (row["after"], True)
    second = "numberIsDate" in meta(series) and SECOND_OF_DAY < number % 100 <= SECOND_OF_DAY + 31
    return (number - SECOND_OF_DAY, True) if second else (number, False)


def number_date(series, number):
    """The day a date-keyed number names (see numberIsDate), else None. A
    day's second puzzle (SECOND_OF_DAY) names the same day.

    Refuses a number that is not a date rather than returning None: in a
    numberIsDate series that is a filing bug, and None would print it as
    "No 7" in a heading.
    """
    prefix = meta(series).get("numberIsDate")
    if prefix is None:
        return None
    return datetime.datetime.strptime(f"{prefix}{place(series, number)[0]}", "%Y%m%d").date()


def day_count_number(series, day):
    """The number a numberIsDayCount series gives the puzzle printed on `day`
    (a date): days since the series' No 1, plus one. None for any other series."""
    first = meta(series).get("numberIsDayCount")
    if first is None:
        return None
    return (day - datetime.date.fromisoformat(first)).days + 1


def counted_issue(series, day):
    """The number an issuesPerWeek series is due to print on `day`, counted
    from its knownIssue, or None: for any other series, and on a day it does
    not print. Six a week is Monday to Saturday, seven every day, one the
    weekday of the known issue, less the "MM-DD" days in noIssueOn. A count, not the paper's word: a source that
    prints the number wins over it."""
    m = meta(series)
    if "issuesPerWeek" not in m or "knownIssue" not in m:
        return None
    known, on = m["knownIssue"][0], datetime.date.fromisoformat(m["knownIssue"][1])
    per_week = m["issuesPerWeek"]
    on_weekday = {7: lambda d: True, 6: lambda d: d.weekday() != 6,
                  1: lambda d: d.weekday() == on.weekday()}[per_week]
    no_issue = m.get("noIssueOn", ())

    def prints(d):
        return on_weekday(d) and f"{d:%m-%d}" not in no_issue
    if not prints(day):
        return None
    lo, hi = sorted((on, day))
    between = sum(prints(lo + datetime.timedelta(days=i)) for i in range((hi - lo).days))
    return known + between if day >= on else known - between


def day_count_date(series, number):
    """The day a numberIsDayCount number was printed on, else None: the
    inverse of day_count_number()."""
    first = meta(series).get("numberIsDayCount")
    if first is None:
        return None
    return datetime.date.fromisoformat(first) + datetime.timedelta(days=int(number) - 1)


def position_of(series, number):
    """The puzzle's place in its book: 18, for book-3018.

    A feed puzzle's number IS its position — the publisher counted it — so this
    answers for every series and is what a page prints beside a kind that
    already names the volume.
    """
    if not is_book(series):
        return printed_number(series, number)
    return split_number(series, number)[1]


#: Every date on a puzzle row or list, "Sat 3 Oct 2026". app.js puzzleDate().
ROW_DATE_FMT = "%a %-d %b %Y"


def display_number(series, number):
    """The number as a reader is shown it, with the word that introduces it.

    "No 30,089" off a feed. "Penguin book 5 No 18" out of a book, because one
    key covers the whole shelf and "No 3,018" would name a puzzle no book
    prints. "22 Sep 2026" for a date-keyed number (numberIsDate). Used
    everywhere a number is printed WITHOUT the kind beside it —
    archive rows, the homepage list, prev/next — where the badge says only
    "book", so this is the only thing on the row that names the book. Where the
    kind is printed too it already carries the volume, and the page prints
    position_of() so the volume is not said twice.

    Mirrored by displayNumber() in app.js for the picker rows, which must
    print the same string (tests/test_date_numbers.py).
    """
    if (day := number_date(series, number)):
        return day.strftime("%-d %b %Y")
    if not is_book(series):
        return f"No {printed_number(series, number):,}"
    row = book_row(series, number)
    if "volume" not in row:
        return f"{row['shelf']} No {position_of(series, number)}"
    return f"{row['shelf']} {row['volume']} No {position_of(series, number)}"


def legacy_ids(series, number):
    """Every id this puzzle has ever had, newest first, or [] for a feed.

    Two so far, both from the days when a book was its own series:
    "penguin-5018" while each BOOK was a key and the volume was in the number,
    and "penguin5-18" before that, while each VOLUME was a key. /puzzles/
    penguin5-18/ and /puzzles/penguin-5018/ are indexed, are in links people
    have shared, and are the keys browsers saved progress under, so both have
    to keep resolving forever.

    Built out of the registry's `was` and `volume` rather than listed, so
    every book gets its pages without anyone remembering to add them — which
    writes redirects for ids that were never published, harmless for the same reason the bare-number pages say "is at" rather than
    "has moved": the page's job is to say which puzzle a name refers to.

    A third: a series that was date-numbered (dateIdsUntil, Metro until
    2026-10-11) also answers to <series>-YYYYMMDD for each day up to then.

    Read by build_seo_pages.legacy_ids() and mirrored by legacyIds() in app.js.
    """
    until = meta(series).get("dateIdsUntil")
    if until and (day := day_count_date(series, number)) and day.isoformat() <= until:
        return [f"{series}-{day:%Y%m%d}"]
    if former := meta(series).get("formerIds"):
        return [f"{r['prefix']}-{number - r.get('less', 0)}" for r in former
                if (r["from"] <= number <= r["to"] if "from" in r else number <= r["upTo"])]
    if not is_book(series):
        return []
    row = book_row(series, number)
    if "volume" not in row:
        return []
    position = position_of(series, number)
    per_book = row["volume"] * POSITIONS_PER_BOOK + position
    return [f"{row['was']}-{per_book}", f"{row['was']}{row['volume']}-{position}"]


def scan_identifier(series, number):
    """The archive.org item id this puzzle's VOLUME was scanned from.

    Read through the series and the number, never taken as a free argument: a
    caller-supplied identifier is how a puzzle comes to name one book in
    source.url and another in source.book. None for a feed.
    """
    if not is_book(series):
        return None
    return book_row(series, number)["identifier"]


def published(series, number):
    """The year this puzzle's book was published, an integer — its `year`. None
    for a feed, whose date is the day its paper printed it."""
    if not is_book(series):
        return None
    return book_row(series, number)["published"]


def scan_url(series, number):
    """The archive.org item page for this puzzle's volume, or None.

    The whole 150-leaf volume — there is no URL for a single puzzle in a book,
    which is why provenance carries the volume and the number within it.
    """
    identifier = scan_identifier(series, number)
    return f"https://archive.org/details/{identifier}" if identifier else None


def book_title(series, number):
    """The printed book this puzzle was read out of, or None for a feed.

    The title the COVER prints, stored whole in the registry rather than
    templated off the volume: "The Times Cryptic Crossword Book 21" and "The
    Times Crosswords, book 21 (Times Books)" are two different books catalogued
    under one name, and a template that wrote the volume into a shared sentence
    could only name one of them correctly.
    """
    if not is_book(series):
        return None
    return book_row(series, number)["title"]


def puzzle_name(series, number):
    """The title on a book puzzle: the paper, the book, and the book's number.

    Stored in the registry as the lead — "Guardian cryptic crossword, Penguin
    book 5" — with the position appended here, so acquiring a book is one row
    in tools/data/books.json rather than a row there plus an f-string in the
    filing tool.
    """
    if not is_book(series):
        raise KeyError(f"series {series!r} has no puzzle-name lead; it is not "
                       f"a book series, and its puzzles are named by whatever "
                       f"feed fetched them")
    return f"{book_row(series, number)['name']} No {position_of(series, number)}"


# What a puzzle's name says before its number: "Times cryptic crossword" No
# 29,000; a lead with {n} in it is the whole name, the number as printed
# (The Nation prints no thousands comma). A series not listed is named by its
# kind and publisher.
NAME_LEADS = {
    "cryptic": "Cryptic crossword", "quiptic": "Quiptic crossword", "everyman": "Everyman crossword",
    "independent": "Independent cryptic crossword", "metro": "Metro cryptic crossword",
    "ipaper": "The i Paper cryptic crossword",
    "cyclops": "Private Eye Cyclops crossword", "nation": "The Nation cryptic crossword No {n}",
    "authored": "Cryptic Teacher No {n}",
    "canberra": "Canberra Times cryptic crossword",
    "indysunday": "Independent on Sunday cryptic crossword", "beelzebub": "Independent on Sunday Beelzebub crossword",
    "iosconcise": "Independent on Sunday concise crossword", "times": "Times cryptic crossword",
    "timesquick": "Times quick cryptic crossword", "timesjumbo": "Times jumbo cryptic crossword",
    "sundaytimes": "Sunday Times cryptic crossword", "timesclub": "Times club monthly special crossword",
    "tls": "Times Literary Supplement cryptic crossword", "mephisto": "Sunday Times mephisto crossword",
    "azed": "Observer azed crossword", "genius": "Guardian genius crossword",
    "listener": "Listener crossword", "ftcryptic": "Financial Times cryptic crossword",
    "telegraph": "Telegraph cryptic crossword", "toughie": "Telegraph Toughie",
    "sundaytel": "Sunday Telegraph cryptic crossword", "sundaytough": "Sunday Telegraph Toughie",
}


def of(puzzle):
    """The puzzle's series: the id's prefix (a file stores no `series`; a view
    or a puzzle a fetcher has just built names it). For a tool that holds the
    raw file because it writes it back; a read-only tool takes view_puzzle()."""
    return puzzle.get("series") or (parse_id(puzzle["id"])[0] if puzzle.get("id") else None)


def display_name(puzzle):
    """The puzzle's name, from its id and the facts it stores: a book's from
    the registry; "Prize crossword" for a Guardian prize; a printed `title`
    after a colon (a Listener's); a date-keyed number as its weekday and date,
    with the paper's `label` for the edition in brackets."""
    series, number = parse_id(puzzle["id"])
    if is_book(series):
        return puzzle_name(series, number)
    lead = "Prize crossword" if puzzle.get("prize") else NAME_LEADS.get(
        series, f"{publisher(series, number)} {kind(series, number).lower()} crossword")
    if (day := number_date(series, number)):
        name = f"{lead}, {day.strftime('%A %-d %B %Y')}"
        return name + (f" ({puzzle['label']})" if puzzle.get("label") else "")
    name = lead.format(n=printed_number(series, number)) if "{n}" in lead else f"{lead} {display_number(series, number)}"
    return name + (f": {puzzle['title']}" if puzzle.get("title") else "")


def name_facts(puzzle):
    """{prize|title|label: value}: the facts display_name() needs to give the
    `name` a fetcher built from the page, which the file stores instead of
    the name. A name display_name() cannot reach with them is dropped for the
    derived one."""
    name = puzzle.get("name") or ""
    base = {k: puzzle[k] for k in ("prize", "title", "label") if k in puzzle}
    if not name or display_name({**puzzle, **base}) == name:
        return base
    tries = []
    if name.startswith("Prize crossword"):
        tries.append({"prize": True})
    m = re.search(r": (.+)$", name)
    if m:
        tries.append({"title": m.group(1)})
    m = re.search(r" \(([^()]+)\)$", name)
    if m:
        tries.append({"label": m.group(1)})
    for extra in tries:
        if display_name({**puzzle, **extra}) == name:
            return {**base, **extra}
    return base


# ---------- ids ----------
# A puzzle's id is its series AND its number. The number alone is not unique:
# every paper numbers from its own 1, so the Guardian's 30,089 and the Times'
# 28,9xx sit in the same range the Guardian's own archive runs through, and the
# Guardian's Quiptic 1,395 will one day meet a backfilled cryptic 1,395, and an
# id that was only the number would merge one paper's annotations into the
# other's grid.
#
# Numbers stay INTEGERS everywhere, displayed through display_number(). This is
# the storage key.
#
# Series keys are one lowercase word, digits allowed, no hyphen — hence
# "indysunday" rather than "independent-sunday". Digits are allowed rather than
# used: no key in the table has one, because a number in a key is a fact about
# a puzzle wearing a storage token's clothes; a book's volume is in the
# registry and in the number.
# The id is <series>-<number> and the LAST hyphen is the split, so a hyphenated
# key parses correctly but stops "^[a-z0-9]+-\d+$" being true, and that shape is
# asserted on filenames and on progress keys in tools/smoke_test.js — where the
# filename form is a FILTER rather than an assert, so a key that fails it is
# silently dropped from three corpus sweeps instead of failing one. That is why
# the shape is enforced here, at the one place ids are made, rather than left to
# be discovered: a key this refuses cannot reach the corpus at all.
#
# The grammar, written once. sync/ids.js is generated from these three strings
# by tools/gen_ids_js.py (tests/test_ids_js.py fails when it is stale), so the
# sync worker validates the same ids the tools make.
ID_SERIES = r"[a-z0-9]{2,12}"
ID_NUMBER = r"\d{1,6}"
ID_CLUE = r"\d{1,3}-(?:across|down)"


def puzzle_id(series, number):
    series = series or "cryptic"
    assert re.fullmatch(ID_SERIES, series), \
        f"series key {series!r} must be one lowercase word of 2-12 letters or digits, no hyphen"
    assert re.fullmatch(ID_NUMBER, str(number)), \
        f"number {number!r} must be 1-6 digits"
    return f"{series}-{number}"


def parse_id(pid):
    """("everyman", 4165) out of "everyman-4165".

    A bare number is a pre-namespacing id and says nothing about its series —
    every series used them — so resolving one means asking the index which
    puzzle has that number, not asking this function.
    """
    series, sep, number = str(pid).rpartition("-")
    if sep:
        return series, int(number)
    assert number.isdigit(), \
        f"id {pid!r} is neither <series>-<number> nor a bare number"
    return None, int(number)
