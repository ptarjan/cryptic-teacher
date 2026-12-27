#!/usr/bin/env python3
"""Fetch a Guardian crossword and convert it to this app's puzzle format.

Usage:
  python3 tools/fetch_puzzle.py 30066            # fetch a cryptic (or prize) by number
  python3 tools/fetch_puzzle.py everyman-1       # fetch any series' puzzle by id
  python3 tools/fetch_puzzle.py --latest         # newest of every series still here (FETCHABLE)
  python3 tools/fetch_puzzle.py --backfill [N] [series]
                                                 # fetch the last N puzzles (default 30)
                                                 # of one series (default cryptic) ending at
                                                 # the newest; skips ones already on disk and
                                                 # 404s; ~1s delay per request
  python3 tools/fetch_puzzle.py --extend [N] [series]
                                                 # the same walk in the other direction: N
                                                 # puzzles OLDER than the oldest we hold.
                                                 # Where more annotation work comes from.
  python3 tools/fetch_puzzle.py --reindex        # rebuild puzzles/index.json + puzzles/idx/ (CI only; locally
                                                 # refused without CT_ALLOW_FULL_REINDEX=1 / --force-full)
  python3 tools/fetch_puzzle.py --reindex-changed  # same, re-reading only files newer than the index
                                                 # from the puzzle files already on disk
  python3 tools/fetch_puzzle.py --reindex-from-deploy  # the live site's (CI-built) index, re-making
                                                 # only puzzles changed since; else --reindex-changed.
                                                 # Shims missing or of a changed puzzle only (puzzles/shims.lazy
                                                 # says some were not checked); --with-shims checks them all
  python3 tools/fetch_puzzle.py --retire-yielded-books [--dry-run]  # retire held unsolved book files whose
                                                 # newspaper copy is held with every answer (unsolved_book_yields)
  python3 tools/fetch_puzzle.py --write-shims ID...  # the shims of just these puzzles, where not current
  python3 tools/fetch_puzzle.py --refresh-unsolved  # re-fetch puzzles still missing
                                                 # solutions (Saturday prize puzzles
                                                 # publish theirs about a week late)

Covers weekday cryptics, Saturday prize crosswords (one number sequence, two
URLs — six a week), the Monday Quiptic (the Guardian's beginner tier) and the
Sunday Everyman from the Observer. Each of the three runs its own number
sequence. See GUARDIAN_SERIES below.

Writes puzzles/<series>/<year>/<series>-<number>.json and its shim
puzzles/<series>-<number>.js (preserving any existing per-clue annotations;
see tools/puzzle_paths.py for the layout), then rebuilds puzzles/index.json and puzzles/idx/. Commands
that take a puzzle still accept the bare number while it names only one.

Exit status for --latest: 0 and prints the puzzle number if a NEW puzzle was
downloaded, prints "up-to-date <n>" and exits 3 if nothing new was found.
"""

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import boilerplate  # the paper's publishing notes in the preamble; see tools/boilerplate.py
import enumeration  # a clue's printed letter counts; see tools/enumeration.py
import errata  # a paper's corrections in the preamble; see tools/errata.py
import fetch_common  # the walk and refresh loop the daily fetchers share
import groups  # linked answers; see tools/groups.py
import provenance  # where each puzzle came from; see tools/provenance.py
import puzzle_paths  # where each file lives; see tools/puzzle_paths.py
import series as series_meta  # what each series IS; see tools/series.py
from group_repair import dissolve_false_groups, prune_one_sided_members, reconcile_groups, reconstruct_groups
from groups import entry_id
from http_fetch import RETRY_STATUSES, polite_bytes as http_bytes, polite_get as http_get, polite_reply
from index_build import (
    FULL_SCAN_ADVICE, log_rebuild, plain_reindex_allowed, reindex, reindex_changed, reindex_from_deploy_once,
    write_shims)
from puzzle_io import (
    LINK_SENTENCE, flatten_clue, has_words, placeholder_clues, plain_text, read_puzzle_file, separator_list)
from puzzle_paths import (  # re-exported for the tools that ask here
    puzzle_path, puzzle_files, resolve_puzzle as resolve_puzzle, shim_path)
from puzzle_write import (
    PREAMBLE_ROWS, check_not_copy, merge_annotations, print_grade, retire_held_yielded_books, write_puzzle_file)
from source_rows import (
    ARCHIVE_GAP, MISFILED, SOURCE_LIGHT_MISSING, bare_letters, correct_source_answers, correct_source_date,
    correct_source_lights, corrected_clue, fits_sequence, is_bare_letters, reconstructed_clue, source_clue)
# Not used here: names tools/file_archive_org_puzzles.py and what only it reaches still import from this module, and
# index_row with its deps, which the row cache reaches from here (cached_map("fetch_puzzle", ...)).
from clue_index import clue_keys as clue_keys
from index_build import index_row as index_row, index_row_deps as index_row_deps
from puzzle_io import WITHHELD as WITHHELD, clue_words as clue_words, is_continuation as is_continuation
from puzzle_write import clue_index as clue_index, grade_model_fill as grade_model_fill, unsolved_book as unsolved_book
from source_rows import (
    SOURCE_ANSWER_WRONG as SOURCE_ANSWER_WRONG, SOURCE_CLUE_WRONG as SOURCE_CLUE_WRONG,
    duplicated_clues as duplicated_clues, load_source_table as load_source_table)

