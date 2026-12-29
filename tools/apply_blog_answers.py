#!/usr/bin/env python3
"""Fill a held puzzle's missing answers from the blog that wrote it up.

The Times' Gale scans give us 2006-2014 clues and grid but no answers, and
timesforthetimes.co.uk has a post per puzzle listing every answer. The
fetch/parse tools skip those posts (they want clue text, which the old posts
lack), so the answers were never used. Here the post is read only for its
numbered answers (tools/parse_timesforthetimes.parse_post), matched to the
held puzzle's lights by number, direction and length, and written only when

  * every light of the puzzle gets exactly one answer of exactly its length
  * every crossing cell agrees (apply_solution.check_fill, the same check a
    blind solve passes)
  * no answer already in the file is contradicted (a disagreement is logged
    and the puzzle left alone, never overwritten)

Written answers are marked as the blog's write-up (solutions.blog/url/date),
which is what a write-up keyed grid is everywhere else in the corpus.

A genius or timesjumbo a model solved before its write-up was read is graded
here too (grade_post): neither the publisher refresh nor cross_validate's vote
marks every one of them (GRADED_HERE).

Posts are fetched over the web from the blog's WordPress API a month at a time
(at the blog's crawl delay, tools/http_fetch.py) and cached under ~/.cache/cryptic-teacher/tftt, not
in the repo.

  python3 tools/apply_blog_answers.py --series times --check-only times-24473
  python3 tools/apply_blog_answers.py --series times --from 2006 --to 2014
  python3 tools/apply_blog_answers.py --series timesjumbo
"""
import argparse
import copy
import datetime
import itertools
import json
import re
import sys
import unicodedata
import urllib.error
from collections import Counter
from pathlib import Path

import apply_solution
import bigdave_layout
import blog_comment_rows
import clue_text
import puzzle_write
import fetch_wp_blog
import lean_tables
import parse_timesforthetimes as ptt
import provenance
import puzzle_paths
from az_letters import letters as _letters
from puzzle_write import write_puzzle_file
from index_build import reindex_from_deploy_once
from puzzle_io import read_puzzle_file
import groups
from groups import entry_id, unaltered_answer

API = "https://timesforthetimes.co.uk/wp-json/wp/v2/posts"
FIELDS = fetch_wp_blog.FIELDS
CACHE = Path.home() / ".cache" / "cryptic-teacher" / "tftt"
PUZZLES = Path(__file__).resolve().parent.parent / "puzzles"
#: Blog categories (parse_timesforthetimes.SERIES) that hold each series.
CATEGORIES = {"times": (11, 21, 26), "timesjumbo": (14,)}
#: Series with model solves no other grader is sure to mark: fetch_puzzle's refresh does not fetch
#: them, cross_validate holds no copy of a genius, and its copies of a Jumbo need clue text, which
#: the blog's old posts lack.
GRADED_HERE = ("genius", "timesjumbo")
#: Puzzle numbers a series' posts can carry; anything else is another puzzle.
NUMBER_RANGE = {"times": (20000, 29999), "timesjumbo": (1, 3999)}


def get(url):
    """JSON and headers for `url` (fetch_wp_blog.get: paced and retried as the blog's row in
    tools/http_fetch.py says); ([], {}) for a page past the end."""
    try:
        return fetch_wp_blog.get(url)
    except urllib.error.HTTPError as e:
        if e.code == 400:                 # WordPress: page past the end
            return [], {}
        raise


def month_posts(cat, year, month, cached_only=False):
    """Every post of category `cat` dated in the month, cached on disk; with
    `cached_only`, none when the month is not cached."""
    path = CACHE / f"{cat}-{year}-{month:02d}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if cached_only:
        return []
    after = datetime.date(year, month, 1)
    before = datetime.date(year + (month == 12), month % 12 + 1, 1)
    posts, page = [], 1
    while True:
        url = (f"{API}?categories={cat}&per_page=100&page={page}&orderby=date&order=asc"
               f"&after={after}T00:00:00&before={before}T00:00:00&_fields={FIELDS}")
        batch, headers = get(url)
        posts += batch
        if len(batch) < 100:
            break
        page += 1
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(posts), encoding="utf-8")
    return posts


def blog_records(series, year, month, cached_only=False):
    """number -> [parsed post record] for posts dated in or right after the month."""
    lo, hi = NUMBER_RANGE[series]
    found = {}
    for cat in CATEGORIES[series]:
        for post in month_posts(cat, year, month, cached_only):
            number = ptt.puzzle_number(post)
            if number and lo <= number <= hi:
                rows = (table_lines(post["content"]["rendered"])
                        or break_lines(post["content"]["rendered"]))
                if rows:
                    found.setdefault(number, []).append(
                        {"number": number, "link": post["link"], "date": post["date"][:10],
                         "post_id": post["id"], "rows": rows})
    return found


def with_comments(rec):
    """`rec` with the answers its commenters list for lights the post omits."""
    if not rec.get("post_id"):
        return rec
    extra = blog_comment_rows.extra_rows(
        rec, blog_comment_rows.comments(rec["post_id"], CACHE, get))
    return {**rec, "rows": list(rec["rows"]) + extra} if extra else rec


def held(series, year):
    """(path, puzzle) for each file of the series dated `year` with a blank light,
    and in a GRADED_HERE series each one a model filled that nothing has graded."""
    for path in sorted((PUZZLES / series / str(year)).glob(f"{series}-*.json")):
        puzzle = read_puzzle_file(path)
        if (any(not (e.get("solution") or "").strip() for e in puzzle["entries"])
                or series in GRADED_HERE and ungraded_solve(puzzle)):
            yield path, puzzle


def would_file(puzzle):
    """Whether the filing run (daily-units.yml `solutions`, process with --partial), run now over the cached posts
    with this code, would write answers into `puzzle`, a filed one of CACHE_SERIES. False is a post tried that gives
    nothing more: the burn's cloud lane may then solve it (cloud_burn.home_only). Writes nothing."""
    if (puzzle["id"].rsplit("-", 1)[0] not in CACHE_SERIES or (puzzle.get("solutions") or {}).get("partial")
            or all((e.get("solution") or "").strip() for e in puzzle["entries"])):
        return False
    fills = [fill for fill, problems in (judge(puzzle, rec, True) for rec in cache_records(puzzle)) if not problems]
    return bool(fills) and all(fill == fills[0] for fill in fills)


def ungraded_solve(puzzle):
    """Whether every answer of `puzzle` is a model's, none printed by a source or graded by a copy."""
    guessed = provenance.model_answers(puzzle)
    return (len(guessed) == len(puzzle["entries"]) and all(guessed.values())
            and not (puzzle.get("solutions") or {}).get("partial"))


AZED_API = "https://fifteensquared.net/wp-json/wp/v2/posts"


def azed_records(number):
    """The fifteensquared write-ups of Azed `number`, cached on disk. Its table
    has No., Clue and Wordplay columns: the answer is read off the wordplay."""
    import html
    path = CACHE / f"azed-{number}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    posts, _ = get(f"{AZED_API}?search=Azed+{number}&per_page=10&_fields={FIELDS}")
    found = []
    for post in posts:
        title = html.unescape(post["title"]["rendered"])
        if not re.search(rf"\bAzed\s+{number}\b", title, re.I):
            continue
        rows = table_lines(post["content"]["rendered"], last_only=True)
        if rows:
            found.append({"number": number, "link": post["link"], "date": post["date"][:10],
                          "rows": rows, "blog": "fifteensquared"})
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(found), encoding="utf-8")
    return found


