#!/usr/bin/env python3
"""File the Guardian's Genius from its printable PDFs or article pages and fifteensquared's answers.

    python3 tools/genius_puzzles.py index              # every Genius article and its PDF link
    python3 tools/genius_puzzles.py fetch              # download the PDFs
    python3 tools/genius_puzzles.py file [--dry-run] [--numbers A-B]

The Genius is the Guardian's monthly prize puzzle, and every one carries a
trick its preamble states: answers entered altered, letters dropped from the
clues, enumerations withheld. From No 147 or so (2016) each article page on
theguardian.com/crosswords/series/genius links a printable PDF on
uploads.guim.co.uk. Earlier ones print the preamble and clues as the article's
text, with the grid as a picture on static.guim.co.uk; those are read off the
article (read_article). The PDF is read with
tools/ft_pdf_puzzles.py's reader: the clue list and preamble by pypdf, the
black squares from the page's rectangles, or from its largest image where the
grid is a picture (image_grid).

The answers are fifteensquared's ("Guardian Genius" category). A puzzle is
filed only when the grid's numbering matches the clue list and every answer
writes into the grid with each crossing agreeing. One that fails because its
entries are altered, or the post prints its answers in a layout the reader
misses, gets a second try (assemble_altered): each light may take any word
the post prints for it, or what the preamble's rule (ALTERED_BY) makes of
one, and the grid must take exactly one choice with every crossing agreeing.
An entry that is not its answer carries the answer as `alteration.from`, by
the op the preamble allows. The rest are left, their class counted in the
report.

Three steps, each reading the one before off disk: index.json, then
pdf/<number>.pdf (or article/<number>.html and its images), then puzzles/.
"""
import argparse
import clue_text
import collections
import datetime
import difflib
import functools
import html
import json
import re
import sys
import urllib.error
from pathlib import Path
import enumeration
from az_letters import letters  # an answer's A-Z, accents folded
import fetch_fifteensquared as fsq
import file_blog_puzzles
import filing
import groups
import ft_pdf_puzzles as fpp
import puzzle_integrity
import quotes
import series as series_meta
import downloads
import media_manifest
import provenance
import reconstruct_grid as rg
from fetch_puzzle import puzzle_path
from http_fetch import polite_bytes as get

SERIES = "genius"
CATEGORY = "Guardian Genius"
CACHE = downloads.GENIUS
INDEX = CACHE / "index.json"
PDFS = CACHE / "pdf"
ARTICLES = CACHE / "article"
GENERATOR = "tools/genius_puzzles.py"
SITE = "https://www.theguardian.com"
LISTING = SITE + "/crosswords/series/genius?page={}"
#: "/crosswords/2025/apr/07/genius-crossword-no-262", "/crosswords/2014/dec/01/genius-crossword-138",
#: "/crosswords/article/2024/jun/03/genius-crossword-no-252" (252-255 live only under
#: /article/) and "/crosswords/2016/jun/06/genius-no-156" (155, 156, 171, 179).
ARTICLE = re.compile(r'href="(?:https://www\.theguardian\.com)?'
                     r'(/crosswords/(?:article/)?(\d{4})/([a-z]{3})/(\d{2})/genius-(?:crossword-)?(?:no-)?(\d+))"')
#: An article's picture, by the path its original keeps on static.guim.co.uk.
STATIC_IMAGE = re.compile(r'https://i\.guim\.co\.uk/img/static/([^"\s?&]+?\.(?:jpe?g|png|gif))', re.IGNORECASE)
PDF = re.compile(r'https?://(?:uploads|static)\.guim\.co\.uk/[^"\\\s<>&]+?\.pdf', re.IGNORECASE)
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


# ------------------------------------------------------------------ index

