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

import fnmatch
import functools
import hashlib
import html
import itertools
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import lean_tables  # tables held without building the whole thing
import sharded_table  # the big ledgers kept as shard folders
from json_merge import puzzle_text, write_atomic  # every puzzle file's layout, written whole or not at all
from http_fetch import RETRY_STATUSES, polite_bytes as http_bytes, polite_get as http_get, polite_reply
import series as series_meta  # what each series IS; see tools/series.py
import provenance  # where each puzzle came from; see tools/provenance.py
import setters  # which setters have a page; see tools/setters.py
import corroborate  # every other source we hold; see tools/corroborate.py
import fetch_common  # the walk and refresh loop the daily fetchers share
import clue_types  # the closed list of clue types; see tools/clue_types.py
import puzzle_schema  # the file's shape and presence rule; see tools/puzzle_schema.py
import puzzle_paths  # where each file lives; see tools/puzzle_paths.py
import shim_record  # each shim's hash, vouched for by its stat
import nice_clue  # the "Nice clue" mark each annotation may earn; see tools/nice_clue.py
import solver_pick  # the "Solvers' pick" mark: clues two or more commenters named; see tools/solver_pick.py
import deleted_paths  # the commit that last deleted a path; see tools/deleted_paths.py
from clue_index import ClueIndex, StoredClueIndex, clue_keys  # which puzzles share clues
import groups  # linked answers; see tools/groups.py
import reprints  # a book and a paper printing one puzzle; see tools/reprints.py
from groups import entry_id
import definitions  # where each definition sits in its clue; see tools/definitions.py
import enumeration  # a clue's printed letter counts; see tools/enumeration.py
import label_words  # the label words kept out of a leader's clue; see tools/label_words.py
import count_leak  # the count kept out of a scan's clue text; see tools/count_leak.py
import boilerplate  # the paper's publishing notes in the preamble; see tools/boilerplate.py
import small_print  # the page's competition small print in a clue; see tools/small_print.py
import errata  # a paper's corrections in the preamble; see tools/errata.py
import quotes  # clue text is stored with straight quotes; see tools/quotes.py
import punctuation  # the marks no print breaks; see tools/punctuation.py
import dashes  # and one spelling of a dash and an ellipsis; see tools/dashes.py
import leading_quote  # and no stray quote or leaked number at an OCR clue's start; see tools/leading_quote.py
import enjoyment  # how much solvers enjoyed a puzzle; see tools/enjoyment.py
import puzzle_tags  # what is unusual about a puzzle; see tools/puzzle_tags.py
import puzzle_style  # whether a puzzle is a cryptic at all
import style_profile  # its bands, which the views in an index row depend on
from puzzle_paths import (  # re-exported for the tools that ask here
    puzzle_path, puzzle_files, resolve_puzzle as resolve_puzzle, shim_path)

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

# Series whose LINKED clues are enumerated one light at a time, so a leg's count
# is its own and not the answer's — `perLightEnumeration` in tools/series.py.
# Private Eye does this: Cyclops 401's 2-down reads "(& 22dn.) … (4-6)" for its
# own ten cells while 22-down reads "see 2dn. (6)" for its six. The Guardian and
# the Independent do the opposite — the whole count on the leading clue,
# nothing at all on the continuations ("See 3"). dissolve_false_groups() reads a
# group's counts as evidence and tools/puzzle_integrity.py weighs the same
# counts in check_length, and both read this set.
PER_LIGHT_ENUMERATION = {s for s, m in series_meta.SERIES.items()
                         if m.get("perLightEnumeration")}

# How the published JSON is spelled (the shims and the index): no whitespace.
COMPACT = (",", ":")


# Fetching, pacing and retrying live in tools/http_fetch.py; these names stay for the
# fetchers that import them from here.
def http_fetch(url, timeout=None):
    """(final url, bytes) of one GET: tools/http_fetch.py owns the UA, pacing and retries."""
    reply = polite_reply(url, timeout=timeout)
    return reply.url, reply.body


TAG_RE = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)[^>]*>")
ITALIC_TAGS = {"i", "em"}


def visible(s):
    """Drop Unicode format characters (U+200B zero-width space, U+200E
    left-to-right mark and friends).

    They are not clue text. They render as nothing, they survive a paste out of
    a word processor into a paper's CMS, and a clue made only of them looks
    like a clue to everything downstream and is unsolvable by anyone. They also
    take up offsets that every annotation fragment then has to step over.
    """
    return "".join(c for c in s if unicodedata.category(c) != "Cf")


def clue_words(clue):
    """A clue's words, which an annotation is written against: letters and
    digits only, in any script, accents folded, case dropped. Punctuation,
    quotes, dashes and spacing are typography; any other difference is a
    different clue, and an annotation written for one does not describe the
    other."""
    folded = unicodedata.normalize("NFKD", plain_text(clue) or "").lower()
    return "".join(c for c in folded if c.isalnum() and not unicodedata.combining(c))


def quoted(ann):
    """Every piece of clue text the stored annotation `ann` quotes: its
    definitions and their indicators, and every indicator and leaf of its
    wordplay tree."""
    import wordplay
    tree = ann.get("wordplay")
    defs = [d for d in ann.get("definitions") or [] if isinstance(d, dict)]
    texts = ([d.get("text") for d in defs]
             + [i.get("text") for d in defs for i in d.get("indicators") or [] if isinstance(i, dict)]
             + ([d.get(k) for d, k in wordplay._spans(tree)] if isinstance(tree, dict) else []))
    return [t for t in texts if isinstance(t, str) and t]


def written_against(puzzle):
    """{entry id: (annotation, clue text)}: the words each of `puzzle`'s
    annotations was written for."""
    return {entry_id(e): (e["annotation"], (e.get("clue") or {}).get("text") or "")
            for e in puzzle.get("entries") or [] if isinstance(e.get("annotation"), dict)}


def drop_stale_annotations(puzzle, *written):
    """`puzzle` without each annotation whose clue text has changed, since the
    first of `written` (written_against) holding that same annotation, to
    other words, or to text missing a phrase the annotation quotes. The entry
    goes back to the annotate backlog (annotate_check's annotateOnly) rather
    than reaching disk explained by words its clue does not have. New text
    that is SOURCE_CLUE_WRONG's correction of the old (a scan's slip mended,
    repair_fetched --annotated-mends) keeps an annotation quoting none of the
    mended words, as validate_annotations.check_clue_unchanged lets it stand."""
    entries = []
    for e in puzzle.get("entries") or []:
        ann, text = e.get("annotation"), (e.get("clue") or {}).get("text") or ""
        before = next((w[entry_id(e)][1] for w in written
                       if entry_id(e) in w and w[entry_id(e)][0] == ann), text)
        corrected = (clue_words(source_clue(puzzle.get("id"), entry_id(e), before)) == clue_words(text)
                     and corrected_clue(puzzle.get("id"), entry_id(e)) is not None)
        if text != before and ((clue_words(text) != clue_words(before) and not corrected)
                               or not all(q in text for q in quoted(ann))):
            e = {k: v for k, v in e.items() if k != "annotation"}
        entries.append(e)
    return {**puzzle, "entries": entries}


def has_words(clue):
    """A clue's text (its enumeration is kept apart, in `enumeration`) has to
    hold something, or the paper published nothing to solve.

    Something, not a letter, and not even a digit. A bare cross-reference is a
    whole clue — "␣␣␣␣␣ 9 (5)" is cryptic-30059 14-down, where the printed gap IS
    the wordplay and the 9 points at the rest of it. So is a clue with no
    alphanumerics at all: ")" is the whole of CLOSE BRACKETS, "?" of I HAVEN'T A
    CLUE, a line of morse of MORSE. Any character the setter printed is a clue,
    and only an empty remainder means the paper printed nothing to solve.

    Unicode format characters are already gone by the time this sees a clue —
    visible() and the italic-aware parser beside it both drop category Cf — so a
    clue built out of zero-width spaces is the empty string here, and still reads
    as blank rather than as punctuation the setter chose.
    """
    return bool(ENUMERATION_ONLY.sub("", clue or "").strip())


# A bare count in parentheses, "(8)" or "(3,4)": what the OCR keeps when it loses
# the words of a clue and reads only the enumeration printed after them. The
# enumeration has its own key, so text of nothing but one is an empty clue.
# tests/test_solve_queue_clues.sh restates this pattern on purpose.
ENUMERATION_ONLY = re.compile(r"\([\d,\-. ]*\)")


# A clue line made only of a pointer at clues printed somewhere else: "See
# special instructions", "See clues page", "Follow the link below to see today's
# clues". The Guardian's 2000-02 alphabetical jigsaws carry one on every light,
# because the clues went up on a separate page.
ELSEWHERE = re.compile(
    r"(?i)^\W*(?:please\W+)?(?:see|follow|click)\b"
    r"(?:\W*\b(?:the|link|below|here|to|see|today['’]?s|for|special|"
    r"instructions?|preamble|clues?|page)\b)+\W*$")


def placeholder_clues(entries):
    """{entry id} of the clues that are only pointers at clues printed elsewhere.

    Per puzzle, not per clue: one "(See special instructions)" among real clues
    is a light the preamble defines (cryptic-26741's 5-down), and is a clue.
    When every clue with words is such a pointer, the puzzle has no clues here
    at all, and each pointer counts as a missing clue."""
    worded = [e for e in entries if has_words(e["clue"].get("text", ""))]
    if worded and all(ELSEWHERE.match(e["clue"]["text"]) for e in worded):
        return {entry_id(e) for e in worded}
    return set()


def clued(entries):
    """The entries a solver can read a clue for: has_words, less placeholders."""
    if placeholder_clues(entries):
        return []
    return [e for e in entries if has_words(e["clue"].get("text", ""))]


# What a continuation leg's clue is made of once its enumeration is off: the
# word "see", the numbers it points at, and the words that join them. Nothing
# else — "See 5 across out to find another date" is wordplay that opens the
# same way and must not read as a pointer (cryptic 27,884).
# The space after "see" is optional because the paper's markup does not always
# print one: cryptic-23101's 9-across reads "See10" and cryptic-24418's 19- and
# 20-across both read "See17". A \b there would match nothing between "e" and
# "1", and those legs would read as wordplay.
# Stated once, in tools/groups.py, so every reader agrees on it.
CONTINUATION = groups.POINTER


def is_continuation(clue):
    """Is this clue nothing but a pointer at the light that carries the answer?

    "See 2", "See 1 down and 7", "See 23 13 across, or 11" — what the paper
    prints on the legs of a linked answer, and a clue with no wordplay in it.

    It matters because a count riding along with one — "See 2 (6)" on
    cryptic-23578's 7-down LOYOLA, six cells of IGNATIUS LOYOLA "(8,6)" — is the
    leg's OWN cell count and not a statement about the answer. The Guardian
    printed those routinely before about 2015. So a counted continuation is
    neither evidence that a group is false (dissolve_false_groups), nor a claim
    to lead the group it sits in (reconcile_groups), nor a length contradiction
    when it disagrees with the group's total (tools/puzzle_integrity.py
    check_length); all three ask here.
    """
    # Stripped of the ellipsis the paper chains consecutive clues with, because
    # a pointer wears it too: cryptic-21642's 5-down is "... see 22", the tail of
    # 22-down's own "... not to mention their friend ... (2,3,7,2,3,3)", and the
    # dots are the chain and not wordplay. Anchored on "see" without this, that
    # leg would read as a clue of its own. Leading dots only ever join a clue to its neighbour;
    # anything else in front of "see" still refuses, which is what keeps
    # "Follow, see 12 across" wordplay.
    return bool(CONTINUATION.match((clue or "").strip(" .…\t\n")))


# The exemption every rule about linked groups needs, stated once. Read by
# prune_one_sided_members below and by tools/validate_annotations.py
# check_groups, which must agree about which disagreements are the
# paper's doing rather than a fetch's.
_LEADER_REF = r"\d+\s*(?:across|down|ac|dn)?\.?"
LEADERS_NAMED = re.compile(
    rf"\s*See\s*({_LEADER_REF}(?:\s*(?:,|&|and)?\s*(?:also\s+)?{_LEADER_REF})*)"
    r"\s*(?:\(\d+(?:[,-]\d+)*\))?\.?\s*", re.IGNORECASE)


def leaders_named(clue):
    """How many leading clues a bare continuation ("See 19, 22") points at.

    A light can end MORE THAN ONE answer. Cryptic 28,687's 1-down is CLUB, the
    second word of both GOLDFISH CLUB (8,4) at 19-down and MONDAY CLUB (6,4) at
    22-down, and its clue reads "See 19, 22" — it names both, so it sits in
    both leaders' groups.

    A number may carry its direction ("See 1 across and 22", "See 22 and
    21down") and the pointer may end on the leg's own count ("See 2 and 24
    across (4)"). Zero for a clue with words of its own, which is not a
    continuation, and zero for a pointer that says anything else, "or" above
    all. That narrowness is the point: a continuation naming ONE leader is an
    ordinary leg and stays held to its group, which is what keeps the rules
    downstream worth anything.
    """
    m = LEADERS_NAMED.fullmatch(clue or "")
    return len(re.findall(r"\d+", m.group(1))) if m else 0


def separators(fmt, lengths):
    """A clue's `separators` from an enumeration like "4,2,3", one list per entry.

    "4,2,3" over one 9-letter entry -> [[{"at": 4, "mark": ","}, {"at": 6,
    "mark": ","}]]; the final boundary is the end of the answer and is not a
    separator. For a linked clue the offsets are split across the entries and
    re-based on each one, which is what the Guardian's own data does: "4,3,5,5"
    over TURNTHE + OTHERCHEEK puts marks at 4 and 7 on the first and at 5 on
    the second. An apostrophe is a mark of its own, not a word break: "6,1'8"
    gives "," at 6 and "'" at 7 (puzzle_integrity.check_apostrophes).
    """
    out = [[] for _ in lengths]
    pos = 0
    for piece in re.split(r"([,\-'])", (fmt or "").replace("’", "'")):
        if piece in (",", "-", "'"):
            # Which entry does this boundary fall in? The last one that ends at
            # or after it, so a separator sitting exactly on an entry boundary
            # is recorded on the entry that ends there.
            end = 0
            for i, n in enumerate(lengths):
                end += n
                if pos <= end:
                    out[i].append({"at": pos - (end - n), "mark": piece})
                    break
        elif piece:
            pos += int(piece)
    return [sorted(seps, key=lambda s: (s["at"], s["mark"])) for seps in out]


def separator_list(locations):
    """The Guardian's word breaks, {mark: [positions]}, as a clue's
    `separators`: [{"at", "mark"}] sorted by (at, mark)."""
    return sorted(({"at": at, "mark": mark} for mark, ats in (locations or {}).items() for at in ats),
                  key=lambda s: (s["at"], s["mark"]))


#: The keys of an entry's `clue`, in the order every writer spells them.
CLUE_KEYS = ("text", "enumeration", "separators", "italics", "missing", "redacted", "missingNote", "pairedCount")

#: An enumeration separators() can read: counts joined by "," "-" or "'".
CLUE_ENUMERATION = re.compile(r"\d+(?:[,\-']\d+)*")