BIGDAVE_API = "https://bigdave44.com/wp-json/wp/v2/posts"
#: puzzle series -> the blog's post slugs for puzzle number `n`.
BIGDAVE_SLUGS = {
    "telegraph": ("dt-{n}", "dt-cryptic-no-{n}", "dt-{n}-full-review", "dt{n}"),
    "toughie": ("toughie-{n}", "toughie-{n}-full-review", "toughie{n}"),
    "sundaytel": ("st-{n}", "st-{n}-full-review", "st{n}"),
}
HEADING = re.compile(r"\b(across|down)\b", re.I)
CLUE_HEAD = re.compile(r"^\s*(\d{1,2})\s*(?:ac|dn|a|d)?\b", re.I)
#: the further lights of a linked clue head: "9a &amp; 21d", "28, 7".
LINKED_HEAD = re.compile(r"(?:&|and|,|/)\s*(\d{1,2})\s*(ac|dn|a|d)?\b", re.I)
LINKED_LEAD = re.compile(
    r"^\s*\d{1,2}\s*(?:ac|dn|a|d)?\s*((?:(?:&|and|,|/)\s*\d{1,2}\s*(?:ac|dn|a|d)?\b\s*)+)", re.I)
LEADING_HEAD = re.compile(r"^(?:\s|<[^>]*>)*(Across|Down)\s*:?(?:\s|<[^>]*>)*(?=\d)", re.I)
#: The answer between curly brackets, however many <span>s the blogger nested in it.
HIDDEN_ANSWER = re.compile(r"\{(.*?)\}", re.S)
#: A clue's printed enumeration, which ends the clue when no <br> does.
ENUMERATION = re.compile(r"\(\s*\d[\d,\-–\s]*\)")
#: A Sunday post prints the answer in capitals at the head of the line under the clue.
LEAD_CAPS = re.compile(r"^([A-Z](?:[A-Z']|-(?=[A-Z])|\s(?!-))*[A-Z])(?=\s*(?:[–—=:]|-\s?|$)|\s+[A-Z]?[a-z])")


def bigdave_rows(html_text):
    """[(direction, number, answer)] from a bigdave44 review. A Daily Telegraph or
    Toughie post hides each answer in {curly brackets} under its numbered clue; a
    Sunday post opens the line under the clue with the answer in capitals. A line
    that gives neither keeps an empty answer, so the light is reported unmatched."""
    import html
    direction, rows = None, []
    for para in re.split(r"</p>", bigdave_layout.join_split_clues(ptt.DELETED.sub("", html_text))):
        heading = HEADING.search(para)
        if heading and cell_text(para).lower().strip(": ") in ("across", "down"):
            direction = heading.group(1).lower()
            continue
        lead_head = LEADING_HEAD.match(para)    # "Across" run into the first clue's paragraph
        if lead_head:
            direction = lead_head.group(1).lower()
            para = para[lead_head.end():]
        if not direction:
            continue
        if "<br" in para:
            head, rest = re.split(r"<br\s*/?>", para, 1)
        else:       # clue and answer run on in one line: "1a Windbag (3-7) LAW ABIDING – ..."
            plain = TAGS.sub("", para)
            end = ENUMERATION.search(plain)
            if not end:
                continue
            head, rest = plain[:end.end()], plain[end.end():]
        m = CLUE_HEAD.match(cell_text(head))
        if not m:
            continue
        lead = LINKED_LEAD.match(cell_text(head))
        also = ",".join(f"{n}{w[:1].lower()}" for n, w in LINKED_HEAD.findall(lead.group(1))) if lead else ""
        hidden = HIDDEN_ANSWER.search(rest) or bigdave_layout.HIDDEN_SPAN.search(rest)
        if hidden:
            answer = cell_text(hidden.group(1))
        else:
            lead = LEAD_CAPS.match(cell_text(rest))
            answer = lead.group(1) if lead else ""
        rows.append((direction, int(m.group(1)),
                     f"{also}|{html.unescape(answer)}" if also and answer else html.unescape(answer),
                     cell_text(rest)[:500]))
    return rows


def _by_slugs(api, slugs):
    query = "&".join(f"slug[]={s}" for s in slugs)
    return get(f"{api}?{query}&per_page=10&_fields={FIELDS}")[0]


def bigdave_records(puzzle):
    """The bigdave44 write-ups of a Telegraph, Toughie or Sunday Telegraph
    puzzle, fetched by slug and cached on disk."""
    series, number = puzzle["id"].rsplit("-", 1)[0], puzzle["number"]
    path = CACHE / "bigdave-2" / f"{series}-{number}.json"
    if path.exists():
        posts = json.loads(path.read_text(encoding="utf-8"))
    else:
        posts = _by_slugs(BIGDAVE_API, [s.format(n=number) for s in BIGDAVE_SLUGS[series]])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(posts), encoding="utf-8")
    if not any(bigdave_rows(p["content"]["rendered"]) for p in posts):
        posts = bigdave_layout.search_posts(
            BIGDAVE_API, FIELDS, series, number, get,
            CACHE / "bigdave-search" / f"{series}-{number}.json")
    found = []
    for post in posts:      # the raw posts are cached, so a parser fix needs no refetch
        rows = bigdave_rows(post["content"]["rendered"])
        if rows:
            found.append({"number": number, "link": post["link"], "date": post["date"][:10],
                          "rows": rows, "blog": "bigdave44"})
    return found


def ft_records(puzzle):
    """The fifteensquared write-ups of a Financial Times cryptic, found by date
    (its search does not match numbers) and read off the bold answers in order."""
    import html
    number = puzzle["number"]
    path = CACHE / "ft" / f"ftcryptic-{number}.json"
    if path.exists():
        posts = json.loads(path.read_text(encoding="utf-8"))
    else:
        day = datetime.date.fromisoformat(puzzle["date"])
        posts, _ = get(f"{AZED_API}?after={day - datetime.timedelta(days=1)}T00:00:00"
                       f"&before={day + datetime.timedelta(days=5)}T00:00:00&per_page=100"
                       f"&_fields={FIELDS}")
        num = r"\s*,?\s*".join(re.escape(c) for c in f"{number:,}".split(",")) if number >= 1000 else str(number)
        posts = [p for p in posts
                 if re.search(rf"Financial\s+Times\s+{num}\b", html.unescape(p["title"]["rendered"]), re.I)]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(posts), encoding="utf-8")
    found = []
    for post in posts:
        rows = [(d, n, text.split(" – ")[0] if text.count(" – ") else "")
                for d, n, text in break_lines(post["content"]["rendered"], linked=True)]
        if rows:
            found.append({"number": number, "link": post["link"], "date": post["date"][:10],
                          "rows": rows, "blog": "fifteensquared"})
    return found


def genius_records(puzzle):
    """The fifteensquared write-ups of a Guardian Genius ("Guardian Genius 262 by
    Enigmatist"), found by title search. The post is a table (clue no., answer,
    clue and parsing) or, in some bloggers' hands, <br>-separated lines."""
    import html
    number = puzzle["number"]
    path = CACHE / "genius" / f"genius-{number}.json"
    if path.exists():
        posts = json.loads(path.read_text(encoding="utf-8"))
    else:
        found, _ = get(f"{AZED_API}?search=Genius+{number}&per_page=20&_fields={FIELDS}")
        posts = [p for p in found
                 if re.search(rf"\bGenius\s+(?:No\.?\s*)?{number}\b", html.unescape(p["title"]["rendered"]), re.I)]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(posts), encoding="utf-8")
    found = []
    for post in posts:
        body = post["content"]["rendered"]
        for rows in (table_lines(body), break_lines(body)):
            if rows:
                found.append({"number": number, "link": post["link"], "date": post["date"][:10],
                              "rows": rows, "blog": "fifteensquared", "post": post})
    return found


#: The series whose write-ups are on fifteensquared and so in the post cache on the
#: media disk (downloads.FIFTEENSQUARED), read here with no request.
CACHE_SERIES = ("ftcryptic", "cryptic", "independent", "indysunday", "genius")
_NUMBER = re.compile(r"(\d{1,2},\d{3}|\d+)")
_TITLE_SERIES = (
    ("ftcryptic", re.compile(r"\bfinancial\s+times\b", re.I)),
    ("genius", re.compile(r"\bgenius\b", re.I)),
)
_index = {}