ROOT = Path(__file__).resolve().parent.parent
# The three series this fetcher can reach, each with its own number sequence and
# its own Guardian series page. What each series IS — publisher, display name,
# how gentle — lives in tools/series.py, because the SEO builder and the backfill
# need it too and the Independent (tools/fetch_independent.py) is not fetched
# from here at all.
#
# cryptic — the daily, Monday–Saturday (nothing on Sunday). Saturday's is the
#   PRIZE crossword: same number sequence, different URL. Looking only at
#   /cryptic/ would silently lose one puzzle in six. Prize solutions are withheld for about
#   a week, so a freshly-fetched prize puzzle has hasSolutions=false until
#   --refresh-unsolved picks it up again later.
# quiptic — the Guardian's beginner tier, Mondays, "for beginners and those in a
#   hurry". Same page shape, same converter, solutions published same-day.
# everyman — the Observer's Sunday cryptic, syndicated onto the Guardian site and
#   free like the rest. It is the gentlest broadsheet cryptic in print,
#   deliberately fair, and it fills Sunday — the one day the Guardian cryptic
#   doesn't publish, so it adds a puzzle rather than competing for a slot.
#
# Every series counts upward from its own 1, so the number alone names a puzzle
# only by luck of the ranges — and the luck runs out. Ids are namespaced by
# series (series.puzzle_id) for that reason, so nothing here has to reason about
# which sequences happen to be far apart today. Numbers are still what gets
# DISPLAYED, and a bare one is still accepted on the command line while it names
# only one puzzle (resolve_puzzle).
GUARDIAN_SERIES = {
    "cryptic": {
        "label": "Cryptic",
        "index": ["https://www.theguardian.com/crosswords/series/cryptic",
                  "https://www.theguardian.com/crosswords/series/prize"],
        "link_re": r"/crosswords/(?:cryptic|prize)/(\d+)",
    },
    "quiptic": {
        "label": "Quiptic",
        "index": ["https://www.theguardian.com/crosswords/series/quiptic"],
        "link_re": r"/crosswords/quiptic/(\d+)",
    },
    "everyman": {
        "label": "Everyman",
        "index": ["https://www.theguardian.com/crosswords/series/everyman"],
        "link_re": r"/crosswords/everyman/(\d+)",
        # The Guardian ships no creator for these; the fallback byline is in
        # tools/series.py, along with the reason there isn't one.
        #
        # The Guardian's mirror of this series is bounded at both ends, not
        # unfetchable end to end. EVERYMAN_FLOOR (below) is the oldest page it
        # holds; 4,096 (2025-04-20) is the newest, and every number in between
        # still serves full clue data — confirmed at 2,965, 3,000, 3,549 and
        # 4,096. 4,097 and up 404 here: the Observer went to Tortoise Media in
        # April 2025 and nothing published since is on theguardian.com, only at
        # observer.co.uk (tools/fetch_observer.py). The series index page still
        # links to those newer ones, so backfill (which walks down from
        # whatever the index page calls newest) would spend a run 404ing
        # through the moved-away tail before it reached real puzzles — hence
        # moved_to still gates --backfill and --latest below. --extend walks
        # the OTHER direction, into the still-live range this mirror actually
        # serves, so it reads EVERYMAN_FLOOR instead of moved_to.
        #
        # The entry STAYS, because series_of() reads a puzzle's series off this
        # table and puzzles on disk numbered above 4,096 still say "everyman".
        "moved_to": "tools/fetch_observer.py (observer.co.uk, from no. 4097 on)",
    },
}
# The oldest Everyman page theguardian.com still serves: 2,965 (2003-07-27)
# 200s and parses 28 clues clean; 2,964 and every number tried below it —
# 2,960, 2,950, 2,930, 2,900, 2,600 — 404 under every URL scheme this fetcher
# or tools/fetch_wayback.py has ever used. A wall, not patchiness.
EVERYMAN_FLOOR = 2965
# The oldest Guardian cryptic page theguardian.com still serves: a site-wide
# date wall at 1999-06-23, corroborated by the Guardian quick crossword
# walling at No. 9,093 on the same day. tools/coverage_report.py's
# ARCHIVE_FLOOR carries the same number for the coverage audit.
CRYPTIC_FLOOR = 21620
# Read by extend() to stop a walk at the oldest number a series' mirror will
# ever 200 on, instead of learning that one 404 at a time. A series with no
# entry (Quiptic) is walked down to its No 1.
FLOORS = {"everyman": EVERYMAN_FLOOR, "cryptic": CRYPTIC_FLOOR}
FETCHABLE = [s for s, spec in GUARDIAN_SERIES.items() if not spec.get("moved_to")]
# Tried in order for a bare number; the first that isn't a 404 wins. Everyman
# is here too — moved_to only marks the series' NEW end as gone, not this
# mirror's historical range (EVERYMAN_FLOOR..4096), which 200s like any other.
PUZZLE_URLS = [
    "https://www.theguardian.com/crosswords/cryptic/{num}",
    "https://www.theguardian.com/crosswords/prize/{num}",
    "https://www.theguardian.com/crosswords/quiptic/{num}",
    "https://www.theguardian.com/crosswords/everyman/{num}",
]


# Fetching, pacing and retrying live in tools/http_fetch.py; these names stay for the
# fetchers that import them from here.
def http_fetch(url, timeout=None):
    """(final url, bytes) of one GET: tools/http_fetch.py owns the UA, pacing and retries."""
    reply = polite_reply(url, timeout=timeout)
    return reply.url, reply.body


def extract_crossword_data(page_html):
    m = re.search(r'<gu-island name="CrosswordComponent"[^>]*props="([^"]*)"', page_html)
    if not m:
        # Not a SystemExit: walk()'s "malformed page etc. — keep going" handler
        # only catches Exception. A SystemExit here would escape that handler
        # and kill the whole backfill/extend walk on the first old-format page,
        # with no error attributed to the number that actually failed.
        raise ValueError("Could not find CrosswordComponent data in page")
    return json.loads(html.unescape(m.group(1)))["data"]