def index(log=print):
    """index.json: {number: {url, date, pdf}} of every listed Genius. The
    PDF is the article's uploads.guim.co.uk link that the listing page does
    not also carry (the site footer links a PDF of its own on every page)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    old = json.loads(INDEX.read_text())["puzzles"] if INDEX.exists() else {}
    arts, footer, page = {}, None, 1
    while True:
        body = get(LISTING.format(page)).decode("utf-8", "replace")
        if footer is None:
            footer = set(PDF.findall(body))
        found = {int(m.group(5)): m for m in ARTICLE.finditer(body)}
        new = {n: m for n, m in found.items() if n not in arts}
        if not new:
            break
        arts.update(new)
        page += 1
    out = {}
    for n, m in sorted(arts.items()):
        date = datetime.date(int(m.group(2)), MONTHS[m.group(3)], int(m.group(4))).isoformat()
        row = {"url": SITE + m.group(1), "date": date}
        if str(n) in old and old[str(n)].get("url") == row["url"] and (
                old[str(n)].get("pdf") or have_file("article", n)):
            out[str(n)] = old[str(n)]
            continue
        try:
            body = get(row["url"]).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            row["error"] = e.code
            out[str(n)] = row
            continue
        row.update(pdf_of(n, body, footer))
        out[str(n)] = row
    for n in unlisted(out):
        row = guess(n, out, old, footer)
        if row:
            out[str(n)] = row
    INDEX.write_text(json.dumps({"puzzles": out}, indent=1))
    log(f"indexed {len(out)} Genius articles; {sum(bool(r.get('pdf')) for r in out.values())} link a PDF")
    return out


def pdf_of(n, body, footer):
    """{"pdf": url} of the article's own PDF: its one link, or of several
    the ones naming the number, the last of those ("Genius175v2" over
    "Genius175"); {"pdfs": [...]} when that leaves no choice."""
    pdfs = sorted(set(PDF.findall(body)) - footer)
    named = [u for u in pdfs if re.search(rf"(?<!\d){n}(?!\d)", u.rsplit("/", 1)[-1])]
    if len(pdfs) == 1:
        return {"pdf": pdfs[0]}
    if named:
        return {"pdf": named[-1], "pdfs": pdfs}
    return {"pdf": None, "pdfs": pdfs} if pdfs else {"pdf": None}


def unlisted(rows):
    """Numbers the listing pages skip."""
    have = {int(k) for k in rows}
    return [n for n in range(1, max(have)) if n not in have]


def guess(n, rows, old, footer):
    """The row of a Genius the listing skips, from its URL: one a month, on
    a Monday early in the month its nearest listed neighbour puts it in."""
    if str(n) in old and (old[str(n)].get("pdf") or have_file("article", n)):
        return old[str(n)]
    m = min((int(k) for k in rows), key=lambda k: abs(k - n))
    d = datetime.date.fromisoformat(rows[str(m)]["date"])
    k = d.year * 12 + d.month - 1 + (n - m)
    year, month = divmod(k, 12)
    first = datetime.date(year, month + 1, 1)
    monday = first + datetime.timedelta(days=(7 - first.weekday()) % 7)
    for day in (monday, monday + datetime.timedelta(days=7), monday - datetime.timedelta(days=7)):
        mon = day.strftime("%b").lower()
        for slug in (f"genius-crossword-no-{n}", f"genius-crossword-{n}", f"genius-no-{n}",
                     f"article/{day.year}/{mon}/{day.day:02d}/genius-crossword-no-{n}",
                     f"article/{day.year}/{mon}/{day.day:02d}/genius-crossword-{n}"):
            url = (f"{SITE}/crosswords/{slug}" if slug.startswith("article/")
                   else f"{SITE}/crosswords/{day.year}/{mon}/{day.day:02d}/{slug}")
            try:
                body = get(url).decode("utf-8", "replace")
            except urllib.error.HTTPError:
                continue
            return dict({"url": url, "date": day.isoformat(), "guessed": True},
                        **pdf_of(n, body, footer))
    return None


# ------------------------------------------------------------------ fetch

#: What fetch saved under CACHE, kept in tools/media_manifest.py's SSD
#: manifest so no run stats the media disk per number: {"key": "pdf/<n>"
#: or "article/<n>"}. Built once by `media_manifest.py build genius-files`.
FILES = "genius-files"
_held = set()


def have_file(kind, number):
    """Whether fetch saved `kind` ("pdf" or "article") of Genius `number`."""
    if not _held:
        _held.update(media_manifest.latest(FILES, "key"))
    return f"{kind}/{int(number)}" in _held


def saved(kind, number, path):
    """Note in the manifest that fetch just saved `path`."""
    key = f"{kind}/{int(number)}"
    media_manifest.record(FILES, path, key=key)
    if _held:
        _held.add(key)


def pdf_path(number):
    return PDFS / f"{number}.pdf"


def article_path(number):
    return ARTICLES / f"{number}.html"


def image_paths(number):
    """The pictures fetch_article saved for Genius `number` (article/<n>-<k>.img),
    off the genius-files manifest's image/<n>-<k> rows when ARTICLES is on
    the media disk: no glob of it."""
    if not media_manifest.on_media(ARTICLES):
        return _images_listed(number)
    if not _held:
        _held.update(media_manifest.latest(FILES, "key"))
    pre = f"image/{int(number)}-"
    return sorted(ARTICLES / f"{k[len('image/'):]}.img" for k in _held if k.startswith(pre))


def _images_listed(number):
    """image_paths of an ARTICLES off the media disk (a test's), globbed."""
    return sorted(ARTICLES.glob(f"{number}-*.img"))


def fetch_article(n, row):
    """article/<n>.html and each picture it shows, as n-<k>.img: the article
    of a Genius with no PDF prints the clues, and its grid is one of these."""
    ARTICLES.mkdir(parents=True, exist_ok=True)
    body = get(row["url"])
    for k, path in enumerate(sorted(set(STATIC_IMAGE.findall(body.decode("utf-8", "replace"))))):
        data = get("https://static.guim.co.uk/" + path)
        (ARTICLES / f"{n}-{k}.img").write_bytes(data)
        media_manifest.record(FILES, ARTICLES / f"{n}-{k}.img", key=f"image/{int(n)}-{k}")
        if _held:
            _held.add(f"image/{int(n)}-{k}")
    tmp = article_path(n).with_suffix(".tmp")
    tmp.write_bytes(body)
    tmp.replace(article_path(n))
    saved("article", n, article_path(n))


def fetch(numbers=None, log=print):
    idx = json.loads(INDEX.read_text())["puzzles"]
    PDFS.mkdir(parents=True, exist_ok=True)
    got, failed = 0, []
    for n, row in sorted(idx.items(), key=lambda kv: int(kv[0])):
        if numbers and not numbers[0] <= int(n) <= numbers[1]:
            continue
        if not row.get("pdf"):
            if row.get("error") or have_file("article", n):
                continue
            try:
                fetch_article(n, row)
                got += 1
            except urllib.error.HTTPError as e:
                failed.append((n, e.code))
            continue
        if have_file("pdf", n):
            continue
        try:
            data = get(row["pdf"])
        except urllib.error.HTTPError as e:
            failed.append((n, e.code))
            continue
        if not data.startswith(b"%PDF"):
            failed.append((n, "not a PDF"))
            continue
        tmp = pdf_path(n).with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(pdf_path(n))
        saved("pdf", n, pdf_path(n))
        got += 1
    log(f"fetched {got}; {len(failed)} unreachable {failed[:10]}")
    return got


# ------------------------------------------------------------------ the PDF

#: "Genius No 262 Set by Enigmatist", "Genius   no. 176 seT BY PAuL"; a
#: kerned number ("Genius no. 1 70 Set by puck") joins when the byline follows.
HEADER = re.compile(r"Genius\W{0,4}(?:crossword\W{0,4})?No\s*\.?\s*(\d \d\d?(?=\W{0,6}(?:Set\s+)?by\s)|\d\d \d(?=\W{0,6}(?:Set\s+)?by\s)|\d{1,3})(?:\W{0,6}(?:Set\s+)?by\s+([A-Za-z]+))?", re.IGNORECASE)
#: What the entry form and page furniture leave in the preamble: a byline
#: printed apart from the header, a form's "Traced letter: ___", a link.
FURNITURE = re.compile(r"(?i)\bset by [A-Za-z]+\b|[A-Z][\w ]{0,30}:\s*_{2,}|click here to register\.?|"
                       r"\bs\s+et\s+by\s+(?:[A-Za-z]\s?){3,12}|(?:\b\d{1,2}\s+){7,}\d{1,2}\b\s*$|"
                       r"^\s*across\b|\bG\s?E\s?N\s?I\s?U\s?S\s+(?:No\.?\s*)?\d+")
#: A preamble that says answers change on their way into the grid: the
#: write-up's answers are then the entries, and the clue's answer differs.
ALTERED = re.compile(r"(?i)before (?:entry|being entered|entering)|(?:entry|entered) in the grid|"
                     r"for entry|must be (?:modified|altered|changed|treated)|too (?:long|short) for|"
                     r"not be entered|non-words|entries are all|required entry|\bmodified\b|\bclash")
#: The competition's small print, which is not the preamble. "Sign in to" is
#: its "sign in to theguardian.com", never a clue that opens on those words
#: ("Sign in to live with a Tory?", No 219).
SMALL_PRINT = re.compile(r"(?i)register\s*once|\b(?:deadline|closing date|register\s*once|sign\s*(?:in|on)\s*to\s*(?:the\s*)?g[ua]|"
                         r"online competition|enter the competition|this grid was updated|click here for (?:the )?printable version|valid email address|resubmit your entry|competition (?:closes|not open)|monthly prize|one entry only|alternate winner|privacy policy|terms and conditions|promoter|name or location|eligible|prize draw|entries received|email you|£\d+|(?:one |the )winners?|winners? (?:will|are|must|of the)|personal data|don[’']t respond)\b")
#: A section's heading, as the PDFs case it ("ACross", "DoWN" too).
SECTION_AT = {"across": re.compile(r"\b(?:ACROSS|A[Cc]ross)\b(?=\s*\d)"),
              "down": re.compile(r"\b(?:DOWN|D[Oo][Ww]N|Down)\b(?=\s*\d)")}
#: One clue at the head of the text: its lights ("22,17,3", "20/4", "4 down"),
#: then its words up to the first enumeration (fpp.ENUM_TEXT: "(6;4)",
#: "(4,3) (7)", "(8,4 (5,5))" too), or a stub: "See N" or "[unclued]", which
#: may print its light's count after it ("See 7 (8)"), or a count alone
#: ("1 (6) 2 (6)": a light the puzzle leaves without a clue; one with words
#: after it, "5 (2) What gets...", is a clue opening on a cross-reference).
#: A "See N" stub is the pointer and nothing else (groups.POINTER): what follows
#: it is its count, the next clue's number, a heading or the end. "See 2 if
#: confused about ... (7)" opens the same way and is a clue (nation-3257).
STUB = (r"(?:See\s+\d{1,2}(?:\s*(?:across|down))?(?![\w(])(?=\s*(?:\(|\d|\[|$|(?:across|down)\b))"
        r"|\[unclued\]|\(See (?:special )?instructions\)|See (?:the )?preamble\b|See (?:the )?(?:special )?instructions\b(?!\s*\())")
CLUE_AT = re.compile(
    r"\s*(?P<head>\d{1,2}(?:\s*(?:across|down))?(?:\s*[,/&]\s*\d{1,2}(?:\s*(?:across|down))?)*)"
    rf"(?P<star>\*)?\s+(?P<text>{STUB}(?:\s*{fpp.ENUM_TEXT})?|{fpp.ENUM_TEXT}(?=\s*(?:\d|Down\b|$))|\S.*?{fpp.ENUM_TEXT})",
    re.IGNORECASE)
#: A stub with its count: the stub alone is what the reader keeps.
STUB_COUNTED = re.compile(rf"({STUB})\s*{fpp.ENUM_TEXT}", re.IGNORECASE)


def instructions_unheld(pdf):
    """Whether the page points at instructions it did not give us: no
    preamble was read, yet a clue says "See special instructions" / "See
    preamble" or a light was marked so (`marked`, whose clue is dropped). No
    Guardian article page (No 138 and before) prints its instructions, so such
    a Genius files with `awaitsPreamble` and no annotator is sent it; a
    preamble filed later drops the flag (write_puzzle_file)."""
    return not pdf.get("preamble") and (bool(pdf.get("marked")) or any(
        puzzle_integrity.SEE_PREAMBLE.search(c.get("clue") or "") for c in pdf.get("clues") or []))


#: A clue that is its count alone: "(3)", "(3,5)".
COUNT_ONLY = re.compile(rf"\s*{fpp.ENUM_TEXT}\s*")
UNCLUED_MARK = re.compile(r"(?i)\[unclued\]|\(See (?:special )?instructions\)|See (?:the )?(?:special )?(?:preamble|instructions)")


def flat(raw, kerned=True):
    """The PDF's text as one line: pypdf's per-word and per-line breaks are
    all spaces, a capital kerned off its word ("T earful") rejoined, and a
    word hyphenated over a line break ("oth- erwise") joined when the join is
    a word (fpp.join_lines).

    The kerning rejoin is for PDF text only (`kerned`), and a letter is
    left standing when its rest is a word and the join is not, since a clue
    can print a letter alone: genius-162's "X and Y appears", genius-246's
    "E recently". A rest that is no word ("T urpin", "T orbay") still joins. genius-8's
    "T going west in form of lottery" and "T with a long T wasting" (a T is
    every theme word's stand-in) were filed "Tgoing" and "Twith ... Twasting"
    when the rejoin ran over article text, which has no kerning — its
    spaces are the page's own. "Ton hill" and "Tin 5" there join to words, so
    no lexicon check can tell them apart: article text is never rejoined."""
    t = re.sub(r"[\u200b\u00ad]", "", raw)
    # A PDF's typeset ligatures ("stu\ufb00", "e\ufb00ervescent": genius-205,
    # 169) are letters: the write gate refuses them in clue text.
    t = quotes.unligature(t)
    t = re.sub(r"\s+", " ", t).strip()
    if kerned:
        t = re.sub(r"\b([B-HJ-Z]) ([a-z]{2,})\b",
                   lambda m: m.group(0) if fpp.rank(m.group(2)) is not None
                   and fpp.rank(m.group(1) + m.group(2)) is None else m.group(1) + m.group(2), t)
    return re.sub(r"\b([A-Za-z]+)- ([a-z]+)\b",
                  lambda m: fpp.join_lines(m.group(1) + "-", m.group(2)), t)


SHORT_WORDS = set("a i am an as at be by do go he if in is it me my no of oh on or ox so to up us we".split())
SUFFIXES = set("ed er ers es est ing ings ly".split())


def unsplit(text):
    """text with a word the PDF's justification split ("wo rking", "Spic e",
    "ec centric": No 170) joined: two runs of letters join when the join is a
    word and one of them is not."""
    def word(w):
        w = w.lower()
        return w in SHORT_WORDS if len(w) <= 2 else fpp.rank(w) is not None

    def join(m):
        a, b = m.group(1), m.group(2)
        if len(a) == 1 and a.isupper() and len(b) >= 3 and not word(b):
            return a  # "I ndian": a capital kerned off a name
        if fpp.rank((a + b).lower()) is None or (word(a) and word(b) and b not in SUFFIXES):
            return m.group(0)
        return a
    # The second run is only looked at, so it can still join the next run.
    return re.sub(r"(?<![\w'\u2019])([A-Za-z]+) (?=([a-z]+)\b)", join, text)


#: A clue head inside a run of clues printed without counts: a number after
#: a word's end, before a capital ("... went wrong 9 Outlines ...").
BARE_HEAD = re.compile(r"(?<=[A-Za-z?!'’”)]) (\d{1,2})\*? (?=[A-Z‘“\"'])")


def countless(text, start, end, first, direction):
    """(clues, end) for a run whose clues print no count (No 233's across
    list, its lengths the gimmick's): text[start:end] cut at each bare head
    whose number exceeds the last. The last clue runs to the end of the run,
    or, when prose follows it there ("... instigation of evil All down clues
    are normal."), up to the last capital before the prose's first full stop."""
    run = text[start:end]
    if re.search(fpp.ENUM_TEXT, run):
        return None     # counts printed: a clue the reader misses, not a countless list (No 17's "(*,7)")
    cuts, last = [(0, first)], first
    for m in BARE_HEAD.finditer(run):
        if int(m.group(1)) > last:
            cuts.append((m.start(), int(m.group(1))))
            last = int(m.group(1))
    if len(cuts) < 3:
        return None
    clues = []
    for i, (at, n) in enumerate(cuts):
        to = cuts[i + 1][0] if i + 1 < len(cuts) else len(run)
        body = re.sub(r"^\s*\d{1,2}(\*?)\s*", r"\1", run[at:to]).strip()
        clues.append({"lights": [(n, direction)], "clue": body, "enumeration": None})
    tail, stop = clues[-1]["clue"], len(run)
    full = re.search(r"[.!?](?:\s|$)", tail)
    caps = [m for m in re.finditer(r"\s(?=[A-Z][a-z])", tail[:full.start()])] if full else []
    if caps and len(tail[:caps[-1].start()].split()) >= 2 and len(tail[caps[-1].start():full.start()].split()) >= 3:
        clues[-1]["clue"] = tail[:caps[-1].start()].strip()
        stop = run.rindex(tail) + caps[-1].start()
    return clues, start + stop


def in_order(clues):
    """The clues up to the first whose number does not exceed the one
    before, after mending two misprints that break the order:
    a stray copy of a later clue (No 162 prints 19 down's clue again where
    6 down would be) is dropped, and a number that lost its leading 1 (No
    161's "2" between 8 and 13) is read as the one that fits between its
    neighbours."""
    clues, out, i = list(clues), [], 0
    key = lambda c: (c["lights"][0], c["clue"])
    while i < len(clues):
        c, n = clues[i], clues[i]["lights"][0][0]
        prev = out[-1]["lights"][0][0] if out else 0
        nxt = clues[i + 1]["lights"][0][0] if i + 1 < len(clues) else None
        i += 1
        if c["enumeration"] and nxt is not None and nxt <= n and key(c) in map(key, clues[i:]):
            continue                    # a stray copy: its own place comes later
        if n > prev or (out and n == prev and c["lights"] != out[-1]["lights"]):
            out.append(c)       # "22,17,3 ..." then "22,2,5 ...": No 209's two 22s
        elif n < 10 and nxt is not None and prev < n + 10 < nxt:
            out.append(dict(c, lights=[(n + 10, c["lights"][0][1])] + c["lights"][1:]))
        else:
            break
    return out


def section(text, start, direction):
    """(clues, end) read one after another from text[start:]: clue numbers
    rise (in_order mends a misprint), and the first stretch that is not a
    clue ends the section. A first clue whose words run over more bare clue
    heads ("8 Bit of ... wrong 9 Outlines ...") is a list printed without
    counts, read by countless() up to the next heading."""
    found, pos = [], start
    while True:
        m = CLUE_AT.match(text, pos)
        if not m:
            break
        lights = fpp.heads(m.group("head"), direction)
        if not lights:
            break
        said = m.group("text").strip()
        if not found:
            inner = [int(h.group(1)) for h in BARE_HEAD.finditer(said)]
            rising = [x for i, x in enumerate(inner) if x > lights[0][0] and all(x > y for y in inner[:i])]
            if len(rising) >= 2:
                heading = [h.start() for rx in SECTION_AT.values() for h in rx.finditer(text, m.start("text"))]
                got = countless(text, m.start("head"), min(heading, default=len(text)), lights[0][0], direction)
                if got:
                    return got
        # A last "See 7" with the instructions after it, then the next
        # heading ("26 See 7 Each of the four linked clues ... Down 1 Zip ...
        # (6)", No 238): the run on to the other section's count is no clue's
        # words. The stub is the clue and the prose is left to the preamble.
        reach = m.end()
        pointer = re.match(r"See\s+\d{1,2}(?:\s*(?:across|down))?(?=\s)", said, re.IGNORECASE)
        if pointer and any(rx.search(said, pointer.end()) for rx in SECTION_AT.values()):
            said, reach = pointer.group(0), m.start("text") + pointer.end()
        stub = STUB_COUNTED.fullmatch(said)
        body = (m.group("star") or "") + (stub.group(1) if stub else said)
        e = None if stub else fpp.ENUM.search(body)
        found.append(({"lights": lights, "clue": body,
                       "enumeration": e.group(1).strip() if e else None}, reach))
        pos = reach
        if len(found) > 1 and lights == found[-2][0]["lights"]:
            break
    ends = {id(c): e for c, e in found}
    clues = in_order(c for c, _ in found)
    return clues, (ends[id(clues[-1])] if clues else start)


#: A redacted clue's head, then the next clue's, then its count and the next
#: clue's words, which start in lower case (No 265's "25 26 (4) group of
#: stunted ..." for "25 [redacted] (4)" and "26 [redacted] group of ...").
REDACTED_HEAD = re.compile(rf"(?<![\d,])(\d{{1,2}})\s+(\d{{1,2}})\s+({fpp.ENUM_TEXT})\s+(?=[a-z])")


def unredacted(text):
    """The text with a redacted clue's count put back after its own head:
    "25 26 (4) group of" is "25 (4) 26 group of"."""
    return REDACTED_HEAD.sub(lambda m: f"{m.group(1)} {m.group(3)} {m.group(2)} "
                             if int(m.group(2)) == int(m.group(1)) + 1 else m.group(0), text)


def parse_text(text):
    """{number, setter, clues, preamble} off the flattened text."""
    text = unredacted(text)
    m = HEADER.search(text)
    out = {"number": int(m.group(1).replace(" ", "")) if m else None,
           "setter": m.group(2).title() if m and m.group(2) and (
               m.group(2).isupper() or not m.group(2).istitle()) else (m.group(2) if m else None)}
    if not out["setter"]:
        by = re.search(r"\bSet by ([A-Z][a-z]+)\b", text)
        out["setter"] = by and by.group(1)
    clues, used, ends = [], [], {}
    # Both headings printed together over the clues ("Across Down 1 ..."): the
    # first run is the first heading's, the second the other's (No 202).
    both = re.search(r"\b(ACROSS|A[Cc]ross|DOWN|D[Oo][Ww]N|Down)\s+(ACROSS|A[Cc]ross|DOWN|D[Oo][Ww]N|Down)\b(?=\s*\d)", text)
    if both and both.group(1).lower() != both.group(2).lower():
        first, second = both.group(1).lower(), both.group(2).lower()
        got, end = section(text, both.end(), first)
        more, end2 = section(text, end, second) if got else ([], end)
        if got and more:
            clues, used, ends = got + more, [(both.start(), end2)], {first: end, second: end2}
    paired = bool(ends)
    for direction, rx in SECTION_AT.items():
        if paired:
            break
        for h in rx.finditer(text):
            got, end = section(text, h.end(), direction)
            if got:
                clues += got
                used.append((h.start(), end))
                ends[direction] = end
                break
    # A section whose heading is printed but heads no clue ("Across Down 1
    # ...", or "ACross" above the preamble) is the run that follows the other
    # section, its numbers starting again: No 202 and No 165's layouts.
    for direction, other in (("across", "down"), ("down", "across")):
        if direction not in ends and other in ends and re.search(
                rf"(?i)\b{direction}\b", text):
            got, end = section(text, ends[other], direction)
            if got:
                clues += got
                used.append((ends[other], end))
                ends[direction] = end
    # One heading found and the other's clues stranded elsewhere with no
    # heading the readers know ("across 8 Extremely ..." in small capitals, No
    # 157, or a run that fell into the preamble): the first run of three or
    # more clues outside the spans taken, numbered as the other way, is it.
    if len(ends) == 1:
        missing = "down" if "across" in ends else "across"
        taken = lambda i: any(a <= i < b for a, b in used)
        for m in re.finditer(r"(?<![\d,])\d{1,2}(?:[,/]\d{1,2})* (?=[A-Z\u2018\u201c\"'])", text):
            if taken(m.start()):
                continue
            got, end = section(text, m.start(), missing)
            if len(got) >= 3:
                clues += got
                used.append((m.start(), end))
                ends[missing] = end
                break
    out["clues"] = clues
    rest, at = [], 0
    spans = sorted(used + [(h.start(), h.end()) for h in HEADER.finditer(text)])
    for a, b in spans:
        rest.append(text[at:a])
        at = max(at, b)
    rest.append(text[at:])
    # The labels first, so a heading they hid ("Clues ACross Instructions
    # Eight solutions ...", No 165) is at the start for FURNITURE.
    # Labels are capitalised: an inline (?i) made the whole pattern blind to
    # case, so No 274's "execution of uncovered instructions" lost its word.
    # "Rules and requests" is a phrase no clue prints, so any case of it goes (157: "rules anD requests").
    rest = [re.sub(r"(?i:^\s*Clues\b(?!\s+(?:are|is)\b))|\b(?:Instructions|INSTRUCTIONS|Preamble|PREAMBLE|(?i:rules\s+and\s+requests))\b:?",
                   "", x) for x in rest]
    rest = [FURNITURE.sub("", x) for x in rest]
    sentences = re.split(r"(?<=[.?!])\s+", " ".join(x.strip() for x in rest if x.strip()))
    # Small print run on from an instruction with no full stop between keeps
    # the instruction ("... first letter Competition closes ...").
    cut = [x[:m.start()].strip() if (m := SMALL_PRINT.search(x)) and m.start() > 40 else
           ("" if m else x) for x in sentences]
    keep = [x for x in cut if x and not re.fullmatch(r"(?i)\W*(?:clues|rules and requests)?\W*", x)]
    out["preamble"] = " ".join(keep).strip() or None
    return out


def on_white(image):
    """The image in greys, any transparency laid over white: some PDFs draw
    the grid in the alpha channel of an all-black image."""
    from PIL import Image
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(white, rgba).convert("L")
    return image.convert("L")


def image_grid(pages, clues=()):
    """grid_of_images over every image on the pages."""
    return grid_of_images([im.image for page in pages for im in page.images], clues)


def grid_of_images(images, clues=()):
    """The grid ["..#..", ...] of the largest square image, or None. The
    image is tried cropped to its ink (a margin or frame off the lattice
    shifts every cell) and whole, and the side is the fewest cells n (5 to 27) at which the
    lower-right of every cell, clear of its number, is either white or the
    image's own block shade (black, or the grey some PDFs print); of several
    such sides, the first whose lights are the clue list's, else the one
    whose lights come nearest it."""
    import numpy as np
    best = None
    for im in images:
        a = np.asarray(on_white(im), dtype=np.float32) / 255
        if a.shape[0] < 100 or abs(a.shape[0] - a.shape[1]) > 0.05 * a.shape[0]:
            continue
        if best is None or a.size > best.size:
            best = a
    if best is None:
        return None
    ink = best < 0.9
    ys, xs = np.nonzero(ink.sum(axis=1) > 0.3 * ink.shape[1])[0], np.nonzero(ink.sum(axis=0) > 0.3 * ink.shape[0])[0]
    images = [best[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]] if len(ys) and len(xs) else []
    listed = {l for c in clues for l in c["lights"]}
    first = None
    for a in images + [best]:
        h, w = a.shape
        for n in range(5, 28):
            ph, pw = h / n, w / n
            means = np.array([[float(a[int(y * ph + ph * 0.45):int(y * ph + ph * 0.85),
                                       int(x * pw + pw * 0.45):int(x * pw + pw * 0.85)].mean())
                               for x in range(n)] for y in range(n)])
            block = means.min()
            if block > 0.75:
                continue
            white = means >= 0.85
            dark = np.abs(means - block) <= 0.12
            if (white | dark).all():
                grid = ["".join("." if c else "#" for c in row) for row in white]
                lights = set(rg.light_cells(grid))
                if lights == listed:
                    return grid
                score = len(lights & listed) - len(lights ^ listed)
                if first is None or score > first[0]:
                    first = (score, grid)
    return first and first[1]


def ruled_lines(ink, axis):
    """The centres of the ruled lines across `ink` along `axis` (0: the
    vertical lines' x, 1: the horizontal lines' y): runs of columns (rows)
    more than half inked."""
    full = ink.mean(axis=axis) > 0.5
    lines, start = [], None
    for i, on in enumerate(list(full) + [False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            lines.append((start, i))
            start = None
    return lines


def numbered_grid(images, clues):
    """The bars ["..r.b", ...] of a barred grid whose picture draws every line
    equally thick (No 45: no bar shows, so grid_of_images reads nothing), or
    None: the cells with ink in their top-left corner are the numbered ones,
    numbered row by row; each clue's light runs from its number's cell for its
    printed count, and a bar parts every two neighbours no light runs across.
    Only a grid every cell of which some light covers, whose lights
    (rg.light_cells) are the clue list's, light for light and cell for cell,
    is returned. Every clue must be one light with a count."""
    import numpy as np
    best = None
    for im in images:
        a = np.asarray(on_white(im), dtype=np.float32) / 255
        if min(a.shape) < 100 or abs(a.shape[0] - a.shape[1]) > 0.25 * max(a.shape):
            continue
        if best is None or a.size > best.size:
            best = a
    if best is None or not clues:
        return None
    lengths = {}
    for c in clues:
        if len(c["lights"]) != 1 or not clue_text.count_total(c["enumeration"]):
            return None
        lengths[c["lights"][0]] = clue_text.count_total(c["enumeration"])
    ink = best < 0.5
    xs, ys = ruled_lines(ink, 0), ruled_lines(ink, 1)
    cols, rows = len(xs) - 1, len(ys) - 1
    if not (5 <= cols <= 27 and 5 <= rows <= 27):
        return None
    numbered = []
    for y in range(rows):
        top, bottom = ys[y][1], ys[y + 1][0]
        for x in range(cols):
            left, right = xs[x][1], xs[x + 1][0]
            h, w = bottom - top, right - left
            if h < 8 or w < 8:
                return None
            corner = ink[top + max(1, h // 20):top + int(h * 0.45), left + max(1, w // 20):left + int(w * 0.45)]
            if corner.size and corner.mean() > 0.01:
                numbered.append((y, x))
    lights = {}
    for (n, d), length in lengths.items():
        if not 1 <= n <= len(numbered):
            return None
        y, x = numbered[n - 1]
        cells = [(y, x + i) if d == "across" else (y + i, x) for i in range(length)]
        if cells[-1][0] >= rows or cells[-1][1] >= cols:
            return None
        lights[(n, d)] = cells
    covered = {cell for cells in lights.values() for cell in cells}
    if len(covered) != rows * cols:
        return None
    joined = {(a, b) for cells in lights.values() for a, b in zip(cells, cells[1:])}
    bars = []
    for y in range(rows):
        row = ""
        for x in range(cols):
            r = x + 1 < cols and ((y, x), (y, x + 1)) not in joined
            b = y + 1 < rows and ((y, x), (y + 1, x)) not in joined
            row += "+" if r and b else "r" if r else "b" if b else "."
        bars.append(row)
    got = rg.light_cells(bars)
    if got != lights or sorted({cells[0] for cells in got.values()}) != numbered:
        return None
    return bars


def unstretched(rects):
    """The rectangles with the page's height rescaled until the grid's ruled
    frame is square: some PDFs print the grid stretched (No 157's 285 x 252
    frame, cells 17.6 x 15.6), which read_grid takes for no grid."""
    long = [r for r in rects if min(r[2] - r[0], r[3] - r[1]) < 2 and max(r[2] - r[0], r[3] - r[1]) >= 100]
    wide = [r[2] - r[0] for r in long if r[2] - r[0] > r[3] - r[1]]
    tall = [r[3] - r[1] for r in long if r[3] - r[1] > r[2] - r[0]]
    if len(wide) < 6 or len(tall) < 6:
        return rects
    k = max(wide) / max(tall)
    return [(x0, y0 * k, x1, y1 * k) + tuple(rest) for x0, y0, x1, y1, *rest in rects]


#: A PDF that is one picture of the page, no text in it: where on the picture
#: the clue list is printed, as fractions (x0, y0, x1, y1) of its size, each
#: box read in turn. No 150 prints one column below the grid; No 174 two
#: columns (Across, Down) below it, the instructions beside the grid.
OCR_BOXES = {150: [(0, 0.43, 1, 1)], 174: [(0, 0.48, 0.5, 1), (0.5, 0.48, 1, 1)]}
#: Where the grid is, where it is not the whole picture above the clues (No
#: 174 prints its instructions beside it).
OCR_GRIDS = {174: (0.065, 0.108, 0.495, 0.476)}
#: The clue OCR's readers (ocr_clues.READERS), of two engines: a clue files
#: only when both read it alike.
OCR_READERS = ("en5", "times")
#: The preamble a page leaves off, as its fifteensquared post quotes it.
#: No 150's PDF prints the grid and clues alone; the post opens "The preamble
#: states that: In one way or another 20,9 is missing from each clue."
POST_PREAMBLE = {150: "In one way or another 20,9 is missing from each clue.",
                 # No 174's PDF prints its instructions beside the grid.
                 174: "In each clue the wordplay indicates an extra letter, not required for its solution. "
                      "These extra letters in clue order spell out an instruction as to how a number of "
                      "solutions are to be treated before being entered in the grid."}


def post_clue(post, number, count):
    """The clue the fifteensquared `post` quotes as "number words (count)",
    when that is the one such line of the post, else None."""
    body = (post or {}).get("content") or {}
    body = body.get("rendered", "") if isinstance(body, dict) else body
    # A table row has the number and the clue in cells of their own: block
    # tags break a line, inline ones (a word underlined) do not.
    text = html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"</?(?:span|em|strong|a|u|b|i)\b[^>]*>", "", body)))
    found = {re.sub(r"\s+([,.:;!?])", r"\1", re.sub(r"\s+", " ", m.group(1)).strip())
             for m in re.finditer(rf"(?<![\d,/])\b{number}\s+([A-Z‘“\"'][^\n]{{4,200}}?)\s*"
                                  rf"\({re.escape(count)}\)", text)}
    return found.pop() if len(found) == 1 else None


#: How alike, as letters alone, an OCR reading and the post's quoted clue
#: must be for the post's text to stand (a letter or two in a clue misread).
POST_ALIKE = 0.93


def ocr_page(number, image, post=None):
    """(parse_text's fields, None) off a page picture read by each of
    OCR_READERS over OCR_BOXES[number], or (None, why not). Both readings must
    lay the same clues with the same counts and the same words (a dash or a
    space apart: of two such the longer is kept), and no word may be one OCR
    wrote (ocr_clues.suspect)."""
    import ocr_clues
    image = image.convert("L")
    readings = []
    for which in OCR_READERS:
        parts = []
        for x0, y0, x1, y1 in OCR_BOXES[number]:
            crop = image.crop((int(image.width * x0), int(image.height * y0),
                               int(image.width * x1), int(image.height * y1)))
            parts.append(clue_text.tidy_ocr_clues(
                ocr_clues.lines_of(ocr_clues.read_words(crop, which))).replace("\n", " "))
        readings.append(parse_text(flat(" ".join(parts), kerned=False)))
    first, other = readings[0], {tuple(c["lights"]): c for c in readings[1]["clues"]}
    if not first["clues"] or sorted(tuple(c["lights"]) for c in first["clues"]) != sorted(other):
        return None, "the readers lay different clue lists"
    norm = clue_text.same_text_key
    clues = []
    for c in first["clues"]:
        o = other[tuple(c["lights"])]
        if c["enumeration"] != o["enumeration"]:
            return None, f"{c['lights'][0][0]} {c['lights'][0][1]} counted two ways"
        pick = c if len(c["clue"]) >= len(o["clue"]) else o
        bad = (None if norm(c["clue"]) == norm(o["clue"]) else
               f"{c['lights'][0][0]} {c['lights'][0][1]} read two ways: {c['clue']!r} {o['clue']!r}")
        bad = bad or (ocr_clues.suspect(pick["clue"]) and
                      f"{c['lights'][0][0]} {c['lights'][0][1]}: {ocr_clues.suspect(pick['clue'])[:2]}")
        # The post quotes the clue typed. Where a reading is within a letter or
        # two of it, its text stands (the readers may split over a lost "I",
        # or run two words together on a page set tight); and where the very
        # characters agree, the post's marks and spacing (a lost apostrophe or
        # hyphen), the page's capitals being the reading's.
        quoted = post_clue(post, c["lights"][0][0], c["enumeration"])
        letters = lambda t: "".join(ch for ch in t if ch.isalnum())
        # The reading's own marks must all be the post's (the post may drop one).
        marks = clue_text.mark_counts
        full = f"{quoted} ({c['enumeration']})"
        if quoted and not bad and letters(full) == letters(pick["clue"]) and not marks(pick["clue"]) - marks(full):
            pick = dict(pick, clue=full)
        elif bad:
            if not quoted or max(difflib.SequenceMatcher(None, letters(quoted).lower(), letters(r["clue"]).lower()).ratio()
                                 for r in (c, o)) < POST_ALIKE:
                return None, bad
            pick = dict(c, clue=quoted)
        clues.append(pick)
    # The grid is the picture above the clues (or the box OCR_GRIDS gives).
    x0, y0, x1, y1 = OCR_GRIDS.get(number, (0, 0, 1, min(b[1] for b in OCR_BOXES[number])))
    above = image.crop((int(image.width * x0), int(image.height * y0), int(image.width * x1), int(image.height * y1)))
    return dict(first, clues=clues, preamble=first["preamble"] if first["preamble"] == readings[1]["preamble"]
                else None, number=None, grid=grid_of_images([above], clues)), None


def read_pdf(path, post=None):
    """{number, setter, preamble, clues, grid, kind, text} off a Genius PDF.
    `kind` says where the grid came from: "vector", "image" or None."""
    import logging

    import pypdf
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    reader = pypdf.PdfReader(str(path))
    raw, ops = fpp.ops_of(Path(path).read_bytes())
    raw += "\n" + "\n".join(fpp.glyph_ids_read(pg.extract_text() or "") for pg in reader.pages[1:])
    number = int(Path(path).stem) if Path(path).stem.isdigit() else None
    if not raw.strip() and number in OCR_BOXES:
        out, why = ocr_page(number, reader.pages[0].images[0].image, post)
        raw = "" if why else "ocr"
        out = out or parse_text("")
        out["ocr"] = why or "read"
    else:
        out = parse_text(flat(raw))
    out["preamble"] = out["preamble"] or POST_PREAMBLE.get(number)
    # A light printed "[unclued]" or "(See instructions)" has no clue: it is
    # left out, as an unclued light the clue list skips is.
    out["marked"] = {l for c in out["clues"] if UNCLUED_MARK.fullmatch(c["clue"]) for l in c["lights"]}
    out["clues"] = [c for c in out["clues"] if not UNCLUED_MARK.fullmatch(c["clue"])]
    see_links(out["clues"])
    # A jigsaw whose alphabetical list numbers its clues 1, 2, ... under no
    # Across/Down heading (No 170): those numbers place nothing, so drop them.
    if not out["clues"] and re.search(r"(?i)alphabetical order", out["preamble"] or ""):
        bare = re.sub(r"(?:^|(?<=[).!?]))\s*\d{1,2}\s+(?=[A-Z‘“\"'])", " ", out["preamble"]).strip()
        if unnumbered(bare) >= UNNUMBERED_AT:
            out["preamble"] = unsplit(bare)
    # Clues printed as bullets with no number or count (No 240): an unnumbered list.
    if not out["clues"] and (out["preamble"] or "").count(BULLET) >= UNNUMBERED_AT:
        out["unplaced"], out["preamble"] = bulleted_clues(out["preamble"])
    # No numbered run and the clues all in what is left: an unnumbered list.
    elif not out["clues"] and unnumbered(out["preamble"]) >= UNNUMBERED_AT:
        out["unplaced"], out["preamble"], out["unplaced_down"] = unplaced_clues(out["preamble"], headed=True)
    rects = fpp.filled_rects(ops)
    grid = fpp.read_grid(rects) or fpp.read_grid(unstretched(rects))
    out["kind"] = "vector" if grid else None
    if grid is None and out.get("grid"):
        grid, out["kind"] = out["grid"], "image"
    if grid is None:
        grid = image_grid(reader.pages, out["clues"])
        out["kind"] = "image" if grid else None
    out["grid"] = grid
    out["text"] = bool(raw.strip())
    out["origin"] = ("the Guardian's printable PDF, a picture of the page whose clues two OCR readers read alike"
                     if out.get("ocr") == "read" else "the Guardian's printable PDF")
    if grid:
        turn_links(out["clues"], set(rg.light_cells(grid)))
        paired_counts(out["clues"], rg.light_cells(grid))
    return out


#: Where an article's own text runs: its standfirst, then its body up to
#: the topic links that follow every article.
#: The capture starts past the opening tag's close: from the attribute alone
#: its rest (` class="dcr-47amn7">`) has no "<" for the tag strip to take,
#: and was filed as the preamble of every Genius read off its article page.
ARTICLE_PARTS = re.compile(r'data-gu-name="(?:standfirst|body)"[^>]*>(.*?)(?=<[^<>]*data-gu-name="|Explore more on these topics|</article>)', re.S)


def article_text(body):
    """The article's standfirst and body as one flat line."""
    parts = ARTICLE_PARTS.findall(body)
    t = " ".join(re.sub(r"<script\b.*?</script[^>]*>|<style\b.*?</style[^>]*>", " ", x, flags=re.S | re.I) for x in parts)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"(?i)click here to access the print version|Photograph: \w+", " ", t)
    return flat(t, kerned=False)


def read_article(number):
    """read_pdf's fields off an article page with no PDF: preamble and clues
    from its text, the grid from the largest square picture it shows."""
    from PIL import Image
    body = article_path(number).read_text(encoding="utf-8", errors="replace")
    text = article_text(body)
    out = parse_text(text)
    out["number"] = out["number"] if out["number"] == int(number) else None
    by = re.search(r'"byline":"([^"]+)"', body)
    out["setter"] = out["setter"] or (by and by.group(1))
    out["marked"] = {l for c in out["clues"] if UNCLUED_MARK.fullmatch(c["clue"]) for l in c["lights"]}
    out["clues"] = [c for c in out["clues"] if not UNCLUED_MARK.fullmatch(c["clue"])]
    see_links(out["clues"])
    images = []
    for path in image_paths(number):
        try:
            images.append(Image.open(path))
        except OSError:
            continue
    grid = grid_of_images(images, out["clues"])
    origin = "the Guardian's article page and its grid picture"
    if grid is None:
        # A barred grid drawn with every line alike shows no bar to read:
        # its bars come from the numbered cells and the printed counts.
        grid = numbered_grid(images, out["clues"])
        if grid:
            origin += ", its bars from the numbered cells and each clue's count"
    out.update(grid=grid, kind="image" if grid else None, text=bool(text), article=True,
               origin=origin)
    if grid:
        turn_links(out["clues"], set(rg.light_cells(grid)))
        paired_counts(out["clues"], rg.light_cells(grid))
    return out


PAIR_COUNT = re.compile(r"\(\s*(\d{1,2})\s*;\s*(\d{1,2})\s*\)\s*$")


def paired_counts(clues, lights):
    """A clue for two lights printing "(6;8)" with the lights' own lengths
    (No 173's seven paired across clues: one clue, two answers, one per
    light) counts them like any linked clue, "6,8". The reader keeps only a
    "(a;b)" pair's second count, the entry's, for a clue whose answer the
    preamble alters; here nothing is altered, the counts are the lights'."""
    for c in clues:
        m = PAIR_COUNT.search(c["clue"] or "")
        if m and len(c["lights"]) == 2 and all(l in lights for l in c["lights"]) and \
                tuple(len(lights[l]) for l in c["lights"]) == (int(m.group(1)), int(m.group(2))):
            c["enumeration"] = f"{m.group(1)},{m.group(2)}"


def turn_links(clues, lights):
    """A linked clue's later part the grid has only the other way round, and
    no other clue claims that way, is that way: "22/11/25" with no 11 down."""
    flip = {"across": "down", "down": "across"}
    listed = {l for c in clues for l in c["lights"]}
    for c in clues:
        for i, (n, d) in enumerate(c["lights"][1:], 1):
            if (n, d) not in lights and (n, flip[d]) in lights and (n, flip[d]) not in listed:
                c["lights"][i] = (n, flip[d])
                listed.add((n, flip[d]))


def see_links(clues):
    """A link's later parts take their direction from their own "See N"
    entry: "20/4" heads the Across list, and "4 See 20 Across" in the Down
    list says the 4 is 4 down."""
    seen = {c["lights"][0] for c in clues if c["enumeration"] is None and len(c["lights"]) == 1}
    flip = {"across": "down", "down": "across"}
    # "23 See 26" under a clue headed "26" alone: 26's answer runs on into 23.
    # A number may lead both ways (1 across and 1 down): "13 across See 1"
    # joins the one whose heading already names it, else the one its own
    # way, else the only one; a light another heading already names is
    # taken (No 22's "1,13" and 1 down; No 58's twelve-part 21 across).
    leading = collections.defaultdict(list)
    for c in clues:
        if c["enumeration"]:
            leading[c["lights"][0][0]].append(c)
    linked = {l for c in clues for l in c["lights"][1:]}

    def leader_of(n, stub):
        ways = leading.get(n, [])
        own = [x for x in ways if x["lights"][0][1] == stub[1]]
        return own[0] if len(own) == 1 else (ways[0] if len(ways) == 1 else None)
    for c in clues:
        if c["lights"][0] in linked:
            continue
        m = c["enumeration"] is None and len(c["lights"]) == 1 and re.fullmatch(
            r"See (\d{1,2})(?:\s*(across|down))?", c["clue"], re.IGNORECASE)
        # "See 12 across" names its way: No 162 has a 12 down as well.
        way = m and m.group(2) and m.group(2).lower()
        lead = m and (next((x for x in clues if x["enumeration"] and x["lights"][0] == (int(m.group(1)), way)), None)
                      if way else leader_of(int(m.group(1)), c["lights"][0]))
        # Two clues may start on one light (No 209's 22 across leads
        # "22,17,3" and "22,2,5"): a stub one of them already lists is placed.
        held = bool(m) and any(c["lights"][0][0] in [l[0] for l in x["lights"][1:]] for x in clues
                               if x["enumeration"] and x["lights"][0][0] == int(m.group(1)))
        if lead and not held and c["lights"][0] not in lead["lights"] and not any(
                l[0] == c["lights"][0][0] for l in lead["lights"][1:]):
            lead["lights"].append(c["lights"][0])
    for c in clues:
        for i, (n, d) in enumerate(c["lights"][1:], 1):
            if (n, d) not in seen and (n, flip[d]) in seen:
                c["lights"][i] = (n, flip[d])


# ------------------------------------------------------------------ the blog

NUMBER = re.compile(r"\bGenius\b\D{0,12}?(\d{1,3})\b", re.IGNORECASE)


def blog_posts():
    """{number: post id} of every cached Genius write-up a single post claims,
    off the titles in the posts manifest (tools/media_manifest.py): no post
    is opened here; blog_post opens the one a puzzle is assembled with."""
    cat = fsq.cached_categories()[CATEGORY]
    by, claims = {}, collections.Counter()
    for post_id, row in sorted(media_manifest.posts(fsq.POSTS).items(), key=lambda kv: f"{kv[0]}.json"):
        if cat not in row["categories"]:
            continue
        m = NUMBER.search(html.unescape(row["title"]))
        if m:
            n = int(m.group(1))
            claims[n] += 1
            by[n] = post_id
    return {n: p for n, p in by.items() if claims[n] == 1}


def blog_post(post_id):
    """The cached post `post_id` (blog_posts), or None."""
    if post_id is None:
        return None
    return json.loads((fsq.POSTS / f"{post_id}.json").read_text(encoding="utf-8"))


#: "Guardian Genius 156 / Pasquale", "Genius 81 by Paul", "Guardian Genius 188 – Enigmatist",
#: "Guardian Genius 149, Jack".
POST_SETTER = re.compile(r"Genius\D{0,12}\d{1,3}\s*(?:by|/|–|-|:|,)\s*([A-Z][A-Za-z]+)\s*$")
#: Or the setter, then a dash and the post's own headline: "Guardian Genius
#: 96 / Araucaria – A Masochist's Delight"; or a headline ending ", by Paul";
#: or "Guardian Genius 82, Lavatch: Regression to the mean".
POST_SETTER_HEADED = re.compile(r"Genius\D{0,12}\d{1,3}\s*[/:]\s*([A-Z][a-z]+)\s+[–—-]\s|,\s+by\s+([A-Z][a-z]+)\s*$"
                                r"|Genius\D{0,12}\d{1,3},\s*([A-Z][a-z]+):\s")


#: The post's first words naming the setter: "Lavatch is a setter whose".
POST_BODY_SETTER = re.compile(r"([A-Z][a-z]+)\s+is\s+a\s+setter\b")


#: Setters read by hand where no title or "X is a setter" opening names one:
#: {number: (setter, where it is printed)}.
BYLINES = {
    99: ("Enigmatist", "the body of fifteensquared's post, titled only \"Genius 99\""),
}


def setter_of(number, post):
    """The setter of Genius `number` where the puzzle itself names none: BYLINES', else `post`'s."""
    return BYLINES[number][0] if number in BYLINES else post_setter(post)


def post_setter(post):
    title = html.unescape(post.get("title", {}).get("rendered", "")) if post else ""
    m = POST_SETTER.search(title) or POST_SETTER_HEADED.search(title)
    if m:
        return next((g for g in m.groups() if g), None)
    # An untitled-setter post that opens "Lavatch is a setter whose puzzles ...".
    body = re.sub(r"<[^>]+>", " ", post.get("content", {}).get("rendered", "")) if post else ""
    m = POST_BODY_SETTER.match(html.unescape(body).strip()[:200])
    return m and m.group(1)


#: The hyphens and dashes a post writes an answer's hyphen with.
DASHES = re.compile("[\u2010\u2011\u2012\u2013\u2014]")
#: An answer as a post prints it: capitals, spaces, hyphens, apostrophes.
CAPS = re.compile(r"[A-Z][A-Z '’\-]*[A-Z]")


def blog_answers(rendered, clues):
    """fpp.blog_answers, with any light it misses taken from the first line
    within three of the line opening with its number that is all capitals
    and has as many letters as the enumeration counts ("A PRIORI" for a
    (7))."""
    rendered = DASHES.sub("-", re.sub(r"&#(?:820[89]|821[012]|x201[0-4]);", "-", rendered))
    out = fpp.blog_answers(rendered, clues)
    sections, way = collections.defaultdict(list), None
    for ln in fpp.tftt.lines(rendered):
        h = fpp.ft_puzzles.heading(ln) if ln else None
        if h:
            way = h
        elif way and ln:
            sections[way].append(ln)
    for c in clues:
        light = c["lights"][0]
        if light in out or not c["enumeration"]:
            continue
        want = clue_text.count_total(c["enumeration"])
        sec = sections.get(light[1], [])
        for i, ln in enumerate(sec):
            m = fpp.LIGHT_HEAD.match(ln)
            if not (m and int(m.group(1)) == light[0]):
                continue
            for cand in [fpp.STRIP_HEAD.sub("", ln)] + sec[i + 1:i + 4]:
                cand = cand.strip()
                if CAPS.fullmatch(cand) and len(re.sub(r"[^A-Z]", "", cand)) == want:
                    out[light] = re.sub(r"[^A-Z]", "", cand)
                    break
            if light in out:
                break
    return out


# ------------------------------------------------------------------ join

#: Counts in the text left over from the numbered clues that make it an
#: unnumbered clue list: a preamble prints one at most.
UNNUMBERED_AT = 5


def unnumbered(text):
    """How many clues in text end on a count with no clue number before
    their words: numbered ones left there are another misread (No 157)."""
    parts = re.split(fpp.ENUM_TEXT, text or "")[:-1]
    return sum(not re.match(r"\s*\d", x) for x in parts)


#: The instruction run on before an unnumbered clue in the same stretch of
#: text: whole sentences at least this long, ending on a full stop, where no
#: clue's words would run before its own full stop.
INSTRUCTION_AT = 60


#: A count carrying a note in lower case after it, "(6, split entry)": it
#: ends a clue as a bare count does, the note kept in the clue's words.
COUNT_NOTE = r"\(\s*(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*,\s*[a-z]+(?:\s+[a-z]+)*\s*\)"
#: A clue that only points at another and prints no count, "(ii) See (i)
#: above" (No 274's second half of a split entry): a clue of its own, ending
#: where the next clue's capital starts.
COUNTLESS_POINTER = re.compile(r"(?:\([ivx]+\)\s*)?See\s+(?:\([ivx]+\)|\d{1,2}(?:\s+(?:across|down))?)"
                               r"(?:\s+(?:above|below))?(?=\s+[A-Z\u2018\u201c\"'\u2026])", re.IGNORECASE)
#: The Down heading between an unnumbered list's two runs (No 274: "...
#: drug runners (7) [instructions] Down Improperly imprisons ...").
DOWN_HEADING = re.compile(r"(?:DOWN|Down)\s+(?=[A-Z\u2018\u201c\"'\u2026(])")


def unplaced_clues(text, headed=False):
    """([(clue, count)] in printed order, preamble or None) off text that
    prints its clues with no numbers (No 280: "Clues are listed in
    alphabetical order of their answers ..."). Each clue ends on its count; an
    instruction printed between two clues is the sentences before the second
    clue's start (INSTRUCTION_AT), and what follows the last count is
    instruction too. A count may carry a note ("(6, split entry)",
    COUNT_NOTE); a pointer printing no count ("(ii) See (i) above",
    COUNTLESS_POINTER) is a clue with count None. A Down heading opening a
    clue is no part of it: `headed` adds the index of the first clue under it
    (None if none) as a third item, the across list being the clues before."""
    clues, said, at, down = [], [], 0, None
    for m in re.finditer(f"(?:{fpp.ENUM_TEXT})|{COUNT_NOTE}", text or ""):
        words = text[at:m.start()].strip()
        stop = None
        for s in re.finditer(r"[.!](?=\s+[A-Z\u2018\u201c\"'])", words):
            stop = s.end() if s.end() >= INSTRUCTION_AT else stop
        # A stretch opening in lower case is a sentence's tail, no clue's
        # start: the clue before it was the sentence's head, its count inside
        # the sentence ("One solution (10,9) is not clued but is hinted at by
        # the puzzle as a whole."), the light it counts a blank clue (No 244).
        tail = re.search(r"[.!](?=\s+[A-Z\u2018\u201c\"'])", words) if words[:1].islower() else None
        if tail and clues:
            head, count = clues.pop()
            said.append(f"{head} {words[:tail.end()]}")
            clues.append((f"Unclued ({count})", count))
            words, stop = words[tail.end():].strip(), None
        if stop:
            said.append(words[:stop].strip())
            words = words[stop:].strip()
        if down is None and clues and (h := DOWN_HEADING.match(words)):
            down, words = len(clues), words[h.end():]
        if (p := COUNTLESS_POINTER.match(words)):
            clues.append((p.group(0), None))
            words = words[p.end():].strip()
        count = m.group(1) if m.group(1) else fpp.ENUM.search(m.group(0)).group(1)
        clues.append((f"{words} {m.group(0)}", count))
        at = m.end()
    said.append((text or "")[at:].strip())
    preamble = " ".join(x for x in said if x) or None
    return (clues, preamble, down) if headed else (clues, preamble)


BULLET = "●"


def bulleted_clues(text):
    """([(clue, None)] in printed order, preamble or None) off text printing
    each clue after a bullet with no number or count (No 240). The
    instruction runs on after a clue with no full stop between ("... French
    art All clues are normal ... grid."): an item holding a full stop at least
    INSTRUCTION_AT in is cut at the last capital before that stop, the clue
    keeping two words or more and the instruction three or more."""
    items = (text or "").split(BULLET)
    said, clues = [items[0].strip()], []
    for item in items[1:]:
        item = item.strip()
        full = next((m for m in re.finditer(r"\.(?:\s|$)", item) if m.start() >= INSTRUCTION_AT), None)
        caps = list(re.finditer(r"\s(?=[A-Z][a-z])", item[:full.start()])) if full else []
        cut = next((c.start() for c in reversed(caps) if len(item[:c.start()].split()) >= 2
                    and len(item[c.start():full.start()].split()) >= 3), None)
        if cut is not None:
            said.append(item[cut:].strip())
            item = item[:cut].strip()
        if item:
            clues.append((item, None))
    return clues, " ".join(x for x in said if x) or None


#: Where each clue of a jigsaw goes: light -> the start of its clue as
#: printed in the unnumbered list. The post prints answers by light but not
#: the clues, so the placing is its parses' (No 76: "COATI COAT + 1" is
#: "Carnivore's fur first", "VRAIC RA in VIC" "Boy entertaining one who
#: paints kelp"). Each clue goes once, every unnumbered light takes one, and
#: its count must be its light's length; the post's answers must then cross.
JIGSAW = {
    76: {(5, "across"): "Anti-Shakespearean pig", (9, "across"): "Eat well",
         (10, "across"): "Stout hero", (11, "across"): "Flowers (Latin",
         (13, "across"): "Voice on top", (14, "across"): "Barren function",
         (23, "across"): "Boy entertaining", (25, "across"): "Mother of the nine",
         (26, "across"): "Own up to drug", (27, "across"): "Carnivore",
         (28, "across"): "About this French", (2, "down"): "Radio part",
         (3, "down"): "Land of salts", (5, "down"): "Profit on drinks",
         (6, "down"): "Straight flier", (7, "down"): "Without a bit of feeling",
         (15, "down"): "Little letters", (17, "down"): "Model way",
         (18, "down"): "Cupboard", (19, "down"): "Art in tears",
         (21, "down"): "To wit unknown", (22, "down"): "Draw a distinction",
         (24, "down"): "I hold Communist"},
    # Each entry the post prints fits one light only, against the numbered
    # answers' letters: CAUSATION is the only nine with A second and T sixth.
    250: {(1, "down"): "Sound of shower", (5, "down"): "Heading away from Quantico",
          (6, "down"): "Split smoothed over", (8, "across"): "Lugs around",
          (11, "across"): "Booty call", (12, "across"): "Sanded steel peg",
          (17, "across"): "One announces credit", (20, "across"): "Sacking bishop",
          (21, "down"): "Taunt fool", (23, "down"): "Set within new design",
          (26, "across"): "For ever and ever", (27, "across"): "Branch I"},
}


#: A puzzle the Guardian re-posted years late, so its URL carries the re-post date:
#: the day its article page datePublished gives instead.
DATED = {2: "2003-07-30"}  # url 2016/feb/04/genius-crossword-2; page published 2003-07-30

#: A Genius printed with no instructions at all, as its fifteensquared post
#: says: No 188 ("There are no special instructions for this one ... just a
#: plain puzzle"), No 151 (identical across pairs; post names no preamble and
#: the page and PDF print none).
NO_PREAMBLE = {151, 188}

#: A Genius the schema cannot hold yet, and why: assemble() reports it so
#: rather than as the reader's first complaint about it.
SCHEMA_GAP = {}

#: Why a Genius is in no free source: tools/coverage.py's ("guardian", key)
#: causes, so these leave its none/no-source bucket. In 2007 the Genius was for
#: subscribers (a capture of guardian.co.uk/crossword/genius redirects to
#: /subscribe). fifteensquared's Genius posts start at No 44; those to No 114
#: print answers and wordplay, not clues. From No 118 many quote every clue:
#: tools/genius_posts.py files those.
LOST_CAUSES = {
    "not-on-guardian": "the Guardian's Genius series never posted it (its dated URL 404s) "
                       "and no archive or blog holds a free copy: only a print copy files it",
    "counts-only": "the Guardian's article prints only the counts, the clues having been on "
                   "a picture it no longer serves; no archive or blog holds them",
    "headings-only": "the Guardian's article prints only the Across and Down headings and the "
                     "grid picture, the clues having been on a picture it no longer serves; no "
                     "archive or blog holds them",
    "not-migrated": "the Guardian never migrated it to an article page (not on the series "
                    "listing or its date pages, no /article/ or genius-no-N URL; Wayback has no "
                    "capture): its fifteensquared post prints answers, not clues, so only a print copy files it",
    "wrong-page": "the Guardian's article for it prints the clues of No 118 (and the last five of its own), and "
                  "its fifteensquared post prints answers, not clues: only a print copy files it",
}
#: Checked 2026-10-12 on theguardian.com, fifteensquared and web.archive.org
#: (whose captures of these 403'd or 503'd: re-check it when it answers).
LOST = {6: "not-on-guardian", 20: "not-on-guardian", 33: "not-on-guardian",
        52: "not-on-guardian", 54: "not-on-guardian", 56: "not-on-guardian",
        9: "counts-only", 21: "counts-only", 32: "counts-only",
        64: "headings-only", 72: "headings-only",
        # Checked 2026-10-13: series date pages, /article/ and genius-no-N slugs, Wayback.
        68: "not-migrated", 86: "not-migrated", 113: "not-migrated",
        # Checked 2026-12-26 against both posts.
        114: "wrong-page"}


def printed_order(puzzle, clues):
    """Each linked clue's group in the order its heading prints its lights
    ("22,17,3": IVOR HUGH JEGO), its separators placed again over that order:
    build() groups the "See N" lights by number, 3 down before 17 down."""
    import puzzle_io
    by_id = {groups.entry_id(e): e for e in puzzle["entries"]}
    for c in clues:
        ids = [f"{n}-{d}" for n, d in c["lights"]]
        lead = by_id.get(ids[0])
        if (not c["enumeration"] or lead is None or lead.get("group") == ids
                or sorted(lead.get("group") or []) != sorted(ids)):
            continue
        lead["group"] = ids
        for eid, seps in zip(ids, puzzle_io.separators(c["enumeration"], [by_id[i]["length"] for i in ids])):
            by_id[eid]["clue"].pop("separators", None)
            if seps:
                by_id[eid]["clue"]["separators"] = seps
    return puzzle


#: A preamble saying the unnumbered lists run in the grid's number order.
NORMAL_ORDER = re.compile(r"(?i)\bclues\b[^.]*?\b(?:in|follow)\s+(?:the\s+)?(?:normal|numerical|usual|grid)\s+order")
#: How many fits of one list in_number_order weighs before giving up.
ORDER_FITS_AT = 20000


def _order_fits(counts, lengths):
    """Every way to put clues of these counts (None: any) on lights of these
    lengths, keeping both orders, with the fewest counts that are not their
    light's length: (mismatches, [tuple of light indices per fit]), or
    (mismatches, None) past ORDER_FITS_AT fits."""
    m, n = len(counts), len(lengths)
    if m > n:
        return None, []
    miss = lambda i, j: int(counts[i] is not None and counts[i] != lengths[j])
    # best[i][j]: fewest mismatches placing clues i.. on lights j..
    inf = float("inf")
    best = [[inf] * (n + 1) for _ in range(m + 1)]
    for j in range(n + 1):
        best[m][j] = 0
    for i in range(m - 1, -1, -1):
        for j in range(n - 1, -1, -1):
            best[i][j] = min(best[i][j + 1], miss(i, j) + best[i + 1][j + 1])
    fits = []

    def walk(i, j, got):
        if len(fits) > ORDER_FITS_AT:
            return
        if i == m:
            fits.append(tuple(got))
            return
        for k in range(j, n - (m - i) + 1):
            if miss(i, k) + best[i + 1][k + 1] == best[i][j] and best[i][k] == best[i][j]:
                walk(i + 1, k + 1, got + [k])
    walk(0, 0, [])
    return best[0][0], (None if len(fits) > ORDER_FITS_AT else fits)


def in_number_order(pdf):
    """None once the unnumbered clues (pdf["unplaced"], the across list then
    the down list from pdf["unplaced_down"]) sit on the grid's lights in number
    order, else why not. Lights left over are unclued (pdf["unclued"]); a
    count differing from its light's length is kept as printed
    (pdf["loose"]); a clue printing no count takes its light's length as a
    stand-in, withheld again once filed (pdf["withheld"]).

    Where lengths alone allow more than one fit, the fewest counts off their
    light's length come first, then the unclued lights crossing each other
    most: lights a list skips are an extra block of the grid (No 274's
    top-right "extra puzzle", three across and three down, each crossing
    each). A tie past that is refused. Unless the preamble says the lists
    are in number order (NORMAL_ORDER), only an exact fit is taken: every
    light clued, every count its light's length."""
    clues, down, grid = pdf.get("unplaced") or [], pdf.get("unplaced_down"), pdf.get("grid")
    if not grid:
        return "no grid read"
    if not down:
        return "no Down heading parts the unnumbered list"
    lights = rg.light_cells(grid)
    ordered = bool(NORMAL_ORDER.search(pdf.get("preamble") or ""))
    runs = {"across": clues[:down], "down": clues[down:]}
    options, misses = {}, 0
    for d, run in runs.items():
        keys = sorted((k for k in lights if k[1] == d), key=lambda k: k[0])
        counts = [clue_text.count_total(c) if c else None for _, c in run]
        miss, fits = _order_fits(counts, [len(lights[k]) for k in keys])
        if miss is None:
            return f"{len(run)} {d} clues for {len(keys)} lights"
        if fits is None:
            return f"more than {ORDER_FITS_AT} ways to put the {d} clues on the lights"
        options[d] = [(keys, f) for f in fits]
        misses += miss
    if not ordered and (misses or any(len(runs[d]) != len(options[d][0][0]) for d in runs)
                        or any(c is None for _, c in clues)):
        return "the lists are not said to be in number order, and they do not fit it exactly"
    cells = {k: set(v) for k, v in lights.items()}

    def left(keys, fit):
        return [k for i, k in enumerate(keys) if i not in set(fit)]
    scored = []
    for ak, af in options["across"]:
        a_left = left(ak, af)
        for dk, df in options["down"]:
            d_left = left(dk, df)
            score = sum(bool(cells[x] & cells[y]) for x in a_left for y in d_left)
            scored.append((score, (ak, af), (dk, df)))
            if len(scored) > ORDER_FITS_AT:
                return f"more than {ORDER_FITS_AT} ways to put the clues on the lights"
    top = max(s for s, _, _ in scored)
    tops = [x for x in scored if x[0] == top]
    if len(tops) > 1:
        return f"{len(tops)} fits of the lists on the lights tie"
    placed, unclued, withheld, loose = [], [], [], False
    for keys, fit in tops[0][1:]:
        run = runs[keys[0][1]]
        unclued += left(keys, fit)
        for (text, count), i in zip(run, fit):
            light = keys[i]
            c = {"lights": [light], "clue": text, "enumeration": count}
            if count is None:
                c["enumeration"] = str(len(lights[light]))
                withheld.append(c)
            elif clue_text.count_total(count) != len(lights[light]):
                loose = True
            placed.append(c)
    if len(unclued) > MOST_UNCLUED:
        return f"{len(unclued)} lights left unclued: more than a Genius leaves"
    pdf["clues"] = sorted(placed, key=lambda c: (c["lights"][0][1] != "across", c["lights"][0][0]))
    pdf["unclued"], pdf["withheld"], pdf["loose"] = sorted(unclued, key=lambda k: (k[1] != "across", k[0])), withheld, loose
    return None


def place_jigsaw(number, pdf):
    """None once JIGSAW's placing has moved the unnumbered clues out of the
    preamble onto their lights, else why not."""
    table = JIGSAW.get(number)
    if not table or pdf["grid"] is None:
        return "no placing for its clues"
    pre, lights = pdf["preamble"], rg.light_cells(pdf["grid"])
    starts = {l: pre.find(t) for l, t in table.items()}
    if min(starts.values()) < 0 or len(set(starts.values())) != len(starts):
        return "a placed clue is not in the unnumbered list"
    listed = {l for c in pdf["clues"] for l in c["lights"]}
    if set(table) != set(lights) - listed:
        return "the placing does not cover the unnumbered lights"
    order = sorted(table, key=starts.get)
    ends = [starts[l] for l in order[1:]] + [len(pre)]
    after = ""
    for light, end in zip(order, ends):
        # A clue runs to its count; what follows the last is the preamble's
        # rest (No 250 prints its instructions under the list).
        m = re.search(fpp.ENUM_TEXT, pre[starts[light]:end])
        if not m or (end < len(pre) and pre[starts[light] + m.end():end].strip()):
            return f"{light[0]} {light[1]}'s clue does not end on one count"
        text = pre[starts[light]:starts[light] + m.end()].strip()
        after = pre[starts[light] + m.end():end] if end == len(pre) else after
        count = m.group(0).strip("() ")
        # An answer altered on entry (ALTERED_BY) counts the answer, not the
        # light: assemble_altered's crossings check that one.
        if number not in ALTERED_BY and clue_text.count_total(count) != len(lights[light]):
            return f"{light[0]} {light[1]}'s count is not its length"
        pdf["clues"].append({"lights": [light], "clue": text, "enumeration": count})
        pdf.setdefault("placed", {})[light] = text
    pdf["preamble"] = " ".join(x for x in (pre[:min(starts.values())].strip(), after.strip()) if x) or None
    pdf["clues"].sort(key=lambda c: (c["lights"][0][1] != "across", c["lights"][0][0]))
    pdf["jigsaw"] = True
    return None


def assemble(number, pdf, post, date, url):
    """(puzzle, None) or (None, (class, why not))."""
    if not pdf["text"]:
        return None, ("PDF has no text", "")
    if pdf["number"] not in (None, number):
        return None, ("PDF is another puzzle", f"PDF says No {pdf['number']}")
    pdf["setter"] = pdf["setter"] or setter_of(number, post)
    if number in SCHEMA_GAP:
        return None, SCHEMA_GAP[number]
    if not pdf["clues"]:
        if pdf.get("unplaced"):
            # Across and down lists printed without numbers but in number
            # order (No 274): the clues go on the lights in turn. Lights left
            # over, a count off its light or a clue with none make it a
            # special, filed unsolved for the nightly solve.
            # A post's answers go in on the grid the preamble's blacking makes
            # (BLACKED); with none, or none read, it files unsolved as printed.
            printed = pdf["grid"]
            if post is not None and number in BLACKED and printed:
                pdf["grid"] = blacked_grid(printed, BLACKED[number])
                if pdf["grid"] is None:
                    return None, ("grid unread", "a square the preamble blacks is a block already")
            why = in_number_order(pdf)
            if why and pdf["grid"] is not printed:
                pdf["grid"] = printed
                why = in_number_order(pdf)
            if why:
                return None, (HELD_JIGSAW, f"{len(pdf['unplaced'])} clues printed without numbers; "
                                           f"in number order: {why}")
            if pdf["unclued"] or pdf["loose"] or pdf["withheld"]:
                if not pdf["preamble"]:
                    return None, ("preamble unread", "")
                if post is not None:
                    return assemble_placed(number, pdf, post, date, url)
                return unsolved(number, pdf, date, url, withheld=pdf["withheld"],
                                unclued=pdf["unclued"], loose=pdf["loose"])
        else:
            return None, ("clue list unread", "")
    # Clues printed with no number (No 76: "Solutions to the remaining clues
    # have their indicated place", then an alphabetical list) fall out of the
    # numbered runs into the preamble. Their lights are the solver's to find,
    # and a post that prints answers only cannot place them.
    if unnumbered(pdf["preamble"]) >= UNNUMBERED_AT:
        why = place_jigsaw(number, pdf)
        if why:
            return None, ("clue list unnumbered (jigsaw)", why)
    if pdf["grid"] is None:
        return None, ("grid unread", "")
    # Clues that print no count and are no "See N" stub (No 233's across
    # clues, whose answers move in the grid) take their light's length for
    # the numbering check and keep no enumeration when filed.
    lights = rg.light_cells(pdf["grid"])
    withheld = [c for c in pdf["clues"] if c["enumeration"] is None and len(c["lights"]) == 1
                and not groups.is_pointer(c["clue"], counted=True) and c["lights"][0] in lights]
    for c in withheld:
        c["enumeration"] = str(len(lights[c["lights"][0]]))
    why = fpp.grid_matches(pdf["grid"], pdf["clues"], misprinted(number))
    if why:
        if "no enumeration" in why:
            return None, ("enumerations withheld", why)
        if "enumeration disagrees" in why:
            return None, ("enumeration is not the entry's length", why)
        lights = set(rg.light_cells(pdf["grid"]))
        listed = {l for c in pdf["clues"] for l in c["lights"]}
        if listed < lights:
            return None, ("lights left unclued", why)
        return None, ("grid numbering differs from clue list", why)
    # An article page (No 135 and before) prints no preamble in its text: what
    # the puzzle says is on the grid picture alone, which is not OCRed. Its
    # clues and grid are read all the same, and it files with no preamble.
    if not pdf["preamble"] and not pdf.get("article") and number not in NO_PREAMBLE:
        return None, ("preamble unread", "")
    # A light printed with a count and no words takes no answer from the post's
    # clue-by-clue read: unsolved files it with a blank clue.
    if any(COUNT_ONLY.fullmatch(c["clue"] or "") for c in pdf["clues"]):
        return None, ("lights left unclued", "a light prints only its count")
    # Only the clues are mandatory: with no post the puzzle files unsolved,
    # its grid and clues as printed, and the nightly backfill solves it
    # (whatever the preamble does to the entries).
    if post is None:
        return unsolved(number, pdf, date, url, withheld)
    if withheld:
        return None, ("enumerations withheld", "answers read by count, and these clues print none")
    if pdf["preamble"] and ALTERED.search(pdf["preamble"]):
        return None, ("preamble alters entries (needs an alteration per answer)", "")
    if post is None:
        return None, ("no fifteensquared post", "")
    answers = fpp.shared_answers(post["content"]["rendered"], pdf["clues"], blog_answers)
    shared = fpp.split_shared_leaders(pdf, answers)
    entries = fpp.entries_of(pdf, answers, pdf["grid"])
    if entries is None or not all(whole for _, whole in shared):
        missing = [c["lights"][0] for c in pdf["clues"]
                   if c["enumeration"] and c["lights"][0] not in answers]
        missing += [c["lights"][0] for c, whole in shared if not whole]
        return None, ("a light's answer not read off the post", f"{len(missing)} missing, {missing[:3]}")
    rec = {"post_id": f"fifteensquared-{post['id']}", "link": post.get("link"),
           "date": post["date"][:10], "series": CATEGORY, "number": number,
           "setter": pdf["setter"], "entries": entries}
    row = {"grid": pdf["grid"], "number": number, "how": pdf["origin"]}
    puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, pdf["setter"], pairs=True)
    if why:
        if why == "answers disagree with the grid":
            return None, ("answers cross wrongly (entries altered)", why)
        return None, (why, "")
    printed_order(puzzle, pdf["clues"])
    groups.join_shared(puzzle, shared)
    if pdf["preamble"]:
        puzzle["preamble"] = pdf["preamble"]
    if pdf.get("jigsaw"):
        puzzle["cluesUnplaced"] = True
    puzzle["source"] = {"url": url, "gridOrigin": "published"}
    puzzle["solutions"]["check"] = (
        f"grid and clues read from {pdf['origin']}, its numbering matching "
        "the clue list; every fifteensquared answer written into it with each crossing agreeing")
    return puzzle, None


