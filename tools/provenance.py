#!/usr/bin/env python3
"""Where a puzzle came from, whose answers are in its grid, and who wrote its hints.

Three top-level keys, one question each:

    "source": {
     "publisher": "Private Eye",
     "url": "https://www.private-eye.co.uk/pictures/crossword/download/757.puz",
     "retrievedFrom": "publisher",
     "acquiredBy": "tools/fetch_privateeye.py",
     "acquiredOn": "2026-09-17",
     "gridOrigin": "published"
    },
    "solutions": {
     "origin": "writeup",
     "blog": "fifteensquared",
     "url": "https://fifteensquared.net/2024/03/01/private-eye-cyclops-757/",
     "date": "2024-03-01",
     "check": "28 entries verified against the grid (lengths, crossings)"
    },
    "annotatedBy": ["claude-opus-5-5"]

Every enumerated value is defined HERE and nowhere else: the dicts below are
the documentation of each value, and puzzle_schema.py reads its enums from them.

`source` is the puzzle: which paper (`publisher`), the page to cite (`url`;
absent only on an authored puzzle), the channel the bytes were actually read
through (`retrievedFrom`, a function of `acquiredBy`, the command that first
wrote the file), the day this repo first had it (`acquiredOn`), whether the
black squares are the publisher's or worked out here from the clue list
(`gridOrigin`), and for a book puzzle which scan and which puzzle in it
(`book`). Metro puzzles also name their id in the PuzzleMe feed (`feedId`).

`solutions` is the answers, and THAT IS THE DISTINCTION THIS MODULE EXISTS FOR.
A grid the publisher answered is ground truth; a grid this repo cold-solved is
a self-consistent guess; both are 15x15 of capital letters. `origin` says which
(SOLUTION_ORIGINS). Answers not from the publisher carry the detail that backs
the claim: a write-up names its `blog` and `url`, a model solve its `model`, and
both the `date` and the crossing `check`. A model solve of a scan that kept
some of its answers lists them in `printed` (entry id -> answer): those stay
the paper's, and check() refuses a grid that differs from one. That is also how
a scanned Times grid records the few lights the print did not give and we
solved from their clues (tools/file_archive_org_puzzles.py clue_solved_reads:
the clue's wordplay and its WordNet definition): `model` names that solver,
"clue-wordplay+wordnet", and every light outside `printed` is ours. An answer the
annotator replaced because the clue gives another word is in `corrected`
({entry, was, now, date}), and one sent back to be solved again because no
parse supported it is in `reopened` (entry id -> the answer that was there),
once per entry. A model's answer marked against a write-up or another copy
that arrived later is in `graded` (entry id -> the copy's origin), so each
guess is marked once. Where the crossings refuted every such copy's answer and
ours stands, `refuted` (entry id -> those origins) says so: the light is graded,
and counts as nobody's but ours. A light a write-up's own file gave, kept by a later solve,
is listed there too. An origin in WRITEUP_KINDS is a write-up's word; any other
is the paper's (answer_sources). The detail keys imply the origin
(solution_origin_from_file) and check() holds `origin` to them. A Cyclops
puzzle is the ordinary mixed case: grid and clues from Private Eye, answers
from a fifteensquared write-up.

When the publisher later prints the key, the detail goes (drop_solution_detail)
and `origin` becomes "published". `previousOrigin` keeps the one fact nothing
else would: this grid was once our guess. It is written only when it differs
from `origin`.

`annotatedBy` says who wrote the hints: exact model ids ("claude-opus-5",
never the "opus" alias a script passed) or one of ANNOTATORS, in the order the
runs happened, each once. Present exactly when the puzzle has hints; a puzzle
annotated from scratch starts the list afresh. tools/apply_annotations.py
writes it, reading the model off the running session's transcript;
tools/build_authored_puzzle.py is told with --annotated-by.

WHAT IS NOT KNOWABLE IS WRITTEN AS UNKNOWN. An invented provenance is worse
than an absent one: absent, someone goes and looks; invented, nobody does.
"""
import datetime
import re
import sys
from urllib.parse import urlparse

import puzzle_schema
import disputed_square
import groups
from groups import cells, clue_holders, entry_id
import series as series_table

# One series for the whole shelf, with the book in the number (series.py:
# book_index * 1000 + position). Both questions — is this a book, and which
# volume is this puzzle — are asked of that table and never parsed out of the
# key.
is_book = series_table.is_book
volume_of = series_table.volume_of
position_of = series_table.position_of

# ---------------------------------------------------------------- the enums
#
# One dict per field. The key is the value that may appear in a puzzle file; the
# value is what it asserts. Nothing else may appear, and nothing outside this
# file may restate the list — check() validates against these dicts by
# membership (puzzle_integrity.py calls it), and puzzle_schema.py reads its
# enums from them.

GRID_ORIGINS = {
    "published": "the geometry is the publisher's own — read off the diagram or "
                 "the grid data the source shipped",
    "reconstructed": "no diagram was available; the black squares were derived "
                     "from the clue list's numbers and lengths by "
                     "tools/reconstruct_grid.py, or are those of the one filed "
                     "grid with the same lengths that its answers all cross in "
                     "(tools/known_grids.py). A reconstruction that satisfies "
                     "every clue can still differ from the grid the paper "
                     "printed, so this is a claim about OUR geometry, not theirs",
    "authored": "the grid is ours — set here, not by a publisher",
    "unknown": "the corpus cannot say which of the above it was",
}

SOLUTION_ORIGINS = {
    "published": "the answers arrived with the puzzle, from the publisher. "
                 "Ground truth",
    "writeup": "the publisher withheld the answers and they were taken from a "
               "third party's published solution write-up (fifteensquared, for "
               "Private Eye's Cyclops). A human solver's word, not the setter's",
    "model": "cold-solved HERE by a model, from the clues alone. OUR GUESS — "
             "self-consistent, crossing-checked, and still a guess",
    "authored": "we wrote the fill as well as the grid",
    "unsolved": "the puzzle carries no answers at all. Not ignorance — a fact: "
                "there is nothing here to be wrong about",
    "unknown": "the grid holds answers and nothing in the corpus establishes "
               "whether they are the publisher's or ours",
}

# Who wrote a puzzle's hints, when it was not a model. Everything else in
# `annotatedBy` is an exact model id and must match MODEL_ID.
ANNOTATORS = {
    "human": "written by hand by a person, with no model drafting them",
    "published": "taken from a published explanation of the puzzle (the "
                 "setter's or a blogger's), not written here",
    "unknown": "the hints are here and nothing that survives says who wrote "
               "them",
}

# An exact model id as the API reports it: claude-opus-5, claude-opus-5-5,
# claude-haiku-4-5-20251001. An alias ("opus") is refused, because it is a
# pointer that moves.
MODEL_ID = re.compile(r"claude-[a-z]+(?:-\d+)+")

# The model tools/author_trial.py and tools/grade_clues_judge.sh ask for unless told otherwise.
# A request, never a record: nothing may credit hints with it (tests/test_provenance.py refuses a
# new user), since the hint runs ask for an alias and the id behind it moves. The credit in
# annotatedBy is read off the session that wrote the hints (apply_annotations.session_model).
ANNOTATOR_MODEL = "claude-opus-5-5"
assert MODEL_ID.fullmatch(ANNOTATOR_MODEL)


def has_hints(puzzle):
    """Whether any light carries a hint an annotator wrote. A `seeClue` stamp (tools/see_clue.py) is
    code's, not a writer's: a puzzle holding only stamps has no one to credit in annotatedBy."""
    return any(e.get("annotation") and "seeClue" not in e["annotation"] for e in puzzle.get("entries") or [])


def credit_annotator(puzzle, who, had_hints):
    """The puzzle with `who` added to annotatedBy.

    `had_hints` is whether the file carried any hints BEFORE this write. When
    it did not, this run wrote every hint now in it, so the list restarts
    rather than keeping credits for hints that were removed.
    """
    if who not in ANNOTATORS and not MODEL_ID.fullmatch(who or ""):
        raise ValueError(f"{who!r} is neither an exact model id (claude-...) "
                         f"nor one of: " + ", ".join(sorted(ANNOTATORS)))
    credits = list(puzzle.get("annotatedBy") or []) if had_hints else []
    if who not in credits:
        credits.append(who)
    return place({**puzzle, "annotatedBy": credits})


# WHERE THE BYTES ACTUALLY CAME FROM — the publisher's own site, or somewhere
# else. source.url is the puzzle's CANONICAL page, the address a reader would
# cite, which is not always the address read: where the paper dropped the page
# it is recovered from a Wayback capture, and without this field a puzzle
# recovered from an archive looks identical to one fetched the morning it was
# published.
RETRIEVAL_CHANNELS = {
    "publisher": "read from the publisher's own live site or feed — source.url is "
                 "both the canonical address and the address actually fetched",
    "wayback": "the publisher no longer serves the page; it was recovered from a "
               "Wayback Machine capture. source.url is still the original "
               "address, which now 404s",
    "blog": "read from a third party's write-up rather than the publisher",
    "book": "read off a scanned and OCR'd printed book, not a web page at all",
    "newspaper": "read off a library's scan of the printed newspaper or magazine page "
                 "(the National Library of Australia's Trove, archive.org, Gale): clue "
                 "text from OCR, the grid from the page image. source.url is the page there",
    "authored": "not retrieved from anywhere — set in this repo",
    "dataset": "read from a third party's research dataset of the paper's clues and "
               "answers, not from the paper or a write-up. source.url is the dataset",
    "unknown": "the corpus cannot say which of the above it was",
}

#: The channels whose clue text is OCR of a printed page: there a clue can be
#: misread (source_rows.SOURCE_CLUE_WRONG mends a letter or two) or read onto
#: two lights, losing the other's (puzzle_integrity.check_duplicated_clues).
#: A publisher's feed, a blog and a capture serve each light's clue as text.
OCR_CHANNELS = ("newspaper", "book")