def title_key(title):
    """(series, number) a fifteensquared post title names, of CACHE_SERIES, else None.
    The number is the first one after the series name ("Financial Times 15,218 by
    CRUX", "Guardian Genius No 281"); Guardian and Independent titles are named
    by corroborate.blog_puzzle_id, which keeps Genius, Quiptic and Sunday apart."""
    import html

    import corroborate
    title = html.unescape(title or "").replace("\xa0", " ")
    for series, pattern in _TITLE_SERIES:
        m = pattern.search(title)
        if m:
            n = _NUMBER.search(title, m.end())
            return (series, int(n.group(1).replace(",", ""))) if n else None
    pid = corroborate.blog_puzzle_id(title)
    if pid:
        series, number = pid.rsplit("-", 1)
        if series in CACHE_SERIES:
            return series, int(number)
    return None


def cache_index():
    """{(series, number): [post row]} over the fifteensquared post list (the media
    manifest, local: no read of the post files on the share)."""
    if not _index:
        import downloads
        import media_manifest
        _index["rows"] = {}
        for row in media_manifest.posts(downloads.FIFTEENSQUARED / "posts").values():
            key = title_key(row.get("title"))
            if key:
                _index["rows"].setdefault(key, []).append(row)
    return _index["rows"]


def post_rows(body):
    """The readings of one post's answers, each a list of (direction, number, text):
    its tables, then corroborate.blog_rows' bold answers, then its <br> lines (the
    FT's), whole and cut at the first dash, then clue lines each followed by an
    answer line (answer_lines). A post that heads its Down clues and not the Across ones
    above them is read as if it did. Empty readings are left out."""
    import corroborate
    ways = {m.group(1).lower() for m in HEADED.finditer(body)}
    if ways == {"down"}:
        body = "<p>ACROSS</p>" + body
    cut = [(d, n, text.split(" – ")[0] if text.count(" – ") else "")
           for d, n, text in break_lines(body, linked=True)]
    bold = [(d, n, a) for (n, d), found in corroborate.blog_rows(body) for a in found]
    return [r for r in (table_lines(body), bold, break_lines(body, linked=True), cut,
                        answer_lines(body)) if r]


def cache_records(puzzle, read=None):
    """The fifteensquared write-ups of `puzzle` (a series of CACHE_SERIES) from the
    cached posts: a post whose title names the series and the exact number and is
    dated within blog_prefetch's window of the puzzle's date. Of each post's
    readings the first that judge() accepts (whole, else as a partial) stands for
    it; when none does, the first reading, so the refusal says why."""
    found = []
    for row, body in post_posts(puzzle, read):
        post = as_post(row, body)
        recs = [{"number": puzzle["number"], "link": row["link"], "date": row["date"][:10],
                 "rows": rows, "blog": "fifteensquared", "post": post}
                for rows in post_rows(body)]
        for partial in (False, True):
            good = [rec for rec in recs if not judge(puzzle, rec, partial)[1]]
            if good:
                found.append(good[0])
                break
        else:       # a post none of the readings finds a line in is still a post
            found += recs[:1] or [{"number": puzzle["number"], "link": row["link"], "post": post,
                                   "date": row["date"][:10], "rows": [], "blog": "fifteensquared"}]
    return found


GENIUS_AFTER = datetime.timedelta(days=35)


def post_posts(puzzle, read=None):
    """[(row, post body)] of the cached posts that write `puzzle` up (as cache_records)."""
    import blog_prefetch
    series = puzzle["id"].rsplit("-", 1)[0]
    when = datetime.date.fromisoformat(puzzle["date"])
    # blog_prefetch's window, except that a monthly Genius is written up up to five weeks on
    # (Genius 185 of 5 Nov 2018 is posted 2 Dec, No 274 of 6 Apr 2026 on 3 May).
    after = GENIUS_AFTER if series == "genius" else blog_prefetch.AFTER
    found = []
    for row in cache_index().get((series, int(puzzle["number"])), ()):
        if not when - blog_prefetch.BEFORE <= datetime.date.fromisoformat(row["date"][:10]) <= when + after:
            continue
        try:
            post = read(row["id"]) if read else read_cached_post(row["id"])
        except FileNotFoundError:
            # the manifest names a post this PC's cache lacks: the same as no post, never a write that fails
            print(f"{puzzle['id']}: post {row['id']} ({row['link']}) is in the index but its file is missing; "
                  "read as no post", file=sys.stderr)
            continue
        found.append((row, post["content"]["rendered"]))
    return found


#: Words by which a blogger says the answer on a line is revised or doubted ("(On edit) the
#: correct answer is...", "SCALLOP(?)", "the best fit I can think of").
REVISED = re.compile(
    r"\b(?:update[d]?|correction|corrected|amended|edit(?:ed)?|correct answer|not sure|unsure|"
    r"best fit|should be|wrong)\b|\(\?\)|\?\?|\bcomment\s*#?\d|see\s+\S+['’]s\s+comment", re.I)


def unchecked_dissent(puzzle, fill, cells, sure=90):
    """The lights whose answer the post gives differently from ours only in cells no
    other light crosses, where our solver was sure of ours (solutions.looked, `sure`
    or more): nothing at a crossing can tell which is right, so they are read by hand."""
    looked = (puzzle.get("solutions") or {}).get("looked") or {}
    out = []
    for e in puzzle["entries"]:
        eid, mine = entry_id(e), (e.get("solution") or "").strip()
        theirs = fill.get(eid)
        if not (mine and theirs and mine != theirs and len(mine) == len(theirs)):
            continue
        rec = looked.get(eid) or {}
        if rec.get("answer") != mine or rec.get("sure", 0) < sure:
            continue
        spots = groups.cells(e)[:len(mine)]
        if all(len(cells.get(spot, {})) < 2 for spot, m, t in zip(spots, mine, theirs) if m != t):
            out.append(eid)
    return out


def fitting_fill(puzzle, read=None, posts=None):
    """(outcome, fill, link): how a puzzle's own answers stand against its cached post.
    A post is taken only when one reading of it gives more than half the lights an answer
    of the right length that agrees at every crossing (the lights it leaves out are left
    ungraded); it then answers the puzzle when at least half the lights it gives equal ours
    (outcome "confirmed" when all do, else "changed", the fill then holding the post's
    answers), and is "conflicting" when fewer do: a post for another puzzle, or a misread
    one, whose differences are not taken. "hand" is a post that differs from an answer our
    solver was sure of in cells no crossing checks (unchecked_dissent), left for a reader
    (the fill is returned). "unreadable" is a post no reading of which fits; "no post"
    the lack of one."""
    import apply_solution
    if posts is None:
        posts = [(row, post_rows(body)) for row, body in post_posts(puzzle, read)]
    if not posts:
        return "no post", None, None
    size = len(puzzle["entries"])
    seen = None
    for row, readings in posts:
        for rows in readings:
            fill, _problems = blog_fill(puzzle, {"rows": rows, "blog": "fifteensquared"}, True)
            if len(fill) * 2 <= size:
                continue
            # A line that also prints our answer as a word of its own ("CLOUD CROWD Not sure
            # about this"), or that says its answer was revised in the comments ("Update: See
            # Gaufrid's comment#3"), is a post unsure of its answer, not one that dissents.
            text = {}
            for direction, number, line, *_ in rows:
                text.setdefault(entry_key(number, direction), []).append(line)
            for e in puzzle["entries"]:
                mine = (e.get("solution") or "").strip()
                lines = text.get(entry_key(e["number"], e["direction"]), ())
                if mine and entry_id(e) in fill and (any(re.search(rf"\b{mine}\b", t) for t in lines)
                                                     or any(REVISED.search(t) for t in lines)):
                    fill[entry_id(e)] = mine
            cells, _crossings, bad = apply_solution.check_fill(puzzle, fill)
            bad = [b for b in bad if not b.endswith("no answer given")]
            bad += [b for b in apply_solution.check_off_grid(puzzle, fill) if b.split(":")[0] in fill]
            if bad:
                continue
            given = [e for e in puzzle["entries"] if entry_id(e) in fill]
            same = sum(fill[entry_id(e)] == (e.get("solution") or "").strip() for e in given)
            # A blogger's typo in a cell no other light crosses cannot show at a crossing: a
            # differing answer must also be a word (or the whole post is not taken).
            typo = [entry_id(e) for e in given if (e.get("solution") or "").strip() != fill[entry_id(e)]
                    and fill[entry_id(e)] not in lexicon()]
            if same * 2 < len(given) or typo:
                seen = seen or ("conflicting", fill, row["link"])
                continue
            if unchecked_dissent(puzzle, fill, cells):
                return "hand", fill, row["link"]
            return ("confirmed" if same == len(given) else "changed"), fill, row["link"]
    return seen or ("unreadable", None, posts[0][0]["link"])