def enumeration_separators(entries):
    """Set clue.separators on entries from each clue's printed
    `enumeration`, for sources that ship the clue text but no word
    breaks.

    The enumeration must add up to the entry's own length, or to its linked
    group's in group order, and is then split across the group as
    separators() does. Anything else (no enumeration, a total that fits
    neither) leaves the entry as it was. An apostrophe is filed as an "'"
    mark, which starts no new word."""
    by_id = {entry_id(e): e for e in entries}
    for e in entries:
        fmt = e["clue"].get("enumeration", "")
        if not CLUE_ENUMERATION.fullmatch(fmt):
            continue
        total = sum(enumeration.counts(fmt))
        group = [by_id[g] for g in e.get("group") or [] if g in by_id]
        if total == e["length"]:
            targets = [e]
        elif group and group[0] is e and total == sum(g["length"] for g in group):
            targets = group
        else:
            continue
        for t, seps in zip(targets, separators(fmt, [t["length"] for t in targets])):
            if seps:
                clue = {**t["clue"], "separators": seps}
                t["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
    return entries


LEXICON = ROOT / "tools" / "data" / "lexicon.tsv"

# Past this many lights a linked answer's orders are not tried: 7! tails.
ORDER_LIMIT = 8

# Linked answers the lexicon cannot put in order, because more than one
# arrangement of the lights spells words and only the phrase says which:
# (puzzle id, leader) -> the answer's lights in order. Read by group_orders.
# A leader that prints its clue on a later light of its answer is pinned here
# too (tools/groups.py): the paper's data lists the clue's light first, and a
# re-fetch would put it back.
GROUP_ORDER = {
    ("cryptic-21673", "26-across"): ["25-across", "26-across"],
    ("cryptic-21684", "25-across"): ["24-across", "25-across"],
    ("cryptic-22037", "21-across"): ["21-across", "9-across", "23-down", "11-across"],
    ("cryptic-22069", "16-across"): ["16-across", "19-across", "22-across", "23-across"],
    ("cryptic-22333", "3-down"): ["3-down", "24-across", "16-across", "22-across",
                                  "10-across", "23-across"],
    ("cryptic-22779", "4-down"): ["4-down", "21-across", "8-down", "22-down", "25-across",
                                  "17-down"],
    ("cryptic-22847", "11-across"): ["11-across", "20-across", "1-across", "26-across",
                                     "13-across", "27-across"],
    ("cryptic-22983", "9-across"): ["9-across", "20-across", "25-across", "6-down",
                                    "17-across", "19-across", "22-across", "5-down"],
    ("cryptic-23104", "5-down"): ["5-down", "1-down", "21-across", "23-down", "6-down"],
    ("cryptic-23332", "13-across"): ["13-across", "14-across", "16-down", "19-across",
                                     "24-across", "27-down", "20-across", "11-across"],
    ("cryptic-23610", "18-down"): ["18-down", "9-across", "10-across", "22-down", "12-across"],
    ("cryptic-24261", "24-across"): ["24-across", "19-down", "23-down", "10-across", "1-down"],
    # printed (5,3,5) for RUGBY WORLD CUP: RUGBY CUP WORLD cuts it as well
    ("independent-6540", "13-across"): ["13-across", "15-across", "18-across"],
}


class LexiconWords:
    """The words of lexicon_words(), a set to every caller: `in`, len(), iteration. Its ~190k words
    cost ~22 MB as a set of strings, and most processes ask a handful (a write checks one light
    group; a ligature check one clue), so they are kept as the file's own first column, one text,
    searched per question (~0.1 ms), until a process asks LOOKUPS_BEFORE_SET of them: that one
    builds the set, as it always was."""
    LOOKUPS_BEFORE_SET = 300

    def __init__(self, path, extra=("A", "I", "O")):
        def first_column():
            """A header line goes; every other line keeps its first column (what split("\\t", 1)[0] gives)."""
            text = bytearray()
            with open(path, "rb") as f:
                for line in f:
                    if not line.startswith(b"#"):
                        text += line.partition(b"\t")[0].rstrip(b"\n") + b"\n"
            return bytes(text)
        # Every write of a puzzle asks this, and the loop over 190,000 lines is ~0.15 CPU s: kept between processes.
        words = lean_tables.cached("lexicon_column", (path, __file__), first_column)
        self._text = b"\n" + "\n".join(extra).encode("utf-8") + b"\n" + words
        self._set = None
        self._asked = 0

    def _words(self):
        if self._set is None:
            self._set = frozenset(self._text.decode("utf-8").split("\n")[1:-1])
            self._text = None
        return self._set

    def __contains__(self, word):
        if isinstance(word, str) and "\n" in word:
            return False    # the words are lines: none holds a newline, so the set holds none either
        if self._set is None:
            self._asked += 1
            try:
                if (self._asked <= self.LOOKUPS_BEFORE_SET and isinstance(word, str)
                        and self._text is not None):
                    return b"\n" + word.encode("utf-8") + b"\n" in self._text
            except UnicodeEncodeError:
                pass
        return word in self._words()

    def __iter__(self):
        return iter(self._words())

    def __len__(self):
        return len(self._words())


@functools.lru_cache(maxsize=None)
def lexicon_words():
    """Every word in tools/data/lexicon.tsv, and the one-letter words it
    leaves out (a grid filler's list has no use for them; a phrase does)."""
    return LexiconWords(LEXICON)


def spells_words(counts, letters):
    """Does `letters`, cut by an enumeration's `counts`, read as lexicon words?"""
    words, i = lexicon_words(), 0
    for n in counts:
        if letters[i:i + n] not in words:
            return False
        i += n
    return i == len(letters)


#: The word breaks other puzzles print for an answer (tools/repair_fetched.py's
#: --write-breaks): {"breaks": {ANSWER: "5,3,2,5"}, "mixed": [ANSWER]}, the
#: second the answers printed both ways with neither settled.
BREAKS = ROOT / "tools" / "data" / "answer_breaks.json"


@functools.lru_cache(maxsize=None)
def answer_breaks():
    """(the BREAKS file's {answer: enumeration}, its mixed answers as a set);
    both empty without the file."""
    try:
        data = json.loads(BREAKS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, frozenset()
    return data.get("breaks") or {}, frozenset(data.get("mixed") or ())


def settled_breaks(printed):
    """The enumeration with word breaks that `printed` ({enumeration: how many
    puzzles print it}, of one answer's letters) settles, or None.

    The same letters are the same phrase: LAUGHOUTOFCOURT is "(5,3,2,5)" in
    every puzzle that clues it. Settled when the most printed broken
    enumeration is printed at least as often as the bare count, twice as often
    as the next broken one, and (against a bare count at all) at least twice.
    Measured on the 148 bare counts a re-read of an OCR'd Times gave their
    breaks: 129 are settled, 113 with the very marks the re-read read and 16
    with its counts but another mark (a hyphen for a comma), none wrong; a
    lexicon cut of the letters instead cut half the real one-word answers
    the lexicon lacks, and was dropped."""
    broken = sorted(((n, e) for e, n in printed.items() if not re.fullmatch(r"\d+", e)), reverse=True)
    if not broken:
        return None
    bare = sum(n for e, n in printed.items() if re.fullmatch(r"\d+", e))
    top, second = broken[0][0], broken[1][0] if len(broken) > 1 else 0
    if top < bare or top < 2 * second or (bare and top < 2):
        return None
    return broken[0][1]


def lost_word_breaks(puzzle, known=None):
    """{light id: enumeration or None} for each light whose clue prints one
    bare count over an answer other puzzles print with word breaks: the
    enumeration they settle on (a repair to make), None where they print it
    both ways and settle on neither (a read of the print). `known` is
    answer_breaks()'s pair. A light of a linked answer, or with no answer or a
    count that is not its answer's length, is left out. So is a light whose
    bare count was read off the print (no "countFrom": "grid"): the paper
    does print a bare count over an answer others print broken (The Times
    21,933's "(13)" for SHEEPSHEARING), and what it printed stands."""
    breaks, mixed = known or answer_breaks()
    out = {}
    for e in puzzle.get("entries") or ():
        clue, solution = e.get("clue") or {}, e.get("solution")
        if len(e.get("group") or ()) > 1 or not solution or clue.get("missing"):
            continue
        if clue.get("countFrom") != "grid":
            continue
        if not re.fullmatch(r"\d+", clue.get("enumeration") or "") or int(clue["enumeration"]) != len(solution):
            continue
        if solution in breaks:
            out[entry_id(e)] = breaks[solution]
        elif solution in mixed:
            out[entry_id(e)] = None
    return out


def group_orders(puzzle):
    """{leader id: the order its lights belong in} for each linked answer whose
    group lists them in another.

    A group's order is the answer's word order, and the paper's data does not
    always say it: the Guardian's pre-2015 markup gives each continuation a
    pair naming the leader and itself, so reconcile_groups has only a guess
    for the rest, and a blog-reconstructed grid knows the lights but not their
    sequence. The enumeration cannot settle it when it cuts every arrangement:
    cryptic-24447's ALL, AND, SUN, DRY under "(3,3,6)" cut as ALL SUN ANDDRY
    as readily as ALL AND SUNDRY. The words can: the leader's enumeration cut
    over the joined letters must read as lexicon words, and a stored order that
    does not, against exactly one other order that does, is the wrong order.
    GROUP_ORDER pins the answers where several orders read as words."""
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    out = {}
    for lead, g in groups.leaders(puzzle.get("entries") or []).items():
        pinned = GROUP_ORDER.get((puzzle.get("id"), lead))
        if pinned:
            if pinned != g and sorted(pinned) == sorted(g):
                out[lead] = list(pinned)
            continue
        if g[0] != lead or len(g) < 3 or len(set(g)) != len(g) or not set(g) <= set(by_id):
            continue
        if len(g) > ORDER_LIMIT or not all(by_id[m].get("solution") for m in g):
            continue
        counts = enumeration.counts((by_id[lead].get("clue") or {}).get("enumeration"))
        if sum(counts) != sum(len(by_id[m]["solution"]) for m in g):
            continue
        if spells_words(counts, "".join(by_id[m]["solution"] for m in g)):
            continue
        fits = [tail for tail in itertools.permutations(g[1:]) if list(tail) != g[1:]
                and spells_words(counts, "".join(by_id[m]["solution"] for m in (lead, *tail)))]
        if len(fits) == 1:
            out[lead] = [lead, *fits[0]]
    return out


def order_groups(puzzle, orders=None):
    """`puzzle` with every group in `orders` ({leader id: lights}, by default
    group_orders') and its word breaks split across the lights again in that
    order. Run on every write."""
    orders = group_orders(puzzle) if orders is None else orders
    if not orders:
        return puzzle
    puzzle = {**puzzle, "entries": [dict(e) for e in puzzle["entries"]]}
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for lead, order in orders.items():
        print(f"WARNING: {puzzle.get('id')} {lead}: group "
              f"{' + '.join(by_id[lead]['group'])} reordered to "
              f"{' + '.join(order)}", file=sys.stderr)
        by_id[lead]["group"] = order
        fmt = by_id[lead]["clue"].get("enumeration", "")
        if not CLUE_ENUMERATION.fullmatch(fmt):
            continue
        members = [by_id[m] for m in order]
        for m, seps in zip(members, separators(fmt, [m["length"] for m in members])):
            clue = {k: v for k, v in m["clue"].items() if k != "separators"}
            if seps:
                clue["separators"] = seps
            m["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
    return puzzle


def flatten_clue(s):
    """HTML clue text -> (plain text, italic ranges into that text as
    [{"at": start, "length": n}]).

    Both papers ship clues as HTML: an italicised title arrives as
    "<span>Case for </span><i>Turandot</i><span> lyrics…</span>". Storing that
    markup is wrong — the app escapes puzzle text, so the solver would read the
    tags — but so is throwing it away, because the italics are part of the clue: "<i>Times</i>
    desperately stifling question" is telling you the newspaper, not the plural
    of time.

    So the clue stays ONE plain string and the italics travel beside it as
    {"at", "length"} ranges, the clue's `italics`. The string has to stay plain because every
    annotation fragment is found in it with indexOf and highlighted by
    character offset; a tag in the middle would move every offset after it.
    Ranges are just a second list over the same offsets, so the two agree by
    construction, and app.js can cut the clue at the boundaries of both.

    The flatten runs character by character rather than as a regex sub so that
    unescaping entities and collapsing runs of whitespace — both of which
    change the length — carry the italic flags along with the characters they
    belong to.
    """
    # Nothing to flatten, so nothing is touched. Collapsing whitespace in a
    # clue that never had markup would edit the paper's own text — the
    # Independent really does print "Unsuitable pix?  I need ten developed" —
    # and worse, silently move every annotation offset in a file that had no
    # problem to fix.
    if "<" not in s and "&" not in s:
        return visible(s), []

    chars, depth, pos = [], 0, 0
    for m in TAG_RE.finditer(s):
        chars.extend((c, depth > 0) for c in html.unescape(s[pos:m.start()]))
        if m.group(2).lower() in ITALIC_TAGS:
            depth = max(0, depth + (-1 if m.group(1) else 1))
        pos = m.end()
    chars.extend((c, depth > 0) for c in html.unescape(s[pos:]))

    out = []
    for c, italic in chars:
        if unicodedata.category(c) == "Cf":
            continue
        if not c.isspace():
            out.append((c, italic))
        elif out and not out[-1][0].isspace():
            out.append((" ", italic))
    while out and out[-1][0].isspace():
        out.pop()

    ranges, start = [], None
    for i, (_, italic) in enumerate(out):
        if italic and start is None:
            start = i
        elif not italic and start is not None:
            ranges.append({"at": start, "length": i - start})
            start = None
    if start is not None:
        ranges.append({"at": start, "length": len(out) - start})
    return "".join(c for c, _ in out), ranges


def plain_text(s):
    """The text half of flatten_clue, for the strings that have no ranges to
    keep — annotation fragments, definitions, walkthroughs. Defined in terms of
    flatten_clue so the two can never disagree about where a character lands."""
    return flatten_clue(s)[0] if isinstance(s, str) else s


def extract_crossword_data(page_html):
    m = re.search(r'<gu-island name="CrosswordComponent"[^>]*props="([^"]*)"', page_html)
    if not m:
        # Not a SystemExit: walk()'s "malformed page etc. — keep going" handler
        # only catches Exception. A SystemExit here would escape that handler
        # and kill the whole backfill/extend walk on the first old-format page,
        # with no error attributed to the number that actually failed.
        raise ValueError("Could not find CrosswordComponent data in page")
    return json.loads(html.unescape(m.group(1)))["data"]


@functools.lru_cache(maxsize=None)
def blog_fact_hashes():
    """{puzzle id: a hash of its blog-facts sidecar}: what a row read off a
    puzzle's blog facts depends on (tools/row_cache.py), found without parsing."""
    import blog_store
    return blog_store.hashes()


def blog_facts_for(puzzle):
    """This puzzle's row of blog facts (the sidecar puzzles/<series>/<year>/<id>.blog,
    tools/blog_store.py), or None: the blog, its name, the post's url, and per
    entry id what the write-up marks."""
    import blog_store
    return blog_store.row_for(puzzle)


def with_blog_facts(puzzle):
    """The puzzle as the browser gets it: with what a blog's write-up marks
    about each clue we have not annotated ourselves (tools/blog_facts.py).

    The facts live in a sidecar, not in the puzzle file, because a re-fetch
    rewrites the file and the facts come from somewhere else entirely. A fact
    is dropped here if the clue it was read against has since changed: every
    definition must still sit at its `at`, and every indicator and block's
    clue words must still be in the clue."""
    row = blog_facts_for(puzzle)
    if not row:
        return puzzle
    out = {**puzzle, "blog": {"name": row["name"], "url": row["url"]}, "entries": []}
    for e in puzzle["entries"]:
        fact = row["entries"].get(entry_id(e))
        if fact and not e.get("annotation") and all(
                definitions.span_ok(d, e["clue"].get("text", "")) for d in fact.get("definitions", [])) and all(
                w in e["clue"].get("text", "") for w in [i["text"] for i in fact.get("indicators", [])]
                + [b["clueFragment"] for b in fact.get("blocks", [])]):
            e = {**e, "blog": fact}
        out["entries"].append(e)
    return out


def has_blog_hints(browser_puzzle):
    """Whether a puzzle as with_blog_facts() shapes it gives some clue hints read
    off a blog's write-up. The one definition behind every "hints via <blog>"
    badge: the index's blogHints, the app's title and rows, the archive, the
    README count. A puzzle with this and no annotation of ours is not "answers
    only"; one without it and without ours is."""
    return any(e.get("blog") for e in browser_puzzle["entries"])


def blog_annotation(e, puzzle=None):
    """A clue's blog facts shaped as the partial annotation app.js's blogAnn()
    makes of them, or None: what the static page and the social card read in
    place of an annotation we have not written. The answer is the solution,
    which the blog facts never carry; a linked lead's is its whole joined answer
    (`puzzle` holds the other lights)."""
    import annotation
    b = e.get("blog")
    if not b:
        return None
    defs = b.get("definitions") or []
    ann_answer = annotation.whole_answer(e, puzzle)
    ann = {"fromBlog": True, "answer": ann_answer, "type": b.get("type") or [],
           "indicators": list(b.get("indicators") or []),
           "blocks": [blog_block(ann_answer, block) for block in b.get("blocks") or []]}
    defs = defs if len(defs) == 2 and "double_definition" in ann["type"] else defs[:1]
    if defs:
        ann["definitions"] = [dict(d) for d in defs]
    return ann


def blog_block(answer, block):
    """A blog block as app.js's blogAnn() makes it: as the file holds it, and
    for a hidden word's carrier, the carrier note ours write."""
    note = "" if block.get("soundsLike") else carrier_note(answer, block["gives"], block["clueFragment"])
    return {**block, "note": note} if note else dict(block)


def carrier_note(answer, gives, frag):
    """app.js's carrierNote: "hidden in saW HIZbollah", the clue words `frag`
    with the run that spells `answer` in capitals, "hidden backwards in" where
    it is spelt reversed; "" unless `gives` is the answer and `frag` carries it
    and is more than it."""
    bare = lambda t: re.sub(r"[^A-Z]", "", (t or "").upper())
    want, at = bare(answer), [i for i, ch in enumerate(frag or "") if "A" <= ch.upper() <= "Z" and ch.isascii()]
    got = "".join(frag[i].upper() for i in at)
    if len(want) < 3 or bare(gives) != want or got == want:
        return ""
    back = want not in got
    start = got.find(want[::-1] if back else want)
    if start < 0:
        return ""
    lo, hi = at[start], at[start + len(want) - 1] + 1
    return ("hidden backwards in " if back else "hidden in ") + frag[:lo] + frag[lo:hi].upper() + frag[hi:]


def with_blog_marks(puzzle):
    """with_blog_facts(), with what the app would otherwise work out for itself on each clue's `blog`: `markAt`
    ({indicators: [at]}, as annotation.view() gives our own hints), where the page lights each indicator, and a
    hidden word's carrier note on its block. For the browser's file alone: the static pages and the cards
    make theirs with blog_annotation()."""
    import validate_link
    out = with_blog_facts(puzzle)
    if not any(e.get("blog") for e in out["entries"]):
        return out
    by_id = {entry_id(e): e for e in out["entries"]}

    def own(e):
        return (e.get("alteration") or {}).get("from") or e.get("solution") or ""

    def answer(e):
        """The letters app-core.js's blogAnn() builds the clue from: every light's of a linked answer, in the
        group's order, or this one's where a light is missing or blank."""
        lights = [by_id.get(i) for i in e.get("group") or []]
        if len(lights) > 1 and all(lt and lt.get("solution") for lt in lights):
            return "".join(own(lt) if lt is e else lt["solution"] for lt in lights)
        return own(e)

    def marked(e):
        fact = dict(e["blog"])
        if fact.get("blocks"):
            fact["blocks"] = [blog_block(answer(e), b) for b in fact["blocks"]]
        if fact.get("indicators"):
            fact["markAt"] = {"indicators": validate_link.indicator_marks(blog_annotation(e, out), e["clue"]["text"])}
        return {**e, "blog": fact}
    return {**out, "entries": [marked(e) if e.get("blog") else e for e in out["entries"]]}


# What the browser never reads, so the shims do not carry it: where the puzzle
# and its answers came from, and who wrote the hints, are for tools/ and the
# static pages, which read
# the .json; features and assembly.pieces are the annotation's working, not its
# hints (the app reads assembly.anagrams for its ring).
SHIM_DROP = ("source", "solutions", "annotatedBy")

# The fields every entry has, which a packed entry lists by position.
ENTRY_CORE = ("number", "direction", "position", "length", "clue", "solution")
DIRECTIONS = ("across", "down")

# Unpacks a shim's entries back into the objects every reader of
# window.CRYPTIC_PUZZLES expects. It rides in each shim rather than in app.js,
# so a shim means the same thing to any version of the app that loads it, and
# to the Node harnesses that evaluate shims on their own.
SHIM_UNPACK = (
    "window.CRYPTIC_PUZZLES=window.CRYPTIC_PUZZLES||{};"
    "(function(p){p.entries=p.entries.map(function(a){"
    "if(!Array.isArray(a))return a;"
    'var d=["across","down"][a[1]],e={number:a[0],direction:d,'
    "position:{x:a[2],y:a[3]},length:a[4],"
    'clue:typeof a[5]=="string"?{text:a[5]}:Array.isArray(a[5])'
    '?{text:a[5][0],enumeration:a[5][1]}:a[5],solution:a[6]};'
    "for(var k in a[7])e[k]=a[7][k];return e});"
    "window.CRYPTIC_PUZZLES[p.id]=p})")


def pack_clue(clue):
    """A clue as a shim spells it; see pack_entry."""
    if set(clue) == {"text"}:
        return clue["text"]
    if set(clue) == {"text", "enumeration"}:
        return [clue["text"], clue["enumeration"]]
    return clue


def pack_entry(e):
    """An entry as a shim spells it: [number, 0 across | 1 down, x, y, length,
    clue, solution, {everything else}], or the entry itself when it does not
    have exactly that shape. SHIM_UNPACK is the inverse, and
    tests/test_shim_format.py holds the two to it over the whole corpus.

    The field names were a third of every shim, repeated on each of a million
    entries. For the same reason a clue that is only text is packed as the bare string, and one that
    is text and enumeration as [text, enumeration], which SHIM_UNPACK turns
    back into {"text": ...} and {"text": ..., "enumeration": ...}."""
    pos = e.get("position")
    if not (all(k in e for k in ENTRY_CORE)
            and e["direction"] in DIRECTIONS and type(e["number"]) is int
            and isinstance(pos, dict) and set(pos) == {"x", "y"}
            and isinstance(e["clue"], dict)):
        return e
    rest = {k: v for k, v in e.items() if k not in ENTRY_CORE}
    packed = [e["number"], DIRECTIONS.index(e["direction"]), pos["x"], pos["y"],
              e["length"], pack_clue(e["clue"]), e["solution"]]
    return packed + [rest] if rest else packed


def browser_puzzle(puzzle):
    """The puzzle as window.CRYPTIC_PUZZLES holds it once its shim has run.
    The file goes through annotation.view_puzzle() first, so the app reads
    the derived fields (name, series, type, answer, blocks, ...);
    tests/test_shim_format.py holds a puzzle's shim to that view."""
    import annotation
    out = {k: v for k, v in with_blog_marks(annotation.view_puzzle(puzzle)).items() if k not in SHIM_DROP}
    # Where a model's solve sits beside printed answers, the page says how many are
    # printed (and a blog's name when a write-up printed them): the shim drops
    # `solutions`, so these two are all the app has of it. Written only then.
    out.update(provenance.shim_facts(puzzle))
    # The whole sentence made of them, which the app is to show in place of its own.
    if note := provenance.solve_note(puzzle):
        out["solveNote"] = note
    # The index row's `annotated`, stamped so the browser never re-derives it
    # (boot.js fastOpen draws from this file before the index has the row).
    out["annotated"] = puzzle_is_annotated(puzzle)
    picked = solver_pick.picks(out.get("id"))   # the clues solvers named, read at build like the Nice clue mark
    mostly = nice_clue.mostly_definitions(out)

    def holder(h):
        return ({**h, "annotation": browser_annotation(
            h["annotation"], f"{h.get('number')}-{h.get('direction')}" in picked, mostly)}
                if isinstance(h.get("annotation"), dict) else h)
    out["entries"] = [
        {**holder(e), "alsoLeads": [holder(h) for h in e["alsoLeads"]]} if e.get("alsoLeads") else holder(e)
        for e in out["entries"]]
    if out.get("offGrid"):
        out["offGrid"] = [holder(h) for h in out["offGrid"]]
    # Clues listed in tools/data/shape_reannotate/ and still flagged are known-bad walkthroughs
    # awaiting a redo: the app shows "being rewritten" instead of their
    # step-by-step and building blocks. Not every row hides: a clue whose only live finding is one
    # of shape_queue.SHOWING_DETECTORS (indicator_copy: the tree is sound, only which copy of a
    # repeated indicator is coloured is in doubt) keeps its walkthrough. Read from the file on every build, so a
    # clue that leaves the queue is back on the next deploy with no list to edit.
    import shape_queue
    redo = shape_queue.hidden(out)
    if redo:
        # On the annotation, because that is what the ladder is built from.
        out["entries"] = [{**e, "annotation": {**e["annotation"], "redo": True}}
                          if f"{e['number']}-{e['direction']}" in redo and isinstance(e.get("annotation"), dict) else e
                          for e in out["entries"]]
    return out


def browser_annotation(ann, picked=False, in_mostly_definitions=False):
    """The annotation without features or assembly.pieces, `nice: true` when
    it earns the "Nice clue" mark (nice_clue.is_nice, which asks whether its
    puzzle is mostly definitions: computed here from the features it drops,
    never stored in a puzzle file), and `pick: true` when
    `picked` (solvers named its clue, tools/solver_pick.py) and the walkthrough
    shows the clue (not a "see" clue, not one withheld as unsound)."""
    out = {k: v for k, v in ann.items() if k != "features"}
    if nice_clue.is_nice(ann, in_mostly_definitions):
        out["nice"] = True
    if picked and not ann.get("seeClue") and not ann.get("withheld"):
        out["pick"] = True
    build = {k: v for k, v in (ann.get("assembly") or {}).items() if k != "pieces"}
    if build:
        out["assembly"] = build
    else:
        out.pop("assembly", None)
    return out


def write_shim(path, puzzle):
    """Regenerate puzzles/<id>.js from the puzzle in puzzles/<series>/<year>/<id>.json.

    The site is openable from file:// (README), where fetch() is blocked, so
    app.js loads each puzzle by injecting a <script> tag. That is the only
    reason this form exists: it is build output, gitignored, and hand edits to
    it are overwritten by the next --reindex. The source of truth is the
    puzzle's .json (puzzle_paths.file_for).

    Packed, compact JSON: the shims are a third of the published site, which
    GitHub Pages caps at 1 GB, and nothing reads them but a JavaScript parser.
    What lands in window.CRYPTIC_PUZZLES is browser_puzzle(), key for key.
    index.json's ?v= hash is taken off these bytes, so a change to how they
    are spelled refetches every puzzle once; the social cards are keyed on the
    puzzle's content instead (make_og_card.card_key) and do not notice.
    """
    write_atomic(shim_path(path), shim_text(path, puzzle))


def shim_text(path, puzzle):
    """What write_shim() writes for the puzzle in path."""
    puz = browser_puzzle(puzzle)
    puz["entries"] = [pack_entry(e) for e in puz["entries"]]
    payload = json.dumps(puz, ensure_ascii=False, separators=COMPACT)
    acquirer = (puzzle.get("source") or {}).get(
        "acquiredBy") or "tools/fetch_puzzle.py"
    return (f"// Generated by {acquirer} from {path.name}. Puzzle © its original publisher.\n"
            f"{SHIM_UNPACK}({payload});\n")


def read_puzzle_file(path):
    """The puzzle in a puzzle file. Plain JSON — the file IS the payload."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        raise SystemExit(f"{path}: not valid JSON — {err}")


def read_puzzle_view(path):
    """The puzzle as every reader of derived fields wants it: through
    annotation.view_puzzle() (series, name, and each annotation's type,
    answer, indicators, linkWords, blocks, assembly derived). Read-only: a
    tool that writes the puzzle back reads the raw file with
    read_puzzle_file, or it would write the derived fields into the file."""
    import annotation
    import view_spool   # one view per puzzle for a cold build's four maps (CT_VIEW_SPOOL; off elsewhere)
    return view_spool.view(path, lambda p: annotation.view_puzzle(read_puzzle_file(p)))


def generator_of(path):
    """The tool source.acquiredBy already names as the acquirer, or the default for a
    new file.

    This records what ACQUIRED the puzzle, which is a fact about the fetcher and
    not about whichever tool most recently rewrote the annotations inside it.
    Restamping it destroys the acquisition record, so preserving is the
    DEFAULT below, so a caller cannot silently
    relabel a puzzle by forgetting an argument; a fetcher that really is the
    acquirer says so explicitly.

    source.acquiredBy is the record, and the only one: provenance.acquired_by()
    checks it against the tools that can fetch from the series and host, so a
    caller's string cannot relabel it as an impossible one.
    """
    if not path.exists():
        return "tools/fetch_puzzle.py"
    source = read_puzzle_file(path).get("source") or {}
    return source.get("acquiredBy") or "tools/fetch_puzzle.py"


def committed_copy(puzzle):
    """The puzzle's file as last committed, or None: what a puzzle that was
    deleted and is being filed again looked like before. That is HEAD's copy,
    or for a file deleted in an earlier commit, the copy that commit removed."""
    path = puzzle_paths.file_for(puzzle)
    if path is None or not path.is_relative_to(ROOT):
        return None
    rel = path.relative_to(ROOT).as_posix()
    out = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        gone = deleted_paths.last_deletion(
            ROOT, rel, puzzle_paths.PUZZLE_DIR.relative_to(ROOT).as_posix())
        if gone:
            out = subprocess.run(["git", "-C", str(ROOT), "show", f"{gone}^:{rel}"],
                                 capture_output=True, text=True)
    try:
        return json.loads(out.stdout) if out.returncode == 0 else None
    except ValueError:
        return None


def keep_reading(old, puzzle):
    """Give `puzzle` the held file's `preambleGrants` while its preamble and theme clue are the ones they were read from."""
    if old is None or "preambleGrants" not in old:
        return
    if all(puzzle.get(k) == old.get(k) for k in ("preamble", "themeClue")):
        puzzle.setdefault("preambleGrants", old["preambleGrants"])
    elif puzzle.get("preambleGrants") == old["preambleGrants"]:
        puzzle.pop("preambleGrants")


def recheck_for_preamble(old, puzzle):
    """A preamble filed or changed by this write marks the standing withheld clues of `puzzle` `recheck`
    (tools/recheck_withheld.py): the note may explain what stopped them. Once per change, since the run that
    withholds one again writes a record without the mark. A change of spacing or punctuation alone is none."""
    words = lambda p: "".join(c for c in str(p.get("preamble") or "").lower() if c.isalnum())
    if old is None or not words(puzzle) or words(puzzle) == words(old):
        return
    import recheck_withheld  # here, not at the top: it is a tool that imports this module
    for _, e in clues_by_id(puzzle):
        if recheck_withheld.refusal(e, puzzle) is None:
            e[WITHHELD] = {**e[WITHHELD], RECHECK: RECHECK_PREAMBLE}


def write_puzzle_file(path, puzzle, generator=None, dry_run=False, awaits=True):
    """Write `puzzle` and its shim; return the path written.

    awaits=False lets the write drop `awaitsPreamble` with no preamble filed
    (tools/await_preamble.py --withhold); any other writer keeps the mark.

    dry_run runs every check and refusal exactly as a write would, then returns
    the path without writing a file, shim, index entry, ledger line or book
    twin: a caller's count of what would file is the real run's count.

    Inside the corpus the caller's path names the puzzle, not the place: the
    file goes where puzzle_paths.file_for() puts it, and any copy of the same
    id in another year folder is removed, so a corrected date moves the file
    and no writer can file a puzzle under the wrong year. Outside it (fixtures,
    a fetcher's --out-dir) the path is used as given."""
    # The file is named by the id, and the id carries the series, so two papers
    # that reach the same number cannot land on the same file — the collision is
    # impossible rather than guarded against. This assert is the one thing left
    # that could break that: a caller writing a puzzle under another id's name.
    path = Path(path)
    assert path.name == f"{puzzle['id']}.json", (
        f"{path.name} is not where {puzzle['id']} goes — that is "
        f"{puzzle['id']}.json. Ask puzzle_path() for it.")
    corpus = puzzle_paths.in_corpus(path)
    held = puzzle_paths.find(puzzle["id"]) if corpus else (path if path.exists() else None)
    old = read_puzzle_file(held) if held else None
    generator = generator or generator_of(held or path)
    # A flag no longer asked or stored goes from every clue of a puzzle written (annotation.RETIRED_FLAGS),
    # and from the held copy it is compared with: an annotation carried unchanged must still equal the held one.
    import annotation
    annotation.drop_retired_flags(puzzle)
    if old is not None:
        annotation.drop_retired_flags(old)
    # The held clues the writer keeps as they are (kept_held_clues, below).
    kept = kept_clues(old, puzzle)
    # What each annotation was written for: the held file's words, or the
    # writer's own for one it wrote now.
    written = (written_against(old) if old is not None else {}), written_against(puzzle)
    # Every write to the corpus is corroborated against the other sources we
    # hold for the puzzle, here, so that a new fetcher cannot skip it. Only the
    # real corpus: the caches describe the real puzzles and the ledger records
    # them, so a fixture written anywhere else is neither looked up nor ledgered.
    # See tools/corroborate.py.
    # A linked answer's lights in the order that reads as words, before the
    # sources are compared against the joined answer.
    puzzle = order_groups(puzzle)
    # A count the paper printed wrong: the answer's breaks are the intended one's.
    puzzle = mend_printed_counts(puzzle)
    # A clue with the next clue's number and words spliced onto its end loses them.
    puzzle = mend_spliced_clues(puzzle)
    # A clue that has its words now is no longer one the paper printed none for.
    puzzle = mend_found_words(puzzle)
    # The page's competition small print read into a clue goes (tools/small_print.py).
    small_print.mend(puzzle)
    # A puzzle built fresh from a page names its `series` and `name`; the file
    # stores neither, only the prize/title/label facts display_name needs.
    if "series" in puzzle or "name" in puzzle:
        puzzle = {**{k: v for k, v in puzzle.items() if k not in ("series", "name")},
                  **series_meta.name_facts(puzzle)}
    # The setter's instructions recorded for this puzzle (PREAMBLE_ROWS) go on
    # whatever rewrites it: a page reader brings clues and no preamble.
    if corpus and not puzzle.get("preamble"):
        row = PREAMBLE_ROWS.get(puzzle["id"], {})
        puzzle = {**puzzle, **{k: row[k] for k in ("preamble", "themeClue", "preambleGrants")
                               if row.get(k) and not puzzle.get(k)}}
    # A paper's publishing notes in the preamble go, and its erratum fixes
    # its clue, whoever wrote the file: tools/boilerplate.py, tools/errata.py.
    boilerplate.apply(puzzle)
    errata.apply(puzzle)
    # The reading of a preamble stays with that preamble, whatever writer rewrites the file; a
    # changed one is read again (tools/read_preamble.py).
    keep_reading(old, puzzle)
    # A puzzle awaiting its preamble awaits it until one is filed, whatever
    # writer rewrites it; then it is annotated again.
    # A themeClue stands in for the preamble (tools/file_preambles.py).
    # Nor does one of a paper and year that printed clues with no definition (wordplayOnly) await any.
    if puzzle.get("preamble") or puzzle.get("themeClue") or style_profile.of(puzzle).allows_flag("wordplayOnly"):
        puzzle.pop("awaitsPreamble", None)
    elif awaits and old is not None and old.get("awaitsPreamble") is True:
        puzzle["awaitsPreamble"] = True
    if path.resolve().is_relative_to((ROOT / "puzzles").resolve()):
        if dry_run:
            import tempfile
            with tempfile.TemporaryDirectory() as scratch:
                puzzle = corroborate.corroborate(puzzle, ledger=Path(scratch) / "ledger.json")
        else:
            puzzle = corroborate.corroborate(puzzle)
    # Whatever changed a clue's text (the writer's re-read, an erratum, the
    # corroborated reading above), an annotation written for the old words
    # does not reach disk on the new ones.
    # Clue text is stored with straight quotes, whoever served it curled, and
    # that comes FIRST: a re-fetch serving "resident’s" for our stored
    # "resident's" is the same clue, not a changed one, and judged curly it
    # failed the quoted-phrase test below and lost the annotation of every clue
    # with an apostrophe (cryptic-30140, stripped and re-annotated in a loop).
    puzzle = quotes.straighten(puzzle)
    puzzle = drop_stale_annotations(puzzle, *written)
    # The count a scan reader left on a clue's words goes; no filer's reading keeps it (enumeration.left_count).
    # A puzzle built fresh from a page names no channel yet (provenance.stamp gives it below): the generator's is the one.
    puzzle = mend_left_counts(puzzle, generator)
    # A puzzle built fresh from a page names only its url; the file's own
    # source says when it was acquired, and re-fetching it does not change
    # that. The old answers' origin is carried under whatever solutions the
    # writer gives, so a replaced model fill is remembered (provenance.derive),
    # and the hints' credits so hints merged back in keep them. The old
    # solution detail is not: a writer that keeps the old answers carries it.
    if old is not None:
        puzzle = {**puzzle, "source": {**(old.get("source") or {}),
                                       **(puzzle.get("source") or {})}}
        puzzle["solutions"] = {
            **provenance.drop_solution_detail(old)["solutions"],
            **(puzzle.get("solutions") or {})}
        if "annotatedBy" not in puzzle and old.get("annotatedBy"):
            puzzle["annotatedBy"] = old["annotatedBy"]
    # A light the paper printed is no second-solve's or re-solve's: the print settles what those records doubted, so a
    # re-read that brings printed answers to a model-solved puzzle is written, not refused whole by provenance.check.
    if isinstance((puzzle.get("solutions") or {}).get("printed"), dict):
        puzzle = {**puzzle, "solutions": {k: (dict(v) if isinstance(v, dict) else v)
                                          for k, v in puzzle["solutions"].items()}}
        provenance.drop_second_looks(puzzle)
    # The arrival date only ever moves earlier. A writer's puzzle can carry a
    # later one (a cache copy stamped the day it was read), and a puzzle
    # deleted and filed again has no file on disk, only its committed copy.
    prior = old if old is not None else (committed_copy(puzzle) if corpus else None)
    dates = [d for d in ((prior or {}).get("source", {}).get("acquiredOn"),
                         (puzzle.get("source") or {}).get("acquiredOn"))
             if provenance.ISO_DATE.fullmatch(d or "")]
    if dates:
        puzzle = {**puzzle, "source": {**(puzzle.get("source") or {}),
                                       "acquiredOn": min(dates)}}
    # Every write of a puzzle file records where the puzzle came from, here,
    # rather than in each tool that writes one. See
    # provenance.stamp.
    puzzle = provenance.stamp(puzzle, generator)
    # The label words a scan's reader left at the head of a linked leader's clue go. After the stamp: a puzzle
    # filed fresh names its channel only there, and cut before it, nothing was cut (nation-697, nation-599).
    puzzle = label_words.mended(puzzle)
    # An OCR channel's clue is written with punctuation's certain mends made
    # ("by.clever", "''" for '"'), whoever read it; what is left is refused
    # below (puzzle_integrity.check_new_punctuation).
    if (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS and punctuation.faulted(puzzle):
        puzzle = json.loads(json.dumps(puzzle))
        punctuation.mend_puzzle(puzzle)
    # Clue text spells the house dash " \u2014 " and ellipsis "\u2026", offsets moved.
    puzzle = dashes.normalise(puzzle)
    # An OCR clue opens with a quote only when it is a quotation: a stray one,
    # or a clue number leaked after it, goes (tools/leading_quote.py).
    puzzle = leading_quote.normalise(puzzle)
    # An absent key means empty, so no writer can put a null or an empty value
    # on disk: tools/puzzle_schema.py.
    puzzle = puzzle_schema.prune(puzzle)
    # A kept annotation follows a clue text that changed (a reread's new dash): its wordplay
    # offsets move with the words, as set_clue_text moves them.
    puzzle = definitions.carry_changed_texts(old, puzzle)
    # Writers name a definition's words; its offset in the clue is computed.
    puzzle = definitions.place_puzzle(puzzle)
    # `asymmetric` stays with the grid it was confirmed for, whatever writer rewrites the file, and comes
    # over from the clues-only record of a puzzle filed with its grid (tools/grid_halfturn.py carry).
    import clues_only  # lazy: it imports this module
    import grid_halfturn
    grid_halfturn.carry(prior, puzzle, clues_only.read(puzzle["id"]) if corpus and prior is None else None)
    # Every object's keys in the schema's order, so no writer's order survives.
    puzzle = puzzle_schema.order(puzzle)
    puzzle = kept_held_clues(old, puzzle, kept)
    # A `spelling` held on a light with no answer becomes derived once a solve brings one.
    puzzle_schema.drop_carried_spellings(old, puzzle)
    recheck_for_preamble(old, puzzle)
    # Every write goes through the corpus sweep's per-puzzle checks, so no
    # fetcher can write what tools/puzzle_integrity.py would report.
    import puzzle_integrity  # lazy: it imports this module
    puzzle_integrity.refuse_bad_write(puzzle, old)
    # Nor what its cross-file DATE check would: a date out of order with the
    # puzzles filed either side, or a filed puzzle moved to a later reprint.
    if corpus:
        puzzle_integrity.refuse_misdated_write(puzzle, old)
    # A new id is refused when its clues are another held puzzle's, whichever
    # filer wrote it, and every corpus write enters the index, so a second
    # copy filed by the same run is refused too.
    # An unsolved, unannotated book file of its clues gives way (unsolved_book_yields): retired once this is written.
    yielded = check_not_copy(puzzle, record=not dry_run) if corpus and held is None else []
    if corpus and old is not None:
        check_not_become_copy(old, puzzle)
    dest = puzzle_paths.file_for(puzzle) if corpus else path
    if dry_run:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Whole or not at all: a long job's checkpoint (tools/durable.sh) commits
    # the corpus while its writer is still filing, and a kill mid-write must
    # not leave half a file for the next start to salvage.
    write_atomic(dest, puzzle_text(puzzle))
    if held and held.resolve() != dest.resolve():
        held.unlink()
    # A puzzle filed with its grid leaves the clues-only state: one id, one
    # state (tools/clues_only.py).
    if corpus:
        import clues_only  # lazy: it imports this module
        if (waiting := clues_only.find(puzzle["id"])) is not None:
            waiting.unlink()
        if held is None or (_CLUE_INDEX is not None
                            and _CLUE_INDEX_DIR == puzzle_paths.PUZZLE_DIR):
            clue_index().add(puzzle["id"], puzzle)
        for book, book_path in yielded:
            retire_yielded_book(book, book_path, puzzle["id"])
    # The browser cannot fetch() off file:// (README: the site runs from disk),
    # so it is fed a generated script instead. Written here as well as by
    # --reindex because a fetcher that has just rewritten a puzzle must not
    # leave the copy the site loads showing yesterday's.
    write_shim(dest, puzzle)
    return dest


def kept_clues(old, puzzle):
    """{light: clue text} of each OCR clue (provenance.OCR_CHANNELS) `puzzle` keeps word for word
    from the held file `old`: a writer merging answers into it, or mending another clue."""
    if old is None or (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
        return {}
    def text(e):
        clue = e.get("clue")
        return clue.get("text") if isinstance(clue, dict) else None
    was = {(e.get("number"), e.get("direction")): text(e) for e in old.get("entries") or ()}
    return {(e.get("number"), e.get("direction")): text(e) for e in puzzle.get("entries") or ()
            if text(e) and was.get((e.get("number"), e.get("direction"))) == text(e)}


def kept_held_clues(old, puzzle, kept):
    """`puzzle` with each clue of `kept` (kept_clues: one the writer gave as `old` holds it) that this
    write's own mends changed into one the write gate refuses as new (punctuation.gate_refuses: a
    stop dropped from "one . , owner" leaving "one , owner"; a run of spaces cut from "Gaping ,
    mouth heartily  taking" leaving a spaced comma) put back as `old` holds it, its annotation too.
    The held words pass the gate, so the write stands; mended, it was refused whole, the answers it
    merged with it (10-25: 17 Times grids). The clue stays due for its re-read (edition_commit.strayed)."""
    if not kept:
        return puzzle
    was = {(e.get("number"), e.get("direction")): e for e in old.get("entries") or ()}
    back = []
    for i, e in enumerate(puzzle.get("entries") or ()):
        key = (e.get("number"), e.get("direction"))
        clue = e.get("clue")
        if key in kept and isinstance(clue, dict) and clue.get("text") != kept[key] and punctuation.gate_refuses(clue):
            back.append((i, key))
    if not back:
        return puzzle
    puzzle = json.loads(json.dumps(puzzle))
    for i, key in back:
        e, h = puzzle["entries"][i], was[key]
        e["clue"] = json.loads(json.dumps(h["clue"]))
        if h.get("annotation") and h.get("solution") == e.get("solution"):
            e["annotation"] = json.loads(json.dumps(h["annotation"]))
    return puzzle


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


def _cuts_into(counts, lengths):
    """Can `counts` be cut into consecutive runs summing to each of `lengths`?

    "(4,5,5,2,1,3)" over ROME / WASNT / BUILTIN / ADAY is 4 | 5 | 5,2 | 1,3 —
    one light can hold several enumerated words, so this is a partition test
    and not a pairing.
    """
    i = 0
    for n in lengths:
        got = 0
        while got < n and i < len(counts):
            got += counts[i]
            i += 1
        if got != n:
            return False
    return i == len(counts)


def _subset_that_fits(lead, rest, counts, by_id):
    """The lights of `rest` the leader's enumeration actually counts, and the ones
    it does not. Both empty when the answer is not decided by arithmetic alone.

    Asked only when NO arrangement of the whole closure cuts into the leader's
    count, which is the union having gone too far. The Guardian's older markup
    writes a themed puzzle's cross-references as pairs — cryptic-23228 hangs six
    lines of Wordsworth's Lucy off 9-across, each leg storing [9-across, itself]
    — and a union over pairs sharing one hub makes eight lights of what the clue
    counts as two. The leading clue counts its whole answer and nothing else, so
    the subset its counts cut into is the answer; the rest were never in it.

    Taken only when exactly one subset cuts, for reconstruct_groups' reason: two
    readings that both add up are two answers this data cannot tell apart.
    """
    if len(rest) > RECONSTRUCT_LIMIT:
        return [], []
    found = {}
    for size in range(1, len(rest)):
        for sub in itertools.combinations(rest, size):
            ok = [tail for tail in itertools.permutations(sub)
                  if _cuts_into(counts, [by_id[m]["length"] for m in (lead, *tail)])]
            if ok:
                found[frozenset(sub)] = ok
    if len(found) != 1:
        return [], []
    (keep, ok), = found.items()
    return ok, [m for m in rest if m not in keep]


def reconcile_groups(entries):
    """Make every member of a linked clue name the same group.

    The Guardian writes a `group` on each entry, and on one puzzle in the corpus
    the members disagree: Prize 29,069's 3-down says [3-down, 21-across] while
    13-across says [3-down, 13-across], so LONDON SYMPHONY ORCHESTRA is stored
    as two answers that hold 15 of the clue's promised 23 letters. A linked
    group is an equivalence class — if 13-across is grouped with 3-down then it
    is grouped with everything 3-down is — so the union is the only reading the
    paper's own data supports, and taking it costs nothing on the 4,339 groups
    whose members already agree (they are left untouched, order included).

    The union fixes membership; ORDER then comes from the clue, because the
    members' lists do not settle it. The leading light carries the enumeration
    for the whole answer, so the one arrangement whose lights the enumeration
    cuts into is the answer's own word order: (6,8,9) over LONDON 6, SYMPHONY 8,
    ORCHESTRA 9 admits 3-down, 13-across, 21-across and nothing else. If the
    enumeration leaves it open the leader's stated order is kept and the
    newcomers are appended in grid reading order, which is a guess, and the
    order is the answer's spelling: order_groups replaces it on write wherever
    the words settle it (group_orders).
    """
    by_id = {entry_id(e): e for e in entries}
    closure = {}
    for e in entries:
        for eid in e.get("group") or []:
            closure.setdefault(eid, set()).update(e["group"])
    merging = True
    while merging:                      # groups are tiny; this settles at once
        merging = False
        for eid, members in closure.items():
            grown = members.union(*(closure.get(m, {m}) for m in members))
            if grown != members:
                closure[eid], merging = grown, True

    for members in {frozenset(v) for v in closure.values()}:
        if len(members) < 2 or not members <= set(by_id):
            continue
        stated = [by_id[m].get("group") or [] for m in members]
        if all(set(s) == members for s in stated):
            continue                    # the paper already agrees with itself
        # A light whose own clue is a bare pointer does not lead, however the
        # paper ordered the pair it wrote. The Guardian's older markup writes
        # every link as a two-element group that names ITSELF first, so in a
        # chain (26 pairs with 8, 26 pairs with 17, 17 pairs with 20) the middle
        # light claims to lead on nothing but list order, and the count riding
        # on its "See 26 (7,8)" is its own legs' cells, never the answer's.
        # Counted as a claimant it would win the election against the real
        # leading clue and take the whole group down with it: cryptic-22249's
        # EVERYONE SUDDENLY BURST OUT SINGING would be read as 8 of its 31 cells.
        leads = {s[0] for s in stated
                 if s and not is_continuation(by_id[s[0]]["clue"].get("text", ""))}

        # Several lights each claiming to lead. The enumeration settles it,
        # because a leading clue counts its WHOLE answer: weigh each claimant's
        # own count against the lights it own claims, and the claim that does not
        # add up is the one to drop. Cryptic 28,627 resolves its bare "See 22" to
        # 22-across, whose own finished clue reads "(6)" for a six-letter OPTICS,
        # making a ten-letter answer out of a six-letter count; 22-down's "(5-4)"
        # over ORANG and UTAN is exactly nine. So 22-down leads, and 22-across —
        # in the closure only because the paper put it there — has its group
        # removed and goes back to being its own answer.
        if len(leads) > 1:
            def adds_up(claim):
                said = by_id[claim]["clue"].get("enumeration")
                own = [m for m in by_id[claim].get("group") or []]
                return bool(said) and _cuts_into(
                    enumeration.counts(said), [by_id[m]["length"] for m in own])
            winners = [c for c in sorted(leads) if adds_up(c)]
            if len(winners) != 1:
                # Every claim adds up, so they are all true and the light they
                # share is in more than one answer — cryptic 28,687's 1-down CLUB
                # ends both GOLDFISH CLUB (8,4) and MONDAY CLUB (6,4), and its own
                # clue says "See 19, 22". Each leading clue keeps its own group,
                # so once collapse() runs the shared light sits in both, which is
                # what the paper published.
                print(f"WARNING: {'/'.join(sorted(members))}: "
                      + ("a light shared by several answers — left as published"
                         if winners else "no claim on this group adds up — left alone"),
                      file=sys.stderr)
                continue
            keep = by_id[winners[0]].get("group") or []
            for m in members:
                by_id[m]["group"] = list(keep) if m in keep else None
                if by_id[m]["group"] is None:
                    del by_id[m]["group"]
            print(f"WARNING: {winners[0]}'s group was contested; reading it as "
                  + " + ".join(keep), file=sys.stderr)
            continue

        rest = sorted(members - leads, key=lambda m: (by_id[m]["position"]["y"],
                                                      by_id[m]["position"]["x"]))
        if not leads:
            continue
        lead = leads.pop()
        counts = enumeration.counts(by_id[lead]["clue"].get("enumeration"))
        fits = [tail for tail in itertools.permutations(rest)
                if _cuts_into(counts, [by_id[m]["length"] for m in (lead, *tail)])]
        freed = []
        if not fits and counts:
            fits, freed = _subset_that_fits(lead, rest, counts, by_id)
            rest = [m for m in rest if m not in freed]
        if len(fits) == 1:
            order = [lead, *fits[0]]
        else:
            named = [m for m in by_id[lead].get("group") or []
                     if m != lead and m in rest]
            order = [lead, *named, *(m for m in rest if m not in named)]
        print(f"WARNING: {lead}'s group was stated inconsistently; reading it as "
              + " + ".join(order)
              + (f", leaving {' + '.join(freed)} out of it" if freed else ""),
              file=sys.stderr)
        for m in freed:
            del by_id[m]["group"]
        for m in order:
            by_id[m]["group"] = order


def _own_count(entry):
    """What an entry's own clue says its answer counts, or None if it says nothing."""
    counts = enumeration.counts(entry["clue"].get("enumeration"))
    return sum(counts) if counts else None


def prints_own_count(entry):
    """Is the count beside this clue its own light's cells, not the answer's?

    Two shapes, both from the Guardian's pre-2015 markup. A counted pointer —
    "See 2 (6)" — which is_continuation settles. And a leg the pointer was lost
    from altogether, left wordless over a single number that is exactly its own
    light: cryptic-21762's 26-across is " (8)" over the AURELIUS that finishes
    25-across MARCUS "(6,8)".

    An enumeration that cuts the light into WORDS is an answer's count and not a
    light's, wordless or not — cryptic-29345's "(1,6,3,1,4)" over I HAVEN'T GOT
    A CLUE is a finished answer whose joke is that nothing is printed to solve.

    Read by _spare_light, to know which wordless lights a linked answer may be
    put back together from, and by tools/puzzle_integrity.py check_length, so
    that a leg counting its own cells is not read as the group's enumeration and
    reported against it. One rule, because the two must agree about it.
    """
    clue = entry["clue"].get("text", "")
    if is_continuation(clue):
        return True
    said = entry["clue"].get("enumeration")
    if not said or clue.strip():
        return False
    return _own_count(entry) == entry.get("length") and "," not in said


def prune_one_sided_members(entries):
    """Drop every group that names a light not in it. Returns (id, group) per
    entry it frees.

    A group is the lights one answer is spread over, and the paper writes it on
    every one of them. So a light that is not in the puzzle at all, or that
    stores a group of its own instead, is not in this one — the membership is
    stated by one side only, and there is nothing on the other side to hold it
    up. The Guardian's pre-2015 markup produced both:

      A light that does not exist — cryptic-24640's 13-across and 17-across are
      grouped with "18-down", and the puzzle has an 18-ACROSS holding the NEW of
      FROM THE NEW WORLD. Which light was meant is not in the data, and reading
      the direction as a typo would be writing a membership the paper never
      stated.

      A light that is in another answer — cryptic-25126's 6-down "(4,5)" claims
      20-across for ASIA MINOR while 20-across stores MAJOR AND MINOR, and
      cryptic-27173's 25-across LINCOLN "(7)" claims 23-down OXFORD, which is a
      cathedral in the theme and not half of an answer.

    The whole group goes, never the naming alone: the lights that are left are
    an answer with a hole in it, and shortening the group to them would say the
    letters are all here when the paper said they are not. Cryptic-24640 is the
    case that settles it — drop "18-down" from 13-across's group and FROM THE +
    WORLD is stored as a finished answer with the NEW missing out of the middle.
    An unlinked light is a true statement about a puzzle; a short answer is not.

    What may be rebuilt from the paper's arithmetic is rebuilt by
    reconstruct_groups, which runs after this and is the one rule that decides
    which lights an enumeration covers. This one only takes away what nothing
    supports.

    A light whose own clue names SEVERAL leading clues is exempt and holds any
    group it is named in: it ends more than one answer, so it cannot store every
    group it is in and its silence is not evidence against anybody's claim. See
    leaders_named, which tools/validate_annotations.py check_groups asks
    the same way — the fetcher and that check must exempt the same clues, or one
    of them is writing what the other rejects.

    Run AFTER reconcile_groups, which is the chance for a disagreement to be
    read rather than pruned: a group that survives reconcile contested is one it
    declined to settle, and every rule after this one — dissolve_false_groups,
    reconstruct_groups — reads a group its members agree about.
    """
    by_id = {entry_id(e): e for e in entries}
    stated = {entry_id(e): list(e["group"]) for e in entries if e.get("group")}
    pruned = []
    for eid, group in sorted(stated.items()):
        if len(group) < 2 or eid not in group:
            continue
        one_sided = [m for m in group
                     if m != eid and (m not in by_id
                                      or (stated.get(m) != group
                                          and leaders_named(by_id[m]["clue"].get("text", "")) < 2))]
        if not one_sided:
            continue
        del by_id[eid]["group"]
        pruned.append((eid, group))
        print(f"WARNING: {eid}: {' + '.join(one_sided)} is in no group with it, "
              f"so {' + '.join(group)} is an answer with a light missing "
              "— group dropped", file=sys.stderr)
    return pruned


def dissolve_false_groups(entries, series):
    """Take out of a linked group every light that is a whole answer already.
    Returns the lists of lights removed, one per group it touched.

    A linked answer is enumerated ONCE, on the leading light, for the whole
    phrase: cryptic-29069's 3-down says "(6,8,9)" and its two continuations say
    "See 3". So a light whose own clue counts exactly its own cells has already
    told the solver that light is finished, and it is not carrying part of
    anybody else's answer — whatever the paper's `group` says. Cryptic 27,884's
    20-across is "See 5 across out to find another date (10)", where "See 5" is
    the wordplay; the Guardian grouped it with 5-across LURCHED "(7)" and left
    RESCHEDULE stored as half of a seventeen-letter answer that nobody wrote.

    Weighed per light rather than over the whole group, because the two shapes
    it takes need different answers and the older markup is full of both:

      Every member counts itself — 27,884 above, and cryptic-23987's DIS, TEN,
      CON and TED, four three-letter answers the paper linked because three of
      them read "See 13". Nothing here is linked to anything; the group goes.

      One member counts itself and the rest are bare "See 22" continuations —
      cryptic-23468's 8-down HEAD "(4)" with 26-across LIGHT "See 8". HEAD is
      complete at four letters, so LIGHT is its own answer too and the group
      goes with it, there being nothing left for it to link.

      One member counts itself and two or more real legs remain — cryptic-25430,
      where the Guardian hung 19-down ALL RIGHT "(3,5)" off the group carrying
      NATURE I LOVED AND NEXT TO NATURE ART. Only the intruder leaves; the
      answer that was really there keeps its remaining lights.

    A bare continuation is never the intruder, however it is counted: "See 2 (6)"
    is the Guardian's older way of printing the leg's own cell count beside the
    pointer, and it says nothing about whether the link is real. See
    is_continuation.

    Gated off for PER_LIGHT_ENUMERATION series, where a full count on every leg
    is the house style rather than evidence of anything: dissolving Cyclops
    401's 2-down/22-down would break 1,538 clues that are exactly as published.

    Run AFTER reconcile_groups, and only over groups whose members already agree
    about their membership — a group still contested there is one reconcile
    declined to read, and reading it here would be a second opinion.
    """
    if series in PER_LIGHT_ENUMERATION:
        return []
    by_id = {entry_id(e): e for e in entries}
    dissolved, seen = [], set()
    for e in entries:
        members = e.get("group") or []
        if len(members) < 2 or frozenset(members) in seen:
            continue
        seen.add(frozenset(members))
        if not set(members) <= set(by_id):
            continue
        if any(set(by_id[m].get("group") or []) != set(members) for m in members):
            continue
        # The paper's own arithmetic first: if any light's count covers the whole
        # group, the group IS one answer and nothing below applies. Cryptic
        # 29,069's 3-down says "(6,8,9)" over LONDON, SYMPHONY and ORCHESTRA,
        # and its legs may carry full clues and counts of their own — which is
        # the shape a false link has too, so the total is what tells them apart.
        total = sum(by_id[m].get("length") or 0 for m in members)
        if any(_own_count(by_id[m]) == total for m in members):
            continue
        carriers = [m for m in members if not is_continuation(by_id[m]["clue"].get("text", ""))]
        complete = [m for m in carriers
                    if _own_count(by_id[m]) == by_id[m].get("length")]
        if not complete and carriers:
            continue
        keep = [m for m in members if m not in complete]
        counters, every = list(complete), not keep
        if len(keep) < 2 or all(is_continuation(by_id[m]["clue"].get("text", ""))
                                for m in keep):
            # What is left is not an answer: one light cannot be a linked one,
            # and a set of bare "See 13" legs with nothing that carries a clue
            # is four answers the paper cross-referenced (cryptic-23987's DIS,
            # TEN, CON and TED), not one spread over four lights. Either way the
            # group goes; the pointer survives in the clue text, where the paper
            # put it.
            complete, keep = list(members), []
        for m in complete:
            del by_id[m]["group"]
        for m in keep:
            by_id[m]["group"] = keep
        dissolved.append(list(complete))
        if keep:
            print(f"WARNING: {' + '.join(complete)}: counts its own light in "
                  f"full, so it is not part of {' + '.join(keep)}'s answer — "
                  "taken out of the group", file=sys.stderr)
            continue
        print(f"WARNING: {' + '.join(members)}: "
              + ("every light carries a full enumeration of its own"
                 if every else
                 f"{' + '.join(counters)} counts its own light in full and "
                 "what is left carries no clue of its own")
              + ", so this is a cross-reference in the "
              "wordplay and not a linked answer — group dissolved",
              file=sys.stderr)
    return dissolved


# The number a pointer names, and the direction if it bothers to say: "See 16",
# "See 16 Down", "see 19 across", "See 23 13 across, or 11". Only ever applied to
# a clue is_continuation has already agreed is nothing but a pointer, so every
# number in it is a light it points at.
POINTER = re.compile(r"(\d+)\s*(across|down|ac|dn)?\b", re.I)
SHORT_DIRECTIONS = {"ac": "across", "dn": "down"}

# The most lights one answer may be reassembled over. The search is every subset
# of the spare lights against every order of the result, so it has to stop
# somewhere; the longest linked answer in the corpus runs to nine lights, and
# nothing that needs more than this is being reconstructed from an enumeration
# anyway.
RECONSTRUCT_LIMIT = 9


def _points_at(entry, lead, entries):
    """Does this pointer name `lead`?

    A pointer that names no light at all — cryptic-23816's 10-across "See above",
    printed under the clue it continues — names whatever it turns out to fit, and
    the enumeration is left to say which. A pointer that names lights names only
    those, and a direction it states is held to: "See 16 Down" is not about
    16-across.

    A number no OTHER light in the grid carries names nothing either, and is
    dropped before that test: everyman-3306's 17-across is "See 17" over fourteen
    cells, and 17-across is the only light numbered 17, so the pointer has lost
    whatever it was printed to name. A number without a direction is the paper's
    ordinary way of naming the other light of that number — "See 1" on 1-down is
    1-across, thirteen times in this corpus — which is why the light's own number
    is dropped only when no other light answers to it. What is left when every
    number goes is "See above": the enumeration says which light it is, or
    nothing does.
    """
    named = [(int(n), SHORT_DIRECTIONS.get(d.lower(), d.lower()) or None)
             for n, d in POINTER.findall(entry["clue"].get("text", ""))]
    named = [(n, d) for n, d in named
             if any(entry_id(o) != entry_id(entry) and o["number"] == n
                    and d in (None, o["direction"]) for o in entries)]
    return not named or any(n == lead["number"] and d in (None, lead["direction"])
                            for n, d in named)


def _spare_light(entry, lead, entries):
    """Is this light free to be part of `lead`'s answer, on the paper's own say-so?

    Two shapes qualify, and both are the paper saying this light is not an answer
    by itself. A pointer naming the lead — "See 16", "See 1 across and 9" — is the
    Guardian's continuation leg, which is_continuation settles. And a light the
    paper printed NO clue for is a leg whose pointer the old markup lost outright:
    cryptic-23609's 8-down RUST arrives with an empty clue beside 7-down's "Doubt
    if small droplets corrode (8)", which counts eight cells over a four-cell
    light.

    Nothing else is spare. A light carrying words of its own is an answer of its
    own, whatever it crosses, and a blank one that still states a count is
    complete as it stands — cryptic-29345's 5-down is wordless over "(1,6,3,1,4)"
    because I HAVEN'T GOT A CLUE is the joke, and it is finished. A counted
    continuation is exempt from that, as everywhere else: "See 2 (6)" is the leg's
    own cell count printed beside the pointer, not a claim to be a whole answer.

    A light the paper has already put in somebody else's group is not spare
    either, unless its own clue names both leaders (leaders_named) and `lead`
    is one of them: then it ends both answers. cryptic-23753's 51-across LIKE
    reads "See 6 and 48 down" while the page groups it with 6-across alone, and
    48-down WAR's "(7)" is WARLIKE. Taking a light whose clue names one leader
    would be quietly deciding which answer loses it — cryptic-24951's
    24-across THE reads "See 16" yet sits in 18-down's LET THE DOG SEE THE
    RABBIT.
    """
    group = entry.get("group") or []
    clue = entry["clue"].get("text", "")
    if (len(group) > 1 and entry_id(lead) not in group
            and leaders_named(clue) < 2):
        return False
    if is_continuation(clue):
        return _points_at(entry, lead, entries)
    if clue.strip():
        return False
    # Wordless, so the only question is what the count beside it counts. One
    # number equal to this light's own cells is the leg's cell count, printed
    # the way "See 2 (6)" prints it with the pointer gone: cryptic-21762's
    # 26-across is " (8)" over the AURELIUS that finishes 25-across MARCUS
    # "(6,8)". An enumeration that cuts the light into WORDS is an answer,
    # finished as it stands — cryptic-29345's "(1,6,3,1,4)" over I HAVEN'T GOT
    # A CLUE — and so is a count that is not this light's at all.
    return _own_count(entry) is None or prints_own_count(entry)


def _word_splits(counts, lengths):
    """How many of these lights start in the middle of an enumerated word.

    Zero is what _cuts_into calls a fit. Above zero the answer still holds every
    letter the enumeration counts, but at least one word straddles two lights —
    legal, and printed that way, so it is the tiebreak reconstruct_groups uses
    to order such a group rather than a reason to refuse it.
    """
    edges = set(itertools.accumulate(counts))
    return sum(1 for cut in itertools.accumulate(lengths[:-1]) if cut not in edges)


def _continues_it(lead, candidates, by_id):
    """Which of these sets of spare lights the clue list says is `lead`'s
    continuation, or None if it does not say.

    Asked only when the arithmetic leaves more than one reading — several sets of
    spare lights each holding exactly the letters the enumeration counts — and it
    is the clue list's own order that tells them apart: a leg the paper left
    unclued is one whose "See 7" went missing, and the clue it continues was
    printed EARLIER in the numbering. Every blank leg in the corpus is arranged
    that way, and ten of the twelve continue the clue immediately before them in
    their own direction.

    So a set is a candidate only if every light in it is numbered after the lead,
    and the one taken is the set that stays nearest to it — cryptic-23609 prints
    "Doubt if small droplets corrode (8)" at 7-down over four cells with two
    unclued four-cell lights in the grid, 8-down and 23-down, and MIST is finished
    by the RUST beside it, not by the DOWN eleven rows below that finishes
    22-down's "Pull out tail feathers (4,4)".

    Nearest means the set that reaches least far down the clue list, ties broken
    by the total distance, and a tie that survives both is not settled: two
    readings equally far from the lead are two answers this data cannot tell
    apart, and the enumeration is left to keep failing where
    tools/puzzle_integrity.py reports it.
    """
    reach = {}
    for extra in candidates:
        gaps = [by_id[m]["number"] - lead["number"] for m in extra]
        if min(gaps) > 0:
            reach[extra] = (max(gaps), sum(gaps))
    if not reach:
        return None
    nearest = min(reach.values())
    winners = [extra for extra, r in reach.items() if r == nearest]
    if len(winners) != 1:
        return None
    print(f"WARNING: {entry_id(lead)}: {len(candidates)} sets of spare lights hold the "
          f"letters it counts; taking {' + '.join(sorted(winners[0]))}, the one "
          "that follows it in the clue list", file=sys.stderr)
    return winners[0]


def reconstruct_groups(entries, series):
    """Put back the lights a linked answer's enumeration counts and its group lost.
    Returns the rebuilt groups, one list of lights per group.

    The mirror of dissolve_false_groups, and the other half of the same damage:
    the Guardian's pre-2015 markup read cross-references in the wordplay as links,
    and failed to record links that were really there. What is left after the
    false ones go is an enumeration counting more letters than the lights the
    paper grouped — cryptic-23816's 9-across TREAD "(5,3,6)", fourteen letters over
    five cells, with THE BOARDS sitting in 10-across under the clue "See above" and
    in no group at all.

    The lights that may be put back are the spare ones — see _spare_light — and
    the enumeration is what chooses among them: a Guardian leading clue counts the
    whole answer word by word, so the lights of that answer are the ones its counts
    cut into (_cuts_into), one light per run of words. A membership is taken when
    it is the ONLY one that cuts, or — for the answers whose words straddle two
    lights, where nothing cuts at all — the only one that adds up. Several
    readings that all add up are separated by _continues_it, on the clue list's
    own order; a tie it declines to settle is two answers this data cannot tell
    apart, and a guess between them would be written into the file as fact, so the
    enumeration keeps failing to match instead, where tools/puzzle_integrity.py
    reports it.

    Order comes from the enumeration too when it is settled, and otherwise from
    reconcile_groups' rule — the stated order kept and the newcomers appended in
    grid reading order, which order_groups replaces on write wherever the words
    settle it.

    Gated off for PER_LIGHT_ENUMERATION series, where a leg's count is its own
    light's and says nothing about the rest of the answer, so there is no
    arithmetic here to reconstruct from.

    Run AFTER dissolve_false_groups, which is what decides which links are real:
    a group broken there is not one to be rebuilt here, and cannot be — a light
    it frees counts its own cells in full, which is exactly what _spare_light
    refuses.
    """
    if series in PER_LIGHT_ENUMERATION:
        return []
    by_id = {entry_id(e): e for e in entries}
    claimed, rebuilt = {}, []
    # Two passes, because a spare light finishes one answer and not two. A lead
    # whose candidate sets the first pass cannot tell apart is asked again with
    # the lights another lead's enumeration already took removed, which is often
    # the whole of the ambiguity: cryptic-21673 prints two unclued six-cell
    # lights, and once 8-across's SPEAKERS has taken the CORNER that follows it,
    # VESTED is the only reading left for 26-across INTEREST's "(6,8)" — a count
    # whose spare light is numbered BEFORE the clue, where _continues_it can
    # never settle anything and elimination is the only thing that can.
    for _pass in (1, 2):
        spent = frozenset(m for _order, extra in claimed.values() for m in extra)
        for lead in entries:
            if entry_id(lead) in claimed:
                continue
            if is_continuation(lead["clue"].get("text", "")):
                continue                    # a pointer counts its own light, not an answer
            counts = enumeration.counts(lead["clue"].get("enumeration"))
            if not counts:
                continue
            members = list(lead.get("group") or [entry_id(lead)])
            if entry_id(lead) not in members or not set(members) <= set(by_id):
                continue
            held = sum(by_id[m].get("length") or 0 for m in members)
            if sum(counts) == held:
                continue                    # the lights the paper grouped already hold it
            spare = [entry_id(e) for e in entries
                     if entry_id(e) not in members and entry_id(e) not in spent
                     and _spare_light(e, lead, entries)]
            if not spare or len(members) + len(spare) > RECONSTRUCT_LIMIT:
                continue
            tail = [m for m in members if m != entry_id(lead)]
            fits, adds_up = {}, {}
            for size in range(1, len(spare) + 1):
                for extra in itertools.combinations(spare, size):
                    if held + sum(by_id[m]["length"] for m in extra) != sum(counts):
                        continue
                    arrangements = list(itertools.permutations(tail + list(extra)))
                    adds_up[frozenset(extra)] = arrangements
                    orders = [rest for rest in arrangements
                              if _cuts_into(counts, [by_id[m]["length"]
                                                     for m in (entry_id(lead), *rest)])]
                    if orders:
                        fits[frozenset(extra)] = orders
            if fits:
                extra = (next(iter(fits)) if len(fits) == 1
                         else _continues_it(lead, fits, by_id))
                if extra is None:
                    continue
                orders = fits[extra]
            elif adds_up:
                # The letters are all accounted for, but no arrangement puts a light
                # boundary on every word boundary — because a WORD is split across
                # two lights. Quiptic 306's "(13)" is WOOL over 16-across and
                # GATHERING over 17-across, one word in two halves, and
                # cryptic-23182's "(5,3,4,5)" cuts START ALL into STAR and TALL.
                # _cuts_into is a word-boundary test, so it can only refuse these;
                # the arithmetic is what settles membership. Order is then the
                # arrangement that splits the fewest words, and a tie falls through
                # to the stated order as everywhere else, for order_groups to settle
                # on write.
                extra = (next(iter(adds_up)) if len(adds_up) == 1
                         else _continues_it(lead, adds_up, by_id))
                if extra is None:
                    continue
                arrangements = adds_up[extra]
                splits = {rest: _word_splits(counts, [by_id[m]["length"]
                                                      for m in (entry_id(lead), *rest)])
                          for rest in arrangements}
                fewest = min(splits.values())
                orders = [rest for rest in arrangements if splits[rest] == fewest]
            else:
                continue
            if len(orders) == 1:
                order = [entry_id(lead), *orders[0]]
            else:
                order = [entry_id(lead), *tail,
                         *sorted(extra, key=lambda m: (by_id[m]["position"]["y"],
                                                       by_id[m]["position"]["x"]))]
            claimed[entry_id(lead)] = (order, extra)

    # One light, one answer. Two leading clues whose enumerations both reach the
    # same spare light are the shared-light case again, arrived at from the other
    # side, and `group` still cannot hold it — so neither claim is written.
    taken = Counter(m for _order, extra in claimed.values() for m in extra)
    for lead_id, (order, extra) in sorted(claimed.items()):
        if any(taken[m] > 1 for m in extra):
            print(f"WARNING: {lead_id}: {', '.join(sorted(m for m in extra if taken[m] > 1))} "
                  "would finish more than one answer — left as published",
                  file=sys.stderr)
            continue
        for m in order:
            by_id[m]["group"] = list(order)
        rebuilt.append(list(order))
        print(f"WARNING: {lead_id}: its enumeration counts "
              f"{' + '.join(sorted(extra))}, which the paper left out of the group "
              f"— reading the answer as {' + '.join(order)}", file=sys.stderr)
    return rebuilt


def _day(ms):
    """The UTC calendar day of an epoch-milliseconds stamp, the form the
    Guardian's page JSON gives `date` and `webPublicationDate` in."""
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date()


# How far two statements of one puzzle's date may disagree before the page is
# mis-filed rather than merely sloppy — see the date check at the end of
# convert(). Named because tools/repair_fetched.py measures already-written
# files against the same month, and a second number there could drift from
# this one into disagreeing about which stored puzzles are mis-filed.
MISFILED = timedelta(days=30)


# What a solution is allowed to hold: the capital letters a solver writes into
# the cells, and nothing else. Word breaks live in the clue's separators and
# accents are removed by bare_letters, so anything left that is not A-Z did not
# come from the grid. tools/puzzle_integrity.py imports this rather than
# spelling the rule again, so the fetcher that writes a solution and the check
# that weighs it can never disagree about what a solution looks like.
NOT_A_LETTER = re.compile(r"[^A-Z]")


def is_bare_letters(solution):
    """Is this string an answer as the grid holds it — A-Z only?"""
    return not NOT_A_LETTER.search(solution or "")


NOT_A_DIGIT = re.compile(r"[^0-9]")


NOT_LETTER_OR_DIGIT = re.compile(r"[^A-Z0-9]")


def digits_waived(puzzle):
    """Does this themed puzzle's setter preamble waive the letters-only rule?

    A puzzle with `digits: true` has squares that hold a digit beside the
    letters ("1", a numeral), and the preamble it keeps verbatim is what
    explains them. The waiver needs both: a flag with no preamble waives
    nothing (puzzle_integrity.check_digits flags it), and a preamble alone
    never does, because a stray digit in a fetched solution is far more often
    an OCR slip (l/1, O/0) than a theme. One rule, read here by the fetcher,
    the integrity check, apply_solution and the annotation grid."""
    p = puzzle or {}
    return p.get("digits") is True and bool((p.get("preamble") or "").strip())


#: A preamble that says squares hold figures ("the missing letters must be entered figuratively", Genius 204;
#: "figures must be substituted for any of the following Roman numerals", Listener 1313).
DIGITS_STATED = re.compile(
    r"(?i)\b(?:entered|entering|enter|written|put|filled|inserted)\s+(?:figuratively|as\s+(?:figures|digits|numerals))\b"
    r"|\b(?:squares?|cells?|entries|answers|solutions)\s+(?:contain|hold|have|take)\s+(?:digits?|numerals?|figures?)\b"
    r"|\bfigures\s+must\s+be\s+substituted\s+for\b")


def digits_stated(puzzle):
    """Whether the puzzle's printed preamble says squares hold digits (DIGITS_STATED) and the puzzle does not
    yet file `digits: true`: a fill that holds digits may then set the flag (apply_solution), where without the
    preamble's word a digit in a fill stays refused as a slip."""
    p = puzzle or {}
    return not digits_waived(p) and p.get("numeric") is not True and bool(DIGITS_STATED.search(p.get("preamble") or ""))


#: The printed keyboard symbols a themed puzzle's square may hold (`symbols: true`), each with the words it
#: stands for in an answer (RE#ED is REHASHED): what puzzle_integrity's `symbol` alteration step reads. A
#: fixed set, never any character. No "!": the app's save marks a revealed letter with it. text.js
#: SYMBOL_CLASS is the same characters (tests/test_symbols_waiver.py).
SYMBOL_NAMES = {
    "#": ("HASH", "SHARP", "NUMBER", "POUND"), "/": ("SLASH", "STROKE", "SOLIDUS", "OBLIQUE"),
    "£": ("POUND",), "€": ("EURO",), "$": ("DOLLAR",), ":": ("COLON",), ";": ("SEMICOLON",),
    "@": ("AT",), ",": ("COMMA",), ".": ("DOT", "STOP", "POINT", "PERIOD"), "?": ("QUERY",),
    "~": ("TILDE",), "^": ("CARET",), "&": ("AND", "AMPERSAND"), "-": ("MINUS", "DASH", "HYPHEN"),
    "+": ("PLUS",), "%": ("PERCENT",), "*": ("STAR", "ASTERISK"), "=": ("EQUALS",),
}

#: A preamble that says squares hold symbols: Genius 185 "each square contains only one character",
#: Listener 3697 "the symbolic replacement needed to resolve the grid".
SYMBOLS_STATED = re.compile(
    r"(?i)\b(?:squares?|cells?)\s+(?:contains?|holds?)\s+(?:only\s+)?(?:one|a(?:\s+single)?)\s+(?:character|symbol)\b"
    r"|\bsymbolic\s+replacement\b[^.]*\bgrid\b"
    r"|\b(?:entered|written)\s+as\s+(?:a\s+)?symbols?\b")


#: A preamble that says the printed counts are not all the lights': TLS 1626 "Apparent mistakes in
#: the puzzle are hints", "some enumerations are wrong". Not a misprint in the clues' words.
COUNTS_STATED = re.compile(
    r"(?i)\b(?:apparent|deliberate|intentional)\s+(?:mistakes|errors)\b"
    r"|\b(?:enumerations?|letter[- ]counts?|counts|numbers in brackets|bracketed numbers)\b[^.]{0,60}?"
    r"\b(?:wrong|incorrect|false|misleading|inaccurate|mistaken)\b"
    r"|\b(?:wrong|incorrect|false|misleading|inaccurate|mistaken)\s+(?:enumerations?|letter[- ]counts?|counts)\b")


def counts_waived(puzzle):
    """Whether the printed preamble says a clue's count may differ from its light (COUNTS_STATED):
    the count is then kept as printed and no length check holds it to the grid."""
    return bool(COUNTS_STATED.search((puzzle or {}).get("preamble") or ""))


def symbols_waived(puzzle):
    """digits_waived for printed symbols: `symbols: true` beside the preamble that explains them."""
    p = puzzle or {}
    return p.get("symbols") is True and bool((p.get("preamble") or "").strip())


def symbols_stated(puzzle):
    """digits_stated for symbols: the preamble's own words say squares hold them, and the puzzle does not
    yet file `symbols: true`."""
    p = puzzle or {}
    return (not symbols_waived(p) and p.get("numeric") is not True
            and bool(SYMBOLS_STATED.search(p.get("preamble") or "")))


def grid_alphabet(puzzle=None):
    """The characters a solution may hold in `puzzle`, as a regex of the
    forbidden ones: 0-9 only (numerical), A-Z and 0-9 (digits waived by a
    preamble), else A-Z."""
    if (puzzle or {}).get("numeric") is True:
        return NOT_A_DIGIT
    if symbols_waived(puzzle):
        return re.compile("[^A-Z" + ("0-9" if digits_waived(puzzle) else "")
                          + re.escape("".join(SYMBOL_NAMES)) + "]")
    return NOT_LETTER_OR_DIGIT if digits_waived(puzzle) else NOT_A_LETTER


def is_grid_answer(solution, puzzle=None):
    """Is this string an answer as `puzzle`'s grid holds it: A-Z, or 0-9 and
    nothing else in a numerical puzzle (`numeric: true`, Listener No 111,
    whose every light is a number and which app.js types digits into), or
    A-Z and 0-9 where the setter's preamble explains digits (`digits: true`,
    digits_waived)."""
    return not grid_alphabet(puzzle).search(solution or "")


def bare_letters(solution):
    """A solution as the grid holds it: one capital letter per cell, unaccented.

    A crossword cell holds a letter, so neither the accent nor the case the paper
    sets in its own answer text is a character the solver writes. Everyman 3,847's
    2-down is published "ROSÉ" for four cells whose wordplay (gRoOmSmEn, regularly)
    spells ROSE; cryptic 28,323 is published with "eVEREST", "fORTNIGHT", "iLIAD"
    and "office", which is a shift key missed four times and not a theme — its
    28-across is EVE + REST, so the small "e" does not even fall where the wordplay
    divides. Normalised here rather than downstream because every reader of
    `solution` — the crossing check, the length check, the app's own grid —
    already assumes bare capitals, and one stray character breaks all of them.
    Only accent and case are touched; anything else non-alphabetic survives to be
    reported by tools/puzzle_integrity.py rather than silently rewritten.
    """
    if not solution:
        return solution
    return "".join(c for c in unicodedata.normalize("NFD", solution)
                   if unicodedata.category(c) != "Mn").upper()


def load_source_table(name):
    """{(puzzle id, entry id): (served, corrected, why)} from tools/data/<name>.json
    (or its shard folder, tools/sharded_table.py), a flat object keyed "puzzle
    id/entry id", one row per line, sorted: writers add different lines, and
    tools/json_merge.py (named in .gitattributes) merges them. Every writer
    replaces a file whole (json_merge.write_atomic), so a read never meets half a file."""
    if sharded_table.sharded(name):
        # A shard is read when a key of it is asked for (tools/lean_tables.py): most processes ask one puzzle's.
        return lean_tables.ShardRows(name)
    held = sharded_table.load(name)
    return {tuple(key.split("/", 1)): tuple(row) for key, row in held.items()}


# The answers the SOURCE got wrong, and what its own clues say they are.
#
# A key with one letter out is invisible to every check this repo has: both
# lights crossing the bad cell agree with each other, so tools/puzzle_integrity's
# CROSS check is silent; both still hold the letters their enumerations count, so
# LENGTH is silent too. The grid is perfectly self-consistent — it is the PAPER
# that is wrong, not the data made of it — and nothing downstream can tell.
#
# So the correction has to be stated somewhere, and the file on disk is not
# somewhere: carry_recovered_clues carries clue text across a re-fetch and
# nothing carries a solution, so one deliberate re-fetch of cryptic-23053
# silently restores the Guardian's letter. This is the statement, and
# correct_source_answers applies it every time an answer is read off a page,
# and corroborate.known_wrong on every write, whichever fetcher made it.
#
# Keyed by puzzle AND entry, holding BOTH values, because an entry is only good
# while the paper is still serving the wrong one. `served` is what the page
# sends, `corrected` is what goes in the file; a page since fixed no longer
# matches `served` and is warned about rather than rewritten — a stale key here
# must be deleted, exactly as a stale key in tools/puzzle_integrity.py's
# PUBLISHED_WRONG must. Liveness is checked at fetch time, the one moment the
# source is actually in front of us, because nothing in this repo's tests
# touches the network; tests/test_source_answer_wrong.py holds the half that can
# be proved offline.
#
# This is for answers the source got WRONG, never for a guess or a preference.
# The note has to be evidence that settles it — an enumeration that splits into
# no words, a light that is not a word, the wordplay, the crossing — and an
# answer merely solved here belongs in `solutions` (tools/apply_solution.py),
# which marks a whole puzzle's fill unofficial. This table is the opposite case:
# an official key, published, with a known error in two of its letters.
#
# The rows live in tools/data/source_answer_wrong/<shard>.json, keyed "puzzle id/entry id".
SOURCE_ANSWER_WRONG = load_source_table("source_answer_wrong")


def correct_source_answers(pid, entries):
    """Put SOURCE_ANSWER_WRONG's letters into answers just read off the page.

    Warns instead of rewriting when the table no longer describes the source:
    the entry is gone, or the page serves something other than the value the
    table names — including the corrected value itself, which is the paper
    having fixed its own key. Overriding an answer nobody disputes is how a
    correction outlives the error it was written for, so a stale entry is named
    and the published answer is left exactly as it arrived.

    An entry carrying no answer at all is not staleness: a prize puzzle is
    published without its key, and there is nothing yet to compare.
    """
    by_id = {entry_id(e): e for e in entries}
    for (table_pid, eid), (served, corrected, _why) in SOURCE_ANSWER_WRONG.items():
        if table_pid != pid:
            continue
        entry = by_id.get(eid)
        if entry is None:
            print(f"WARNING: SOURCE_ANSWER_WRONG {pid} {eid}: this puzzle has no "
                  "such entry — stale key, delete it", file=sys.stderr)
            continue
        if not entry.get("solution"):
            continue
        if entry["solution"] == served:
            refused = groups.unaltered_answer(entry, corrected)
            if refused:
                print(f"WARNING: SOURCE_ANSWER_WRONG {pid} {eid}: {refused} — leaving it as "
                      "published, delete the key", file=sys.stderr)
                continue
            entry["solution"] = corrected
            continue
        print(f"WARNING: SOURCE_ANSWER_WRONG {pid} {eid} is STALE: the page "
              f"serves {entry['solution']}, not the {served} this table replaces "
              f"with {corrected} — leaving it as published, delete the key",
              file=sys.stderr)


# The clues the SOURCE serves wrong: a light whose clue text is not the one
# printed, most often a copy of another light's clue. Keyed by puzzle and entry
# like SOURCE_ANSWER_WRONG, holding how the served text opens, the clue as
# printed (words only, no enumeration), and the evidence. Every converter reads
# its clue text through source_clue(), so a re-fetch prints the correction
# again, and tools/validate_annotations.py lets an annotation written for the
# corrected clue land in the same run as the correction. A page that no longer
# serves `served` is taken as it is: the table names an error, not a preference.
# The rows live in tools/data/source_clue_wrong/, keyed "puzzle id/entry id".
SOURCE_CLUE_WRONG = load_source_table("source_clue_wrong")


def source_clue(pid, eid, text):
    """The clue as printed for light `eid` of puzzle `pid`, given the text the
    source served: SOURCE_CLUE_WRONG's correction when the served text opens
    as the table says, or when the table's served text is empty and the
    source served none (a clue OCR lost, read off the scan), else `text`
    itself."""
    served, printed, _why = SOURCE_CLUE_WRONG.get((pid, eid), (None, None, None))
    if served is None:
        return text
    if not served.strip():
        return printed if not (text or "").strip() else text
    if not quotes.straight(text or "").startswith(quotes.straight(served)):
        return text
    # a row that only respells a dash corrects nothing: the house spelling is one
    # (dashes.normal), and writing the row's would unquote a hint that quotes it
    # (times-7287 5-across)
    if dashes.normal(printed) == dashes.normal(text or ""):
        return text
    return printed


def corrected_clue(pid, eid):
    """The clue SOURCE_CLUE_WRONG prints for this light, or None."""
    return SOURCE_CLUE_WRONG.get((pid, eid), (None, None, None))[1]


#: How a SOURCE_CLUE_WRONG row's evidence opens when the source lost clue words
#: that no other print of the puzzle supplies (quiptic-230's 9-across): the
#: words are rebuilt from the answer's wordplay, not read off a page, so the
#: clue carries `reconstructed` and the app says so beside it.
RECONSTRUCTED = "Reconstructed: "


def reconstructed_clue(pid, eid):
    """Whether light `eid`'s SOURCE_CLUE_WRONG words are a reconstruction."""
    return SOURCE_CLUE_WRONG.get((pid, eid), (None, None, ""))[2].startswith(RECONSTRUCTED)


#: A clue that only sends the solver to the preamble, its count with it: a
#: thematic puzzle prints it on each unclued light (Listener No 3144's 1, 5
#: and 10 Down, "See preamble (12, three words)", the count's words dropped as
#: every OCR count's are), so the same words on two lights lose no clue.
PREAMBLE_POINTER = re.compile(r"see\s+(?:the\s+)?(?:preamble|introduction|instructions|rubric)\b[\s.,;:]*"
                              r"(?:\(\d+(?:[,-]\d+)*\))?[\s.]*", re.IGNORECASE)


#: Words a clue repeated across ACROSS and DOWN has before it is called a
#: misread (puzzle_integrity.CROSS_DUP_WORDS says the same of the write).
PRINTED_PAIR_WORDS = 6


def printed_pair(entries, ids):
    """Whether `ids` are two lights the Times printed one short clue on: one
    ACROSS and one DOWN, of other numbers and other lengths (a themed puzzle's
    "Child's play (two words)" at 1-across, 13 letters, and 9-down; "Woman in
    White" at 12-across and 16-down, times-3720 and 9924). One number's across
    and down of one length (times-4720's "Moreapparent than real", times-1744)
    stay a clue read onto its neighbour. mend_held took every such pair for a
    shared clue and blanked it, each reread filling it again."""
    if len(ids) != 2:
        return False
    by = {entry_id(e): e for e in entries}
    two = [by.get(i) for i in ids]
    if None in two or {e.get("direction") for e in two} != {"across", "down"} \
            or len({e.get("number") for e in two}) < 2 or len({e.get("length") for e in two}) < 2:
        return False
    text = ((two[0].get("clue") or {}).get("text") or "").strip()
    return len(text.split()) < PRINTED_PAIR_WORDS and not re.match(r"see\b", text, re.I)


def duplicated_clues(entries, one_list=False, times=False):
    """[[entry id, ...]] of lights served the same clue words, "See N" stubs,
    "See preamble" pointers (PREAMBLE_POINTER)
    and clues with no letters aside. A source serving one clue on two lights has lost
    one of them; SOURCE_CLUE_WRONG is where the printed one goes.
    With `one_list`, only lights in the same direction count: a reading lays
    each printed line in its own list, so the same words under ACROSS and
    under DOWN are printed twice (Listener No 3's 32A and 2D, "An
    exclamation."). With `times`, so is a printed_pair of the Times.
    The mend_held rereads pass it for a Times file."""
    seen = {}
    for e in entries:
        text = (e.get("clue") or {}).get("text") or ""
        words = clue_words(text)
        if words and not is_continuation(text) and not PREAMBLE_POINTER.fullmatch(text.strip(" .…\t\n")):
            seen.setdefault((e.get("direction") if one_list else None, words), []).append(entry_id(e))
    # With `times`, a printed_pair of the Times is no duplicate.
    return [ids for ids in seen.values() if len(ids) > 1 and not (times and printed_pair(entries, ids))]


def clue_leftovers(entries):
    """{entry id: why} of lights whose clue text still holds the printed count
    that belongs to its `enumeration` or another clue's count and number, a
    scan's slip the vote files: the clue ends in its own count's figures
    ("idle gossip 9." for (9)) or has a neighbour's "(4) 101 Next clue" run
    into it. Judged by the enumeration against the text alone (the same
    tests clue_repair.mend_text mends by), so a reference ("see 9") or a
    number the clue is about ("zero and 5") is never named."""
    import clue_repair  # lazy: it imports ocr_clues' lexicon on use
    out = {}
    for e in entries:
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
        text, enum = clue.get("text") or "", clue.get("enumeration")
        if not text or not enum:
            continue
        if clue_repair.trailing_count(text, enum) != text:
            out[entry_id(e)] = "the clue's count left in its text"
        elif clue_repair.bled_count(text, enum) != text:
            out[entry_id(e)] = "another clue's count and number run into it"
    return out


# The lights the SOURCE placed wrong: a light whose position, length,
# enumeration or answer the page serves in a way its own grid refutes. Keyed
# by puzzle and entry like SOURCE_ANSWER_WRONG, holding the served and the
# corrected value of each field the light gets wrong (`enumeration` is the
# clue's). correct_source_lights applies it at fetch time; a page no longer
# serving every `served` value is warned about and left as published.
#
# The evidence has to be the page's own: the crossing letters of the lights
# the source got right fix where a misplaced light sits and what it holds.
# A light the crossings cannot place is not filed here — it stays off the
# grid, and the write is refused (tools/apply_solution.py check_geometry).
_ROTATED_22482 = (
    "the Guardian's 2002-04-01 Rufus has its downs from 14 on rotated by one "
    "light: each clue sits beside the next light's answer, and mostly the "
    "length and the printed count follow that answer. The clue "
    "numbers, start cells and every across are right, and the acrosses' "
    "letters cross each of these lights only as corrected: ")
SOURCE_LIGHT_WRONG = {
    ("cryptic-21730", "11-across"): (
        {"position": {"x": 0, "y": 83}}, {"position": {"x": 0, "y": 3}},
        "the page puts HANDLED at row 83 of a 15-row grid; row 3 is the only "
        "row where a 7-cell across from column 0 is free, and there its H, N, "
        "L and D are the fourth letters of 1-down ONTHETILES, 2-down STINKING, "
        "3-down BOWLED and 4-down SKID, with 12-across after it at (8,3)"),
    ("cryptic-22482", "14-down"): (
        {"solution": "PRACTICAL"}, {"solution": "OVERSLEPT"},
        _ROTATED_22482 + ("\"Did not turn out as intended\" is OVERSLEPT, its "
        "V, R, L, P from 19-, 23-, 28- and 30-across")),
    ("cryptic-22482", "15-down"): (
        {"solution": "CUFFLINKS"}, {"solution": "PRACTICAL"},
        _ROTATED_22482 + ("\"Realistic sort of joke for today\" is PRACTICAL, "
        "its R, C, I, A from 19-, 23-, 28- and 30-across")),
    ("cryptic-22482", "16-down"): (
        {"length": 3, "enumeration": "3", "solution": "ALL"},
        {"length": 9, "enumeration": "9", "solution": "CUFFLINKS"},
        _ROTATED_22482 + ("\"Belt buckles worn by men\" is CUFFLINKS down "
        "column 4, its U, F, I, K from 19-, 23-, 28- and 30-across")),
    ("cryptic-22482", "17-down"): (
        {"solution": "SPY"}, {"solution": "ALL"},
        _ROTATED_22482 + ("\"A couple of pounds for the lot\" is ALL, its A, "
        "L, L from 17-, 19- and 21-across")),
    ("cryptic-22482", "18-down"): (
        {"length": 7, "enumeration": "7", "solution": "ALABAMA"},
        {"length": 3, "enumeration": "3", "solution": "SPY"},
        _ROTATED_22482 + ("\"Look for a mole\" is SPY, its S, P, Y from 17-, "
        "20- and 21-across")),
    ("cryptic-22482", "22-down"): (
        {"length": 6, "enumeration": "6", "solution": "AFFECT"},
        {"length": 7, "enumeration": "7", "solution": "ALABAMA"},
        _ROTATED_22482 + ("\"State of a student gaining a degree, then "
        "another\" is AL+ABA+MA, its four As from 21-, 27-, 29- and 31-across")),
    ("cryptic-22482", "24-down"): (
        {"solution": "EDITOR"}, {"solution": "AFFECT"},
        _ROTATED_22482 + ("\"Pretend to have influence\" is AFFECT, its F, E, "
        "T from 27-, 29- and 31-across")),
    ("cryptic-22482", "25-down"): (
        {"solution": "FLYING"}, {"solution": "EDITOR"},
        _ROTATED_22482 + ("\"He's in charge, but has a leader\" is EDITOR, its "
        "D, T, R from 27-, 29- and 31-across")),
    ("cryptic-22482", "26-down"): (
        {"length": 9, "solution": "OVERSLEPT"}, {"length": 6, "solution": "FLYING"},
        _ROTATED_22482 + ("\"Taking flight, running fast\" (6) is FLYING, its "
        "L, I, G from 27-, 29- and 31-across; the page's 9 cells run three "
        "rows off the board")),
    # Cyclops counts the OCR of an archive.org scan misread
    # (privateeye_wayback.correct_counts): the page, seen, prints the count
    # the scan's grid gives the light.
    ("cyclops-30", "22-down"): (
        {"enumeration": "6"}, {"enumeration": "5"},
        "issue 874's page image prints \"These people make Conservative piss "
        "artists extraneous!\" (5); the OCR read (6). The grid on the same page "
        "gives 22-down five cells"),
    ("cyclops-72", "22-across"): (
        {"enumeration": "6"}, {"enumeration": "5"},
        "issue 917's page image prints \"'Diddles', the familiar topless poser's "
        "catching cold...\" (5), its count on a line of its own; the OCR text "
        "read (6). The grid on the same page gives 22-across five cells"),
    ("cyclops-87", "3-down"): (
        {"enumeration": "6,5"}, {"enumeration": "5,5"},
        "issue 932's page image prints \"Clary: \u201cI'm up Sid's end \u2014 wild "
        "party!\u201d\" (5,5); the OCR read (6,5). The grid on the same page gives "
        "3-down ten cells, and issue 933 prints PLAID CYMRU"),
    # Not a row: cyclops-294's 25-across prints no count on issue 1139's page
    # ("A snide get, maybe this is how Gordon Brown sees himself after the
    # Prime Minister?", the crop seen), so its clue is filed with none, as the
    # schema asks; the answer issue 1140 prints, DESIGNATE, and the grid give
    # it nine cells. A row here must correct what the page serves.
}


# The counts the PAPER printed wrong: a clue whose enumeration, as the paper
# itself printed it, does not cut its answer. Keyed by puzzle and entry like
# SOURCE_LIGHT_WRONG, holding the enumeration as printed, the one the answer
# reads by, and the evidence. Unlike SOURCE_LIGHT_WRONG (a feed serving what
# the paper did not print) nothing printed is replaced: `clue.enumeration`
# stays as printed, and the answer's `separators` follow the intended count.
# mend_printed_counts lays them out on every write, so a re-fetch keeps them;
# puzzle_integrity.check_printed_counts holds the file to each row. A printed
# count of None: the paper printed none, and none is filed.
PRINTED_COUNT_WRONG = {
    ("cyclops-253", "6-across"): (
        None, "5",
        "issue 1098's page image prints \"Posh associate of Burns\" with no count; "
        "the grid gives 6-across five cells and issue 1099 prints BECKS"),
    ("cyclops-267", "8-across"): (
        None, "5",
        "issue 1112's page image prints \"Press reveals \u201cRussell gets end away "
        "on date!\u201d\" with no count; the grid gives 8-across five cells and "
        "issue 1113 prints CROWD"),
    ("azed-1940", "12-across"): (
        "9", "5",
        "the Observer's PDF prints \"Whence one may flush out treasure in "
        "chapter, long after? (9)\", but the grid gives 12-across five cells "
        "(13-across starts in the sixth) and the puzzle's rule is that each "
        "clue belongs to a word of its own light's length; the definition "
        "'treasure' is CACHE, five letters; every crossing agrees"),
    ("azed-2174", "31-across"): (
        "7", "9",
        "the Observer's PDF prints \"A Trieste don? His ability to survive alone in the jungle! (7)\", "
        "but the grid gives 31-across nine cells; the hidden answer BALLADIST, closed up in "
        "\"A tri[BALLADIST]este don? ...\" (\"A tribal lad is tested on his ability ...\"), is nine "
        "letters, and every crossing agrees"),
    ("azed-2267", "22-down"): (
        "7", "6",
        "the Observer's PDF prints \"Is this last in deli after strike closes "
        "one? (7)\", but the grid gives 22-down six cells; A in SLAM gives "
        "SALAM, and the last of deli, I, ends SALAMI, six letters, entered "
        "SALAMY with the puzzle's misprint"),
    ("cryptic-21734", "4-down"): (
        "5-7", "6-6",
        "PAVING-STONES fills 4-down PAVINGS and 8-across TONES; the Guardian's "
        "page prints the hyphen after the fifth letter, PAVIN-GSTONES"),
    ("cryptic-22045", "2-down"): (
        "0,11", "5,6",
        "RHODE ISLAND fills 2-down RHODE and 20-down ISLAND; the Guardian's "
        "page prints (0,11)"),
    ("cryptic-23874", "18-down"): (
        "5,8", "5,3",
        "DITTY BAG fills the eight cells the grid gives 18-down; the Guardian's "
        "page prints (5,8), and no light is blank or spare for five more letters"),
    ("cyclops-13", "14-down"): (
        "5,4", "5",
        "issue 857's page image prints \"Kitty hardly as pure as the driven "
        "snow!\" (5,4), the clue the Eye owns up to in its APPALLING COCK-UP "
        "(\"the wrong clue for 14 dn ... the answer was indeed 'penis'\", issue "
        "858): the grid gives 14-down five cells and issue 858 prints PENIS"),
    ("cyclops-173", "60-across"): (
        "5-12", "5-11",
        "issue 1018's page image prints \"Symbolic kiss with possibly oral "
        "pumping (5-12)\"; the grid on the same page gives 60-across sixteen "
        "cells and issue 1019 prints CROSS-EXAMINATION"),
    ("cyclops-177", "13-across"): (
        "2,5", "2,3",
        "MY EYE fills the five cells the grid gives 13-across, every one "
        "crossed; the source prints (2,5), and no light is spare for two more"),
    ("cyclops-177", "17-down"): (
        "3,5", "3,4",
        "GET LAID fills the seven cells the grid gives 17-down, crossed by "
        "16-, 20-, 24- and 26-across; the source prints (3,5)"),
    ("ftcryptic-18474", "5-down"): (
        "15", "8,7",
        "HERMIONE GRANGER is two words; the paper printed (15), as the "
        "fifteensquared write-up of 2026-09-08 notes"),
    # Crossword Classic pages (2008 retypes of Lewis's 1947-48 Nation
    # puzzles): the page's own grid picture (nation_images.misprints) gives
    # the light's cells, and where the word split is not known the count is
    # the plain length.
    ("nation-235", "9-across"): (
        "9", "7",
        "the page's printed grid picture gives 9-across seven cells; the "
        "answer to \"The thief's in the jug overseas\" is not proven, so the "
        "count is the plain length"),
    ("nation-235", "32-across"): (
        "6", "5",
        "the page's printed grid picture gives 32-across five cells, the "
        "mirror of 1-across (5); TODAY (\"It's here now!\"), which the "
        "(9)-down \"Just before 32\", YESTERDAY, confirms"),
    ("nation-235", "15-down"): (
        "6", "5",
        "the page's printed grid picture gives 15-down five cells; EGRET, "
        "the bird that with its head back would be REGRET, the lament the "
        "printed (6) counts"),
    ("nation-240", "1-across"): (
        "8,6", "8,5",
        "the page's printed grid picture gives 1-across 13 cells, the mirror "
        "of the (1,5,7) across at the foot; ABSOLUTE PITCH (\"has it "
        "completely in the dark\": pitch dark)"),
    ("nation-243", "6-across"): (
        "7", "5",
        "the page's own solution block (\"6 TIBER\") gives 6-across five "
        "letters, \"Horatius' battle-line\"; the page's grid picture agrees "
        "(5 cells), and the across lengths then mirror: 9,5,7,7,7,7,3,6,6,5,6,6,3,7,7,7,7,5,9"),
    ("nation-243", "8-down"): (
        "8", "9",
        "the page's own solution block (\"8 RESERVOIR\") gives 8-down nine "
        "letters, \"Damned up as the river rose\"; the page's grid picture "
        "agrees (9 cells)"),
    ('nation-246', '1-down'): (
        '5,4', '6',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 1-down 6 cells where the page prints (5,4); its mirror, 23-down, prints (6), and 9 cells would run through the block under it into 17-down"),
    ('nation-246', '10-across'): (
        '6', '5',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 10-across 5 cells where the page prints (6); 10- and 11-across share a 15-cell row with one block, so 6+10 cannot fit; 28-across is its mirror"),
    ('nation-246', '11-across'): (
        '6,4', '9',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 11-across 9 cells where the page prints (6,4); 27-across is its mirror, so the two cannot be 10 and 8: the picture gives both 9"),
    ('nation-246', '27-across'): (
        '8', '9',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 27-across 9 cells where the page prints (8); the mirror of 11-across, 9 cells in the picture"),
    ('nation-246', '28-across'): (
        '6', '5',
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) gives 28-across 5 cells where the page prints (6); the mirror of 10-across, 5 cells in the picture"),
    ('nation-3442', '12-across'): (
        '3,4', '8',
        "the page's printed grid picture, which is not half-turn symmetric (as 3348, 3352, 3481 are not), numbers exactly as the clue list does and gives 12-across eight cells"),
    ('nation-3442', '22-across'): (
        '3,5', '7',
        "the page's printed grid picture, which is not half-turn symmetric, numbers exactly as the clue list does and gives 22-across seven cells"),
    ("nation-3167", "15-down"): (
        "10", "9",
        "the page's printed grid picture (half-turn symmetric, numbering exactly as the clue list does) "
        "gives 15-down nine cells where the page prints (10); every other light measures as printed. "
        "SOBRIQUET, the anagram of ROBS and QUIET the clue asks for, is nine letters"),
    ("nation-247", "6-down"): (
        "6", "5",
        "the page's printed grid picture gives 6-down five cells (row 5 blocks "
        "under it), and every other light numbers and measures as printed"),
    ("nation-256", "17-across"): (
        "6", "5",
        "the page's printed grid picture gives 17-across five cells; CUBES "
        "(the duplication of the cube)"),
    ("nation-256", "22-down"): (
        "6", "5",
        "the page's printed grid picture gives 22-down five cells; SAILS "
        "(a steamer does without them)"),
    ("nation-256", "27-across"): (
        "6-9", "14",
        "the page's printed grid picture gives 27-across 14 cells, the mirror "
        "of 1-across (8,6); likely CROSS-REFERENCE (5-9), split not proven"),
    ("nation-653", "12-across"): (
        "5", "8",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 12-across 8 cells where the page "
        "prints (5): it mirrors 21-across (5,3), PETER OUT (\"Fail to exclude the "
        "apostle\"), and runs from the block after 11-across (6) to the edge; "
        "the answer is not proven, so the count is the plain length"),
    ("nation-3176", "8-down"): (
        "6", "8",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 8-down 8 cells where the page "
        "prints (6); it mirrors 14-down (8), HACIENDA (\"A CIA nest destroyed\"); "
        "the answer is not proven, so the count is the plain length"),
    ("nation-3178", "9-down"): (
        "7", "8",
        "the page prints (7), but the wordplay is an anagram of NET and one of CLEAT, "
        "eight letters, for 'the arm of a sea creature': TENTACLE; with 9-down "
        "at 8 cells, the mirror of 18-down (8), the other answers cross in "
        "exactly one half-turn symmetric grid, and at 7 in none"),
    ("nation-3189", "12-across"): (
        "7", "6",
        "ERRAND (\"Make a mistake, also go on one\": ERR + AND) fills 12-across "
        "ERR and 25-across AND (\"See 12\"), three cells each, mirrors of one "
        "another between 5-cell lights in a 15-wide row; the page prints (7)"),
    ("nation-3242", "7-down"): (
        "8", "7",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 7-down 7 cells where the page "
        "prints (8); every other light measures as printed"),
    ("nation-3278", "13-down"): (
        "9", "10",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 13-down 10 cells where the page "
        "prints (9); every other light measures as printed"),
    ("nation-3343", "24-down"): (
        "4", "5",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 24-down 5 cells where the page "
        "prints (4); every other light measures as printed"),
    ("nation-3390", "12-across"): (
        "9", "10",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 12-across 10 cells where the page "
        "prints (9); every other light measures as printed"),
    ("nation-3445", "10-across"): (
        "7", "9",
        "the page's printed grid picture (a half-turn symmetric grid that numbers "
        "exactly as the clue list does) gives 10-across 9 cells where the page "
        "prints (7); every other light measures as printed"),
    ("sundaytimes-4661", "12-across"): (
        "10", "5,5",
        "ROUTE MARCH is two words; the paper printed (10), as the "
        "timesforthetimes write-up notes"),
    ("independent-6540", "13-across"): (
        "5,3,5", "5,5,3",
        "the Independent's page (2 October 2007, the page image seen) prints \"13/15/18 Sporting "
        "event involving many races (5,3,5)\", but the grid gives 13-across five cells, 15-across "
        "five and 18-across three, and the rugby-themed puzzle's answer is RUGBY WORLD CUP"),
    ("telegraph-28928", "9-across"): (
        "3,5,4,2", "3,4,4,2",
        "the Telegraph's feed counts the apostrophe of GET ONE'S HAND IN as a letter; "
        "bigdave44 prints (3,4,4,2)"),
    ("telegraph-29251", "5-down"): (
        "7,5,4", "7,4,4",
        "the Telegraph's feed counts the apostrophe of FEATHER ONE'S NEST as a letter; "
        "bigdave44 prints (7,4,4)"),
    ("azed-1814", "29-across"): (
        None, "9",
        "the Guardian's copy prints \"Gallery item maybe perished: black arrow (3 words, "
        "apostrophe)\", but the grid gives 29-across 9 cells and the Observer's solution grid (on "
        "No 1817's copy) spells OBJETDART there"),
    ("azed-1873", "27-across"): (
        "6", "7",
        "the Guardian's copy prints \"I go up river paddling English dugout (6)\", but the grid "
        "gives 27-across 7 cells and fifteensquared gives PIROGUE there"),
    ("azed-1920", "24-across"): (
        "8", "5",
        "the Guardian's copy prints \"Identifier left by murder victim (8)\", but the grid gives "
        "24-across 5 cells and the Observer's solution grid (on No 1923's copy) spells LABEL "
        "there"),
    ("azed-1920", "31-across"): (
        "5", "4",
        "the Guardian's copy prints \"Certainly old fruit will be apparent with opening cut (5)\", "
        "but the grid gives 31-across 4 cells and the Observer's solution grid (on No 1923's "
        "copy) spells IWIS there"),
    ("azed-1922", "12-across"): (
        "4", "5",
        "the Guardian's copy prints \"I tucked into a wing of e.g. pheasant (4)\", but the grid "
        "gives 12-across 5 cells and the Observer's solution grid (on No 1925's copy) spells "
        "AVIAN there"),
    ("azed-1932", "15-across"): (
        "4", "5",
        "the Guardian's copy prints \"Pointed bean seed, outer shell removed (4)\", but the grid "
        "gives 15-across 5 cells and the Observer's solution grid (on No 1935's copy) spells "
        "URDEE there"),
    ("azed-1938", "10-down"): (
        "7", "4",
        "the Guardian's copy prints \"Went for poet producing poem, previously unknown (7)\", but "
        "the grid gives 10-down 4 cells and the Observer's solution grid (on No 1941's copy) "
        "spells YODE there"),
    ("azed-1948", "8-across"): (
        "4", "3",
        "the Guardian's copy prints \"Long (albeit yard short) in appearance? (4)\", but the grid "
        "gives 8-across 3 cells and the Observer's solution grid (on No 1951's copy) spells HUE "
        "there"),
    ("azed-1955", "9-down"): (
        "11", "8",
        "the Guardian's copy prints \"Produce of old orchard – a fig? True, but rotten (11)\", but "
        "the grid gives 9-down 8 cells and the Observer's solution grid (on No 1958's copy) "
        "spells FRUITAGE there"),
    ("azed-1955", "26-across"): (
        "7", "8",
        "the Guardian's copy prints \"At it wretchedly for minimum of earnings in coppers – this? "
        "(7)\", but the grid gives 26-across 8 cells and the Observer's solution grid (on No "
        "1958's copy) spells PITTANCE there"),
    ("azed-1964", "33-across"): (
        "6", "5",
        "the Guardian's copy prints \"Contemporary of J, Ben, producing hogwash? (6)\", but the "
        "grid gives 33-across 5 cells and the Observer's solution grid (on No 1967's copy) "
        "spells SWILL there"),
    ("azed-1972", "32-across"): (
        "7", "6",
        "the Guardian's copy prints \"Floral festoon: rent one to go round centre of stage (7)\", "
        "but the grid gives 32-across 6 cells and fifteensquared gives TORANA there"),
    ("azed-1983", "22-down"): (
        "5", "6",
        "the Guardian's copy prints \"Restrained either end of talbot in activity … (5)\", but the "
        "grid gives 22-down 6 cells and the Observer's solution grid (on No 1986's copy) spells "
        "CHASTE there"),
    ("azed-2009", "16-across"): (
        "9", "4",
        "the Guardian's copy prints \"Golfer retiring after international to live in isolation "
        "(9)\", but the grid gives 16-across 4 cells and the Observer's solution grid (on No "
        "2012's copy) spells ISLE there"),
    ("azed-2011", "14-across"): (
        None, "5",
        "the Guardian's copy prints \"Edible fruit gracing the table during diner’s anecdotes?\", "
        "but the grid gives 14-across 5 cells and the Observer's solution grid (on No 2014's "
        "copy) spells ANONA there"),
    ("azed-2017", "18-across"): (
        "8", "9",
        "the Guardian's copy prints \"Donne had worried about end of love as he wrote "
        "(presumably)? (8)\", but the grid gives 18-across 9 cells and the Observer's solution "
        "grid (on No 2020's copy) spells ONEHANDED there"),
    ("azed-2026", "14-down"): (
        "8", "9",
        "the Guardian's copy prints \"Girl one sent up, lied dreadfully about in comparison by "
        "contrast (8)\", but the grid gives 14-down 9 cells and the Observer's solution grid (on "
        "No 2029's copy) spells DISSIMILE there"),
    ("azed-2026", "19-across"): (
        "9", "10",
        "the Guardian's copy prints \"Where monks write, dross getting shredded once penned (9)\", "
        "but the grid gives 19-across 10 cells and the Observer's solution grid (on No 2029's "
        "copy) spells SCRIPTORIA there"),
    ("azed-2026", "21-across"): (
        "9", "10",
        "the Guardian's copy prints \"Discs on line, number put out, distributed free of "
        "restrictions (9)\", but the grid gives 21-across 10 cells and the Observer's solution "
        "grid (on No 2029's copy) spells DISINCLOSE there"),
    ("azed-2042", "16-down"): (
        "10", "8",
        "the Guardian's copy prints \"Older Scots repress dissolute poems Catholic read in Church "
        "(10)\", but the grid gives 16-down 8 cells and the Observer's solution grid (on No "
        "2045's copy) spells COMPESCE there"),
    ("azed-2044", "11-across"): (
        "5", "4",
        "the Guardian's copy prints \"Mongrel, second (adult) extracted from NZ gum tree? (5)\", "
        "but the grid gives 11-across 4 cells and the Observer's solution grid (on No 2047's "
        "copy) spells KURI there"),
    ("azed-2057", "5-down"): (
        "9", "8",
        "the Guardian's copy prints \"Philosophical masterwork produced by old crock going round "
        "boozer? (9)\", but the grid gives 5-down 8 cells and the Observer's solution grid (on No "
        "2060's copy) spells REPUBLIC there"),
    ("azed-2065", "8-down"): (
        "8", "7",
        "the Guardian's copy prints \"Altar decoration; density in deep dye Roman cardinal "
        "pursues (8)\", but the grid gives 8-down 7 cells and the Observer's solution grid (on No "
        "2068's copy) spells GRADINI there"),
    ("azed-2083", "18-down"): (
        "6", "7",
        "the Guardian's copy prints \"Bits of raisin included in German bread (soft) (6)\", but "
        "the grid gives 18-down 7 cells and the Observer's solution grid (on No 2086's copy) "
        "spells BRIOCHE there"),
    ("azed-2083", "29-across"): (
        "8", "6",
        "the Guardian's copy prints \"Work over one’s found rambling round EU (8)\", but the grid "
        "gives 29-across 6 cells and the Observer's solution grid (on No 2086's copy) spells "
        "OEUVRE there"),
    ("azed-2094", "10-across"): (
        "8", "10",
        "the Guardian's copy prints \"Pendant: maybe granny’s left one in untidy reel (8)\", but "
        "the grid gives 10-across 10 cells and the Observer's solution grid (on No 2097's copy) "
        "spells LAVALLIERE there"),
    ("azed-2143", "15-across"): (
        "8", "7",
        "the Guardian's copy prints \"Describing e.g. lunar path, small part in viva (8)\", but "
        "the grid gives 15-across 7 cells and the Observer's solution grid (on No 2146's copy) "
        "spells ORBITAL there"),
    ("azed-2177", "8-down"): (
        "8", "7",
        "the Guardian's copy prints \"Rocky’s skin lotion kept in tin (8)\", but the grid gives "
        "8-down 7 cells and the Observer's solution grid (on No 2180's copy) spells STONERN there"),
    ("azed-2182", "9-down"): (
        "7", "12",
        "the Guardian's copy prints \"E.g. canon from Derry is worried about attributes? The "
        "opposite (7)\", but the grid gives 9-down 12 cells and the Observer's solution grid (on "
        "No 2185's copy) spells RESIDENTIARY there"),
    ("azed-2186", "27-down"): (
        None, "4",
        "the Guardian's copy prints \"Is it over the top when involving king’s head? The Chambers "
        "Dictionary (2011) is recommended.\", but the grid gives 27-down 4 cells and the "
        "Observer's solution grid (on No 2189's copy) spells TOKO there"),
    ("azed-2186", "31-across"): (
        "4", "5",
        "the Guardian's copy prints \"African creature, fine sloth, with pressure in grip (4)\", "
        "but the grid gives 31-across 5 cells and the Observer's solution grid (on No 2189's "
        "copy) spells OKAPI there"),
    ("azed-2198", "20-across"): (
        "5", "6",
        "the Guardian's copy prints \"Guarantee supplied by nurse, second joining old practice "
        "(5)\", but the grid gives 20-across 6 cells and the Observer's solution grid (on No "
        "2201's copy) spells ENSURE there"),
    ("azed-2208", "31-across"): (
        "8", "9",
        "the Guardian's copy prints \"After MBE excited English clergyman turned all ‘huggy’ "
        "(8)\", but the grid gives 31-across 9 cells and the Observer's solution grid (on No "
        "2211's copy) spells ENBRACIVE there"),
    ("azed-2216", "18-across"): (
        "9", "7",
        "the Guardian's copy prints \"Eagerness to have strong drink? Purification required (9)\", "
        "but the grid gives 18-across 7 cells and the Observer's solution grid (on No 2219's "
        "copy) spells LUSTRUM there"),
    ("azed-2261", "17-across"): (
        "8", "5",
        "the Guardian's copy prints \"I have a fling pursuing ‘Dead Gorgeous’ (8)\", but the grid "
        "gives 17-across 5 cells and the Observer's solution grid (on No 2264's copy) spells "
        "DISHY there"),
    ("azed-2266", "18-down"): (
        "8", "7",
        "the Guardian's copy prints \"The old avoid life in summer months abroad (8)\", but the "
        "grid gives 18-down 7 cells and the Observer's solution grid (on No 2269's copy) spells "
        "EVITATE there"),
    ("azed-2266", "33-across"): (
        "10", "13",
        "the Guardian's copy prints \"Idiocy? This possibly indicates Ecstasy! (10)\", but the "
        "grid gives 33-across 13 cells and the Observer's solution grid (on No 2269's copy) "
        "spells SENSELESSNESS there"),
    ("azed-2269", "14-down"): (
        "11", "10",
        "the Guardian's copy prints \"Old-style teacher, trendy shoemaker formerly taking girl in "
        "(11)\", but the grid gives 14-down 10 cells and the Observer's solution grid (on No "
        "2272's copy) spells INSTITUTOR there"),
    ("azed-2269", "19-down"): (
        "6", "7",
        "the Guardian's copy prints \"Declaration of faith in king with a big knife! (6)\", but "
        "the grid gives 19-down 7 cells and the Observer's solution grid (on No 2272's copy) "
        "spells SHAHADA there"),
    ("azed-2273", "8-down"): (
        "4", "6",
        "the Guardian's copy prints \"Always involved, drag up slippages? (4)\", but the grid "
        "gives 8-down 6 cells and the Observer's solution grid (on No 2276's copy) spells DELAYS "
        "there"),
    ("azed-2277", "19-across"): (
        "5", "4",
        "the Guardian's copy prints \"Palace officer Hal got rid of calling for damages (5)\", but "
        "the grid gives 19-across 4 cells and the Observer's solution grid (on No 2280's copy) "
        "spells MARS there"),
    ("azed-2287", "35-across"): (
        "13", "12",
        "the Guardian's copy prints \"The ultimate in luxury, with bodily appetites and dalliance "
        "put first (13)\", but the grid gives 35-across 12 cells and the Observer's solution grid "
        "(on No 2290's copy) spells FLESHPOTTERY there"),
    ("azed-2292", "32-across"): (
        "8", "7",
        "the Guardian's copy prints \"Lines in middle of boat float like fish (8)\", but the grid "
        "gives 32-across 7 cells and the Observer's solution grid (on No 2295's copy) spells "
        "OROPESA there"),
    ("azed-2302", "3-down"): (
        "7", "5",
        "the Guardian's copy prints \"Tall and thin, head lowered, looking threatening? (7)\", but "
        "the grid gives 3-down 5 cells and the Observer's solution grid (on No 2305's copy) "
        "spells ANGRY there"),
    ("azed-2302", "8-down"): (
        "7", "6",
        "the Guardian's copy prints \"Barbed wire defence down? It’s put up inside (7)\", but the "
        "grid gives 8-down 6 cells and the Observer's solution grid (on No 2305's copy) spells "
        "ABATIS there"),
    ("azed-2327", "1-across"): (
        "10", "12",
        "the Guardian's copy prints \"One offering praise, threshold of a sort in old-fashioned "
        "counter (10)\", but the grid gives 1-across 12 cells and the Observer's solution grid "
        "(on No 2330's copy) spells COMPLIMENTER there"),
    ("azed-2334", "16-across"): (
        "3", "4",
        "the Guardian's copy prints \"It’s often performed in vitro (not very complicated) (3)\", "
        "but the grid gives 16-across 4 cells and the Observer's solution grid (on No 2337's "
        "copy) spells TRIO there"),
    ("azed-1916", "25-across"): (
        None, "7",
        "the Guardian's copy prints \"Deliverer of obit once failed to gel encompassing lives? "
        "(13, two words)\", but the grid gives 25-across 7 cells and the Observer's solution grid "
        "(on No 1919's copy) spells ELOGIST there"),
    ("azed-2095", "6-down"): (
        "6", "5",
        "the Guardian's copy prints \"Summons that has one appearing in court alas, when "
        "discharged (6)\", but the grid gives 6-down 5 cells and the Observer's solution grid (on "
        "No 2098's copy) spells CITAL there"),
    ("azed-2095", "12-down"): (
        None, "11",
        "the Guardian's copy prints \"Dine, in being taken out, with tasty eats demolished? Such "
        "equilibrium results (12, two words)\", but the grid gives 12-down 11 cells and the "
        "Observer's solution grid (on No 2098's copy) spells STEADYSTATE there"),
    ("azed-2289", "1-across"): (
        None, "13",
        "the Guardian's copy prints \"Label displayed by driver: ‘Heart goes after big drinks’ "
        "(12, two words)\", but the grid gives 1-across 13 cells and the Observer's solution grid "
        "(on No 2292's copy) spells BUMPERSTICKER there"),
    ("azed-2455", "10-down"): (
        None, "10",
        "the Guardian's copy prints \"Low-level parachuter in worthless woolly (9, two words)\", "
        "but the grid gives 10-down 10 cells and the Observer's solution grid (on No 2458's "
        "copy) spells BASEJUMPER there"),
    ("azed-2455", "11-down"): (
        "9", "10",
        "the Guardian's copy prints \"Crazy about former garçon, one follower of religion (9)\", "
        "but the grid gives 11-down 10 cells and the Observer's solution grid (on No 2458's "
        "copy) spells MAHOMMEDAN there"),
}


def printed_count_wrong(pid, eid, printed):
    """The enumeration the answer of light `eid` reads by when the paper
    printed `printed` wrong (PRINTED_COUNT_WRONG), else None."""
    row = PRINTED_COUNT_WRONG.get((pid, eid))
    return row[1] if row and row[0] == printed else None


def count_lights(entries, e, fmt):
    """The lights `fmt`, entry e's count, cuts: e's group when it adds up to
    the group, e alone when it adds up to e, else None."""
    by_id = {entry_id(x): x for x in entries}
    total = sum(enumeration.counts(fmt))
    group = [by_id[g] for g in e.get("group") or [] if g in by_id]
    if group and total == sum(g["length"] for g in group):
        return group
    return [e] if total == e["length"] else None


def mend_printed_counts(puzzle):
    """`puzzle` with the separators of each PRINTED_COUNT_WRONG light cut from
    the count its answer reads by, over its group when that count is the
    group's. A row whose printed count the file no longer holds is left
    alone: check_printed_counts names it. Run on every write."""
    pid = puzzle.get("id")
    if not any(k[0] == pid for k in PRINTED_COUNT_WRONG):
        return puzzle
    puzzle = {**puzzle, "entries": [dict(e) for e in puzzle["entries"]]}
    entries = puzzle["entries"]
    for e in entries:
        fmt = printed_count_wrong(pid, entry_id(e), e["clue"].get("enumeration"))
        lights = fmt and count_lights(entries, e, fmt)
        if not lights:
            continue
        for m, seps in zip(lights, separators(fmt, [m["length"] for m in lights])):
            clue = {k: v for k, v in m["clue"].items() if k != "separators"}
            if seps:
                clue["separators"] = seps
            m["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
    return puzzle


def clue_rivals(entries, skip):
    """[(number, clue text)] of the lights in `entries` other than `skip`."""
    return [(e["number"], e["clue"]["text"]) for e in entries
            if e is not skip and isinstance(e.get("number"), int)
            and isinstance(e.get("clue"), dict) and e["clue"].get("text")]


def left_count_totals(puzzle, e):
    """The totals a light's printed count may have: its own length, and its linked group's together."""
    by_id = {entry_id(x): x for x in puzzle.get("entries") or ()}
    group = sum(by_id[g]["length"] for g in e.get("group") or () if g in by_id)
    return {t for t in (e.get("length"), group) if t}


def blanked_clue(e):
    """Entry `e` with its clue filed missing, for the re-read: its enumeration and separators stay, its words and
    annotation go."""
    e = {k: v for k, v in e.items() if k != "annotation"}
    e["clue"] = {**{k: e["clue"][k] for k in ("enumeration", "separators") if k in e["clue"]}, "missing": True}
    return e


def blank_lights(puzzle, lights):
    """`puzzle` with the clue of each light id in `lights` filed missing (blanked_clue)."""
    return {**puzzle, "entries": [blanked_clue(e) if entry_id(e) in lights else e for e in puzzle.get("entries") or []]}


def mend_left_counts(puzzle, generator=None):
    """`puzzle` with the count a scan reader left on a clue's words taken off (enumeration.left_count), for
    an OCR channel's clue only: a scan's clue ends at its own count, which has its own key. Whatever the count's
    misreading (a comma lost: "(74)" for "7,4"; a digit: "(37)"; its tail: "(6,2,7,5,2,)"; nothing: "()"), it is
    not the clue's words. The clue's `enumeration` stays as it is; a clue with none gets the cut bracket's
    figures only where they fill its light (enumeration.split), never a misread count invented. An annotation
    quoting words the cut took goes, as drop_stale_annotations drops one. A clue the cut leaves the same as
    another of its list is the other's, read onto this light with the other's count ("Penman penned (4)" on a
    light of eight): it is filed missing, to be read again. Run on every write, any filer; the same rule
    puzzle_integrity's SHAPE check refuses by. A puzzle built fresh from a page has no source.retrievedFrom until
    provenance.stamp (after this runs in write_puzzle_file), so `generator`'s channel stands for it (12-10: a first read
    ending "... ()" was refused whole by the SHAPE check this mend is for: independent-2008, 2041, 2042, 2050)."""
    channel = (puzzle.get("source") or {}).get("retrievedFrom")
    if channel is None and generator:
        channel = provenance.channel_of(generator)
    if channel not in provenance.OCR_CHANNELS:
        return puzzle
    entries = puzzle.get("entries") or []
    lights = {x.get("number") for x in entries}
    out = None
    misfit = {}  # light id: index, of each light whose cut count is not its own
    for i, e in enumerate(entries):
        clue = e.get("clue")
        if not isinstance(clue, dict) or clue.get("pairedCount"):
            continue
        totals = left_count_totals(puzzle, e)
        text = clue.get("text") or ""
        cut = enumeration.left_count(text, totals)
        words = text if cut is None else cut
        # The count left after the words or inside them, and a count of words said twice (tools/count_leak.py).
        words = count_leak.mended(words, clue.get("enumeration"), max(totals, default=None), lights)
        twice = count_leak.worded_twice(clue)
        if words == text and not twice:
            continue
        entry = json.loads(json.dumps(e))
        # what points into the words (italics, an annotation's offsets and quotes) moves with the cut
        if words != text:
            enumeration.rewrite_entry(entry, lambda t: (words, count_leak.offsets(t, words))
                                      if t == text else (t, list(range(len(t) + 1))))
        if twice:
            # the print's count of words stays in the text; the bare total the grid gave is no second count
            for key in ("enumeration", "countFrom"):
                entry["clue"].pop(key, None)
        tail = (enumeration.split(text)[1] or (enumeration.glued_count(text, totals) or (0, None))[1]) if cut is not None else None
        if "enumeration" not in clue and tail and sum(enumeration.counts(tail)) in totals:
            entry["clue"]["enumeration"] = tail
        if isinstance(e.get("annotation"), dict) and not all(q in words for q in quoted(e["annotation"])):
            entry.pop("annotation")
        if out is None:
            out = list(entries)
        out[i] = entry
        figures = enumeration.counts(text[len(cut):]) if cut is not None else None
        if figures and sum(figures) not in totals:
            misfit[entry_id(e)] = i
    for ids in duplicated_clues(out or (), one_list=True):
        strays = [lid for lid in ids if lid in misfit]
        if len(strays) == len(ids):
            continue  # no light of them holds it by its count: none to keep
        for lid in strays:
            if (puzzle.get("id"), lid) in SOURCE_CLUE_WRONG or (puzzle.get("id"), lid) in load_source_table("setter_error"):
                continue  # a light a correction row names keeps its words, whatever its list repeats
            out[misfit[lid]] = blanked_clue(out[misfit[lid]])
    return puzzle if out is None else {**puzzle, "entries": out}


def mend_spliced_clues(puzzle):
    """`puzzle` with a neighbouring clue's words cut from the end of any clue
    that ends in another light's number and that light's clue (the source's
    cut ran one into the next; clue_repair.spliced says which, and only the
    unambiguous are cut). Run on every write, any channel; the same rule
    puzzle_integrity.check_new_spliced refuses by."""
    import clue_repair
    entries = puzzle.get("entries") or []
    cut = {}
    for i, e in enumerate(entries):
        text = (e.get("clue") or {}).get("text") if isinstance(e.get("clue"), dict) else None
        if text and (new := clue_repair.spliced(text, clue_rivals(entries, e))) != text:
            cut[i] = new
    if not cut:
        return puzzle
    return {**puzzle, "entries": [
        {**e, "clue": {**e["clue"], "text": cut[i]}} if i in cut else e
        for i, e in enumerate(entries)]}


def mend_found_words(puzzle):
    """`puzzle` with no clue marked as printed without words that has words: a writer that types the
    words in later need not know the marks (tools/smoke/clue_text.js refuses the two together)."""
    if not puzzle.get("entries"):
        return puzzle
    marks = ("missing", "missingNote")
    return {**puzzle, "entries": [
        {**e, "clue": {k: v for k, v in e["clue"].items() if k not in marks}}
        if isinstance(e.get("clue"), dict) and e["clue"].get("missing") and has_words(e["clue"].get("text") or "") else e
        for e in puzzle["entries"]]}


def _light_field(entry, field):
    return entry["clue"].get(field) if field == "enumeration" else entry.get(field)


def correct_source_lights(pid, entries):
    """Put SOURCE_LIGHT_WRONG's corrections into lights just read off the
    page, warning instead when the page no longer serves what the table names
    — the same staleness rule as correct_source_answers."""
    by_id = {entry_id(e): e for e in entries}
    for (table_pid, eid), (served, corrected, _why) in SOURCE_LIGHT_WRONG.items():
        if table_pid != pid:
            continue
        entry = by_id.get(eid)
        if entry is None:
            print(f"WARNING: SOURCE_LIGHT_WRONG {pid} {eid}: this puzzle has no "
                  "such entry — stale key, delete it", file=sys.stderr)
            continue
        now = {f: _light_field(entry, f) for f in served}
        if now != served:
            print(f"WARNING: SOURCE_LIGHT_WRONG {pid} {eid} is STALE: the page "
                  f"serves {now}, not the {served} this table replaces — leaving "
                  "it as published, delete the key", file=sys.stderr)
            continue
        for field, value in corrected.items():
            if field == "enumeration":
                entry["clue"]["enumeration"] = value
            else:
                entry[field] = value
    entries.sort(key=lambda e: (e["position"]["y"], e["position"]["x"], e["direction"]))


# The publication dates the SOURCE got wrong, and the day its own sequence
# prints them on. A series publishes one puzzle per issue, in number order, so
# a date that is not after the number before it is wrong on one side or the
# other. Keyed by puzzle id
# and holding both days, as SOURCE_ANSWER_WRONG does: `served` is the page's
# `date`, `corrected` goes in the file, and a page no longer serving `served`
# is warned about and left as published. The evidence is the neighbours'
# dates, the setter's regular day, and fifteensquared's post for the puzzle.
SOURCE_DATE_WRONG = {
    "cryptic-22236": ("2001-06-25", "2001-06-15",
                      "22,235 is Thu 14 June and 22,237 the Sat 16 June prize"),
    "cryptic-24003": ("2007-02-21", "2007-02-17",
                      ("24,002 is Fri 16 Feb and 24,004 Mon 19 Feb; fifteensquared "
                       "blogged it as a prize on Sat 24 Feb")),
    "cryptic-24662": ("2009-04-03", "2009-04-01",
                      ("24,661 is Tue 31 Mar and 24,663 Thu 2 Apr; its own "
                       "webPublicationDate is the evening of 31 Mar, and "
                       "fifteensquared blogged it on 1 Apr")),
    "cryptic-24744": ("2009-07-14", "2009-07-06",
                      ("a Rufus between the Sat 4 July prize and 24,745 on Tue "
                       "7 July; fifteensquared blogged it on Mon 6 July")),
    "cryptic-24755": ("2009-07-20", "2009-07-18",
                      ("24,754 is Fri 17 July and 24,756 Rufus's Mon 20 July; "
                       "fifteensquared blogged it a week later, as a prize")),
    "cryptic-24849": ("2009-11-06", "2009-11-05",
                      ("24,848 is Wed 4 Nov and 24,850 Fri 6 Nov; fifteensquared "
                       "blogged it on Thu 5 Nov")),
    "cryptic-24874": ("2009-12-09", "2009-12-04",
                      ("24,873 is Thu 3 Dec and 24,875 the Sat 5 Dec prize; "
                       "fifteensquared blogged it on Fri 4 Dec")),
    "cryptic-24936": ("2010-02-18", "2010-02-17",
                      ("24,935 is Tue 16 Feb and 24,937 Thu 18 Feb; fifteensquared "
                       "blogged it on Wed 17 Feb")),
    "cryptic-24939": ("2010-02-22", "2010-02-20",
                      ("24,938 is Fri 19 Feb and 24,940 Rufus's Mon 22 Feb; "
                       "fifteensquared blogged it as a prize on Fri 26 Feb")),
    "nation-259": ("1955-12-24", "1948-04-24",
                   ("its page prints the original issue as December 24, 1955, between "
                    "258's April 10, 1948 (Frank's twenty-sixth puzzle) and 260's "
                    "May 1, 1948, a Saturday a week and the Nation's numbers run weekly "
                    "(653 is Jan 1956): April 17 or 24, the printed 24th kept")),
    "quiptic-722": ("2013-09-09", "2013-09-16",
                    ("721 is Mon 9 Sept and 723 Mon 23 Sept; its own "
                     "webPublicationDate is the evening of 15 Sept")),
    "quiptic-780": ("2014-10-20", "2014-10-27",
                    ("779 is Mon 20 Oct and 782 Mon 10 Nov, one a week; "
                     "fifteensquared blogged 780 on 27 Oct and 781 on 3 Nov")),
    "quiptic-781": ("2014-10-27", "2014-11-03",
                    ("779 is Mon 20 Oct and 782 Mon 10 Nov, one a week; "
                     "fifteensquared blogged 780 on 27 Oct and 781 on 3 Nov")),
}


def correct_source_date(pid, when):
    """The day to file for `pid`, given the day `when` its page serves."""
    if pid not in SOURCE_DATE_WRONG or when is None:
        return when
    served, corrected, _why = SOURCE_DATE_WRONG[pid]
    if when.isoformat() != served:
        print(f"WARNING: SOURCE_DATE_WRONG {pid} is STALE: the page serves "
              f"{when}, not the {served} this table replaces with "
              f"{corrected} — leaving it as published, delete the key",
              file=sys.stderr)
        return when
    return date.fromisoformat(corrected)


def fits_sequence(series, number, when):
    """Does the day `when` sit where the puzzles held either side of `number` put it?

    Both neighbours must be on disk within ARCHIVE_GAP numbers, so a page far
    from the continuous run (cryptic 1,183) never qualifies. A series' first
    issue has nothing below it, so it qualifies when it predates every puzzle
    of the series we hold: Everyman No 1 (1946) was republished in 2023.
    """
    if number == series_meta.first_number(series):
        held = [series_meta.puzzle_day(read_puzzle_file(f)) for f in puzzle_files()
                if f.stem.startswith(f"{series}-")]
        held = [d for d in held if d]
        return bool(held) and when < min(held)
    def nearest(step):
        for k in range(1, ARCHIVE_GAP + 1):
            path = puzzle_path(series, number + step * k)
            if path.exists():
                return series_meta.puzzle_day(read_puzzle_file(path))
        return None
    below, above = nearest(-1), nearest(1)
    return (below is not None and above is not None
            and below - MISFILED <= when <= above + MISFILED)


def byline(data):
    """The setter the page names, or None. The 1970-71 archive pages credit
    profiles named "a", "s" and "q": a single letter is a placeholder for an
    anonymous setter, not a pseudonym."""
    name = ((data.get("creator") or {}).get("name") or "").strip()
    return name if len(name) > 1 else None


#: What convert() strips from the front of a clue, and what the schema's
#: clue.text pattern refuses there: the page's stray spaces, never a typeset one.
LEADING_SPACE = " \u00a0\t\n\r"

# A sentence of the page's note that is only a link: "Click here for a
# printable version of this crossword.", "For a printable version of this
# crossword, click here", and any sentence pointing "here" at annotated
# solutions or a printable/pdf copy. The link is not in the text, so on our
# page it is a promise of something that is not there. Anchored on a
# sentence's start, so "To see the clues please click here Method: Solve the
# clues ..." keeps its method. A note left with no word at all ("x") is none.
LINK_SENTENCE = re.compile(
    r"(?:^|(?<=[.!?a-z]))\s*(?:Click here|For an? (?:printable|pdf))\b[^.]*(?:\.|$)"
    r"|(?:^|(?<=[.!?)a-z]))\s*(?:(?:To see|For (?:the|an?)|An?)\b|(?=Annotated))[^.!?)]*"
    r"\b(?i:annotated|printable|pdf)\b[^.!?]*\bhere\b[^.!?]*(?:[.!?]|$)")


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


# Lights the SOURCE's data leaves out of the grid altogether, keyed by puzzle
# and by the number its own clue record carries: the record is served, the
# light (position, length, answer) is not. align_clue_records() puts it back
# so the record has a light to sit on.
SOURCE_LIGHT_MISSING = {
    ("cryptic-25949", "29-across"): (
        {"position": {"x": 6, "y": 13}, "length": 9, "solution": "GALLSTONE"},
        ("the page has no light for its own clue 29 (9); the nine cells at "
        "(6,13) are crossed by 19, 22, 15, 23 and 27 down, whose letters "
        "spell G?L?S?O?E")),
}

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


def merge_annotations(new_puzzle, old_puzzle):
    """Carry our own work across a re-fetch: annotations always, and a model's
    solved grid until the paper publishes its own.

    A prize puzzle can be solved here before its answers are out (see
    tools/apply_solution.py), and refresh_unsolved re-fetches it every night
    until they are. Without the carryover each of those nightly re-fetches
    would wipe the fill and the annotations written off it; with it, the day
    the official key appears it simply replaces the model's, the unofficial
    marker comes off, and the differences get printed — which is the only
    grading of a blind solve that ever happens automatically.

    Where the puzzle came from and who wrote the hints are carried by
    write_puzzle_file from the file it replaces."""
    # The hand-written note on a blank clue: it has no words for a model to
    # read, so its explanation can only come from a person. Carry it, or a
    # re-fetch silently drops the one sentence that makes that clue make sense.
    notes = {entry_id(e): e["clue"].get("missingNote") for e in old_puzzle.get("entries", [])}
    for e in new_puzzle["entries"]:
        if notes.get(entry_id(e)):
            e["clue"]["missingNote"] = notes[entry_id(e)]
    # A clue the puzzle's own device redacted stays redacted (its words are not in any copy).
    redacted = {entry_id(e) for e in old_puzzle.get("entries", []) if e["clue"].get("redacted")}
    for e in new_puzzle["entries"]:
        if entry_id(e) in redacted and not has_words(e["clue"].get("text") or ""):
            e["clue"] = {**{k: v for k, v in e["clue"].items() if k != "text"}, "missing": True, "redacted": True}

    carry_recovered_clues(new_puzzle, old_puzzle)

    # With the recovered clues back, an annotation crosses only to the same
    # words: a clue the paper corrected is re-annotated, not explained by notes
    # quoting the text it replaced. The fetched clues take the stored spelling of
    # a dash and an ellipsis first: an annotation quotes that spelling, its
    # offsets count it, and one carried onto the page's own " – " is dropped at
    # the write as quoting words the clue has not got.
    new_puzzle["entries"] = dashes.normalise(new_puzzle)["entries"]
    old = {entry_id(e): e for e in old_puzzle.get("entries", [])}
    for e in new_puzzle["entries"]:
        held = old.get(entry_id(e))
        if not held or clue_words(held["clue"].get("text", "")) != clue_words(e["clue"].get("text", "")):
            continue
        if held.get("annotation") is not None:
            e["annotation"] = held["annotation"]
        elif withheld_recorded(held):
            # Or the clue is bought again. An answer that changes ends the note (withheld_recorded).
            e[WITHHELD] = held[WITHHELD]

    # A waiver a solve filed (`digits`, `symbols`) and the preamble it stands on: no fetch states the flag,
    # and the kept fill is refused without it.
    for key in ("digits", "symbols"):
        if old_puzzle.get(key) and not puzzle_is_solved(new_puzzle):
            new_puzzle[key] = old_puzzle[key]
            new_puzzle["preamble"] = new_puzzle.get("preamble") or old_puzzle.get("preamble")

    was_model = "model" in provenance.solution_detail(old_puzzle)
    if not was_model:
        return None
    official = puzzle_is_solved(new_puzzle)
    if not official:
        # Paper still silent — keep the fill and stay flagged.
        for e in new_puzzle["entries"]:
            kept = old.get(entry_id(e)) or {}
            if not e.get("solution") and kept.get("solution"):
                e["solution"] = kept["solution"]
                if kept.get("alteration"):
                    e["alteration"] = kept["alteration"]
        new_puzzle["solutions"] = old_puzzle["solutions"]
        return None
    return grade_model_fill(new_puzzle, provenance.model_answers(old_puzzle), held=old_puzzle)


def carry_recovered_clues(new_puzzle, old_puzzle):
    """Keep clue text a re-fetch would replace with nothing.

    The Guardian's crossword data for its 2005-08 PRIZE puzzles carries the grid
    and the answers and no clue text at all — the clues were published as prose
    on the paper's old site, which the puzzle page still links to ("click here
    to see the clues"), and they were never folded back into the data. Fetching
    one therefore writes a grid with no puzzle in it, which is what
    tools/puzzle_integrity.py's "all N clues are blank" reports.

    That is not a routing mistake and cannot be fixed by asking for a different
    URL: /crosswords/cryptic/<n> 404s for every one of them, and
    /crosswords/prize/<n> — the right page, the one whose number and date match
    — is the page serving the blanks.

    So the recovery is by hand, off those linked pages, and this is what keeps
    it: an entry whose stored clue has words and whose freshly-fetched one does
    not keeps the stored one. Without it, one --refresh-unsolved or one
    re-fetch silently empties every recovered puzzle.

    The group travels with the clue for the same reason. It is not the paper's
    group — the paper sent none — it is the statement of which lights the
    recovered clue's enumeration counts, and a clue that keeps its count while
    losing its group contradicts itself at the next length check.
    """
    old = {entry_id(e): e for e in clued(old_puzzle.get("entries", []))}
    for e in new_puzzle["entries"]:
        was = old.get(entry_id(e))
        if not was or has_words(e["clue"].get("text", "")):
            continue
        clue = {**{k: v for k, v in e["clue"].items()
                   if k not in ("text", "enumeration", "italics", "missing")},
                **{k: v for k, v in was["clue"].items() if k in ("text", "enumeration", "italics")}}
        e["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
        e.pop("group", None)
        if was.get("group"):
            e["group"] = was["group"]


def grade_model_fill(puzzle, guessed, held=None):
    """Mark a model's fill against answers that have now been published.

    `puzzle` already holds the published answers; `guessed` maps each entry
    id being marked to what we filled it with before they were out
    (provenance.model_answers: a light the source printed, or one already
    graded, is not marked again). Returns the misses as (entry id, ours,
    theirs), which is the ONLY automatic grading a cold solve ever gets.

    A published answer can be the typo: where our stored annotation is an exact
    letter-level wordplay (answer_typo.blind_typos) that builds ours and not
    theirs, and no crossing holds theirs, it is filed as the publisher's
    misprint, not a miss, and the annotation stays. `held` is the puzzle as the
    model left it, for a vote that has already dropped the annotation.

    Every road to that moment grades here, so all grade the same way: the
    Guardian re-fetches a whole page and merges, Everyman
    (tools/fetch_observer.py) re-reads one hashed field, a Cyclops
    (tools/fetch_privateeye.py) gets fifteensquared's answers, and any other
    copy that arrives with answers, a solver's blog above all, is put to
    tools/cross_validate.py's vote (`all --model`)."""
    have = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
    wrong = [(eid, mine, have[eid]) for eid, mine in guessed.items()
             if eid in have and mine != have[eid]]
    import answer_typo
    _, wrong = answer_typo.blind_typos(puzzle, wrong, held)
    # An annotation explains how the clue yields the answer, so an annotation
    # written off a wrong answer is wrong all the way through — definition,
    # blocks, walkthrough. Drop it and let the queue write it again against
    # the real answer, rather than leaving a confident explanation of a word
    # that was never the answer.
    missed = {eid for eid, _, _ in wrong}
    for e in puzzle["entries"]:
        if entry_id(e) in missed:
            e.pop("annotation", None)
    record_misses(puzzle["id"], wrong, guessed)
    return wrong


def record_misses(pid, wrong, marked=None):
    """Write down which entries a grader blanked, for validate_annotations.py.

    Its check_every_clue_is_annotated errors on a missing annotation, because a
    blank is otherwise how an annotator escapes every other rule in the file.
    The blanks the graders make are the one kind it cannot choose: they are
    decided after the annotation run has ended, by comparing what the model
    derived against the published key.

    Lives here, beside grade_model_fill, because the blanking and the writing
    down of it have to happen together or the alert is a lie: a grader that
    blanks without recording leaves an unexplained blank in a published puzzle.

    Each light `marked` (every light of the puzzle when None) is rewritten
    rather than merged into, so a later pass that gets the clue right clears
    the exemption instead of leaving it standing for ever, while the misses of
    lights an earlier grade marked and this one did not stand.
    """
    path = ROOT / "tools" / "data" / "blind_misses.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    # Filing units run at once (a read that takes a print over a model's solve grades here): the file is read, changed and
    # replaced whole under a lock file, as reprints._edit_pending does its list.
    import fcntl  # POSIX only: the desktop imports this module too
    with open(path.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        kept = {eid: mine for eid, mine in (data.get(pid) or {}).items()
                if marked is not None and eid not in marked}
        kept.update({eid: mine for eid, mine, _theirs in wrong})
        if kept:
            data[pid] = kept
        else:
            data.pop(pid, None)
        from json_merge import dump_lines
        tmp = path.with_suffix(".tmp")
        tmp.write_text(dump_lines(data), encoding="utf-8")
        tmp.replace(path)


def print_grade(puzzle, graded, marked=None, against="the published answers"):
    """The grade, on stdout, in the shape tools/daily_update.sh alerts on:
    out of the `marked` lights (every light when None), against `against`.

    It greps for BLIND SOLVE GRADED, so this wording is load-bearing: a grade
    that only reaches .update.log is a measurement nobody reads."""
    total = len(puzzle["entries"]) if marked is None else len(marked)
    print(f"BLIND SOLVE GRADED {puzzle['id']}: {total - len(graded)}/{total} correct "
          f"against {against}")
    for eid, mine, theirs in graded:
        print(f"  miss {eid}: model said {mine}, answer is {theirs}")


def puzzle_is_annotated(puzzle):
    """Every clue that CAN be annotated has been. A linked answer's
    continuation is annotated by its leader's annotation.

    A clue the paper published with no words in it is not a gap in this site's
    work and never will be: there is nothing to explain, and no annotator,
    model or human, can write a ladder for it. Counting one against its puzzle
    marks that puzzle permanently un-annotated, which buys a full annotation
    run on it every night, for ever, to solve the clues that were already done.
    """
    return not unannotated_clues(puzzle)


def puzzle_is_solved(puzzle):
    """Every light, and every clue entered off the grid, has its answer: the index's hasSolutions, and what
    /progress/ counts as solved (tools/progress_record.py reads it too)."""
    return (all(e.get("solution") for e in puzzle["entries"])
            and all(item.get("solution") for _, item in groups.off_grid(puzzle)))


def clues_by_id(puzzle):
    """[(clue id, entry)] for every clue a hint is written for: each light that is not a
    continuation (its leader's hint covers it), then every further clue a shared head
    starts (alsoLeads, id groups.clue_id, read as its light's own by groups.item_entry; a
    light read as a continuation still has its own items), then each clue entered off the grid."""
    continuations = groups.leader_of(puzzle["entries"])
    return ([(entry_id(e), e) for e in puzzle["entries"] if not continuations or entry_id(e) not in continuations]
            + [(groups.clue_id(e, k), groups.item_entry(e, k))
               for e in puzzle["entries"] for k in range(len(e.get("alsoLeads") or []))]
            + [(cid, groups.as_entry(puzzle, cid)) for cid, _ in groups.off_grid(puzzle)])


def unannotated(puzzle, every=False):
    """[(clue id, entry)] for the clues of clues_by_id with no annotation, the ones a run can
    be asked to write: a clue the paper printed no words for is not owed one, and a clue
    withheld on purpose (withheld_stands) is not waiting, since the run that met it shipped
    the rest of the puzzle round it and a nightly retry of the same text would meet the same
    wall. `every` lists the wordless and the withheld too, for a reader that sorts them itself."""
    pairs = clues_by_id(puzzle)
    on_grid = [e for _, e in pairs if e.get("direction") != groups.OFF_GRID]
    readable = {id(e) for e in clued(on_grid)}
    return [(cid, e) for cid, e in pairs if not e.get("annotation")
            and (every or e.get("direction") == groups.OFF_GRID
                 or (id(e) in readable and not withheld_stands(e)))]


def unannotated_clues(puzzle):
    """The clues puzzle_is_annotated is still waiting on (unannotated)."""
    return [e for _, e in unannotated(puzzle)]


#: An entry's record of a clue its annotation run could not annotate honestly:
#: {"why": the run's reason, "clue": the clue text it read}.
WITHHELD = "annotationWithheld"
#: Optional key of that record: why the clue is due again though its text is unchanged.
RECHECK = "recheck"
#: The `recheck` reason a write gives when it files or changes the puzzle's preamble.
RECHECK_PREAMBLE = "the puzzle's preamble was filed or changed"


def withheld_note(why, entry):
    """The annotationWithheld record for `entry`: the reason, the clue text and, when the
    entry has one, the answer it was withheld against (a note argued against an answer
    since corrected must not keep the clue from its hint: withheld_stands)."""
    note = {"why": why, "clue": entry["clue"].get("text", "")}
    if entry.get("solution"):
        note["answer"] = entry["solution"]
    return note


def withheld_recorded(entry):
    """Whether `entry` carries a withheld record written against the clue text and answer it
    holds now, a `recheck` mark or not. What a reader that only asks "is there a reason on file"
    wants (the validator, the loss check, a bare null that must not drop the record)."""
    held = entry.get(WITHHELD)
    return (isinstance(held, dict) and "annotation" not in entry
            and held.get("clue") == entry["clue"].get("text", "")
            and held.get("answer", entry.get("solution")) == entry.get("solution"))


def blank_lights_asked_again(puzzle):
    """Whether a solve may be asked for the puzzle's blank lights. A light a model's solve left
    blank whose clue is withheld (its definition sits mid-clue) is not asked for again: a retry
    meets the same wall and withdraws the hints of every other clue; the puzzle is hinted round
    it. withheld_recorded is the one test of a withheld clue (a `recheck` mark is still one: the
    solve is not the thing asked for again). Here, not in the planner: a puzzle's write asks it
    (recheck_for_preamble), and the planner's imports must not come with every write."""
    blank = [e for e in puzzle["entries"] if not e.get("solution")]
    if blank and provenance.model_partial(puzzle) and all(withheld_recorded(e) for e in blank):
        return False
    return bool(blank)


def withheld_stands(entry):
    """Whether `entry` is withheld and its clue still reads as it did when the
    run withheld it. A clue cut short in the OCR, mended since (a re-read, a
    source_clue_wrong row), is due again; so is any clue whose text moved, and
    any whose answer is no longer the one the note was written against (a note
    with no recorded answer stands on the clue text alone). So is a clue whose
    note carries `recheck` (tools/recheck_withheld.py: new evidence, such as the page
    scan, is worth one more look): the run that withholds it again writes a fresh note
    without the key, so each clue is bought once."""
    return withheld_recorded(entry) and not entry[WITHHELD].get(RECHECK)


def withheld_clues(puzzle):
    """{entry id: why} for every withheld clue whose record still matches (withheld_recorded:
    one marked `recheck` is due again but still has its reason on file).

    One per clue rather than one per puzzle, because the alternative was the
    puzzle: until 11-04 a run that met one clue it could not annotate honestly
    (a clue cut short in the copy we hold, or a word doing two jobs that the
    wordplay grammar refuses) withdrew the whole puzzle, and 46 puzzles that
    day lost the hints for every other clue over one or two. The reason is kept
    on the entry so the clue can be fixed or retried later; the app does not
    read it."""
    return {cid: e[WITHHELD].get("why", "") for cid, e in clues_by_id(puzzle) if withheld_recorded(e)}


def clue_coverage(puzzle):
    """How many of a puzzle's entries a solver can read, out of how many there are.

    A count and not a flag. "Has clues" collapses two cases that want opposite
    answers: a puzzle missing one clue of 28 is still a solvable grid, and one
    missing all 28 is a picture of a lattice. Only the ratio separates them, so
    the ratio is what the index carries and each reader picks its own line.

    Readable is clued(), the same test puzzle_is_annotated excuses.

    A one-character clue counts as present, because it is one: ")" is the whole
    of CLOSE BRACKETS and a line of morse the whole of MORSE. What stays
    uncounted is an entry the paper printed nothing for. Even so, a reader
    deciding anything off this wants a ratio with room in it rather than a line
    at one missing entry — a setter who prints a blank clue on purpose leaves a
    grid that is still entirely solvable.
    """
    return {"present": len(clued(puzzle["entries"])),
            "total": len(puzzle["entries"])}


def cold_solvable(row):
    """Whether a model may solve an index row's puzzle cold: its answer key is
    not a blog's write-up (`writeupKeyed`, provenance.writeup_keyed: a blank
    there is a parser miss, and apply_solution.py refuses the fill), and it can
    read the clues of a majority of the entries (a row without `clues` has
    them all).

    A majority, not "any clue at all": unclued entries come out of the
    crossings, and apply_solution.py's crossing check cannot tell an invented
    fill that happens to interlock from a solved one. A gap or two the rest of
    the grid pins down is fine; past that the model is writing the puzzle."""
    if row.get("writeupKeyed"):
        return False
    coverage = row.get("clues")
    return not coverage or coverage["present"] * 2 > coverage["total"]


def corpus_row(path):
    """What the corpus counts need from one puzzle: (series, annotated,
    blog, clues, annotated clues). The same reads as index_row() with none of its
    writes -- no shim, no hash, no difficulty -- so counting the corpus does not
    rebuild it."""
    p = read_puzzle_view(path)
    missing = len(unannotated_clues(p))
    blog = bool(missing) and has_blog_hints(with_blog_facts(p))
    entries = p.get("entries", [])
    return (p["series"], not missing, blog, len(entries),
            sum(1 for e in entries if e.get("annotation")))


def index_row(path):
    """Write the puzzle's shim and return its row of the index, all but the
    difficulty, which reindex() adds from the corpus-wide ratings. One read of
    the file does both: the row hashes the shim bytes just written."""
    import puzzle_integrity  # lazy: it imports this module
    p = read_puzzle_view(path)
    shim, text = shim_path(path), shim_text(path, p)
    data = text.encode("utf-8")
    # Most edits to this code change few shims, and in CI, where the disk is still taking the checkout, to write one waits
    # some 10 ms for it, twice what making the row takes. One that is the same already is only given the new time.
    if shim.exists() and shim.read_bytes() == data:
        os.utime(shim)
    else:
        shim.write_bytes(data)
    missing = len(unannotated_clues(p))
    annotated = not missing
    browser = with_blog_facts(p)
    blog = browser["blog"]["name"] if not annotated and has_blog_hints(browser) else None
    coverage = clue_coverage(p)
    return {
        "id": p["id"],
        "number": p["number"],
        "series": p["series"],
        "name": p["name"],
        **({"setter": p["setter"]} if "setter" in p else {}),
        # As in the file: `date` (YYYY-MM-DD) for a paper, `year` for a book.
        **{k: p[k] for k in ("date", "year") if k in p},
        # The generated shim, because that is what app.js injects — the
        # .json beside it is the source the shim was built from.
        "file": shim.name,
        # What a puzzle page is made from (build_seo_pages.page_key): the view
        # of the puzzle with its blog's facts, hashed. The page cache keys on
        # this instead of the solver's code, so a solver commit re-renders the
        # pages whose view it changed; likewise what the page says of answers that
        # are ours (provenance.unverified). Build-only: index_idx leaves it out.
        "pageView": view_hash([browser, provenance.unverified(browser)]),
        # Annotated clues per clue family (tools/clue_types.py family_hits),
        # written only where there are any. Build-only: write_index sums the
        # rows into each family's `n` in the index's clueTypes.
        **({"famHits": hits} if (hits := clue_types.family_hits(p)) else {}),
        # content hash → app.js appends it as ?v= so browsers never serve a
        # stale puzzle after a re-annotation (see docs/APP.md, cache busting)
        "v": hashlib.md5(text.encode("utf-8")).hexdigest()[:8],
        "annotated": annotated,
        # Written only on a puzzle that has hints and lacks some, most often
        # because a data fix cleared the clues it changed: how many it lacks.
        # The annotation queues take these first, since a run annotates only
        # the missing clues (tools/annotate_check.py to_write) and is cheap.
        **({"unannotated": missing}
           if missing and any("annotation" in e for e in p["entries"]) else {}),
        # Written only where some clue's hints are read off a blog's
        # write-up (has_blog_hints) and the puzzle is not all ours: the
        # blog's name, which it is badged "hints via" instead of "answers
        # only". Per puzzle, because nothing ties a series to one blog.
        **({"blog": blog} if blog else {}),
        "hasSolutions": (solved := puzzle_is_solved(p)),
        # Written only where a light is blank and the answer key is a blog's
        # write-up (provenance.writeup_keyed): the solve queues never offer it
        # (cold_solvable), since no model fill of it can be written.
        **({"writeupKeyed": True} if not solved and provenance.writeup_keyed(p) else {}),
        # Written only on a partial blog key (provenance.partial_lights): how
        # many lights the blog left out. The rest are answered, so the queues
        # treat the row as answered (prereset_plan.cold_row) and the solve
        # fills only these.
        **({"partial": n} if not solved and (n := len(provenance.partial_lights(p))) else {}),
        # A model's solve that left lights blank (provenance.model_partial): the solve is offered
        # once more for those lights (cold_solvable; the solve ledger stops a second try on the same
        # inputs), and the puzzle is hinted round them either way (prereset_plan.backlog).
        **({"modelPartial": True} if not solved and provenance.model_partial(p) else {}),
        # Written only where the puzzle needs a preamble it does not hold
        # (puzzle_integrity.awaits_preamble): the annotation pickers leave it out.
        **({"awaitsPreamble": True} if puzzle_integrity.awaits_preamble(p) else {}),
        # Written only on a numerical puzzle (`numeric: true`, every answer
        # digits): the annotation pickers leave it out, since wordplay reads an
        # answer as A-Z only (wordplay.letters), so no hint can be checked.
        **({"numeric": True} if p.get("numeric") is True else {}),
        # Clue coverage, written ONLY where some clue is unreadable: absent
        # means every entry carries a clue, which is nearly every puzzle. The
        # browser downloads all of index.js, so a field that would say "28 of
        # 28" on every row is weight on every first load to state the default.
        # Readers take the absence as full coverage; the puzzles with a gap
        # say so by name.
        **({"clues": coverage} if coverage["present"] < coverage["total"] else {}),
        # True where the grid was solved here by a model. The site says so
        # wherever it shows those answers: a learner checking their grid is
        # entitled to know whose answer they lost to. A blog's write-up
        # (timesforthetimes, fifteensquared) is a published solve that
        # anyone can look up, so it is not ours and is not badged.
        # False, True, or "prize" / "few" where the badge words it differently
        # (provenance.index_kind); the other counts reach the puzzle page by its shim.
        "solutionsUnofficial": provenance.index_kind(p),
        # What is unusual about the puzzle (tools/puzzle_tags.py), written only
        # where something is, like `clues`. reindex() adds "big-grid", which
        # needs the whole series, from `area`, and drops `area`.
        **({"tags": tags} if (tags := puzzle_tags.tags(p)) else {}),
        "area": puzzle_tags.grid_area(p),
        # Written only for a puzzle whose clues have no wordplay
        # (tools/puzzle_style.py): the app notes it and drops the cryptic rungs.
        **({"style": style} if (style := puzzle_style.style(p)) else {}),
        # The papers that printed this puzzle again under their own numbers;
        # reindex() turns each into a `reprints` row and drops this.
        "reprintedIn": p.get("source", {}).get("reprintedIn", []),
    }


def view_hash(view):
    """A short hash of what a puzzle page is made from (build-only `pageView`)."""
    return hashlib.sha256(json.dumps(view, sort_keys=True, ensure_ascii=False, default=str)
                          .encode("utf-8", "surrogateescape")).hexdigest()[:16]


def index_row_deps(path, row):
    """What index_row() read or wrote besides the puzzle file
    (tools/row_cache.py): the puzzle's blog facts, whether a blog found a
    nina in it, and the shim on disk, so a deleted or overwritten shim is
    written again. The shim's hash comes off tools/shim_record.py, which
    reads only the shims whose stat moved. And the puzzle's rows of the repair queue
    (shape_queue.hidden reads them): a folder of shards is no keyed data file, so a
    queue change re-makes only the rows of the puzzles it touched.

    For a puzzle the queue lists, also the key of the code and data that decide whether
    a listed clue is still flagged (row_cache.verdict_code): that code is not in the row's
    code key (row_cache.VERDICTS), so a rule edit re-makes these rows and no others.

    And the puzzle's rows of SOURCE_ANSWER_WRONG (provenance.key_corrected reads them), a
    folder of shards too.

    And the clues of it that solvers picked (solver_pick.picks): a table with new puzzles in it every day,
    so it is not in the rows' key either (row_cache.VERDICTS)."""
    import row_cache
    import shape_queue
    listed = shape_queue.listed_ids(row["id"])
    return (sidecar_blob(path), row["id"] in puzzle_tags.blogged_ninas(), shim_record.md5(shim_path(path)),
            answer_rows(row["id"]), listed, sorted(solver_pick.picks(row["id"])),
            row_cache.verdict_code() if listed else None)


def index_deps_now():
    """index_row_deps() for a pass over the corpus: the same answers, from the sidecars' folders, the
    repair queue, the answer table and the shims' record read once (tests/test_row_cache.py)."""
    import blog_store
    import row_cache
    import shape_queue
    ninas, listed_by, kept_by = puzzle_tags.blogged_ninas(), shape_queue._listed_by_puzzle(), shape_queue._kept_by_puzzle()
    answer_rows("")
    answers, shim_md5 = _ANSWER_ROWS["by"], shim_record.reader()
    rels = puzzle_paths.relatives((), puzzle_paths.PUZZLE_DIR.parent)
    lead = puzzle_paths.PUZZLE_DIR.name + "/"
    there = _sidecars_there()

    def deps(path, row):
        rel, name = rels.get(path), os.fspath(path)
        if not rel or not rel.startswith(lead) or not name.endswith(".json"):
            return index_row_deps(path, row)
        pid, stem = row["id"], rel[rel.rindex("/") + 1:-len(".json")]
        side = None
        if name[:-len(".json")] + blog_store.SUFFIX in there:
            side = _SIDECAR_BLOBS.get(rel[:-len(".json")] + blog_store.SUFFIX) or sidecar_blob(path)
        listed = shape_queue._with_kept(pid, listed_by, kept_by)
        return (side, pid in ninas, shim_md5(f"{stem}.js"), answers.get(pid, []), listed,
                sorted(solver_pick.picks(pid)), row_cache.verdict_code() if listed else None)
    return deps


def _sidecars_there():
    """The path of every sidecar on disk, as text (tools/light_index.py lists them off git)."""
    import blog_store
    return {e.path for folder in {os.path.dirname(f) for f in puzzle_files()}
            for e in os.scandir(folder) if e.name.endswith(blog_store.SUFFIX)}


def answer_rows(pid):
    """SOURCE_ANSWER_WRONG's rows of puzzle `pid`, sorted: [(entry id, row)]. The table is grouped by puzzle
    once per size of it, since index_row_deps asks for every puzzle of the corpus."""
    rows = SOURCE_ANSWER_WRONG
    n = len(rows)
    if _ANSWER_ROWS.get("n") != n:
        by = {}
        for (p, eid), row in sorted(rows.items()):
            by.setdefault(p, []).append((eid, row))
        _ANSWER_ROWS.update(n=n, by=by)
    return _ANSWER_ROWS["by"].get(pid, [])


_ANSWER_ROWS = {}


#: A map over more puzzle files than this lists the sidecars' blob ids off
#: git (sidecar_blob) rather than reading each: the listing is a fixed ~1s.
SIDECAR_LISTING_MIN = 2000


def index_rows(paths, **kw):
    """row_cache.cached_map() of index_row over `paths` (kw: its other
    options), with the sidecars' blob ids listed for it when there are many,
    then the shim hashes it took kept for the next run (shim_record.save),
    raise or not."""
    import row_cache
    import shape_queue
    paths = list(paths)
    if len(paths) > SIDECAR_LISTING_MIN:
        _SIDECAR_BLOBS.update(_clean_sidecar_blobs())
    try:
        with shape_queue.steady():
            return row_cache.cached_map("fetch_puzzle", index_row, paths,
                                        roots={"index_row_deps"}, deps=index_row_deps,
                                        deps_now=index_deps_now, **kw)
    finally:
        _SIDECAR_BLOBS.clear()
        shim_record.save()


#: {sidecar path under the repo: git blob id} of each tracked sidecar git
#: calls unmodified, held only while index_rows() runs.
_SIDECAR_BLOBS = {}


def _clean_sidecar_blobs():
    """{path under the repo: git blob id} of every tracked blog-facts sidecar
    git's own stat check (`ls-files -m`) calls unmodified; {} outside a git
    checkout."""
    import puzzle_integrity  # lazy: it imports this module
    import blog_store
    spec = f"{puzzle_paths.PUZZLE_DIR.name}/*{blog_store.SUFFIX}"
    try:
        listed = puzzle_integrity._git("ls-files", "-s", "-z", "--", spec)
        dirty = set(puzzle_integrity._git("ls-files", "-m", "-z", "--", spec))
    except (OSError, subprocess.CalledProcessError):
        return {}
    out = {}
    for rec in listed:
        meta, name = rec.split("\t", 1)
        _mode, blob, stage = meta.split()
        if stage == "0" and name not in dirty:
            out[name] = blob
    return out


def sidecar_blob(path):
    """The git blob id of the blog-facts sidecar beside the puzzle file `path`
    (the one blog_store.row_for reads), None with none. A tracked sidecar git
    calls unmodified gives its index entry's id, which names its exact bytes
    (git re-reads a file whose stat moved, or one written in the second its
    index was); a dirty, untracked or unlisted one is read and hashed as git
    hashes a blob, so the same bytes give the same id either way."""
    import blog_store
    side = blog_store.sidecar_of(path)
    if _SIDECAR_BLOBS:
        hit = _SIDECAR_BLOBS.get(puzzle_paths.relative(side, puzzle_paths.PUZZLE_DIR.parent))
        if hit:
            return hit
    try:
        data = side.read_bytes()
    except FileNotFoundError:
        return None
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def reprint_name(series, number):
    """"Globe and Mail cryptic crossword No 3,146": the name the reprinting
    paper printed over the puzzle, in the shape its own feed's names take."""
    pub, kind = series_meta.publisher(series), series_meta.kind(series)
    lead = pub if kind.lower() == pub.lower() else f"{pub} {kind.lower()}"
    return f"{lead} crossword {series_meta.display_number(series, number)}"


def reprint_rows(puzzles, renamed=None):
    """One row per paper that reprinted a puzzle, newest reprint first, taking
    each row's `reprintedIn` off it.

    The corpus holds the original only; a reprint row names the reprinting
    paper's own number and date and points at the original by id, so the paper
    stays listed while every link to it opens the one copy.

    A puzzle of a series that carries reprints (a book, the Globe and Mail,
    the Canberra Times) renamed to the puzzle it reprints (renamed, the
    {old id: new id} of tools/data/renamed_ids.json) is such a row too, at its
    old id, so its series still lists it at its own number."""
    rows = []
    for p in puzzles:
        for r in p.pop("reprintedIn"):
            rows.append({"id": series_meta.puzzle_id(r["series"], r["number"]),
                         "series": r["series"], "number": r["number"],
                         "date": r["date"],
                         "name": reprint_name(r["series"], r["number"]),
                         "reprintOf": p["id"], "originalDate": p.get("date")})
    rows += renamed_reprint_rows(puzzles, renamed or {}, {r["id"] for r in rows})
    rows.sort(key=lambda r: (series_meta.puzzle_day(r) or date.min, r["number"]), reverse=True)
    return rows


def renamed_reprint_rows(puzzles, renamed, taken):
    """A reprint row at each old id renamed to the puzzle of another series it
    reprints (renamed_ids.reprinted_in), shaped as its series' other reprint
    rows: a book's with the book's `year` and its name for the puzzle, a
    paper's with reprint_name and the print date its number names (Canberra);
    a paper whose number names no date (the Globe and Mail, whose date only
    its source.reprintedIn holds) gets the row undated. An old id in `taken`,
    already a row off a reprintedIn, gets none."""
    import renamed_ids
    by_id = {p["id"]: p for p in puzzles}
    rows = []
    for old, now in sorted(renamed_ids.reprinted_in(renamed, by_id.keys()).items()):
        if old in taken:
            continue
        series, number = series_meta.parse_id(old)
        if series_meta.is_book(series):
            when = {"year": series_meta.published(series, number)}
            name = series_meta.puzzle_name(series, number)
        else:
            day = series_meta.number_date(series, number)
            when = {"date": day.isoformat()} if day else {}
            name = reprint_name(series, number)
        rows.append({"id": old, "series": series, "number": number, **when, "name": name,
                     "reprintOf": now, "originalDate": by_id[now].get("date")})
    return rows


#: A local rebuild that finds more missing index rows than this is a cold
#: rebuild (~63k rows, ~2000 CPU-s), not a tick: it stops unless allowed.
FULL_SCAN_MISSES = 5000
FULL_SCAN_ADVICE = (
    "A full rebuild of the puzzle index costs ~2000 CPU-s. Use one of:\n"
    "  tools/low_cpu.sh python3 tools/fetch_puzzle.py --reindex-from-deploy   (the live CI index + what changed)\n"
    "  python3 tools/fetch_puzzle.py --reindex-changed                        (only files newer than the index)\n"
    "Only if a full local scan is really wanted: CT_ALLOW_FULL_REINDEX=1 (or --force-full).")


def full_reindex_allowed():
    """CI (free minutes) and an explicit CT_ALLOW_FULL_REINDEX=1 may rebuild every row."""
    return bool(os.environ.get("GITHUB_ACTIONS") or os.environ.get("CT_ALLOW_FULL_REINDEX"))


def plain_reindex_allowed():
    """May a plain --reindex start? CT_ALLOW_PLAIN_REINDEX=1 permits the command
    but keeps the miss guard (a cold row cache still stops it); only
    full_reindex_allowed() skips the guard."""
    return full_reindex_allowed() or bool(os.environ.get("CT_ALLOW_PLAIN_REINDEX"))


def reindex():
    """_reindex(), with the corpus listed once for its three maps, and the cycle collector off: every row
    lives until the index is written, and each full collection walked them all."""
    import row_cache
    with puzzle_paths.holding(), row_cache._collector_off():
        return _reindex()


#: The command that ends once the browser's puzzle files (the shims) are in puzzles/, set where they are still
#: being unpacked when the reindex starts (tools/ci_corpus_index.sh). Only the index's own rows read or write a
#: shim, so the view digests are done before it is asked, and the ratings, which need no shim and no row of the
#: index, are made in a process of their own beside the wait and the rows.
SHIMS_WAIT = "CT_SHIMS_WAIT"
#: A file to make once the index is written, for a page build started beside this run (build_seo_pages.INDEX_WAIT).
INDEX_READY = "CT_INDEX_READY"
#: "module.function"s, spaces between, to call with the index, each in a process of its own, while it is written: CI's
#: prune_shims.prune_named, and the smoke job's build_seo_pages.write_home. Named by the caller, not here: every queue
#: and scan unit loads what this module may import, and none of them builds a page.
INDEX_BESIDE = "CT_INDEX_BESIDE"


def _beside(named, index):
    import importlib
    module, _, name = named.rpartition(".")
    getattr(importlib.import_module(module), name)(index)


def _views_first():
    """The corpus listing and every view's digest, which the ratings and the index's rows both start from:
    read before the two part, so neither makes them again (puzzle_paths.snapshot)."""
    import puzzle_integrity
    import view_digest
    view_digest.digests(puzzle_files(), puzzle_integrity.listing())


def _badges():
    """_scores(), each rating cut to what a row of the index says of it."""
    ratings, snitch = _scores()
    return {pid: _badge(r) for pid, r in ratings.items()}, snitch


def _badge(rating):
    return {k: rating[k] for k in ("band", "index", "percentile", "basis")}


def _scores(scoped=False):
    """(every puzzle's rating, the SNITCH ranges a badge quotes); ({}, {}) for a scoped index or when they cannot be had."""
    try:
        if scoped:
            raise RuntimeError("scoped index")
        from difficulty import all_scores, snitch_ranges
        ratings = all_scores()
        # The NITCH each band's SNITCH-rated Times puzzles typically got,
        # which a Times badge quotes; recomputed from the ratings every time.
        return ratings, snitch_ranges(ratings)
    except Exception as err:  # any raise: the index is written without ratings, never not at all
        print(f"difficulty scoring skipped: {type(err).__name__}: {err}")
        return {}, {}


def _reindex():
    """Rebuild puzzles/index.json and puzzles/idx/ from the puzzle files on disk.

    Both are generated and untracked, so this is the one entry point: every
    local tool rebuilds through it before reading the index, rather than each
    remembering to. `--reindex` on the command line is this function, and
    tools/reindex.js is the same call for the node harnesses."""
    # Difficulty needs every puzzle at once (each rating is relative to the
    # others), so it is scored in one pass here rather than per-file. It stays
    # optional so that a checkout missing any of its data still gets a working
    # index, with the ratings left off rather than the whole file unwritten.
    # CT_REINDEX_IDS (comma-separated puzzle ids, set by tools/reindex.js
    # scoped()) indexes just those puzzles: a tool that boots the app on a few
    # puzzles need not pay for 57k. Ratings are relative to the whole corpus, so
    # a scoped index carries none.
    only = {i for i in os.environ.get("CT_REINDEX_IDS", "").split(",") if i}
    _phase("start")
    import parallel
    import row_cache
    scored = None
    if os.environ.get(SHIMS_WAIT) and not only:
        _views_first()
        _phase("view digests, before the shims")
        scored = parallel.aside(_badges)
        subprocess.run(os.environ[SHIMS_WAIT], shell=True, check=True, stdout=sys.stderr)
        _phase("waiting for the shims")
    if only:
        puzzles = [index_row(f) for f in puzzle_files() if f.stem in only]
    else:
        # The rows first, so the miss guard stops a local cold rebuild before
        # the (also expensive) corpus-wide scoring starts.
        try:
            puzzles = index_rows(puzzle_files(),
                                 max_miss=None if full_reindex_allowed() else FULL_SCAN_MISSES)
        except row_cache.TooManyMisses as err:
            raise SystemExit(f"refusing a local full scan: {err}.\n{FULL_SCAN_ADVICE}")
    _phase("rows")
    big = puzzle_tags.big_grids([(row["id"], row["series"], row.pop("area")) for row in puzzles])
    import renamed_ids
    reprints = reprint_rows(puzzles, renamed_ids.read())
    for row in puzzles:
        if row["id"] in big:
            row["tags"] = [k for k in puzzle_tags.TAGS if k in row.get("tags", []) or k == "big-grid"]
    if not only:
        stamp_annotated(puzzles, _deployed_index())
    joy = enjoyment.ratings()
    for row in puzzles:
        row["difficulty"] = None   # its place in the row; what it is comes below
        # What solvers said of it; no key where they said too little.
        if row["id"] in joy:
            row["joy"] = joy[row["id"]]
    mark_setter_fans(puzzles, joy)
    # Newest first BY DATE, not by number. The series' sequences are unrelated —
    # quiptic 1,393 and cryptic 30,073 came out the same week — and sorting on the number would bury every quiptic below every cryptic
    # forever. Ties (a Monday publishes both) put the cryptic first, so the daily
    # cryptic stays the puzzle the site opens on.
    puzzles.sort(key=lambda p: (series_meta.puzzle_day(p) or date.min,
                                p["series"] == "cryptic", p["number"]),
                 reverse=True)
    # Which paper each series belongs to, carried here rather than looked up.
    # sync/worker.js has to name the paper in a push notification — "Cryptic
    # crossword No 30,106" never says Guardian — and a Worker cannot import
    # tools/series.py or app.js. One line per series in the file it already
    # fetches beats a second table of papers that would go stale.
    #
    # A book series answers "", because one shelf reprints a dozen papers and
    # there is no one answer. That is not a hole: every book puzzle's own name
    # opens with the paper that printed it ("Guardian cryptic crossword,
    # Penguin book 5 No 18"), so CTNotify.title() has nothing to add and adds
    # nothing.
    unlisted = [dict(p, unlisted=True) for p in puzzles if series_meta.unlisted(p["series"])]
    puzzles = [p for p in puzzles if not series_meta.unlisted(p["series"])]
    _phase("tags, reprints, order")
    # Asked for only here: they are made beside all of the above, and end after it.
    ratings, snitch = scored() if scored else _scores(scoped=bool(only))
    for row in puzzles + unlisted:
        rating = ratings.get(row["id"])
        # Absent for puzzles with too little to go on — an unrated puzzle
        # shows no badge rather than a made-up one.
        row["difficulty"] = rating and _badge(rating)
    _phase("difficulty, or the wait for it")
    # A reprint series is listed by its `reprints` rows alone, and is a paper
    # in the picker all the same.
    papers = {s: series_meta.publisher(s)
              for s in sorted({p["series"] for p in puzzles + reprints})}
    # The picker's heading for each series, beside `papers` rather than in it:
    # `papers` names the paper in a notification title, and "Times" is not the
    # Sunday Times' name.
    groups = {s: series_meta.group(s) for s in papers}
    # The browser's half of tools/data/books.json, for the same reason and by
    # the same route: app.js has to print "Penguin book 5 No 18" beside a
    # stored number and cannot read a file under tools/. Written from the
    # registry on every reindex, so the shelf is named in one place and
    # mirrored nowhere.
    books = {str(i): {k: r[k] for k in ("shelf", "volume", "was") if k in r}
             for i, r in sorted(series_meta.BOOKS.items())}
    # The series whose number is a print date (numberIsDate), each with its
    # row name ("Canberra Times"): app.js prints the day in the date
    # column and this in the title slot, as hub_row() does, and cannot read
    # series.py.
    dated = series_meta.date_numbered()
    # The series once date-numbered, each with the last day whose puzzle also
    # answers to <series>-YYYYMMDD: app.js legacyIds() mirrors
    # series.legacy_ids() off it, so a saved grid or link keeps resolving.
    date_ids = {s: series_meta.meta(s)["dateIdsUntil"] for s in sorted(series_meta.SERIES)
                if "dateIdsUntil" in series_meta.meta(s)}
    # The clue types, their families and blurbs: app.js names and explains a
    # type from this and has no table of its own.
    index = {"latest": puzzles[0]["id"] if puzzles else None,
             "papers": papers, "groups": groups, "books": books, "dateNumbered": dated,
             "dateIdsUntil": date_ids,
             "formerIds": {s: series_meta.meta(s)["formerIds"] for s in sorted(series_meta.SERIES)
                           if "formerIds" in series_meta.meta(s)},
             # Each setter who has a page (tools/setters.py), by the name the
             # files spell, with its /setters/<slug>/: open.js links the
             # name under the puzzle's title from it.
             "setterPages": setters.table(puzzles),
             "tags": puzzle_tags.TAGS,
             "snitchRanges": snitch, "puzzles": puzzles, "reprints": reprints,
             "unlisted": unlisted}
    if not only:
        index["build"] = index_build()
    _phase("the tables beside the rows")
    beside = [parallel.aside(_beside, named, index) for named in os.environ.get(INDEX_BESIDE, "").split()]
    write_index(index)
    for wait in beside:
        wait()
    if not only:  # every row made or reused with the shim it hashed: none left unchecked
        (puzzle_paths.PUZZLE_DIR / LAZY_SHIMS).unlink(missing_ok=True)
    if os.environ.get(INDEX_READY):
        Path(os.environ[INDEX_READY]).touch()
    _phase("write")
    return index


_PHASE = [None]


def _phase(what):
    """reindex()'s seconds since the last phase, on stderr, when
    row_cache.TIMES_ENV is set (the deploy sets it)."""
    import row_cache
    now = time.monotonic()
    if os.environ.get(row_cache.TIMES_ENV) and _PHASE[0] is not None:
        print(f"reindex: {what} {now - _PHASE[0]:.1f}s", file=sys.stderr, flush=True)
    _PHASE[0] = now


#: The worker's config, where the live site's address is written once (SITE).
WRANGLER_TOML = Path(__file__).resolve().parent.parent / "sync" / "wrangler.toml"


def deployed_index_url():
    """The live site's puzzles/index.json, which the deploy builds in full; the
    host is sync/wrangler.toml's SITE, the one place it is written."""
    import tomllib
    with open(WRANGLER_TOML, "rb") as f:
        return tomllib.load(f)["vars"]["SITE"] + "/puzzles/index.json"


#: What the index's corpus-wide parts (reprints, papers, books, the row order)
#: are made by, beside the rows the build's `rows` key covers: a change to
#: any since the deployed commit makes the deployed index unusable here.
INDEX_SHAPE_FILES = ("tools/fetch_puzzle.py", "tools/series.py", "tools/data/renamed_ids.json",
                     "tools/data/books.json")


def stamp_annotated(rows, before, today=None):
    """Write `annotatedOn` ("YYYY-MM-DD", the day this build first saw it) on the
    rows of puzzles that are news, off `before`, the index the last build
    published (None when it could not be had, and nothing is stamped).

    sync/worker.js announces a stamped puzzle once, and nothing else: the stamp
    is the one record of "first annotated", written here because the build is
    the only place that sees an index before and after. A row keeps the stamp it
    had. A new stamp goes to an annotated puzzle that was absent or unannotated
    before AND is no older than the newest annotated puzzle of its series then,
    so the annotation backfill, which works backwards through the archive, stamps
    none of what it fills, and a puzzle annotated before stamps existed never has
    one."""
    if before is None:
        return
    prior = {r["id"]: r for key in ("puzzles", "unlisted") for r in before.get(key, [])}
    newest = {}
    for r in prior.values():
        day = series_meta.puzzle_day(r)
        if r.get("annotated") and day and day > newest.get(r["series"], date.min):
            newest[r["series"]] = day
    today = today or datetime.now(timezone.utc).date().isoformat()
    for row in rows:
        was = prior.get(row["id"])
        if was and was.get("annotatedOn"):
            row["annotatedOn"] = was["annotatedOn"]
        elif row.get("annotated") is True and not (was and was.get("annotated")):
            day = series_meta.puzzle_day(row)
            if day and day >= newest.get(row["series"], date.min):
                row["annotatedOn"] = today


def index_build():
    """{"commit": the checkout's HEAD, "rows": the row cache's code key for
    index_row}: what reindex_from_deploy() needs to tell whether this index is
    the one another checkout would build."""
    try:
        head = _git("rev-parse", "HEAD").strip()
    except (OSError, subprocess.CalledProcessError):
        head = None
    return {"commit": head, "rows": _rows_code()}


def _rows_code():
    """What a row of the index is made by: the row cache's key for index_row, and the code
    of the shape verdict that key leaves to each listed puzzle's deps (row_cache.VERDICTS). A
    deployed index is taken whole, so it must be the same on both."""
    import row_cache
    # index_row's key leaves the view's code out (row_cache.VIEWED; each row's deps hold the view's
    # digest instead): a deployed index made by other view code has other views in its rows.
    return (row_cache.code_for("fetch_puzzle", "index_row", {"index_row_deps"}) + "+" + row_cache.verdict_code()
            + "+" + row_cache.code_for("view_digest", "digest_row")
            + "".join("+" + hashlib.sha1(f.read_bytes()).hexdigest()[:16] for f in (style_profile.DATA, solver_pick.DATA)))


def _git(*args):
    return subprocess.run(["git", *args], cwd=puzzle_paths.PUZZLE_DIR.parent, check=True,
                          capture_output=True, text=True, timeout=120).stdout


def _deployed_index():
    """The live site's index, or None with the reason printed."""
    url = deployed_index_url()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "cryptic-teacher-reindex"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    except (OSError, ValueError) as err:
        print(f"deployed index: could not fetch {url}: {err}")
        return None


def _deployed_usable(index):
    """The commit the deployed index was built at, when this checkout would
    build the same rows from the same files (else None, the reason printed)."""
    build = index.get("build") or {}
    commit = build.get("commit")
    if not commit or not build.get("rows"):
        print("deployed index: carries no build stamp")
        return None
    import git_ancestry
    try:
        if git_ancestry.newer_than_by_a_day(puzzle_paths.PUZZLE_DIR.parent, commit, "HEAD"):
            raise OSError("newer than HEAD")
        _git("merge-base", "--is-ancestor", commit, "HEAD")
    except (OSError, subprocess.CalledProcessError):
        print(f"deployed index: built at {commit[:11]}, not an ancestor of HEAD here")
        return None
    if subprocess.run(["git", "diff", "--quiet", commit, "--", *INDEX_SHAPE_FILES],
                      cwd=puzzle_paths.PUZZLE_DIR.parent).returncode:
        print(f"deployed index: {' / '.join(INDEX_SHAPE_FILES)} moved since {commit[:11]}")
        return None
    # The repair queue drains every few minutes, so the deploy is nearly always
    # behind on it. It is no part of the key: a row's deps carry the puzzle's own
    # queue rows (index_row_deps), and _queue_moved_ids() names the rows to re-make.
    if build["rows"] != _rows_code():
        print(f"deployed index: index_row's code or data moved since {commit[:11]}")
        return None
    return commit


def _queue_by_puzzle(rows):
    """{puzzle id: {clue: reason}} of the queue's rows: all of the queue a
    puzzle's row reads (not `tried`, `tries`, which hide nothing)."""
    out = {}
    for r in rows or []:
        pid, _, clue = r["id"].partition("#")
        out.setdefault(pid, {})[clue] = r.get("reason", "")
    return out


def _queue_moved_ids(commit):
    """The ids of puzzles whose entries in the repair queue differ from the
    queue at `commit`."""
    import shape_queue
    # read() leaves out a row asking only for a mechanical repair; so does the old side here
    old = _queue_by_puzzle([r for r in shape_queue.at_commit(commit, cwd=puzzle_paths.PUZZLE_DIR.parent) or []
                            if not r.get("reason") or shape_queue.model_reason(r["reason"])])
    try:
        new = _queue_by_puzzle(shape_queue.load_all())
    except (OSError, ValueError):
        new = {}
    return {pid for pid in old.keys() | new.keys() if old.get(pid) != new.get(pid)}


def _changed_ids(commit):
    """The puzzle ids whose files (the .json or its .blog sidecar) differ here
    from `commit`: committed since, uncommitted, or untracked."""
    rel = puzzle_paths.PUZZLE_DIR.name
    names = _git("diff", "--name-only", "--no-renames", commit, "--", rel).split()
    specs = puzzle_paths.corpus_pathspecs()
    if specs:
        names += _git("ls-files", "--others", "--exclude-standard", "-z", "--", *specs).split("\0")
    return {Path(n).name.split(".", 1)[0] for n in names if n}


def _shim_hash(path):
    """Write the puzzle's shim: (its md5[:8], the inode written)."""
    text = shim_text(path, read_puzzle_view(path))
    ino = write_atomic(shim_path(path), text)
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8], ino


#: A shim whose ctime is this recent when it is checked is not vouched for by
#: its stat next time: a rewrite in the same clock tick could leave it alike.
SIG_RACY_NS = 2 * 10**9


def _git_dir_of(tree):
    """The git dir of the checkout at `tree` (its .git, or what a worktree's
    .git file points to), read off disk with no git process."""
    dot = Path(tree) / ".git"
    if dot.is_dir():
        return dot
    try:
        line = dot.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return (Path(tree) / line[len("gitdir:"):].strip()) if line.startswith("gitdir:") else None


def _shim_sig_file(tree=None):
    """A tree's record of the shims it has hashed: in its own git dir
    (.git/worktrees/<name> for a worktree), outside the working tree. This
    tree's without `tree`."""
    if tree is not None:
        d = _git_dir_of(tree)
        return d / "shim-sigs.json" if d else None
    return Path(_git("rev-parse", "--path-format=absolute", "--git-dir").strip()) / "shim-sigs.json"


def _read_shim_sigs(sig_file=None):
    """{shim name: [md5[:8], mtime ns, ctime ns, size, inode]}: what each shim
    hashed to when its stat was that, {} when there is no record. This tree's
    record, or the one at `sig_file`."""
    try:
        f = sig_file or _shim_sig_file()
        sigs = json.loads(f.read_text(encoding="utf-8")) if f else {}
    except (OSError, ValueError, subprocess.CalledProcessError):
        return {}
    return sigs if isinstance(sigs, dict) else {}


def _write_shim_sigs(sigs):
    try:
        write_atomic(_shim_sig_file(), json.dumps(sigs, separators=COMPACT))
    except (OSError, subprocess.CalledProcessError):
        pass


def _stat_sig(path):
    st = path.stat()
    return [st.st_mtime_ns, st.st_ctime_ns, st.st_size, st.st_ino]


def _shim_current(path, v, sigs=None, seen=None, read=True):
    """Does the puzzle's shim hash (md5[:8]) to v? Hashing every shim read all
    ~78k (1.6 GB) on every run whatever had changed (11-14, the IO monitor).
    `sigs` (_read_shim_sigs) holds what each shim hashed to at a stat: a shim
    whose stat is the recorded one is answered unread, current or not, so a
    deploy that moves every row's `v` costs no reads here either (11-15, 1.8 GB
    a run: the record then held only `v`, and a new `v` re-read every shim).
    Any write changes the stat, and only then is the shim read. `seen`
    collects the record for _write_shim_sigs. With `read` false a shim whose
    stat the record does not vouch for is not read: None, "not known", is
    answered (a missing shim is still False)."""
    shim = shim_path(path)
    try:
        sig = _stat_sig(shim)
    except OSError:
        return False
    known = (sigs or {}).get(shim.name)
    if known and known[1:] == sig:
        if seen is not None:
            seen[shim.name] = known
        return known[0] == v
    if not read:
        return None
    try:
        got = hashlib.md5(shim.read_bytes()).hexdigest()[:8]
    except OSError:
        return False
    if seen is not None and time.time_ns() - sig[1] > SIG_RACY_NS:
        seen[shim.name] = [got, *sig]
    return got == v


def _sibling_shim_dirs():
    """(puzzles/ dir, record file) of each other tree of this repo, the main
    checkout first (git worktree list order); trees without a puzzles/ are
    skipped, and the record file is None where the git dir cannot be found."""
    try:
        out = _git("worktree", "list", "--porcelain")
    except (OSError, subprocess.CalledProcessError):
        return []
    here = puzzle_paths.PUZZLE_DIR.resolve()
    trees = [Path(line[9:]) for line in out.splitlines() if line.startswith("worktree ")]
    return [(t / puzzle_paths.PUZZLE_DIR.name, _shim_sig_file(t)) for t in trees
            if (t / puzzle_paths.PUZZLE_DIR.name).is_dir()
            and (t / puzzle_paths.PUZZLE_DIR.name).resolve() != here]


def _copy_current_shim(path, v, d, record):
    """Make the puzzle's shim by copying the same-named one in sibling
    puzzles/ dir `d`, when that tree's `record` (_read_shim_sigs) vouches it
    hashes to `v` at its current stat; written whole or not at all, and never
    a file that is not `v`. A shim no record vouches for is not read: probing
    every sibling read up to ~20 trees' shims per stale one (11-15). The
    inode written, or None if not copied."""
    dest = shim_path(path)
    src = d / dest.name
    known = record.get(dest.name)
    if not known or known[0] != v:
        return None
    try:
        if _stat_sig(src) != known[1:]:
            return None
        data = src.read_bytes()
    except OSError:
        return None
    if hashlib.md5(data).hexdigest()[:8] != v:
        return None
    return write_atomic(dest, data)


def _copy_from_siblings(stale, dirs):
    """Copy what it can of `stale` [(puzzle path, v)] from the sibling trees
    `dirs` (_sibling_shim_dirs), one tree's record in memory at a time (each
    is ~7 MB of JSON). ([(shim, v, inode)] copied, [(path, v)] left)."""
    made, todo = [], list(stale)
    for d, sig_file in dirs:
        if not todo:
            break
        record = _read_shim_sigs(sig_file) if sig_file else {}
        if not record:
            continue
        left = []
        for p, v in todo:
            ino = _copy_current_shim(p, v, d, record)
            if ino is None:
                left.append((p, v))
            else:
                made.append((shim_path(p), v, ino))
        todo = left
    return made, todo


def _record_made(seen, made):
    """Add to `seen` the shims this run wrote [(shim, md5[:8], inode)], each
    still the file written (same inode: every writer replaces, never edits in
    place) and past SIG_RACY_NS, so the next run, here or in a sibling copying
    from here, need not read them."""
    now = time.time_ns()
    for shim, h, ino in made:
        try:
            sig = _stat_sig(shim)
        except OSError:
            continue
        if sig[3] == ino and now - sig[1] > SIG_RACY_NS:
            seen[shim.name] = [h, *sig]


#: Left in puzzles/ by a reindex_from_deploy() that did not check every shim
#: against its row (lazy): some shim there may not be the row's `v`. Nothing
#: reads a shim's content in Python; the node harnesses that do boot through
#: tools/reindex.js, which sees this file and brings the shims up (or, for a
#: few puzzles, writes theirs: --write-shims). Cleared by a rebuild that
#: leaves every shim as its row says.
LAZY_SHIMS = "shims.lazy"

#: Set to 1 by tools/nightly_worktree.sh in a job's tree: the lazy rebuild makes
#: no missing shim there either (~110k of them were ~3 GB a tree).
SHIMS_ON_DEMAND = "CT_SHIMS_ON_DEMAND"


def write_shims(ids):
    """Write the shim of each puzzle in `ids` that is not already what
    shim_text() makes (the on-demand path of a harness that reads a few).
    Returns how many were written."""
    files = {f.stem: f for f in puzzle_files()}
    n = 0
    for pid in ids:
        f = files.get(pid)
        if f is None:
            continue
        text = shim_text(f, read_puzzle_view(f))
        try:
            if shim_path(f).read_text(encoding="utf-8") == text:
                continue
        except OSError:
            pass
        write_atomic(shim_path(f), text)
        n += 1
    return n


def reindex_from_deploy(lazy=True):
    """The index the deploy built (pages.yml's full reindex, live at
    deployed_index_url()), brought up to this checkout, instead of making every row
    here: a change to the code a row reaches makes all ~63k rows again, ~2000
    CPU-s a time on this machine, and CI makes the same rows for every
    deploy. Used when the deployed index was built at an ancestor of HEAD by
    the same row code and index shape (_deployed_usable); then only the
    puzzles changed since that commit get their rows made here, a puzzle no
    longer on disk loses its row, and a shim missing or not the row's `v` is
    copied from another tree whose record vouches for it, else written (~5 ms
    each, ~340 CPU-s for a tree with none). Otherwise
    reindex_changed(). Returns a line saying which.

    `lazy` (the default) makes only the shims that are missing and those of
    the puzzles whose rows it makes: of the rest, a shim the tree's record
    shows is not the row's `v` is left, and one it cannot tell without
    reading is not read. That is the 2 GB a rebuild of a tree with ~100k
    shims read and wrote after a change to what every shim holds, for files
    only a node harness reads. LAZY_SHIMS says so, and tools/reindex.js has
    the harness that reads them bring them up (lazy=False, --with-shims).
    CI makes every row, so every shim, itself."""
    index = _deployed_index()
    commit = index and _deployed_usable(index)
    if not commit:
        rebuilt = reindex_changed()
        line = "no index: full reindex" if rebuilt is None else f"re-read {rebuilt} changed puzzle file(s)"
        # A harness (not lazy) reads every shim, and a job's tree keeps none.
        made = 0 if lazy else write_shims([f.stem for f in puzzle_files() if not shim_path(f).exists()])
        return f"{line}, wrote {made} missing shim(s)" if made else line
    files = {f.stem: f for f in puzzle_files()}
    changed = (_changed_ids(commit) | _queue_moved_ids(commit)) & files.keys()
    kept = {key: [r for r in index[key] if r["id"] in files] for key in ("puzzles", "unlisted")}
    dropped = sum(len(index[key]) - len(kept[key]) for key in kept)
    index.update(kept)
    ids = {r["id"] for key in kept for r in kept[key]}
    index["reprints"] = [r for r in index["reprints"] if r.get("reprintOf") in ids]
    sigs = _read_shim_sigs()
    # A record is only ever used on a stat match, so the entries of shims not
    # checked this run (the changed rows') stay: dropping them re-read those.
    names = {shim_path(f).name for f in files.values()}
    seen = {k: s for k, s in sigs.items() if k in names}
    stale, unchecked = [], 0
    on_demand = lazy and os.environ.get(SHIMS_ON_DEMAND) == "1"
    for key in kept:
        for r in kept[key]:
            if r["id"] in changed:
                continue
            cur = _shim_current(files[r["id"]], r.get("v"), sigs, seen, read=not lazy)
            if cur is None or (cur is False and lazy and (on_demand or shim_path(files[r["id"]]).exists())):
                unchecked += 1   # lazy: not known, known stale, or not wanted until read; left as it is
            elif not cur:
                stale.append((files[r["id"]], r["v"]))
    import parallel
    # A stale shim is often current in another tree (the unit trees go days
    # between rebuilds): copy that one, and only make the shims no tree has.
    made, todo = _copy_from_siblings(stale, _sibling_shim_dirs())
    copied = len(made)
    written = parallel.pmap(_shim_hash, [p for p, _ in todo])
    made += [(shim_path(p), got, ino) for (p, _), (got, ino) in zip(todo, written)]
    # A shim that comes out other than the row says is a row that would too.
    changed |= {p.stem for (p, v), (got, _) in zip(todo, written) if got != v}
    changed |= files.keys() - ids
    _merge_rows(index, [files[i] for i in sorted(changed)])
    _record_made(seen, made)  # after the merge: by then most are past SIG_RACY_NS
    _write_shim_sigs(seen)
    mark = puzzle_paths.PUZZLE_DIR / LAZY_SHIMS
    if unchecked:
        write_atomic(mark, f"{unchecked}\n")
    else:
        mark.unlink(missing_ok=True)
    return (f"deployed index from {commit[:11]}: re-made {len(changed)} row(s), "
            f"copied {copied} shim(s), wrote {len(todo)} shim(s), left {unchecked} unchecked or stale, "
            f"dropped {dropped} row(s) with no file here")


def _fresh_stamp():
    """What makes this tree's index current, for a run waiting on another:
    HEAD, index.json's and the repair queue's mtimes, and how many puzzle
    files there are. None when any cannot be read."""
    try:
        return {"head": _git("rev-parse", "HEAD").strip(),
                "index": (puzzle_paths.PUZZLE_DIR / "index.json").stat().st_mtime_ns,
                "queue": [list(f) for f in __import__("shape_queue").stamp()],   # JSON-stable, compared after a round trip
                "files": len(puzzle_files())}
    except (OSError, subprocess.CalledProcessError):
        return None


def _fresh_stamp_file():
    return Path(_git("rev-parse", "--path-format=absolute", "--git-dir").strip()) / "reindex-fresh.json"


def _index_fresh():
    """Is this tree's index the one the last run here left, with HEAD, the
    queue and the puzzle files as they were then (no file written since)?"""
    try:
        was = json.loads(_fresh_stamp_file().read_text(encoding="utf-8"))
    except (OSError, ValueError, subprocess.CalledProcessError):
        return False
    now = _fresh_stamp()
    return bool(now) and now == was and not _files_newer(now["index"])


def reindex_from_deploy_once(lazy=True):
    """reindex_from_deploy(lazy), one at a time on this box: two at once (11-14)
    each read the corpus in parallel on a swapping host. A second run waits
    for the first; if that left this tree's index current (_index_fresh) it
    returns without doing it again. The lock is ~/.cache's, shared by every
    tree; its file stays open for the run."""
    import fcntl
    d = Path.home() / ".cache"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "reindex_from_deploy.lock", "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("reindex-from-deploy already running; waiting for it", file=sys.stderr)
            fcntl.flock(fh, fcntl.LOCK_EX)
            if _index_fresh() and (lazy or not (puzzle_paths.PUZZLE_DIR / LAZY_SHIMS).exists()):
                return "index already current here (a concurrent run made it)"
        line = reindex_from_deploy(lazy)
        stamp = _fresh_stamp()
        if stamp:
            try:
                write_atomic(_fresh_stamp_file(), json.dumps(stamp))
            except (OSError, subprocess.CalledProcessError):
                pass
        return line


def log_rebuild(mode, outcome):
    """Append "time mode outcome cpu=Ns" to reindex.log in the git common dir
    (shared by every tree, outside the working tree): the callers send this
    process's output to /dev/null, so whether the deploy's rows were reused
    and what the run cost would otherwise be unknowable."""
    import resource
    own, kids = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = own.ru_utime + own.ru_stime + kids.ru_utime + kids.ru_stime
    try:
        common = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        with open(common / "reindex.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {mode} {outcome} cpu={cpu:.0f}s\n")
    except (OSError, subprocess.CalledProcessError):
        pass


def write_index(index):
    """index.json and puzzles/idx/ from the index dict. The clue types are put
    in here, whichever way the rows were made (a full reindex, the deploy's
    index brought up to date, a few rows swapped in): each family's `n` is
    the sum of the rows' `famHits`, never a count kept in a file. A scoped
    index (CT_REINDEX_IDS) counts only its own puzzles.

    `series` ({key: {name, blurb}}) and `words` (tools/data/site_words.json,
    the hint steps' labels in ladder order) are put in the same way."""
    index["clueTypes"] = clue_types.with_counts(index["puzzles"] + index["unlisted"])
    data = Path(__file__).resolve().parent / "data"
    blurbs = json.loads((data / "series_blurbs.json").read_text(encoding="utf-8"))
    index["series"] = {k: {"name": series_meta.badge(k), "blurb": v} for k, v in blurbs.items()}
    index["words"] = json.loads((data / "site_words.json").read_text(encoding="utf-8"))
    # The progressive index beside it (tools/index_idx.py): build output too, made while the whole one is.
    import index_idx
    import parallel
    split = parallel.aside(index_idx.write, index, puzzle_paths.PUZZLE_DIR)
    compact = json.dumps(index, ensure_ascii=False, separators=COMPACT)
    (puzzle_paths.PUZZLE_DIR / "index.json").write_text(compact + "\n", encoding="utf-8")
    split()
    # index.html is left alone: it is tracked and stored unstamped, and the
    # deploy workflow stamps its own checkout. A stamp written here would dirty
    # every tree that reindexed, the main checkout included, and a dirty main
    # checkout is one the job starts cannot fast-forward.
    return index


def reindex_changed():
    """reindex() for a start that only needs the index current: with no
    index.json, the full reindex; with one, only the puzzle files modified
    since it was written are re-read and their rows swapped in. Every other
    row, and the corpus-wide parts (difficulty, big-grid, reprints), are kept
    as written, so a new puzzle has no difficulty or big-grid tag until the
    next full reindex. Returns the number of rows rebuilt, or None when it
    fell back to the full pass."""
    path = puzzle_paths.PUZZLE_DIR / "index.json"
    try:
        stamp = path.stat().st_mtime_ns
        index = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        reindex()
        return None
    changed = _files_newer(stamp)
    if not changed:
        return 0
    return _merge_rows(index, changed)


def _files_newer(stamp):
    """puzzle_files() modified after `stamp` (ns), in its order: one scandir
    pass that stats each entry and makes a Path only of what changed, half
    the ~3.2 CPU-s of listing ~64k Paths and statting each (every daily tick
    runs this). The same files as its glob: pathlib's * matches dotfiles
    and follows linked folders, as is_dir() does."""
    out = []
    try:
        for top in os.scandir(puzzle_paths.PUZZLE_DIR):
            if not top.is_dir():
                continue
            for year in os.scandir(top.path):
                if not year.is_dir():
                    continue
                for e in os.scandir(year.path):
                    if (fnmatch.fnmatchcase(e.name, "*-[0-9]*.json")
                            and e.stat().st_mtime_ns > stamp):
                        out.append(Path(e.path))
    except (FileNotFoundError, NotADirectoryError):
        pass
    return sorted(out)


def mark_setter_fans(rows, joy):
    """`setterFans` ([loved or liked, rated]) on the rows of puzzles nobody rated whose setter's
    other puzzles solvers mostly loved or liked (enjoyment.setter_fans); dropped from every other row."""
    fans = enjoyment.setter_fans(rows, joy)
    for row in rows:
        row.pop("setterFans", None)
        if row["id"] in fans:
            row["setterFans"] = fans[row["id"]]


def _merge_rows(index, changed):
    """Make the rows of the puzzle files `changed` and swap them into index
    (a new puzzle added in date order), keeping each one's difficulty and
    big-grid tag from its old row; write the index. Returns how many.

    What solvers enjoyed (`joy`) is not kept from the old row: it is read from
    tools/data/enjoyment.json now, for the new rows and for every old one, since
    that file moves daily and an old word would outlive the rating that gave it
    (a puzzle that lost its rating, or a new one that earned one)."""
    rows = index_rows(changed)
    old = {r["id"]: r for key in ("puzzles", "unlisted") for r in index[key]}
    joy = enjoyment.ratings()

    def rated(row):
        row = {k: v for k, v in row.items() if k != "joy"}
        if row["id"] in joy:
            row["joy"] = joy[row["id"]]
        return row

    fresh = {}
    for row in rows:
        row.pop("area", None)
        row.pop("reprintedIn", None)   # reprint_rows() turns it into `reprints`, kept as written
        before = old.get(row["id"])
        if before:
            row["difficulty"] = before.get("difficulty")
            if "big-grid" in before.get("tags", []):
                row["tags"] = [k for k in puzzle_tags.TAGS if k in row.get("tags", []) or k == "big-grid"]
        else:
            row["difficulty"] = None
        fresh[row["id"]] = rated(row)
    stamp_annotated(list(fresh.values()), index)
    listed = [fresh.get(r["id"]) or rated(r) for r in index["puzzles"]]
    unlisted = [dict(fresh[r["id"]], unlisted=True) if r["id"] in fresh else rated(r)
                for r in index["unlisted"]]
    for row in fresh.values():
        if row["id"] not in old:
            (unlisted if series_meta.unlisted(row["series"]) else listed).append(
                dict(row, unlisted=True) if series_meta.unlisted(row["series"]) else row)
    listed.sort(key=lambda p: (series_meta.puzzle_day(p) or date.min,
                               p["series"] == "cryptic", p["number"]),
                reverse=True)
    mark_setter_fans(listed + unlisted, joy)
    index["puzzles"], index["unlisted"] = listed, unlisted
    index["latest"] = listed[0]["id"] if listed else None
    index["papers"] = {s: series_meta.publisher(s)
                       for s in sorted({p["series"] for p in listed + index["reprints"]})}
    index["groups"] = {s: series_meta.group(s) for s in index["papers"]}
    write_index(index)
    return len(fresh)


# What the paper's own page lacks, by puzzle id: tools/data/preambles.json (also
# the table tools/file_preambles.py files from). Its `preamble` is the setter's
# words where the page's note is only a link to a PDF (preamble() drops the
# link), and `cluesUnplaced` marks a prize whose PDF printed the clues lettered
# A to Z by answer with no grid numbers: the solver finds where each goes,
# though the paper never said "jigsaw".
PREAMBLE_ROWS = json.loads((ROOT / "tools" / "data" / "preambles.json").read_text(encoding="utf-8"))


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


_CLUE_INDEX = None
_CLUE_INDEX_DIR = None


def clue_index():
    """The clue index of puzzle_paths.PUZZLE_DIR, made once per process and
    again whenever PUZZLE_DIR names another tree. The checkout's own corpus is
    read off the shared store (StoredClueIndex: a lookup per write, no parse
    of the corpus); a scratch corpus a test points it at is built in memory,
    so the test is checked against that corpus alone."""
    global _CLUE_INDEX, _CLUE_INDEX_DIR
    if _CLUE_INDEX is None or _CLUE_INDEX_DIR != puzzle_paths.PUZZLE_DIR:
        stored = puzzle_paths.PUZZLE_DIR == puzzle_paths.ROOT / "puzzles"
        _CLUE_INDEX = StoredClueIndex.open() if stored else ClueIndex.build()
        _CLUE_INDEX_DIR = puzzle_paths.PUZZLE_DIR
    return _CLUE_INDEX


def is_book(pid):
    return pid.rsplit("-", 1)[0] == series_meta.BOOK_SERIES


def unsolved_book_yields(puzzle, other):
    """The held file of book `other` when it gives way to newspaper copy
    `puzzle`, else None: `other` is a book id, `puzzle` is not, every entry of
    `puzzle` holds an answer, and no entry of the held book file holds an
    answer or an annotation (acquire_book filed it unsolved and nothing has
    solved or annotated it since). 10-28 failure shapes r29: 76 Gale Times
    pages were refused over such a book file (the 1989-2005 Times anthologies),
    45 of them read with every answer from the printed solution grid; the book
    file had none, so refusing kept the poorer copy. A book with one answer or
    one annotation stands, as every book did before (4371cd2b25e: book-25035,
    solved and annotated, would have been lost to a blog's rebuild)."""
    if is_book(puzzle["id"]):
        return None
    entries = puzzle.get("entries") or ()
    if not entries or not all((e.get("solution") or "").strip() for e in entries):
        return None
    return unsolved_book(other)


def unsolved_book(pid):
    """The held file of book `pid` when no entry of it holds an answer or an
    annotation, else None (not a book id, not held, or unreadable)."""
    if not is_book(pid):
        return None
    path = puzzle_paths.find(pid)
    if path is None:
        return None
    try:
        held = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not held.get("entries") or any((e.get("solution") or "").strip() or e.get("annotation")
                                      for e in held["entries"]):
        return None
    return Path(path)


def same_grid(a, b):
    """Whether puzzles `a` and `b` have one grid and one set of counts: the same
    dimensions where both give them, and the same (number, direction, length) of
    every entry. A held book file that gave way only on shared clue text could be
    another puzzle with a repeated clue set; this is the proof it is the same one."""
    if a.get("dimensions") and b.get("dimensions") and a["dimensions"] != b["dimensions"]:
        return False

    def shape(p):
        return sorted((e.get("number"), e.get("direction"), e.get("length")) for e in p.get("entries") or ())
    return bool(a.get("entries")) and shape(a) == shape(b)


def held_book_yields(a_id, b_id):
    """(book id, newspaper id, book path) when held ids `a_id` and `b_id` are an
    unsolved book file and a newspaper file of every answer on one grid
    (unsolved_book_yields and same_grid), else None. The one test both the
    integrity audit (a NEARDUP of such a pair is not a wrong id) and
    retire_held_yielded_books read."""
    for book, paper in ((a_id, b_id), (b_id, a_id)):
        if not is_book(book) or is_book(paper):
            continue
        path = puzzle_paths.find(paper)
        held = unsolved_book(book)
        if path is None or held is None:
            continue
        try:
            puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
            book_puzzle = json.loads(held.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if unsolved_book_yields(puzzle, book) is not None and same_grid(puzzle, book_puzzle):
            return book, paper, held
    return None


def retire_held_yielded_books(write=True):
    """Retire every held unsolved book file whose newspaper copy is also held with
    every answer on the same grid and shares 80% of its clues (check_not_copy's
    rule, which runs only when a newspaper puzzle is filed: a pair already held
    when later clue corrections raised their overlap past the line was never
    looked at, and the audit's NEARDUP went red on it). Returns
    [(book id, newspaper id)] of those retired (only listed when `write` is
    false), and prints how many book files read by the clue index sit below 80%
    of a newspaper puzzle that is the same grid (OCR differences; reported, not
    retired). Only a book with exactly one such newspaper copy is retired."""
    index = clue_index()
    out, near = [], []
    for path in puzzle_files("book"):
        book = path.stem
        if unsolved_book(book) is None:
            continue
        keys = clue_keys(read_puzzle_file(path))
        mates = {m[0] for m in index.matches(book, keys) if not is_book(m[0])}
        yielding = [(h[1], h[2]) for other in sorted(mates) if (h := held_book_yields(book, other))]
        if len(yielding) == 1:
            out.append((book, yielding[0][0], yielding[0][1]))
        elif len(yielding) > 1:
            print(f"retire_held_yielded_books: {book} yields to {len(yielding)} newspaper copies; left")
        else:
            for other, _, _, _ in index.garbled_matches(book, keys):
                if not is_book(other) and held_book_yields(book, other):
                    near.append((book, other))
    if write:
        for book, paper, path in out:
            retire_yielded_book(book, path, paper)
    print(f"retire_held_yielded_books: {len(out)} book file(s) {'retired' if write else 'would be retired'}"
          + "".join(f"\n  {b} -> {p}" for b, p, _ in out)
          + f"; {len(near)} more match a newspaper copy only through OCR differences (left)"
          + "".join(f"\n  {b} ~ {p}" for b, p in near))
    return [(b, p) for b, p, _ in out]


def retire_yielded_book(book, path, new_id):
    """Take the held file `path` of unsolved book `book` (unsolved_book_yields)
    out of the corpus for `new_id`, the newspaper copy just filed: its file and
    shim go, its clue-index entry goes, its table rows (tools/puzzle_rows.py)
    move to `new_id` (its book_twins pair dropped: the book file is gone), and
    tools/data/renamed_ids.json maps `book` to `new_id`, so a link to the book's
    page lands on the newspaper puzzle."""
    import book_twins
    import puzzle_rows
    import renamed_ids
    root = puzzle_paths.PUZZLE_DIR.parent
    twins = book_twins.read(root)
    if book in twins:
        from json_merge import dump_lines
        twins.pop(book)
        book_twins.path(root).write_text(dump_lines(twins), encoding="utf-8")
    puzzle_rows.retire(book, new_id, root=root)
    path.unlink(missing_ok=True)
    puzzle_paths.shim_path(path).unlink(missing_ok=True)
    if _CLUE_INDEX is not None and _CLUE_INDEX_DIR == puzzle_paths.PUZZLE_DIR:
        _CLUE_INDEX.discard(book)
    m = root / "tools" / "data" / "renamed_ids.json"
    m.parent.mkdir(parents=True, exist_ok=True)
    renamed_ids.write({**(renamed_ids.read(m) if m.exists() else {}), book: new_id}, m)


def check_not_copy(puzzle, record=True):
    """Refuse a page whose clues are another held puzzle's, of any series or
    number. /crosswords/cryptic/591 answers 200 as "cryptic 591" dated 1932 with
    Quiptic 591's clues; /cryptic/2545 served cryptic 25,545's. Filing either
    would make two files hold one puzzle.

    The held file stands, a book or reprint copy included: a newspaper
    id whose clues are a held book file's is refused like any copy, so no
    filer can replace a solved and annotated book file with a blog's rebuild.
    The pair goes in tools/book_twins.py, where the newspaper copy's blog
    rows cross-check the book. One exception: a book file with no answer and
    no annotation gives way to a newspaper copy holding every answer
    (unsolved_book_yields). Returns [(book id, held path)] of those, for the
    writer to retire once the copy is written (retire_yielded_book)."""
    import puzzle_integrity  # lazy: it imports this module
    hits = clue_index().matches(puzzle["id"], clue_keys(puzzle))
    yields = []
    for other, shared, m, _ in hits:
        # A book and a newspaper puzzle already both filed and answering alike are
        # one puzzle printed twice (reprints.same_print), as a REPRINTS row would
        # say: correcting its clues is no copy. A new id is still refused below.
        if puzzle_paths.find(puzzle["id"]) is not None and reprints.held_same_print(puzzle, other):
            continue
        if (path := unsolved_book_yields(puzzle, other)) is not None:
            yields.append((other, path))
            continue
        if record and is_book(other) and not is_book(puzzle["id"]):
            import book_twins
            book_twins.add(other, puzzle["id"], root=puzzle_paths.PUZZLE_DIR.parent)
        why = f"{shared} of {m} clues are {other}'s"
        raise puzzle_integrity.RefusedWrite(
            f"requested {puzzle['id']} but the page served the clues of "
            f"{other} ({shared} of {m} clues are the same) — refusing to file a copy",
            [("NEARDUP", puzzle["id"], why)])
    return yields


def check_not_become_copy(old, puzzle):
    """Refuse the rewrite of held `old` as `puzzle` when it makes the file a
    copy of another held puzzle: its clues cross clue_index's threshold (the
    NEARDUP test) that the held file's did not. A solve or an annotation
    corrects the OCR's clue text, so a book file at 23 of 30 clues, which
    check_not_copy let in on its first write, reached 24 of 30 as the burn
    solved it (book-23005 = telegraph-19859, five more pairs). A file that
    already matched is left to be repaired by whatever rewrites it."""
    keys = clue_keys(puzzle)
    if keys == clue_keys(old):
        # The same clues were looked up for the held file and are looked up
        # for this one: the answers are the same, and so is the index's
        # reading of them (a match returns; no match raises nothing). A solve
        # or an annotation that leaves the clue text alone never opens the
        # index (the corpus listing and its store, ~70 MB a process).
        return
    idx = clue_index()
    if idx.matches(puzzle["id"], clue_keys(old)):
        return
    check_not_copy(puzzle, record=False)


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


# Wider than any run of numbers a paper skips (the Independent's biggest is 1,
# the Guardian's 3) and far narrower than the 20,000 between the stray 1930s
# puzzles and the continuous archive.
ARCHIVE_GAP = 50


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
    """The highest number of `series` on disk, or None."""
    return max(fetch_common.numbers_in(puzzle_paths.puzzle_files(series), series), default=None)


def find_latest_number(series="cryptic"):
    spec = GUARDIAN_SERIES[series]
    nums = []
    for url in spec["index"]:
        try:
            page = http_get(url)
        except Exception as err:
            print(f"series {url} unavailable: {err}")
            continue
        nums += [int(n) for n in re.findall(spec["link_re"], page)]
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