def series_of(page_id):
    """Which GUARDIAN_SERIES a puzzle belongs to, read off the page's own id
    ("crosswords/quiptic/1393") rather than off whichever URL happened to answer,
    so a re-fetch through a different route can never relabel a puzzle.

    Unrecognised means cryptic, and that is a fact rather than a guess: the
    cryptic is the only series with two URLs, because Saturday's PRIZE crossword
    shares its number sequence and its page id says "crosswords/prize/30074".
    Everything else lives under its own name. Written as a scan over GUARDIAN_SERIES so
    that adding a series is one dict entry and no branch anywhere needs finding.
    """
    for name in GUARDIAN_SERIES:
        if f"/{name}/" in "/" + page_id:
            return name
    return "cryptic"


def _day(ms):
    """The UTC calendar day of an epoch-milliseconds stamp, the form the
    Guardian's page JSON gives `date` and `webPublicationDate` in."""
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date()


def byline(data):
    """The setter the page names, or None. The 1970-71 archive pages credit
    profiles named "a", "s" and "q": a single letter is a placeholder for an
    anonymous setter, not a pseudonym."""
    name = ((data.get("creator") or {}).get("name") or "").strip()
    return name if len(name) > 1 else None


#: What convert() strips from the front of a clue, and what the schema's
#: clue.text pattern refuses there: the page's stray spaces, never a typeset one.
LEADING_SPACE = " \u00a0\t\n\r"


def preamble(instructions):
    """The page's note above the clues as our `preamble`, or None: plain text,
    one space between words, without the sentences that are only a link or
    the paper's publishing notes (tools/boilerplate.py)."""
    text = " ".join(plain_text(instructions or "").split())
    # Some pages escape the note twice ("F&amp;uuml;hrer", everyman-2977).
    text = LINK_SENTENCE.sub("", html.unescape(text) if re.search(r"&#?\w+;", text) else text).strip()
    text = boilerplate.strip(text) or ""
    return text if re.search(r"\w\w", text) else None


# A 2005-08 Guardian prize page printed its clues, and the special
# instructions with them, on a separate page of the old site; the page's own
# note keeps only a link to it ("Click here for clues and special
# instructions") and whatever was said about the grid. A link is that page
# when its sentence speaks of the clues and not of annotated solutions.
LEGACY_PAGE = re.compile(r"^https?://(?:www\.)?(?:guardian\.co\.uk|theguardian\.com)(/crossword/page/\S+)$")


def clue_page_urls(instructions):
    """The theguardian.com URLs of the clue pages a page's note links to."""
    out = []
    text = instructions or ""
    for m in re.finditer(r'<a\s[^>]*href="\s*([^"]+?)\s*"[^>]*>(.*?)</a>', text, re.I | re.S):
        page = LEGACY_PAGE.match(m.group(1))
        if not page:
            continue
        before = re.split(r"[.!?]|</a>", text[:m.start()], flags=re.I)[-1]
        after = re.split(r"[.!?]|<a\s", text[m.end():], flags=re.I)[0]
        said = re.sub(r"<[^>]+>", " ", before + m.group(2) + after)
        if re.search(r"\bclues?\b", said, re.I) and not re.search(r"annotat|explanation|solutions?\b", said, re.I):
            out.append("https://www.theguardian.com" + page.group(1))
    return out


def clue_page_instructions(page_html):
    """The special instructions on an old-site clue page, as a preamble: the
    text between the page's title (the last bold run before the clue list) and
    the clue list, whose first bold run is "Across" or a clue's label ("1",
    "4, 17", or "A" where the clues are listed by letter). None when the page
    has no clue list or no note."""
    m = re.search(r"<b>\s*(?:Across|Down|[A-Z]|\d+(?:\s*,\s*\d+)*)\s*</b>", page_html, re.I)
    if not m:
        return None
    # A bold run closes its own <b>: a stray "</b>" (cryptic-23598's "Click
    # here</b>") is not the title.
    titles = list(re.finditer(r"<b>[^<]*</b>", page_html[:m.start()], re.I))
    note = re.sub(r"(?si)<!--.*?-->|<br\s*/?>", " ", page_html[titles[-1].end():m.start()]) if titles else ""
    return preamble(note)


def merge_preamble(own, clue_page):
    """The page's own note and its clue page's instructions as one preamble:
    the note, after the instructions' sentences it does not already say. A
    sentence is said when the note has nearly all its words: a page and its
    clue page can word one instruction differently (cryptic-23269's counts),
    and the note is kept as the paper last served it."""
    if not own or not clue_page:
        return own or clue_page
    def words(text):
        return set(re.findall(r"\w+", text.lower()))
    has = words(own)
    new = [s for s in boilerplate._sentences(clue_page)
           if len(words(s) - has) > len(words(s)) / 5]
    return " ".join([*new, own])


def fetch_clue_page_instructions(instructions):
    """The special instructions on the clue pages a page's note links to, or
    None. A page that is gone is said and skipped: the note alone is filed."""
    found = []
    for url in clue_page_urls(instructions):
        try:
            text = clue_page_instructions(http_get(url))
        except urllib.error.HTTPError as err:
            print(f"WARNING: clue page {url}: HTTP {err.code}", file=sys.stderr)
            continue
        if text and text not in found:
            found.append(text)
    return " ".join(found) or None

# The fields of a Guardian entry that come from its clue record, as against
# the ones that come from the grid (position, length, solution).
CLUE_RECORD = ("id", "number", "clue", "group")