def read_cached_post(post_id):
    import downloads
    posts = downloads.FIFTEENSQUARED / "posts"
    downloads.require_disk(posts)
    return json.loads((posts / f"{post_id}.json").read_text(encoding="utf-8"))


#: series -> the function that finds a held puzzle's write-ups over the network.
SOURCES = {
    "genius": genius_records,
    "telegraph": bigdave_records, "toughie": bigdave_records, "sundaytel": bigdave_records,
    "ftcryptic": ft_records,
    "azed": lambda puzzle: azed_records(puzzle["number"]),
}

ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.I | re.S)
ROW_OR_HEADING = re.compile(
    r"(?P<row><tr\b[^>]*>.*?</tr>)|>\s*(?P<dir>across|down)\s*:?\s*<", re.I | re.S)
CELL = re.compile(r"<t([dh])\b[^>]*>(.*?)</t\1>", re.I | re.S)
TAGS = re.compile(r"<[^>]+>")
#: What the early posts print: a wordplay line whose answer follows the last
#: equals sign, or opens the line ("LIED, heteronymic double definition",
#: "CARD + US for ...", "E[LE]VEN").
AFTER_EQUALS = re.compile(r"=\s*([A-Z][A-Z'’ ,\-]*)")
QUOTED = re.compile(r"[“\"][^”\"]*[”\"]|‘[^’]*’")
DELETION = re.compile(r"\([a-z]+\)")
PIECE = re.compile(r"(?<![A-Za-z'’])[A-Z](?:[A-Z.]*[A-Z])?\.?(?![A-Za-z])")
LOWER_ANSWER = re.compile(r"^((?:[A-Za-z'’]+ ?){1,5}?)\s*(?:[–—]|\s-\s)")
LEADING = re.compile(r"^[\s\[\]()+A-Z'’,\-]+")
#: A heading that stands alone between two tags: "<strong>Down:</strong>".
HEADED = re.compile(r">\s*(across|down)\s*:?\s*<", re.I)
#: The place of a light in the blogger's solving order, put before its answer: "(16) FLATFORD MILL".
SOLVING_ORDER = re.compile(r"^\(\d{1,2}\)\s*(?=[A-Z]{2})")


def cell_text(raw):
    """A table cell's text with struck-out letters gone."""
    import html
    text = ptt.DELETED.sub("", raw)
    return re.sub(r"\s+", " ", html.unescape(TAGS.sub("", text)).replace("\xa0", " ")).strip()


def candidates(text, length):
    """The answers of `length` letters that one write-up line can mean, best first."""
    out = []
    # An answer typed in ordinary case before its dash outranks any capitals in
    # the wordplay after it: "no matter – rOMe in NATTER".
    dashed = LOWER_ANSWER.match(text)
    if (dashed and not dashed.group(1).strip().isupper()
            and not re.search(r"(?i)omi|\bask\b|obvious|anagram|hidden|homophone|reversal",
                              dashed.group(1))):
        letters = re.sub(r"[^A-Z]", "", dashed.group(1).upper())
        if (len(letters) == length and dashed.group(1).strip().lower()
                not in ptt.PROSE_WORDS | ptt.WORDPLAY_WORDS):
            return [letters]
    for m in reversed(list(AFTER_EQUALS.finditer(text))):
        # An answer is followed by prose in lower case: "PERSEVERE or soldier on".
        letters = re.sub(r"[^A-Z]", "", m.group(1))
        words = m.group(1).split()
        for cut in range(len(words), 0, -1):
            letters = re.sub(r"[^A-Z]", "", "".join(words[:cut]))
            if len(letters) == length:
                out.append(letters)
                break
    # Letters dropped in square brackets, "VIC(TOR[y])IOUS", "STAG[e]", are not in it.
    lead = LEADING.match(re.sub(r"\[[a-z]+\]", "", text))
    if lead:
        letters = re.sub(r"[^A-Z]", "", lead.group(0))
        if len(letters) == length:
            out.append(letters)
    # A charade printed piece by piece, "MUZZLE=guard,LOADER=ordeal*": the
    # capitalised pieces in order, bracketed deletions and quoted glosses gone.
    bare = QUOTED.sub(" ", DELETION.sub("", text))
    total, got = 0, ""
    for tok in PIECE.findall(bare):
        letters = re.sub(r"[^A-Z]", "", tok)
        total, got = total + len(letters), got + letters
        if total >= length:
            break
    if total == length and got not in out:
        out.append(got)
    # The answer alone before the first mark: "THISTLE, TH(anagram of LIST)E",
    # "Bali – I thought of party". Capitals, or one word capitalised.
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    head = re.split(r"[,;:=–—]|\s-\s|\.(?:\s|$)", plain, 1)[0].strip()
    # …or one word typed in mixed case to hide itself in the grid: "uNcOuPlE".
    if (head and len(head.split()) <= 3
            and head.lower() not in ptt.PROSE_WORDS | ptt.WORDPLAY_WORDS
            and (head.isupper() or re.fullmatch(r"[A-Z][a-z]+", head)
                 or re.fullmatch(r"(?=.*[A-Z])(?=.*[a-z])[A-Za-z]+", head)
                 or re.fullmatch(r"[A-Z]{2}[A-Za-z()]*", head))):   # "HE(Ra)LD": an insertion
        letters = re.sub(r"[^A-Z]", "", head.upper())
        if len(letters) == length and letters not in out:
            out.append(letters)
    return list(dict.fromkeys(out))


#: A row that ends at its enumeration is the clue with no answer beside it.
CLUE_ALONE = re.compile(r"\(\d[\d,\s\-–’']*\)\s*$")


def table_lines(html_text, last_only=False):
    """[(direction, number, text)] from the post's Across/Down tables."""
    direction, rows = None, []
    for token in ROW_OR_HEADING.finditer(html_text):
        if token.group("dir"):               # <p><b>Across</b></p> outside any table
            direction = token.group("dir").lower()
            continue
        cells = [(k.lower(), c) for k, c in CELL.findall(token.group("row"))]
        if len(cells) == 1 or (cells and (cells[0][0] == "h" or HEADED.fullmatch(f">{cell_text(cells[0][1])}<")
                                          and not any(cell_text(c) for _k, c in cells[1:]))):
            head = cell_text(cells[0][1]).lower()
            if head.startswith("across"):
                direction = "across"
            elif head.startswith("down"):
                direction = "down"
            elif direction and rows and cells[0][0] == "d" and CLUE_ALONE.search(rows[-1][2]):
                # The number's cell spans both rows (rowspan=2): the clue beside it, the answer alone in the next.
                rows[-1] = (*rows[-1][:2], SOLVING_ORDER.sub("", cell_text(cells[0][1])))
            continue
        if len(cells) >= 2 and direction:
            num = re.fullmatch(r"(\d{1,2})\s*(?:ac|dn|a|d|across|down)?\.?", cell_text(cells[0][1]), re.I)
            if num:
                used = cells[-1:] if last_only else cells[1:]
                rows.append((direction, int(num.group(1)), cell_text(" ".join(c for _k, c in used))))
            elif rows and not cell_text(cells[0][1]) and CLUE_ALONE.search(rows[-1][2]):
                # The numbered row holds the clue, the unnumbered one under it the answer.
                text = cell_text(" ".join(c for _k, c in cells[1:]))
                if text:
                    rows[-1] = (*rows[-1][:2], text)
    return rows