#: assemble()'s class for a puzzle that prints every clue without a number:
#: file() holds it clues-only (hold_jigsaw) and the nightly solve answers it.
HELD_JIGSAW = "held clues-only (unnumbered jigsaw)"


def hold_jigsaw(number, pdf, date, url):
    """(clues_only record, problems) for a Genius printing every clue with no
    number (pdf["unplaced"]): the record promote_jigsaw files once solved."""
    import clues_only
    meta = {"id": series_meta.puzzle_id(SERIES, number), "number": number, "series": SERIES,
            "name": f"Guardian genius crossword No {number}", "setter": pdf["setter"],
            "date": date.isoformat(), "source": {"url": url}}
    record, problems = clues_only.from_jigsaw(meta, pdf["unplaced"], pdf["preamble"], GENERATOR)
    if not pdf["grid"]:
        problems.append("no grid read off the PDF: a Genius jigsaw is filed on the grid it prints")
    else:
        record["dimensions"] = {"cols": len(pdf["grid"][0]), "rows": len(pdf["grid"])}
    return record, problems


#: A preamble that lets an answer go in with more than one letter to a cell
#: ("even if this means more than one letter per cell"), not one that only
#: forbids it ("no more than one letter per cell").
SHARED_CELLS = re.compile(r"(?<!no )(?<!not )\bmore than one letter (?:per|in (?:a|one|each|some)) (?:cell|square|light)",
                          re.IGNORECASE)


