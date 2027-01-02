#!/usr/bin/env python3
"""File the Canberra Times crosswords fetched from Trove into puzzles/canberra/.

    python3 tools/file_trove_puzzles.py              # file what is new on disk
    python3 tools/file_trove_puzzles.py --dry-run    # count, write nothing
    python3 tools/file_trove_puzzles.py --cache DIR  # another fetch cache

Reads what tools/fetch_trove.py leaves in downloads.TROVE/<article id>/
(meta.json, ocr.txt, grid.jpg) and files every cryptic whose clues parse.
Only the clues are mandatory:

  - The clues come from ocr.txt: the ACROSS and DOWN lists, wrapped lines
    rejoined (a word the paper hyphenated over a line end is rejoined when
    the joined word is in tools/data/cmudict.txt.gz and its halves are not).
  - A clue the OCR lost or garbled (a number read as junk, a bracket broken,
    "(S)") is repaired (tools/clue_repair.py) from the readings of the
    page's clue columns that also vote on its words (below), when
    tools/fetch_trove.py has cached the columns beside the cache
    (downloads.TROVE_CLUES), anchored on text both readings share.
  - The grid comes from grid.jpg (tools/trove_grid.py), and is used only when
    it is 180-degree symmetric and every clue the OCR kept agrees with it:
    each clue number names one of its lights, and each enumeration counts that
    light (or the group a linked clue names). OCR slips in numbers (S for 5 or
    8, I or l for 1, O for 0) are repaired only where the grid's light decides
    the reading; a number its list's order refuses ("10" between 19 and 21)
    is left for the grid to place (renumber()), as is one OCR lost or read
    as a speck after the previous clue's count ("(5). He"), and a one-number count read
    as a nearby digit takes the light's (DIGIT_SLIPS). A disagreement means the picture is not used, never that it
    is forced to fit: the grid is then rebuilt from the clue list by
    tools/reconstruct_grid.py, and filed only when that rebuild is unique,
    else read off the next issue's printed solution (solution_rung), else taken from the one grid this series has already printed that the
    list lies on (held_rung).
  - Every clue's words are then put to our own readings of the page's clue
    zones (tools/ocr_clues.py's READERS, cached as read.<reader>.txt beside
    the zones), Trove's text one voter among them: each word takes the
    spelling the readings share, else the one lexicon spelling, as the
    archive.org scans' filer does; the desktop's VLM (tools/vlm_reader.py),
    when it answers, is one more reading and reads each clue the vote
    leaves blank. (Trove's text is its current one, with
    any correction its users made.) A puzzle files only when every light
    has a clue, every clue's vote is won and ocr_clues.suspect() finds no
    word OCR made up ("trom", "know7", "bacK"); else it waits.
  - A note to solvers printed under the title and byline, over ACROSS, is the
    puzzle's `preamble` (head_note()); head words that are neither that note
    nor known furniture, a garbled note among them, are the verdict's
    `headUnplaced`, printed and counted; where they read as a rule
    (unfiled_note()) the puzzle is filed `awaitsPreamble`. A held preamble
    stays on a reread.
  - The answers are read off the paper's printed solution grid by
    tools/trove_solution_ocr.py, a light only when every letter is read
    surely and no crossing disagrees; the rest stay None for the nightly
    cold solve (tools/daily_update.sh, step 3a). A puzzle filed before its
    solution was fetched gets its answers on a later run.

Series and numbers: one series, `canberra`, numbered by print date as YYMMDD
(No 720601 is Thursday 1 June 1972). The London Times number is printed once
in seventeen years of OCR and the Guardian reprints carry the Canberra
Times's own "English cryptic 715C", so neither paper's sequence can number
them; a date number is stable however much of the fetch has arrived, and it
never meets a times-* or cryptic-* id. The paper's own label ("English
cryptic 715C", a setter's byline) goes in the name and the setter. A Guardian
reprint whose clues match a held cryptic-* puzzle is not filed again.

Resumable and idempotent: the SSD ledger (media_manifest.trove_ledger) records each article's
verdict against its inputs (its files' sizes and times, its clue zones, and
whether the VLM read it), so a rerun reads only articles that are new or
changed, the never-read first and
then the stale by when they were read (tools/scan_queue.py), the ledger saved
after each. The standing pass does not run this as a batch:
tools/edition_queue.py reads each due article (plan()) as a unit of its
own (read_unit: its own lock, one row appended, the last row an article
standing); a batch run holds the ledger throughout, and the units wait. --seconds N stops starting new reads once N seconds have passed
(a page-image read is 15-100 s); what is left keeps its old ledger row, so it
stays pending for the next run. --workers N reads N articles at once.

A held file is rewritten only as the archive.org filer rewrites one
(file_archive_org_puzzles.mend_held, improves): a clue it shares with
another light, or one with a doubled word or a stray letter
(ocr_clues.stray), takes the clue the read votes for its light, or goes
blank (one ocr_clues.fault refuses takes it, or stands); a filing read that adds clues or answers and loses none replaces it.
A file holding a stray clue makes its article due by itself (inputs_of).

A change to this code or the VLM model makes nothing due: whoever makes it
runs the re-read once, `--reread [BEFORE]` (every article last read before
BEFORE, an ISO time, default now; slices of one re-read share a BEFORE), or,
for a change that cures one cause, dates it in REREAD_CAUSES, which makes
due only the articles waiting on that cause.
"""
import argparse
import datetime
import difflib
import gzip
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
import byline
import canberra_london_numbers
import clue_preamble
import dir_cache
import downloads
import edition_commit
import enumeration
import media_manifest
import clue_repair
import clue_text
import ocr_clues
import preamble_rows
import puzzle_io
import reconstruct_grid as rg
import scan_queue
import series as series_meta
import source_rows
import trove_grid
import trove_solution_ocr
import vlm_reader as vlm
from fetch_puzzle import puzzle_path
from puzzle_write import write_puzzle_file
from source_rows import printed_count_wrong, source_clue
from puzzle_io import read_puzzle_file
from file_penguin_puzzle import separators
from groups import entry_id, join_shared
from clue_text import SEE_RE, see_number
import puzzle_paths
import reprints

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent

SERIES = "canberra"
CACHE = downloads.TROVE
TOOL = "tools/file_trove_puzzles.py"
ARTICLE = "https://trove.nla.gov.au/newspaper/article/{}"
#: Articles read at once: the desktop VLM serves one request at a time, so a
#: second one's OCR fills the first one's wait; more contend for the host's
#: four cores.
WORKERS = 2
#: How hard reconstruct_grid may try before a clue list counts as not pinning
#: its grid down: its own cap, ~10s on a 15x15.
REBUILD_NODES = rg.DEFAULT_MAX_NODES

#: Why an article waits or is refused: (cause, outcome, what it means, the
#: fix, recoverable, the module that owns the fix). A `pending` or `refused`
#: verdict carries its `cause` (wait(), refuse()), which tools/coverage.py
#: buckets by; the prose beside it is the detail for a person.
CAUSES = [
    ("zones-not-fetched", "pending", "the page's clue columns are not cached, so no reading votes",
     "fetch_trove.py zones (download only)", True, "tools/fetch_trove.py"),
    ("no-grid", "pending", "the scan's grid is unread or disagrees, and the clues rebuild no unique grid",
     ("the scan's grid mostly reads, symmetric, and clue counts or numbers disagree with it; counts_off "
      "drops up to two counts it refuses: more of them, or the next day's solution grid, then --reread"), True, "tools/file_trove_puzzles.py"),
    ("rebuilt-grid-disagrees", "pending", "the grid rebuilt from the clues disagrees with them",
     "the clue parse, then --reread", True, "tools/file_trove_puzzles.py"),
    ("lights-without-clue", "pending", "a light of the grid has no clue in the OCR",
     "the clue repair (tools/clue_repair.py), then --reread", True, "tools/file_trove_puzzles.py"),
    ("clues-unread", "pending", "the readings' vote leaves a clue blank",
     "the VLM: an article read while it was down is due once it answers (due_reason)", True, "tools/ocr_clues.py"),
    ("suspect-words", "pending", "a voted clue holds a word OCR made up (ocr_clues.suspect)",
     "better readers or the VLM: the standing full pass re-reads", True, "tools/ocr_clues.py"),
    ("count-not-as-printed", "pending", "readers typed a count its light does not hold, and no row records the misprint",
     "look at the page: a printed_count_wrong.json row, or the grid, then --reread", True, "tools/source_rows.py"),
    ("no-print-date", "refused", "the OCR's first line gives no print date",
     "header(), then --reread", True, "tools/file_trove_puzzles.py"),
    ("no-clue-lists", "refused", "the OCR has no ACROSS and DOWN lists",
     "sections(), then --reread", True, "tools/file_trove_puzzles.py"),
    ("clues-dont-parse", "refused", "a clue list does not parse",
     ("clues() (list_start drops what OCR read before a list's first number); "
      "what is left breaks mid-list, then --reread"), True, "tools/file_trove_puzzles.py"),
    ("typed-grid-disagrees", "pending", "no article text is cached, and the typed grid does not take the typed clues",
     "the clues named in the detail: a second look at the page, or the grid", True, "tools/file_typed_pages.py"),
    ("id-taken", "refused", "another article of the same day holds the puzzle id",
     "none: the day's other article is filed", False, "tools/file_trove_puzzles.py"),
    ("crashed", "refused", "the reader raised on this article",
     "the traceback in the ledger's refused", True, "tools/file_trove_puzzles.py"),
]
_OUTCOME = {key: outcome for key, outcome, *_ in CAUSES}


def wait(verdict, cause, why):
    """`verdict` pending for `cause` (a "pending" key of CAUSES), `why` the detail."""
    return _stamp(verdict, "pending", cause, why)


def refuse(verdict, cause, why):
    """`verdict` refused for `cause` (a "refused" key of CAUSES), `why` the detail."""
    return _stamp(verdict, "refused", cause, why)


def _stamp(verdict, outcome, cause, why):
    if _OUTCOME.get(cause) != outcome:
        raise ValueError(f"{outcome} cause {cause!r} is not one of CAUSES' {outcome} keys")
    verdict[outcome], verdict["cause"] = why, cause
    return verdict


def ledger_row(aid, inputs, verdict):
    """The ledger row of one read: a pending or refused verdict without its
    CAUSES cause is refused, so no prose-only row is written."""
    for outcome in ("pending", "refused"):
        if verdict.get(outcome) and _OUTCOME.get(verdict.get("cause")) != outcome:
            raise ValueError(f"article {aid}: {outcome} without a cause from CAUSES: {verdict}")
    return {"article": aid, "inputs": inputs, **verdict, "readAt": scan_queue.now()}


def stamp_cause(row, zones):
    """Give a ledger row read before causes were recorded the cause its
    structure shows: a read that reached the vote (it holds a `grid`) with no
    clue columns cached is zones-not-fetched. Any other such row is made due
    (its inputs cleared), so the next read records its cause. True when the
    row is due."""
    if row.get("cause") or not (row.get("pending") or row.get("refused")):
        return False
    if row.get("pending") and "grid" in row and not zones_held(row["article"], zones):
        row["cause"] = "zones-not-fetched"
        return False
    row["inputs"] = ""
    return True

# A character OCR reads for a digit, and the digits it can stand for.
SLIPS = {"S": "58", "s": "58", "I": "1", "l": "1", "i": "1", "J": "1", "j": "1",
         "!": "1", "|": "1", "X": "1", "O": "0", "o": "0", "B": "8", "Z": "2",
         "z": "2", "b": "6", "G": "6", "g": "9", "q": "9", "A": "4", "T": "7"}
DIGITISH = "0-9" + re.escape("".join(SLIPS))
NUM = rf"[{DIGITISH}]{{1,2}}"
#: A clue number OCR turned to junk ("f About to surround"): it is placed by
#: the grid alone, in the one slot its neighbours leave; so is one whose
#: digit it read as a dash ("1- Ask" for 12).
#: The later numbers of a "See" clue naming a linked answer ("14 See 4 across, 9 (4).", "3 See 27
#: and 28 (4, 5)": the 1945-52 Times), taken only when a count follows them: the list stopped at
#: the comma (Gale 1945-02-03, 1946-08-12, 1947-12-11, 1951-05-12, refused "no reading parses").
SEE_LINKED = r"(?:(?:\s*(?:,|;|&|and)\s*\d{1,2}(?:\s*(?:across|down|ac|dn)\b)?)+(?=\s*\(\d))?"
#: A linked clue's lead numbers read as one word: "5,20", "4&22".
LINKED_HEAD = re.compile(r"\d{1,2}[AD]?(?:[,&/]\d{1,2}[AD]?)+")
JUNK_NUM = r"(?:[a-zA-Z]|\d{1,2}[\-~^*]|[a-zA-Z#?*%&$£!|'■\"`.,]{0,2}[#?*%&$£!|'■\"`.,][a-zA-Z#?*%&$£!|'■\"`.,]{0,2})"
BRACKET = re.compile(rf"\(([^()]{{1,12}})\)\s*\.?|\(([{DIGITISH},\-]{{1,5}}?)[\]}}>Vv]?\.?(?=\s|$)"
                     r"|(?<=\s)[jJft\[{<]\s?(\d{1,2}(?:[,\-]\d{1,2})*)\)\s*\.?|(?<=\s)1([1-9])\)\s*\.?"
                     r"|(?<=\s)(\d{1,2}(?:,\s?\d{1,2}|-\d{1,2})*)\)\s*\.?"
                     # A linked head's whole count, longer than 12 characters:
                     # "(3,4,2,3,5,3,4,2,3,4)" over five lights (Cyclops 103), or two
                     # answers' counts parted by ";" (Canberra Times 1986-10-17).
                     r"|\((\d{1,2}(?:\s*[,;\-]\s*\d{1,2}){5,})\)\s*\.?")


# ------------------------------------------------------------ the article

def header(ocr):
    """(date, the article's head: its lines before ACROSS, lowercased)."""
    lines = ocr.splitlines()
    m = re.search(r"\w+day (\d{1,2} \w+ \d{4})", lines[0] if lines else "")
    day = datetime.date(*time.strptime(m.group(1), "%d %B %Y")[:3]) if m else None
    head = []
    for line in lines[1:]:
        if re.match(r"\s*(clues\s+)?across\b", line, re.IGNORECASE):
            break
        head.append(line)
    return day, " ".join(head)


#: A head line, its edge junk cut (furniture()), that is the crossword's title and number, as the OCR spells them
#: ("English crvotic 1020", "Enalish cryptic 1180", "Cryptic 58OC").
TITLE = (r"(?:(?:the|prize|puzzles) )?(?:two-in-one |(?:(?:times|sunday|t?[en][a-z]{3,8}|a[a-z'.]{3,10}) )*)"
         r"(?:cr[a-z*^]{3,5}c(?: [i1])?(?: (?:crossword|clues))?|[a-z]{5,7}lr|crossword)"
         r"(?: puzzle)?(?:\W*(?:no\.?)?\s*\d[\dOIS,.]*\s*\(?[cb]?\)?(?: [1i])?)?")
#: ... or its setter's byline, a compiler's telephone number with it.
BYLINE = (r"(?:(?:compiled )?b[yv](?: \W?\s*[a-z][\w.']*){1,3}|(?-i:B[Yyv][A-Z]{4,}))"
          r"(?:\W+(?:(?:tele)?phone )?\d[\d ]+)?")
CREDIT = re.compile(rf"(?:{TITLE}(?:\W+{BYLINE})?|{BYLINE})(?: [a-z])?", re.IGNORECASE)
#: A head line that is the page's furniture: a section head, or a pointer to a solution.
FURNITURE = re.compile(r"features|today'?s crosswords?|saturday magazine|sunday|(?:a )?daily guide to life in the national "
                       r"capital|\S{0,3}i+fe ?styl\S{0,3}|(?:the )?times|(?:yesterday'?s )?solution(?: tomorrow| monday| next week)?|"
                       r".{0,30}\b(?:arts|style)\b.{0,30}",
                       re.IGNORECASE)
#: A sentence of a prize notice or entry form (clue_preamble.ADVERT holds the adverts').
ENTRY = re.compile(r"\b(?:send|entries close|entry form|envelope|prizes?|winners?|G\.?P\.?O\.? Box|P\.?O\.? Box|"
                   r"closing date)\b", re.IGNORECASE)
#: The lower-case words a rule has at least (unfiled_note): a heading or a masthead has fewer.
RULE_WORDS = 6
#: The words a note to solvers is told by.
ABOUT = re.compile(r"\b(?:clues?|solutions?|answers?|lights?|unclued|theme|anagrams?|definitions?|undefined|diagram|"
                   r"solvers?)\b", re.IGNORECASE)


def furniture(line):
    """(whether head `line` is a title or byline, whether it is nothing a note
    holds: furniture, or no word at all)."""
    s = re.sub(r"^(?:[^A-Za-z0-9\"(]+|[I19S]\b\s*|1(?=[A-Z]))+|[^A-Za-z0-9).\"']+$", "", line.strip())
    s = " ".join(s.split()).rstrip(" .'\"")
    credit = bool(CREDIT.fullmatch(s))
    return credit, credit or bool(FURNITURE.fullmatch(s)) or not re.search(r"[A-Za-z]{3}", s)


def no_notices(text):
    """`text` without its sentences of a prize notice, an entry form or an advert."""
    return " ".join(s for s in re.split(r"(?<=[a-z0-9)\"'][.!?])\s+", text)
                    if not (ENTRY.search(s) or clue_preamble.ADVERT.search(s)))


def head_note(ocr):
    """(the note to solvers printed over ACROSS or None, the head's words that
    are neither it nor known furniture, or ""). The note is what stands under
    the last title or byline line; one the OCR visibly garbled is not filed,
    its words are the second."""
    head = []
    for line in heads(ocr.splitlines())[1:]:
        m = HEADING_RE.match(line)
        if m and clue_text.direction(m.group(2)) == "across":
            break
        if head and re.search(r"\bcompiled by$", head[-1], re.IGNORECASE):
            head[-1] += " " + line.strip()
        else:
            head.append(line.strip())
    marks = [furniture(line) for line in head]
    last = max((i for i, (credit, _) in enumerate(marks) if credit), default=None)
    cut = len(head) if last is None else last + 1
    left = [line for line, (_, skip) in zip(head[:cut], marks) if not skip]
    under = head[cut:]
    skips = [skip for _, skip in marks[cut:]]
    while under and skips[0]:
        del under[0], skips[0]
    while under and skips[-1]:
        del under[-1], skips[-1]
    text = re.sub(r"(?: [!*]|\s*[\u25a0\u2022])+$", "", rejoin(under))
    said = no_notices(text)
    note = None
    if said and ABOUT.search(said) and re.search(r"[.!?][\"'\u201d\u2019)]*$", said) and not garbled(said):
        note = said
    elif said:
        left.append(said)
    return note, " ".join(left)


#: What a rule over the clues names: its clues or answers, or a run of clue numbers ("1, 2, 6 and 7").
RULE = re.compile(r"\b(?:clues?|solutions?|answers?|unclued|theme|anagrams?|definitions?|undefined|diagram|solvers?)\b|"
                  r"(?:\b\d{1,2}, ?)+\d{1,2} and \d{1,2}\b", re.IGNORECASE)
#: Head words that name those and ask nothing of the solver: the note over the two-in-one diagram of 1969 (two
#: sets of clues, one grid), when a solution is printed, a television listing.
NO_RULE = re.compile(r"ability or y|[ce]ither puzzle|fairly easy on|not inter[a-z]*able|\(Rpt\)|"
                     r"\bsolutions?\b[^.]{0,40}\b(?:tomorrow|next|appear|published)\b", re.IGNORECASE)


def unfiled_note(words):
    """Whether head words head_note() could not place read as a rule over the
    clues (a garbled scan's, or one with no title line over it): they name the
    clues or lights and run to a sentence. A masthead, a setter, a prize notice
    or an advert does not."""
    words = no_notices(words)
    return bool(RULE.search(words) and len(re.findall(r"\b[a-z]{2,}\b", words)) >= RULE_WORDS
                and not NO_RULE.search(words))


def garbled(text):
    """Whether a note's text shows the OCR's hand: a mark no sentence prints, a
    spelling ocr_clues.suspect() refuses, or a word no lexicon holds."""
    if re.search(r"[\^\u25a0\u2022|~{}<>_]|\barc\b|\.;|;,", text) or ocr_clues.suspect(text):
        return True
    return any(w.islower() and not ocr_clues.known(w) for w in re.findall(r"[A-Za-z]+", text))


#: What kind() skips an article as: decided from ocr.txt alone.
KIND_SKIPS = ("a solution grid", "not a crossword", "not a cryptic", "an Australian cryptic")

#: Causes reached before the VLM is asked (consider() up to vote()'s votes):
#: the VLM's stamp changes none of them, so an article stopped for one is not
#: due for lacking it (due_reason).
PRE_VLM_CAUSES = ("zones-not-fetched", "no-grid", "rebuilt-grid-disagrees", "lights-without-clue",
                  "no-print-date", "no-clue-lists", "clues-dont-parse")


def decided_before_vlm(row):
    """Whether ledger `row`'s verdict came before the VLM was asked."""
    return row.get("skip") in KIND_SKIPS or row.get("cause") in PRE_VLM_CAUSES


def lettered(ocr):
    """What the heading says over clues listed by letter (an alphabetical jigsaw, "B, for to cleanse (4,5)."), which
    has no ACROSS and DOWN lists; None when the page has no such list."""
    lines = heading_lines(ocr.splitlines())[1:]
    at = [(i, m.group(1)) for i, line in enumerate(lines) if (m := re.match(r"([A-Z]),\s", line))]
    first = next((at[k][0] for k in range(len(at) - HEADLESS_RUN + 1)
                  if all(ord(at[k + n][1]) == ord(at[k][1]) + n for n in range(HEADLESS_RUN))), None)
    if first is None or len(LIST_COUNT.findall(ocr)) < HEADLESS_RUN:
        return None
    return heading_above(lines, first, 0)[0]


def definitions_only(ocr, title):
    """Whether no clue on the page has a letter count, as a cryptic's clues all do: the definition puzzle the paper
    also prints, sometimes headed "Times crossword" or "CRYPTIC CROSSWORD". A two-in-one page is left alone: it has a
    cryptic's clues, and the text may hold only the day before's answers."""
    return (not re.search(r"\(\s*\d", ocr) and len(LIST_COUNT.findall(ocr)) < HEADLESS_RUN
            and not re.search(r"two\W*in\W*one", title + "\n" + ocr, re.IGNORECASE))