BOLD = re.compile(r"<(strong|b)\b[^>]*>(.*?)</\1>", re.I | re.S)
NUMBERED_LINE = re.compile(r"^(\d{1,2})\s*(?:ac|dn|a|d|across|down)?\s*[.:)\-–]?\s+(.+)$", re.I)
#: "28,7 FINGAL": one answer spread over the lights numbered 28 and 7.
LINKED_LINE = re.compile(
    r"^(\d{1,2})((?:\s*,\s*\d{1,2})+)\s*(?:ac|dn|a|d|across|down)?\s*[.:)\-–]?\s+(.+)$", re.I)


#: A numbered clue, the lights it is linked to after a slash: "10/15 Six stories...". Its answer is
#: put on the first light, and split_linked spreads it.
LINKED_CLUE = re.compile(r"^(\d{1,2})(?:\s*/\s*\d{1,2})*\s*[.:)]?\s+\S")


def break_lines(html_text, linked=False):
    """[(direction, number, text)] from a post of <br>-separated lines:
    "1 <strong>MEALY BUG</strong> *(a blue gym)" under a bold ACROSS / DOWN.
    The bold word leads the text, as the answer."""
    direction, rows = None, []
    for piece in ptt.BREAKS.split(ptt.DELETED.sub("", html_text)):
        plain = cell_text(piece)
        head = plain.lower().rstrip(":")
        if head in ("across", "down"):
            direction = head
            continue
        m = NUMBERED_LINE.match(plain)
        others = ""
        if not m and linked:
            m = LINKED_LINE.match(plain)
            if m:       # the other numbers lead the text: "7|FINGAL – ..."
                others = re.sub(r"\s", "", m.group(2)).lstrip(",") + "|"
                m = re.match(r"(\d+)(.*)", f"{m.group(1)} {m.group(3)}")
        if not (m and direction):
            continue
        bold = BOLD.search(piece)
        answer = cell_text(bold.group(2)) if bold else ""
        rest = m.group(2).strip()
        rows.append((direction, int(m.group(1)),
                     others + (f"{answer} – {rest}" if answer and not answer[:1].isdigit() else rest)))
    return rows


def answer_lines(html_text):
    """[(direction, number, text)] from a post that prints each numbered clue (ending
    in its enumeration) on one line and the answer, then its parsing, on the next:
    "1 Spray it over again (11)<br />VARIEGATION – anagram of IT OVER AGAIN". A clue
    without its enumeration counts when the line under it is one answer, all bold capitals."""
    direction, rows, pending, length = None, [], None, None
    pieces = [(t, piece) for piece in ptt.BREAKS.split(ptt.DELETED.sub("", html_text)) if (t := cell_text(piece))]
    lines = [t for t, _piece in pieces]
    for at, plain in enumerate(lines):
        head = plain.lower().rstrip(":")
        # DOWN and ACROSS are answers too, under a clue still waiting for one.
        if head in ("across", "down") and not (pending and clue_text.heading_word_answers(
                plain, length, next((int(n.group(1)) for n in map(NUMBERED_LINE.match, lines[at + 1:]) if n), None),
                pending[1])):
            direction, pending = head, None
            continue
        m = NUMBERED_LINE.match(plain)
        if m and direction and ENUMERATION.search(plain):
            pending = (direction, int(m.group(1)))
            length = sum(map(int, re.findall(r"\d+", ENUMERATION.search(plain).group(0))))
        elif (direction and not pending and (m := LINKED_CLUE.match(plain)) and at + 1 < len(pieces)
              and lines[at + 1].isupper() and (bold := BOLD.search(pieces[at + 1][1]))
              and cell_text(bold.group(2)) == lines[at + 1]):
            pending = (direction, int(m.group(1)))
        elif pending:
            rows.append((*pending, plain))
            pending = None
    return rows


def cross_fill(puzzle, fill):
    """Fill a light the post omitted from the letters its crossing lights give,
    when every one of its cells is crossed by an answered light."""
    cells = {}
    for e in puzzle["entries"]:
        if entry_id(e) in fill:
            for spot, ch in zip(groups.cells(e), fill[entry_id(e)]):
                cells.setdefault(spot, ch)
    for e in puzzle["entries"]:
        if entry_id(e) in fill:
            continue
        spots = groups.cells(e)
        if all(s in cells for s in spots):
            fill[entry_id(e)] = "".join(cells[s] for s in spots)


def entry_key(number, direction):
    return f"{number}-{direction}"


WORDS = re.compile(r"[A-Za-z][A-Za-z'’\-]*")


def prose_fill(puzzle, fill, prose):
    """Fill a light whose answer the post names only in its prose (a typo'd or
    missing answer line, "...the elder which is a BUSH or shrub"). The word, or
    run of up to three words, must have exactly the light's length and agree
    with every letter its answered crossing lights already give, and be the only
    such reading: capitalised words need two crossing letters, any other words
    need at least half the light fixed."""
    for _ in range(len(puzzle["entries"])):
        cells = {}
        for e in puzzle["entries"]:
            if entry_id(e) in fill:
                for spot, ch in zip(groups.cells(e), fill[entry_id(e)]):
                    cells.setdefault(spot, ch)
        progress = False
        for e in puzzle["entries"]:
            eid = entry_id(e)
            text = prose.get(eid)
            if eid in fill or not text:
                continue
            spots = groups.cells(e)
            known = [cells.get(s) for s in spots]
            fixed = sum(k is not None for k in known)
            words = WORDS.findall(text)
            found = {True: set(), False: set()}      # by whether every word is capitalised
            for i in range(len(words)):
                for n in (1, 2, 3):
                    run = words[i:i + n]
                    letters = re.sub(r"[^A-Z]", "", "".join(run).upper())
                    if len(run) == n and len(letters) == e["length"] and all(
                            k is None or k == c for k, c in zip(known, letters)):
                        found[all(w.isupper() and len(w) > 1 for w in run)].add(letters)
            pick = None
            if len(found[True]) == 1 and fixed >= 2:
                pick = next(iter(found[True]))
            elif not found[True] and len(found[False]) == 1 and fixed * 2 >= e["length"]:
                pick = next(iter(found[False]))
            if pick:
                fill[eid] = pick
                progress = True
        if not progress:
            return


def capitals_fill(puzzle, fill, lines):
    """Fill a light whose line spells its answer in the capitals of its wordplay, set apart
    by spaces, brackets or lower case ("CAP (T) A IN", "eaST ARgues", "VA(1)N"): the first
    capitals of the line, as many as the light is long, a figure 1 being an I. They must
    agree with every letter the answered crossing lights give, two or more of them."""
    cells = {}
    for e in puzzle["entries"]:
        if entry_id(e) in fill:
            for spot, ch in zip(groups.cells(e), fill[entry_id(e)]):
                cells.setdefault(spot, ch)
    for e in puzzle["entries"]:
        eid = entry_id(e)
        if eid in fill:
            continue
        known = [cells.get(s) for s in groups.cells(e)]
        for text in lines.get((e["number"], e["direction"]), ()):
            word = re.sub(r"[^A-Z]", "", text.replace("1", "I"))[:e["length"]]
            if (len(word) == e["length"] and sum(k is not None for k in known) >= 2
                    and all(k is None or k == c for k, c in zip(known, word))):
                fill[eid] = word
                break