def promote_jigsaw(record, answers, grid=None):
    """(puzzle, problems): a held Genius jigsaw filed unsolved on the grid
    its PDF prints (`grid`, else read off the PDF again), each light given the
    clue whose answer fills it (jigsaw_fit.fit_grid). puzzle["_parts"] maps
    each entry id to (clue index, letters), as clues_only._jigsaw_build's does."""
    import jigsaw_fit
    number = record["number"]
    if grid is None and have_file("pdf", number):
        grid = read_pdf(pdf_path(number))["grid"]
    if grid is None:
        return None, [f"no grid read off {pdf_path(number)}"]
    lights, given = record["clues"]["unplaced"], answers.get("unplaced") or []
    if len(given) != len(lights):
        return None, [f"{len(given)} answers for {len(lights)} jigsaw clues"]
    shared_cells = bool(SHARED_CELLS.search(record.get("preamble") or ""))
    # With no rule for letters sharing a cell, answers too many for the
    # lights' cells may run into each other along a light (No 267).
    placed, why = jigsaw_fit.fit_grid(given, grid, squeeze=shared_cells, share=not shared_cells)
    if why:
        return None, [why]
    # Answers sharing a light: each light is filed on its first answer and
    # the rest added after (_split_shared_lights), numbered at their own starts.
    whole = {(x, y, d): n for x, y, n, d in jigsaw_fit.slots(grid)}
    sharing = [p for p in placed if whole.get((p[3], p[4], p[5])) != len(p[2])]
    taken = {p[0] for p in placed}
    if sharing:
        placed = [p for p in placed if (p[3], p[4], p[5]) in whole]
    # An answer taking no light is entered off the grid (the preamble says
    # where), filed only when its length is exactly its clue's count.
    off = [n for n in range(len(given)) if n not in taken]
    wrong = [f"{given[n]} ({lights[n].get('length')})" for n in off
             if len(given[n]) != lights[n].get("length")]
    if wrong:
        return None, [(f"{len(wrong)} answers that take no light of the printed grid do not "
                       f"match their clue's count: {', '.join(wrong)}")]
    if sharing:
        # Filed first on the grid's own numbering, renumbered once split.
        numbers = {(cs[0][1], cs[0][0]): n for (n, _), cs in rg.light_cells(grid).items()}
    else:
        starts = sorted({(x, y) for _, _, _, x, y, _ in placed}, key=lambda c: (c[1], c[0]))
        numbers = {c: k for k, c in enumerate(starts, 1)}
    # A linked answer (longer than any light) fills two lights: one clue
    # heads both, as a printed linked clue does, its count the whole answer's.
    ends = {n: (numbers[(x, y)], d) for n, part, _, x, y, d in placed if part == 1}
    # A jigsaw printing no counts (No 240) takes its answer's length as a
    # stand-in count for build(), withheld again once filed.
    clues, parts, withheld = [], {}, []
    for n, part, letters, x, y, d in placed:
        light = (numbers[(x, y)], d)
        parts[groups.entry_id({"number": light[0], "direction": d})] = (n, letters)
        if part == 1:
            continue
        c = lights[n]["clue"]
        if not c.get("enumeration"):
            withheld.append({"lights": [light]})
        clues.append({"lights": [light] + ([ends[n]] if n in ends else []),
                      "enumeration": c.get("enumeration") or str(len(given[n])),
                      "clue": (f"({c['enumeration']})" if c["text"] == "Unclued" else f"{c['text']} ({c['enumeration']})")
                      if c.get("enumeration") else c["text"]})
    clues.sort(key=lambda c: (c["lights"][0][1] != "across", c["lights"][0][0]))
    pdf = {"clues": clues, "grid": grid, "setter": record.get("setter"),
           "preamble": record.get("preamble"), "origin": "the Guardian's printable PDF"}
    puzzle, why = unsolved(number, pdf, datetime.date.fromisoformat(record["date"]),
                           record["source"]["url"], withheld=withheld, loose=shared_cells or bool(sharing))
    if why:
        return None, [f"{why[0]}: {why[1]}"]
    if sharing:
        later = [p for p in sharing if (p[3], p[4], p[5]) not in whole]
        parts = _split_shared_lights(puzzle, placed, later, parts, lights)
    puzzle["cluesUnplaced"] = True
    if off:
        puzzle["offGrid"] = [{"clue": lights[n]["clue"]} for n in off]
        parts.update({cid: (n, given[n]) for (cid, _), n in zip(groups.off_grid(puzzle), off)})
    puzzle["_parts"] = parts
    return puzzle, []