def kind(ocr, title):
    """What the article is: "cryptic" when one of the puzzles on its page (puzzles()) has its clue lists under a
    heading that reads cryptic; else why it is skipped (KIND_SKIPS). A heading that says neither, or cannot be read,
    files nothing."""
    printed = puzzles(ocr, title)
    found = [label_ for label_, lists, _ in printed if lists]
    if not found:
        # Headed cryptic and full of clue counts, as no solution grid is: its lists' headings are what is lost.
        counted = len(LIST_COUNT.findall(ocr)) >= HEADLESS_RUN
        if lettered(ocr) == "cryptic" or (counted and any(what == "cryptic" for what, _, _ in printed)):
            return "cryptic"  # a cryptic the filer cannot yet lay: refused for having no lists, not skipped
        head = (title + " " + header(ocr)[1]).lower()
        return "a solution grid" if "solution" in head.split("crossword")[0] else "not a crossword"
    if "cryptic" in found:
        return "not a cryptic" if definitions_only(ocr, title) else "cryptic"
    return "an Australian cryptic" if "australian" in found else "not a cryptic"


#: The setters the English cryptic names on five pages or more: a name near one of them is the OCR's spelling of it ("Araucarfa").
SETTERS = ("Altair", "Araucaria", "Audreus", "Bunthorne", "Crispa", "Custos", "Enigmatist", "Gemini", "Gordius", "Hendra", "Janus",
           "Logodaedalus", "Mercury", "Orlando", "Pasquale", "Rufus", "Shed")


def label(ocr):
    """(the paper's own label, setter) off the article head: "English cryptic
    715C" or "English cryptic 931" and its byline, "The Times Crossword No 15,038", or ("", None)."""
    _, head = header(ocr)
    m = re.search(r"english cryptic\s*(\d+(?:\s*\(?c\b\)?)?)?", head, re.IGNORECASE)
    if m:
        number = re.sub(r"\W", "", m.group(1) or "").upper()
        # "By. CRISPA": a speck after "by" is the OCR's, not the byline's end.
        setter = byline.name_in(re.sub(r"(?i)\bby[.,:]", "by ", head[m.end():m.end() + 40]))
        setter = next(iter(difflib.get_close_matches(setter or "", SETTERS, 1, 0.7)), setter)
        return (f"English cryptic {number}" if number else "English cryptic"), setter
    m = re.search(r"times crossword(?: puzzle)?\s+no\.?\s*([\d,]+)", head, re.IGNORECASE)
    if m:
        return f"The Times Crossword No {m.group(1)}", None
    return "", None


# ------------------------------------------------------------ the clues

_WORDS = None


def words():
    """(every spelling cmudict knows, WordNet's words): the first decides
    whether a rejoined word exists, the second whether a half is a word."""
    global _WORDS
    if _WORDS is None:
        with gzip.open(TOOLS / "data" / "cmudict.txt.gz", "rt", encoding="latin-1") as f:
            spellings = {line.split()[0].lower() for line in f
                         if line[:1].isalpha() and line.split()}
        with gzip.open(TOOLS / "data" / "wordnet.json.gz", "rt", encoding="utf-8") as f:
            wordnet = set(json.load(f)["words"])
        _WORDS = (spellings | wordnet, wordnet)
    return _WORDS


def rejoin(lines):
    """One string from wrapped lines. The paper hyphenates over a line end and
    the OCR drops the hyphen: "archi" + "tecture" is one word when the whole
    is a word and a half is not ("un" + "hinged" stays two)."""
    known, wordnet = words()
    out = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if out:
            a = re.search(r"([A-Za-z]+)-?$", out)
            b = re.match(r"([a-z]+)", line)
            if a and b and (a.group(1) + b.group(1)).lower() in known \
                    and not (a.group(1).lower() in wordnet and b.group(1) in wordnet):
                out = out.rstrip("-") + line
                continue
            out += " "
        out += line
    return out


HEADING_RE = clue_text.LEADING_HEADING
#: A line led by a clue's number: "12 Forcing", "I1 If he's", "S What"; or a linked clue's
#: numbers, its text maybe opening on a figure: "26, 9 If you", "1, 10 8 sailors hate" (Gale
#: 1954-07-05 printed no ACROSS: its first clue, linked, was left out of the across list).
LEAD = re.compile(rf"\s*({NUM})(?:[.,]?\s+|(?:\s*[,&]\s*\d{{1,2}})+\s+(?:\d{{1,2}}\s+)?)[^\W\d_]")
#: The fewest clues a list put back without its heading must number in order.
HEADLESS_RUN = 3


def rising(leads):
    """The most of `leads` (each a set of number readings, in order) that can
    read as a strictly increasing run."""
    best = {}  # last number of a run -> its length
    for opts in leads:
        step = {n: 1 + max([v for m, v in best.items() if m < n], default=0) for n in opts}
        for n, v in step.items():
            best[n] = max(best.get(n, 0), v)
    return max(best.values(), default=0)


def heads(lines):
    """`lines` with a lost ACROSS or DOWN heading put back. The lists are
    numbered runs: the down list starts where the clue numbers start rising
    again (the split leaving the longest rising run on each side), and the
    across list at the first numbered line before it. Nothing is put back
    unless each side numbers HEADLESS_RUN clues in order."""
    def mark(word):
        return next((i for i, line in enumerate(lines)
                     if (m := HEADING_RE.match(line)) and clue_text.direction(m.group(2)) == word
                     and not wrapped_direction(lines, i, m)), None)
    across, down = mark("across"), mark("down")
    if across is not None and down is not None:
        return lines
    leads = [(i, readings(m.group(1))) for i, line in enumerate(lines)
             if (m := LEAD.match(line)) and (across is None or i > across)]
    leads = [(i, {n for n in r if n <= 99}) for i, r in leads if any(n <= 99 for n in r)]
    if down is None:
        best = None
        for s in range(HEADLESS_RUN, len(leads) - HEADLESS_RUN + 1):
            a, b = rising([r for _, r in leads[:s]]), rising([r for _, r in leads[s:]])
            if a < HEADLESS_RUN or b < HEADLESS_RUN or min(leads[s][1]) >= max(leads[s - 1][1]):
                continue
            score = (a + b, -min(leads[s][1]))
            if best is None or score > best[0]:
                best = (score, s)
        if best is None or best[0][0] - rising([r for _, r in leads]) < HEADLESS_RUN:
            return lines
        down = leads[best[1]][0]
        lines = lines[:down] + ["DOWN"] + lines[down:]
    if across is None:
        first = next((i for i, _ in leads if i < down), None)
        if first is None or rising([r for i, r in leads if i < down]) < HEADLESS_RUN:
            return lines
        lines = lines[:first] + ["ACROSS"] + lines[first:]
    return lines


# ------------------------------------------------------------ the page's puzzles and their headings

#: A list's heading in capitals inside a line ("| ACROSS", "By CUSTOS ACROSS", "(6) DOWN", ":5 ACROSS 1 Fish"): what
#: follows is nothing, a clue's number or a capital. A cross-reference ("see 5 DOWN).") is followed by neither.
MID_HEADING = re.compile(rf"{clue_text.CAPS_HEADING.pattern}(?!\W{{0,2}}\))(?=[^A-Za-z]*$|\W*(?:\d|[Il|!]\s|[A-Z\"']))")
#: A line that is DOWN misread past heading_of(): "DpWN", "D0VVN".
MISREAD_DOWN = re.compile(r"\W*D[OoPpQ0]?(?:W|VV)N\W*")
#: An ACROSS heading that opens a line in capitals: where another puzzle's lists may start.
ACROSS_OPENS = re.compile(r"\s*(?:CLUES\s+)?ACR[O0]SS(?![A-Za-z])")
#: A list's clue counts: a figure closed by a bracket ("(7)", "3,4)").
LIST_COUNT = re.compile(r"\d\s*\)")
#: The words that point at another day's puzzle, not at the one under them: "Solution and another cryptic puzzle
#: tomorrow", "Yesterday's English cryptic".
POINTER = re.compile(r"(?:yesterday\W{0,2}s|another|last \w+\W{0,2}s)\W+(?:(?:english|australian)\W+)?(?:cryptic|quick)\w*"
                     r"|(?:cryptic|quick)(?: crossword| puzzle)*\W+tomorrow", re.IGNORECASE)
#: The footer that says what the puzzle over it was ("another" read "soother" among its misreadings).
FOOTER = re.compile(r"\bsolution\s+and\s+\w+\s+(cryptic|quick)\b", re.IGNORECASE)
#: A heading that says cryptic and numbers it as a Quick ("CRYPTIC 423Q", or "CRYPTIG 287Q" with its C read as
#: a G): one of the two is a misreading.
BOTH_NAMES = re.compile(r"\bcrypti[cg]\W+\d{3,4} ?Q\W*$", re.IGNORECASE | re.MULTILINE)
#: Words to a clue count under which a list is a Quick's ("Stoppage (9)"); a cryptic's clues run to seven or so.
QUICK_WORDS = 4
#: A heading that names the English cryptic ("English cryptic 1068", "Enalish Crvntic").
ENGLISH = re.compile(r"\be?n[a-z]{3,5}sh\b", re.IGNORECASE)
#: What a heading says of the puzzle under it, the first that matches: the words as the OCR spells them ("GRYPTIC",
#: "Crvptic", "CrvDtlc"), and the paper's own numbers, "059C" the cryptic and "531Q" the Quick.
TITLE_MARKS = (
    ("australian", re.compile(r"\baus[a-z]{3,9}n\W+(?:\w+\W+)?(?:cr[vy]|crossword|cr[a-z]?pt|[cg]ryp|cyp)", re.IGNORECASE)),
    # A heading that says both, "CRYPTIC 423Q": puzzles() settles it by the clues under it.
    ("cryptic", re.compile(r"\bcrypti[cg]\W+\d{3,4} ?[Qq]\W*$", re.IGNORECASE)),
    ("quick", re.compile(r"\b(?:qu|ou)[a-z]{0,2}c[a-z]{0,3}\W{0,4}(?:cr|puzzle|clues|\d)|^\W*(?:quick|straightforward)\b"
                         r"(?:\W+clues)?\W*$|\bholiday crossword|\b(?-i:\d{3,4} ?Q)\W*$", re.IGNORECASE)),
    ("cryptic", re.compile(r"cryptic|\b(?:cr[vy][a-z*^?\[\]]{1,4}[ck]|cr[a-z]?pt[a-z]?c|[cg]?ryptic|cyptic)\b|\btimes crossword"
                           r"|\btwo-in-one\b|\b(?-i:\d{3,4} ?C)\W*$", re.IGNORECASE)),
)


def heading_lines(lines):
    """`lines` with each list heading the OCR ran into a line, or behind a stray mark, put at a line's start."""
    out = []
    for line in lines:
        if MISREAD_DOWN.fullmatch(line):
            out.append("DOWN")
            continue
        line = re.sub(r"^[^A-Za-z0-9]+(?=(?:Across|Down)\W*(?:\d|$))", "", line)
        cut = 0
        for m in MID_HEADING.finditer(line):
            before = line[cut:m.start()]
            # What stands before it goes on its own line when it is a word or a count; a mark or speck is dropped.
            if re.fullmatch(r"\W*clues\W*", before, re.IGNORECASE):
                continue
            if re.search(r"[A-Za-z]{2}|\)", before):
                out.append(before.rstrip())
            cut = m.start()
        out.append(line[cut:])
    return out


def said(line):
    """"australian", "quick" or "cryptic" for what heading line `line` says of its puzzle, else None."""
    line = POINTER.sub(" ", line)
    return next((what for what, mark in TITLE_MARKS if mark.search(line)), None)


def heading_above(lines, top, bottom):
    """(what the heading over the list at lines[top] says, its line) from the nearest line up to `bottom` that says
    anything; a clue's count ending a line is another list's, where the search stops. (None, top) when none does."""
    for j in range(top - 1, bottom - 1, -1):
        # (Above the page's first list a note may end in a count: only a DOWN over it makes it a list's.)
        if clue_text.is_count_end(lines[j]) and (bottom or any(
                (m := HEADING_RE.match(x)) and clue_text.direction(m.group(2)) == "down" for x in lines[:j])):
            break
        if what := said(lines[j]):
            # "Australian" on its own line over "Cryptic 296".
            if what == "cryptic" and j > bottom and re.fullmatch(r"\W*aus[a-z]{3,9}n\W*", lines[j - 1], re.IGNORECASE):
                return "australian", j - 1
            # A note under an Australian title may speak of cryptics ("Supplies of the English cryptics ...").
            if what == "cryptic" and not re.match(r"\W*" + ENGLISH.pattern, lines[j], re.IGNORECASE):
                for k in range(j - 1, bottom - 1, -1):
                    if clue_text.is_count_end(lines[k]):
                        break
                    if said(lines[k]) == "australian":
                        return "australian", k
            return what, j
    return None, top


def across_at(lines):
    """Where the ACROSS list of `lines` starts, a lost heading put back (heads()); len(lines) when nowhere."""
    for i, line in enumerate(heads(lines)):
        if (m := HEADING_RE.match(line)) and clue_text.direction(m.group(2)) == "across":
            return i
    return len(lines)


#: Where a clue starts: a number opening a line or following a count, before a capital.
CLUE_START = re.compile(r"(?:^\s*|(?<=\))\s*|(?<=\)\.)\s*)(\d{1,2})[.,]?\s+(?=[A-Z\"'])")
#: A line that ends a puzzle's lists: its solution's pointer or grid.
LISTS_END = re.compile(r"\s*[(.]*\s*(?:solution|yesterday|today's solution)", re.IGNORECASE)


def down_list(lines):
    """`lines` after their DOWN heading, up to the line that ends the lists; [] with no DOWN heading."""
    for i, line in enumerate(lines):
        if (m := HEADING_RE.match(line)) and clue_text.direction(m.group(2)) == "down":
            rest = [line[m.end():]] + lines[i + 1:]
            return rest[:next((k for k, x in enumerate(rest) if k and LISTS_END.match(x)), len(rest))]
    return []


def clue_starts(lines):
    """[(line, column, number)] of each clue that starts in `lines`."""
    return [(i, m.start(1), int(m.group(1))) for i, line in enumerate(lines) for m in CLUE_START.finditer(line)]


def carried_on(own, after):
    """`own` puzzle's lines with the rest of its DOWN list, which the columns set after the next puzzle's lists
    (`after`): the run there that starts again above `own`'s last number, on numbers the next puzzle's list has
    used already. `own` unchanged when `after` holds no such run."""
    mine = down_list(own)
    best = []  # the longest rising run of its numbers
    for _, _, n in clue_starts(mine):
        run = max((r for r in best if r[-1] < n), key=len, default=[]) + [n]
        best = [r for r in best if len(r) != len(run) or r[-1] <= n] + [run]
    if not best:
        return own
    last = max(best, key=len)[-1]
    theirs = down_list(after)
    starts = clue_starts(theirs)
    for p in range(1, len(starts)):
        i, col, n = starts[p]
        tail = [m for _, _, m in starts[p:]]
        if (last < n <= starts[p - 1][2] and rising([{m} for m in tail]) >= HEADLESS_RUN
                and {m for _, _, m in starts[:p]} & set(tail)):
            at = next((k for k, x in enumerate(own) if x == mine[-1]), len(own) - 1) + 1 if len(mine) > 1 else len(own)
            return own[:at] + [theirs[i][col:]] + theirs[i + 1:] + own[at:]
    return own


def wordy(lines):
    """The clues in `lines` as long as a cryptic's: QUICK_WORDS words or more after the clue's number."""
    found = re.findall(r"[^()]+\(\s*\d[^()]{0,10}\)", " ".join(lines))
    clues = [re.split(r"(?<![\d(,-])\b\d{1,2}[.,]?\s+(?=[A-Z\"'])", c)[-1].strip() for c in found]
    return [c for c in clues if len(re.findall(r"[A-Za-z]{2,}", c)) >= QUICK_WORDS]


def stacked_headings(lines, opens):
    """`lines` and `opens` (where each puzzle's ACROSS stands) with the English cryptic's heading put over its own lists,
    where the OCR set it beside the Australian's over the first of two puzzles' (canberra-890330): the two headings stand
    together right over the first ACROSS, and the second, which no heading stands over, has a byline of one of SETTERS,
    who set the English cryptic alone. Both as given where the page prints anything else."""
    top = opens[0] - 2 if len(opens) == 2 else -1
    if top < 0 or heading_above(lines, opens[1], opens[0] + 1)[0]:
        return lines, opens
    pair = [said(x) if said(x) != "cryptic" or ENGLISH.search(x) else None for x in lines[top:opens[0]]]
    by = opens[1] - 1
    setter = re.fullmatch(r"\W*by\W+([a-z]+)\W*", lines[by], re.IGNORECASE)
    if sorted(map(str, pair)) != ["australian", "cryptic"] or any(said(x) for x in lines[:top]) or not (
            setter and difflib.get_close_matches(setter[1].title(), SETTERS, 1, 0.7)):
        return lines, opens
    at = top + pair.index("cryptic")
    return lines[:at] + lines[at + 1:by] + [lines[at]] + lines[by:], [opens[0] - 1, opens[1]]


def puzzles(ocr, title=""):
    """The puzzles printed on a page, [(what its heading says, whether it has both clue lists, its text)]: one from
    each ACROSS heading that opens lists of its own, headed by the lines over it, its text the page's date line, its
    heading and its lists. A page of one puzzle is its whole text, and takes the article's `title` when its own
    heading says nothing."""
    lines = heading_lines(ocr.splitlines())
    date = lines[:1] if lines and re.search(r"\w+day \d{1,2} \w+ \d{4}", lines[0]) else []
    lines = lines[len(date):]
    opens = []
    for i, line in enumerate(lines):
        if not ACROSS_OPENS.match(line):
            continue
        if opens:
            between = lines[opens[-1] + 1:i]
            down = any((m := HEADING_RE.match(x)) and clue_text.direction(m.group(2)) == "down" for x in between)
            if not down and sum(bool(LEAD.match(x)) for x in between) < HEADLESS_RUN:
                continue
        opens.append(i)
    # A DOWN over the first ACROSS heading is an earlier puzzle's, one whose own ACROSS the OCR lost.
    if opens and any((m := HEADING_RE.match(x)) and clue_text.direction(m.group(2)) == "down" for x in lines[:opens[0]]):
        # Only over a Quick: a reading of the columns alone may print the DOWN column first.
        if (lost := across_at(lines[:opens[0]])) < opens[0] and heading_above(lines, opens[0], lost)[0] == "quick":
            opens.insert(0, lost)
    lines, opens = stacked_headings(lines, opens)
    heads_, starts, english = [], [0], False
    for n, top in enumerate(opens or [across_at(lines)]):
        what, j = heading_above(lines, top, opens[n - 1] + 1 if n else 0)
        heads_.append(what)
        if n:
            starts.append(j)
        else:
            english = bool(what) and any(ENGLISH.search(x) for x in lines[j:top])
    # The article's title is the first puzzle's heading as Trove read it: it speaks where the page's own says
    # nothing, and names the Australian where the page's "Australian" is too garbled to read ("Aostrallan cryptic").
    named = said(re.sub(r" - Trove$", "", title))
    if heads_[0] is None or (heads_[0] == "cryptic" and named == "australian" and not english):
        heads_[0] = named
    # A page whose ACROSS and DOWN open their own lines holds lists even where no count was read.
    opened = {clue_text.direction(m.group(2)) for x in ocr.splitlines() if (m := HEADING_RE.match(x))}
    plain = opened == {"across", "down"} and "solution" not in (title + " " + header(ocr)[1]).lower().split("crossword")[0]
    chunks = [lines[start:end] for start, end in zip(starts, starts[1:] + [len(lines)])]
    # Where a cryptic ends is not proved, and the page's lists stay whole, when it has no DOWN clue before the next
    # ACROSS (its DOWN is further on, or lost its heading), or when a Quick's piece still holds a cryptic's long clues,
    # its columns woven into the Quick's.
    unproved = any(what == "cryptic" and not LIST_COUNT.search("\n".join(down_list(chunk)))
                   for what, chunk in zip(heads_[:-1], chunks))
    for k in range(len(chunks) - 1):
        if heads_[k] == "cryptic" and heads_[k + 1] in ("quick", None):
            chunks[k] = carried_on(chunks[k], chunks[k + 1])
    if "cryptic" in heads_:
        # Only the clues the whole page's lists hold, and the split would drop, count against it.
        bare = lambda text: re.sub(r"[^a-z0-9]", "", text.lower())
        own = bare(" ".join(chunks[heads_.index("cryptic")]))  # the one chosen(), not a second cryptic
        held = bare(" ".join((sections(ocr) or {}).values()))
        unproved = unproved or any(
            what in ("quick", None) and sum((end := bare(c)[-14:]) in held and end not in own for c in wordy(chunk))
            >= HEADLESS_RUN for what, chunk in zip(heads_, chunks))
    if unproved:
        heads_, chunks = ["cryptic"], [lines]
    out = []
    for what, chunk in zip(heads_, chunks):
        text = "\n".join(date + chunk)
        # A page left whole keeps the lists its own lines give: a heading dug out of a line would end one early.
        if unproved and sections(ocr):
            text = ocr
        secs = sections(text)
        # Where no heading over the lists says, the footer under them does: "Solution and another cryptic puzzle tomorrow".
        if what is None and (m := FOOTER.search(text)):
            what = m.group(1).lower()
        if what == "cryptic" and BOTH_NAMES.search(text) and (
                len(re.findall(r"[A-Za-z]{2,}", text)) < QUICK_WORDS * len(LIST_COUNT.findall(text))):
            what = "quick"
        out.append((what, bool(secs) and (plain or all(LIST_COUNT.search(t) for t in secs.values())), text))
    return out


def chosen(ocr, title=""):
    """The text of the page's cryptic (puzzles()): the first whose heading says so, else the first whose heading
    cannot be read (a reading of the clue columns alone may hold none), else the first; `ocr` when none has lists."""
    found = [(what, text) for what, lists, text in puzzles(ocr, title) if lists]
    for want in ("cryptic", None):
        if got := next((text for what, text in found if what == want), None):
            return got
    return found[0][1] if found else ocr


#: The line printed under the lists ("Solution and another cryptic puzzle tomorrow", "Solution tomorrow", "Solution. — Page
#: 19") where OCR set it on the last clue's own line, after its count, so the line-start rule above never sees it: read on, it
#: is one more down clue with no number, which names no light of any grid. The specks between the count and it go too.
LIST_FOOTER = re.compile(r"(?<=\))[^A-Za-z0-9()]{0,8}(?:I\W+)?\bsol[a-z]{2,5}n\b\W{0,4}"
                         r"(?:(?:and|&)\s+another\b|tomorrow\b|page\s+\d)", re.IGNORECASE)