_LEXICON = []


def lexicon():
    """The British-cryptic word list as upper-case letter runs: what tells a
    misprint's repair from a string of letters that is no word."""
    if not _LEXICON:
        path = Path(__file__).resolve().parent / "data" / "lexicon.tsv"
        def build():
            with path.open(encoding="utf-8") as f:
                return lean_tables.WordBuckets(re.sub(r"[^A-Z]", "", line.split("\t", 1)[0].upper())
                                               for line in f if not line.startswith("#"))
        # Asked `in` only: text per first letters, built once and kept (tools/lean_tables.py), not a ~20 MB set.
        _LEXICON.append(lean_tables.cached("lexicon_upper_letters", [path, Path(__file__)], build))
    return _LEXICON[0]


def repair_fill(puzzle, fill, typed):
    """Mend a light whose printed answer is a letter or two off ("ARENA" for AREA,
    "PUCK" for PUCKER, a letter dropped or added when the blogger typed it). The
    mended word must be in the lexicon, agree with every crossing letter already
    answered (letters it adds must be fixed by crossings), have at least half
    its cells fixed, and be the only such mend."""
    for _ in range(len(puzzle["entries"])):
        cells = {}
        for e in puzzle["entries"]:
            if entry_id(e) in fill:
                for spot, ch in zip(groups.cells(e), fill[entry_id(e)]):
                    cells.setdefault(spot, ch)
        progress = False
        for e in puzzle["entries"]:
            eid = entry_id(e)
            if eid in fill or not typed.get(eid):
                continue
            spots = groups.cells(e)
            known = [cells.get(s) for s in spots]
            word, size = typed[eid], e["length"]
            if not 1 <= abs(len(word) - size) <= 2 or sum(k is not None for k in known) * 2 < size:
                continue
            made = set()
            if len(word) > size:                      # letters dropped, anywhere
                for cut in itertools.combinations(range(len(word)), len(word) - size):
                    made.add("".join(c for i, c in enumerate(word) if i not in cut))
            else:                                     # letters added where crossings give them
                for put in itertools.combinations(range(size), size - len(word)):
                    if all(known[i] for i in put):
                        rest = iter(word)
                        made.add("".join(known[i] if i in put else next(rest) for i in range(size)))
            made = {m for m in made if all(k is None or k == c for k, c in zip(known, m))
                    and m in lexicon()}
            if len(made) == 1:
                fill[eid] = made.pop()
                progress = True
        if not progress:
            return


def split_linked(puzzle, by_key):
    """A linked answer printed whole on its leading light ("24/17ac CHENIN BLANC", read as 24 across alone) goes
    over the lights the file links (the leader's `group`), when its letters exactly fill them and the post
    answers none of the others (independent-8365). Changes `by_key` in place."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for eid, entry in by_id.items():
        group = entry.get("group") or []
        if len(group) < 2 or group[0] != eid or any(i not in by_id for i in group):
            continue
        lights = [by_id[i] for i in group]
        keys = [(e["number"], e["direction"]) for e in lights]
        if any(candidates(t, e["length"]) for e, k in zip(lights[1:], keys[1:]) for t in by_key.get(k, ())):
            continue
        for text in by_key.get(keys[0], ()):
            letters = re.sub(r"[^A-Z]", "", text.split(" – ")[0])
            if len(letters) == sum(e["length"] for e in lights):
                for light, key in zip(lights, keys):
                    by_key[key] = [letters[:light["length"]]]
                    letters = letters[light["length"]:]
                break


def blog_fill(puzzle, rec, prefer_held=False):
    """(fill by entry id, reasons it cannot be) from one parsed post. A line that can
    be read as several answers takes the file's own when `prefer_held` and the line
    can be read as it (a post unsure between two answers does not dissent)."""
    by_key, prose = {}, {}
    length = {(e["number"], e["direction"]): e["length"] for e in puzzle["entries"]}
    for direction, number, text, *line in rec.get("rows", []):
        if line:
            prose[entry_key(number, direction)] = line[0]
        linked = re.match(r"(\d+[ad]?(?:,\d+[ad]?)*)\|(.*)", text, re.S)
        if linked:
            # One answer over several lights ("28,7 FINGAL", "9a & 21d"): split in
            # numbered order when its letters exactly fill them. A trailing a/d
            # names the light's direction. Else the first light alone may take it.
            keys = [(number, direction)]
            for tok in linked.group(1).split(","):
                way = {"a": "across", "d": "down"}.get(tok[-1], direction)
                keys.append((int(tok.rstrip("ad")), way))
            letters = re.sub(r"[^A-Z]", "", linked.group(2).split(" – ")[0])
            if all(k in length for k in keys) and len(letters) == sum(length[k] for k in keys):
                for key in keys:
                    by_key.setdefault(key, []).append(letters[:length[key]])
                    letters = letters[length[key]:]
            elif keys[0] in length and len(letters) == length[keys[0]]:
                by_key.setdefault(keys[0], []).append(letters)
            continue
        by_key.setdefault((number, direction), []).append(text)
    split_linked(puzzle, by_key)
    fill, why, alts, typed = {}, [], {}, {}
    for entry in puzzle["entries"]:
        texts = by_key.get((entry["number"], entry["direction"]), [])
        options = list(dict.fromkeys(c for t in texts for c in candidates(t, entry["length"])))
        if options:
            held = (entry.get("solution") or "").strip()
            fill[entry_id(entry)] = held if prefer_held and held in options else options[0]
            alts[entry_id(entry)] = options
        elif texts:
            if rec.get("blog") in ("bigdave44", "fifteensquared"):    # the text is the printed answer
                typed[entry_id(entry)] = re.sub(r"[^A-Z]", "", texts[0].split(" – ")[0])
            why.append(f"{entry_id(entry)}: no answer of {entry['length']} letters in the post's line")
        else:
            why.append(f"{entry_id(entry)}: the post gives no line")
    settle(puzzle, fill, alts)
    given = set(fill)
    # What the post does not print outright is worked out, and kept only when it
    # is a word: a crossing-derived string that is no word shows the grid or the
    # post is wrong at that light ("DISORDERDD").
    strict = rec.get("blog") in ("bigdave44", "fifteensquared")
    for derive in (lambda: prose_fill(puzzle, fill, prose),
                   lambda: strict and capitals_fill(puzzle, fill, by_key),
                   lambda: repair_fill(puzzle, fill, typed),
                   lambda: cross_fill(puzzle, fill)):
        derive()
        if strict:
            for eid in [e for e in fill if e not in given and fill[e] not in lexicon()]:
                word = fill.pop(eid)
                note = f"{eid}: worked out {word}, which is no word"
                if note not in why:
                    why.append(note)
    return fill, [w for w in why if w.split(":")[0] not in fill]


DISAGREE = re.compile(r"((?:\d+)-(?:across|down))=")


def clashes(puzzle, fill):
    """The ids of the lights in each crossing cell where the fill disagrees."""
    return [DISAGREE.findall(p) for p in apply_solution.check_fill(puzzle, fill)[2]
            if "disagree" in p]


def settle(puzzle, fill, alts):
    """Where a post's line can be read two ways ("MAYOR = MAJOR with a change
    of middle letter"), take the reading that makes the crossings agree: swap a
    clashing light to another reading while that lowers the clashes."""
    for _ in range(25):
        now = clashes(puzzle, fill)
        if not now:
            return
        best = None
        for eid in {i for pair in now for i in pair}:
            for option in alts.get(eid, []):
                if option != fill[eid]:
                    trial = {**fill, eid: option}
                    score = len(clashes(puzzle, trial))
                    if score < len(now) and (best is None or score < best[0]):
                        best = (score, eid, option)
        if best is None:
            return
        fill[best[1]] = best[2]


#: --partial writes a puzzle the post leaves at most this many lights out of
#: (Times for the Times leaves out one or two on purpose), or a tenth of the
#: lights of a bigger grid: a Jumbo's post leaves out four or five of its 60.
MAX_OMITTED = 3


def omitted_limit(puzzle):
    return max(MAX_OMITTED, len(puzzle["entries"]) // 10)


def annotated_answer(entry):
    """The answer letters an entry's annotation states: the `spelling` the
    annotation view shows as "answer", else what the wordplay tree gives."""
    ann = entry.get("annotation") or {}
    tree = ann.get("wordplay") if isinstance(ann.get("wordplay"), dict) else {}
    gives = tree.get("gives") if not entry.get("alteration") else ""
    return _letters(ann.get("spelling") or ann.get("answer")
                    or (gives if isinstance(gives, str) else ""))


def annotation_clash(puzzle, fill):
    """Why the blog's answers contradict the puzzle's annotated answers (the
    ones validate_annotations holds the grid to), else "". A post for another
    puzzle shows here: its answers fit the grid but not the existing wordplay."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for entry in puzzle["entries"]:
        mine = annotated_answer(entry)
        ids = entry.get("group") or [entry_id(entry)]
        got = [fill.get(i) for i in ids]
        if not mine or not all(got) or any(i not in by_id for i in ids):
            continue
        if mine != _letters("".join(got)):
            return (f"disagrees with the annotated answer of {entry_id(entry)} "
                    f"({mine} vs {''.join(got)}): probably another puzzle's post")
    return ""


