#!/usr/bin/env python3
"""Corroborate a puzzle against every other source we hold for it.

    python3 tools/corroborate.py --sweep            # the whole corpus, offline, report only
    python3 tools/corroborate.py --sweep --apply    # ...and write what it resolves
    python3 tools/corroborate.py cryptic-23053      # one puzzle, report only

puzzle_write.write_puzzle_file calls corroborate() on every puzzle it writes
into puzzles/, so every fetcher gets this without asking for it. A source here only ever
reads a local cache, which keeps a write cheap and offline: a puzzle whose
series no cache covers simply has no second source, and that is not an error.
The caches are filled by the tools that own them — fetch_fifteensquared.py,
fetch_times_listing.py, and `--download` here for georgeho's database.

What happens to each field:

  setter, date   filled when the file has none, from an origin other than the
                 primary's own; when sources disagree with the file or each
                 other, resolved by the rules below.
  clue text      filled only when the file's clue is blank. Blog transcriptions
                 differ from the paper in punctuation constantly, so a clue the
                 file already has is never compared.
  answers        compared, never filled: a file with no key stays keyless. A
                 disagreement is resolved by the rules below and the file is
                 written with the winner.

The rules, in order; the first that leaves one candidate decides, and is the
rule the ledger names:

  grid         answers: the letters must fill the light (the whole group, for
               a linked answer) and agree with every crossing light; disputed
               crossers are solved jointly, as a constraint problem over the
               candidates.
  sequence     dates: the date sits between the numbers either side on disk
               (source_rows.fits_sequence).
  enumeration  clues: the printed enumeration counts the light's cells.
  votes        the candidate backed by the most independent origins. Copies of
               one origin (fifteensquared's own cache and georgeho's scrape of
               it) are one vote.
  rank         RANK below, per field.

Nothing here raises on a disagreement. One no rule settles is printed as a
WARNING naming every candidate and left as the file had it. Every disagreement,
settled or not, and every fill, is recorded in LEDGER.

An answer source_rows.SOURCE_ANSWER_WRONG says the paper got wrong is the
file's corrected value; a source repeating the paper's wrong letters is
dropped, not counted.
"""

import argparse
import functools
import html
import itertools
import json
import os
import re
import sqlite3
import sys
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import clue_text
import enumeration
import http_fetch
import json_merge
import post_index
import provenance
import downloads
import series as series_meta
from groups import cells, entry_id

TOOLS = Path(__file__).resolve().parent

DATA = downloads.JOBS_ROOT
GEORGEHO = DATA / "georgeho" / "data.db"
GEORGEHO_URL = "https://cryptics.georgeho.org/data.db"
# Our own rows out of GEORGEHO, keyed by puzzle id; rebuilt when data.db changes.
# The version names the index's shape and title tables (GEORGEHO_SOURCES): a
# table that learns a series bumps it, so no reader takes the old index for it.
GEORGEHO_INDEX_VERSION = 2
# Built on the local disk: SQLite is never opened on the media share (downloads.local_sqlite_copy).
GEORGEHO_INDEX = downloads.LOCAL_SQLITE / "georgeho" / f"ours-v{GEORGEHO_INDEX_VERSION}.db"
FIFTEENSQUARED_POSTS = DATA / "fifteensquared" / "posts"
LEDGER = TOOLS / "data" / "corroboration_ledger.json"

# Best first; an origin not listed ranks below every listed one. The answer
# order is the measured one: `--sweep` prints, per origin, how many of the
# answer disputes the grid settled it lost. Over the corpus the paper lost
# none of 20, a model's solve none of 1, fifteensquared 22 of 23 and the Times
# blog 6 of 12 (misparsed rows, mostly, which is still an error rate).
RANK = {
    "answer": ("publisher", "model", "fifteensquared", "timesforthetimes"),
    "setter": ("publisher", "fifteensquared", "timesforthetimes"),
    "date": ("publisher", "times-listing", "fifteensquared", "timesforthetimes"),
    "clue": ("publisher", "fifteensquared", "timesforthetimes"),
}

# A candidate grid assignment is tried per combination of disputed lights;
# past this many combinations the grid rule steps aside for the votes.
MAX_COMBINATIONS = 4096


@dataclass
class Record:
    """What one source says about one puzzle. Keys of `answers` and `clues`
    are (number, direction) of the light the source prints it against."""
    source: str
    origin: str
    url: str = ""
    setter: str = None
    date: date = None             # the PRINT day, never a post date
    answers: dict = field(default_factory=dict)
    clues: dict = field(default_factory=dict)


# ---------------------------------------------------------------- normalising

def letters(text):
    """The letters a solver writes, accents folded: "Gets-ready" -> GETSREADY."""
    return re.sub(r"[^A-Z]", "", unicodedata.normalize(
        "NFKD", html.unescape(text or "")).upper())


def answer_letters(text):
    """letters(), or None for an answer that is not one plain answer: an
    alternative pair ("ANYONE/CERISE") or a bracketed spelling
    ("ANALYS(I)S")."""
    if not text or re.search(r"[/()\[\]?]", text):
        return None
    return letters(text) or None


def name_key(name):
    return letters(name).lower()


def clue_key(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize(
        "NFKD", html.unescape(text or "")).lower())


MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
TITLE_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)? (" + "|".join(MONTHS) + r"),? (\d{4})\b",
                        re.IGNORECASE)