def _split_shared_lights(puzzle, placed, later, parts, lights):
    """A jigsaw whose answers run into each other along a light
    (jigsaw_fit.fit_shared): `puzzle` was filed with each light holding its
    first answer (`placed`) at the light's length; each such entry is cut to
    its answer's length and the answers after it (`later`) added as entries
    of their own, then every entry is numbered at its own first cell, row by
    row, as the grid prints a number on each square an entry starts in.
    Marks the puzzle `sharedLights`. Returns `parts` keyed by the new ids."""
    import puzzle_io
    first = {(x, y, d): (n, letters) for n, _, letters, x, y, d in placed}

    def clue_of(n, length):
        c = lights[n]["clue"]
        enum = c.get("enumeration")
        clue = {"text": c["text"]}
        if enum:
            clue["enumeration"] = enum
            seps = puzzle_io.separators(enum, [length])
            if seps and seps[0]:
                clue["separators"] = seps[0]
        return clue

    old_ids = {}
    for e in puzzle["entries"]:
        key = (e["position"]["x"], e["position"]["y"], e["direction"])
        old_ids[id(e)] = groups.entry_id(e)
        n, letters = first[key]
        if e["length"] != len(letters):
            e["length"] = len(letters)
            e["clue"] = {**clue_of(n, len(letters)),
                         **{k: v for k, v in e["clue"].items() if k not in ("text", "enumeration", "separators")}}
    by_old = {old_ids[id(e)]: e for e in puzzle["entries"]}
    owner = {id(by_old[eid]): v for eid, v in parts.items() if eid in by_old}
    for n, _, letters, x, y, d in later:
        e = {"number": None, "direction": d, "position": {"x": x, "y": y},
             "length": len(letters), "clue": clue_of(n, len(letters))}
        puzzle["entries"].append(e)
        owner[id(e)] = (n, letters)
    starts = sorted({(e["position"]["x"], e["position"]["y"]) for e in puzzle["entries"]},
                    key=lambda c: (c[1], c[0]))
    numbers = {c: k for k, c in enumerate(starts, 1)}
    for e in puzzle["entries"]:
        e["number"] = numbers[(e["position"]["x"], e["position"]["y"])]
    puzzle["entries"].sort(key=lambda e: (e["direction"] != "across", e["number"]))
    puzzle["sharedLights"] = True
    return {groups.entry_id(e): owner[id(e)] for e in puzzle["entries"]}