def misread(puzzle, fill):
    """The lights whose lines were read wrong. With two or more clashes, the one light in
    all of them ("AEgIS - being GI in SEA rev" as GISEA): the lights across it agree with
    each other. With one clash, both its lights: nothing says which was misread."""
    pairs = [set(pair) for pair in clashes(puzzle, fill)]
    shared = set.intersection(*pairs) if pairs else set()
    return shared if len(pairs) == 1 or len(shared) == 1 else set()


def judge(puzzle, rec, partial=False):
    """(fill, problems): the blog's answers and why they must not be written.
    With `partial`, a post that gives no line for a few lights is accepted:
    the lights missing from the fill are the ones to mark as left out."""
    fill, problems = blog_fill(puzzle, rec)
    # A light the file answers is never left out as misread: its line is held to that answer below.
    held = {entry_id(e) for e in puzzle["entries"] if (e.get("solution") or "").strip()}
    wrong = misread(puzzle, fill) - held if partial else set()
    problems = problems + [f"{eid}: {fill[eid]} clashes with an answer across it" for eid in sorted(wrong)]
    fill = {k: v for k, v in fill.items() if k not in wrong}
    # The omitted lights are the ones whose line carries no answer of the
    # right length (the blog blanks it) or that have no line at all.
    if problems and not (partial and len(problems) <= omitted_limit(puzzle)
                         and len(fill) * 2 > len(puzzle["entries"])):
        return fill, ["unmatched " + problems[0].split(":", 1)[1].strip()
                      + f" ({len(problems)} lights)"]
    for entry in puzzle["entries"]:
        refused = unaltered_answer(entry, fill.get(entry_id(entry)))
        if refused:
            return fill, [refused]
    for entry in puzzle["entries"]:
        old = (entry.get("solution") or "").strip()
        new = fill.get(entry_id(entry))
        if provenance.reordered(new, old):
            # The line shows the anagram's fodder ("MCC + (ARMY'S HIT)*"), not the
            # answer; the crossings below still hold the file's own to the rest.
            fill[entry_id(entry)] = old
    for entry in puzzle["entries"]:
        old = (entry.get("solution") or "").strip()
        # A light the post leaves out (blank in the fill) cannot disagree.
        if old and fill.get(entry_id(entry)) and old != fill[entry_id(entry)]:
            return fill, [f"disagrees with the file's {entry_id(entry)} "
                          f"({old} vs {fill.get(entry_id(entry))})"]
    wrong = annotation_clash(puzzle, fill)
    if wrong:
        return fill, [wrong]
    _cells, crossings, bad = apply_solution.check_fill(puzzle, fill)
    bad = [b for b in bad if not (b.endswith("no answer given") and b.split(":")[0] not in fill)]
    bad += apply_solution.check_off_grid(puzzle, fill)
    if bad:
        return fill, [f"{len(bad)} crossing/length problem(s), first: {bad[0]}"]
    if not crossings:
        return fill, ["no crossing cells to check against"]
    return fill, []


def as_post(row, body):
    """A cached post as genius_puzzles.post_setter reads one."""
    return {"title": {"rendered": row.get("title") or ""}, "content": {"rendered": body}}


def keyed(puzzle, rec, fill):
    """`puzzle` with the write-up's answers `fill` in it, marked as that blog's. A Genius
    filed with no setter takes the one its write-up names (`rec["post"]`), as a filing does."""
    import genius_puzzles
    if puzzle["id"].startswith("genius-") and not puzzle.get("setter"):
        setter = genius_puzzles.setter_of(puzzle["number"], rec.get("post"))
        if setter:
            puzzle["setter"] = setter
    omitted = [entry_id(e) for e in puzzle["entries"] if entry_id(e) not in fill]
    held = {entry_id(e) for e in puzzle["entries"] if (e.get("solution") or "").strip()}
    for entry in puzzle["entries"]:
        if entry_id(entry) in fill:
            entry["solution"] = fill[entry_id(entry)]
    crossings = apply_solution.check_fill(puzzle, fill)[1]
    given = len(puzzle["entries"]) - len(omitted)
    detail = {"blog": rec.get("blog", "timesforthetimes"), "url": rec["link"], "date": rec["date"],
              "check": (f"{given} of {len(puzzle['entries'])} entries" if omitted
                        else f"{len(puzzle['entries'])} entries")
                       + f", {crossings} crossings, 0 conflicts; "
                       "answers matched to the grid by number, direction and length"}
    if omitted:
        # The lights the blog left out: a model may fill these and no others
        # (provenance.partial_lights, apply_solution.check_writeup).
        detail["partial"] = omitted
    if held and (new := {eid: detail["blog"] for eid in fill if eid not in held}):
        # The file held answers before the post: only the lights filled here are the write-up's
        # (provenance.writeup_answers), and a later solve keeps the others as printed.
        detail["graded"] = new
    return provenance.with_solution_detail(puzzle, detail)


def write(path, puzzle, rec, fill):
    """Write `puzzle` keyed; the refusal, else None."""
    import genius_puzzles
    new = keyed(puzzle, rec, fill)
    if genius_puzzles.setter_missing(new):
        return genius_puzzles.NO_SETTER
    write_puzzle_file(path, new)
    return None