# The acquisition methods, named as the command that actually ran, each with the
# channel it reads through. The channel is a property of the TOOL, so it is
# stated here once and derived rather than stored twice — nothing may write a
# channel that disagrees with the tool that fetched it.
#
# A tool named here is a tool that exists — asserted by
# tests/test_provenance.py, which checks each one resolves to a file in
# tools/. "tools/fetch_metro.py --wayback" is a separate entry from
# "tools/fetch_metro.py" on purpose: it is the same script reading a different
# channel, and the flag is the only thing that distinguishes them.
ACQUIRED_BY = {
    "tools/fetch_puzzle.py": {
        "channel": "publisher", "what": "the Guardian's crossword JSON feed"},
    "tools/fetch_independent.py": {
        "channel": "publisher", "what": "puzzles.independent.co.uk's feed"},
    "tools/fetch_privateeye.py": {
        "channel": "publisher", "what": "private-eye.co.uk's .puz download"},
    "tools/fetch_globeandmail.py": {
        "channel": "publisher", "what": "theglobeandmail.com's puzzle feed"},
    "tools/fetch_times_feed.py": {
        "channel": "publisher",
        "what": "feeds.thetimes.co.uk, the JSON the Times's web crossword player reads"},
    "tools/fetch_observer.py": {
        "channel": "publisher",
        "what": "observer.co.uk, where the Everyman moved in 2025"},
    "tools/fetch_metro.py": {
        "channel": "publisher", "what": "metro.co.uk's live puzzle page"},
    "tools/fetch_ipaper.py": {
        "channel": "publisher",
        "what": "the i Paper's puzzle API, the JSON its inews.co.uk player reads"},
    "tools/fetch_nation.py": {
        "channel": "publisher", "what": "thenation.com's puzzle article pages"},
    "tools/fetch_metro.py --wayback": {
        "channel": "wayback", "what": "a Wayback capture of metro.co.uk, which "
                                      "only serves the current day"},
    "tools/fetch_wayback.py": {
        "channel": "wayback", "what": "a Wayback capture of a Guardian page the "
                                      "paper no longer serves"},
    "tools/fetch_telegraph.py": {
        "channel": "publisher",
        "what": "puzzlesdata.telegraph.co.uk, the Telegraph Puzzles app's data bucket"},
    "tools/fetch_fifteensquared.py": {
        "channel": "blog", "what": "a fifteensquared solution write-up"},
    "tools/file_cyclops_christmas.py": {
        "channel": "blog",
        "what": "a fifteensquared write-up's clues over the Eye's Christmas grid image (the filer is retired; filed puzzles keep this key)"},
    "tools/acquire_book.py": {
        "channel": "book",
        "what": "an archive.org book scan taken all the way to filed puzzles "
                "with no model in the loop"},
    "tools/file_penguin_puzzle.py": {
        "channel": "book",
        "what": "a scanned and OCR'd Penguin book (tools/borrow_book_texts.py -> "
                "tools/parse_penguin_book.py -> tools/reconstruct_grid.py -> "
                "a model solve)"},
    "tools/file_trove_puzzles.py": {
        "channel": "newspaper",
        "what": "a Canberra Times page on Trove (tools/fetch_trove.py): clues from "
                "the OCR, the grid read off the scan by tools/trove_grid.py or, "
                "where the scan disagrees with the clues, rebuilt from them"},
    "tools/file_archive_org_puzzles.py": {
        "channel": "newspaper",
        "what": "a page of The Times, the FT, the Guardian or the Telegraph in archive.org's scans "
                "(tools/fetch_archive_org_editions.py), or a Times page Paul saved from Gale's "
                "Times Digital Archive (tools/gale_inbox.py): "
                "clues where archive.org's OCR and RapidOCR agree, the grid read off the scan or "
                "rebuilt from the clues, answers off a later edition's solution grid"},
    "tools/azed_scans.py": {
        "channel": "newspaper",
        "what": "a 1970s SUNDAY magazine (Kolkata) page in the Digital Library of India's archive.org "
                "scans (tools/azed_scans.py): clues voted across the OCR readers, the barred grid "
                "read off the scan by tools/ios_barred.py, answers off the next page's solution grid"},
    "tools/nation_scans.py": {
        "channel": "newspaper",
        "what": "a 1943-69 page of The Nation in archive.org's scans of the magazine "
                "(tools/nation_scans.py): clues voted across the OCR readers, the blocked grid "
                "read off the scan by tools/listener_grid.py, answers off the next issue's "
                "printed solution list"},
    "tools/file_gale_listener.py": {
        "channel": "newspaper",
        "what": "a 1930s Listener page Paul saved from Gale's Listener Historical Archive "
                "(tools/gale_listener.py): clues voted across the OCR readers, the barred grid "
                "read off the scan by tools/listener_grid.py, answers off the later issue's "
                "printed report grid"},
    "tools/gale_jumbo_read.py": {
        "channel": "newspaper",
        "what": "a Times Jumbo cryptic page saved from Gale's Times Digital Archive "
                "(tools/gale_fetch.py): clues voted across the OCR readers and the VLM's column "
                "reads, the grid read off the scan by tools/trove_grid.py, answers off the later "
                "issue's printed solution grid"},
    "tools/gale_mephisto_read.py": {
        "channel": "newspaper",
        "what": "a Sunday Times Mephisto page saved from Gale's Sunday Times Historical Archive "
                "(tools/gale_fetch.py): clues voted across the OCR readers and the VLM's column "
                "reads, the 12x12 barred grid read off the scan (bars as tools/ios_barred.py sets them)"},
    "tools/gale_tls_read.py": {
        "channel": "newspaper",
        "what": "a TLS crossword page saved from Gale's TLS Historical Archive "
                "(tools/gale_fetch.py): clues voted across the OCR readers and the VLM's column "
                "reads, the 15x15 grid read off the scan by tools/trove_grid.py"},
    "tools/file_times_puzzles.py": {
        "channel": "blog",
        "what": "a times-for-the-times write-up's clue list and answers, the "
                "grid rebuilt from them by tools/times_grids.py"},
    "tools/file_telegraph_puzzles.py": {
        "channel": "blog",
        "what": "a bigdave44.com write-up's clue list and answers, the grid "
                "rebuilt from them by tools/times_grids.py"},
    "tools/file_cryptonite.py": {
        "channel": "dataset",
        "what": "the Cryptonite research dataset (github.com/aviaefrat/cryptonite), "
                "which holds the paper's clues and answers LOWERCASED with no grid "
                "or number: clue case restored by rule, the number forced by held "
                "neighbours, the grid rebuilt from the clue numbers and answers"},
    "tools/file_answer_lists.py": {
        "channel": "dataset",
        "what": "anagrammer.com's list of a dated puzzle's clues and answers, with no "
                "clue numbers, directions or counts: the number forced by held "
                "neighbours, the grid the one held grid the answers fill one way"},
    "tools/ft_puzzles.py": {
        "channel": "blog",
        "what": "a fifteensquared write-up's clue list and answers, the grid "
                "rebuilt from them by tools/times_grids.py's search"},
    "tools/azed_puzzles.py": {
        "channel": "blog",
        "what": "a fifteensquared write-up of the Observer's Azed: its clues and "
                "numbered answers, the bars rebuilt from them by "
                "tools/barred_grid.py's search"},
    "tools/andlit_azed.py": {
        "channel": "publisher",
        "what": "the Guardian's printable copy of the Observer's Azed, reached through "
                "andlit.org.uk's Azed index: clues and the barred grid read from the "
                "HTML print page or vector PDF, answers fifteensquared's"},
    "tools/genius_puzzles.py": {
        "channel": "publisher",
        "what": "the Guardian's printable Genius PDF on uploads.guim.co.uk, its "
                "clues and grid read from it, the answers fifteensquared's"},
    "tools/genius_posts.py": {
        "channel": "blog",
        "what": "a fifteensquared write-up that quotes every clue of a Guardian Genius the "
                "Guardian's site has no page for, the grid rebuilt from its numbers and entries"},
    "tools/tls_puzzles.py": {
        "channel": "publisher",
        "what": "the TLS's own page image of its crossword on www.the-tls.com, "
                "the grid read from its pixels and the clues by OCR, filed unsolved"},
    "tools/ft_pdf_puzzles.py": {
        "channel": "publisher",
        "what": "the FT's printable crossword PDF on media.ft.com (later im.ft-static.com, prod-upp-image-read.ft.com), its grid read "
                "from the vector art, answers from a fifteensquared write-up"},
    "tools/ft_pdf_puzzles.py --wayback": {
        "channel": "wayback",
        "what": "a Wayback copy of the FT's printable crossword PDF that "
                "media.ft.com no longer serves, answers from fifteensquared"},
    "tools/listener_puzzles.py": {
        "channel": "publisher",
        "what": "the Listener Team's archive PDFs on listenercrossword.com: clues, "
                "the grid's bars and the solution read from the vector pages"},
    "tools/listener_puzzles.py --wayback": {
        "channel": "wayback",
        "what": "a Wayback copy of the Times' Listener page for the clues and "
                "preamble, the answers from the Listener Team's solution notes and "
                "the grid rebuilt from them by tools/barred_grid.py's search"},
    "tools/indy_puzzles.py": {
        "channel": "blog",
        "what": "a fifteensquared write-up of an Independent puzzle older than "
                "its feed, the grid rebuilt by tools/times_grids.py's search"},
    "tools/file_georgeho_puzzles.py": {
        "channel": "blog",
        "what": "cryptics.georgeho.org's ODbL scrape of a times-for-the-times, "
                "fifteensquared or bigdave44 write-up, the grid rebuilt from its "
                "clues and answers by tools/times_grids.py"},
    "tools/file_livejournal_puzzles.py": {
        "channel": "blog",
        "what": "a times-for-the-times write-up still on its old LiveJournal and "
                "never moved to the WordPress blog, the grid rebuilt from its "
                "clues and answers by tools/times_grids.py"},
    "tools/build_authored_puzzle.py": {
        "channel": "authored", "what": "set here, not fetched"},
    "unknown": {
        "channel": "unknown",
        "what": "the file no longer records which tool wrote it and the corpus "
                "cannot narrow it to one"},
}