def align_clue_records(pid, raw):
    """Guardian entries with every clue record on the light its number names.

    Each entry the page serves is two facts zipped together: a clue record
    (number, clue, group) and a light (position, length, answer). When the
    page drops a record or a light, everything after it in that direction
    slides one light along: cryptic-25949 serves no record for 19-across and
    no light for 29-across, so its 20's "See 17" sits on PIE's light, 21's
    clue on ORDER's, and so on, with clue 29 carried by CUTIE's light.

    A clue number is a pure function of the grid, so the light a record
    belongs to is the one whose grid number is the record's number. Every
    record is moved there. A light left with no record gets a blank clue; a
    record whose number names no light keeps its own light if nothing else
    claimed it, and is refused otherwise unless SOURCE_LIGHT_MISSING supplies
    the light."""
    from reconstruct_grid import light_cells  # imports this module
    entries = [dict(e) for e in raw["entries"]]
    for (table_pid, eid), (light, _why) in SOURCE_LIGHT_MISSING.items():
        _, direction = eid.split("-")
        if table_pid == pid and not any(
                (e["position"], e["direction"]) == (light["position"], direction)
                for e in entries):
            entries.append({"direction": direction, **light})
    cols, rows = raw["dimensions"]["cols"], raw["dimensions"]["rows"]
    white = set()
    for e in entries:
        x, y = e["position"]["x"], e["position"]["y"]
        for i in range(e["length"]):
            white.add((y, x + i) if e["direction"] == "across" else (y + i, x))
    grid = ["".join("." if (y, x) in white else "#" for x in range(cols))
            for y in range(rows)]
    start = {(cells[0], d): n for (n, d), cells in light_cells(grid).items()}
    numbered = [(start.get(((e["position"]["y"], e["position"]["x"]), e["direction"])), e)
                for e in entries]
    if all(n == e.get("number") for n, e in numbered):
        return entries
    lights = {(n, e["direction"]): i for i, (n, e) in enumerate(numbered)}
    placed, stray = {}, []
    for i, (_, e) in enumerate(numbered):
        if "number" not in e:
            continue
        rec = {k: e[k] for k in CLUE_RECORD if k in e}
        at = lights.get((e["number"], e["direction"]))
        (stray.append((i, rec)) if at is None else placed.__setitem__(at, rec))
    # A record whose number names no light at all, still on a light no other
    # record claims, is a misprinted number and not a shift: it stays put and
    # takes the grid's number (everyman-3572's 6-across at the 3-across cell).
    renamed = {}
    for i, rec in stray:
        if i in placed:
            raise ValueError(f"{pid}: clue record {rec['id']} names no light in "
                             "the page's grid; add the light to SOURCE_LIGHT_MISSING")
        placed[i] = rec
        n, e = numbered[i]
        renamed[rec["id"]] = f"{n}-{e['direction']}"
    out = []
    for i, (n, e) in enumerate(numbered):
        eid = f"{n}-{e['direction']}"
        rec = placed.get(i) or {"clue": "", "group": [eid]}
        group = [renamed.get(g, g) for g in rec.get("group") or [eid]]
        out.append({**e, **rec, "group": group, "number": n, "id": eid})
    print(f"WARNING: {pid}: clue records moved onto the lights their numbers "
          "name", file=sys.stderr)
    return out