#: Lights whose printed count the paper got short, filed with the count as
#: printed. No 60's article page prints "8, 5 across Rochdale cries ... (6)"
#: and "20, 25 Here's rosy gore, ruining Trigger's saddle (3)": GRACIE FIELDS
#: and ROY ROGERS, each counted only as far as its first light, while its
#: other linked clues (1,27,10 (6,12); 34,15 (6,5)) count them all. Filed,
#: the count fits its own light, which puzzle_integrity.check_length accepts
#: for a linked head, so no PUBLISHED_WRONG row is needed there.
MISPRINTED = {
    60: {(8, "down"): "GRACIE FIELDS (6,6) over 8 down + 5 across, printed (6)",
         (20, "down"): "ROY ROGERS (3,6) over 20 down + 25 down, printed (3)"},
}


def misprinted(number):
    """The lights of `number` whose printed count MISPRINTED says is short."""
    return set(MISPRINTED.get(number, {}))


def unsolved(number, pdf, date, url, withheld=(), unclued=(), loose=False):
    """(puzzle, None) or (None, why not): the grid and clues with no answers.
    `unclued`: lights filed with a blank clue (unclued_lights says which).
    `loose`: an unlinked clue's count may differ from its light, kept as
    printed (the answer's count, the entry altered by the preamble's rule)."""
    # No post and a page that names nobody: "no source names a setter" is the
    # recorded state (series.py unbylinedUnsolved), so the puzzle files without one.
    # A light printed with its count and no words ("19 (3)") is one the setter
    # leaves unclued: a blank clue keeping the count. More than a Genius
    # leaves is a list whose words were on a picture (LOST counts-only).
    counted = [c for c in pdf["clues"] if COUNT_ONLY.fullmatch(c["clue"] or "")]
    if len(counted) > MOST_UNCLUED:
        return None, (f"{len(counted)} clues print only a count", "unsolved")
    for c in counted:
        c["clue"] = f"Unclued ({c['enumeration']})"
    shared = fpp.split_shared_leaders(pdf, None)
    entries = fpp.entries_of(pdf, None, pdf["grid"])
    lights = rg.light_cells(pdf["grid"])
    # build() wants words and a count on every light; the blank goes in after.
    entries += [{"number": n, "direction": d, "answer": None, "clue": "Unclued",
                 "enumeration": str(len(lights[(n, d)]))} for n, d in unclued]
    puzzle, why = filing.unsolved(SERIES, CATEGORY, number, pdf, entries, date, url, pairs=True, loose_counts=loose)
    if why:
        return None, (why, "unsolved")
    blank = set(unclued)
    for e in puzzle["entries"]:
        if (e["number"], e["direction"]) in blank:
            e["clue"] = {"missing": True}
    blank_counted = {c["lights"][0] for c in counted}
    for e in puzzle["entries"]:
        if (e["number"], e["direction"]) in blank_counted:
            e["clue"] = {"missing": True, **{k: e["clue"][k] for k in ("enumeration", "separators")
                                            if k in e["clue"]}}
    printed_order(puzzle, pdf["clues"])
    groups.join_shared(puzzle, shared)
    # The stand-in counts of clues that print none come off again.
    held = {c["lights"][0] for c in withheld}
    for e in puzzle["entries"]:
        if (e["number"], e["direction"]) in held:
            e["clue"].pop("enumeration", None)
    return puzzle, None


# ------------------------------------------------------------------ altered entries

#: What each preamble's rule makes of an answer, applied by code: the
#: entries the answer may go in as besides itself.
RULE_OPS = {
    "reversed": lambda w: {w[::-1]},
    "vowels removed": lambda w: {re.sub("[AEIOU]", "", w)},
    "a letter dropped": lambda w: {w[:i] + w[i + 1:] for i in range(len(w))},
    "a letter dropped or added": lambda w: {w[:i] + w[i + 1:] for i in range(len(w))},
    "a letter dropped wherever it occurs": lambda w: {w.replace(c, "") for c in set(w)},
    "Caesar-shifted": lambda w: {"".join(chr((ord(c) - 65 + k) % 26 + 65) for c in w) for k in range(1, 26)},
}
#: Rules that go both ways: the entry is the answer made by the rule, or
#: the answer is the entry made by it (a letter added is one dropped back).
TWO_WAY = {"a letter dropped or added"}
#: Each Genius whose preamble alters answers in a way code can check: the
#: rule (RULE_OPS) code applies to make entries the post may not print, or
#: None, and the alteration ops its entries may take. An entry differing
#: from its answer any other way, or in a puzzle not listed, files nothing.
ALTERED_BY = {
    154: ("reversed", {"reversal"}),          # "entered in one of two ways"
    181: ("a letter dropped", {"deletion"}),  # "one letter too long for the grid"
    196: ("a letter dropped", {"deletion"}),  # "a letter removed before entry"
    197: ("vowels removed", {"deletion"}),    # "ll vwls hv bn rmvd frm bth cls nd sltns"
    210: ("Caesar-shifted", {"substitution"}),  # the preamble enciphered so; PATH as ALES
    216: (None, {"anagram"}),                 # downs "treated" by the acrosses: letters sorted
    220: (None, {"substitution"}),            # Morse code's dots and dashes swapped
    221: ("a letter dropped or added", {"deletion", "insertion"}),  # 8 a letter long, 8 a letter short
    222: (None, {"substitution"}),            # acrosses entered as homophones
    226: (None, {"substitution"}),            # "one single-letter change"
    239: ("a letter dropped", {"deletion"}),  # "entered without this letter"
    248: (None, {"move"}),                    # acrosses rotated: DEMOTE as EMOTED
    263: ("a letter dropped wherever it occurs", {"deletion"}),
    250: (None, {"insertion"}),                # a pair of letters put in twelve jigsaw answers
}
#: A post naming an entry apart from the answer: "entered as EMOTED".
NAMED_ENTRY = re.compile(r"(?i:entered as|entry(?: is)?:?|enter(?:ing)?|becomes?|giving|gives|"
                         r"→|->|=>|>)\s*[‘'\"(]?([A-Z]+(?:[ '’\-][A-Z]+)*)(?![a-z])")
#: The capitals a post line opens with, its number stripped.
#: A one-letter word carries on only into more capitals: "CATCH A COLD",
#: not "EXTREMISM I think".
HEADLINE = re.compile(r"\s*[‘'\"]?([A-Z]+(?:[ '’\-](?:[A-Z]{2,}|[A-Z](?=[ '’\-][A-Z])))*)(?![a-z])")
#: The same with letters bracketed off, "HOOT(NANNY)", "[BORIS] GODUNOV".
# Each repeat starts with a separator, an opening bracket, or follows a closing
# bracket, so a run of capitals has only one way to split (no ReDoS).
BRACKETED = re.compile(r"\s*([\[(]?[A-Z]+(?:[\])][A-Z]+)*[\])]?(?:(?:[ '’\-]?[\[(]|[ '’\-])[A-Z]+(?:[\])][A-Z]+)*[\])]?)*)(?![a-z])")


def windows(rendered, clues):
    """{first light: [post lines]}: each clue's lines, from the one opening
    with its number to the next clue's, walked as fpp.blog_answers walks them."""
    sections, way = collections.defaultdict(list), None
    for ln in fpp.tftt.lines(rendered):
        h = fpp.ft_puzzles.heading(ln) if ln else None
        if h:
            way = h
        elif way and ln:
            sections[way].append(ln)
    out = {}
    for direction in ("across", "down"):
        sec = sections.get(direction, [])
        mine = [c for c in clues if c["lights"][0][1] == direction and c["enumeration"]]
        starts, pos = [], 0
        for c in mine:
            at = next((i for i in range(pos, len(sec))
                       if (m := fpp.LIGHT_HEAD.match(sec[i])) and int(m.group(1)) == c["lights"][0][0]), None)
            starts.append(at)
            if at is not None:
                pos = at + 1
        for i, (c, at) in enumerate(zip(mine, starts)):
            if at is not None:
                end = next((s for s in starts[i + 1:] if s is not None), len(sec))
                out[c["lights"][0]] = [fpp.STRIP_HEAD.sub("", sec[at])] + sec[at + 1:end]
    return out


def sources(lines, answer):
    """The words the post prints for a clue, in order: the answer its
    enumeration reads, the capitals each line opens with (bracketed letters
    kept and dropped), and those it names as an entry."""
    words = [answer] if answer else []
    for ln in lines:
        m = HEADLINE.match(ln)
        if m:
            words.append(letters(m.group(1)))
        b = BRACKETED.match(ln)
        if b and re.search(r"[\[(]", b.group(1)):
            words += [letters(b.group(1)), letters(re.sub(r"[\[(][A-Z]+[\])]", "", b.group(1)))]
        words += [letters(x) for x in NAMED_ENTRY.findall(ln)]
    return list(dict.fromkeys(w for w in words if len(w) > 1))


def candidates(words, rule):
    """Every entry the post's words allow: each word, and what the
    preamble's rule makes of it."""
    out = set(words)
    if rule:
        out |= {v for w in words for v in RULE_OPS[rule](w) if v}
    return out


def unique_fill(slots, limit=2):
    """[{key: word}] of up to `limit` ways to give each slot one of its words
    with every shared square agreeing. slots: {key: (cells, {word})}."""
    found, at = [], {}

    def go(left, chosen):
        if len(found) >= limit:
            return
        if not left:
            found.append(dict(chosen))
            return
        def fits(k):
            cells, words = slots[k]
            return [w for w in words if all(at.get(c, ch) == ch for c, ch in zip(cells, w))]
        k = min(left, key=lambda k: len(fits(k)))
        cells, _ = slots[k]
        for w in fits(k):
            put = list(dict.fromkeys(c for c in cells if c not in at))
            for c, ch in zip(cells, w):
                at.setdefault(c, ch)
            chosen[k] = w
            go(left - {k}, chosen)
            del chosen[k]
            for c in put:
                del at[c]

    go(set(slots), {})
    return found


def replacement_steps(before, after):
    """[deletion, insertion] turning `before` into `after` by cutting out one
    run of letters and putting another in its place (a unit of length swapped
    for another), or None. The run cut is the shortest that does it; the
    letters left between the two steps (`gives`) must be the only choice of
    them, else the steps would be a guess."""
    n = len(before)
    for cut in range(1, n):
        mids = {before[:i] + before[i + cut:] for i in range(n - cut + 1)}
        mids = {m for m in mids if m and len(m) < len(after)
                and any(after[:t] + after[t + len(after) - len(m):] == m
                        for t in range(len(m) + 1))}
        if mids:
            if len(mids) > 1:
                return None
            return [{"op": "deletion", "gives": next(iter(mids))}, {"op": "insertion"}]
    return None


def steps_for(before, after, allowed, replace=False, whole=False, ops=None):
    """The one alteration step of an op the preamble allows that turns
    `before` into `after`, or None. With `replace` (the preamble says the
    wordplay builds the entry, preamble_grants BUILDS_ENTRY, or puts other letters
    for part of the answer, REPLACED_PART) and deletion and insertion both
    allowed, a replaced run of letters is a deletion then an insertion when no
    single step fits. `ops` is the puzzle's own reading of them (puzzle_integrity.alteration_ops)."""
    # The plain `respelling` relates any two words: only a puzzle's own reading can tell one.
    allowed = set(allowed) if ops else set(allowed) - {"respelling"}
    ops = ops or puzzle_integrity.ALTERATION_OPS
    # Two words of one length sharing few places are two words, not a word with letters changed (DEPART, ARRIVE).
    if whole and len(before) == len(after) and 2 * sum(a == b for a, b in zip(before, after)) < len(before) \
            and sorted(before) != sorted(after) and ops["replacement"](before, after):
        return [{"op": "replacement"}]
    # The dictionary's way to say the word comes first: MIS'HIT is not MISHIT with a letter put in.
    for op in ("respelling", "halving", "encipher", "noteName", "inBase", "morse", "turnedOver", "indexMark", "symbol", "numeral", "letterValue", "reversal", "move", "anagram", "translation", "deletion", "insertion",
               "substitution"):
        if op in allowed and ops[op](before, after):
            return [{"op": op}]
    if replace and {"deletion", "insertion"} <= set(allowed):
        steps = replacement_steps(before, after)
        # Where the preamble allows either, a letter or two in common is chance, not a part kept.
        if steps and not (whole and 2 * len(steps[0]["gives"]) < len(before)):
            return steps
    # `whole`: the preamble puts another whole word in the answer's place (puzzle_integrity.replaces_word),
    # the last resort when no letters relate the two.
    if whole and before != after and ops["replacement"](before, after):
        return [{"op": "replacement"}]
    return None