#: A numbered clue's opening, and what heads another puzzle's print under a footer.
CLUE_OPENS = re.compile(r"(?<![\w(,\-])(\d{1,2})[.,]?\s+(?=[\"'\u2018\u201c]?[A-Z](?:[a-z']|\s))")
NEXT_PUZZLE = re.compile(r"\b(?:quick|across|down|crossword|yesterday)", re.IGNORECASE)


def footer_cut(down):
    """The down list without LIST_FOOTER and what follows it. Columns read out of order put some of its clues under the
    footer: where a clue with a count, under a number no clue above opened on, comes before any other puzzle's heading, the
    list goes on there."""
    m = LIST_FOOTER.search(down)
    if not m:
        return down
    above = {int(n[1]) for n in CLUE_OPENS.finditer(down, 0, m.start())}
    head, after = down[:m.start() + down.startswith(".", m.start())], down[m.end():]
    for n in CLUE_OPENS.finditer(after):
        if NEXT_PUZZLE.search(after, 0, n.start()):
            break
        if int(n[1]) not in above and re.match(r"[^()]{4,120}\(\d", after[n.end():]):
            return f"{head} {footer_cut(after[n.start():])}"
    return head


#: The heading of the page's other solution, set at a column's foot and so read between two across clues: left in, it runs
#: the next clue's number into its text and the write is refused ("holds a clue number and text").
INSIDE_HEAD = re.compile(r"\s*yesterday\W{0,3}s\s+solutions?\W*", re.IGNORECASE)


#: A speck read as a letter between a clue's count and the next clue's number (a column rule: "(5). I 24 Figure",
#: "(9) U \u2022 17 Measures", "(7) T 9 Abstains"), its number then taken for the clue's first word. "A" is a word.
#: Only after a count: at a list's start "I 5 English" is clue 1.
SPECK_NUM = re.compile(r"(\(\d[^()]{0,8}\)\.?)(?:\s+[^\w\s()\"'\u2018\u201c&,]{1,2})*\s+([B-Zb-z|!])(?:\s+[^\w\s()\"'\u2018\u201c&,]{1,2})*"
                       r"\s+(\d{1,2})(?=[.,]?\s+[\"'\u2018\u201c]?[A-Z])")


#: A clue number read twice after a count ("(7).10 10 See 25."): no clue cites its own light.
DOUBLED_NUM = re.compile(r"(\(\d[^()]{0,8}\)\.?)\s*\b(\d{1,2})\s+\2(?=\s+[\"'\u2018\u201c]?[A-Z])")


#: The solution note at a column's foot run into one line with what is round it, between a count and the next number
#: ("(4). Yesterday's solution 21 Wow!"), where INSIDE_HEAD, a whole line, never sees it.
INSIDE_NOTE = re.compile(r"(\(\d[^()]{0,8}\)\.?)\s*(?:(?:yesterday\W{0,3}s\s+solutions?|today\W{0,3}s\s+solution\s+and\s+another\s+"
                         r"\w+\s+tomorrow)\b\W*)+(?=\d{1,2}\s+[\"'A-Z])", re.IGNORECASE)


def speck_dropped(text):
    """A list's text without each SPECK_NUM speck. One shaped like a 1 before a single figure may be that
    figure's tens ("J 2." is 12, or 2): the number is then junk ("#"), for the grid and its neighbours to place.
    "|" and "!" there are the column rule itself (before "3." they stood for no tens)."""
    return SPECK_NUM.sub(lambda m: f"{m[1]} " + ("#" if len(m[3]) == 1 and m[2] in "IiJjl" else m[3]), text)


def wrapped_direction(lines, i, m):
    """Whether HEADING_RE's match `m` on lines[i] is prose opening on "down" or "across", not a list's heading:
    lower case under a line ending on a number ("for a 21" / "down square (3, 4)."), or not in capitals, words
    following it, with a heading of capitals alone for the same list further down ("down but get no more" ...
    "DOWN"; a preamble's "Down clues consist of ..." above "ACROSS")."""
    if m.group(1) or m.group(2).isupper():
        return False
    if i and m.group(2).islower() and re.search(r"(?:^|\s)\d{1,2}$", lines[i - 1].rstrip()):
        return True
    way, rest = clue_text.direction(m.group(2)), lines[i][m.end():].strip()
    return bool(rest) and not rest[0].isdigit() and any(
        (h := HEADING_RE.match(x)) and h.group(2).isupper() and not x[h.end():].strip()
        and clue_text.direction(h.group(2)) == way for x in lines[i + 1:])


#: "Yesterday's solution" alone on its line: the caption of the solution grid beside the lists, which the OCR
#: can set in the middle of one.
SOLUTION_CAPTION = re.compile(r"\W*yesterday\W{0,2}s\s+solutions?\W*", re.IGNORECASE)


def list_resumes(before, after):
    """Whether the lines `after` a caption number on from the list in the lines `before` it: the next two numbered
    lines both rise past its last number."""
    def numbers(lines):
        found = (readings(m.group(1)) for line in lines if (m := LEAD.match(line)))
        return [min(r) for r in found if r]
    last, then = numbers(before)[-1:], numbers(after)[:2]
    return bool(last) and len(then) == 2 and last[0] < then[0] < then[1]


def sections(ocr):
    """{"across": text, "down": text}, or None when either list is missing
    and cannot be put back from the clue numbers (heads())."""
    lines = heads(ocr.splitlines())
    marks = {}
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if m and clue_text.direction(m.group(2)) not in marks and not wrapped_direction(lines, i, m):
            marks[clue_text.direction(m.group(2))] = (i, line[m.end():])
    if set(marks) != {"across", "down"} or marks["across"][0] > marks["down"][0]:
        return None
    (a, a_rest), (d, d_rest) = marks["across"], marks["down"]
    end, captions = len(lines), set()
    for i in range(d + 1, len(lines)):
        if SOLUTION_CAPTION.fullmatch(lines[i]) and list_resumes(lines[d:i], lines[i + 1:]):
            captions.add(i)
            continue
        if re.match(r"\s*[(.]*\s*(solution|yesterday|today's solution)", lines[i], re.IGNORECASE):
            # A lower-case "solution in Cluedo mystery" under a clue with no
            # count yet, its count on it or on a next line opening no clue of
            # its own ("(1,5,2,7)"), is
            # that clue's next line, not the solution's heading; a lower-case
            # "solution to yesterday's Cryptic" or "solution tomorrow" no
            # count closes still ends the list, as does one it or the next line
            # names a puzzle on ("solution 24,933", "solution of / Saturday's
            # Prize Puzzle"), one a line's "The" opens ("The / solution to
            # Saturday's"), or one opening a note ("yesterday: Highest day temp").
            if (re.match(r"\s*[a-z]", lines[i]) and i > d + 1
                    and not re.search(r"\)\W*$|\bThe\W*$", lines[i - 1])
                    and not re.search(r"^\W*\w+:", lines[i])
                    and not any(re.search(r"\d[,.]\d{3}|puzzle|crossword|prize", t, re.IGNORECASE)
                                for t in lines[i:i + 2])
                    and any(re.search(r"\(\s*\d[\d\s,.'-]*\)", t) for t in lines[i:i + 2]
                            if t is lines[i] or not re.match(r"\s*\d", t))):
                continue
            end = i
            break
    # What follows the heading on its line is a clue only when it starts
    # with a digit: "ACROSS II" is a rule the OCR read, not clue 11.
    def rest(text):
        return text if re.match(r"\s*\d", text) else ""
    # The paper's "(Solution Monday)" after the last clue is not its text,
    # nor is what follows it on the page (the next puzzle's lists).
    down = re.sub(r"(?<=[).])\s*\(\s*solution\b[^()]{0,25}\)[\s\S]*$", "",
                  rejoin([rest(d_rest)] + [lines[i] for i in range(d + 1, end) if i not in captions]), flags=re.IGNORECASE)
    down = re.sub(r"(?<=[).])\s*\(?\.?\s*solution\b[^()]{0,25}\)?[.*]?\s*$", "", down, flags=re.IGNORECASE)
    down = footer_cut(down)
    across = [line for line in lines[a + 1:d] if not INSIDE_HEAD.fullmatch(line)]
    return {"across": rejoin([rest(a_rest)] + across), "down": down}


def readings(token):
    """Every number an OCR'd clue-number token can be: "I5" -> {15}."""
    opts = [""]
    for ch in token:
        if ch.isdecimal() and ch.isascii():  # not isdigit(): "③" is one, and int("③") raises
            opts = [o + ch for o in opts]
        elif ch in SLIPS:
            opts = [o + d for o in opts for d in SLIPS[ch]]
        else:
            return set()
    return {int(o) for o in opts if o and o[0] != "0"}


def enum_readings(raw):
    """Every enumeration an OCR'd bracket can be, as printed strings: "S, 4"
    -> {"5,4", "8,4"}. Periods read as commas; spaces between counts too.
    A count of one is no light's: "(X)" read for (8) is a count lost."""
    raw = re.sub(r"\s*([,.;\-'])\s*", r"\1", raw.strip()).replace(".", ",")
    raw = re.sub(r"\s+", ",", raw)
    opts = [""]
    for ch in raw:
        if (ch.isdecimal() and ch.isascii()) or ch in ",-';":
            opts = [o + ch for o in opts]
        elif ch in SLIPS:
            opts = [o + d for o in opts for d in SLIPS[ch]]
        else:
            return set()
    return {o for o in opts if re.fullmatch(r"\d+(?:[,\-';]\d+)*", o)
            and all(0 < int(n) <= 23 for n in re.findall(r"\d+", o)) and count(o) > 1}


#: What OCR reads before a list's first clue number: specks, rules, a
#: bracket, a repeated heading ("DOWN 1 City").
SPECKS = r"?.,:;'’\"`<>«»■_|*•~^#=+\-—/\\\[\]()"
LIST_JUNK = r"(?:\s|(?i:across|down)\b|[{}])*"


def list_start(text, start):
    """A list's text from its first clue number (`start` matches one): the
    junk OCR read before it dropped (". 1 Old", "■ 2 Inform", "DOWN 1
    City", ": I Virgil's"), a number glued to its clue parted ("1.Religion",
    "1-Chinese"), a 1 read as a capital I or l and glued to its clue's first
    word read as the 1 ("I.Drunk", "ITie"), and a list led by words, its first number lost ("Tend to
    turn", "') Seeing"), led by "#" for the grid to place."""
    m = re.match(LIST_JUNK.format(SPECKS) + r"(?=\d|[IlJjt|!]\s+[\"']?[A-Z])", text)
    if m:
        return clue_text.mend_list_start(text[m.end():])
    if start.match(text):
        return text
    m = re.match(LIST_JUNK.format(SPECKS) + r"[Il](?:[.,\-]\s?)?(?=[\"']?[A-Z][a-z])", text)
    if m:
        return "1 " + text[m.end():]
    # The least junk: a quote may open the first clue.
    m = re.match(LIST_JUNK.format(SPECKS) + r"?(?=[\"']?(?:[A-Z][a-z]|A [A-Za-z]))", text)
    return "# " + text[m.end():] if m else text


#: The most characters a clue's tail may run, number and opening lost, to be taken as that clue.
LOST_OPENING = 60


def lost_opening(text, pos, start, spaced=False):
    """(clue, end) for the clue tail at `pos` (lower case words, then its count, then the
    next clue's number or the list's end), or None: a clue whose number and first line the
    OCR dropped ("way (3, 2)" for "1 Nominate a candidate, any way (3, 2)"). It takes the
    place of its light with no number (the "#" of list_start) and the words it has, so the
    other clues of the reading stand; its lower case opening has the vote call it
    "starts mid-clue", never filed as it is.

    `spaced` (the list mended, clues' `tails`): a tail after the space the clue before it left, mid-list
    ("15 Counsel (4). paniment (7). 19 Half changed", Gale 1937-12-30: the 1936-40 Times prints four clue
    columns, read as two, so a clue's second line sits in the row of the other column's next clue). A
    count closed by a stop ("(4).") leaves the space before the tail (BRACKET takes only the space before
    the stop), and lost_opening wanted the tail at `pos`: every such page stopped "cannot find a clue
    number at: ' paniment (7) 19 Half changed yct 29Hcr '" (1,018 readings of 854 Gale 1936-40 pages,
    10-31 census)."""
    if spaced:
        pos += len(text[pos:]) - len(text[pos:].lstrip())
    if not re.match(r"[a-z]", text[pos:pos + 1]):
        return None
    for e in BRACKET.finditer(text, pos, pos + LOST_OPENING + 14):
        body = text[pos:e.start()].strip()
        raw = next(g for g in e.groups() if g is not None)
        if len(body) > LOST_OPENING or not enum_readings(raw):
            continue
        if re.search(r"\s\d{1,2}\s+[A-Z]", body):
            return None
        if text[e.end():].strip() and not start.match(text, e.end()):
            return None
        return {"tokens": [set()], "text": body, "enums": enum_readings(raw), "see": None}, e.end()
    return None


#: The words a "See N" clue's own text runs on from N with: a preposition or conjunction joining the clue it
#: names to the rest of its wordplay ("See 16 about", "See 10 with", "See 5 for"). A content word after a bare
#: "See 5" is a neighbour column's tail the reader set beside it ("28 See 5 / purple damask (4)", Times 1944-12-15).
SEE_RUN_WORDS = ("about|above|after|against|along|among|and|around|as|at|before|behind|below|beside|between|beyond|but|"
                 "by|for|from|if|in|inside|into|less|like|minus|near|nor|of|off|on|or|out|over|perhaps|plus|round|so|"
                 "than|then|through|to|too|under|until|up|upon|with|within|without|yet")
#: Words a "See N" clue's own text runs on in ("19 See 16 about covering Australian port (9).", "16 See 10
#: with reference to current affairs (9)."): a SEE_RUN_WORDS word, at least one more word, no figure, its count.
SEE_RUN_ON = re.compile(rf"\s+(?:{SEE_RUN_WORDS})\b[.,;:]?(?:\s+[.,;:]?[A-Za-z][a-z'\-]*[.,;:!?]?){{1,12}}"
                        r"\s*\(\d{1,2}(?:[,\-]\s?\d{1,2})*\)")
#: A text holding such a clue: "See N" (no stop after it), then SEE_RUN_ON.
SEE_RUN_TEXT = re.compile(r"\b[Ss][ec]e\s+\d{1,2}(?:\s*(?:across|down|ac|dn)\b)?" + SEE_RUN_ON.pattern)


def see_runs_on(rest, tail):
    """Whether the "See N" `tail` opening a clue's `rest` is the start of that clue's own text, not a bare
    continuation: printed with no stop after its number, it runs on with a joining word and more words to
    a count (SEE_RUN_ON). Failure shapes r14, 10-28: "19 See 16 about covering Australian port (9)" was
    closed at "See 16", and the list stopped parsing at "about" (Times 1983-11-05, 1974-12-12)."""
    if not tail or tail.group(0).endswith("."):
        return False
    return bool(SEE_RUN_ON.match(rest, tail.end()))


#: What OCR sets between a "See N" clue's number and the next clue's: a stray bracket or stop ("2 See 24). 3 One has",
#: "13 See 12 . 14 Who loves", "29 See 6: : 30 Fresh"). A tail followed by such specks and then a clue number is the
#: bare See clue the specks follow, the number after them the next clue's.
SEE_SPECKS = re.compile(r"(?:\s*[)\]}.,;:'\"~|*\u2022_\-])+(?=\s)")
#: The most characters a "See N" clue's own words may run, after its number, to the count that closes them.
SEE_OWN_TEXT = 100


#: GLUED_WORD (clues, see_own_text; any paper): a clue's number run into a first word that GLUED_NUMBER (3 letters or more)
#: leaves out: a first-person contraction ("1I'm", "7I'll"; the I may be read l or |) or a word of one or two letters
#: followed by a lower-case word ("5to a", "17A man"). Where a list stopped "cannot find a clue number" the reader lost
#: the whole list, and the page's other reader had no second vote on any clue of it. Read only where nothing else takes
#: the text and the number is the one after the clue before (clue_text.glued_number's `prev` rule).
GLUED_CONTRACTION = re.compile(r"\s*(\d{1,2})(?=[Il|]['\u2019][a-z]{1,2}\b)")
GLUED_SHORT = re.compile(r"\s*(\d{1,2})(?=[A-Za-z]{1,2}\s+[a-z])(?!(?:st|nd|rd|th)\b)")


def glued_word(text, prev):
    """(number, length of what to cut) when `text`, where a clue should open, opens on a clue number run into a
    contraction or a short word (GLUED_WORD), else None. `prev`: the clue before's number (0 at a list's start)."""
    for rx in (GLUED_CONTRACTION, GLUED_SHORT):
        m = rx.match(text)
        if m:
            n = int(m.group(1))
            if prev < n <= (prev + 12 if prev else 40):
                return n, m.end()
    return None


def see_own_text(text, pos, start, tails=False, prev=0):
    """Whether the text at `pos`, after a "See N" tail the list's parse found no clue number behind, is that clue's own
    words and count ("27 See 1 across (two words) (4, 3)", "26 See 8; there is likewise a nominal association with 1
    down (4)", "27 See 144 (anag.) (8)": a See clue the Times prints with its own count): words closed within
    SEE_OWN_TEXT characters by a count that the next clue's number, or the list's end, follows. Only where the list
    would otherwise stop "cannot find a clue number" (no number, no clue tail lost_opening takes, no number glued
    to its first word): a list that parses without it parses as it did."""
    if not text[pos:].strip() or start.match(text, pos) or lost_opening(text, pos, start, spaced=tails) \
            or clue_text.glued_number(text[pos:], prev) or glued_word(text[pos:], prev):
        return False
    for e in BRACKET.finditer(text, pos, pos + SEE_OWN_TEXT):
        if not enum_readings(next(g for g in e.groups() if g is not None)):
            continue
        return not text[e.end():].strip() or bool(start.match(text, e.end()))
    return False


#: The most characters of a list's head a clue tail may run before the first clue number.
HEAD_TAIL = 60


def head_tail_end(text, start):
    """Where the first clue number stands after the clue tail heading list `text` ("7) 2 Make extravagant", "6). 7 One
    of the things", "10, 5). 18 It goes", "memory of Major- 11 Apathetic": the end of a clue whose words lie in the
    column before, cut off here, its count's opening bracket lost or no count at all), or None: the tail has no open
    bracket (a clue's own words carry one) and the number is a clue number (`start`) after a space, within HEAD_TAIL
    characters. Only a list whose first token no number or clue tail takes: it stopped "cannot find a clue number"."""
    for m in re.finditer(r"(?<=\s)\d{1,2}(?=\s)", text[:HEAD_TAIL + 3]):
        if m.start() and start.match(text, m.start()):
            return None if "(" in text[:m.start()] else m.start()
    return None


#: A direction word as the lights name it.
SHORT_WAYS = {"ac": "across", "dn": "down"}


#: Two numbers heading one clue with the comma between them lost, "7 8 Lake with only a key? (10)".
LOST_COMMA = re.compile(r"(^\s*|\)\.?\s+)(\d{1,2}) (\d{1,2}) (?=[A-Z][a-z' ])")


def linked_commas(text):
    """A list's text with the comma back between a linked clue's two numbers: only consecutive numbers, and only
    where the second heads no clue of its own in the list."""
    def mended(m):
        first, second = int(m.group(2)), int(m.group(3))
        own = re.search(rf"(?:^\s*|\)\.?\s+){second}[.,]?\s", text)
        return m.group(0) if second != first + 1 or own else f"{m.group(1)}{first}, {second} "
    return LOST_COMMA.sub(mended, text)