def convert(data):
    """Guardian data -> our puzzle object (no annotation on any entry yet)."""
    # Named before the entries are built: correct_source_answers is keyed by the
    # id this puzzle will be filed under, not by the page it arrived from.
    series = series_of(data["id"])
    pid = series_meta.puzzle_id(series, data["number"])
    entries = []
    for e in sorted(align_clue_records(pid, data), key=lambda e: (e["position"]["y"], e["position"]["x"], e["direction"])):
        line, italics = flatten_clue(e["clue"])
        # The page prints some clues with a space in front (a plain " " or a
        # no-break one, 3,600 of them across cryptic and Quiptic). A clue with
        # no markup reaches here untouched, space and all; one with markup has
        # it dropped by flatten_clue, so no italic range ever starts in it.
        # Only those two: a typeset space (en, em, thin: U+2000-U+200A) is the
        # setter's, and cryptic-30059's 14-down is five en spaces and "9", the
        # gap being the SPACE of SPACE RACE.
        line = line.lstrip(LEADING_SPACE)
        text, enum = enumeration.split(line)
        eid = f"{e['number']}-{e['direction']}"
        # The feed serves the word "null" for a clue it holds none of (cryptic-24379 16-down, "null (3)"): the paper
        # printed nothing, so the clue is blank, not the word.
        if text.strip() == "null":
            text, italics = "", []
        if (printed := source_clue(pid, eid, text)) != text:
            text, italics = printed, []
        rebuilt = text == corrected_clue(pid, eid) and reconstructed_clue(pid, eid)
        # A run of spaces ("wrong Elvis?  Dead right!") is the feed's, not
        # the paper's: one space, as every other filer has it.
        text, italics = enumeration.collapse_spaces(text, italics)
        seps = separator_list(e.get("separatorLocations"))
        entries.append({
            "number": e["number"],
            "direction": e["direction"],
            "position": e["position"],
            "length": e["length"],
            # Each fact only when there is one: no empty text, list or false.
            # `missing` is recorded, not re-derived: has_words is the one
            # definition of "the paper printed nothing here", and the app
            # cannot import it, so the answer travels in the file instead of a
            # second rule in app.js that could drift from this one.
            "clue": {
                **({"text": text} if text else {}),
                **({"enumeration": enum} if enum else {}),
                **({"separators": seps} if seps else {}),
                **({"italics": italics} if italics else {}),
                **({} if has_words(text) else {"missing": True}),
                **({"reconstructed": True} if rebuilt else {}),
            },
            # Only when it links clues. The paper writes a group on every entry,
            # singleton or not; an absent group here means "this clue is its own
            # answer", which is the overwhelming majority of them.
            **({"group": e["group"]} if len(e["group"]) > 1 else {}),
            "solution": bare_letters(e.get("solution")),
        })
    # Before anything reads the answers: reconcile_groups and the length checks
    # downstream all weigh letters, and the paper's wrong one is not the letter
    # this corpus holds.
    correct_source_lights(pid, entries)
    correct_source_answers(pid, entries)
    reconcile_groups(entries)
    prune_one_sided_members(entries)
    dissolve_false_groups(entries, series)
    reconstruct_groups(entries, series)
    # The paper states a group on every light it covers; the file keeps it on
    # the leader alone. See tools/groups.py.
    groups.collapse(entries)
    # Say it here, where the paper's own data is still in front of us.
    # Downstream a wordless clue is indistinguishable from a hard one: a cold
    # solve burns inference guessing it off the crossings, and the annotator
    # takes the blame for failing to solve nothing.
    gone = placeholder_clues(entries)
    for e in entries:
        if entry_id(e) in gone:
            e["clue"].pop("text")
            e["clue"]["missing"] = True
    wordless = [entry_id(e) for e in entries if e["clue"].get("missing")]
    if wordless and len(wordless) == len(entries):
        # Every clue blank is a different animal from a blank clue: the page is
        # a grid with no puzzle in it, and for the Guardian's 2005-08 prize
        # puzzles that is what the right page serves — see carry_recovered_clues.
        # Named so a backfill's log says which puzzle to go and get by hand
        # rather than burying it in a list of every light it has.
        print(f"WARNING: {data['id']}: all {len(entries)} clues blank — the paper's "
              "data has the grid and not the text. The clues are on the page its "
              "own special instructions link to.", file=sys.stderr)
    elif wordless:
        print("WARNING: published with no clue text: " + ", ".join(wordless),
              file=sys.stderr)

    # A MASKED solution is not a solution. The Guardian serves cryptic 28,691's
    # 3-down as "T?S?R" — the shape of the answer with its letters withheld —
    # and stored verbatim that is worse than no answer at all: the site
    # advertises full answers and then shows a wrong letter, and the annotator
    # spends a model building wordplay for a non-word.
    #
    # One masked light also means the page is not serving a key, so the puzzle
    # takes the route a Saturday prize crossword takes on the day it is
    # published: no solutions at all, which is the honest state and the one
    # every reader downstream already handles. Keeping the clean lights would
    # publish half a key — hasSolutions would be false either way, and
    # refresh_unsolved would stop re-fetching a puzzle whose answers might yet
    # appear. Written empty, it is re-fetched nightly and fills itself in the
    # day the paper publishes properly.
    masked = [e for e in entries if e.get("solution") and not is_bare_letters(e["solution"])]
    if masked:
        print(f"WARNING: {data['id']}: solution masked on "
              + ", ".join(f"{entry_id(e)} {e['solution']!r}" for e in masked)
              + f" — storing all {len(entries)} entries UNSOLVED", file=sys.stderr)
        for e in entries:
            e["solution"] = None

    # The paper states the publication date twice and they must agree. `date` is
    # the puzzle's day; `webPublicationDate` is when the article went up, always
    # the evening before — measured at under a day apart on every page sampled
    # from cryptic 21,621 (1999) to today, across all four series. A page whose
    # two dates disagree by more than a month is mis-filed at the Guardian's end
    # and nothing on it can be trusted: /crosswords/cryptic/1183 answers 200 with
    # Quiptic 1,183's clues, grid and answers under a `date` of 1934-01-18, while
    # its own webPublicationDate says 2022-07-14. Refusing is what makes that a
    # recorded gap instead of a fabricated puzzle — walk() catches Exception,
    # prints "skip 1183: …" and carries on.
    #
    # The article date alone is not proof, though: the Guardian re-published
    # whole runs of old pages at once (cryptic 26,651-26,764 all carry
    # webPublicationDate 2016-01-25), and those pages are the right puzzle.
    # So the page is refused only when its own `date` ALSO falls outside where
    # the sequence puts it — the same neighbour window, and the same month of
    # slack, that tools/repair_fetched.py measures stored files against.
    when = data.get("date") and _day(data["date"])
    published = data.get("webPublicationDate") and _day(data["webPublicationDate"])
    if (when and published and abs(when - published) > MISFILED
            and not fits_sequence(series, data["number"], when)):
        raise ValueError(
            f"{data['id']}: date {when} contradicts webPublicationDate "
            f"{published} — mis-filed page, refusing to write it")
    when = correct_source_date(pid, when)

    puzzle = {
        "id": pid,
        "number": data["number"],
        "series": series,
        "name": data["name"],
        "setter": byline(data) or series_meta.default_setter(series),
        **({"date": when.isoformat()} if when else {}),
        "dimensions": data["dimensions"],
        # The paper's own note above the clues: a themed puzzle's special
        # instructions. Absent when the page has none.
        # The 2005-08 prizes kept those on a linked clue page; fetch_number
        # reads it into cluePageInstructions.
        **({"preamble": pre} if (pre := merge_preamble(
            preamble(data.get("instructions")), data.get("cluePageInstructions"))) else {}),
        **({"cluesUnplaced": True} if PREAMBLE_ROWS.get(pid, {}).get("cluesUnplaced") else {}),
        "source": {"url": "https://www.theguardian.com/" + data["id"]},
        "entries": entries,
    }
    # An erratum printed in that note fixes its clue here, before
    # merge_annotations compares the clues a re-fetch keeps an annotation on.
    errata.apply(puzzle)
    return puzzle


# Guardian numbers where the ordinary "try cryptic, then prize" order in
# fetch_page() lands on the wrong puzzle because two unrelated pages both
# claim the same number. cryptic/24451 answers 200 with a page dated
# 2008-11-20 (Brendan) — self-consistent (date and webPublicationDate agree),
# so convert()'s own mis-filed guard never fires — but 24451 is the single
# Saturday between cryptic-24450 (2008-07-25, Fri) and cryptic-24452
# (2008-07-28, Mon), and prize/24451 holds exactly that puzzle (Araucaria,
# 2008-07-26). The Brendan page is genuinely 24551: cryptic/24551 and
# prize/24551 both 404, and cryptic-24550 (2008-11-19) / cryptic-24552
# (2008-11-21) bracket the single day it belongs in. Keyed by the number
# actually wanted; valued with (url template to fetch instead of the default
# order, the number to trust over whatever that page's own data says — None
# to trust the page).
NUMBER_URL_FIXES = {
    24451: ("https://www.theguardian.com/crosswords/prize/{num}", None),
    24551: ("https://www.theguardian.com/crosswords/cryptic/24451", 24551),
}