def assemble_altered(number, pdf, post, date, url):
    """(puzzle, None) or (None, why not) for a Genius whose entries are not
    all its answers: each light's entry is one the post prints for it or the
    preamble's rule (ALTERED_BY) makes of its answer, and the grid takes exactly one
    choice of them with every crossing agreeing. An entry not its answer
    carries the answer as `alteration.from`."""
    # An article page printing no preamble (assemble) may still take the
    # post's words where its layout hides them from blog_answers, but with no
    # rule to read, every entry must be a word the post prints for it.
    if post is None or not (pdf["preamble"] or pdf.get("article")):
        return None, "no post or no preamble"
    preamble = pdf["preamble"] or ""
    lights = rg.light_cells(pdf["grid"])
    clued = [c for c in pdf["clues"] if c["enumeration"]]
    # A numbered light the clue list leaves out is unclued: it takes a word
    # the post prints beside its number, else its crossings' letters.
    unclued, why = unclued_lights(pdf)
    if why:
        return None, why
    clued = sorted(clued + [{"lights": [l], "enumeration": str(len(lights[l])), "clue": None}
                            for l in unclued], key=lambda c: (c["lights"][0][1], c["lights"][0][0]))
    rendered = DASHES.sub("-", re.sub(r"&#(?:820[89]|821[012]|x201[0-4]);", "-", post["content"]["rendered"]))
    answers, wins = blog_answers(rendered, pdf["clues"]), windows(rendered, clued)
    rule, ops = ALTERED_BY.get(number, (None, set()))
    slots, said = {}, {}
    for c in clued:
        first = c["lights"][0]
        cells = [cell for l in c["lights"] for cell in lights[l]]
        said[first] = sources(wins.get(first, []), answers.get(first))
        if first in pdf.get("placed", {}):
            said[first] = placed_words(rendered, pdf["placed"][first]) or said[first]
        words = {w for w in candidates(said[first], rule) if len(w) == len(cells)}
        given = UNCLUED_LETTERS.get(number, {}).get(first)
        if first in unclued and given:
            said[first], words = [given], {given}
            if words:
                slots[first] = (cells, words)
            continue
        if not words:
            return None, f"no entry the post or rule gives fits {first[0]} {first[1]}"
        slots[first] = (cells, words)
    # Of the fills whose crossings all agree, the one taking fewest words
    # the rule made rather than the post printed; a tie files nothing.
    fills = unique_fill(slots, limit=50)
    made = [sum(w not in said[k] for k, w in f.items()) for f in fills]
    best = [f for f, m in zip(fills, made) if m == min(made, default=0)]
    if len(best) != 1 or len(fills) == 50:
        return None, f"{len(best) or 'no'} fills of the post's entries agree at every crossing"
    fill = best[0]
    at = {cell: ch for k, w in fill.items() for cell, ch in zip(slots[k][0], w)}
    for l in unclued:
        if l not in fill:
            if not all(cell in at for cell in lights[l]):
                return None, f"unclued {l[0]} {l[1]}: the post prints no entry and crossings leave a square open"
            fill[l] = "".join(at[cell] for cell in lights[l])
            said[l] = [fill[l]]
    # The answer: where the preamble's rule is code's, the first word the
    # post prints that the rule turns into the entry, else the entry itself;
    # otherwise the first word printed that is the entry or that an op the
    # preamble allows turns into it.
    altered = {}
    for k, w in fill.items():
        if rule:
            frm = next((x for x in said[k] if x != w and steps_for(x, w, ops) and (
                w in RULE_OPS[rule](x) or (rule in TWO_WAY and x in RULE_OPS[rule](w)))),
                w if w in said[k] else None)
        else:
            frm = next((x for x in said[k] if x == w or steps_for(x, w, ops)), None)
        if frm is None:
            return None, f"{k[0]} {k[1]}: no {'/'.join(sorted(ops)) or 'alteration the preamble allows'} turns what the post prints ({', '.join(said[k][:3])}) into {w}"
        if frm != w:
            altered[k] = frm
    if altered and not preamble:
        return None, "an entry is not its answer, and no preamble printed says how"
    if not altered and ALTERED.search(preamble):
        return None, "the post prints entries alone: no answer before its alteration"
    entries = fpp.entries_of(pdf, {k: w for k, w in fill.items() if k not in unclued}, pdf["grid"])
    entries += [{"number": n, "direction": d, "answer": fill[(n, d)], "clue": "Unclued",
                 "enumeration": str(len(fill[(n, d)]))} for n, d in unclued]
    rec = {"post_id": f"fifteensquared-{post['id']}", "link": post.get("link"),
           "date": post["date"][:10], "series": CATEGORY, "number": number,
           "setter": pdf["setter"], "entries": entries}
    row = {"grid": pdf["grid"], "number": number, "how": pdf["origin"]}
    puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, pdf["setter"], pairs=True)
    if why:
        return None, why
    by = {(e["number"], e["direction"]): e for e in puzzle["entries"]}
    for k in unclued:
        by[k]["clue"] = {"missing": True}
    for k, frm in altered.items():
        if len(next(c for c in clued if c["lights"][0] == k)["lights"]) > 1:
            return None, f"{k[0]} {k[1]} is a linked answer entered altered"
        by[k]["alteration"] = {"from": frm, "steps": steps_for(frm, fill[k], ops)}
        # A count printed for the answer, not the entry (No 250's HALE (4)
        # entered HANDLE), stays as printed: it may count either word.
        printed = next(c for c in clued if c["lights"][0] == k)["enumeration"]
        if printed and printed.isdigit() and int(printed) == len(frm) != len(fill[k]):
            by[k]["clue"]["enumeration"] = printed
            by[k]["clue"].pop("separators", None)
    if preamble:
        puzzle["preamble"] = preamble
    if pdf.get("jigsaw"):
        puzzle["cluesUnplaced"] = True
    puzzle["source"] = {"url": url, "gridOrigin": "published"}
    puzzle["solutions"]["check"] = (
        f"grid and clues read from {pdf['origin']}, its numbering matching the "
        "clue list; each light's entry one fifteensquared prints for it"
        + (f" or the preamble's rule ({rule}) makes of its answer" if rule else "")
        + ", the only choice of them whose crossings all agree; an entry not its answer "
          "carries the answer as its alteration's `from`")
    return puzzle, None


#: Squares ((x, y), 0-based) a Genius's preamble has the solver black out
#: before the answers go in (No 274: "BLACK THREE SQUARES" spelt by its
#: lettered answers). They join the extra block of the grid to the rest, so
#: the answers shorter than their printed light (APE, DAD in a five-square
#: run) and the extra puzzle's 7-square light for a five-letter answer all
#: fit the grid as blacked. assemble_placed files that grid and refuses
#: unless it makes every count exact.
BLACKED = {274: ((9, 1), (9, 3), (14, 5))}
#: The answers of lights the setter leaves unclued and the post gives only as
#: pairs beside the clue answers that stand for them, "SNAKE - COBRA": each
#: (clue answer, light answer), in the order of the unclued lights (across
#: by number, then down). The post must print each pair, and the crossings
#: must agree (No 274: the 5x5 extra puzzle, whose unchecked letters spell
#: the preamble's LEAKY REASONS).
ROUND_TWO = {
    274: (("SNAKE", "COBRA"), ("YESES", "OKAYS"), ("REAPS", "EARNS"),
          ("OUTBYE", "CLOSE"), ("BLEATER", "BAAER"), ("DONKEYS", "ASSES")),
}
POST_ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.S)
POST_CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.S)
#: The first clue of a split entry and the pointer at it: "(i) & (ii) Cleans
#: round ... (6, split entry)" and "(ii) See (i) above (3)".
SPLIT_LEAD = re.compile(r"\(i\)\s*(?:&|and)\s*\(ii\)")
SPLIT_TAIL = re.compile(r"\(ii\)\s*See\s*\(i\)", re.I)
#: The count's note, "(6, split entry)": the group of lights says so.
SPLIT_NOTE = re.compile(r",\s*split entry\)\s*$")


def _plain(html_text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html_text))).strip()


def clue_key(text):
    """A clue's letters and digits, for matching the paper's words to the post's."""
    return re.sub(r"[^a-z0-9]", "", html.unescape(text or "").lower())


def table_answers(rendered, clues):
    """{first light: answer} for clues whose lights the post's table does not
    number (its Clue No column prints "*"): each row's solution is read by
    its clue's words, brackets taken out ("DAD(OES)" is DADOES)."""
    rows = {}
    for tr in POST_ROW.findall(rendered):
        cells = POST_CELL.findall(tr)
        if len(cells) != 3:
            continue
        letters = re.sub(r"[^A-Z]", "", _plain(cells[1]))
        key = clue_key(_plain(cells[2].split("</p>")[0]))
        if letters and key:
            rows.setdefault(key, letters)
    out = {}
    for c in clues:
        got = c["enumeration"] and rows.get(clue_key(c["clue"]))
        if got:
            out[c["lights"][0]] = got
    return out


def link_split_entry(pdf):
    """Join a split entry's pointer clue ("(ii) See (i) above") to its lead's
    lights, so the lead's whole answer is shared out by the lights' lengths.
    None, or why it cannot be done."""
    leads = [c for c in pdf["clues"] if SPLIT_LEAD.search(c["clue"])]
    tails = [c for c in pdf["clues"] if SPLIT_TAIL.match(c["clue"])]
    if len(leads) != len(tails):
        return f"{len(leads)} split leads for {len(tails)} pointers"
    lights = rg.light_cells(pdf["grid"])
    for lead, tail in zip(leads, tails):
        lead["lights"] = lead["lights"] + tail["lights"]
        lead["clue"] = SPLIT_NOTE.sub(")", lead["clue"])
        if clue_text.count_total(lead["enumeration"]) != sum(len(lights[l]) for l in lead["lights"]):
            return f"{lead['lights'][0][0]} {lead['lights'][0][1]}: its count is not its lights' squares"
        pdf["clues"] = [c for c in pdf["clues"] if c is not tail]
        pdf["withheld"] = [c for c in pdf["withheld"] if c is not tail]
    return None


def assemble_placed(number, pdf, post, date, url):
    """(puzzle, None) or (None, (class, why not)) for a Genius whose clues
    print with no numbers (in_number_order put them on the lights) and whose
    post lists the answers in a table with no numbers either: each light's
    answer is the post's row for its clue. Lights left unclued take their
    answer from ROUND_TWO; the grid is the one BLACKED makes, filed as that."""
    fail = "a light's answer not read off the post"
    if not pdf["preamble"]:
        return None, ("preamble unread", "")
    rendered = DASHES.sub("-", post["content"]["rendered"])
    answers = table_answers(rendered, pdf["clues"])
    why = link_split_entry(pdf)
    if why:
        return None, (fail, why)
    lights = rg.light_cells(pdf["grid"])
    unfound = [c["lights"][0] for c in pdf["clues"] if c["enumeration"] and c["lights"][0] not in answers]
    if unfound:
        return None, (fail, f"{len(unfound)} clues have no row in the post's table, {unfound[:3]}")
    if any(c["enumeration"] and clue_text.count_total(c["enumeration"]) != sum(len(lights[l]) for l in c["lights"])
           for c in pdf["clues"]):
        return None, (fail, "a clue's count is not its lights' length")
    unclued = pdf["unclued"]
    extra = {}
    if unclued:
        pairs = ROUND_TWO.get(number)
        text = DASHES.sub("-", _plain(rendered))
        if not pairs or len(pairs) != len(unclued):
            return None, (fail, f"{len(unclued)} unclued lights and no answers for them")
        for light, (stand, word) in zip(unclued, pairs):
            if (f"{stand} - {word}" not in text or stand not in answers.values()
                    or len(word) != len(lights[light])):
                return None, (fail, f"{stand} - {word} is not the post's pair for {light[0]} {light[1]}")
            extra[light] = word
    entries = fpp.entries_of(pdf, answers, pdf["grid"])
    if entries is None:
        return None, (fail, "an answer is not its lights' length")
    entries += [{"number": n, "direction": d, "answer": extra[(n, d)], "clue": "Unclued",
                 "enumeration": str(len(extra[(n, d)]))} for n, d in unclued]
    rec = {"post_id": f"fifteensquared-{post['id']}", "link": post.get("link"),
           "date": post["date"][:10], "series": CATEGORY, "number": number,
           "setter": pdf["setter"], "entries": entries}
    row = {"grid": pdf["grid"], "number": number, "how": pdf["origin"]}
    puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, pdf["setter"], pairs=True)
    if why:
        return None, ("answers cross wrongly (entries altered)" if why == "answers disagree with the grid"
                      else fail, why)
    by = {(e["number"], e["direction"]): e for e in puzzle["entries"]}
    for k in unclued:
        by[k]["clue"] = {"missing": True}
    printed_order(puzzle, pdf["clues"])
    puzzle["preamble"] = pdf["preamble"]
    puzzle["source"] = {"url": url, "gridOrigin": "published"}
    blacked = BLACKED.get(number)
    puzzle["solutions"]["check"] = (
        f"grid and clues read from {pdf['origin']}; the clues print with no numbers and are put on the "
        "lights in number order; each answer is the fifteensquared table's row for its clue"
        + (f", the grid as the preamble's instruction blacks squares {', '.join(f'({x},{y})' for x, y in blacked)} "
           "(0-based x, y)" if blacked else "")
        + (", the unclued lights' answers the post's pairs for the clues that stand for them, "
           "every crossing agreeing" if unclued else ""))
    return puzzle, None


def blacked_grid(grid, cells):
    """`grid` with the squares (x, y) blocked, or None when one is blocked already."""
    rows = [list(r) for r in grid]
    for x, y in cells:
        if rows[y][x] == "#":
            return None
        rows[y][x] = "#"
    return ["".join(r) for r in rows]


#: A preamble saying some lights have no clue.
UNCLUED_SAID =re.compile(r"(?i)\bunclued|not clued|no clues?\b|without (?:a )?clues?")


def unclued_lights(pdf):
    """(the grid's lights the clue list leaves out, None), or (None, why not)
    when that is a misread rather than the setter's: a listed light the grid
    lacks, more unclued lights than a Genius leaves, or unclued lights that
    neither the preamble nor the clue list declares.

    The clue list itself may say a light has no clue, printing "See
    preamble" or "[unclued]" in its place (No 165's eight theme lights):
    that is the setter's word as much as the preamble's, once the preamble
    it points to is read. An article page never holds the preamble (No
    112's "See special instructions" points to a megaclue printed beside
    the grid), so there the clue list's marks are the setter's word alone."""
    preamble = pdf["preamble"] or ""
    lights = rg.light_cells(pdf["grid"])
    listed = {l for c in pdf["clues"] for l in c["lights"]}
    if not listed <= set(lights):
        return None, "lights and clue list differ"
    unclued = [l for l in lights if l not in listed]
    # A "See N" whose leader was marked unclued ("3,18 (See special
    # instructions)", No 46) is left standing with nothing to join: entries_of
    # skips it, so its light is as unclued as the leader's.
    joined = {l for c in pdf["clues"] if len(c["lights"]) > 1 for l in c["lights"]}
    unclued += [c["lights"][0] for c in pdf["clues"] if c["enumeration"] is None and len(c["lights"]) == 1
                and groups.is_pointer(c["clue"], counted=True) and c["lights"][0] not in joined
                and c["lights"][0] in pdf.get("marked", ())]
    declared = (bool(preamble) or bool(pdf.get("article"))) and set(unclued) <= pdf.get("marked", set())
    if unclued and not declared and not UNCLUED_SAID.search(preamble):
        return None, f"{len(unclued)} lights unclued, and the preamble says none is"
    if len(unclued) > MOST_UNCLUED:
        return None, f"{len(unclued)} lights unclued: more than a preamble leaves, so the clue list is misread"
    # A light's clue run into the preamble ("... 27 Disinfectant: reduced
    # lye (5) 28 Marks ...", No 265) is a clue the reader missed, not one
    # the setter left out.
    for n, d in unclued:
        if re.search(rf"(?<![\d,])\b{n}\s+[A-Z‘“\"'][^()]{{3,}}\(\d", preamble):
            return None, f"{n} {d}'s clue is in the preamble: the clue list is misread"
    return unclued, None


def unsolved_special(number, pdf, date, url):
    """(puzzle, None) or (None, why not) for a Genius whose grid read is sound
    but whose clue list does not cover it light for light, filed unsolved on
    that grid: a light the setter leaves unclued (unclued_lights) files with a
    blank clue, and a count that is the answer's while the entry the
    preamble's rule makes of it fills a light of another length is kept as
    printed, the light's length being the entry's. Every other light must
    match the clue list, so a grid or clue list read wrong is still refused.
    An article page holds no preamble (it is on the grid picture), so such a
    puzzle files awaiting it."""
    if pdf["grid"] is None:
        return None, "no grid read"
    unclued, why = unclued_lights(pdf)
    if why:
        return None, why
    lights = rg.light_cells(pdf["grid"])
    for c in pdf["clues"]:
        if c["enumeration"] is None and not groups.is_pointer(c["clue"], counted=True):
            return None, f"{c['lights'][0][0]} {c['lights'][0][1]} has no enumeration"
    loose = any(c["enumeration"] and clue_text.count_total(c["enumeration"])
                != sum(len(lights[l]) for l in c["lights"]) for c in pdf["clues"])
    if (loose or unclued) and not (pdf["preamble"] or pdf.get("article")):
        return None, "the clue list does not cover the grid, and no preamble printed says why"
    puzzle, why = unsolved(number, pdf, date, url, unclued=unclued, loose=loose)
    if why:
        return None, f"{why[0]} ({why[1]})"
    if not puzzle.get("preamble"):
        puzzle["awaitsPreamble"] = True
    return puzzle, None