def clues(text, see=True, tails=False):
    """The clues of one list in printed order: [{"tokens": [number readings
    of each light it names], "text", "enums": {readings}, "see": n}].

    A clue starts at a number token at the start of the list or after the
    previous clue's enumeration; its text runs to its own enumeration. A
    "See N" continuation carries no enumeration and ends where the next
    number starts; one its words run on from is the clue's own text
    (see_runs_on), but with `see` False (the list as read: the vote's ranking). `tails` True reads a clue
    tail after a clue mid-list (lost_opening's `spaced`): a mend, as `see`, the archive.org reader's."""
    # The Independent prints a linked clue's numbers with slashes and a direction letter ("1/9", "17/5A/15":
    # INDY_LINKS), a slash glued to the numbers either side.
    # LINKED_HEAD_TAIL: a head naming several lights ("18 and 25", "5&15", "6and6 down", "12,3,24ac,24dn") also ends
    # where its last number or direction word is dashed or glued to the clue's first word ("25-No sudden", "5&15Do
    # repeat", "11 & 12Raves", "downThis"): the clue opens there, not on its first number with "and 25-No ..." as
    # words. Only a head with a second number: a lone number glued to a word stays glued_number's, and so does one
    # with a speck between its two digits ("1,7Breach", clue 17: clue_text.GLUED_PAIR).
    start = re.compile(rf"\s*((?:{NUM}(?:(?-i:[AD])(?=/))?|{JUNK_NUM}(?-i:(?=\s+[\"']?[A-Z])))"
                       rf"(?P<links>(?:(?:\s*(?:,|&|and)\s*|/)\d{{1,2}}(?:(?-i:[AD])\b|\s*(?:across|down|ac|dn))?)+)?)"
                       rf"(?:[.,*]?\s+(?=\S)|(?(links)(?:\s*[-\u2013\u2014]\s*(?=(?-i:[A-Z\"'\u2018\u201c]))|(?<!(?<!,)\b\d,\d)(?=(?-i:[A-Z][a-z])))|(?!)))",
                       re.IGNORECASE)
    text = linked_commas(clue_text.mend_between_clues(text))
    # A count's brackets read as angles ("<6> 12 French") ran the two clues into one.
    text = re.sub(r"<\s?(\d{1,2}(?:\s?[,\-]\s?\d{1,2})*)\s?>", r"(\1)", text)
    # The initial of "O. Henry" read as a figure stands as a clue number inside the clue.
    text = re.sub(r"(?<!\S)0\.(?=\s[A-Z][a-z])", "O.", text)
    text = speck_dropped(DOUBLED_NUM.sub(r"\1 \2", INSIDE_NOTE.sub(r"\1 ", text)))
    # Nor is a speck after the list's last count ("(6-3). I" before the next list's heading).
    text = re.sub(r"(\(\d[^()]{0,8}\)\.?)(?:\s+(?:[B-Z]|[^\w\s()\"'?]))+\s*$", r"\1", text)
    # A count before a capitalised word, at most a speck between ("(5). He",
    # "(6). '• He", "(4). 'lO \"Fear"), ends a clue: the next one's number
    # is what the speck reads as, else lost ("#"), for the grid to place.
    def lost_number(m):
        # A linked clue's head printed without a space ("(8). 5,20 How",
        # "(6). 4&22 Who") is the next clue's numbers, not a speck: read
        # as "#" its first light was lost (Gale 1981-09-09, 1993-10-29).
        if not enum_readings(m[1]) or readings(m[2]) or LINKED_HEAD.fullmatch(m[2]):
            return m[0]
        core = m[2].split()[-1].strip(".,;:'\")") if m[2].strip() else ""
        return f"({m[1]}) {core if readings(core) else '#'} "
    text = re.sub(r"\(([^()]{1,8})\)\.?\s*((?:[^\w\s()]{1,3}\s+){0,3}?[^\s(]{0,4}?)\s+(?=[A-Z][a-z']|[A-Z]\s|[\"'][A-Z])",
                  lost_number, text)
    text = list_start(text, start)
    out, pos = [], 0
    while pos < len(text):
        m = start.match(text, pos)
        if not m:
            lost = lost_opening(text, pos, start, spaced=tails)
            if lost is None:
                # A number run into its first word ("1.5Carolyn", "1,7Breach"): the next number in order, split.
                prev = max(out[-1]["tokens"][0], default=0) if out and out[-1]["tokens"] else 0
                glued = clue_text.glued_number(text[pos:], prev) or glued_word(text[pos:], prev)
                if glued:
                    text = text[:pos] + f" {glued[0]} " + text[pos + glued[1]:]
                    continue
                cut = None if out or pos else head_tail_end(text, start)
                if cut:
                    text = text[cut:]
                    continue
                return None, f"cannot find a clue number at: {text[pos:pos + 40]!r}"
            out.append(lost[0])
            pos = lost[1]
            continue
        body_from = m.end()
        # Only the lead number may be junk; the ones it links ("1,4",
        # "10,9dn") are numbers, and the commas and "dn" between are not.
        head = re.sub(r"^(\d{1,2})[AD](?=/)", r"\1", m.group(1))
        lead = re.match(rf"{NUM}(?![\-~^*{DIGITISH}])|{JUNK_NUM}", head)
        links = re.sub(r"(?:across|down|and|ac|dn)\b", " ", head[lead.end():], flags=re.IGNORECASE)
        links = re.sub(r"(?<=\d)[AD]\b", " ", links)  # a direction letter after a slashed number ("5A"), not a digit slip
        tokens = [readings(lead.group(0))] + [readings(t) for t in re.findall(NUM, links)]
        # The direction word a later number carries ("16, 4 Across") names THAT number's light: kept per token
        # ([None] for the lead), for lay_loose to place the tail on the light of that direction.
        # "and" read as a comma and a direction letter ("20A") as a word, so each number carries its own direction.
        ways = [None] + [SHORT_WAYS.get(w.lower(), w.lower()) if w else None
                         for _n, w in re.findall(rf"({NUM})(?:\s*(across|down|ac|dn)\b)?",
                                                 re.sub(r"(?i)and", ",", re.sub(r"(?<=\d)([AD])\b", lambda m: " across" if m[1] == "A" else " down",
                                                                                head[lead.end():])), flags=re.IGNORECASE)]
        rest = text[body_from:]
        see_ref = SEE_RE.match(rest)
        tail = see_ref and re.match(r"s[ec]e\s+(?:[lI]\d|\d[lI]|\d+)(?:\s*(?:across|down|ac|dn)\b)?" + SEE_LINKED + r"\.?",
                                rest, re.IGNORECASE)
        see_pos = body_from + tail.end() if see_ref else 0
        see_count = see_ref and re.compile(r"\s*\(\d{1,2}(?:[,\-]\s?\d{1,2})*\)\s*\.?(?=\s|$)").match(text, see_pos)
        see_specks = see_ref and not see_count and SEE_SPECKS.match(text, see_pos)
        if see_specks and not start.match(text, see_specks.end()):
            see_specks = None
        if see_ref and not (see and see_runs_on(rest, tail)) \
                and not (see and not see_count and not see_specks and see_own_text(
                    text, see_pos, start, tails, max(out[-1]["tokens"][0], default=0) if out and out[-1]["tokens"] else 0)):
            # "See 12" (and maybe "Across."), then the next clue's number.
            out.append({"tokens": tokens, "ways": ways, "text": tail.group(0).rstrip("."),
                        "enums": set(), "see": see_number(see_ref.group(1))})
            pos = see_pos
            # The 1950s Times prints a count after its See ("3 See 27 (4)."): not the
            # next clue's number, so it is passed over (the list then stopped there); so are the
            # specks between it and the next clue's number.
            if see_count:
                pos = see_count.end()
            elif see_specks:
                pos = see_specks.end()
            continue
        # "See Preamble" prints no count and names no number (Cyclops 199's
        # 1/29/40/78/58/60): it ends where the next clue's number starts, as
        # a "See N" does, not at the next clue's bracket.
        pre = re.match(r"see\s+preamble\b\.?", rest, re.IGNORECASE)
        if pre:
            out.append({"tokens": tokens, "text": pre.group(0).rstrip("."), "enums": set(), "see": None})
            pos = body_from + pre.end()
            continue
        # The clue ends at the first bracket that is followed by the next
        # clue's number or the list's end. Its content is the count, read
        # with the slips; ")" itself is often read as "1", and "(?)" is a
        # count lost, which still ends the clue.
        end = None
        for e in BRACKET.finditer(rest):
            after = rest[e.end():]
            # A bracket that reads as no count ends the clue only before a
            # number with a digit in it: "(laugh!) is beginning" is not
            # clue 15's start.
            lost = not enum_readings(next(g for g in e.groups() if g is not None))
            if not after.strip() or (start.match(rest, e.end())
                                     and not (lost and not re.match(r"\s*\S?\d", after))) \
                    or (not lost and lost_opening(rest, e.end() + len(after) - len(after.lstrip()), start)):
                end = e
                break
        if end is None:
            out.append({"tokens": tokens, "text": rest.strip(), "enums": set(), "see": None})
            break
        raw = next(g for g in end.groups() if g is not None)
        enums = enum_readings(raw)
        if end.group(2) and re.search(r"[1lI]$", raw):
            enums |= enum_readings(raw[:-1])
        out.append({"tokens": tokens, "ways": ways, "text": rest[:end.start()].strip(),
                    "enums": enums, "see": None})
        pos = body_from + end.end()
    return out, None


# ------------------------------------------------------------ the numbering

#: Above the highest clue number a 15x15 here prints (32, over the Guardian
#: and Canberra 15x15s we hold): a list may have lost clues, so its length
#: does not bound its numbers.
TOP_NUMBER = 36


def _kept(options, top):
    """(most, fwd, bwd) for one list's lead-number `options` (a set of
    readings per clue, in print order): the most clues whose numbers can
    stand at once, and per (clue, reading) the best count of a standing run
    ending (fwd) and starting (bwd) there. A list's numbers rise, so the
    k-th of n clues reads at least k and at most `top` - (n - k); two that
    stand k clues apart differ by at least k, the clues between needing
    numbers of their own."""
    n = len(options)
    ok = [{v for v in opts if i + 1 <= v <= top - (n - 1 - i)} for i, opts in enumerate(options)]
    fwd, bwd = {}, {}
    for i in range(n):
        for v in ok[i]:
            fwd[i, v] = 1 + max((c for (j, u), c in fwd.items() if j < i and v - u >= i - j), default=0)
    for i in reversed(range(n)):
        for v in ok[i]:
            bwd[i, v] = 1 + max((c for (j, u), c in bwd.items() if j > i and u - v >= j - i), default=0)
    return max(fwd.values(), default=0), fwd, bwd


def numbering(options, top):
    """Each clue's lead-number readings narrowed to the ones its list's order
    allows: the readings it takes in every reading of the list that keeps the
    most numbers standing, else set() (a number OCR misread past its slips,
    "10" for 20, "75" for 25, left for the grid to place)."""
    most, fwd, bwd = _kept(options, top)
    out = []
    for i in range(len(options)):
        best = {v for (j, v), c in fwd.items() if j == i and c + bwd[i, v] - 1 == most}
        drop = options[:i] + [set()] + options[i + 1:]
        out.append(best if best and _kept(drop, top)[0] < most else set())
    return out


class Parsed(dict):
    """A parsed clue list ({"across": [...], "down": [...]}) that also carries `shared`: the linked clues
    split_shared took out, [(direction, clue)]. A dict, so every reader of the lists is unchanged; one that
    rebuilds the lists drops `shared`, and those clues are then lost as they were before."""
    shared = ()


#: LIST_FOOTER's other half, for a footer on a line of its own or worded past it ("Yesterday's cryptic", "Scribble space").
LAST_FOOTER = re.compile(r"^\W*(?:solutions?\b|yesterday|scribble space)|\b(?:puzzle|crossword|cryptic) tomorrow\b", re.I)


def without_footer(parsed):
    """The clue list `parsed` without the page furniture the OCR ran on under a list ("Solution and another cryptic puzzle
    tomorrow"): a list's last entry when it has no number, no count and those words (LAST_FOOTER). A clue in all but words,
    it lies on no light, so no grid fits the list with it."""
    out = Parsed()
    out.shared = list(getattr(parsed, "shared", ()))
    for direction, clues in parsed.items():
        last = clues[-1] if clues else None
        junk = last and not any(last["tokens"]) and not last["enums"] and last.get("see") is None \
            and LAST_FOOTER.search(last["text"] or "")
        out[direction] = clues[:-1] if junk else clues
    return out


def split_shared(parsed):
    """`parsed` with each linked clue whose head number the clue just before it in the list also heads taken out,
    kept in `.shared` (a Parsed). Only the clue right after: a repeated number further on is a misread number
    (Times 13,683's "1.4" for 24, left for the grid to place), not a shared head. A shared head prints one number over several clues: the FT's "28 and 7",
    "28 and 11" and "28, 29 and 23 across" are three clues under head 28. A list that repeats a number would
    fail numbering() and match(); the extra clues are filed as the light's alsoLeads (groups.join_shared,
    shared_clues). `parsed` itself when no clue repeats a head."""
    out, shared = {}, []
    for direction in ("across", "down"):
        prev, keep = None, []
        for clue in parsed[direction]:
            lead = clue["tokens"][0] if clue["tokens"] else None
            head = next(iter(lead)) if lead and len(lead) == 1 and clue["see"] is None else None
            was, prev = prev, head
            if head is not None and len(clue["tokens"]) > 1 and head == was:
                shared.append((direction, clue))
                continue
            keep.append(clue)
        out[direction] = keep
    if not shared:
        return parsed
    got = Parsed({**parsed, **out})
    got.shared = [*getattr(parsed, "shared", ()), *shared]
    return got


def renumber(parsed):
    """`parsed` with its lists' clue numbers put in order (numbering()), and
    a list that runs on into the other's heading put back: the down list's
    "12 ... 29, 2, 3" is across 12 to 29 read under a DOWN heading printed
    too early, and an across list's "... 28, 1, 2" the down list's head. The
    split moves only when it stands at least HEADLESS_RUN more numbers."""
    parsed, _ = clue_repair.split_run_on(parsed)
    parsed = split_shared(parsed)
    shared = getattr(parsed, "shared", ())
    across, down = parsed["across"], parsed["down"]
    every = across + down
    top = max(TOP_NUMBER, len(every))
    leads = [{n for n in c["tokens"][0] if n <= 99} for c in every]

    def standing(s):
        return _kept(leads[:s], top)[0] + _kept(leads[s:], top)[0]
    here = len(across)
    split = max(range(1, top), key=lambda s: (standing(s), s == here), default=here)
    if standing(split) - standing(here) < HEADLESS_RUN:
        split = here
    out = {}
    for direction, part, opts in (("across", every[:split], leads[:split]),
                                  ("down", every[split:], leads[split:])):
        out[direction] = [{**c, "tokens": [n] + c["tokens"][1:]}
                          for c, n in zip(part, numbering(opts, top))]
    if shared:
        out = Parsed(out)
        out.shared = list(shared)
    return out, split != here


# ------------------------------------------------------------ the cross-check

count = clue_text.count_total


#: Stays here: the slip tables are calibrated on Trove's engine and each reading is confirmed by the grid.
#: A printed count and the ones OCR reads it as past SLIPS' letters, as
#: counted over the scans whose grid disagreed with one count: a thin 7 and
#: a 1, the loops of 3, 5, 6, 8 and 9. A count of several words slips only
#: between 1 and 7: "(5, J)" over a ten is (5,5) lost, not (9,1).
DIGIT_SLIPS = {"1": "7", "3": "58", "5": "36789", "6": "78", "7": "159", "8": "3569", "9": "57"}
PART_SLIPS = {"1": "7", "7": "1"}
#: The most counts one puzzle may have read through DIGIT_SLIPS: a grid
#: misread by one square changes four lights, so a few slips are the
#: clues' and many are the grid's.
MOST_DIGIT_SLIPS = 2


def digit_slips(enum):
    """The readings with one digit read as another (DIGIT_SLIPS, PART_SLIPS)."""
    slips = DIGIT_SLIPS if enum.isdecimal() and enum.isascii() else PART_SLIPS
    return {enum[:k] + to + enum[k + 1:]
            for k, ch in enumerate(enum) for to in slips.get(ch, "")}


def pointer_lights(parsed):
    """{light id: the number its "See N" clue points at} for each light the lists give a bare "See N" clue
    (LINK_BACK_POINTER: the print's own mark of which light a linked head's number names)."""
    out = {}
    for direction in ("across", "down"):
        for clue in parsed[direction]:
            if clue["see"] is not None and len(clue["tokens"]) == 1 and len(clue["tokens"][0]) == 1:
                out[f"{next(iter(clue['tokens'][0]))}-{direction}"] = clue["see"]
    return out


def linked_group(clue, lid, direction, length, pointers=None):
    """([light ids of the clue's answer], None) for the clue headed at light `lid`, or (None, why): its head
    light, then each further number's light (the head's own direction word, "24dn", names it, else the only
    light a number has, else the one the print's own "See N" clue points back at the head from (LINK_BACK_POINTER,
    `pointers`: pointer_lights), else the list's direction). `length` is {light id: its cells}."""
    group = [lid]
    ways = clue.get("ways") or []
    for ti, t in enumerate(clue["tokens"][1:], 1):
        if len(t) != 1:
            return None, f"{lid}: unreadable linked number"
        m = next(iter(t))
        other = [f"{m}-{d}" for d in ("across", "down") if f"{m}-{d}" in length]
        if not other:
            return None, f"{lid} links to {m}, which the grid does not number"
        # LINKED_WAY: the head's own direction word for this number ("24dn", "20A") names its light.
        way = ways[ti] if ti < len(ways) else None
        back = [o for o in other if (pointers or {}).get(o) == int(lid.split("-")[0])]
        group.append(f"{m}-{way}" if way and f"{m}-{way}" in other else other[0] if len(other) == 1 else
                     back[0] if len(back) == 1 else
                     (f"{m}-{direction}" if f"{m}-{direction}" in other else other[0]))
    return group, None


def misread_head(group, enums, length, parsed, pointers):
    """The light of the linked `group` (linked_group's, head first) that shows a misread head ("1A fishy end? (5)"
    read "LA", the A a 4: telegraph-5573 linked 1 and 4 down), or None: the link stands.

    A partner that the same list prints as a clue of its own, its own count filling its own cells, may still be
    linked: the Times prints "3, 27 When the ... (6,2,6)" and "27 One kind of 25 (4)" (times-3471, HOUNDS OF
    SPRING and RING), so such a partner alone refuses nothing. The link is refused when the print does not bear it
    out either: no count of the head as read (`enums`, before digit_slips) fills the group, or one fills the head
    and the lights outside the group whose "See N" names it (`pointers`: pointer_lights), the true partners. A
    partner whose words name the head's number ("Set 6.") is a misread pointer, not a clue of its own."""
    head = group[0].split("-")[0]

    def own_clue(lid):
        n, way = lid.split("-")
        return any(len(c["tokens"]) == 1 and int(n) in c["tokens"][0] and c["see"] is None
                   and re.search(r"[^\W\d_]", c["text"] or "") and head not in re.findall(r"\d+", c["text"])
                   and any(count(e) == length[lid] for e in c["enums"]) for c in parsed[way])

    partner = next((g for g in group[1:] if own_clue(g)), None)
    if partner is None or not enums:
        return None
    read = {count(e) for e in enums}
    named = [p for p, n in pointers.items() if str(n) == head and p in length and p not in group]
    borne = sum(length[g] for g in group) in read
    return partner if not borne or (named and length[group[0]] + sum(length[p] for p in named) in read) else None


def shared_clues(parsed, grid):
    """[(clue, None)] for groups.join_shared: each clue split_shared kept in `parsed.shared`, laid on `grid`
    as a head of its own light, its group read as match reads it, its count the one reading that fills the
    group's cells. A clue that fits no light or count is left out (it was refused with the whole list before)."""
    import puzzle_io
    length = {f"{n}-{d}": len(c) for (n, d), c in rg.light_cells(grid).items()}
    out = []
    for direction, clue in getattr(parsed, "shared", ()):
        lead = clue["tokens"][0]
        lid = f"{next(iter(lead))}-{direction}" if len(lead) == 1 else None
        if lid not in length:
            continue
        group, why = linked_group(clue, lid, direction, length)
        if why or not (clue["text"] or "").strip():
            continue
        fits = sorted({e for e in clue["enums"] if count(e) == sum(length[g] for g in group)})
        if len(fits) != 1:
            continue
        seps = puzzle_io.separators(fits[0], [length[g] for g in group])[0]
        out.append(({"lights": [(int(g.split("-")[0]), g.split("-")[1]) for g in group],
                     "clue": f"{clue['text']} ({fits[0]})", "separators": seps or None}, None))
    return out


def match(parsed, grid):
    """Lay the parsed clues on the grid's lights. Returns ({light id:
    (clue text, enumeration or None, group or None)}, None) when every clue
    the OCR kept agrees with the grid, else (None, the first disagreement).
    A light the OCR lost is absent from the map."""
    parsed = split_shared(parsed)
    lights = rg.light_cells(grid)
    length = {f"{n}-{d}": len(c) for (n, d), c in lights.items()}
    out, slipped, cited = {}, [], {}
    pointers = pointer_lights(parsed)
    for direction in ("across", "down"):
        expected = [n for (n, d) in lights if d == direction]
        i = 0
        # A clue the page prints at its list's end under a number no light
        # there has (29 across as "20") is read where it is printed.
        clues_here = sorted(parsed[direction], key=lambda c: bool(
            c.get("printedLast")) and not set(c["tokens"][0]) & set(expected))
        for ci, clue in enumerate(clues_here):
            # The first light still to come whose number the token can read as.
            first = clue["tokens"][0]
            j = next((k for k in range(i, len(expected)) if expected[k] in first), None)
            if j is None and i < len(expected):
                # A number misread past every slip ("11" for 21, "f" for 6) is
                # placed only when the next clue with a number left, or the
                # list's end, leaves it exactly one light, and its count must
                # still fit that light.
                k = next((k for k in range(1, len(clues_here) - ci)
                          if clues_here[ci + k]["tokens"][0]), None)
                if (k is None and len(clues_here) - ci == len(expected) - i) or \
                        (k is not None and i + k < len(expected)
                         and expected[i + k] in clues_here[ci + k]["tokens"][0]):
                    j = i
                elif clue["enums"] and len(clue["tokens"]) == 1:
                    # A clue lost before it: the one light its count fits
                    # among those the clues around it leave.
                    last = (len(expected) - (len(clues_here) - ci) if k is None else
                            next((m for m in range(i + k, len(expected))
                                  if expected[m] in clues_here[ci + k]["tokens"][0]), len(expected)) - k)
                    fit = [m for m in range(i, last + 1)
                           if any(count(e) == length[f"{expected[m]}-{direction}"] for e in clue["enums"])]
                    j = fit[0] if len(fit) == 1 else None
            if j is None:
                # A clue whose number was lost ("[]") belongs on the light the grid numbers next:
                # named, so the readers ask only the columns holding it (an unnamed disagreement
                # asks every column: FT 1983-08-16, 6 of 192 asks).
                nxt = f" (the next is {expected[i]}-{direction})" if not first and i < len(expected) else ""
                return None, (f"{direction} clue {sorted(first)} names no light the grid "
                              f"numbers after {expected[i - 1] if i else 'the start'}{nxt}")
            n = expected[j]
            i = j + 1
            lid = f"{n}-{direction}"
            group, why = linked_group(clue, lid, direction, length, pointers)
            if why:
                return None, why
            if clue["see"] is not None:
                if not any(f"{clue['see']}-{d}" in length for d in ("across", "down")):
                    return None, f"{lid} says see {clue['see']}, which the grid does not number"
                out[lid] = (clue["text"], None, None)
                continue
            if len(group) > 1 and misread_head(group, clue["enums"], length, parsed, pointers):
                group = [lid]  # the head's second number is a misread: its count is its own light's, or fits none
            total = sum(length[g] for g in group)
            fits = sorted(e for e in clue["enums"] if count(e) == total)
            # A count that takes in another light's answer (cited_word): held to the end, where two must name it.
            if clue["enums"] and not fits and len(group) == 1 and (
                    found := source_rows.cited_word(clue["text"], lid, {count(e) for e in clue["enums"]}, length)):
                fits = sorted(e for e in clue["enums"] if count(e) == found[1])
                cited.setdefault(found[0], []).append((lid, fits))
            if clue["enums"] and not fits:
                # A 7 printed thin reads as 1, a 5 as 3: only the light decides.
                fits = sorted({s for e in clue["enums"] for s in digit_slips(e)
                               if count(s) == total})
                slipped.append(lid)
            if clue["enums"] and len(fits) != 1:
                return None, (f"{lid}: the enumeration reads as {sorted(clue['enums'])}, "
                              f"the grid holds {total} letters")
            enum = fits[0] if fits else None
            out[lid] = (clue["text"], enum, group if len(group) > 1 else None)
    for lid, fits in (found[0] for found in cited.values() if len(found) == 1):
        return None, f"{lid}: the enumeration reads as {fits}, the grid holds {length[lid]} letters"
    if len(slipped) > MOST_DIGIT_SLIPS:
        return None, f"the counts of {', '.join(slipped)} fit the grid only read as other digits"
    return out, None


#: The Canberra Times grid's side, which a rebuild searches unless the scan
#: reads as one of SIDES (some 1983 Sundays print a 13x13).
SIDE = 15
SIDES = (13, 15)
#: The most cells a scanned grid may misread and still pick one of several
#: grids the clue list allows: OCR's grid reader loses a square or two, not a
#: pattern.
IMAGE_SLACK = 6


def closest(image):
    """reconstruct_grid.unique_grid's `pick`: the one grid nearest the scan,
    when it is clearly nearest and near; None without a scan."""
    if not image:
        return None

    def pick(grids):
        def off(g):
            if len(g) != len(image) or len(g[0]) != len(image[0]):
                return len(g) * len(g[0])
            return sum(a != b for ra, rb in zip(g, image) for a, b in zip(ra, rb))
        ranked = sorted(grids, key=off)
        best = off(ranked[0])
        if best <= IMAGE_SLACK and (len(ranked) == 1 or off(ranked[1]) > best):
            return ranked[0]
        return None
    return pick