def series_urls(series):
    """The PUZZLE_URLS a series' pages live under: the cryptic's two (the prize
    shares its numbers), every other series its own."""
    return [u for u in PUZZLE_URLS if series_of(u.split(".com/", 1)[1]) == series]


def fetch_page(num, series="cryptic"):
    """Get a puzzle page by number, trying each of the series' URLs in turn."""
    if num in NUMBER_URL_FIXES:
        return http_get(NUMBER_URL_FIXES[num][0].format(num=num))
    last = None
    for url in series_urls(series):
        try:
            return http_get(url.format(num=num))
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
            last = err
    raise last


def check_served(num, data, series="cryptic"):
    """Refuse a page that is not the one asked for: its own id or number names
    another puzzle, or another series."""
    if num in NUMBER_URL_FIXES:
        return
    page_id = data.get("id") or ""
    m = re.fullmatch(r"crosswords/(cryptic|prize|quiptic|everyman)/(\d+)", page_id)
    if (not m or int(m.group(2)) != num or data.get("number") != num
            or series_of(page_id) != series):
        asked = "cryptic/prize" if series == "cryptic" else series
        raise ValueError(
            f"requested {asked} {num} but the page served "
            f"{page_id!r} number {data.get('number')!r} — refusing it")


def fetch_number(num, series="cryptic", reindexed=True):
    """Fetch and file one puzzle, then reindex unless `reindexed` is False
    (a caller filing several reindexes once, after the last)."""
    data = extract_crossword_data(fetch_page(num, series))
    check_served(num, data, series)
    data["cluePageInstructions"] = fetch_clue_page_instructions(data.get("instructions"))
    if num in NUMBER_URL_FIXES:
        forced_number = NUMBER_URL_FIXES[num][1]
        if forced_number is not None:
            data["number"] = forced_number
    puzzle = convert(data)
    if PREAMBLE_ROWS.get(puzzle["id"], {}).get("preamble"):
        puzzle["preamble"] = PREAMBLE_ROWS[puzzle["id"]]["preamble"]
    # Through puzzle_path, never spelled here.
    path = puzzle_path(series_of(data["id"]), data["number"])
    is_new = not path.exists()
    old = None if is_new else read_puzzle_file(path)
    # The stars the JSON drops, before anything compares clue words.
    import guardian_stars  # lazy: it imports puzzle_integrity, which imports this module
    guardian_stars.restore(puzzle, old, data.get("pdf"), http_bytes)
    check_not_copy(puzzle)
    graded = None
    if not is_new:
        graded = merge_annotations(puzzle, old)
    # Named explicitly: this IS the acquiring fetcher, so it overwrites any
    # banner a recovery tool left, rather than inheriting it.
    write_puzzle_file(path, puzzle, generator="tools/fetch_puzzle.py")
    if reindexed:
        reindex()
    print(("fetched " if is_new else "refreshed ") + puzzle["id"])
    if graded is not None:
        print_grade(puzzle, graded)
    return puzzle, is_new


def walk(numbers, series, what="backfill"):
    """Fetch each number in turn, skipping what's on disk and what 404s.

    Guardian numbers are sequential within a series but not gapless, so a
    missing one is normal and must not stop the walk. A status http_bytes has
    already backed off four times on (RETRY_STATUSES) stops it instead: see
    fetch_common.walk. Returns how many arrived.
    """
    return fetch_common.walk(numbers, lambda num: puzzle_path(series, num).exists(),
                             lambda num: fetch_number(num, series), what,
                             finish=reindex_changed, stop_statuses=RETRY_STATUSES)


def on_disk_numbers(series):
    """Every number of `series` we hold, read off the file names."""
    return fetch_common.numbers_in(puzzle_files(), series)


def backfill(count, series="cryptic"):
    """Fetch the last `count` puzzles of one series ending at the newest,
    skipping ones we already have."""
    latest = find_latest_number(series)
    return walk(range(latest, latest - count, -1), series)


def extend(count, series="cryptic"):
    """Fetch `count` puzzles of one series OLDER than the oldest we hold.

    backfill's counterpart, and the one the annotation queue needs. backfill
    anchors at the newest, so on a deep archive it spends the run recognising
    files we already have and can never reach past the far end. The papers
    publish four or five a day between them and a good night annotates far more
    than that, so older is the only direction more work comes from.
    """
    have = on_disk_numbers(series)
    if not have:
        return backfill(count, series)
    # The floor of the RUN, not the smallest number on disk. The Guardian's
    # online archive is not one block: it hosts a handful of 1930s puzzles —
    # cryptic-1183 is one — twenty thousand numbers below where the continuous
    # run starts. min() would aim the walk at 1182 and spend the whole run
    # 404ing through empty space, never touching the real frontier.
    #
    # Walking down from the newest and stopping at the first gap wider than a
    # paper's own skipped numbers also makes a hole self-healing: extend starts
    # just above it, fills it, and the next run carries on past it.
    oldest = have[-1]
    for n in reversed(have[:-1]):
        if oldest - n > ARCHIVE_GAP:
            break
        oldest = n
    # Clamped to the series' own honest floor where one is known, rather than
    # walking into 404s that would take a while to learn nothing from — the
    # same reasoning as fetch_observer.py's EARLIEST.
    floor = FLOORS.get(series, 1)
    if oldest <= floor:
        print(f"extend done: {series} starts at {floor}; nothing older exists here")
        return 0
    return walk(fetch_common.older(oldest, count, floor), series, "extend")