def placed_words(rendered, clue):
    """A jigsaw clue's words off the post row printing it, which numbers no
    light: "SA CAUTION / CAU SA TION Heading away ..." gives the answer
    before the slash and the entry after it, CAUTION and CAUSATION."""
    text = DASHES.sub("-", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", rendered))))
    at = text.find(DASHES.sub("-", clue)[:20])
    if at < 0:
        return []
    row = text[max(text.rfind(" - ", 0, at), at - 80) + 1:at].split("/")
    out = [re.findall(r"[A-Z]{2,}", row[0])[-1:], ["".join(re.findall(r"[A-Z]+", row[-1]))]]
    return [w for ws in out for w in ws if w]


#: The most unclued lights a Genius leaves; more says the clue list was misread.
MOST_UNCLUED = 10
#: Unclued lights whose letters the post gives only as a quotation and the path
#: it takes, written out per light. No 112: Groucho Marx's "I never forget a
#: face, but in your case I'll be glad to make an exception", from square 26
#: clockwise round the edge (up 8, along 1, down 9, back along 26), then up 22.
#: The crossings must still agree with every clued answer.
UNCLUED_LETTERS = {
    112: {(1, "across"): "ACEBUTINYOURC", (8, "down"): "FATEGROFREVEN",
          (9, "down"): "ASEILLBEGLADT", (26, "across"): "IPECXENAEKAMO",
          (22, "down"): "NOITP"},
}
#: The classes assemble() leaves that the altered-entry path may file.
ALTERABLE = {"preamble alters entries (needs an alteration per answer)",
             "answers cross wrongly (entries altered)", "enumeration is not the entry's length",
             "a light's answer not read off the post", "lights left unclued",
             "grid numbering differs from clue list"}
#: The classes left after the grid matched the clue list, when only the
#: post's answers fail to go in (an early post printing them in a layout the
#: reader misses, or entries the preamble alters some way code cannot check).
#: Only the clues are mandatory, so such a puzzle files unsolved, as one with
#: no post does, and the nightly backfill solves it.
UNSOLVED_FALLBACK = {"a light's answer not read off the post",
                     "answers cross wrongly (entries altered)",
                     "preamble alters entries (needs an alteration per answer)"}


def hold(number, pdf, date, url, write):
    """file()'s (class, why) for an unnumbered jigsaw: held clues-only in
    clues_only/ when `write` and its record passes, refused otherwise."""
    import clues_only
    record, problems = hold_jigsaw(number, pdf, date, url)
    if not problems and write:
        try:
            return HELD_JIGSAW, str(clues_only.write(record))
        except puzzle_integrity.RefusedWrite as e:
            problems = [str(e)]
    if problems:
        return "clue list unnumbered (jigsaw), not held", "; ".join(problems)[:200]
    return HELD_JIGSAW, "not written (--dry-run)"


#: The classes whose grid may be read right though the clue list does not
#: cover it light for light: unsolved_special files them unsolved on it once
#: the post's answers fail to go in; what it refuses is held clues-only.
SPECIAL_UNSOLVED = {"enumeration is not the entry's length", "lights left unclued"}
#: The classes left when the grid read does not take the clue list: its
#: entries altered by a rule the preamble states (an article's preamble is on
#: its grid picture, not read), a light left unclued, or no grid read at all.
#: Only the clues are mandatory, so the list is held clues-only (hold_clues).
GRID_MISFIT = {"enumeration is not the entry's length", "lights left unclued",
               "grid numbering differs from clue list", "grid unread"}
HELD_CLUES = "held clues-only (grid does not take the clue list)"


def promote_numbered(record, answers):
    """(puzzle, problems): a Genius held by hold_clues filed unsolved on the
    one grid its answers cross in (clues_only.derive_grid), numbered by that
    grid. An altered puzzle's plain answers cross in no grid, so it stays held;
    one answered with its entries (Letters Latent) files with each clue's
    count as printed, the full answer's (build's loose_counts)."""
    import clues_only
    grid, rec, row, problems = clues_only.unsolved_rows(record, answers, "the grid its answers cross in")
    if grid is None:
        return None, problems
    rec["series"] = CATEGORY
    puzzle, why = file_blog_puzzles.build(rec, row, SERIES, datetime.date.fromisoformat(record["date"]),
                                          record.get("setter"),
                                          loose_counts=bool(record.get("preamble")))
    if why:
        return None, [why]
    if record.get("preamble"):
        puzzle["preamble"] = record["preamble"]
    puzzle["source"] = {"url": record["source"]["url"], "gridOrigin": "reconstructed"}
    return puzzle, []


def hold_clues(number, pdf, date, url, write):
    """file()'s (class, why) for a numbered clue list no grid read takes: its
    clues held in clues_only/, each direction in printed order with no length
    (the grid's lights are what disagree). The solve answers it and
    promote_numbered files it on the grid those answers cross in."""
    import clues_only
    meta = {"id": series_meta.puzzle_id(SERIES, number), "number": number, "series": SERIES,
            "name": f"Guardian genius crossword No {number}", "setter": pdf["setter"],
            "date": date.isoformat(), "source": {"url": url}}
    spec = {"across": [], "down": []}
    for c in pdf["clues"]:
        light = c["lights"][0]
        spec[light[1]].append([light[0], None, "genius", {"clue": c["clue"]}])
    record, problems = clues_only.from_book(meta, spec["across"], spec["down"], GENERATOR)
    if pdf["preamble"]:
        record["preamble"] = pdf["preamble"]
    if pdf["grid"]:
        record["dimensions"] = {"cols": len(pdf["grid"][0]), "rows": len(pdf["grid"])}
    if not problems and write:
        try:
            return HELD_CLUES, str(clues_only.write(record))
        except puzzle_integrity.RefusedWrite as e:
            problems = [str(e)]
    if problems:
        return None, "; ".join(problems)[:200]
    return HELD_CLUES, "not written (--dry-run)"


#: Most lights a post may restore to a clue list that left them out.
MOST_RESTORED = 2


def restore_from_post(pdf, post):
    """Put back the clue a printing left out and the fifteensquared post
    quotes (No 70: "the good old Guardian forgetting to put 1 across in the
    print version ... the online version had the clue"). Only a light the
    clue list lacks, with no mark or preamble saying it is unclued, and only
    where the post's text opens a line "N words (count)" whose count is the
    light's length and which no other line of the post satisfies."""
    if not post or pdf.get("grid") is None or not pdf.get("clues"):
        return []
    lights = rg.light_cells(pdf["grid"])
    listed = {l for c in pdf["clues"] for l in c["lights"]}
    if not listed <= set(lights):
        return []
    gone = [l for l in lights if l not in listed and l not in pdf.get("marked", ())]
    if not gone or len(gone) > MOST_RESTORED or UNCLUED_SAID.search(pdf.get("preamble") or ""):
        return []
    text = html.unescape(re.sub(r"<[^>]+>", "\n", post["content"]["rendered"]))
    text = DASHES.sub("-", text)
    restored = []
    for light in gone:
        n, d = light
        found = set()
        for m in re.finditer(rf"(?<![\d,/])\b{n}\s+([A-Z‘“\"'][^\n()]{{8,200}}?\((\d{{1,2}}(?:[,\-]\d{{1,2}})*)\))", text):
            if clue_text.count_total(m.group(2)) == len(lights[light]):
                found.add((m.group(1).strip(), m.group(2)))
        if len(found) != 1:
            return restored
        clue, count = next(iter(found))
        pdf["clues"].append({"lights": [light], "clue": clue, "enumeration": count})
        restored.append(light)
    pdf["clues"].sort(key=lambda c: (c["lights"][0][1] != "across", c["lights"][0][0]))
    return restored


#: A clue's closing count as the paper prints it: "(8)", "(10, 1 word)", "(12, 2 words )".
COUNT_TAIL = re.compile(r"\s*\(\s*\d+(?:\s*[,\-]\s*\d+)*(?:\s*,?\s*\d*\s*words?)?\s*\)\s*$")
#: How a redacted word is printed in the clue text: a run of this mark, one per letter, as fifteensquared
#: draws the black block (tools/puzzle_integrity.check_redaction_marks reads the same one).
REDACTION = "$"


def post_clue_pieces(post, number):
    """[(is_mark, text)] of the clue the post prints for light `number` (its line "N", the answer's line, then the
    clue's fragments to the count), the redacted blocks as marks; [] when no such entry is found."""
    text = html.unescape(re.sub(r"<[^>]+>", "\n", post["content"]["rendered"])).replace("\xa0", " ")
    lines = [ln for ln in text.split("\n") if ln.strip()]
    for i, line in enumerate(lines):
        if line.strip() != str(number):
            continue
        pieces, seen = [], ""
        for raw in lines[i + 2:i + 40]:     # i + 1 is the answer's line
            if re.fullmatch(r"\s*\$+\s*", raw):
                pieces.append((True, raw.strip()))
                seen += REDACTION
            else:
                pieces.append((False, raw))
                seen += raw
            if COUNT_TAIL.search(seen):
                return pieces
        return []
    return []


def marked_clue(pieces, pdf_clue):
    """The clue text with its redacted words as marks, off the post's `pieces`, or None unless the words the post
    prints are, letter for letter, the words the PDF prints (the PDF leaves a gap where a block is)."""
    tail = COUNT_TAIL.search(pdf_clue)
    body_pdf = pdf_clue[:tail.start()] if tail else pdf_clue
    out = ""
    for k, (is_mark, s) in enumerate(pieces):
        if is_mark:
            before = pieces[k - 1][1] if k else ""
            after = pieces[k + 1][1] if k + 1 < len(pieces) else ""
            glued = (len(s) == 1 and before[-1:].isalpha() and after[:1].isalpha())
            out = out.rstrip(" ") if glued else out
            out += s + ("" if glued else " ")
        else:
            out += (" " if out and not out.endswith((" ", REDACTION)) and not s.startswith((" ", ",", ";", ":", ".", "?", ")", "!", "’")) else "") + s
    out = re.sub(r"\s+", " ", out).strip()
    out = COUNT_TAIL.sub("", out).rstrip()
    out = re.sub(r"\s+([,;:.?!)])", r"\1", out)
    if REDACTION not in out:
        return None
    letters = lambda t: re.sub(r"[^A-Za-z]", "", t.replace(REDACTION, "")).lower()
    if not letters(out) or letters(out) != letters(body_pdf):
        return None
    return out + (" " + tail.group().strip() if tail else "")


def restore_redactions(pdf, post):
    """Keep the black blocks of a puzzle whose preamble redacts clue words (Genius 265's D-notice): the PDF leaves
    a gap there and its text loses them, fifteensquared draws each as a run of marks, one per letter. A clue is
    changed only where the post's words match the PDF's letter for letter; a clue with no words left is not
    touched (the whole-clue blank is clue.redacted). Returns the light numbers changed."""
    if not post or not re.search(r"(?i)redact", pdf.get("preamble") or ""):
        return []
    changed = []
    for c in pdf.get("clues") or []:
        n = c["lights"][0][0]
        pieces = post_clue_pieces(post, n)
        if not pieces or not any(m for m, _ in pieces):
            continue
        new = marked_clue(pieces, c["clue"])
        if new and new != c["clue"]:
            c["clue"] = new
            changed.append(n)
    return changed


def read_puzzle(n, post):
    """read_pdf or read_article of puzzle n, with restore_from_post's clues."""
    pdf = read_pdf(pdf_path(n), post) if have_file("pdf", n) else read_article(n)
    restore_from_post(pdf, post)
    restore_redactions(pdf, post)
    return pdf


def unanswered(path):
    """Whether the held puzzle at `path` has no answer on any light."""
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    return not any((e.get("solution") or "").strip() for e in puzzle.get("entries") or [])


NO_SETTER = "post names no setter"


def setter_missing(puzzle):
    """Whether the integrity check would refuse `puzzle` for want of a setter."""
    # Judged on the origin the write will stamp (a write-up's answers, not the
    # model's they replace).
    held = puzzle.get("solutions") or {}
    origin = provenance.solution_origin_from_file(puzzle) or held.get("origin")
    flags = []
    puzzle_integrity.check_setter({**puzzle, "solutions": {**held, "origin": origin}}, flags)
    return bool(flags)


def file(write=True, numbers=None, log=print):
    """File every fetched PDF not yet in puzzles/, newest first.
    Returns (filed, {class: [numbers]}, counts)."""
    idx = json.loads(INDEX.read_text())["puzzles"]
    posts = blog_posts()
    filed, blocked = [], collections.defaultdict(list)
    counts = collections.Counter(indexed=len(idx), pdf_linked=sum(bool(r.get("pdf")) for r in idx.values()),
                                 posts=len(posts))
    on_disk = functools.cache(fpp.ft_puzzles.held_by_content)
    for n in sorted((int(k) for k in idx), reverse=True):
        if numbers and not numbers[0] <= n <= numbers[1]:
            continue
        if not have_file("pdf", n) and not have_file("article", n):
            blocked["no PDF or article"].append(n)
            continue
        counts["fetched"] += 1
        if n in LOST:
            blocked[f"lost: {LOST[n]}"].append(n)
            continue
        refile = False
        if puzzle_path(SERIES, n).exists():
            # A Genius filed unsolved (its write-up not out yet) is read again once fifteensquared has
            # posted: the write-up's answers replace nothing, the file held none.
            if posts.get(n) is None or not unanswered(puzzle_path(SERIES, n)):
                counts["already filed"] += 1
                continue
            refile = True
            counts["unsolved, post out"] += 1
        post = blog_post(posts.get(n))
        try:
            pdf = read_puzzle(n, post)
            if pdf["clues"] and pdf["number"] in (None, n):
                counts["parsed"] += 1
            if pdf["grid"] and not fpp.grid_matches(pdf["grid"], pdf["clues"]):
                counts["grid consistent with clues"] += 1
            date = datetime.date.fromisoformat(DATED.get(n, idx[str(n)]["date"]))
            puzzle, why = assemble(n, pdf, post, date, idx[str(n)]["url"])
            if why and why[0] == HELD_JIGSAW:
                why = hold(n, pdf, date, idx[str(n)]["url"], write)
            if why and why[0] in ALTERABLE:
                alt, also = assemble_altered(n, pdf, post, date, idx[str(n)]["url"])
                puzzle, why = (alt, None) if alt else (None, (why[0], f"{why[1]}; altered: {also}"))
            if why and why[0] in UNSOLVED_FALLBACK:
                # Read afresh: the tries above share leaders and stand in counts.
                fresh = read_puzzle(n, post)
                fresh["setter"] = fresh["setter"] or setter_of(n, post)
                bare, also = unsolved(n, fresh, date, idx[str(n)]["url"])
                puzzle, why = (bare, None) if bare else (None, (why[0], f"{why[1]}; unsolved: {also[0]}"))
            if why and why[0] in SPECIAL_UNSOLVED:
                fresh = read_puzzle(n, post)
                fresh["setter"] = fresh["setter"] or setter_of(n, post)
                bare, also = unsolved_special(n, fresh, date, idx[str(n)]["url"])
                puzzle, why = (bare, None) if bare else (None, (why[0], f"{why[1]}; unsolved: {also}"))
            if why and why[0] in GRID_MISFIT and pdf["clues"]:
                fresh = read_puzzle(n, post)
                fresh["setter"] = fresh["setter"] or setter_of(n, post)
                held, also = hold_clues(n, fresh, date, idx[str(n)]["url"], write)
                why = (held, also) if held else (why[0], f"{why[1]}; not held: {also}")
        except Exception as e:  # any raise: a malformed PDF is one puzzle
            puzzle, why = None, ("unreadable", f"{type(e).__name__}: {e}"[:160])
        if refile and (puzzle is None or not any((e.get("solution") or "").strip() for e in puzzle["entries"])):
            # Still no answers from the post: the held file stays as it is.
            counts["still unsolved"] += 1
            continue
        if puzzle is not None and not puzzle.get("preamble") and instructions_unheld(pdf):
            puzzle["awaitsPreamble"] = True
        if puzzle is not None and (refused := filing.place(
                puzzle, puzzle_path(SERIES, n), GENERATOR, write=write, held=lambda: on_disk(SERIES),
                unfit=lambda: setter_missing(puzzle) and (NO_SETTER, f"neither the puzzle nor its post {posts.get(n)} names one"))):
            puzzle, why = None, (refused if isinstance(refused, tuple) else
                                 ("reprint", refused) if isinstance(refused, str) else
                                 ("refused on write", str(refused).split(": ", 1)[-1][:160]))
        if puzzle is not None:
            filed.append(puzzle["id"])
            log(f"  filed {puzzle['id']}")
        else:
            blocked[why[0]].append(n)
            log(f"  {n}: {why[0]}: {why[1]}")
    return filed, blocked, counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=("index", "fetch", "file", "all"))
    ap.add_argument("--numbers", help="A-B: only puzzle numbers in this range")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    numbers = tuple(int(x) for x in a.numbers.split("-")) if a.numbers else None
    if a.step in ("index", "all"):
        index()
    if a.step in ("fetch", "all"):
        fetch(numbers)
    if a.step in ("file", "all"):
        filed, blocked, counts = file(write=not a.dry_run, numbers=numbers)
        print(" ".join(f"{k}={v}" for k, v in counts.items()))
        print(f"{'would file' if a.dry_run else 'filed'} {len(filed)}")
        for why, ns in sorted(blocked.items(), key=lambda kv: -len(kv[1])):
            print(f"  blocked {len(ns)}: {why}  e.g. {ns[:6]}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(downloads.deferrable(main))