def title_date(title):
    """The print date a blog title spells out ("Everyman 3348 28 November
    2010"), or None. The post's own date is when it was blogged, not printed."""
    m = TITLE_DATE.search(title or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    except ValueError:
        return None


# ------------------------------------------------------------- naming a post

# fifteensquared's own titles, most specific first. Genius, Azed, the FT and the
# rest are other papers' number sequences and must not answer to ours.
BLOG_SERIES = (
    (re.compile(r"\bgenius\b|\bazed\b|financial|inquisitor|enigmatic|\bs b\b", re.IGNORECASE), None),
    (re.compile(r"\bquiptic\b", re.IGNORECASE), "quiptic"),
    (re.compile(r"\bin\w*dent on sunday\b|\bios\b", re.IGNORECASE), "indysunday"),
    (re.compile(r"\bindependent\b", re.IGNORECASE), "independent"),
    (re.compile(r"\beveryman\b", re.IGNORECASE), "everyman"),
    (re.compile(r"\bcyclops\b", re.IGNORECASE), "cyclops"),
    (re.compile(r"private eye", re.IGNORECASE), "cyclops"),
    (re.compile(r"\bgu?a\w*dian\b", re.IGNORECASE), "cryptic"),
)
# times-xwd-times, the Times for the Times blog's LiveJournal years.
TIMES_SERIES = (
    (re.compile(r"extra|listener", re.IGNORECASE), None),
    (re.compile(r"mephisto", re.IGNORECASE), "mephisto"),
    (re.compile(r"\bclub\b", re.IGNORECASE), "timesclub"),
    (re.compile(r"\btls\b", re.IGNORECASE), "tls"),
    (re.compile(r"quick|\bqcc?\s*\d", re.IGNORECASE), "timesquick"),
    (re.compile(r"jumbo", re.IGNORECASE), "timesjumbo"),
    (re.compile(r"sunday times", re.IGNORECASE), "sundaytimes"),
    (re.compile(r"\bt\w?mes\b", re.IGNORECASE), "times"),
)
# bigdave44.com: the Telegraph's own four; NTSPP, Rookie Corner, MPP and the
# rest are readers' puzzles, and a Double Toughie's 1000xx is not a Toughie's.
BIGDAVE_SERIES = (
    (re.compile(r"ntspp|rookie|\bmpp\b|\bqpp\b|\bsp\b|xtra|double", re.IGNORECASE), None),
    (re.compile(r"sunday\W+toughie", re.IGNORECASE), "sundaytough"),
    (re.compile(r"toughie", re.IGNORECASE), "toughie"),
    (re.compile(r"sunday\W+telegraph", re.IGNORECASE), "sundaytel"),
    (re.compile(r"telegraph", re.IGNORECASE), "telegraph"),
)
NUMBER = re.compile(r"(\d{1,2},\d{3}|\d+)")
#: A date in a title: "26 November", "18-Apr-2015", "18.02.08". Its day is no puzzle number.
DAY = re.compile(r"\b\d{1,2}(?:(?:st|nd|rd|th)?[ -](?:" + "|".join(m if len(m) == 3 else f"{m[:3]}|{m}" for m in MONTHS)
                 + r")\b(?:[ ,-]+(?:19|20)\d\d\b(?!,))?|([./])\d{1,2}\1(?:\d{4}|\d{2})\b)", re.IGNORECASE)


def blog_puzzle_id(title, table=BLOG_SERIES):
    """Our puzzle id for a blog post's title, or None when it is not one of our
    series. The number is the first one after the series name that is no part of a date."""
    title = DAY.sub(" ", html.unescape(title or ""))
    for pattern, series in table:
        m = pattern.search(title)
        if m:
            if series is None:
                return None
            n = NUMBER.search(title, m.end() if series != "timesquick" else m.start())
            return f"{series}-{int(n.group(1).replace(',', ''))}" if n else None
    return None


BYLINE = re.compile(r"\bby\s+([A-Z][\w'’.-]*(?: [A-Z][\w'’.-]*)?)\s*$")
TRAILING = re.compile(r"\d\s*/?\s*([A-Z][a-z][\w'’-]*)$")


def blog_setter(title):
    """The setter a blog title names — "... by Tramp", or a lone capitalised
    word right after the number ("Guardian 25749 Brendan") — else None."""
    title = re.sub(r"\s+\d{1,2} \w+ \d{4}$", "", html.unescape(title or "").strip())
    m = BYLINE.search(title) or TRAILING.search(title)
    if not m or m.group(1).lower() in NOT_A_SETTER or len(m.group(1)) < 3:
        return None
    return m.group(1)


# Words a title puts where a setter's name would go.
NOT_A_SETTER = set(MONTHS) | {"guardian", "independent", "everyman", "quiptic", "cyclops",
                              "puzzle", "prize", "crossword", "cryptic", "anonymous",
                              "sunday", "saturday", "christmas", "special"}


CLUE_NUMBER = re.compile(r"^\D*(\d+)")


def light_key(clue_number, direction=None):
    """(number, direction) for a blog's clue-number cell: "18d", "13/15a",
    "12ac". None when the direction cannot be told."""
    text = (clue_number or "").strip().lower()
    m = CLUE_NUMBER.match(text)
    if not m:
        return None
    if re.search(r"(a|ac|across)\W*$", text):
        direction = "across"
    elif re.search(r"(d|dn|down)\W*$", text):
        direction = "down"
    return (int(m.group(1)), direction) if direction else None


# ------------------------------------------------------------------- sources

def download_georgeho():
    """Fetch georgeho's database into GEORGEHO. ~200 MB, once."""
    downloads.require_disk(GEORGEHO)
    GEORGEHO.parent.mkdir(parents=True, exist_ok=True)
    part = GEORGEHO.with_suffix(".part")
    # Streamed to disk, so not http_fetch.polite_*: the host's manners from its row.
    policy = http_fetch.policy_for(GEORGEHO_URL)
    http_fetch.pace(GEORGEHO_URL)
    req = urllib.request.Request(GEORGEHO_URL, headers={"User-Agent": policy.ua})
    with urllib.request.urlopen(req, timeout=policy.timeout) as r, open(part, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    part.rename(GEORGEHO)


#: Per georgeho source: our id's title table, and the origin it is a copy of.
GEORGEHO_SOURCES = {
    "fifteensquared": (BLOG_SERIES, "fifteensquared"),
    "times_xwd_times": (TIMES_SERIES, "timesforthetimes"),
    "bigdave44": (BIGDAVE_SERIES, "bigdave44"),
}


def georgeho_local():
    """data.db's local copy for SQLite (None before it is downloaded)."""
    return downloads.local_sqlite_copy(GEORGEHO, "georgeho/data.db")


def _georgeho_index():
    local = georgeho_local()
    if local is None:
        return None
    if (not GEORGEHO_INDEX.exists()
            or GEORGEHO_INDEX.stat().st_mtime < local.stat().st_mtime):
        GEORGEHO_INDEX.parent.mkdir(parents=True, exist_ok=True)
        tmp = GEORGEHO_INDEX.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        out = sqlite3.connect(tmp)
        out.execute("create table clue (pid text, source text, url text, name text, "
                    "clue_number text, clue text, answer text)")
        src = sqlite3.connect(f"file:{local}?mode=ro", uri=True)
        ids = {}
        marks = ",".join("?" * len(GEORGEHO_SOURCES))
        rows = src.execute("select source, source_url, puzzle_name, clue_number, clue, answer "
                           f"from clues where source in ({marks}) order by rowid",
                           tuple(GEORGEHO_SOURCES))
        for source, url, name, number, clue, answer in rows:
            key = (source, url, name)
            if key not in ids:
                ids[key] = blog_puzzle_id(name, GEORGEHO_SOURCES[source][0])
            if ids[key]:
                out.execute("insert into clue values (?,?,?,?,?,?,?)",
                            (ids[key], source, url, name, number, clue, answer))
        out.execute("create index by_pid on clue (pid)")
        out.commit()
        out.close()
        tmp.rename(GEORGEHO_INDEX)
    return sqlite3.connect(f"file:{GEORGEHO_INDEX}?mode=ro", uri=True)


_georgeho = []
#: What georgeho's scrape stores where a row has no answer (pandas' missing
#: value, mostly a "See 4" continuation). Lowercase only: NAN the bread is
#: stored in capitals like every other answer.
GEORGEHO_MISSING = "nan"


def georgeho_answer(answer):
    """answer_letters() of a georgeho answer cell, None for a missing one."""
    return None if answer == GEORGEHO_MISSING else answer_letters(answer)


def same_grid_only(source):
    """`source` less its records about another grid (same_puzzle): a post filed
    under the wrong number dissents on nearly every light and witnesses
    nothing here, so no caller may read it as a vote. `.every` is the source
    unfiltered, for the sweep that lists those posts."""
    @functools.wraps(source)
    def read(puzzle):
        return [r for r in source(puzzle) if same_puzzle(puzzle, r)]
    read.every = source
    return read


@same_grid_only
def georgeho(puzzle):
    """georgeho.org's scrape of fifteensquared, times-xwd-times and bigdave44 (ODbL).
    A held book file reads the rows of the newspaper id it is (book_twins)."""
    import book_twins
    pid = book_twins.twin_of(puzzle["id"])
    if not _georgeho:
        _georgeho.append(_georgeho_index())
    db = _georgeho[0]
    if db is None:
        return []
    by_url = {}
    for source, url, name, number, clue, answer in db.execute(
            "select source, url, name, clue_number, clue, answer from clue where pid = ? "
            "order by rowid", (pid,)):
        rec = by_url.get(url)
        if rec is None:
            origin = GEORGEHO_SOURCES[source][1]
            rec = by_url[url] = Record(f"georgeho:{source}", origin, url,
                                       setter=blog_setter(name), date=title_date(name))
        key = light_key(number)
        if key is None:
            continue
        got = georgeho_answer(answer)
        if got:
            rec.answers.setdefault(key, got)
        if clue and clue.strip():
            rec.clues.setdefault(key, clue.strip())
    return list(by_url.values())


_posts = {}
CAPS_RUN = re.compile(r"^[^a-z]*[A-Z][^a-z]*$")


ROW_OR_HEADING = re.compile(r"(<tr\b.*?</tr>)|>\s*(Across|Down)\s*<", re.DOTALL | re.IGNORECASE)
TD = re.compile(r"<td[^>]*>(.*?)</td>", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
BOLD = re.compile(r"<(strong|b)\b[^>]*>(.*?)</\1>|<span[^>]*font-weight:\s*bold[^>]*>(.*?)</span>",
                  re.DOTALL)
STRUCK = re.compile(r"<del\b[^>]*>.*?</del>", re.DOTALL)


def _text(fragment):
    return html.unescape(TAG.sub("", fragment)).strip()


def _answers_in(fragment):
    """Every string a blog cell could be printing as its answer, likeliest
    first: its opening bold run (a two-word answer is often bolded a word at a
    time), each bold run in capitals, up to four adjacent ones together (an
    answer coloured in its parts), and the whole cell when it is nothing but
    capitals. The caller keeps the first that fills the light."""
    import fetch_privateeye as pe
    fragment = STRUCK.sub("", fragment)
    out = []
    lead = pe._leading_answers(fragment)
    if lead:
        if not answer_letters(_text(lead)):
            return []           # "SIMON COWELL / ROBIN THICKE": no one answer
        out.append(_text(lead))
    runs = [(m.start(), m.end(), _text(m.group(2) or m.group(3) or ""))
            for m in BOLD.finditer(fragment)]
    runs = [r for r in runs if letters(r[2]) and CAPS_RUN.match(r[2])]
    out += [text for _s, _e, text in runs]
    # Runs joined only where nothing but space or markup separates them.
    for i in range(len(runs)):
        joined = runs[i][2]
        for j in range(i + 1, min(i + 4, len(runs))):
            if letters(_text(fragment[runs[j - 1][1]:runs[j][0]])):
                break
            joined += " " + runs[j][2]
            out.append(joined)
    text = _text(fragment)
    if CAPS_RUN.match(text):
        out.append(text)
    return [a for a in map(answer_letters, out) if a]


def _row_number(row):
    """The clue number opening a table row of two cells or more, else None."""
    cells_ = TD.findall(row)
    m = re.match(r"\*?(\d+)", re.sub(r"\s+", "", _text(cells_[0]))) if len(cells_) > 1 else None
    return int(m.group(1)) if m else None


def blog_rows(content):
    """[((number, direction), [candidate answers])] from a post's clue table.

    A row whose first cell is a clue number opens a light; its answer is the
    capitals _answers_in finds in the row's other cells, or in the rows
    after it whose first cell is empty (the template that prints the clue on
    one row and the answer under it). A clue's own words are never an answer:
    they are not in capitals.

    A light two rows open (a misnumbered row: cryptic-24015's two 21 downs,
    one of which prints only CU + BING) is left out unless every one of
    them printed something.
    """
    direction, light, out = None, None, []
    opened = Counter()
    tokens = list(ROW_OR_HEADING.finditer(content))
    for at, m in enumerate(tokens):
        heading = m.group(2)
        if not heading:
            found_ = re.search(r">\s*(Across|Down)\s*<", m.group(1), re.IGNORECASE)
            # DOWN and ACROSS are answers too: no numbered row is a heading,
            # nor is the row under one still waiting for its answer.
            if found_ and not _row_number(m.group(1)) and not (light and clue_text.heading_word_answers(
                    found_.group(1), None, next(filter(None, (_row_number(t.group(1) or "")
                                                              for t in tokens[at + 1:])), None), light[0])):
                heading = found_.group(1)
        if heading:
            direction, light = heading.lower(), None
            if m.group(2):
                continue
        cells_ = TD.findall(m.group(1))
        if len(cells_) < 2 or not direction:
            continue
        key = re.sub(r"\s+", "", _text(cells_[0])).lstrip("*").replace(".", "")
        if key:
            light = light_key(key, direction) if re.match(r"^\d+[a-z]*(/\d+[a-z]*)*$", key,
                                                          re.IGNORECASE) else None
            opened[light] += 1
        if light is None:
            continue
        found = [a for cell in cells_[1:] for a in _answers_in(cell)]
        if found:
            out.append((light, found))
            light = None
    printed = Counter(lt for lt, _f in out)
    return [(lt, f) for lt, f in out if opened[lt] == printed[lt]]


def _fifteensquared_index():
    """{puzzle id: [post id]} over the post cache, off tools/post_index.py's
    local index of the posts' titles: topped up with only the posts it lacks,
    so a single write never reads the 20k+ posts on the share. Post ids run in
    file-name order, the order a listing of the share gives."""
    ids = defaultdict(list)
    for stem, (title, _link, _slug) in sorted(post_index.entries(FIFTEENSQUARED_POSTS).items()):
        pid = blog_puzzle_id(title)
        if pid:
            ids[pid].append(int(stem))
    return ids


#: The series a fifteensquared title can name (BLOG_SERIES): a puzzle of any
#: other (Genius, Azed, the FT) has no post here, and needs no index read.
BLOG_SERIES_NAMED = {series for _pattern, series in BLOG_SERIES if series}


def needs_posts(puzzle_id):
    """Whether filing `puzzle_id`'s answers reads the blog posts cached on the media disk
    (fifteensquared()): its series is one a fifteensquared title can name. The burn holds a
    cold solve of such a puzzle while downloads.disk_missing()."""
    return series_meta.parse_id(puzzle_id)[0] in BLOG_SERIES_NAMED


#: The ids, comma-separated, of the blog-series puzzles a run elsewhere is to check without a post: set only in a cloud
#: session (cloud_run.sh) and the landing runner (cloud_publish.sh), which have neither the media disk nor the index of
#: its posts. Home found no post of them, or (a session only) compares the result with the post itself before it lands.
NO_POST_ENV = "CT_NO_BLOG_POST"


def may_have_post(puzzle_id):
    """False only when fifteensquared() has no post to read for `puzzle_id`: its series is one no title names, or
    the index of the cached posts was read and names none of it. An index that is empty or does not read tells
    nothing."""
    if not needs_posts(puzzle_id):
        return False
    try:
        if not post_index.entries(FIFTEENSQUARED_POSTS):
            return True
        if "ids" not in _posts:
            _posts["ids"] = _fifteensquared_index()
    except (OSError, ValueError, LookupError, TypeError):
        return True
    return not _posts["ids"] or puzzle_id in _posts["ids"]


def has_post(puzzle_id):
    """Whether the index of the cached posts was read and names a post of `puzzle_id`: what is made of it elsewhere can
    be compared here. False for one may_have_post only cannot rule out."""
    return may_have_post(puzzle_id) and bool((_posts.get("ids") or {}).get(puzzle_id))


def lent_without_post(puzzle_id):
    """Whether home lent `puzzle_id` to this run to be checked without a post (NO_POST_ENV)."""
    return puzzle_id in os.environ.get(NO_POST_ENV, "").split(",")


@same_grid_only
def fifteensquared(puzzle):
    """fifteensquared.net's posts, from tools/fetch_fifteensquared.py's cache."""
    if series_meta.of(puzzle) not in BLOG_SERIES_NAMED:
        return []
    if "ids" not in _posts:
        _posts["ids"] = _fifteensquared_index()
    sizes = light_sizes(puzzle)
    held = defaultdict(set)
    for members in units(puzzle).values():
        for m in members:
            held[(m["number"], m["direction"])].update(
                filter(None, (m.get("solution"), unit_value(members))))
    out = []
    if _posts["ids"].get(puzzle["id"]):
        downloads.require_disk(FIFTEENSQUARED_POSTS)    # an absent disk is no absent post
    for post_id in _posts["ids"].get(puzzle["id"], ()):
        path = FIFTEENSQUARED_POSTS / f"{post_id}.json"
        if not path.is_file():  # the index names a post this cache never fetched: no post
            continue
        post = json.loads(path.read_text())
        title = html.unescape(post["title"]["rendered"])
        rec = Record("fifteensquared", "fifteensquared", post.get("link", ""),
                     setter=blog_setter(title), date=title_date(title))
        rows = defaultdict(list)
        for light, found in blog_rows(post["content"]["rendered"]):
            # The row's own answer is its first capitals, or those joined to
            # the next run; a later word that happens to fill the light is
            # its wordplay (independent-9846's P + CLEMENT INE for
            # CLEMENTINES), a vote only for the file's own answer.
            mine = held.get(light, ())
            fits = [a for a in found if len(a) in sizes.get(light, ())
                    and (a.startswith(found[0]) or a in mine)]
            if fits:
                rows[light].append(fits)
        for light, said in rows.items():
            # Two rows under one number (a misnumbered row: cryptic-24015's
            # two 21 downs) say nothing about the light unless they agree.
            common = set.intersection(*map(set, said))
            fits = [a for a in said[0] if a in common]
            if not fits:
                continue
            # The file's own answer when the row prints it anywhere: a row
            # also prints its anagram fodder and its parts in capitals, and
            # only a row without the answer in it is a dissent.
            rec.answers[light] = next((a for a in fits if a in held.get(light, ())), fits[0])
        out.append(rec)
    return out


_listing = {}


def times_listing(puzzle):
    """The Times's own puzzle listing, as Wayback captured it: print dates."""
    series, number = series_meta.of(puzzle), puzzle["number"]
    if not series.startswith(("times", "sundaytimes")):
        return []
    if "dates" not in _listing:
        import fetch_times_listing
        import media_manifest
        _listing["dates"] = (fetch_times_listing.paper_dates()
                             if media_manifest.built(fetch_times_listing.MANIFEST) else {})
    when = _listing["dates"].get((series, number))
    if when is None:
        return []
    if not isinstance(when, date):
        when = date.fromisoformat(str(when)[:10])
    return [Record("times-listing", "times-listing", date=when)]


# Every source, cheapest first. The live Guardian, its Wayback copies and its
# printable PDFs are the publisher itself — a copy of the primary is no second
# vote — and the Times for the Times post cache is where every Times file's
# answers already come from, so none of those is listed.
SOURCES = (georgeho, fifteensquared, times_listing)


# ---------------------------------------------------------------- the grid

def units(puzzle):
    """{leader id: [member entries in answer order]}: each answer's lights."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    out, taken = {}, set()
    for e in puzzle["entries"]:
        group = [g for g in (e.get("group") or []) if g in by_id]
        if len(group) > 1 and entry_id(e) in group:
            out[entry_id(e)] = [by_id[g] for g in group]
            taken.update(group)
    for e in puzzle["entries"]:
        if entry_id(e) not in taken:
            out[entry_id(e)] = [e]
    return out


def light_sizes(puzzle):
    """{(number, direction): letter counts an answer printed there may have}:
    the light's own, and the whole group's on a group's first light."""
    out = defaultdict(set)
    for members in units(puzzle).values():
        out[(members[0]["number"], members[0]["direction"])].add(len(unit_cells(members)))
        for m in members:
            out[(m["number"], m["direction"])].add(m["length"])
    return out


def unit_cells(members):
    return [c for m in members for c in cells(m)]


def unit_value(members):
    parts = [m.get("solution") or "" for m in members]
    return "".join(parts) if all(parts) else None


# ---------------------------------------------------------------- resolving

@dataclass
class Dispute:
    field: str
    entry: str                      # a leader id for answers/clues, "" otherwise
    primary: object                 # the file's value, None when it had none
    candidates: dict                # value -> {source name: origin}
    winner: object = None
    rule: str = None


def primary_origins(puzzle):
    """(answer origin, everything-else origin) of the file's own values."""
    detail = provenance.solution_detail(puzzle)
    kind = detail.get("blog") or ("model" if "model" in detail else None)
    answer = kind or "publisher"
    source = puzzle.get("source") or {}
    rest = kind if source.get("retrievedFrom") == "blog" else "publisher"
    return answer, rest or "publisher"


def _vote(candidates):
    counts = {v: len(set(src.values())) for v, src in candidates.items()}
    top = max(counts.values())
    best = [v for v, n in counts.items() if n == top]
    return best[0] if len(best) == 1 else None


def _rank(field_name, candidates):
    order = RANK[field_name]

    def best(src):
        return min((order.index(o) if o in order else len(order)) for o in src.values())
    scores = {v: best(src) for v, src in candidates.items()}
    top = min(scores.values())
    winners = [v for v, s in scores.items() if s == top]
    return winners[0] if len(winners) == 1 else None


def settle(d, tests=()):
    """Pick d.winner: each (rule, allowed values) test in turn narrows the
    candidates, then votes, then rank. The first rule to leave one is named."""
    pool = d.candidates
    for rule, allowed in tests:
        if allowed is None:
            continue
        kept = {v: s for v, s in pool.items() if v in allowed}
        if len(kept) == 1:
            d.winner, d.rule = next(iter(kept)), rule
            return d
        if kept:
            pool = kept
    for rule, pick in (("votes", _vote), ("rank", lambda p: _rank(d.field, p))):
        winner = pick(pool)
        if winner is not None:
            d.winner, d.rule = winner, rule
            return d
    d.winner, d.rule = d.primary, "unresolved"
    return d


def enumeration_parts(clue):
    """[4, 2, 3, 4] for a clue ending "(4,2,3,4)", else []."""
    m = re.search(r"\(([\d,\-\s.'’]+)\)\s*$", clue or "")
    return [int(n) for n in re.findall(r"\d+", m.group(1))] if m else []


def _add(candidates, value, source, origin):
    if value:
        candidates.setdefault(value, {})[source] = origin


def same_puzzle(puzzle, rec):
    """Whether `rec` is about this grid at all: most of the answers it shares
    with the file must agree. A post filed under the wrong number, or a scrape
    that joined two posts, disagrees on nearly every light and is no witness
    to anything in this puzzle. A record with no answers, or a file with no
    key, cannot be checked this way and is kept."""
    agree = differ = 0
    for members in units(puzzle).values():
        own = unit_value(members)
        got = rec.answers.get((members[0]["number"], members[0]["direction"]))
        if own and got and len(got) == len(own):
            agree += got == own
            differ += got != own
    if agree or differ:
        return agree > differ
    return not rec.answers or not any(e.get("solution") for e in puzzle["entries"])


def answer_disputes(puzzle, records):
    """Disputes over answers, with the grid rule already applied jointly."""
    import source_rows
    answer_origin, _ = primary_origins(puzzle)
    wrong = {eid: letters(served) for (tpid, eid), (served, _c, _w)
             in source_rows.SOURCE_ANSWER_WRONG.items() if tpid == puzzle["id"]}
    all_units = units(puzzle)
    disputes = {}
    for lead, members in all_units.items():
        own = unit_value(members)
        if own is None:
            continue
        size = len(unit_cells(members))
        cands = {}
        _add(cands, own, "primary", answer_origin)
        for rec in records:
            for m in members:
                got = rec.answers.get((m["number"], m["direction"]))
                if not got or got == wrong.get(entry_id(m)):
                    continue
                if m is members[0] and len(got) == size:
                    _add(cands, got, rec.source, rec.origin)
                elif got == (m.get("solution") or "") or got == own:
                    _add(cands, own, rec.source, rec.origin)
                elif len(members) == 1 and len(got) == size:
                    _add(cands, got, rec.source, rec.origin)
                break
        if len(cands) > 1:
            disputes[lead] = Dispute("answer", lead, own, cands)
    if not disputes:
        return []
    # Letters every undisputed light puts in its cells.
    fixed = {}
    for lead, members in all_units.items():
        if lead in disputes:
            continue
        for m in members:
            for c, ch in zip(cells(m), m.get("solution") or ""):
                fixed[c] = ch
    placed = {lead: unit_cells(all_units[lead]) for lead in disputes}
    # Disputed lights that share a cell are solved together.
    leads = list(disputes)
    comp = {lead: {lead} for lead in leads}
    for a, b in itertools.combinations(leads, 2):
        if set(placed[a]) & set(placed[b]) and comp[a] is not comp[b]:
            merged = comp[a] | comp[b]
            for x in merged:
                comp[x] = merged
    seen = set()
    for lead in leads:
        group = tuple(sorted(comp[lead]))
        if group in seen:
            continue
        seen.add(group)
        options = [list(disputes[g].candidates) for g in group]
        total = 1
        for o in options:
            total *= len(o)
        allowed = None
        if total <= MAX_COMBINATIONS:
            allowed = defaultdict(set)
            for combo in itertools.product(*options):
                grid, ok = dict(fixed), True
                for g, value in zip(group, combo):
                    for c, ch in zip(placed[g], value):
                        if grid.setdefault(c, ch) != ch:
                            ok = False
                            break
                    if not ok:
                        break
                if ok:
                    for g, value in zip(group, combo):
                        allowed[g].add(value)
        for g in group:
            settle(disputes[g], [("grid", allowed.get(g) if allowed is not None else None)])
    return list(disputes.values())


def field_disputes(puzzle, records):
    """Setter, date and blank-clue disputes and fills."""
    import source_rows
    _, origin = primary_origins(puzzle)
    out = []
    # A book puzzle is dated by its `year`, which no source corrects.
    fields = [("setter", name_key, puzzle.get("setter"))]
    if "year" not in puzzle:
        fields.append(("date", str, series_meta.puzzle_day(puzzle)))
    for name, key, own in fields:
        cands, shown = {}, {}
        if own:
            _add(cands, key(own), "primary", origin)
            shown[key(own)] = own
        for rec in records:
            value = getattr(rec, name)
            # A field the primary left empty after reading this very origin is
            # empty on purpose: the Times filer reads the blog's bylines and
            # writes the daily with no setter because the paper prints none.
            if value and (own or rec.origin != origin):
                _add(cands, key(value), rec.source, rec.origin)
                shown.setdefault(key(value), value)
        if len(cands) > 1 or (cands and not own):
            d = Dispute(name, "", own, {shown[k]: s for k, s in cands.items()})
            tests = []
            if name == "date":
                series, number = series_meta.of(puzzle), puzzle["number"]
                tests = [("sequence", {v for v in d.candidates
                                       if source_rows.fits_sequence(series, number, v)})]
            if len(d.candidates) == 1:
                d.winner, d.rule = next(iter(d.candidates)), "filled"
            else:
                settle(d, tests)
            out.append(d)
    for members in units(puzzle).values():
        for m in members:
            if m["clue"].get("text", "").strip() or m["clue"].get("enumeration"):
                continue
            cands, shown = {}, {}
            for rec in records:
                text = rec.clues.get((m["number"], m["direction"]))
                if text:
                    _add(cands, clue_key(text), rec.source, rec.origin)
                    shown.setdefault(clue_key(text), text)
            if not cands:
                continue
            d = Dispute("clue", entry_id(m), None, {shown[k]: s for k, s in cands.items()})
            size = len(unit_cells(members)) if m is members[0] else m["length"]
            fits = {v for v in d.candidates
                    if sum(enumeration_parts(v)) in (size, 0)}
            if len(d.candidates) == 1:
                d.winner, d.rule = (next(iter(fits)), "filled") if fits else (None, "unresolved")
            else:
                settle(d, [("enumeration", fits)])
            out.append(d)
    return out


def records_for(puzzle, sources=None):
    """What every source says about this grid."""
    return [r for source in (SOURCES if sources is None else sources) for r in source(puzzle)
            if same_puzzle(puzzle, r)]


def resolve(puzzle, sources=None, records=None):
    """Every dispute and fill the sources raise over `puzzle`."""
    records = records_for(puzzle, sources) if records is None else records
    if not records:
        return []
    return answer_disputes(puzzle, records) + field_disputes(puzzle, records)


def source_orders(puzzle, records):
    """{leader id: lights} for each linked answer a source prints as the
    group's own letters taken in another order of its lights: the answer is
    right and the group's order is not. Compared as answers instead, the grid
    rule would keep the misordered one, since the source's letters do not fit
    the lights in the stored order: independent-8407's A NICE LITTLE EARNER
    over A NICE + EARNER + LITTLE, where every order reads as words."""
    import group_repair
    out = {}
    for lead, members in units(puzzle).items():
        ids = [entry_id(m) for m in members]
        own = unit_value(members)
        if (own is None or len(members) < 3 or len(set(ids)) != len(ids)
                or len(members) > group_repair.ORDER_LIMIT
                or (puzzle["id"], lead) in group_repair.GROUP_ORDER):
            continue
        said = {rec.answers.get((members[0]["number"], members[0]["direction"]))
                for rec in records} - {None, own}
        orders = {tuple(ids[:1] + [entry_id(m) for m in tail])
                  for tail in itertools.permutations(members[1:])
                  if members[0]["solution"] + "".join(m["solution"] for m in tail) in said}
        if len(orders) == 1:
            out[lead] = list(orders.pop())
    return out


def apply(puzzle, disputes):
    """`puzzle` with every settled winner written in."""
    puzzle = {**puzzle, "entries": [dict(e) for e in puzzle["entries"]]}
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    all_units = units(puzzle)
    for d in disputes:
        if d.winner is None or d.winner == d.primary:
            continue
        if d.field == "answer":
            rest = d.winner
            for m in all_units[d.entry]:
                by_id[entry_id(m)]["solution"], rest = rest[:m["length"]], rest[m["length"]:]
        elif d.field == "clue":
            kept = {k: v for k, v in by_id[d.entry]["clue"].items()
                    if k not in ("text", "enumeration")}
            by_id[d.entry]["clue"] = enumeration.clue(d.winner, **kept)
        elif d.field == "date":
            puzzle["date"] = d.winner.isoformat()
        else:
            puzzle[d.field] = d.winner
    return puzzle


def describe(pid, d):
    shown = str
    cands = "; ".join(f"{shown(v)} from {', '.join(sorted(s))}"
                      for v, s in d.candidates.items())
    where = f" {d.entry}" if d.entry else ""
    return f"{pid}{where} {d.field}: {cands}"


def record(pid, disputes, ledger=None):
    """Write each dispute to the ledger; warn on the ones no rule settled."""
    ledger = ledger or LEDGER
    held = json.loads(ledger.read_text()) if ledger.exists() else {}
    before = dict(held)
    for d in disputes:
        if d.rule == "unresolved":
            print(f"WARNING: corroborate: no rule settles {describe(pid, d)} — "
                  f"filed as the primary source had it", file=sys.stderr)
        key = " ".join(filter(None, (pid, d.field, d.entry)))
        shown = str if d.field == "date" else (lambda v: v)
        held[key] = {
            "candidates": [{"value": shown(v), "sources": sorted(s)}
                           for v, s in d.candidates.items()],
            "winner": shown(d.winner) if d.winner is not None else None,
            "rule": d.rule,
        }
    if held != before:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        # The layout tools/json_merge.py merges per key (see .gitattributes).
        ledger.write_text(json_merge.dump_lines(held), encoding="utf-8")


def known_wrong(puzzle):
    """`puzzle` with source_rows.SOURCE_ANSWER_WRONG's corrections in, on
    every write and not only on the one fetcher that reads the Guardian: a
    correction any tool can write back over is no correction."""
    import source_rows
    # Asked per light, so only this puzzle's shard is read (lean_tables.ShardRows).
    held = {eid: source_rows.SOURCE_ANSWER_WRONG.get((puzzle["id"], eid)) for eid in map(entry_id, puzzle["entries"])}
    fixes = {eid: (row[0], row[1]) for eid, row in held.items() if row}
    if not any(entry_id(e) in fixes and e.get("solution") == fixes[entry_id(e)][0]
               for e in puzzle["entries"]):
        return puzzle
    entries = [dict(e, solution=fixes[entry_id(e)][1])
               if entry_id(e) in fixes and e.get("solution") == fixes[entry_id(e)][0] else e
               for e in puzzle["entries"]]
    return {**puzzle, "entries": entries}


def corroborate(puzzle, sources=None, ledger=None):
    """`puzzle` corroborated: fills made, disputes settled, all of it ledgered.
    Never raises over what a source says."""
    if not series_meta.of(puzzle) or not puzzle.get("entries"):
        return puzzle
    puzzle = known_wrong(puzzle)
    if not all("position" in e and e.get("length") for e in puzzle["entries"]):
        return puzzle           # no grid to read a source's answers against
    records = records_for(puzzle, sources)
    orders = source_orders(puzzle, records)
    if orders:
        import group_repair
        puzzle = group_repair.order_groups(puzzle, orders)
    disputes = resolve(puzzle, records=records)
    if not disputes:
        return puzzle
    record(puzzle["id"], disputes, ledger)
    return apply(puzzle, disputes)


# ------------------------------------------------------------------- the sweep

def sweep(write=False):
    import puzzle_write
    import puzzle_paths
    import puzzle_io
    per_source = Counter()
    fields = Counter()
    lost = Counter()
    decided = Counter()
    shown, misfiled = [], []
    for path in puzzle_paths.puzzle_files():
        puzzle = puzzle_io.read_puzzle_file(path)
        if not series_meta.of(puzzle) or not all(
                "position" in e and e.get("length") for e in puzzle.get("entries") or [None]):
            continue
        records = [r for s in SOURCES for r in getattr(s, "every", s)(puzzle)]
        dropped = [r for r in records if not same_puzzle(puzzle, r)]
        for r in dropped:
            misfiled.append(f"{puzzle['id']}: {r.source} {r.url}")
        records = [r for r in records if r not in dropped]
        for origin in {r.source.split(":")[0] for r in records}:
            per_source[(origin, series_meta.of(puzzle))] += 1
        if not records:
            continue
        disputes = answer_disputes(puzzle, records) + field_disputes(puzzle, records)
        for d in disputes:
            filled = d.primary in (None, "")
            fields[(d.field, "fill" if filled else "dispute", d.rule)] += 1
            if not filled:
                shown.append((d.rule, describe(puzzle["id"], d)
                              + f"  => {d.rule}: {d.winner}"))
            if d.field == "answer" and d.rule == "grid":
                for value, src in d.candidates.items():
                    for origin in set(src.values()):
                        decided[origin] += 1
                        if value != d.winner:
                            lost[origin] += 1
        if write and disputes:
            record(puzzle["id"], disputes)
            fixed = apply(puzzle, disputes)
            if fixed != puzzle:
                puzzle_write.write_puzzle_file(path, fixed)
    print("coverage (puzzles with a record, by source and series):")
    for (origin, series), n in sorted(per_source.items()):
        print(f"  {origin:16} {series:14} {n}")
    print("outcomes:")
    for (f, kind, rule), n in sorted(fields.items(), key=str):
        print(f"  {f:7} {kind:8} {rule:11} {n}")
    print("answer disputes settled by the grid, lost / took part, by origin:")
    for origin, n in decided.most_common():
        print(f"  {origin:16} {lost[origin]}/{n}")
    print(f"records dropped as another puzzle's: {len(misfiled)}")
    for line in misfiled:
        print("  " + line)
    print("disputes:")
    for _rule, line in sorted(shown):
        print("  " + line)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("puzzles", nargs="*", help="puzzle ids to report on")
    ap.add_argument("--sweep", action="store_true", help="every puzzle in the corpus")
    ap.add_argument("--apply", action="store_true", help="write what the sweep resolves")
    ap.add_argument("--download", action="store_true", help="fetch georgeho's database")
    args = ap.parse_args(argv)
    if args.download:
        download_georgeho()
    if args.sweep:
        return sweep(write=args.apply)
    import puzzle_paths
    import puzzle_io
    for pid in args.puzzles:
        puzzle = puzzle_io.read_puzzle_file(puzzle_paths.resolve_puzzle(pid))
        for d in resolve(puzzle):
            print(describe(puzzle["id"], d), "=>", d.rule, d.winner)


if __name__ == "__main__":
    sys.exit(main())