def grade_post(path, puzzle, recs, check_only, log):
    """Grade a model's solve (ungraded_solve) against its write-ups as the publisher refresh
    grades one against the paper's key: the blog's answers replace ours and
    puzzle_write.grade_model_fill marks the guesses. A post is taken only as fitting_fill
    takes one, and only when it answers every light. Returns the outcome."""
    pid = puzzle["id"]
    taken = []
    for rec in recs:
        outcome, fill, _link = fitting_fill(puzzle, posts=[(rec, rec["readings"])])
        if outcome in ("confirmed", "changed"):
            if len(fill) < len(puzzle["entries"]):
                outcome = "partial"
            elif any(unaltered_answer(e, fill[entry_id(e)]) for e in puzzle["entries"]):
                outcome = "altered"
        taken.append((outcome, fill, rec))
    good = [(fill, rec) for outcome, fill, rec in taken if outcome in ("confirmed", "changed")]
    if not good:
        outcome, _fill, rec = taken[0]
        log(f"{pid}: model solve not graded: post is {outcome} <{rec['link']}>")
        return f"model solve: {outcome}"
    fill, rec = good[0]
    if any(f != fill for f, _ in good):
        log(f"{pid}: model solve not graded: two posts give different answers")
        return "posts disagree"
    if check_only:
        log(f"{pid}: OK would grade {rec['link']}")
        return "would grade"
    guessed = provenance.model_answers(puzzle)
    new = keyed(copy.deepcopy(puzzle), rec, fill)
    import genius_puzzles
    if genius_puzzles.setter_missing(new):
        log(f"{pid}: model solve not graded: {genius_puzzles.NO_SETTER} <{rec['link']}>")
        return genius_puzzles.NO_SETTER
    wrong = puzzle_write.grade_model_fill(new, guessed, held=puzzle)
    missed = {eid for eid, _mine, _theirs in wrong}
    for e in new["entries"]:          # a linked answer's hint is its leader's
        if missed & set(e.get("group") or ()):
            e.pop("annotation", None)
    try:
        write_puzzle_file(path, new)
    except (Exception, SystemExit) as e:
        puzzle_write.record_misses(pid, [], guessed)
        log(f"{pid}: REFUSED on write: {str(e)[:200]}")
        return "write refused"
    puzzle_write.print_grade(new, wrong, guessed, "the blog's answers")
    return "graded"


def source_for(series, live=False):
    """The function that finds a held puzzle's write-ups: the cached fifteensquared
    posts for CACHE_SERIES (no request), unless `live` asks the blog itself."""
    return SOURCES[series] if live or series not in CACHE_SERIES else cache_records


def file_cached(pids, log=print):
    """Write into `pids`, puzzles of CACHE_SERIES, the answers their cached posts give, as a CI run of this file does with
    --partial, but opening these puzzles only. Returns the ids written. A puzzle that is not written is as it was."""
    done = []
    for pid in pids:
        series, path = pid.rsplit("-", 1)[0], puzzle_paths.find(pid)
        if series not in CACHE_SERIES or path is None:
            continue
        puzzle = read_puzzle_file(path)
        if all((e.get("solution") or "").strip() for e in puzzle["entries"]) or (puzzle.get("solutions") or {}).get("partial"):
            continue
        if fill_from_posts(series, {path: puzzle}, False, log, partial=True)["answered"]:
            done.append(pid)
    return done


def process(series, year, only, check_only, log, partial=False, live=False):
    """Counts of outcomes for one year."""
    todo = {path: puzzle for path, puzzle in held(series, year)
            if (not only or puzzle["id"] in only)
            and not (puzzle.get("solutions") or {}).get("partial")}
    return fill_from_posts(series, todo, check_only, log, partial, live)


def fill_from_posts(series, todo, check_only, log, partial=False, live=False):
    """Counts of outcomes for the puzzles `todo` ({path: puzzle}) of `series`."""
    out = Counter()
    if not todo:
        return out
    recs = {}
    solved = {path for path, puzzle in todo.items() if series in GRADED_HERE and ungraded_solve(puzzle)}
    if series in CATEGORIES:
        def months(paths):
            # A write-up is posted the day of the puzzle or soon after.
            return {(y, m) for path in paths
                    for date in [datetime.date.fromisoformat(todo[path]["date"])]
                    for y, m in [(date.year, date.month), (date.year + (date.month == 12), date.month % 12 + 1)]}
        # A month is asked of the blog for a blank puzzle only; a model's solve reads what is cached.
        asked = months(set(todo) - solved)
        for y, m in sorted(asked | months(solved)):
            for number, items in blog_records(series, y, m, cached_only=(y, m) not in asked).items():
                recs.setdefault(number, []).extend(items)
    for path, puzzle in todo.items():
        pid = puzzle["id"]
        if path in solved:
            if series in CATEGORIES:
                # Comments only where already cached: no request for a solved puzzle.
                posts = [with_comments(rec) if (CACHE / f"comments-{rec['post_id']}.json").exists() else rec
                         for rec in recs.get(puzzle["number"], [])]
                posts = [{**rec, "readings": [rec["rows"]]} for rec in posts]
            else:
                posts = [{"link": row["link"], "date": row["date"][:10], "blog": "fifteensquared",
                          "readings": post_rows(body), "post": as_post(row, body)}
                         for row, body in post_posts(puzzle)]
            if posts:
                out[grade_post(path, puzzle, posts, check_only, log)] += 1
            continue
        options = (recs.get(puzzle["number"], []) if series in CATEGORIES
                   else source_for(series, live)(puzzle))
        if not options:
            out["no post"] += 1
            log(f"{pid}: REFUSED no post")
            continue
        verdicts = [(judge(puzzle, rec, partial), rec) for rec in options]
        if series in CATEGORIES and not any(not v[0][1] for v in verdicts):
            # The post left lights out: its commenters often list them. The same
            # judge still checks the rows against crossings and annotations.
            verdicts = [(judge(puzzle, with_comments(rec), partial), rec) for _v, rec in verdicts]
        good = [(fill, rec) for (fill, problems), rec in verdicts if not problems]
        if not good:
            reason = verdicts[0][0][1][0]
            out[re.sub(r"[A-Z0-9]+[-\w]*", "N", reason.split("(")[0])[:60]] += 1
            log(f"{pid}: REFUSED {reason} <{verdicts[0][1]['link']}>")
            continue
        fill, rec = good[0]
        if any(f != fill for f, _ in good):
            out["posts disagree"] += 1
            log(f"{pid}: REFUSED two posts give different answers")
            continue
        if check_only:
            out["would answer"] += 1
            log(f"{pid}: OK {rec['link']}")
            continue
        try:
            refused = write(path, puzzle, rec, fill)
        except (Exception, SystemExit) as e:
            out["write refused"] += 1
            log(f"{pid}: REFUSED on write: {str(e)[:200]}")
            continue
        if refused:
            out[refused] += 1
            log(f"{pid}: REFUSED {refused} <{rec['link']}>")
            continue
        out["answered"] += 1
        log(f"{pid}: ANSWERED {rec['link']}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="only these puzzle ids")
    ap.add_argument("--series", default="times",
                    choices=sorted(set(CATEGORIES) | set(SOURCES) | set(CACHE_SERIES)))
    ap.add_argument("--from", dest="first", type=int, default=None,
                    help="first year (default 2006, the Times' earliest; every year for a cached series)")
    ap.add_argument("--to", dest="last", type=int, default=None, help="last year (default 2014)")
    ap.add_argument("--live", action="store_true",
                    help="ask the blog's own API, not the cached posts, for a series that has both")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--partial", action="store_true",
                    help=f"also write a puzzle the post leaves up to {MAX_OMITTED} lights (a tenth of a big grid's) out of "
                         "(it gives no line for them): the checked answers plus solutions.partial "
                         "naming the blanks, which a model may then fill and no other light")
    ap.add_argument("--no-reindex", action="store_true",
                    help="leave puzzles/index.json for the caller to rebuild")
    args = ap.parse_args()

    def log(line):
        print(line, flush=True)

    cached = args.series in CACHE_SERIES and not args.live
    first = args.first if args.first is not None else 1900 if cached else 2006
    last = args.last if args.last is not None else 2100 if cached else 2014
    total = Counter()
    for year in range(first, last + 1):
        counts = process(args.series, year, set(args.ids), args.check_only, log, args.partial, args.live)
        total += counts
        if counts or not cached:
            log(f"== {year}: {dict(counts)}")
    log(f"== total: {dict(total)}")
    if not args.check_only and not args.no_reindex and total["answered"] + total["graded"]:
        # The deploy's index brought up to these puzzles: reindex() makes every row of the corpus that the code has
        # moved under since this machine last made it, nearly all of them on most days (12-24: 90,608 for 22 answers).
        print(reindex_from_deploy_once())


if __name__ == "__main__":
    sys.exit(main())