# ------------------------------------------------- what each source can be
#
# Keyed by (series, source.url host) because neither alone decides it: the
# Everyman is served BOTH from theguardian.com (by fetch_puzzle.py, and by
# fetch_wayback.py for the pages the Guardian dropped) and from observer.co.uk
# (by fetch_observer.py, from no. 4097 on), and theguardian.com serves three
# different series. The value is every tool that can legitimately produce that
# pair, primary first.
#
# This table exists because the tool a file claims is NOT reliable on its own:
# it can name the last tool to WRITE the file rather than the one that fetched
# it. So a globeandmail puzzle claiming fetch_puzzle.py is not a globeandmail
# puzzle fetched by fetch_puzzle.py — fetch_puzzle.py only knows the three
# Guardian series (its GUARDIAN_SERIES) and cannot reach theglobeandmail.com at
# all. The claim is believed when this table says it is possible, and overruled
# by the table when it is not.
ACQUISITION_BY_SOURCE = {
    ("cryptic", "www.theguardian.com"): ("tools/fetch_puzzle.py",),
    ("quiptic", "www.theguardian.com"): ("tools/fetch_puzzle.py",),
    ("everyman", "www.theguardian.com"): ("tools/fetch_puzzle.py",
                                          "tools/fetch_wayback.py"),
    ("everyman", "observer.co.uk"): ("tools/fetch_observer.py",),
    ("independent", "puzzles.independent.co.uk"): ("tools/fetch_independent.py",),
    ("indysunday", "puzzles.independent.co.uk"): ("tools/fetch_independent.py",),
    ("ipaper", "inews.co.uk"): ("tools/fetch_ipaper.py",),
    # Before the feed began (No 8,978) the only clue lists are fifteensquared's.
    ("independent", "fifteensquared.net"): ("tools/indy_puzzles.py",),
    ("indysunday", "fifteensquared.net"): ("tools/indy_puzzles.py",),
    # The FT's printable PDFs of 2006-2012, before fifteensquared printed clues.
    ("ftcryptic", "media.ft.com"): ("tools/ft_pdf_puzzles.py",
                                    "tools/ft_pdf_puzzles.py --wayback"),
    # From 2013 the same PDFs sit on im.ft-static.com, from 2018 on prod-upp-image-read.ft.com.
    ("ftcryptic", "im.ft-static.com"): ("tools/ft_pdf_puzzles.py",
                                        "tools/ft_pdf_puzzles.py --wayback"),
    ("ftcryptic", "prod-upp-image-read.ft.com"): ("tools/ft_pdf_puzzles.py",
                                                  "tools/ft_pdf_puzzles.py --wayback"),
    # A second series off fifteensquared, which BLOG_FILER names the FT's filer for.
    ("azed", "fifteensquared.net"): ("tools/azed_puzzles.py",),
    ("azed", "archive.org"): ("tools/azed_scans.py",),
    # The Guardian's printable copies, found through andlit.org.uk's index.
    ("azed", "www.theguardian.com"): ("tools/andlit_azed.py",),
    ("azed", "image.guardian.co.uk"): ("tools/andlit_azed.py",),
    ("azed", "static.guim.co.uk"): ("tools/andlit_azed.py",),
    ("azed", "uploads.guim.co.uk"): ("tools/andlit_azed.py",),
    ("genius", "www.theguardian.com"): ("tools/genius_puzzles.py",),
    ("genius", "fifteensquared.net"): ("tools/genius_posts.py",),
    ("tls", "www.the-tls.com"): ("tools/tls_puzzles.py", "tools/gale_tls_read.py"),
    ("nation", "www.thenation.com"): ("tools/fetch_nation.py",),
    ("nation", "archive.org"): ("tools/nation_scans.py", "tools/file_archive_org_puzzles.py"),
    ("listener", "www.listenercrossword.com"): ("tools/listener_puzzles.py",),
    ("listener", "www.thetimes.com"): ("tools/listener_puzzles.py --wayback",),
    ("listener", "go.gale.com"): ("tools/file_gale_listener.py",),
    # The same Gale page saved through the library portal (10-27: listener-4279 failed 42 times, 17:56-18:40,
    # for want of this row, as ("times", "abresearchportal.ca") below has one).
    ("listener", "abresearchportal.ca"): ("tools/file_gale_listener.py",),
    # The Times Jumbo pages tools/gale_jumbo_read.py files (its link.gale.com row is below).
    ("timesjumbo", "go.gale.com"): ("tools/gale_jumbo_read.py",),
    ("timesjumbo", "abresearchportal.ca"): ("tools/gale_jumbo_read.py",),
    # A Jumbo held only in a newspaper edition's scan (file_typed_pages --editions).
    ("timesjumbo", "archive.org"): ("tools/gale_jumbo_read.py",),
    ("cyclops", "www.private-eye.co.uk"): ("tools/fetch_privateeye.py", "tools/file_cyclops_christmas.py"),
    ("telegraph", "www.telegraph.co.uk"): ("tools/fetch_telegraph.py",),
    ("toughie", "www.telegraph.co.uk"): ("tools/fetch_telegraph.py",),
    ("sundaytel", "www.telegraph.co.uk"): ("tools/fetch_telegraph.py",),
    ("sundaytough", "www.telegraph.co.uk"): ("tools/fetch_telegraph.py",),
    # The Globe's print of the Quick (series.py `reprints`), filed as the Quick.
    ("timesquick", "www.theglobeandmail.com"): ("tools/fetch_globeandmail.py",),
    # The Quicks the blog wrote no clues for, from the Times's own player feed.
    ("timesquick", "feeds.thetimes.co.uk"): ("tools/fetch_times_feed.py",),
    ("times", "feeds.thetimes.co.uk"): ("tools/fetch_times_feed.py",),
    ("timesjumbo", "feeds.thetimes.co.uk"): ("tools/fetch_times_feed.py",),
    ("sundaytimes", "feeds.thetimes.co.uk"): ("tools/fetch_times_feed.py",),
    ("mephisto", "feeds.thetimes.co.uk"): ("tools/fetch_times_feed.py",),
    ("metro", "metro.co.uk"): ("tools/fetch_metro.py",
                               "tools/fetch_metro.py --wayback"),
    ("canberra", "trove.nla.gov.au"): ("tools/file_trove_puzzles.py",),
    ("times", "archive.org"): ("tools/file_archive_org_puzzles.py",),
    # A Times cryptic held only as the Canberra Times' reprint of it
    # (tools/fold_reprints.py files it under its original's id).
    ("times", "trove.nla.gov.au"): ("tools/file_trove_puzzles.py",),
    # A Guardian held only as the Canberra Times' reprint, numbered by its
    # date (tools/credit_canberra_reprints.py guardian_number), folded the same way.
    ("cryptic", "trove.nla.gov.au"): ("tools/file_trove_puzzles.py",),
    # The Times pages Paul saves from Gale (tools/gale_inbox.py): the
    # document's page there, or the library portal where none is named.
    ("times", "go.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("times", "abresearchportal.ca"): ("tools/file_archive_org_puzzles.py",),
    # The other papers' Gale pages (gale_inbox.OTHERS, tools/gale_fetch.py), whose
    # url is the document's link.gale.com permalink (gale_docs.PERMALINK); every
    # paper file_archive_org_puzzles.py's Gale Papers file needs its row.
    ("times", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("telegraph", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("ftcryptic", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("independent", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("sundaytimes", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("tls", "link.gale.com"): ("tools/file_archive_org_puzzles.py", "tools/gale_tls_read.py"),
    ("timesjumbo", "link.gale.com"): ("tools/gale_jumbo_read.py",),
    ("mephisto", "link.gale.com"): ("tools/gale_mephisto_read.py",),
    ("sundaytel", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("beelzebub", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    # Bars rebuilt from the blog's numbered answers (barred_grid.solve), clues as
    # the write-up quotes them.
    ("beelzebub", "fifteensquared.net"): ("tools/fetch_fifteensquared.py",),
    # The Prize Crosswords neither the blog nor the feed holds (ios_prize_route).
    ("indysunday", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("iosconcise", "link.gale.com"): ("tools/file_archive_org_puzzles.py",),
    ("ftcryptic", "archive.org"): ("tools/file_archive_org_puzzles.py",),
    ("cryptic", "archive.org"): ("tools/file_archive_org_puzzles.py",),
    ("telegraph", "archive.org"): ("tools/file_archive_org_puzzles.py",),
    # Ours: set in this repo and never fetched, so there is no url and no host.
    ("authored", ""): ("tools/build_authored_puzzle.py",),
    # The Cryptonite dataset's repo (tools/file_cryptonite.py, DATASET_HOSTS).
    ("telegraph", "github.com"): ("tools/file_cryptonite.py",),
    ("sundaytel", "github.com"): ("tools/file_cryptonite.py",),
    ("times", "github.com"): ("tools/file_cryptonite.py",),
    ("sundaytimes", "github.com"): ("tools/file_cryptonite.py",),
    ("timesquick", "github.com"): ("tools/file_cryptonite.py",),
}
#: Hosts of clue datasets with no grid: every puzzle off one is rebuilt.
DATASET_HOSTS = {"github.com", "www.anagrammer.com"}
for _series in ("telegraph", "sundaytel", "toughie", "times", "cryptic"):
    ACQUISITION_BY_SOURCE[(_series, "www.anagrammer.com")] = ("tools/file_answer_lists.py",)
#: The tool that files a blog series' puzzles, by the blog it reads. A series
#: naming a blog missing here fails at import.
BLOG_FILER = {"timesforthetimes.co.uk": "tools/file_times_puzzles.py",
              "fifteensquared.net": "tools/ft_puzzles.py",
              "bigdave44.com": "tools/file_telegraph_puzzles.py"}
# Book series (series.is_book) all arrive the same way, so they are generated
# rather than typed — a book added to tools/data/books.json must not also need
# adding here.
for _series in series_table.SERIES:
    if is_book(_series):
        ACQUISITION_BY_SOURCE[(_series, "archive.org")] = (
            "tools/file_penguin_puzzle.py", "tools/acquire_book.py")
    if "blog" in series_table.meta(_series):
        _blog = series_table.meta(_series)["blog"]
        ACQUISITION_BY_SOURCE.setdefault((_series, _blog), (BLOG_FILER[_blog],))
# A newspaper puzzle whose held copy came out of a book: the book file is
# renamed to the paper's number, and keeps the route its clues were read by.
for _series in ("toughie", "listener"):
    ACQUISITION_BY_SOURCE[(_series, "archive.org")] = ("tools/acquire_book.py",)
#: The write-up hosts cryptics.georgeho.org scraped, each with the series
#: tools/file_georgeho_puzzles.py files from it.
GEORGEHO_HOSTS = {
    "times-xwd-times.livejournal.com": ("times", "timesquick", "timesjumbo",
                                        "sundaytimes", "timesclub", "tls", "mephisto"),
    "www.fifteensquared.net": ("cryptic", "everyman", "independent", "indysunday"),
    "bigdave44.com": ("telegraph", "toughie", "sundaytel", "sundaytough"),
}
for _host, _names in GEORGEHO_HOSTS.items():
    for _series in _names:
        ACQUISITION_BY_SOURCE[(_series, _host)] = (
            ACQUISITION_BY_SOURCE.get((_series, _host), ())
            + ("tools/file_georgeho_puzzles.py",))
ACQUISITION_BY_SOURCE[("timesclub", "times-xwd-times.livejournal.com")] += (
    "tools/file_livejournal_puzzles.py",)

# Series whose grid geometry is NOT the publisher's. Everything absent here is
# "published", and that is checked rather than assumed: the book filers and
# the blog filers are the only tools that BUILD a puzzle out of
# reconstruct_grid.py's output (grid_origin below) — every other fetcher parses
# a grid the source shipped, and puzzle_integrity.py's use of reconstruct_grid
# is a check on geometry that already exists, not a source of it.
GRID_ORIGIN_BY_SERIES = {"authored": "authored"}
#: Series whose filer says per puzzle whether the grid was read off the page or
#: rebuilt from the clues, so the file's own gridOrigin is kept. A newspaper
#: scan's filer says so for every series it files into.
GRID_ORIGIN_PER_PUZZLE = {"canberra", "cyclops", "ftcryptic", "genius", "listener"}

# ------------------------------------------------------ book-sourced puzzles
#
# A puzzle out of a book has no URL that identifies IT — archive.org's item page
# is the whole 150-leaf scan, the same link for all sixty puzzles in the volume.
# So the book block carries what actually pins the puzzle down: which scan,
# which volume, and the puzzle's number within that volume.
#
# Nothing about the book is kept here: series.py holds it, and this module
# reads it through series.book_title/scan_identifier/volume_of. Two tables
# keyed by volume can only drift, and a puzzle whose source.url names one book
# while its source.book names another is exactly what that drift looks
# like.
def book_of(series, number):
    """The book block for one book-sourced puzzle, or None.

    Takes the number as well as the series because the book is in the number
    — the series is the whole shelf — and every field below is the book's, not
    the shelf's.

    A book series with no recorded scan raises. There is no placeholder
    identifier: a file saying "unknown" reads afterwards as a fact about the
    book rather than a gap, and it is a gap a human has to close by looking the
    volume up.
    """
    if not is_book(series):
        return None
    identifier = series_table.scan_identifier(series, number)
    if not identifier:
        raise ValueError(
            f"{series} volume {volume_of(series, number)} has no archive.org "
            f"identifier in tools/data/books.json — look up its own scan and set "
            f"it there; filing it without one makes the puzzle cite a book it did "
            f"not come from")
    book = {
        "identifier": identifier,
        "title": series_table.book_title(series, number),
        "volume": volume_of(series, number),
    }
    if book["volume"] is None:  # a standalone book prints no number
        del book["volume"]
    return book


# ------------------------------------------------------------ the file shape
#
# Key order is the schema's (puzzle_schema.order), not listed here.
SOURCE_REQUIRED = ("publisher", "retrievedFrom", "acquiredBy", "acquiredOn",
                   "gridOrigin")
SOLUTION_DETAIL = puzzle_schema.SOLUTION_DETAIL
DETAIL_REQUIRED = puzzle_schema.DETAIL_REQUIRED

ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def source_url(puzzle):
    return (puzzle.get("source") or {}).get("url")


def host_of(url):
    return urlparse(url or "").netloc


def series_of_id(pid):
    """The series from the id, which every puzzle states — see series.parse_id,
    which this defers to. check() holds the `series` field to it."""
    series, _ = series_table.parse_id(pid)
    return series or "cryptic"


def acquired_by(series, url, claimed):
    """Which tool fetched this, from the (series, host) table and the claim.

    `claimed` is the tool the file itself names. It is taken when the table
    agrees it is possible for this source. When it is not — because a later
    tool overwrote it — the table decides, and it can only decide when the
    source admits exactly one tool. Two candidates and a claim naming neither
    is genuinely unrecoverable: "unknown".
    """
    candidates = ACQUISITION_BY_SOURCE.get((series, host_of(url)))
    if not candidates:
        return "unknown"
    if claimed in candidates:
        return claimed
    return candidates[0] if len(candidates) == 1 else "unknown"


#: solutions.blog: the write-up sites answers are taken from.
WRITEUP_KINDS = ("fifteensquared", "timesforthetimes", "bigdave44")


def solution_detail(puzzle):
    """The keys of `solutions` that back a non-published origin; {} when none."""
    solutions = puzzle.get("solutions") or {}
    return {k: solutions[k] for k in SOLUTION_DETAIL if k in solutions}


def writeup_keyed(puzzle):
    """Whether the puzzle's answer key is a blog's write-up: read off a blog
    (source.retrievedFrom) or answered from one (solutions.blog). A model never
    solves such a grid: a light the write-up left blank is a parser miss to
    mend, or stays blank, and a model fill would badge every answer unverified.
    The solve gate (apply_solution.check_writeup), this module's check() and
    the solve queues (puzzle_io.cold_solvable, via the index row) all ask
    this.

    Not so of a partial key (solutions.partial, see partial_lights): a blog
    that left a light or two out on purpose (Times for the Times does) is
    keyed except for the lights it lists, and a model may fill exactly
    those. Once one has, solutions.leftOut lists them (left_out)."""
    if partial_lights(puzzle) or left_out(puzzle):
        return False
    return ("blog" in solution_detail(puzzle)
            or (puzzle.get("source") or {}).get("retrievedFrom") == "blog")


def held_writeup_keyed(record):
    """writeup_keyed for a puzzle still held as clues alone (clues_only/): the
    puzzle it promotes to is stamped retrievedFrom by the tool that acquired the
    record, so a blog channel there is a blog-keyed grid, which apply_solution
    would refuse every model fill of. The held-side twin of writeup_keyed."""
    return channel_of((record.get("source") or {}).get("acquiredBy")) == "blog"


def partial_lights(puzzle):
    """The entry ids solutions.partial lists: the lights a blog's write-up
    deliberately left out, still blank in the file; [] when the key is whole.
    The blog's other answers are in the grid and stay as printed."""
    blanks = {entry_id(e) for e in puzzle.get("entries") or [] if not (e.get("solution") or "").strip()}
    listed = (puzzle.get("solutions") or {}).get("partial")
    # A listed light the file already answers is done, not open; every blank
    # must be listed or the key is not a partial one.
    if not isinstance(listed, list) or not blanks <= set(listed):
        return []
    return [i for i in listed if i in blanks]


def left_out(puzzle):
    """The entry ids solutions.leftOut lists: on a puzzle read off a blog, the lights its write-up gave no answer
    for and a model's solve filled (apply_solution). Every other answer in the grid stays credited to who gave it
    (uncredited), so none of the blog's reads as ours. [] on any other puzzle."""
    listed = (puzzle.get("solutions") or {}).get("leftOut")
    return listed if isinstance(listed, list) and "model" in solution_detail(puzzle) else []


def uncredited(puzzle):
    """The answered lights outside left_out(puzzle) that no source is credited with: a write-up or another copy
    (solutions.graded), the paper (printed) or a person's reading of the print (hand)."""
    held = {**((puzzle.get("solutions") or {}).get("graded") or {}), **printed_answers(puzzle), **hand_lights(puzzle)}
    return sorted(entry_id(e) for e in puzzle.get("entries") or []
                  if (e.get("solution") or "").strip() and entry_id(e) not in held
                  and entry_id(e) not in left_out(puzzle))


def model_partial(puzzle):
    """The blank lights of a model's solve (solutions.partial beside solutions.model): lights the
    solve was refused for (apply_solution.partial_plan) and the solve queues must not offer again.
    [] for a blog's partial key, whose blank lights a solve does fill."""
    return partial_lights(puzzle) if "model" in solution_detail(puzzle) else []


def set_aside(puzzle):
    """{entry id: word} solutions.setAside lists: lights a scan's answer was read wrong at, where the solve's
    fill could not prove what was printed (apply_solution.answer_typos). The word is never that light's answer."""
    listed = (puzzle.get("solutions") or {}).get("setAside")
    return listed if isinstance(listed, dict) else {}


def hand_lights(puzzle):
    """The entry ids solutions.hand lists: lights a person read off the paper's printed solution
    grid by eye (tools/hand_answers.py). Their answers are the print's, certain; no reread, repair
    or merge changes or drops them. {} date map when none, the key unset."""
    listed = (puzzle.get("solutions") or {}).get("hand")
    return listed if isinstance(listed, dict) else {}


def on_grid(puzzle, item):
    """Whether the answer of an offGrid line can be read in the puzzle's own grid: a line of an `openGrid` or `columnWords` page,
    whose lights are its rows and name no clue, which the check of its form finds there (open_grid.faults, column_words.faults).
    Not one the page keeps out of the grid (`notEntered`), nor one entered altered, but for a word only turned round: where the clue
    `builds` the letters entered, in an order of their own (Listener 2140), the grid does not tell the word.
    A word entered with a sign is told where the printed solution lists it beside the grid (unannounced_signs.printed)."""
    import unannounced_signs   # here, for it reads source_rows, which imports puzzle_io, which imports this
    change = item.get("alteration") or {}
    steps = change.get("steps") or []
    return bool("openGrid" in puzzle or "columnWords" in puzzle) and not item.get("notEntered") \
        and (not change or "builds" not in change and [s.get("op") for s in steps] == ["reversal"] or unannounced_signs.printed(puzzle, item))


def unprinted_lines(puzzle, shown=()):
    """The ids of the answered offGrid lines whose answer a printed solution does not show: no light holds it, its squares
    (`path`, `cells`) do not spell it, the grid does not (on_grid), the page's own numbers do not prove it (solutions.visits,
    solutions.placed), no person read it beside the grid (solutions.hand), and it is not in `shown`. Of a line
    entered altered its squares do not show it: they hold what was entered, not the word the clue leads to. Nor do they where the
    page sorts an answer's letters into diagrams (open_grid.sorted_count): each shows its own letters, and none how they mix; nor in the piece of a `pentominoes` page,
    which shows an answer's characters in no order."""
    lit, detail = groups.line_lights(puzzle), puzzle.get("solutions") or {}
    if "visits" in detail or "placed" in detail:
        return []
    import open_grid    # here, for it reads source_rows, which imports puzzle_io, which imports this
    mixed = "openGrid" in puzzle and (open_grid.sorted_count(puzzle) or open_grid.way_of(puzzle) == "pentominoes")
    return [cid for cid, item in groups.off_grid(puzzle)
            if item.get("solution") and cid not in hand_lights(puzzle) and not lit.get(int(cid.split("-")[0]))
            and (mixed or not on_grid(puzzle, item)
                 and (item.get("alteration") or not (cid in shown or item.get("path") or item.get("cells"))))]


def restored_lights(puzzle):
    """{entry id: answer} solutions.restored lists: lights a clearing rule (lone_cleared, guessed_cleared) blanked and a
    reviewer put back, the word the review stood behind. Not an eye-read of the print (solutions.hand): it says only that
    the rule's verdict was looked at and overruled for that very word, so the rule leaves it alone and a different word in
    the light is the rule's again. {} when none."""
    listed = (puzzle.get("solutions") or {}).get("restored")
    return listed if isinstance(listed, dict) else {}


def printed_answers(puzzle):
    """Entry id -> the answer its source printed. Unless a model solved the
    grid, every answer in it is the source's (the paper's, or a write-up's);
    under a model's solve, the ones the detail's `printed` lists."""
    if "model" not in solution_detail(puzzle):
        return {entry_id(e): e["solution"] for e in puzzle.get("entries") or []
                if e.get("solution")}
    return key_corrected(puzzle.get("id"), (puzzle.get("solutions") or {}).get("printed") or {})


def reordered(read, held):
    """Whether `read`, off a write-up's line, is `held`'s letters in another order: the line shows the anagram's
    fodder or a reversal, not another answer."""
    return bool(read and held and read != held and sorted(read) == sorted(held))


#: What a parser takes off a line that only points at another light ("See 5 across").
POINTER_READ = re.compile(r"SEE[DN]?(?:ACROSS|DOWN|AC|DN)?")


def refuted_lights(puzzle):
    """Entry id -> the copies whose answer there the crossings refuted (solutions.refuted): the word in
    the grid is ours, not theirs. {} when none."""
    return (puzzle.get("solutions") or {}).get("refuted") or {}


def writeup_answers(puzzle):
    """Entry id -> the write-up that gave the answer in it: the lights solutions.graded marks with a blog. A
    write-up's own file that marks none took every answer it holds from that blog, but for those a person
    read off the print (solutions.hand). Such an answer is the blog's, never the paper's: a model's solve
    keeps it in `graded`, not in `printed`, and may not change it."""
    graded = (puzzle.get("solutions") or {}).get("graded") or {}
    answered = [entry_id(e) for e in puzzle.get("entries") or [] if (e.get("solution") or "").strip()]
    blog = solution_detail(puzzle).get("blog")
    if blog and not graded:
        graded = {eid: blog for eid in answered if eid not in hand_lights(puzzle)}
    refuted = refuted_lights(puzzle)
    return {eid: graded[eid] for eid in answered
            if eid in graded and eid not in refuted and set(graded[eid].split("+")) & set(WRITEUP_KINDS)}


def model_answers(puzzle):
    """Entry id -> what the model put there (None for a light it left blank),
    for every light of a model's solve that no source has printed and no copy
    has graded yet: the guesses a newly arrived key or write-up still marks.
    {} when a model did not solve the grid."""
    if "model" not in solution_detail(puzzle):
        return {}
    done = {**printed_answers(puzzle), **((puzzle.get("solutions") or {}).get("graded") or {})}
    return {entry_id(e): e.get("solution") for e in puzzle.get("entries") or []
            if entry_id(e) not in done}


#: At most this many answers of ours, beside printed ones, and the puzzle is "mostly verified".
FEW_UNVERIFIED = 2


def answer_sources(puzzle):
    """(paper, writeup): whose word each answered light has beside any solve of ours. `paper` is the set of entry
    ids the paper's own answers settle: printed (printed_answers), or graded against any copy that is not a
    write-up (the paper's page, its print, a reprint). `writeup` is entry id -> the write-up(s) that gave the
    answer, for the lights only write-ups stand behind (writeup_answers, graded or printed by no other copy).
    The two are disjoint; a light in neither is ours. Every wording that counts them reads this."""
    graded = (puzzle.get("solutions") or {}).get("graded") or {}
    answered = {entry_id(e) for e in puzzle.get("entries") or [] if (e.get("solution") or "").strip()}
    writeup = {eid: blogs for eid, blogs in writeup_answers(puzzle).items()
               if set(blogs.split("+")) <= set(WRITEUP_KINDS)}
    confirmed = set(printed_answers(puzzle)) | (set(graded) - set(refuted_lights(puzzle)))
    paper = (answered & confirmed) - set(writeup)
    return paper, writeup


def unverified(puzzle):
    """What a reader is told about the answers a model solved, or None when none
    of the answers on the grid is ours (no model solve, or every light it filled is
    one the paper or a write-up stands behind).

    {"kind", "paper", "writeup", "blogs", "ours"}: `paper` and `writeup` count the
    answered lights of each (answer_sources), `blogs` names the write-ups counted,
    `ours` counts the other answered lights. `kind` is
      "prize"  a recent puzzle of a paper that still prints its key later: the
               nightly refresh is still asking (fetch_puzzle.still_worth_refreshing);
      "never"  a series no key is ever printed for (series.official_key);
      "few"    ours is one or two answers beside a confirmed rest;
      "scan"   anything else: an older puzzle whose printed solution we have not found.
    The index's solutionsUnofficial is True, or "prize" / "few" for those two kinds
    (index_kind), and shim_facts carries the counts to the puzzle page."""
    detail = solution_detail(puzzle)
    if "model" not in detail:
        return None
    paper, writeup = answer_sources(puzzle)
    ours = [entry_id(e) for e in puzzle.get("entries") or []
            if (e.get("solution") or "").strip() and entry_id(e) not in paper and entry_id(e) not in writeup]
    if not ours:
        return None
    n = len(paper) + len(writeup)
    if detail.get("officialKey") == "never":
        kind = "never"
    else:
        from fetch_puzzle import still_worth_refreshing
        if still_worth_refreshing(puzzle) and not n:
            kind = "prize"
        elif n and len(ours) <= FEW_UNVERIFIED:
            kind = "few"
        else:
            kind = "scan"
    return {"kind": kind, "paper": len(paper), "writeup": len(writeup),
            "blogs": sorted({b for v in writeup.values() for b in v.split("+")}), "ours": len(ours)}


def index_kind(puzzle):
    """The index row's solutionsUnofficial: False where no answer is ours, "prize" or
    "few" for those kinds of unverified (the badge words them differently), else True."""
    u = unverified(puzzle)
    return False if u is None else u["kind"] if u["kind"] in ("prize", "few") else True


def shim_facts(puzzle):
    """What the browser's copy of the puzzle holds of unverified(): printedAnswers (how many answers the paper's
    own settle), writeupAnswers and writeupFrom (how many a write-up gave, and which), each only where it counts
    some and some answers are ours. {} otherwise."""
    u = unverified(puzzle)
    if not u:
        return {}
    return {**({"printedAnswers": u["paper"]} if u["paper"] else {}),
            **({"writeupAnswers": u["writeup"], "writeupFrom": u["blogs"]} if u["writeup"] else {})}


def solve_note(puzzle):
    """The line under the puzzle's title that says which answers are our own solve, "" where none is. In the words
    of app-picker.js's unverifiedNote(), which it is to replace (tests/test_browser_marks.py holds the two
    together); "few" needs none of its own, as it always has confirmed answers to count."""
    u = unverified(puzzle)
    if not u:
        return ""
    if u["kind"] == "prize":
        return ("This is a recent prize puzzle: the paper publishes its answers about a week after the puzzle. These are "
                "our own answers until then. They fit every crossing, but the paper hasn't confirmed them. When its "
                "answers come out, this page switches to them.")
    paper, writeup, ours = u["paper"], u["writeup"], u["ours"]
    if not paper and not writeup:
        return ("We haven't found this paper's printed solution, so these answers are our own solve. They fit every "
                "crossing, but aren't confirmed.")
    total = paper + writeup + ours
    blogs = u["blogs"]
    gave = f"the {' and '.join(blogs)} write-ups give" if len(blogs) > 1 else f"{''.join(blogs)}'s write-up gives"
    who = (f"The paper's own answers confirm {paper} of {total}" + (f" and {gave} {writeup} more" if writeup else "")
           if paper else f"{gave[0].upper()}{gave[1:]} {writeup} of {total}")
    one = ours == 1
    return (f"{who}; the other {ours} {'is' if one else 'are'} our own solve. {'It fits' if one else 'They fit'} the "
            f"crossings but {'isn' if one else 'aren'}'t confirmed.")


def key_corrected(pid, printed):
    """`printed` with SOURCE_ANSWER_WRONG's letters in place of the key's
    misprints: a misprint is not the answer the paper meant, and a row added
    after the fill recorded `printed` must still win over it."""
    from fetch_puzzle import SOURCE_ANSWER_WRONG   # the old name: a new one here moves the index row's code key
    out = dict(printed)
    for eid, answer in printed.items():
        row = SOURCE_ANSWER_WRONG.get((pid, eid))
        if row and row[0] == answer:
            out[eid] = row[1]
    return out


#: The count apply_solution.py writes into `check` when it filled around answers
#: the paper printed; `printed` must then list that many.
PRINTED_COUNT = re.compile(r"agrees with the (\d+) answers the paper printed")


def check_answer_detail(puzzle):
    """Findings for `printed`, `corrected` and `reopened` against the grid."""
    findings = []
    solutions = puzzle.get("solutions") or {}
    grid = {entry_id(e): e.get("solution") or "" for e in puzzle.get("entries") or []}
    printed = solutions.get("printed")
    if printed is not None and not (isinstance(printed, dict) and printed):
        findings.append(f"solutions.printed is {printed!r} — want entry id -> answer")
        printed = {}
    printed = key_corrected(puzzle.get("id"), printed or {})
    for eid, answer in printed.items():
        if eid not in grid:
            findings.append(f"solutions.printed names {eid}, which is not an entry")
        elif grid[eid] != answer:
            findings.append(f"{eid}: the paper printed {answer} but the grid has "
                            f"{grid[eid] or 'nothing'} — a printed answer is ground "
                            f"truth and nothing writes over it")
    m = PRINTED_COUNT.search(str(solutions.get("check") or ""))
    if m and len(printed) != int(m[1]):
        findings.append(f"solutions.check says the fill agrees with {m[1]} printed "
                        f"answers but solutions.printed lists {len(printed)}")
    corrected = solutions.get("corrected")
    if corrected is not None and not (isinstance(corrected, list) and corrected):
        findings.append(f"solutions.corrected is {corrected!r} — want a list")
        corrected = []
    for c in corrected or []:
        if not (isinstance(c, dict) and set(c) == {"entry", "was", "now", "date"}):
            findings.append(f"solutions.corrected has {c!r} — want entry, was, now, date")
        elif c["entry"] not in grid:
            findings.append(f"solutions.corrected names {c['entry']}, which is not an entry")
        elif c["entry"] in printed:
            findings.append(f"solutions.corrected changes {c['entry']}, whose answer "
                            f"the paper printed")
        elif c["was"] == c["now"]:
            findings.append(f"solutions.corrected {c['entry']} changes nothing")
    graded = solutions.get("graded")
    if graded is not None and not (isinstance(graded, dict) and graded):
        findings.append(f"solutions.graded is {graded!r} — want entry id -> the copy it was "
                        f"graded against")
        graded = {}
    for eid in graded or {}:
        if eid not in grid:
            findings.append(f"solutions.graded names {eid}, which is not an entry")
        elif eid in printed:
            findings.append(f"solutions.graded marks {eid}, whose answer the paper printed")
    refuted = solutions.get("refuted")
    if refuted is not None and not (isinstance(refuted, dict) and refuted):
        findings.append(f"solutions.refuted is {refuted!r} — want entry id -> the refuted copies")
        refuted = {}
    for eid in refuted or {}:
        if eid not in (graded or {}):
            findings.append(f"solutions.refuted names {eid}, which solutions.graded does not mark")
    reopened = solutions.get("reopened")
    if reopened is not None and not (isinstance(reopened, dict) and reopened):
        findings.append(f"solutions.reopened is {reopened!r} — want entry id -> answer")
        reopened = {}
    for eid in reopened or {}:
        if eid not in grid:
            findings.append(f"solutions.reopened names {eid}, which is not an entry")
        elif eid in printed:
            findings.append(f"solutions.reopened sends {eid} to be solved again, "
                            f"but the paper printed its answer")
    aside = solutions.get("setAside")
    if aside is not None and not (isinstance(aside, dict) and aside):
        findings.append(f"solutions.setAside is {aside!r} — want entry id -> the misread word")
    for eid, word in set_aside(puzzle).items():
        if eid not in grid:
            findings.append(f"solutions.setAside names {eid}, which is not an entry")
        elif grid[eid] == word and eid not in hand_lights(puzzle):
            findings.append(f"solutions.setAside has {word} as a misread at {eid}, but the light holds it")
    looked = solutions.get("looked")
    if looked is not None and not (isinstance(looked, dict) and looked):
        findings.append(f"solutions.looked is {looked!r} — want entry id -> {{answer, sure, flag}}")
        looked = {}
    for eid, rec in (looked or {}).items():
        if eid not in grid:
            findings.append(f"solutions.looked names {eid}, which is not an entry")
        elif eid in printed:
            findings.append(f"solutions.looked second-solved {eid}, whose answer the paper printed")
        elif not (isinstance(rec, dict) and isinstance(rec.get("answer"), str) and isinstance(rec.get("sure"), int)
                  and isinstance(rec.get("flag"), bool) and set(rec) <= {"answer", "sure", "flag", "now"}):
            findings.append(f"solutions.looked {eid} is {rec!r} — want answer, sure, flag (and now once re-solved)")
    return findings


def drop_second_looks(puzzle, taken=None):
    """Take the lights `taken` (default: every light solutions.printed lists) out of `puzzle`'s solutions.looked and
    solutions.reopened, in place: check() refuses a second-solve (or a re-solve ticket) on a light whose answer the
    paper printed, and the print settles what that record doubted. write_puzzle_file does it for every filer, so a
    re-read that brings printed answers to a model-solved puzzle is written, not refused whole (tools/nation_key.py
    and tools/mark_printed_from_readings.py did it by hand). Returns the lights dropped."""
    sol = puzzle.get("solutions") or {}
    if taken is None:
        printed = sol.get("printed")
        taken = printed if isinstance(printed, dict) else ()
    dropped = set()
    for field in ("looked", "reopened"):
        held = sol.get(field)
        if isinstance(held, dict):
            for lid in taken:
                if held.pop(lid, None) is not None:
                    dropped.add(lid)
            if not held:
                del sol[field]
    return dropped


def with_solution_detail(puzzle, detail):
    """The puzzle with its solution detail replaced by `detail` ({} drops it).

    `origin` and `previousOrigin` are kept for stamp() to re-derive, which is
    how a grid replaced by the publisher's key remembers it was once a guess.
    """
    solutions = {k: v for k, v in (puzzle.get("solutions") or {}).items()
                 if k not in SOLUTION_DETAIL}
    return {**puzzle, "solutions": {**solutions, **detail}}


def drop_solution_detail(puzzle):
    return with_solution_detail(puzzle, {})


def solution_origin_from_file(puzzle):
    """The solution origin the file's OWN contents establish, or None.

    None means the file does not settle it — it holds answers and no solution
    detail, which check() allows to be "published", "unknown" or "authored".
    """
    if not any((e.get("solution") or "").strip() for e in puzzle.get("entries") or []):
        return "unsolved"
    detail = solution_detail(puzzle)
    if "blog" in detail:
        return "writeup"
    if "model" in detail:
        return "model"
    return None


def grid_per_puzzle(series, tool):
    """Whether a puzzle's own gridOrigin stands: its series' filer, or the
    newspaper scan filer that `tool` is, says per puzzle whether the grid was
    read off the page or rebuilt from the clues."""
    return series in GRID_ORIGIN_PER_PUZZLE or channel_of(tool) == "newspaper"


def grid_origin(series, url=None):
    """A book or blog puzzle's geometry was worked out from its clue list;
    everything else arrives with the grid the source published. The source's
    host decides as well as the series: a series whose own feed ships grids
    can hold puzzles read off a blog (the Independent before its feed began),
    and a blog series can hold puzzles read off its publisher's feed (the
    Telegraph's bucket, tools/fetch_telegraph.py)."""
    host = host_of(url)
    if is_book(series) or host in BLOG_FILER or host in GEORGEHO_HOSTS or host in DATASET_HOSTS:
        return "reconstructed"
    if "blog" in series_table.meta(series) and not any(
            channel_of(t) == "publisher" for t in ACQUISITION_BY_SOURCE.get((series, host), ())):
        return "reconstructed"
    return GRID_ORIGIN_BY_SERIES.get(series, "published")


def channel_of(tool):
    """The retrieval channel a tool reads through."""
    return ACQUIRED_BY.get(tool, ACQUIRED_BY["unknown"])["channel"]


#: The `source` keys derive() cannot work out and carries from the file as they
#: are: a Metro puzzle's PuzzleMe id, the London Times puzzle a Canberra Times
#: one reprints, and the other papers' prints of this one. Every other key in
#: the schema's `source` is derived.
SOURCE_CARRIED = ("feedId", "reprintOf", "reprintedIn", "articleUnread", "readNote")


def derive(puzzle, claimed, acquired_on, previously=None):
    """The `source`, `solutions` and `annotatedBy` for a puzzle, from what is
    actually knowable.

    `claimed` is the tool the file already names as its acquirer; `acquired_on`
    is the ISO date the file first appeared in git, or None; `previously` is the
    origin this grid's answers had BEFORE the ones in it now — "model" for a
    grid we cold-solved and the paper has since confirmed, which only git
    remembers. Everything else comes off the puzzle and the tables above. Pure
    — it reads no files and no clock, so a written puzzle derives to itself.
    """
    series = series_of_id(puzzle["id"])
    old_source = puzzle.get("source") or {}
    old_solutions = puzzle.get("solutions") or {}
    tool = acquired_by(series, old_source.get("url"), claimed)
    source = {
        "publisher": series_table.publisher(series, puzzle["number"]),
        "url": old_source.get("url"),
        "retrievedFrom": channel_of(tool),
        "acquiredBy": tool,
        "acquiredOn": acquired_on if acquired_on else "unknown",
        "gridOrigin": (old_source["gridOrigin"] if grid_per_puzzle(series, tool)
                       and old_source.get("gridOrigin") in GRID_ORIGINS
                       else grid_origin(series, old_source.get("url"))),
        **{k: old_source.get(k) for k in SOURCE_CARRIED},
    }
    book = book_of(series, puzzle["number"]) if is_book(series) else None
    if book:
        # The book's own number, not the file's: the file's carries the book
        # (series.py, book_index * 1000 + position) and the book prints No 18.
        book["numberInBook"] = position_of(series, puzzle["number"])
        source["book"] = book
    source = {k: v for k, v in source.items() if v is not None}

    origin = solution_origin_from_file(puzzle) or (
        "authored" if series == "authored" else
        old_solutions.get("origin") if old_solutions.get("origin") in
        ("unknown", "authored") else "published")
    solutions = {"origin": origin}
    # Carried across, not re-derived: which grids were once model-solved is
    # in no file but this one, and
    # the write that replaces a model fill is the last thing that knows it was
    # one. Only written when it differs from where the answers stand now.
    previously = (previously or old_solutions.get("previousOrigin")
                  or (old_solutions.get("origin") == "model" and "model"))
    if previously and previously != origin:
        solutions["previousOrigin"] = previously
    if origin in DETAIL_REQUIRED:
        solutions.update(solution_detail(puzzle))
    # A hand-read mark is the file's whatever its origin (it is no detail backing a claim the answers are
    # not the publisher's, so SOLUTION_DETAIL leaves it out): kept on every write, or a reread overwrites it.
    if hand_lights(puzzle):
        solutions["hand"] = hand_lights(puzzle)
    # A restored mark is the file's too (restored_lights): kept on every write, or the next reread's clearing rule blanks the word again.
    if restored_lights(puzzle):
        solutions["restored"] = restored_lights(puzzle)
    # How the printed solution was known for this puzzle's, its number blurred (hand_answers.named_by_letters)
    if origin == "published" and (puzzle.get("solutions") or {}).get("namedByLetters"):
        solutions["namedByLetters"] = puzzle["solutions"]["namedByLetters"]
    # The squares the print leaves unread, proved from their lights' sums (proved_squares.py)
    if origin == "published" and (puzzle.get("solutions") or {}).get("proved"):
        solutions["proved"] = puzzle["solutions"]["proved"]
    # The square of the print its readers cannot agree on, and every reading of it (disputed_square.py)
    if origin == "published" and (puzzle.get("solutions") or {}).get(disputed_square.KEY):
        solutions[disputed_square.KEY] = puzzle["solutions"][disputed_square.KEY]
    # The square of a figure 1 the print shows as I (squares_in_turn.py)
    if origin == "published" and (puzzle.get("solutions") or {}).get("figures"):
        solutions["figures"] = puzzle["solutions"]["figures"]
    # The note of the printed solution that says where each clue's answer stands (numbered_places.py)
    if origin == "published" and (puzzle.get("solutions") or {}).get("placed"):
        solutions["placed"] = puzzle["solutions"]["placed"]
    # The order the printed solution visits the shaded squares in (numbered_visits.py)
    if origin == "published" and (puzzle.get("solutions") or {}).get("visits"):
        solutions["visits"] = puzzle["solutions"]["visits"]
    # The list beside the printed solution of the answers that clump letters in a square (clumped_print.py)
    if origin == "published" and (puzzle.get("solutions") or {}).get("clumps"):
        solutions["clumps"] = puzzle["solutions"]["clumps"]
    # The clue lines whose answer the print does not show (unprinted_lines)
    if origin == "published" and (puzzle.get("solutions") or {}).get("workedOut"):
        solutions["workedOut"] = puzzle["solutions"]["workedOut"]
    # What the paper prints beside the solution of how it comes out, in its own words
    if origin == "published" and (puzzle.get("solutions") or {}).get("notes"):
        solutions["notes"] = puzzle["solutions"]["notes"]
    # Only the run that wrote the hints knew its model; dropped with the hints.
    credits = puzzle.get("annotatedBy") if has_hints(puzzle) else None
    return {"source": source, "solutions": solutions,
            "annotatedBy": credits or None}


def place(puzzle, fields=None):
    """The puzzle with `fields` set, its keys in the schema's order. A field
    set to None is removed."""
    return puzzle_schema.order({k: v for k, v in {**puzzle, **(fields or {})}.items()
                                if v is not None})


def stamp(puzzle, tool):
    """source/solutions/annotatedBy for a puzzle being written right now, by
    `tool`.

    Called from puzzle_write.write_puzzle_file, so EVERY write of a puzzle file
    goes through it and no fetcher can forget to record where its puzzle came
    from. `acquiredOn` is today only for a file that has never had it:
    the date a puzzle arrived does not change because something rewrote its
    annotations.
    """
    source = puzzle.get("source") or {}
    series, host = series_of_id(puzzle["id"]), host_of(source.get("url"))
    if tool in ACQUIRED_BY and tool != "unknown" and source.get("acquiredBy") in (None, tool) \
            and not ACQUISITION_BY_SOURCE.get((series, host)):
        # A filer's page at a host the table has no row for would be stamped
        # acquiredBy and retrievedFrom "unknown", and an OCR'd one could never
        # be asked to be read again (scan_queue.request_reread).
        raise ValueError(f"{puzzle['id']}: {tool} files it from {host or 'no URL'!r}, which "
                         f"provenance.ACQUISITION_BY_SOURCE has no ({series!r}, {host!r}) row for: add one")
    acquired = source.get("acquiredOn") or today()
    return place(puzzle, derive(puzzle, tool, acquired))


# ------------------------------------------------------------ the validator
#
# Called by puzzle_integrity.check_provenance. Returns findings as strings, the
# shape every other check in that file returns.
def check(puzzle, hint_proves=None):
    """`hint_proves` is apply_solution's, which this layer may not import: with none handed in, a file with a disputed square
    (solutions.disputed) is at fault, its proof not asked."""
    findings = []
    pid = puzzle.get("id")
    source = puzzle.get("source")
    solutions = puzzle.get("solutions")
    if not isinstance(source, dict) or not isinstance(solutions, dict):
        return ["no source or no solutions block — where this puzzle and its "
                "answers came from is unrecorded (puzzle_write.write_puzzle_file "
                "stamps them)"]

    for key in SOURCE_REQUIRED:
        if key not in source:
            findings.append(f"source is missing {key}")
    if "origin" not in solutions:
        findings.append("solutions is missing origin")

    for block, name, key, allowed in (
            (source, "source", "gridOrigin", GRID_ORIGINS),
            (source, "source", "retrievedFrom", RETRIEVAL_CHANNELS),
            (source, "source", "acquiredBy", ACQUIRED_BY),
            (solutions, "solutions", "origin", SOLUTION_ORIGINS),
            (solutions, "solutions", "previousOrigin", SOLUTION_ORIGINS),
            (solutions, "solutions", "blog", WRITEUP_KINDS)):
        if key in block and block[key] not in allowed:
            findings.append(
                f"{name}.{key} is {block[key]!r}, which is not one of: "
                + ", ".join(sorted(allowed)))

    origin = solutions.get("origin")
    if "previousOrigin" in solutions and solutions["previousOrigin"] == origin:
        findings.append(
            f"solutions.previousOrigin repeats origin ({origin!r}) — it is only "
            f"written when the answers have since been replaced by ones of a "
            f"different origin")
    detail = solution_detail(puzzle)
    for key in DETAIL_REQUIRED.get(origin, ()):
        if key not in detail:
            findings.append(f"solutions.origin is {origin!r} but solutions has "
                            f"no {key}")
    implied = solution_origin_from_file(puzzle)
    if detail and origin not in DETAIL_REQUIRED and implied is None:
        findings.append(f"solutions.origin is {origin!r} but solutions carries "
                        f"{', '.join(detail)}, which only back a writeup or a "
                        f"model solve")
    if "blog" in detail and "model" in detail:
        findings.append("solutions names both a blog and a model")
    if "partial" in solutions:
        blanks = sorted(entry_id(e) for e in puzzle.get("entries") or []
                        if not (e.get("solution") or "").strip())
        if "blog" not in detail and "model" not in detail:
            findings.append("solutions.partial is set but solutions names no blog whose write-up left the lights "
                            "out, nor a model whose solve left them blank (apply_solution.partial_plan)")
        ids = {entry_id(e) for e in puzzle.get("entries") or []}
        listed = solutions["partial"]
        if not isinstance(listed, list) or not set(blanks) <= set(listed) or not set(listed) <= ids:
            findings.append(f"solutions.partial is {listed!r} but the blank lights are "
                            f"{blanks}: it lists the lights the blog left out, "
                            f"which includes every blank one")
    if "hand" in solutions:
        held = {lid: (e.get("solution") or "").strip() for lid, e in clue_holders(puzzle)}
        for lid, day in (hand_lights(puzzle) or {"hand": None}).items():
            if lid not in held or not held[lid] or not isinstance(day, str) or not ISO_DATE.fullmatch(day):
                findings.append(f"solutions.hand lists {lid!r} dated {day!r}, but it must be an answered light "
                                f"of the file and a date (YYYY-MM-DD)")
    if "namedByLetters" in solutions:
        named = solutions["namedByLetters"]
        if not (origin == "published" and isinstance(named, dict) and set(named) == {"agreed", "solved", "lights"}
                and all(isinstance(n, int) for n in named.values())
                and 0 < named["agreed"] <= named["solved"] <= named["lights"] == len(puzzle.get("entries") or [])):
            findings.append(f"solutions.namedByLetters is {named!r}: it holds the counts agreed, solved and lights, "
                            f"on a published answer key")
    if "proved" in solutions:
        held = {}       # where two answers clash, the across letter and then the down one
        for e in sorted(puzzle.get("entries") or [], key=lambda e: str(e.get("direction"))):
            for at, ch in zip(cells(e), e["solution"]) if len(e.get("solution") or "") == e.get("length") else ():
                held[at] = ch if held.get(at, ch) == ch else held[at] + ch
        squares = (solutions["proved"] or {}).get("squares") or []
        if origin != "published" or not squares or any(held.get((s.get("x"), s.get("y"))) != s.get("letter") for s in squares):
            findings.append("solutions.proved lists squares of a published answer key, each with the letter the answers have there")
    if "placed" in solutions and origin != "published":
        findings.append("solutions.placed quotes a printed answer key, and these answers are not one's")
    if "visits" in solutions and origin != "published":
        findings.append("solutions.visits copies the numbers of a printed answer key, and these answers are not one's")
    if "clumps" in solutions and origin != "published":
        findings.append("solutions.clumps copies the list beside a printed answer key, and these answers are not one's")
    if "notes" in solutions and origin != "published":
        findings.append("solutions.notes quotes what is printed with an answer key, and these answers are not one's")
    if origin == "published" and (left := [cid for cid in unprinted_lines(puzzle) if cid not in (solutions.get("workedOut") or {})]):
        findings.append(f"{len(left)} offGrid answers the printed solution does not show ({', '.join(left[:3])}) are filed as its own: "
                        f"solutions.workedOut names who worked each out, or solutions.hand says it was read in print")
    disputed = {}
    if disputed_square.KEY in solutions:
        kept = solutions[disputed_square.KEY]
        disputed = disputed_square.through(puzzle, (kept["x"], kept["y"]))
        if origin != "published":
            findings.append("solutions.disputed is a square of a printed answer key, and these answers are not one's")
        elif why := disputed_square.fault(puzzle, kept, hint_proves):
            findings.append(f"solutions.disputed is not borne out: {why}")
        if left := sorted(set(disputed) - set(solutions.get("workedOut") or {})):
            findings.append(f"{', '.join(left)} run through the disputed square of the print, and solutions.workedOut does not mark them")
    if "workedOut" in solutions:
        unshown, listed = {*unprinted_lines(puzzle), *disputed}, solutions["workedOut"]
        if origin != "published" or not isinstance(listed, dict) or not listed or not set(listed) <= unshown:
            findings.append(f"solutions.workedOut is {listed!r}: it lists answered offGrid lines of a published answer key whose "
                            f"answer neither the grid, a path nor a `hand` mark shows, and the lights through a `disputed` square, each with who worked it out")
    if "figures" in solutions and origin != "published":
        findings.append("solutions.figures lists what a printed answer key shows, and these answers are not one's")
    if "restored" in solutions:
        held = {entry_id(e): (e.get("solution") or "").strip() for e in puzzle.get("entries") or []}
        for lid, word in (restored_lights(puzzle) or {"restored": None}).items():
            if lid not in held or not isinstance(word, str) or held[lid] != word:
                findings.append(f"solutions.restored lists {lid!r} as {word!r}, but it must be a light of the file "
                                f"holding that very answer")
    if writeup_keyed(puzzle) and origin == "model":
        findings.append(
            "solutions.origin is 'model' on a puzzle retrieved from a blog, whose "
            "write-up is the answer key: a light it left blank is a parser miss to "
            "mend, or stays blank; a model fill would badge every answer unverified")
    if "leftOut" in solutions:
        ids = {entry_id(e) for e in puzzle.get("entries") or []}
        if not left_out(puzzle) or not set(left_out(puzzle)) <= ids:
            findings.append(f"solutions.leftOut is {solutions['leftOut']!r}: it lists entries a blog's write-up left "
                            f"out and a model filled, so it needs both the entries and solutions.model")
        elif ours := uncredited(puzzle):
            findings.append(f"solutions.leftOut lists the lights the blog gave no answer for, but {', '.join(ours)} "
                            f"is outside it and credited to no source (solutions.graded, printed or hand)")
        elif both := sorted(set(left_out(puzzle)) & set(printed_answers(puzzle))):
            findings.append(f"solutions.leftOut lists {', '.join(both)}, whose answer the paper printed")
    findings += check_answer_detail(puzzle)

    credits = puzzle.get("annotatedBy")
    if has_hints(puzzle) and not credits:
        findings.append("the puzzle has hints but annotatedBy does not say who "
                        "wrote them — tools/apply_annotations.py records it "
                        "when it writes them")
    elif credits is not None and not has_hints(puzzle):
        findings.append(f"annotatedBy is {credits!r} but the puzzle has no "
                        f"hints for anyone to have written")
    if credits is not None and has_hints(puzzle):
        if not isinstance(credits, list) or not credits:
            findings.append(f"annotatedBy is {credits!r} — want a non-empty list")
        else:
            for who in credits:
                if who not in ANNOTATORS and not (isinstance(who, str)
                                                  and MODEL_ID.fullmatch(who)):
                    findings.append(
                        f"annotatedBy has {who!r}, which is neither an exact "
                        f"model id (claude-...) nor one of: "
                        + ", ".join(sorted(ANNOTATORS)))
            if len(set(map(str, credits))) != len(credits):
                findings.append(f"annotatedBy repeats a name: {credits!r}")

    # The channel is a property of the tool, so it cannot be stated freely.
    expected_channel = channel_of(source.get("acquiredBy"))
    if "retrievedFrom" in source and source.get("acquiredBy") in ACQUIRED_BY \
            and source["retrievedFrom"] != expected_channel:
        findings.append(f"source.retrievedFrom is {source['retrievedFrom']!r} "
                        f"but {source.get('acquiredBy')!r} reads through "
                        f"{expected_channel!r}")

    # A source without a link cannot be checked by a human. An authored puzzle
    # has no source to link to.
    series = series_of_id(pid)
    if not source.get("url") and expected_channel != "authored":
        findings.append("source has no url — nothing to check it against")

    if puzzle.get("series", series) != series:
        findings.append(f"series is {puzzle.get('series')!r} but the id says "
                        f"{series!r}")
    expected_publisher = series_table.publisher(series, puzzle["number"])
    if source.get("publisher") != expected_publisher:
        findings.append(f"source.publisher is {source.get('publisher')!r} but "
                        f"series.py says {series!r} is published by "
                        f"{expected_publisher!r}")

    acquired_on = source.get("acquiredOn")
    if acquired_on != "unknown" and not (isinstance(acquired_on, str)
                                         and ISO_DATE.fullmatch(acquired_on)):
        findings.append(f"source.acquiredOn is {acquired_on!r} — want an ISO "
                        f"date or \"unknown\"")

    expected_grid = grid_origin(series, source.get("url"))
    allowed_grid = ({"published", "reconstructed"} if grid_per_puzzle(series, source.get("acquiredBy"))
                    else {expected_grid})
    if source.get("gridOrigin") not in allowed_grid | {"unknown"}:
        findings.append(f"source.gridOrigin is {source.get('gridOrigin')!r} but "
                        f"{series!r} grids are {expected_grid!r}")

    if implied is not None and origin != implied:
        findings.append(
            f"solutions.origin is {origin!r} but the file says {implied!r} ("
            + ("no entry carries an answer" if implied == "unsolved"
               else "from its " + ", ".join(detail)) + ")")
    elif implied is None and origin not in ("published", "unknown", "authored"):
        findings.append(f"solutions.origin is {origin!r} but the file carries "
                        f"answers and no solution detail to back that")

    if is_book(series):
        book = source.get("book")
        if not isinstance(book, dict):
            findings.append(f"{series} is book-sourced but source has no book block")
        else:
            want_volume = volume_of(series, puzzle["number"])
            for key in ("identifier", "title", "volume", "numberInBook"):
                if key == "volume" and want_volume is None:
                    continue
                if not book.get(key):
                    findings.append(f"source.book is missing {key}")
            # Both halves of the number are checked, because the number IS the
            # pair: a block that agreed on the position while naming another
            # volume would cite the wrong book and read as correct.
            want_position = position_of(series, puzzle["number"])
            if book.get("volume") != want_volume:
                findings.append(
                    f"source.book.volume is {book.get('volume')!r} but "
                    f"{puzzle.get('id')} is volume {want_volume}")
            if book.get("numberInBook") != want_position:
                findings.append(
                    f"source.book.numberInBook is {book.get('numberInBook')!r} "
                    f"but {puzzle.get('id')} is No {want_position} in its book")
    elif source.get("book"):
        findings.append(f"source has a book block but {series!r} is not book-sourced")

    return findings


def today():
    return datetime.date.today().isoformat()


# ---------------------------------------------------------- commit trailers
#
# A job's commit credits the models its commit ADDS to annotatedBy, read off
# the staged files, so the trailer names the model that ran rather than the
# alias the script passed it.
def display_name(model_id):
    """claude-opus-5-5 -> "Claude Opus 5.5"; a trailing date stamp is dropped."""
    family, *version = model_id.split("-")[1:]
    version = [v for v in version if len(v) < 8]
    return " ".join(["Claude", family.title()] + ([".".join(version)] if version else []))


def staged_annotators():
    """Model ids the staged puzzle files credit that HEAD's copies did not."""
    import json
    import subprocess

    def credits(spec):
        shown = subprocess.run(["git", "show", spec], capture_output=True, text=True)
        if shown.returncode:
            return []
        return json.loads(shown.stdout).get("annotatedBy") or []

    # A puzzle whose date moved it to another year folder is a rename; its
    # HEAD copy is the one it was renamed from.
    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-status", "-M", "--", "puzzles/*/*/*.json"],
        capture_output=True, text=True, check=True).stdout.splitlines()
    added = []
    for line in staged:
        status, *paths = line.split("\t")
        if status == "D":
            continue
        old = credits(f"HEAD:{paths[0]}")
        for who in credits(f":{paths[-1]}"):
            if MODEL_ID.fullmatch(who) and who not in old and who not in added:
                added.append(who)
    return added


if __name__ == "__main__":
    if sys.argv[1:] != ["trailer"]:
        sys.exit("usage: python3 tools/provenance.py trailer   (one Co-Authored-By "
                 "line per model the staged puzzles newly credit)")
    for who in staged_annotators():
        print(f"Co-Authored-By: {display_name(who)} <noreply@anthropic.com>")