def mirrored(options):
    """The across lights' lengths, each read off its `options` (the counts
    its clue's enumeration can be; None for no count) and its mirror's: a
    symmetric grid's k-th across light from the start is as long as the k-th
    from the end. A pair that disagrees is a count misread, and both go
    unknown; past MOST_DIGIT_SLIPS such pairs the list has lost a clue and
    stands as read."""
    out = [next(iter(o)) if o and len(o) == 1 else None for o in options]
    broken = 0
    for i in range(len(options) // 2):
        j = len(options) - 1 - i
        a, b = options[i], options[j]
        both = a & b if a and b else a or b
        if a and b and not both:
            broken += 1
        out[i] = out[j] = next(iter(both)) if both and len(both) == 1 else None
    if broken > MOST_DIGIT_SLIPS:
        return [next(iter(o)) if o and len(o) == 1 else None for o in options]
    return out


def clue_spec(parsed):
    """[(number or None, direction, length or None)] for the parsed clue list: what the backsolve's search is given
    (rebuild). What the OCR leaves uncertain is None."""
    spec = []
    for direction in ("across", "down"):
        options = [{count(e) for e in clue["enums"]} or None
                   if len(clue["tokens"]) == 1 and clue["see"] is None else None
                   for clue in parsed[direction]]
        lengths = mirrored(options) if direction == "across" else \
            [next(iter(o)) if o and len(o) == 1 else None for o in options]
        for clue, length in zip(parsed[direction], lengths):
            tokens = clue["tokens"][0]
            spec.append((next(iter(tokens)) if len(tokens) == 1 else None, direction, length))
    return spec


def rebuild(parsed, image=None, side=None, blank=(), nodes=None):
    """The one grid the clue list's numbers and lengths allow, or (None, why).
    What the OCR leaves uncertain goes in unknown: a number read several
    ways, an enumeration read several ways, and each light of a linked clue,
    whose count is their sum. The across lengths are read with their mirrors
    (mirrored()). The grid is `side`, else the scan's side (SIDES), else SIDE. Several
    grids are settled by the scan (`image`, the grid read off it even where
    it disagrees with the clues)."""
    spec = [(n, d, None if d in blank else length) for n, d, length in clue_spec(parsed)]
    side = side or (len(image) if image and len(image) == len(image[0]) and len(image) in SIDES else SIDE)
    import ocr_remote  # the search, on the desktop when it answers
    return rg.unique_grid(spec, cols=side, rows=side, max_nodes=nodes or REBUILD_NODES,
                          pick=closest(image), search=ocr_remote.reconstruct)


#: SIDE_LADDER: the other sides a backsolve tries when the grid picture is unread and SIDE's search finished with no grid
#: (the clue list's lengths cannot fill a 15x15). Every Gale paper's crossword is a square of an odd side (trove_grid.SIZES),
#: and a page whose lattice cannot be measured says nothing of which. A side can hold the list only when each direction's known
#: light lengths fit its cells and its longest light fits a row; the sides that can are tried nearest SIDE first.
SIDE_LADDER = (13, 17, 11, 19, 21, 9)


def ladder_sides(parsed):
    """The sides of SIDE_LADDER a clue list `parsed` can fill, in the order to try."""
    spec = clue_spec(parsed)
    longest = max((n or 0 for _, _, n in spec), default=0)
    totals = {d: sum(n or 0 for _, dd, n in spec if dd == d) for d in ("across", "down")}
    return [n for n in SIDE_LADDER if n >= longest and max(totals.values(), default=0) <= n * n]


#: SOLVE_NODES_X: a backsolve whose search ran out of budget is run once more with this many times the nodes (the search is a
#: count of nodes, so the same list gives the same answer; a unique grid of a finished search stands whatever the budget).
SOLVE_NODES_X = 4
#: MOST_LOST: the most numbers a clue list may have lost (rg.number_gaps) for the backsolve to place them itself (lost_lights).
MOST_LOST = 2


def _cause(why):
    return getattr(why, "cause", None)


def rebuild_big(parsed, image=None, side=None):
    """rebuild(), and where its search ran out of budget, run again with SOLVE_NODES_X times the nodes."""
    got = rebuild(parsed, image, side=side)
    if got[0] is None and _cause(got[1]) == "budget":
        return rebuild(parsed, image, side=side, nodes=REBUILD_NODES * SOLVE_NODES_X)
    return got


def lost_numbers(parsed):
    """The numbers the clue list's numbering skips (reconstruct_grid.number_gaps), [] when any number is uncertain."""
    spec = clue_spec(parsed)
    if any(n is None for n, _, _ in spec):
        return []
    return rg.number_gaps([n for n, d, _ in spec if d == "across"], [n for n, d, _ in spec if d == "down"])


def with_lights(parsed, number, directions):
    """`parsed` with a clue of no text and no count added for `number` in each of `directions`, at its place in the direction's
    numbering: the light a lost clue leaves, of a length the search finds."""
    out = {d: list(parsed[d]) for d in ("across", "down")}
    for direction in directions:
        clues = out[direction]
        at = next((i for i, c in enumerate(clues) if len(c["tokens"]) == 1 and len(c["tokens"][0]) == 1
                   and next(iter(c["tokens"][0])) > number), len(clues))
        clues.insert(at, {"tokens": [{number}], "text": "", "enums": set(), "see": None})
    return out


LOST_WAYS = (("across",), ("down",), ("across", "down"))


def lost_lights(parsed, sides):
    """The one grid on `sides` that a clue list which lost up to MOST_LOST numbers can be, else None. A lost number is a
    light starting across, down or both, of a length unknown: every way of placing the lost numbers is searched on each side,
    and the grid stands only when every search finished and all of them together found exactly one grid (the count of lights the
    clue list has, and the counts of those it kept, pin it). A search that ran out of budget or found several ends it."""
    gone = lost_numbers(parsed)
    if not gone or len(gone) > MOST_LOST:
        return None
    ways = [()]
    for number in gone:
        ways = [w + ((number, way),) for w in ways for way in LOST_WAYS]
    found = set()
    for side in sides:
        for way in ways:
            guess = parsed
            for number, directions in way:
                guess = with_lights(guess, number, directions)
            grid, why = rebuild(guess, None, side=side)
            if grid is not None:
                found.add(tuple(grid))
            elif _cause(why) not in ("none-fit", "unusable-list"):
                return None
        if found:
            break
    return list(found.pop()) if len(found) == 1 else None


def rebuild_sides(parsed, image=None):
    """rebuild(parsed, image), and where the picture is unread and the SIDE search finished empty, the grid of the first side of
    ladder_sides(parsed) whose search finds exactly one (the search's own refusal, "the search found no grid", of the first
    side otherwise): a search that found several grids is not an empty side and ends the ladder. A search that ran out of budget
    is run again with more (rebuild_big) and a list that lost up to MOST_LOST numbers has them placed (lost_lights); a unique
    grid of a finished search stands whatever route found it, the clue list's numbers and counts all fitting."""
    got = rebuild(parsed, image)
    if got[0] is not None or image:
        return got
    sides = [SIDE, *ladder_sides(parsed)]
    if _cause(got[1]) == "lost-numbers":
        grid = lost_lights(parsed, list(dict.fromkeys(sides)))
        return (grid, None) if grid is not None else got
    if _cause(got[1]) == "budget":
        got = rebuild_big(parsed, image)
        if got[0] is not None:
            return got
    if got[1] != "the search found no grid":
        return got
    for side in ladder_sides(parsed):
        grid, why = rebuild_big(parsed, None, side=side)
        if grid is not None:
            return grid, None
        if why != "the search found no grid":
            return got
    return rebuild_unsure(parsed, got)


#: UNSURE_STAGES: the lengths a last search leaves unknown when every side's search over the printed counts finished empty. A
#: finished-empty search proves the numbers and counts together fit no grid, so one of them is misread; the counts are the
#: digits OCR slips on (DIGIT_SLIPS) and a number's neighbours pin the numbering, so the counts of one direction, then of both,
#: are left to the search, which finds the lengths the numbering allows.
UNSURE_STAGES = (("down",), ("across",), ("across", "down"))


def rebuild_unsure(parsed, got):
    """`got` (rebuild_sides' empty answer) or, when a search with one direction's counts unknown (UNSURE_STAGES) finds exactly
    one grid on a side of ladder_sides plus SIDE, and match() lays the clues on it (counts agreeing but for the digit slips it
    allows), that grid. Tried only after the printed counts' search found nothing; a search that ran out of budget or found
    several grids ends its stage, and a grid the clues do not lie on is not kept."""
    for blank in UNSURE_STAGES:
        for side in dict.fromkeys((SIDE, *ladder_sides(parsed))):
            grid, why = rebuild(parsed, None, side=side, blank=blank)
            if grid is not None:
                if match(parsed, grid)[0] is not None:
                    return grid, None
                continue
            if why != "the search found no grid":
                break
    return got


#: NEAR_UNIT: what one cell of a picture disagreeing with a grid costs rebuild_near (a cell's cost is this times the share of the
#: picture's readings that disagree). NEAR_MARGIN: how many such cells the best grid must beat every other grid by. NEAR_CAPS: the
#: shares of a side's cells the picture may disagree on, tried smallest first: past the last the picture says nothing.
NEAR_UNIT = 60
NEAR_MARGIN = 4
NEAR_CAPS = (32, 16, 8, 4)
#: NEAR_NODES: what all of one page's searches may use together (12-04: a list with three clues lost ran 437 s without it).
NEAR_NODES = REBUILD_NODES // 4


def near_cost(patterns):
    """reconstruct_near's cost list for the block patterns (equal rows of "#" and ".") one picture reads on a side: a cell costs
    NEAR_UNIT times the share of the patterns that give it the other value."""
    k = len(patterns)
    return [(NEAR_UNIT * sum(p[y][x] == "." for p in patterns) // k, NEAR_UNIT * sum(p[y][x] == "#" for p in patterns) // k)
            for y in range(len(patterns[0])) for x in range(len(patterns[0][0]))]


def near_guesses(parsed):
    """The clue lists a backsolve of `parsed` searches: itself, or with each way of placing its lost numbers (lost_lights)."""
    gone = lost_numbers(parsed)
    if not gone:
        return [parsed]
    if len(gone) > MOST_LOST:
        return []
    ways = [()]
    for number in gone:
        ways = [w + ((number, way),) for w in ways for way in LOST_WAYS]
    out = []
    for way in ways:
        guess = parsed
        for number, directions in way:
            guess = with_lights(guess, number, directions)
        out.append(guess)
    return out


def rebuild_near(parsed, evidence, nodes=NEAR_NODES, blank=()):
    """(grid, None) when, over the sides of `evidence` ({side: near_cost list}), exactly one grid that the clue list's numbers and
    counts allow disagrees least with the picture's cells and every other grid disagrees by NEAR_MARGIN cells more, else (None,
    why). The search (rg.reconstruct_near) is bounded by a cap on the disagreement, raised through NEAR_CAPS until a grid fits and
    then to the best's cost plus the margin, so every grid that could stand beside it is found; a search that ran out of budget
    below that cap, or a clue list that lost more than MOST_LOST numbers, gives none. The lengths of the directions in `blank` are
    left to the search, as rebuild's are."""
    guesses = near_guesses(parsed)
    if not guesses:
        return None, "numbers lost from the clue list"
    ran = {}   # (side, guess index) -> (cap run, {grid: cost}, truncated)
    left = nodes

    def run(side, i, cap):
        nonlocal left
        if left <= 0 or ((side, i) in ran and ran[side, i][0] >= cap):
            return
        spec = [(n, d, None if d in blank else length) for n, d, length in clue_spec(guesses[i])]
        try:
            found, info = rg.reconstruct_near(spec, evidence[side], cap, cols=side, rows=side, limit=40, max_nodes=left)
        except ValueError:
            found, info = [], {"nodes": 0, "truncated": False}
        left -= info["nodes"]
        ran[side, i] = (cap, {tuple(g): rg.grid_cost(g, evidence[side]) for g in found}, info["truncated"])

    def found():
        out = {}
        for _, grids, _ in ran.values():
            for g, c in grids.items():
                out[g] = min(c, out.get(g, c))
        return out
    for share in NEAR_CAPS:
        for side in evidence:
            for i in range(len(guesses)):
                run(side, i, NEAR_UNIT * (side * side // share))
        if left <= 0:
            return None, "the search ran out of budget"
        if found():
            break
    else:
        return None, "no grid the clue list allows lies near the picture"
    best = min(found().values())
    for side in evidence:
        for i in range(len(guesses)):
            run(side, i, best + NEAR_UNIT * NEAR_MARGIN)
    if left <= 0 or any(trunc for _, _, trunc in ran.values()):
        return None, "the search ran out of budget"
    ranked = sorted(found().items(), key=lambda kv: kv[1])
    if len(ranked) > 1 and ranked[1][1] < ranked[0][1] + NEAR_UNIT * NEAR_MARGIN:
        return None, "several grids fit about equally near the picture"
    return list(ranked[0][0]), None


def refused_picture(unread):
    """Whether a grid picture's `unread` reason (trove_grid.read_grid's) names measured cells that are no crossword's."""
    return str(unread or "").startswith(("the lights are not one connected patch", "the light at "))


#: The one convention a detached picture may break (reconstruct_grid.conventions_broken's words).
DETACHED = ["white cells cut off from the rest of the grid"]


def detached_picture(parsed, picture):
    """`picture` (rows of "#" and ".") when it is the grid itself though its lights fall in more than one patch, else None.
    Early printed grids (the Times of the 1940s-50s) have blocks that wall off part of the lights, and the lattice read them
    right: the pattern is half-turn symmetric, breaks no other convention (a lone light or an all-block line would be a
    misread), and match() lays every clue the page kept on a light of its number, direction and count, with every light
    clued and at most MOST_LOST of them counted by no clue. A misread cell changes four lights' numbers, so that agreement is
    the picture's proof, not the search's."""
    if rg.conventions_broken(picture) != DETACHED:
        return None
    laid, _ = match(parsed, picture)
    lights = rg.light_cells(picture)
    inside = {cell for cells in lights.values() for cell in cells}
    if laid is None or len(laid) != len(lights) \
            or any(ch == "." and (y, x) not in inside for y, row in enumerate(picture) for x, ch in enumerate(row)) \
            or sum(1 for text, enum, group in laid.values() if enum is None and not group) > MOST_LOST:
        return None
    return picture


def rebuild_picture(parsed, patterns):
    """(grid, None) or (None, why): the grid of rebuild_near over the picture `patterns` (equal square block patterns, rows of "#"
    and ".") the page's own lattice measured, the one the clue list's numbers and counts allow that the picture disagrees with
    least. A picture refused as no crossword's ("the lights are not one connected patch") has a few cells misread, say a
    numeral's ink on a light; the clue list says which. Tried with the printed counts, and when the search over them finished
    with no grid (a count misread besides) with one direction's counts left to it (UNSURE_STAGES, as rebuild_unsure), a grid
    standing only when match() lays the page's clues on it."""
    if not patterns or len({(len(p), len(p[0])) for p in patterns}) != 1 or len(patterns[0]) != len(patterns[0][0]):
        return None, "no picture"
    side = len(patterns[0])
    evidence = {side: near_cost(patterns)}
    why = "no grid"
    for blank in ((),) + UNSURE_STAGES:
        grid, why = rebuild_near(parsed, evidence, blank=blank)
        if grid is not None:
            if match(parsed, grid)[0] is not None:
                return grid, None
            return None, "the clues do not lie on the grid nearest the picture"
        if why != "no grid the clue list allows lies near the picture":
            return None, why
    return None, why


def held_fit(parsed, grids, sigs=None):
    """The one grid of `grids` (square block patterns a paper has printed, rows of "#" and ".") the clue list lies on, else None
    (HELD_GRID). Setters reuse whole grids, so a clue list whose numbers, directions and counts lie on exactly one held grid is
    that grid's: match() lays every clue the page kept on a light of its number and count (a digit slip aside), and at most
    MOST_LOST of the grid's lights are left without a clue. A second held grid the list lies on ends it (ambiguous stays unfiled)."""
    fits = []
    # A cheap set test first (`sigs`: {grid: {(number, direction, length)}}): a grid whose lights miss more of the list's counted
    # clues than match() forgives (digit slips, lost lights) is no fit.
    asked = [(next(iter(c["tokens"][0])), d, {count(e) for e in c["enums"]}) for d in ("across", "down") for c in parsed[d]
             if c["see"] is None and len(c["tokens"]) == 1 and len(c["tokens"][0]) == 1 and c["enums"]]
    for grid in dict.fromkeys(tuple(g) for g in grids):
        sig = sigs.get(grid) if sigs else None
        if sig is not None and sum(1 for n, d, ks in asked if not any((n, d, k) in sig for k in ks)) > MOST_DIGIT_SLIPS + MOST_LOST:
            continue
        laid, _ = match(parsed, grid)
        # Numbers alone fit another grid by chance: every light but MOST_LOST must be laid by a clue whose count agrees.
        if laid is not None and len(rg.light_cells(grid)) - sum(1 for _, enum, group in laid.values() if enum is not None or group) <= MOST_LOST:
            fits.append(grid)
            if len(fits) > 1:
                return None
    return list(fits[0]) if fits else None


def held_best(parsed, grids, sigs, near=None):
    """(grid, `parsed` without the clues the grid takes no light for, {"misses": the grid's, "next": the runner-up's}) or None: the
    held grid (HELD_GRID) a clue list lies on all but a few clues of, when held_fit's exact fit failed (a number or count misread,
    or several grids fitting). A clue (number, direction, a count it can be read as) is a miss on a grid with no such light. The
    grid with fewest misses stands when it misses at most MOST_DIGIT_SLIPS + MOST_LOST clues and every other grid misses more
    than twice as many (the evidence's own margin: the clues that miss the best are no more than the gap that parts it from the
    next); with several grids tied, `near` ({grid: how many cells the page's own picture disagrees on}) names the one nearest by
    NEAR_MARGIN. Its missing clues are dropped, never forced onto a light; the rest must lie on it (match) with at most
    MOST_LOST + misses lights clueless."""
    asked = [(next(iter(c["tokens"][0])), d, {count(x) for e in c["enums"] for x in (e, *digit_slips(e))}, c)
             for d in ("across", "down") for c in parsed[d]
             if c["see"] is None and len(c["tokens"]) == 1 and len(c["tokens"][0]) == 1 and c["enums"]]
    if not asked or not sigs:
        return None
    miss = {}
    for grid in dict.fromkeys(tuple(g) for g in grids):
        sig = sigs.get(grid)
        if sig is not None:
            miss[grid] = [c for n, d, ks, c in asked if not any((n, d, k) in sig for k in ks)]
    ranked = sorted(miss, key=lambda g: len(miss[g]))
    if not ranked:
        return None
    best = [g for g in ranked if len(miss[g]) == len(miss[ranked[0]])]
    m1 = len(miss[ranked[0]])
    rest = [len(miss[g]) for g in ranked[len(best):]]
    if len(best) > 1:
        # Several grids lie on the list alike: only the page's own picture (the printed solution's pattern) parts them.
        cost = sorted((near.get(g, len(g) * len(g[0])), g) for g in best) if near else []
        if len(cost) < 2 or cost[1][0] - cost[0][0] < NEAR_MARGIN:
            return None
        best, m2 = [cost[0][1]], rest[0] if rest else None
    else:
        m2 = rest[0] if rest else None
    if m1 > MOST_DIGIT_SLIPS + MOST_LOST or (m2 is None and m1) or (m2 is not None and m2 - m1 <= m1):
        return None
    grid = best[0]
    gone = {id(c) for c in miss[grid]}
    pruned = {d: [c for c in parsed[d] if id(c) not in gone] for d in ("across", "down")}
    laid, _ = match(pruned, grid)
    if laid is None or len(rg.light_cells(grid)) - len(laid) > MOST_LOST + m1:
        return None
    return list(grid), pruned, {"misses": m1, "next": m2}


def counts_off(parsed, image):
    """(`parsed` with the counts the scan's grid refuses dropped, those
    lights) when the scan reads as a symmetric grid and at most
    MOST_DIGIT_SLIPS clue counts disagree with the light their number names
    there ("(2)" over a six), else (parsed, []): a count misread past
    DIGIT_SLIPS. The rebuild then takes those lights' lengths from the
    others, and only a unique grid stands."""
    if not image or any(image[r][c] != image[-1 - r][-1 - c]
                        for r in range(len(image)) for c in range(len(image[r]))):
        return parsed, []
    lights = rg.light_cells(image)
    out, off = {}, []
    for direction in ("across", "down"):
        length = {n: len(c) for (n, d), c in lights.items() if d == direction}
        out[direction] = []
        for clue in parsed[direction]:
            named = [n for n in clue["tokens"][0] if n in length] if len(clue["tokens"]) == 1 else []
            if clue["see"] is None and len(named) == 1 and clue["enums"] \
                    and not any(count(e) == length[named[0]] for e in clue["enums"]):
                off.append(f"{named[0]}-{direction}")
                clue = {**clue, "enums": set()}
            out[direction].append(clue)
    return (out, off) if len(off) <= MOST_DIGIT_SLIPS else (parsed, [])


# ------------------------------------------------------------ the vote

def page_readings(d, zones=None):
    """{reader: its text of the article's clue zones} for every
    ocr_clues.READERS reader, each cached beside the zones as
    read.<reader>.txt (the cache alone serves, without the zones); {} when
    neither is there."""
    if not has_readings(d.name, zones or clue_zones(d)):
        return {}
    cached = readings_cached(d.name, zones or clue_zones(d))
    images = zone_images(d.name, zones or clue_zones(d))
    from PIL import Image
    out = {}
    for which, cache in cached.items():
        if not cache.exists():
            text = "\n".join(ocr_clues.lines_of(ocr_clues.read_words(Image.open(p), which))
                             for p in images)
            cache.write_text(text, encoding="utf-8")
        out[which] = cache.read_text(encoding="utf-8")
    return out


def vlm_reading(d, zones=None):
    """{"vlm": the desktop VLM's text of the article's clue zones} when it
    answers (its replies cached by tools/vlm_reader.py), else {}."""
    from PIL import Image
    images = zone_images(d.name, zones or clue_zones(d))
    if not images or not vlm.wanted():
        return {}
    try:
        # vlm.read_all, not a read per zone: one ask per start ended the read deferred at the first zone not cached and
        # the queue started it again for the next (12-11: 27,002 deferred Trove starts in a day over 809 articles, one
        # 182 times); read_all spools every zone's ask in this pass and waits once for the lot.
        return {"vlm": "\n".join(vlm.read_all([vlm.crop(im, (0, 0, im.width, im.height)) for im in map(Image.open, images)]))}
    except RuntimeError:
        return {}  # gone mid-run: read as without it


def zone_images(aid, zones):
    """Article `aid`'s clue zone images (fetch_trove.py zones), in print order."""
    return sorted((p for p in (zones / str(aid)).glob("zone*.png") if media_manifest.zone_number(p.name) is not None),
                  key=lambda p: media_manifest.zone_number(p.name))


def readings_cached(aid, zones):
    """{reader: where page_readings caches its text of article `aid`'s zones}."""
    return {which: zones / str(aid) / f"read.{ocr_clues.reader_key(which)}.txt" for which in ocr_clues.READERS}


def has_readings(aid, zones):
    """Whether page_readings has anything to read for article `aid`: its zone
    images, or every reader's cached text of them."""
    return bool(zone_images(aid, zones)) or all(
        p.exists() for p in readings_cached(aid, zones).values())


#: {article id: has_readings} off the trove-zones manifest, loaded once a process.
_ZONES = {}


def zones_held(aid, zones):
    """has_readings(aid, zones), off the trove-zones manifest once `build
    trove-zones` has completed it (fetch_trove.fetch_zones appends to it):
    stamp_cause asks it of every old ledger row, so it lists no zone dir."""
    if media_manifest.on_media(zones) and media_manifest.complete(media_manifest.TROVE_ZONES):
        if not _ZONES:
            _ZONES.update(media_manifest.memo(media_manifest.TROVE_ZONES, "article", "readings"))
            _ZONES.setdefault("", False)  # loaded, even when empty
        return bool(_ZONES.get(str(aid)))
    return has_readings(aid, zones)


def zones_complete(aid, zones, cache):
    """Whether article `aid` holds every clue zone its meta.json (in `cache`,
    zones_of(cache) being `zones`) lists, off the trove-zones manifest once
    `build trove-zones` has completed it; a partial set is held (zones_held)
    but not complete: the fetcher still owes the rest."""
    if media_manifest.on_media(zones) and media_manifest.complete(media_manifest.TROVE_ZONES):
        if not _COMPLETE:
            _COMPLETE.update(media_manifest.trove_zones_complete())
            _COMPLETE.setdefault("", False)
        return _COMPLETE.get(str(aid), False)
    return has_readings(aid, zones) and not media_manifest.trove_zones_missing(
        Path(cache) / str(aid), Path(zones) / str(aid))


#: {article id: zones_complete} off the trove-zones manifest, loaded once a process.
_COMPLETE = {}


def stacked(images):
    """The zone images one under another, as the article prints them."""
    from PIL import Image
    out = Image.new("RGB", (max(im.width for im in images), sum(im.height for im in images)), "white")
    y = 0
    for im in images:
        out.paste(im.convert("RGB"), (0, y))
        y += im.height
    return out


def parse_reading(text):
    """({"across": clues, "down": clues}, None) for one reading of the
    zones, or (None, why)."""
    secs = sections(chosen(text) if len(puzzles(text)) > 1 else text)
    if secs is None:
        return None, "no ACROSS and DOWN lists"
    parsed = {}
    for direction, t in secs.items():
        parsed[direction], why = clues(t)
        if why:
            return None, why
    return parsed, None


def reconcile_texts(laid, texts, lengths):
    """(laid, blank) of ocr_clues.reconcile with every reading's text put to
    each clue: the vote's first half, a pure function of its arguments."""
    return ocr_clues.reconcile(laid, texts, lengths, keep_known=True)


def finish_vote(laid, blank, before, texts, ocr, lengths):
    """(laid, blank, bad) once the readings are reconciled (and the VLM has
    picked among the blanks): each clue as the readings print it, the
    suspect words, a pure function of its arguments. `before` is the clues
    as Trove's text laid them, `texts` {reader: text}, `ocr` Trove's own."""
    # The vote settles words only: a count reconcile() took from the light
    # stands in for one Trove read in parts it could not print ("(6,4)").
    laid = {k: (t, before[k][1] if k in before else e, g) for k, (t, e, g) in laid.items()}
    # Each filed clue as the readings print it, Trove's text among them: its
    # count's shape, each word's capital, hyphen and spelling.
    laid, blank = ocr_clues.as_printed({**texts, "trove": ocr}, laid, blank, parse_reading, lengths)
    laid, blank = ocr_clues.one_light_each(laid, blank, {
        lid for lid, (_, enum, group) in before.items() if enum and not group and count(enum) == lengths.get(lid)})
    shared = None
    for t in texts.values():
        got = {w.lower() for w in ocr_clues.marked(ocr_clues.clean(t))}
        shared = got if shared is None else shared & got
    bad = {k: ocr_clues.suspect(t, shared) + [
        d for d in ocr_clues.doubled(t) if d not in ocr_clues.doubled(before[k][0])]
        for k, (t, _, _) in laid.items() if k not in blank}
    bad = {k: v for k, v in bad.items() if v}
    laid = {k: ("", e, g) if k in blank or k in bad else (t, e, g) for k, (t, e, g) in laid.items()}
    return laid, blank, bad


#: The vote's two pure halves by the name vote_anywhere is given.
VOTE_STAGES = {"reconcile": reconcile_texts, "finish": finish_vote}


def vote_anywhere(stage, *args):
    """VOTE_STAGES[stage](*args) run on the desktop when tools/ocr_remote.py
    can (the clue language model, alignment and spelling checks are ~8 s of
    pure Python a clue page, a function of the readings alone), else here in
    a local_slot(). The arguments and the result travel pickled, so the
    values come back as the same types."""
    import ocr_remote
    import pickle
    got = ocr_remote.call("clue_vote", stage, data=pickle.dumps(args, protocol=4))
    if got is None or not got[1]:
        with ocr_remote.local_slot():
            return VOTE_STAGES[stage](*args)
    return pickle.loads(got[1])


def vote_there(data, stage):
    """({}, the pickled VOTE_STAGES[stage](*the pickled arguments in `data`))
    run on the desktop (CALLS)."""
    import pickle
    return {}, pickle.dumps(VOTE_STAGES[stage](*pickle.loads(data)), protocol=4)


def tail_pointers(laid):
    """{light id: ("See N", None, None)} for each further light of a linked answer that the print gives no line of
    its own."""
    pointers = {}
    # A light that ends two such answers and has no line of its own names both heads ("See 19 and 22").
    heads = {}
    for head, (_, enum, group) in laid.items():
        number, way = head.split("-")
        for tail in (group or [])[1:] if enum else []:
            if tail not in laid:
                heads.setdefault(tail, []).append(f"{number}" + ("" if tail.endswith(way) else f" {way}"))
    for tail, named in heads.items():
        named = list(dict.fromkeys(named))  # one answer may run through a light twice
        pointers[tail] = (f"See {', '.join(named[:-1])} and {named[-1]}" if named[1:] else f"See {named[0]}", None, None)
    return pointers


def vote(d, laid, grid, zones=None):
    """(laid, why) with every clue's words put to our own readings of the
    page (ocr_clues.reconcile, Trove's text one voter among them). `why` is
    None, or (its CAUSES cause, the detail): no reading to vote with, or
    the detail names each light with no clue, a clue no spelling wins, or a
    word ocr_clues.suspect() refuses: only a puzzle whose every clue reads
    true is filed. Those lights are blank in `laid` (None when no reading
    or a lost light leaves nothing voted), which mends a held file's clue
    (_run) even while the puzzle waits."""
    from PIL import Image
    texts = page_readings(d, zones)
    if not texts:
        return None, ("zones-not-fetched", "no reading of the page's clues to vote with (fetch_trove.py zones)")
    lengths = {f"{n}-{dr}": len(c) for (n, dr), c in rg.light_cells(grid).items()}
    tails = tail_pointers(laid)
    lost = sorted(set(lengths) - set(laid) - set(tails), key=lambda k: (k.split("-")[1], int(k.split("-")[0])))
    if lost:
        return None, ("lights-without-clue", f"no clue for {', '.join(lost)}")
    images = [Image.open(p) for p in zone_images(d.name, zones or clue_zones(d))]
    # The desktop's VLM, when it answers, is one more reading, and reads
    # each clue the vote leaves blank shown every reading's text for it.
    texts.update(vlm_reading(d, zones))
    before = dict(laid)
    laid, blank = vote_anywhere("reconcile", laid, list(texts.values()), lengths)
    if blank and "vlm" in texts and vlm.wanted():
        page = stacked(images)
        try:
            laid, blank = ocr_clues.vlm_pick(
                texts, laid, blank, parse_reading,
                lambda lid, cands: vlm.pick_in(vlm.crop(page, (0, 0, page.width, page.height)), lid, cands))
        except RuntimeError:
            pass
    ocr = (d / "ocr.txt").read_text(encoding="utf-8", errors="replace") if (d / "ocr.txt").exists() else ""
    laid, blank, bad = vote_anywhere("finish", laid, blank, before, texts, chosen(ocr), lengths)
    if blank:
        return laid, ("clues-unread", "clues unread: " + "; ".join(f"{k} {v}" for k, v in sorted(blank.items())))
    if bad:
        return laid, ("suspect-words", "suspect words: " + "; ".join(
            f"{k} " + ", ".join(f"{w!r} ({why})" for w, why in v) for k, v in sorted(bad.items())))
    # Added after the vote: no reading holds a line for a pointer the print never set.
    return {**laid, **tails}, None


# ------------------------------------------------------------ the puzzle

def day_number(day, aid, taken):
    """The number article `aid` of `day` files as: the date, or the day's second (series.SECOND_OF_DAY) where `taken`
    ({puzzle id: article}) gives the article that id."""
    number = int(day.strftime("%y%m%d"))
    second = number + series_meta.SECOND_OF_DAY
    return second if taken.get(series_meta.puzzle_id(SERIES, second)) == aid else number


def build(aid, meta, ocr, grid, how, laid, day, typed=False, number=None):
    """The puzzle dict for a grid and the clues laid on it. `typed`: readers typed the words off the print, so an OCR
    tidy that would change one is not taken ("Music 5", "(about 100)")."""
    lights = rg.light_cells(grid)
    by_id = {}
    entries = []
    for (n, d), cells in lights.items():
        e = {"number": n, "direction": d, "position": {"x": cells[0][1], "y": cells[0][0]},
             "length": len(cells)}
        entries.append(e)
        by_id[entry_id(e)] = e
    number = number or int(day.strftime("%y%m%d"))
    seps, groups = {}, {}
    for lid, (text, enum, group) in list(laid.items()):
        # A ";" between counts that fill the light is a misread ",".
        enum = enumeration.comma_misread(enum, sum(by_id[i]["length"] for i in group or [lid] if i in by_id))
        laid[lid] = (text, enum, group)
        if enum:
            try:
                seps.update(separators(group or [lid], by_id, enum))
            except SystemExit:
                # A count that takes in another light's answer (match, cited_word) stays: where its word
                # breaks fall in the light the answer says, so none are set.
                cells = {i: x["length"] for i, x in by_id.items()}
                if not source_rows.cited_word(text, lid, [sum(enumeration.counts(enum))], cells):
                    laid[lid] = (text, None, None)
                    continue
            if group:
                groups[lid] = group
    numbers = {e["number"] for e in entries}
    for e in entries:
        lid = entry_id(e)
        text = source_clue(series_meta.puzzle_id(SERIES, number), lid,
                           laid.get(lid, ("", None, None))[0])
        # Its count read after its last word, the brackets lost ("looks? 5",
        # "legislation? 16.4"), goes when it fills the light (the pipeline's cells).
        tidied = clue_text.tidy_ocr_clues(text, scope="clue", cells=e["length"], lights=numbers)
        if not typed or puzzle_io.clue_words(tidied) == puzzle_io.clue_words(text):
            text = tidied
        enum = laid.get(lid, ("", None, None))[1]
        line = f"{text} ({enum})" if enum else text
        e["clue"] = enumeration.clue(line, separators=seps.get(lid),
                                     missing=not text.strip())
        if lid in groups:
            e["group"] = groups[lid]
        e["solution"] = None
    paper, setter = label(ocr)
    name = f"Canberra Times cryptic crossword, {day.strftime('%A')} {day.day} {day.strftime('%B %Y')}"
    if paper:
        name += f" ({paper})"
    return {
        "id": series_meta.puzzle_id(SERIES, number),
        "number": number,
        "series": SERIES,
        "name": name,
        "setter": setter,
        "date": day.isoformat(),
        "dimensions": {"cols": len(grid[0]), "rows": len(grid)},
        # A row of preambles.json is the printed wording read off the picture: the article's OCR of it gives way.
        **({"preamble": note} if not preamble_rows.held().get(series_meta.puzzle_id(SERIES, number), {}).get("preamble")
           and (note := head_note(ocr)[0]) else {}),
        "source": {"url": ARTICLE.format(aid),
                   "gridOrigin": "published" if how == "image" else "reconstructed",
                   **reprint_of(aid)},
        "entries": entries,
    }


#: The cache whose london_numbers.json reprint_of reads; main sets --cache.
LONDON_CACHE = CACHE
_LONDON = None


def reprint_of(aid):
    """{"reprintOf": "times-N"} when tools/canberra_london_numbers.py's map
    in LONDON_CACHE names the London puzzle article `aid` reprints, else {}."""
    global _LONDON
    if _LONDON is None:
        _LONDON = canberra_london_numbers.load(LONDON_CACHE / "london_numbers.json")
    n = (_LONDON.get(str(aid)) or {}).get("number")
    return {"reprintOf": f"times-{n}"} if n else {}


_HELD = None


def held_clues():
    """{normalised clue text: puzzle id} over the Guardian puzzles we hold
    from before 2000, the years a Trove reprint could repeat."""
    global _HELD
    if _HELD is None:
        _HELD = {}
        for path in sorted((ROOT / "puzzles" / "cryptic").glob("19*/*.json")):
            p = json.loads(path.read_text(encoding="utf-8"))
            for e in p.get("entries", ()):
                t = norm((e.get("clue") or {}).get("text", ""))
                if len(t) > 12:
                    _HELD[t] = p["id"]
    return _HELD


def norm(text):
    return re.sub(r"[^a-z]", "", text.lower())


def already_held(laid):
    """The held puzzle id at least half of these clues repeat, or None."""
    hits = {}
    texts = [norm(t) for t, _, _ in laid.values() if len(norm(t)) > 12]
    for t in texts:
        pid = held_clues().get(t)
        if pid:
            hits[pid] = hits.get(pid, 0) + 1
    best = max(hits, key=hits.get, default=None)
    return best if best and hits[best] * 2 >= len(texts) else None


# ------------------------------------------------------------ the run

def clue_zones(d):
    """Where tools/fetch_trove.py caches the clue columns of the articles
    in d's cache (zones_of)."""
    return zones_of(d.parent)


def zones_of(cache):
    """Where tools/fetch_trove.py caches the clue columns of the articles
    in `cache`: trove-clues beside trove, as downloads.TROVE_CLUES beside downloads.TROVE."""
    cache = Path(cache)
    return cache.parent / f"{cache.name}-clues"


def input_hash(d):
    """The article's files by size and whole-second modification time
    (media_manifest.trove_files) and its clue zone images by name
    (trove_zone_names): a rerun reads only the articles whose hash moved.
    Inputs only: our own readings cached beside the zones are the read's
    output. On the media disk both come from the trove-inputs manifest on
    the SSD, which tools/fetch_trove.py appends to as it writes them, so a
    rerun stats no article; one missing there is taken off the disk once
    and appended (_inputs_off_disk)."""
    held = trove_inputs().get(d.name, {}) if media_manifest.on_media(d) else {}
    if "files" not in held or "zones" not in held:
        held = _inputs_off_disk(d, held)
    h = hashlib.sha256()
    h.update(held["files"].encode())
    h.update(held["zones"].encode())
    return h.hexdigest()[:16]


def _fold_input(acc, line):
    """Fold one trove-inputs row into {article: {"files", "zones"}}, a later row's field standing."""
    try:
        row = json.loads(line)
        held = acc.setdefault(str(row["article"]), {})
    except (ValueError, KeyError, TypeError):
        return  # a torn last line
    held.update({k: row[k] for k in ("files", "zones") if k in row})


def trove_inputs():
    """{article id: {"files", "zones"}} off the trove-inputs manifest, folding
    only the rows appended since the last call."""
    return dir_cache.appended(media_manifest.path(media_manifest.TROVE_INPUTS), dict, _fold_input)


def _inputs_off_disk(d, held):
    """input_hash's inputs of article dir `d`, those `held` lacks taken off
    the disk and, when `d` is on the media disk, appended to trove-inputs."""
    new = {}
    if "files" not in held:
        new["files"] = media_manifest.trove_files(d)
    if "zones" not in held:
        new["zones"] = media_manifest.trove_zone_names(clue_zones(d) / d.name)
    if media_manifest.on_media(d):
        media_manifest.record(media_manifest.TROVE_INPUTS, d, article=d.name, **new)
    return {**held, **new}


def file_mtimes(files):
    """{name: whole-second mtime} of the files media_manifest.trove_files
    string `files` found (a "<name>:-" is absent)."""
    return {m.group(1): int(m.group(2)) for m in
            re.finditer(r"(meta\.json|ocr\.txt|grid\.jpg):(?:\d+:(\d+))", files)}


def rekey_unchanged(ledger, cache=CACHE, puzzles=None):
    """Re-key to inputs_of() the rows of `ledger` whose article's files (and
    clue zone images) are all older than its read, so are what it read (the
    files' times from the trove-inputs manifest, no article stat; the zone
    images are held by name there, so a rewrite in place is not seen): a
    copy that dropped their mtimes' nanoseconds, or a change of
    input_hash's form, is no reason to read it again. A zones-not-fetched
    row whose clue columns are cached now is left alone, so it is due
    ("inputs changed") and read with them. Unless a run holds
    the ledger; how many."""
    if not ledger.exists():
        return 0
    known = scan_queue.ledger_rows(ledger, "article")
    files = held_files(puzzles)
    new = {}
    for a, row in known.items():
        d = cache / a
        if "inputs" not in row or not row.get("readAt"):
            continue
        if row.get("cause") == "zones-not-fetched" and zones_held(a, zones_of(cache)):
            continue  # its clue columns arrived since: it is read again ("inputs changed")
        held = trove_inputs().get(a, {}) if media_manifest.on_media(d) else {}
        if "files" not in held:
            held = _inputs_off_disk(d, held)
        mtimes = file_mtimes(held["files"])
        if "meta.json" not in mtimes:
            continue
        h = inputs_of(d, files.get(a))
        if h == row["inputs"] or h.endswith("+strayed") != row["inputs"].endswith("+strayed"):
            continue
        read = scan_queue.when(row["readAt"]).timestamp()
        if all(m <= read for m in mtimes.values()):
            new[a] = h
    if not new:
        return 0
    with scan_queue.lock(ledger) as mine:
        if not mine:
            return 0
        now = scan_queue.ledger_rows(ledger, "article", original=True)
        rows = [{**now[a], "inputs": h} for a, h in sorted(new.items()) if now.get(a) == known[a]]
        scan_queue.append_locked(ledger, lambda: "".join(json.dumps(r) + "\n" for r in rows).encode())
        return len(rows)


def held_files(puzzles=None):
    """{article id: path} of each file this tool filed, by its source url:
    a ledger row whose read now waits names no puzzle."""
    paths = Path(puzzles).glob("*.json") if puzzles else puzzle_paths.puzzle_files(SERIES)
    out = {}
    for path in paths:
        by, url = dir_cache.derived(path, acquired_from)
        if by == TOOL and url:
            out[url.rsplit("/", 1)[1]] = path
    return out


def acquired_from(puzzle):
    src = puzzle.get("source") or {}
    return src.get("acquiredBy"), src.get("url")


def inputs_of(d, held=None):
    """An article's inputs: its input_hash, and whether `held`, the file it
    filed, holds a clue ocr_clues.stray flags (a doubled word, a stray
    letter), which a read mends or blanks (file_archive_org_puzzles.mend_held).
    _run keys the ledger by the inputs after its write, so an article is
    read once for it."""
    h = input_hash(d)
    if held and held.exists() and dir_cache.derived(held, edition_commit.any_strayed):
        h += "+strayed"
    return h


#: A cause a code change may have cured, and when it landed: an article
#: waiting or refused for it, last read before then, is due (due_reason),
#: so the standing full pass re-reads it and nothing else.
REREAD_CAUSES = {"clues-dont-parse": "2026-10-06T13:33:44+00:00",
                 # The clue repair reads the readers that vote (clue_repair).
                 **{cause: "2026-10-12T05:58:49+00:00"
                    for cause in ("no-grid", "rebuilt-grid-disagrees", "lights-without-clue")},
                 # The held-grid rung (held_rung) and the list's footer and inner heading (sections).
                 **{cause: "2026-12-27T12:15:00+00:00" for cause in ("no-grid", "clues-dont-parse")},
                 # A list's first 1 glued as I (list_start), a wrapped "down" above the DOWN heading (sections).
                 "clues-dont-parse": "2027-01-01T14:50:00+00:00",
                 # A solution caption set in the middle of a list (sections), and definition puzzles (kind),
                 # a linked head's lost comma (linked_commas) and its further lights at the vote.
                 **{cause: "2027-01-01T15:30:00+00:00"
                    for cause in ("no-grid", "lights-without-clue", "clues-dont-parse")}}


#: A filed puzzle still short of answers is read again for the solution the paper prints as a grid in the NEXT day's
#: crossword article ("Yesterday's solution": trove_solution_ocr.find_solution_zone), which find_solution, pairing only
#: separate Solution articles, never looked at: answers only (zone_unit), no clue vote and no VLM. A read that tried
#: it (a full read's consider, or zone_unit) leaves `zoneAt` on its ledger row, so the reason is given once, except that
#: a row read from the small zone image (`zoneFull` unset) is due again once the bigger cut (<zone>_full.png,
#: trove_solution_ocr.full_zone, kept in trove-solutions/<id> or trove-clues/<id>) exists, or its pairs.tsv row is new or
#: changed (pair_moved: the row's `zonePair` is the pair that read saw), or, with no pair, an article it looked in holds other
#: images now (hosts_moved: `zoneHosts`), or it was refused "no solution zone matches its blocks" by an older zone reader
#: (zone_reader_old: `zoneReader` under trove_solution_ocr.ZONE_READER), or a failed read's full-scale images within
#: trove_solution_ocr.WIDE_LAGS days after it are other now (wide_moved: `zoneWide`): zone_marks.
SOLUTION_ZONE_READ = "solution printed in the next crossword page's grid, read since"


def bigger_cut(host, image):
    """The full-scale cut (trove_solution_ocr.full_zone) of the zone image `image` of article `host`, or None."""
    try:
        return trove_solution_ocr.full_zone(host, trove_solution_ocr.zone_index(image), CACHE) if host else None
    except ValueError:
        return None


def zone_marks(info):
    """The ledger fields a read of the next page's solution zone leaves (answers_for's `info`): when it read, the host,
    the image and whether the bigger cut was read or stood beside it."""
    out = {"zoneAt": scan_queue.now()}
    out["zoneReader"] = trove_solution_ocr.ZONE_READER
    out[ZONE_WIDER] = True
    for k in ("zoneHost", "zoneImage", "zone", "zoneMissing", "zoneHosts", "zoneWide"):
        if info.get(k):
            out[k] = info[k]
    if "zonePair" in info:
        out["zonePair"] = info["zonePair"]  # "" when pairs.tsv had no row for the puzzle
    image = info.get("zoneImage")
    if image:
        out["zoneFull"] = Path(image).stem.endswith("_full") or bigger_cut(info.get("zoneHost"), image) is not None
    return out


def pair_moved(row):
    """Whether pairs.tsv now pairs the puzzle `row` filed with an article or a fetch of its
    images other than its last zone read saw (trove_solution_ocr.pair_seen): a new pair, a changed one, or a new crop."""
    pair = trove_solution_ocr.pair_seen(row.get("id"), CACHE)
    return bool(pair) and pair != row.get("zonePair")


def hosts_moved(row):
    """Whether a puzzle with no pairs.tsv row, whose last zone read found nothing, has other images in the articles it
    looked in now (trove_solution_ocr.hosts_moved): a crop fetched or cut after that read, which pair_moved cannot
    see (only a paired puzzle has a fetch time of its own)."""
    return bool(row.get("zoneHosts")) and trove_solution_ocr.hosts_moved(row["zoneHosts"], CACHE)


def wide_moved(row):
    """Whether a puzzle whose last zone read failed (`zone`) has other full-scale images in the next
    days' articles (trove_solution_ocr.WIDE_LAGS) now than that read saw (`zoneWide`, trove_solution_ocr.wide_seen): one fetched,
    fetched again or withdrawn since. Asks the dir listing of trove-solutions and a json for each host near the puzzle
    (kept two minutes), never a sweep of the articles near it."""
    seen = row.get("zoneWide")
    return bool(row.get("zone") and seen and row.get("article")) \
        and trove_solution_ocr.wide_moved(seen, row["article"], CACHE)


#: ZONE_WIDER: a zone read's ledger mark that it looked where pair_hosts and pair_zones look (a pair article's square zones when no
#: full-scale image is listed; the day after's articles when the pair is two or more days on): a row without it whose read failed is due
#: once where those hold images now.
ZONE_WIDER = "zoneWider"


def zone_pair_widened(row):
    """Whether the zone read of `row` failed (`zone`) before it looked at images trove_solution_ocr.pair_widened says its pair rows now
    look at (one read: `zoneWider`)."""
    return bool(row.get("zone") and row.get("article") and row.get("id") and not row.get(ZONE_WIDER)
                and trove_solution_ocr.pair_widened_row(row["id"], row["article"], CACHE))


def zone_reader_old(row):
    """Whether the row's zone read failed (`zone`: no pair, no zone, none matching its blocks) before the reader that looks
    as it does now (trove_solution_ocr.ZONE_READER; a row with no `zoneReader` was read by the first): once each."""
    return bool(row.get("zone")) and (row.get("zoneReader") or 1) < trove_solution_ocr.ZONE_READER


def bigger_zone_arrived(row):
    """Whether the zone image `row` was read from is the small cut and its bigger cut (full_zone) exists now."""
    image = row.get("zoneImage")
    return bool(image) and not row.get("zoneFull") and bigger_cut(row.get("zoneHost"), image) is not None


def answers_short(puzzle):
    """Whether a filed puzzle has an entry without its solution (a dir_cache.derived function)."""
    return any(not e.get("solution") for e in puzzle.get("entries") or ())


#: When rekey_unchanged stopped re-keying zones-not-fetched rows whose clue
#: columns had arrived: such a row read before then, its zones cached now, is
#: due (ZONES_ARRIVED), once.
ZONES_FETCHED_FIX = "2026-11-15T12:00:00+00:00"
ZONES_ARRIVED = "zones-not-fetched cured since"


#: A write refused for being a reprint (puzzle_integrity.check_reprint) before settle listed the reprint
#: pending (reprints.allow_pending) is read again once, to be filed and folded into its original.
REPRINT_REFUSED = ": REPRINT reprints "
REPRINT_LISTED = "2026-12-11T15:00:00+00:00"
REPRINT_LISTED_REASON = "reprint now listed pending, written since"


def due_reason(row, inputs, vlm_up, reread=None, zones=None, short=False):
    """Why an article's ledger `row` is read again, or None: never read, its
    `inputs` (input_hash) moved, read refused zones-not-fetched before
    ZONES_FETCHED_FIX with the clue columns (`zones`, zones_of(cache)) cached
    since, read without the VLM that now answers (unless its verdict came before the VLM, decided_before_vlm), its
    cause cured since it was read (REREAD_CAUSES), or last read before
    `reread` (a datetime: the explicit --reread), or a filed puzzle `short` of answers whose read
    never tried the next page's solution grid (SOLUTION_ZONE_READ)."""
    if not row or "inputs" not in row:
        return "never read"
    if row["inputs"] != inputs:
        return "inputs changed"
    if (zones is not None and row.get("cause") == "zones-not-fetched"
            and scan_queue.read_before(row, scan_queue.when(ZONES_FETCHED_FIX))
            and zones_held(row.get("article"), zones)):
        return ZONES_ARRIVED
    if vlm_up and not row.get("vlm") and not decided_before_vlm(row):
        return "read without the VLM"
    if row.get("cause") in REREAD_CAUSES and scan_queue.read_before(
            row, scan_queue.when(REREAD_CAUSES[row["cause"]])):
        return f"{row['cause']} cured since"
    if (REPRINT_REFUSED in (row.get("refusedWrite") or "")
            and scan_queue.read_before(row, scan_queue.when(REPRINT_LISTED))):
        return REPRINT_LISTED_REASON
    if reread and scan_queue.read_before(row, reread):
        return "--reread"
    if short and row.get("id") and ("zoneAt" not in row or bigger_zone_arrived(row) or pair_moved(row)
                                   or hosts_moved(row) or zone_reader_old(row) or wide_moved(row)
                                   or zone_pair_widened(row)):
        return SOLUTION_ZONE_READ
    return None


def held_rung(parsed):
    """(grid, the clue list to lay on it) off the grids this series' filed puzzles print, or (None, parsed): the last rung,
    for a list the search finds no one grid for (a clue or two lost or misread). file_archive_org_puzzles.held_grid owns the
    rule; the series sets from a small stock (84 patterns over 1,348 puzzles, 12-26)."""
    import file_archive_org_puzzles as archive  # late: it imports this module
    grid, kept, _ = archive.held_grid(parsed, SERIES)
    return (grid, kept) if grid is not None else (None, parsed)


def solution_rung(parsed, d, day):
    """(grid, "") off the next issues' printed solution, proved by the clue list and its letters (trove_solution_grid), or
    (None, why)."""
    import trove_solution_grid  # late: it imports this module
    got, why = trove_solution_grid.solution_grid(parsed, d, day, cache=d.parent, answers=False)
    return ([*got["grid"]], "") if got else (None, why)


#: What a page prints at a light it gives no clue of its own: a pointer to the preamble, with the words of its answer,
#: "See preamble (three words)", which is no count.
UNCLUED = re.compile(r"(?i)^see (?:the )?preamble\s*(?:\(\s*(?:one|two|three|four|five|six) words?\s*\))?\s*\.?$")


#: A whole typed clue that only points at other lights, "See 11 and 24.", with no count: clues() takes the numbers after
#: the first only where a count follows them.
SEE_OTHERS = re.compile(r"(?i)^(see \d{1,2}(?:\s*(?:across|down|ac|dn)\b)?)"
                        r"(?:\s*(?:,|;|&|\band\b|\bor\b)\s*\d{1,2}(?:\s*(?:across|down|ac|dn)\b)?)+\s*\.?$")

#: A whole typed clue that points at another and trails off into the next, "See 19 . . ." (canberra-900119): clues() takes the
#: dots for words.
SEE_TRAILS = re.compile(r"(?i)^(see \d{1,2}(?:\s*(?:across|down|ac|dn)\b)?)\s*(?:\u2026|(?:\.\s*){3})$")

#: A typed clue that opens on a pointer's words and goes on as a clue of its own, "See 21. So here's a division (4)":
#: clues() ends the clue at the pointer.
SEE_OPENS = re.compile(r"(?i)^see \d{1,2}(?:\s*(?:across|down)\b)?\. +(?=[a-z])")


def typed_lists(typed):
    """(parsed, None) of the clues readers typed off the article's pictures ({light id: (text, count or None)}), each put
    through clues() as a list of its own, else (None, why)."""
    parsed = {"across": [], "down": []}
    last = {}  # {direction: (number, whether it is under the one before it)} of the line each list ends on
    for lid in typed:
        number, direction = lid.split("-")
        last[direction] = lid, int(number) < last.get(direction, (None, False, 0))[-1], int(number)
    for lid, (text, enum) in sorted(typed.items(), key=lambda kv: int(kv[0].split("-")[0])):
        number, direction = lid.split("-")
        count_ = f" ({enum})" if enum else ""

        def one(got, why):
            return not why and len(got) == 1 and got[0]["tokens"] and int(number) in got[0]["tokens"][0]
        got, why = clues(f"{number} {text}{count_}")
        if UNCLUED.match(text):  # parsed round a stand-in, its words the light's own as printed
            got, why = clues(f"{number} Unclued{count_}")
            if one(got, why):
                got[0]["text"] = text
        if not count_ and (see := SEE_OTHERS.match(text) or SEE_TRAILS.match(text)):  # parsed as its first pointer, its words as printed
            got, why = clues(f"{number} {see.group(1)}.")
            if one(got, why):
                got[0]["text"] = text
        if not one(got, why) and count_ and SEE_OPENS.match(text):  # parsed without those words, which stay its own
            got, why = clues(f"{number} {SEE_OPENS.sub('', text)}{count_}")
            if one(got, why):
                got[0]["text"] = text
        if not one(got, why):  # a bracket the setter prints inside the clue ("Union basher (18) ...") is not its count
            again, error = clues(f"{number} {enumeration.hide_brackets(text)}{count_}")
            if one(again, error):
                got, why = again, error
                got[0]["text"] = enumeration.show_brackets(got[0]["text"])
        elif got[0]["text"] != text and enumeration.hide_brackets(text) != text:
            # A mark after a bracket the setter prints ("(first one) \u2014 lovely") is tidied off as an OCR speck: the
            # reading with the brackets hidden stands where it keeps the words as typed.
            again, error = clues(f"{number} {enumeration.hide_brackets(text)}{count_}")
            if one(again, error) and enumeration.show_brackets(again[0]["text"]) == text:
                got, why = again, error
                got[0]["text"] = text
        if not one(got, why):
            return None, f"{lid} does not parse as one clue: {why or text!r}"
        if last[direction][:2] == (lid, True):
            got[0]["printedLast"] = True
        parsed[direction] += got
    if not all(parsed.values()):
        return None, "no ACROSS or no DOWN clue typed"
    return parsed, None


def typed_printed(text):
    """The tokens of a clue two readers typed alike that stand as printed, its asPrinted: what suspect() would call a
    misread, and each token holding a number that reads as another clue's opening ("Pays attention to 51 British
    guns", "Point to 58. It's a trick!")."""
    lone = ocr_clues.lone_printed(text)
    odd = [raw for raw, why in ocr_clues.suspect(text) if why != "a stray letter" or raw in lone]
    opens = {re.match(r"\s*(\d+)", m.group()).group(1) for m in ocr_clues.NUMBERED_IN.finditer(text)}
    numbers = [t for t in text.split() if t.strip(ocr_clues.EDGE) in opens or t in opens]
    return list(dict.fromkeys(odd + numbers))


def refers(text, enum, cells, lid, numbers):
    """Whether `text` ends in a bracketed number naming another clue of the grid, beside a count that fills `cells`."""
    last = re.search(r"\((\d{1,2})\)[.?!]*$", text)  # "... in 17 22 (19)?" (4)
    return bool(last and enum and sum(enumeration.counts(enum)) == cells != int(last[1])
                and int(last[1]) in numbers - {int(lid.split("-")[0])})


#: A count whose "(" the print set as the figure that shares its key: "the singer breaks 96)" counts (6). Only at the
#: end of a clue typed with no count of its own, its ")" answering no "(".
UNSHIFTED_COUNT = re.compile(r"(?<=\S)\s+9([1-9]\d?(?:\s*[,\-]\s*[1-9]\d?)*)\)\.?$")


#: A count with a "?" the page sets among its figures, "(6, 2, 4,? 4, 4, 2, 4?)": the marks are no part of it.
QUERIED_COUNT = re.compile(r"(?<=\S)\s*\((\d{1,2}\??(?:\s*[,\-]\??\s*\d{1,2}\??)+)\)\.?$")


def typed_pointers(typed):
    """{light id: (text, count)} of `typed` with a pointer the print set oddly read as one: "See (15)", where 15 heads
    another clue, is "See 15" and no count; a stray bracket after "See 16 down" is no part of it. A count printed
    UNSHIFTED_COUNT or QUERIED_COUNT is the clue's count."""
    numbers = {lid.split("-")[0] for lid in typed}
    out = {}
    for lid, (text, enum) in typed.items():
        lost = not enum and UNSHIFTED_COUNT.search(text)
        if lost and text[:lost.start()].count("(") == text[:lost.start()].count(")"):
            text, enum = text[:lost.start()], lost[1]
        queried = not enum and QUERIED_COUNT.search(text)
        if queried and "?" in queried[1]:
            text, enum = text[:queried.start()], re.sub(r"[?\s]", "", queried[1])
        if text.strip().lower() == "see" and enum in numbers - {lid.split("-")[0]}:
            text, enum = f"See {enum}", ""
        else:
            text = re.sub(r"^([Ss]ee \d{1,2}(?: (?:across|down))?)\)\.?$", r"\1", text)
        out[lid] = (text, enum)
    return out


def typed_vote(laid, grid, alike, unprinted=()):
    """vote()'s (laid, why) for typed clues, which are not voted again: every light has a clue, and each passes what a
    voted one must (ocr_clues.fault, ocr_clues.suspect). `alike` ({light id}): the clues two readings spell alike, whose
    words stand though the lexicon lacks them, and whose oddities are the print's (typed_printed)."""
    lengths = {f"{n}-{dr}": len(c) for (n, dr), c in rg.light_cells(grid).items()}
    # A linked clue's further light the print gives no line of its own ("2, 3 Be ...") is filed pointing at its head.
    # The list parser leaves a count with an apostrophe, "(1'2,3)", on the words.
    for lid, (text, enum, group) in list(laid.items()):
        cut, found = enumeration.split(text) if not enum and "'" in text else (None, None)
        if cut and found and "'" in found:
            laid[lid] = (cut, found, group)
        # A count whose ")" the print lost, "(6-4", where it fills the light.
        if not enum and (shut := enumeration.unclosed_count(text)) \
                and sum(enumeration.counts(shut[1])) == sum(lengths.get(i, 0) for i in group or [lid]):
            laid[lid] = (*shut, group)
    laid.update(tail_pointers(laid))
    blank = {k for k in unprinted if k in lengths and k not in laid}
    lost = sorted(set(lengths) - set(laid) - blank, key=lambda k: (k.split("-")[1], int(k.split("-")[0])))
    if lost:
        return None, ("lights-without-clue", f"no clue for {', '.join(lost)}")
    bad = {}
    for lid, (text, enum, group) in laid.items():
        if lid in unprinted and not text.strip():
            continue  # the list prints its number and count alone: it files with the count and no words
        vouched = {w.strip(ocr_clues.EDGE).lower() for w in text.split()} if lid in alike else ()
        printed = typed_printed(text) if lid in alike else ()
        cells = sum(lengths[i] for i in group or [lid])
        why = ocr_clues.fault(text, enum, cells, printed)
        # "... one's bed" (15) over (7,2,4): a bracket naming another clue beside a count that fills (pairedCount)
        if why and lid in alike and refers(text, enum, cells, lid, {n for n, _ in rg.light_cells(grid)}):
            why = None
        if why:
            bad[lid] = why
        elif odd := ocr_clues.suspect(text, vouched, printed):
            bad[lid] = ", ".join(f"{w!r} ({said})" for w, said in odd)
    if bad:
        return laid, ("suspect-words", "suspect words: " + "; ".join(f"{k} {v}" for k, v in sorted(bad.items())))
    laid.update({k: ("", None, None) for k in blank})  # build() marks a light with no words missing
    return laid, None


def as_printed_counts(puzzle, printed):
    """`puzzle` with each light of `printed` ({light: count}) counted as the page prints it; its separators follow the
    row's count (source_rows.mend_printed_counts)."""
    for e in puzzle["entries"]:
        if n := printed.get(f"{e['number']}-{e['direction']}"):
            e["clue"]["enumeration"] = n
    return puzzle


def pointer_counts(puzzle, typed):
    """`puzzle` with each linked light's own count taken: a "See 8 Across (6)" the page counts for its own squares, which
    the list parser passes over (`typed`, {light: (text, count or None)})."""
    for e in puzzle["entries"]:
        lid = f"{e['number']}-{e['direction']}"
        text, said = typed.get(lid) or ("", None)
        if said and not e["clue"].get("enumeration") and re.match(r"\s*see\s+\d", text, re.IGNORECASE) \
                and sum(enumeration.counts(said)) == e["length"]:
            e["clue"] = enumeration.clue(f"{e['clue']['text']} ({said})",
                                         separators=separators([lid], {lid: e}, said).get(lid))
    return puzzle


def counts_changed(puzzle, typed):
    """What `puzzle` counts otherwise than the readers typed off the page (`typed`, {light: (text, count or None)}),
    else None. Two readers' count is no OCR slip: the light never rewrites it."""
    off = []
    for e in puzzle["entries"]:
        lid = f"{e['number']}-{e['direction']}"
        said = (typed.get(lid) or (None, None))[1]
        filed = e["clue"].get("enumeration")
        if said and re.findall(r"\d+", said) != re.findall(r"\d+", filed or ""):
            off.append(f"{lid}: the page prints ({said}), {filed and f'({filed})' or 'no count'} would file "
                       f"on {e['length']} squares")
    return "; ".join(off) or None


def altered_counts(pid, ocr, typed, grid):
    """{light: its squares on `grid`} of each light of `typed` ({light: (text, count or None)}) whose printed count is off
    them as the page's own preamble says it is (source_rows.counts_altered: a row whose words the preamble prints). None
    of them where any counted light differs another way, or the grid lacks it: the grid or a count is then misread."""
    note = preamble_rows.held().get(pid, {}).get("preamble") or head_note(ocr)[0]
    row = source_rows.counts_altered(pid, note)
    if not row:
        return {}
    cells = {f"{n}-{way}": len(c) for (n, way), c in rg.light_cells(grid).items()}
    said = {lid: (enumeration.counts(enum), cells.get(lid)) for lid, (_, enum) in typed.items() if enum}
    if any(held is None for _, held in said.values()) or source_rows.misaltered(row, said):
        return {}
    return {lid: held for lid, (counts, held) in said.items() if sum(counts) != held}


def consider(d, taken, typed=None, drawn=None, unprinted=(), told_day=None):
    """(verdict, puzzle or None, voted or None) for one article directory:
    the puzzle when it files, and the puzzle as voted, every light the vote
    left unread blank, which mends this article's held file (_run).

    `taken` ({puzzle id: article}) naming this article as its day's second puzzle (series.SECOND_OF_DAY) numbers it so.

    `typed` (the clues, the lights typed alike) reads the clues readers typed
    off the pictures in place of the OCR's lists and the vote
    (tools/file_typed_pages.py); `drawn` is a grid they typed off the diagram,
    tried where the picture's own reading does not fit. `unprinted`: typed lights the page prints no clue for.

    `told_day` (typed only) is the print date of an article whose meta.json and text are not cached: nothing of `d` but
    its name, the article's id, is read, the grid is `drawn` alone and no answers are read."""
    if told_day:
        meta, ocr, day = {"id": d.name}, "", told_day
    else:
        meta = json.loads((d / "meta.json").read_text())
        ocr = (d / "ocr.txt").read_text(encoding="utf-8", errors="replace")
        what = kind(ocr, meta.get("title", ""))
        if what != "cryptic":
            return {"skip": what}, None, None
        ocr = chosen(ocr, meta.get("title", ""))
        day, _ = header(ocr)
    if day is None:
        return refuse({}, "no-print-date", "no print date in the OCR's first line"), None, None
    number = day_number(day, meta["id"], taken)
    repairs, moved = [], None
    printed = {}  # {light: count} the page prints wrong, by its printed_count_wrong row
    if typed is not None:
        typed = (typed_pointers(typed[0]), typed[1])
        pid = series_meta.puzzle_id(SERIES, number)
        read = dict(typed[0])
        for lid, (text, enum) in typed[0].items():
            if meant := enum and printed_count_wrong(pid, lid, enum):
                printed[lid], read[lid] = enum, (text, meant)
        for lid, cells in (altered_counts(pid, ocr, typed[0], drawn) if drawn else {}).items():
            printed[lid], read[lid] = typed[0][lid][1], (typed[0][lid][0], str(cells))
        parsed, why = typed_lists(read)
        if why:
            return refuse({}, "clues-dont-parse", why), None, None
    else:
        secs = sections(ocr)
        if secs is None:
            return refuse({}, "no-clue-lists", "no ACROSS and DOWN lists in the OCR"), None, None
        parsed = {}
        for direction, text in secs.items():
            parsed[direction], why = clues(text)
            if why:
                return refuse({}, "clues-dont-parse", f"{direction} clues do not parse: {why}"), None, None
        if not clue_repair.complete(parsed):
            texts = page_readings(d)
            if texts:
                texts.update(vlm_reading(d))
            parsed, repairs = clue_repair.repaired(parsed, texts.values())
        parsed, moved = renumber(parsed)
        parsed = without_footer(parsed)
    numbered = parsed  # keeps the clues split_shared took out (shared_clues)
    verdict = {"clues": sum(len(v) for v in parsed.values())}
    if unplaced := head_note(ocr)[1]:
        verdict["headUnplaced"] = unplaced[:300]
    if repairs:
        verdict["clueRepairs"] = repairs
    if moved:
        verdict["listsSplit"] = len(parsed["across"])
    grid, laid, how, image = None, None, None, None
    if told_day:  # no picture, and no grid rebuilt from the clues: the typed one or none
        laid, why = match(parsed, drawn) if drawn else (None, "no typed grid")
        if laid is None:
            wait(verdict, "typed-grid-disagrees", f"the typed grid disagrees: {why}")
            return verdict, None, None
        grid, how = drawn, "image"
        verdict["gridTyped"] = True
    elif (d / "grid.jpg").exists():
        g, why = trove_grid.read_grid(d / "grid.jpg")
        image = g
        if g:
            laid, why = match(parsed, g)
            if laid is not None:
                grid, how = g, "image"
            else:
                verdict["imageDisagrees"] = why
        else:
            verdict["imageUnread"] = why
    else:
        verdict["imageUnread"] = "no grid image"
    if grid is None and drawn:
        laid, why = match(parsed, drawn)
        if laid is not None:
            grid, how = drawn, "image"
            verdict["gridTyped"] = True
    if grid is None:
        g, why = rebuild(parsed, image)
        loose, off = counts_off(parsed, image)
        if g is None and off:
            g, _ = rebuild(loose, image)
            if g is not None:
                parsed = loose
                verdict["countsFromScan"] = off
        if g is None:
            g, unproved = solution_rung(parsed, d, day)
            if g is not None:
                verdict["gridFromSolution"] = True
            else:
                verdict["solutionGrid"] = unproved[:300]
        if g is None:
            g, kept = held_rung(parsed)
            if g is not None:
                parsed = kept
                verdict["gridFromHeld"] = True
        if g is None:
            wait(verdict, "no-grid", f"no grid: {why}")
            return verdict, None, None
        laid, why = match(parsed, g)
        if laid is None:
            wait(verdict, "rebuilt-grid-disagrees", f"rebuilt grid disagrees: {why}")
            return verdict, None, None
        grid, how = g, "rebuilt"
    verdict["grid"] = how
    verdict["laid"] = len(laid)
    verdict["lights"] = len(rg.light_cells(grid))
    laid, why = vote(d, laid, grid) if typed is None else typed_vote(laid, grid, typed[1], unprinted)
    if why:
        wait(verdict, *why)
        return verdict, None, laid and as_printed_counts(
            build(meta["id"], meta, ocr, grid, how, laid, day, typed is not None, number), printed)
    held = already_held(laid)
    if held:
        verdict["skip"] = f"already held as {held}"
        return verdict, None, None
    puzzle = build(meta["id"], meta, ocr, grid, how, laid, day, typed is not None, number)
    join_shared(puzzle, shared_clues(numbered, grid))  # a shared head's further clues, as alsoLeads
    # The page prints a rule the scan garbled: no hints until it is filed off the picture (preambles.json).
    if "preamble" not in puzzle and unfiled_note(head_note(ocr)[1]):
        puzzle["awaitsPreamble"] = True
    # "9 Butt" opens on the light it names (cited_word_lights), which the write gate else takes for a number bled in.
    for e in puzzle["entries"]:
        opens = re.match(r"(\d{1,2}) ", (e.get("clue") or {}).get("text") or "")
        if opens and f"{e['number']}-{e['direction']}" in source_rows.cited_word_lights(puzzle):
            e["clue"]["asPrinted"] = [opens[1]]
    if typed is not None:
        for e in puzzle["entries"]:
            clue = e.get("clue") or {}
            if f"{e['number']}-{e['direction']}" in typed[1] and (odd := [
                    *typed_printed(text := clue.get("text") or ""), *enumeration.quoted_count(text, clue.get("enumeration"))]):
                clue["asPrinted"] = odd
        as_printed_counts(puzzle, printed)
        pointer_counts(puzzle, typed[0])
        if off := counts_changed(puzzle, typed[0]):
            wait(verdict, "count-not-as-printed", off)
            return verdict, None, None
    answers, info = ({}, {}) if told_day else trove_solution_ocr.answers_for(d, grid, day, d.parent, None, puzzle["id"])
    verdict["answersRead"] = trove_solution_ocr.fill(puzzle, answers)
    if typed is not None and verdict["answersRead"]:
        import clue_answer_fit
        if other := clue_answer_fit.borrowed_grid(puzzle, clue_answer_fit.neighbour_loader(puzzle["id"])):
            # the solution found is the next puzzle's on the same grid, its own page not to hand: file unanswered
            for e in puzzle["entries"]:
                e["solution"] = None
            verdict["answersRead"], verdict["answersBorrowed"] = 0, other
    verdict["answersFrom"] = info.get("ocr")
    verdict.update(zone_marks(info))
    if puzzle["id"] in taken and taken[puzzle["id"]] != meta["id"]:
        refuse(verdict, "id-taken", f"{puzzle['id']} is article {taken[puzzle['id']]}'s")
        return verdict, None, None
    verdict["id"] = puzzle["id"]
    return verdict, puzzle, puzzle


def run(cache=CACHE, write=True, ledger=None, out=sys.stdout, puzzles=None, seconds=None, workers=1,
        wait=False, reread=None, articles=None):
    """File what is new under `cache`; `puzzles` is a directory to write to
    instead of the corpus (tests). No article is started once `seconds` have
    passed; `workers` are read at once (scan_queue). Returns the tally it
    prints; None when another run holds the ledger and `wait` is not set.
    `reread` (a datetime) reads again every article last read before it;
    `articles` (ids) reads those again, and no other."""
    deadline = None if seconds is None else time.monotonic() + seconds
    ledger = Path(ledger or media_manifest.trove_ledger(cache))
    with scan_queue.lock(ledger, wait) as mine:
        if not mine:
            print(f"another run holds {ledger.with_suffix('.lock')}: nothing read", file=out)
            return None
        return _run(cache, write, ledger, out, puzzles, deadline, workers, reread, articles)


def _run(cache, write, ledger, out, puzzles, deadline, workers, reread, articles=None):
    os.environ.setdefault("OCR_THREADS", str(max(1, (os.cpu_count() or 1) // max(1, workers))))
    known = scan_queue.ledger_rows(ledger, "article", original=True)
    # Rows stamp_cause changed: added with the first read's row (the ledger is only ever added to).
    stamped = {}
    for a, row in known.items():
        was = dict(row)
        stamp_cause(row, zones_of(cache))
        if row != was:
            stamped[a] = row
    files = held_files(puzzles)
    taken = {row["id"]: a for a, row in known.items() if row.get("id")} | {p.stem: a for a, p in files.items()}
    # The VLM's readings are an input: an article read without it is read
    # again once it answers, and one read with it stands while it is down.
    seen_by = vlm.version() if vlm.reachable() else None
    dirs = article_dirs(cache)
    due = {}
    for d in dirs:
        row = known.get(d.name)
        h = inputs_of(d, files.get(d.name))
        if (d.name in articles) if articles else due_reason(row, h, seen_by, reread, zones_of(cache)):
            due[d] = h
    queue = scan_queue.order(list(due), {d: known[d.name] for d in due if d.name in known},
                             lambda row: row is None or "inputs" not in row)
    # A line every few minutes, so a watcher sees a long slice move.
    reported = time.monotonic()
    for done, ((d,), got) in enumerate(scan_queue.parallel(
            [(d,) for d in queue], consider_article, workers, deadline, init=set_taken, initargs=(taken,),
            failed=lambda item, error: (refuse({}, "crashed", f"crashed: {error}"), None, None, False)), 1):
        aid = d.name
        if time.monotonic() - reported >= 300:
            reported = time.monotonic()
            print(f"  {done} of {len(queue)} read", file=out, flush=True)
        row, puzzle = settle(d, got, taken, files, write, puzzles, seen_by)
        if write or not puzzle:
            known[aid] = row
        if write:
            stamped.pop(aid, None)
            scan_queue.append(ledger, [*stamped.values(), row])
            stamped.clear()
        del due[d]
    tally = {}
    for d in dirs:
        row = known.get(d.name)
        if d in due:
            tally["left for the next run"] = tally.get("left for the next run", 0) + 1
            continue
        if row is None:  # cached, never read, and not asked for in this run (--article)
            tally["not read"] = tally.get("not read", 0) + 1
            continue
        key = ("filed" if row.get("id") else
               f"skipped: {row['skip']}" if row.get("skip") else
               f"pending: {row.get('cause') or 'no cause'}" if row.get("pending") else
               f"refused: {row.get('cause') or 'no cause'}")
        tally[key] = tally.get(key, 0) + 1
        if row.get("id"):
            g = f"grid {row['grid']}"
            tally[g] = tally.get(g, 0) + 1
        if row.get("headUnplaced"):
            tally["head words not placed"] = tally.get("head words not placed", 0) + 1
        if row.get("imageDisagrees"):
            tally["image read but disagrees"] = tally.get("image read but disagrees", 0) + 1
    print(f"{len(dirs)} articles in {cache}", file=out)
    for k in sorted(tally):
        print(f"  {tally[k]:5d}  {k}", file=out)
    return tally


def settle(d, got, taken, files, write, puzzles, seen_by):
    """File what article `d`'s read (consider_article's `got`) found, as
    `taken` ({puzzle id: article}, updated) and `files` (held_files) allow,
    and return (its ledger row, the puzzle written or None)."""
    aid = d.name
    verdict, puzzle, voted, vlm_ok = got
    if puzzle is not None and puzzle["id"] in taken and taken[puzzle["id"]] != aid:
        # Another worker filed this id while this one read.
        verdict, puzzle = refuse(dict(verdict), "id-taken", f"{puzzle['id']} is article {taken[puzzle['id']]}'s"), None
        verdict.pop("id", None)
    held = files.get(aid)
    if voted is not None and held and held.stem == voted["id"] and taken.get(voted["id"]) == aid:
        puzzle = held_read(voted, puzzle, held, verdict, write)
    elif puzzle is not None and write:
        path = (Path(puzzles) / f"{puzzle['id']}.json" if puzzles
                else puzzle_path(SERIES, puzzle["number"]))
        if not puzzles and reprints.original_of(puzzle):
            # The map names the London puzzle this article reprints: the write path refuses a reprint
            # file not listed pending, and the nightly folds the listed ones (tools/fold_reprints.py)
            # into their original, filed as it where it is not held.
            listed = reprints.allow_pending(puzzle["id"])
        else:
            listed = False
        if not path.exists() and not scan_queue.file_puzzle(write_puzzle_file, TOOL, path,
                                                             puzzle, verdict):
            if listed:  # nothing was written: nothing to fold
                reprints.release_pending(puzzle["id"])
            puzzle = None
    # Keyed by the inputs after this read's writes: a stray clue it
    # mended no longer makes the article due.
    row = ledger_row(aid, inputs_of(d, held), verdict)
    if seen_by and vlm_ok:
        row["vlm"] = seen_by
    if puzzle is not None:
        taken[puzzle["id"]] = aid
    print(f"{time.strftime('%H:%M:%S')} read {aid}: "
          + ("wrote " + row["id"] if row.get("wrote") else
             str(row.get("id") or row.get("skip") or row.get("pending") or row.get("refused") or "read"))[:80],
          file=sys.stderr, flush=True)
    if row.get("headUnplaced"):
        print(f"{time.strftime('%H:%M:%S')} read {aid}: head words not placed: {row['headUnplaced']}",
              file=sys.stderr, flush=True)
    return row, puzzle


#: How urgent each reason to read an article is (tools/edition_queue.py's
#: ranks, file_archive_org_puzzles.RANKS): never read and annotation's asks,
#: then a re-read that can change what it filed, then --reread's whole-corpus
#: one. Every reason due_reason gives is named here.
RANKS = {"never read": 1, "annotation asked": 1, "inputs changed": 2, "read without the VLM": 2,
         **{f"{c} cured since": 2 for c in REREAD_CAUSES}, ZONES_ARRIVED: 2, SOLUTION_ZONE_READ: 2, REPRINT_LISTED_REASON: 2, "--reread": 3}
_DATES = {}
#: {article id: its meta.json title} from the SSD manifest, loaded once a process.
_TITLES = {}


def article_date(d):
    """Article dir `d`'s print day as ISO text from its meta.json title
    ("01 Jan 1972 - ..."), "" when it has none. The title comes from the
    trove-titles manifest on the SSD; one missing there is read off the
    media disk once and appended, so a plan killed midway keeps what it read."""
    if d.name not in _DATES:
        if not _TITLES:
            _TITLES.update(media_manifest.memo(media_manifest.TROVE_TITLES, "article", "title"))
            _TITLES.setdefault("", "")  # loaded, even when empty
        try:
            title = _TITLES.get(d.name)
            if title is None:
                title = json.loads((d / "meta.json").read_text()).get("title", "")
                _TITLES[d.name] = title
                media_manifest.record(media_manifest.TROVE_TITLES, d, article=d.name, title=title)
            day = datetime.date(*time.strptime(title.split(" - ", 1)[0].strip(), "%d %b %Y")[:3]).isoformat()
        except (OSError, ValueError, AttributeError):
            day = ""
        _DATES[d.name] = day
    return _DATES[d.name]


def article_dirs(cache):
    """The article dirs in `cache` holding meta.json, by name: off the
    trove-titles manifest (fetch_trove appends to it) once `build
    trove-titles` has completed it, so a plan lists no Trove dir."""
    if media_manifest.on_media(cache) and media_manifest.complete(media_manifest.TROVE_TITLES):
        return [cache / a for a in sorted(media_manifest.memo(media_manifest.TROVE_TITLES, "article", "title")) if a]
    return _article_dirs_listed(cache)


def _article_dirs_listed(cache):
    """article_dirs by listing `cache` (before trove-titles is complete, or off the media disk)."""
    return sorted(p for p in cache.iterdir() if (p / "meta.json").exists()) if cache.exists() else []


def plan(cache=CACHE, reread=None, asked=(), ledger=None, puzzles=None):
    """The article reads due, one unit each ({"rel": article id, "rank",
    "reason", "force", "date"}), the most urgent first (RANKS), each rank
    the newest article first (article_date)."""
    ledger = Path(ledger or media_manifest.trove_ledger(cache))
    known = scan_queue.ledger_rows(ledger, "article")
    files = held_files(puzzles)
    seen_by = vlm.version() if vlm.reachable() else None
    asked = set(asked)
    due = {}
    for d in article_dirs(cache):
        why = "annotation asked" if d.name in asked else due_reason(known.get(d.name), inputs_of(d, files.get(d.name)),
                                                                     seen_by, reread, zones_of(cache),
                                                                     short=short_held(files.get(d.name)))
        if why:
            due[d] = why
    queue = sorted(sorted(due, key=article_date, reverse=True), key=lambda d: RANKS[due[d]])
    return [{"rel": d.name, "reason": due[d], "rank": RANKS[due[d]], "force": due[d] == "annotation asked",
             **({"detail": f"last read refused as {known[d.name].get('cause')}"} if due[d].endswith(" cured since") else {}),
             "date": article_date(d), "needs": []} for d in queue]


def short_held(path):
    """Whether the file at `path` (a puzzle this filer wrote) is short of answers; False for no file."""
    try:
        return bool(path) and dir_cache.derived(path, answers_short)
    except OSError:
        return False


def zone_unit(d, row, path, ledger):
    """Read article `d`'s filed puzzle (file `path`, ledger `row`) for the solution grid its next crossword page prints
    and fill the answers it takes (trove_solution_ocr.answers_for, every check it has), as improves() allows: answers
    only, the row's `inputs` and `readAt` left as they were. Returns the unit's outcome."""
    import file_archive_org_puzzles as fa  # it imports this module
    if trove_solution_ocr.installed():
        return "held"
    puzzle = read_puzzle_file(path)
    verdict, info, n = {}, {}, 0
    try:
        answers, info = trove_solution_ocr.answers_for(d, trove_solution_ocr.puzzle_grid(puzzle),
                                                       datetime.date.fromisoformat(puzzle["date"]), d.parent, None, puzzle["id"])
        n = trove_solution_ocr.fill(puzzle, answers)
        if n and fa.improves(puzzle, path, TOOL):
            scan_queue.file_puzzle(write_puzzle_file, TOOL, path, puzzle, verdict)
    except vlm.Down:
        raise
    except Exception as e:  # one bad zone is a verdict, not a crash (consider_article)
        verdict["zoneError"] = f"{type(e).__name__}: {e}"[:200]
    got = {"answersRead": n, "answersFrom": info.get("ocr"), **zone_marks(info)}
    for k in ("zoneHost", "zoneImage", "zone", "zoneMissing", "zoneFull", "zonePair", "zoneHosts", "zoneWide"):
        if k not in got:
            row.pop(k, None)  # a read that found no zone leaves no earlier read's
    scan_queue.append(ledger, [{**row, **got, **{k: v for k, v in verdict.items() if k.startswith(("zone", "refused", "wrote"))}}])
    print(f"{time.strftime('%H:%M:%S')} zone {d.name}: {n} answers; {info.get('ocr')}", file=sys.stderr, flush=True)
    return "read"


def read_unit(aid, cache=CACHE, puzzles=None, reread=None, force=False, ledger=None):
    """Read and file one article (tools/edition_queue.py's unit), under its
    own lock, adding its own ledger row. Returns "read", "current" (no
    longer due, unless `force`), "busy" (another unit has it) or "held" (a
    batch run holds the ledger)."""
    ledger = Path(ledger or media_manifest.trove_ledger(cache))
    if scan_queue.held(ledger, scan_queue.UNIT_HOLD_WAIT):
        return "held"
    with scan_queue.source_lock(ledger, aid) as mine:
        if not mine:
            return "busy"
        d = Path(cache) / aid
        known = scan_queue.ledger_rows(ledger, "article")
        files = held_files(puzzles)
        seen_by = vlm.version() if vlm.reachable() else None
        why = due_reason(known.get(aid), inputs_of(d, files.get(aid)), seen_by, reread, zones_of(Path(cache)),
                         short=short_held(files.get(aid)))
        if not force and not why:
            print(f"{time.strftime('%H:%M:%S')} {aid}: not due any more", file=sys.stderr, flush=True)
            return "current"
        if not force and why == SOLUTION_ZONE_READ:
            return zone_unit(d, known[aid], files[aid], ledger)
        taken = {row["id"]: a for a, row in known.items() if row.get("id")} | {p.stem: a for a, p in files.items()}
        set_taken(taken)
        got = consider_article(d)
        puzzle = got[1]
        # Two units filing one puzzle id: the second sees the first's row.
        with scan_queue.source_lock(ledger, f"id:{puzzle['id']}" if puzzle else f"none:{aid}") as free:
            if puzzle is not None:
                fresh = scan_queue.ledger_rows(ledger, "article")
                taken |= {row["id"]: a for a, row in fresh.items() if row.get("id")}
                if not free:
                    taken.setdefault(puzzle["id"], "another unit's")
            row, _ = settle(d, got, taken, files, True, puzzles, seen_by)
            scan_queue.append(ledger, [row])
        return "read"


def keep_preamble(puzzle, voted, path):
    """Carry the preamble the file at `path` holds (printed, or filed by hand),
    and its reading, onto `puzzle`, which is about to replace it; a file with
    none takes this read's (`voted`)."""
    old = json.loads(path.read_text())
    if old.get("preamble"):
        puzzle.update({k: old[k] for k in ("preamble", "preambleGrants") if k in old})
    elif voted.get("preamble"):
        puzzle["preamble"] = voted["preamble"]


def held_read(voted, puzzle, path, verdict, write):
    """A read of the article whose file is at `path`, as the archive.org
    filer treats a held edition: a clue the file shares with another light,
    one ocr_clues.fault refuses or one with a doubled word or a stray letter
    takes the clue this read voted for its light, or goes blank
    (file_archive_org_puzzles.mend_held); else a filing `puzzle` that adds
    clues or answers and loses none replaces it (improves). The file stays
    this article's while its read waits. Returns the puzzle written, or
    None."""
    import file_archive_org_puzzles as fa  # it imports this module
    verdict["id"] = voted["id"]
    mended = fa.mend_held(voted, path, TOOL)
    if mended is not None:
        verdict["mended"] = mended[1]
        puzzle = mended[0]
    elif puzzle is None or not fa.improves(puzzle, path, TOOL):
        puzzle = fa.preamble_filled(voted, path, TOOL)
        if puzzle is None:
            return None
    keep_preamble(puzzle, voted, path)
    return puzzle if write and scan_queue.file_puzzle(write_puzzle_file, TOOL, path, puzzle, verdict) else None


_TAKEN = {}


def set_taken(taken):
    """Each process's {puzzle id: article} (consider_article's)."""
    _TAKEN.clear()
    _TAKEN.update(taken)


def consider_article(d):
    """(consider()'s verdict, puzzle and voted, whether the VLM still answers
    after it)."""
    try:
        verdict, puzzle, voted = consider(d, _TAKEN)
    except vlm.Down:
        raise  # the VLM down: the article waits for it (vlm_reader.wanted)
    except Exception as e:  # any raise: one bad article is a verdict, not a crash
        verdict, puzzle, voted = refuse({}, "crashed", f"crashed: {type(e).__name__}: {e}"), None, None
    return verdict, puzzle, voted, vlm.reachable()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=CACHE)
    ap.add_argument("--ledger", type=Path, help="default media_manifest.trove_ledger(cache)")
    ap.add_argument("--out", type=Path, help="write puzzles here, not into puzzles/")
    ap.add_argument("--seconds", type=float,
                    help="start no new article read after N seconds; the rest wait for the next run")
    ap.add_argument("--workers", type=int, default=WORKERS,
                    help=f"articles read at once (default {WORKERS}): one's VLM wait overlaps another's OCR")
    ap.add_argument("--wait", action="store_true",
                    help="wait for another run's hold on the ledger instead of reading nothing")
    ap.add_argument("--reread", nargs="?", const="now", metavar="BEFORE",
                    help="read again every article last read before BEFORE (an ISO time; default now): "
                         "the one-off after a change to this code or the VLM model, which alone makes nothing due")
    ap.add_argument("--article", action="append", metavar="ID",
                    help="read this article again, and no other (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="count, write nothing")
    ap.add_argument("--show", metavar="ID", help="print one article's verdict and grid")
    args = ap.parse_args(argv)
    global LONDON_CACHE
    LONDON_CACHE = args.cache
    if args.show:
        verdict, puzzle, _ = consider(args.cache / args.show, {})
        print(json.dumps(verdict, indent=1))
        if puzzle:
            print(json.dumps(puzzle, indent=1)[:4000])
        return 0
    run(args.cache, write=not args.dry_run, ledger=args.ledger, puzzles=args.out,
        seconds=args.seconds, workers=args.workers, wait=args.wait, reread=scan_queue.when(args.reread),
        articles=args.article)
    if not args.out:
        trove_solution_ocr.fill_corpus(args.cache, write=not args.dry_run)
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