# How long a nightly refresh keeps asking after a puzzle's real answers before
# giving up on ever seeing them. Every source this repo refreshes publishes far
# inside this window when it publishes at all — a Guardian prize crossword's
# solution lands roughly two weeks after the puzzle, an Observer Everyman's
# within a week of its competition closing, and a fifteensquared write-up of a
# Cyclops within weeks of the puzzle appearing there — so a puzzle already this
# old is not "still pending", it is a source that will never answer it. One
# number for every source kept here, rather than three, because none of them
# is anywhere near this slow and a single constant is the one place to widen it
# if that ever stops being true. Read by refresh_unsolved below and by its
# equivalents in tools/fetch_observer.py and tools/fetch_privateeye.py, both of
# which import still_worth_refreshing from here rather than restating it.
REFRESH_WINDOW_DAYS = 90


def still_worth_refreshing(puzzle, now=None):
    """Should a nightly refresh still ask this puzzle's source for answers?

    Anchored on `date` — the puzzle's own publication day —
    when the puzzle has one. A puzzle with no date (an un-backfilled Cyclops;
    see tools/fetch_privateeye.py's backfill_dates) falls back to
    source.acquiredOn, the day this repo first saw it: not the same fact,
    but the only other anchor a dateless puzzle has, and one that ages the same
    way. A puzzle with neither is never refreshed — nothing on it can ever
    become "too old" if nothing dates it in the first place, so without an
    anchor it would stay in the nightly queue forever, which is the exact
    failure REFRESH_WINDOW_DAYS exists to end.
    """
    when = None
    day = series_meta.puzzle_day(puzzle)
    if day:
        when = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    else:
        acquired = (puzzle.get("source") or {}).get("acquiredOn")
        if acquired:
            try:
                when = datetime.strptime(acquired, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError:
                when = None
    if when is None:
        return False
    return ((now or datetime.now(timezone.utc)) - when).days <= REFRESH_WINDOW_DAYS


def _file_bytes(path):
    """Where `path` is held and its bytes, or None when nothing is there: before
    and after a re-fetch, to tell a write that changed the file (or moved it to
    another year folder) from one that did not."""
    try:
        return path, path.read_bytes()
    except OSError:
        return None


def refresh_unsolved():
    """Re-fetch on-disk puzzles whose solutions weren't published yet.

    Saturday prize puzzles arrive without solutions and only get them about a
    week later; without this pass they would sit un-annotatable forever, since
    the daily job only annotates puzzles where hasSolutions is true.
    A puzzle we solved ourselves counts as unsolved here. It has a full grid of
    letters, so the "any entry missing a solution" test walks straight past it —
    and walking past it is exactly the failure worth avoiding, because it would
    mean the one puzzle whose answers are a guess is the one puzzle we stop
    checking. It stays on this list until the paper publishes and the merge can
    grade the guess — unless still_worth_refreshing has already given up on it,
    which is what keeps the queue from re-fetching puzzles no answer is ever
    coming for.

    Annotations are preserved by fetch_number's merge."""
    import puzzle_integrity  # lazy: it imports this module
    pending = []
    for path in puzzle_files(*FETCHABLE):
        p = read_puzzle_file(path)
        # Only what this fetcher can actually fetch: another paper's numbers
        # asked of theguardian.com 404 every night. The Observer and Private
        # Eye have their own fetchers' --refresh-unsolved; daily_update.sh runs
        # all three.
        if series_meta.of(p) not in FETCHABLE:
            continue
        # One filed with its preamble held back (guardian_stars) asks again too.
        if still_worth_refreshing(p) and (fetch_common.needs_answers(p)
                                          or puzzle_integrity.awaits_preamble(p)):
            answered = not fetch_common.needs_answers(p)
            pending.append((p["number"], series_meta.of(p), answered))
    # A reindex is a whole-corpus pass (difficulty over every puzzle plus every
    # index row), the bulk of this pass on a loaded host: it ran once inside
    # fetch_number and again below for a single still-withheld puzzle whose
    # re-fetch wrote back the same bytes. One reindex at the end, and only when
    # a file on disk actually changed — the index is built from those files
    # and nothing else here, so an unchanged corpus is an unchanged index.
    moved = []

    def one(item):
        num, series, answered = item
        before = _file_bytes(puzzle_path(series, num))
        puzzle, _ = fetch_number(num, series, reindexed=False)
        if _file_bytes(puzzle_path(series, num)) != before:
            moved.append(num)
        # A carried-over model fill fills every entry too, so "has letters
        # everywhere" is not the test — "the paper said so" is.
        if answered:
            return False
        if not fetch_common.needs_answers(puzzle):
            print(f"solutions now published for {num}")
            return True
        if provenance.solution_detail(puzzle):
            print(f"{num}: solutions still withheld — keeping our own fill")
        else:
            print(f"{num}: solutions still withheld")
        return False

    _, failed = fetch_common.refresh(pending, one, label=lambda item: item[0])
    # A failure part-way may still have written: rebuild to be safe.
    if moved or failed:
        reindex()


# How many numbers below the index's newest --latest will fill when some are
# missing: a few weeks of a weekly series, a week of the daily.
LATEST_GAP_FILL = 8


def newest_held(series):
    """The highest number of `series` on disk, its specials aside, or None."""
    return max((n for n in fetch_common.numbers_in(puzzle_paths.puzzle_files(series), series)
                if not series_meta.is_special(series, n)), default=None)


def find_latest_number(series="cryptic"):
    spec = GUARDIAN_SERIES[series]
    nums = []
    for url in spec["index"]:
        try:
            page = http_get(url)
        except Exception as err:
            print(f"series {url} unavailable: {err}")
            continue
        nums += [n for n in map(int, re.findall(spec["link_re"], page))
                 if not series_meta.is_special(series, n)]
    if not nums:
        raise SystemExit(f"No {series} puzzle links found on series pages")
    return max(nums)


def main(argv):
    puzzle_paths.PUZZLE_DIR.mkdir(exist_ok=True)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "--reindex":
        if "--force-full" in argv[1:]:
            os.environ["CT_ALLOW_FULL_REINDEX"] = "1"
        if not (plain_reindex_allowed() or os.environ.get("CT_REINDEX_IDS")):
            print(f"refusing a plain --reindex on this machine.\n{FULL_SCAN_ADVICE}", file=sys.stderr)
            return 2
        t0 = time.monotonic()
        index = reindex()
        print(f"indexed {len(index['puzzles'])} puzzle(s); latest = {index['latest']}"
              f" ({time.monotonic() - t0:.1f}s)")
        return 0
    if argv[0] == "--reindex-changed":
        if not (puzzle_paths.PUZZLE_DIR / "index.json").exists():
            # No local index: a full local scan is refused on this machine,
            # so take the deploy's (which falls back to reindex_changed itself).
            line = reindex_from_deploy_once()
            print(line)
            log_rebuild(argv[0], line)
            return 0
        rebuilt = reindex_changed()
        line = "no index: full reindex" if rebuilt is None else f"re-read {rebuilt} changed puzzle file(s)"
        print(line)
        log_rebuild(argv[0], line)
        return 0
    if argv[0] == "--write-shims":
        print(f"wrote {write_shims(argv[1:])} shim(s)")
        return 0
    if argv[0] == "--reindex-from-deploy":
        line = reindex_from_deploy_once(lazy="--with-shims" not in argv[1:])
        print(line)
        log_rebuild(argv[0], line)
        return 0
    if argv[0] == "--refresh-unsolved":
        refresh_unsolved()
        return 0
    if argv[0] == "--retire-yielded-books":
        retire_held_yielded_books(write="--dry-run" not in argv[1:])
        return 0
    if argv[0] == "--backfill":
        count = int(argv[1]) if len(argv) > 1 else 30
        series = argv[2] if len(argv) > 2 else "cryptic"
        if series not in GUARDIAN_SERIES:
            raise SystemExit(f"Unknown series {series!r}; try {'/'.join(FETCHABLE)}")
        if GUARDIAN_SERIES[series].get("moved_to"):
            raise SystemExit(f"{series} is no longer published here — use "
                             f"{GUARDIAN_SERIES[series]['moved_to']}")
        backfill(count, series)
        return 0
    if argv[0] == "--extend":
        count = int(argv[1]) if len(argv) > 1 else 30
        series = argv[2] if len(argv) > 2 else "cryptic"
        if series not in GUARDIAN_SERIES:
            raise SystemExit(f"Unknown series {series!r}; try {'/'.join(GUARDIAN_SERIES)}")
        # No moved_to guard here, unlike --backfill just above: moved_to marks
        # that a series' NEWEST puzzles live elsewhere now, which is exactly
        # the direction --backfill walks and exactly the direction --extend
        # doesn't. Everyman's older numbers (down to EVERYMAN_FLOOR) still
        # 200 on theguardian.com — see the GUARDIAN_SERIES comment above.
        extend(count, series)
        return 0
    if argv[0] == "--latest":
        # Every series, not just the cryptic. A per-series loop rather than one
        # max() because the sequences are unrelated: 30,073 is not "newer" than
        # 1,393, and taking the larger would mean the quiptic never downloads.
        # One series being down doesn't stop the others.
        got, up_to_date, failed = [], [], []
        for series in FETCHABLE:
            try:
                num = find_latest_number(series)
            except SystemExit as err:
                print(err)
                continue
            if puzzle_path(series, num).exists():
                up_to_date.append(f"{series} {num}")
                continue
            # Every number missing lately, not only the newest: an issue
            # missed one week (a 404 that night, a refused write) is otherwise
            # never asked for again, since a later one is held. Bounded so a series we hold none of yet doesn't
            # turn the hourly run into a backfill.
            held = newest_held(series)
            start = num - LATEST_GAP_FILL + 1 if held else num
            for n in range(start, num + 1):
                if puzzle_path(series, n).exists():
                    continue
                try:
                    # The series too: fetch_page asks only that series' URLs,
                    # so a bare number is a cryptic and every quiptic 404s.
                    fetch_number(n, series, reindexed=False)
                    got.append(str(n))
                except Exception as err:
                    print(f"{series} {n} failed: {err}")
                    # A number the paper skipped 404s and is no fault.
                    if n == num or not (isinstance(err, urllib.error.HTTPError) and err.code == 404):
                        failed.append(f"{series} {n}")
        # No reindex here: recording one puzzle must not cost a whole-corpus pass
        # (it ran a daily unit past its limit). The filers do not reindex; the index
        # is untracked and rebuilt when the next unit's tree starts (ct_generated).
        if got:
            print(" ".join(got))
        # Red whatever else arrived: the workflow commits what did, then fails.
        if failed:
            print("failed " + ", ".join(failed))
            return 1
        if up_to_date and not got:
            print("up-to-date " + ", ".join(up_to_date))
            return 3
        return 0 if got else 1
    m = re.fullmatch(r"([a-z]+)-(\d+)", argv[0])
    if m and m.group(1) in GUARDIAN_SERIES:
        fetch_number(int(m.group(2)), m.group(1))
        return 0
    m = re.search(r"(\d{3,})", argv[0])
    if not m:
        raise SystemExit(f"Don't understand argument: {argv[0]}")
    fetch_number(int(m.group(1)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
