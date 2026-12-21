#!/usr/bin/env python3
"""A clue read off a web page: the proof a damaged OCR clue may be restored from it.

    python3 tools/web_clue_proof.py URL ANSWER "held clue" "proposed clue"

An OCR'd clue's `printedClue` may change more than OCR_MISREAD_EDITS letters only when the page was read
(validate_committed.SCAN_READ and kin). A run that cannot read the scan but knows the clue whole (a
clue database lists "Celebrate tennis match the French lost" for SING; ours stops at "the") used to
search for it again and again, and then withhold the clue. Here the evidence names the page,

    "printedClue": ["<clue as printed>", "Web page: <url>"]

and CODE (never the model's word) fetches it, once per filing (annotate_check.file_rows). The row is
accepted only when

  * the fetched page's text holds the proposed clue whole, as one listing line or one post line, after
    case, quotes, dashes and spacing are set aside (WHOLE), or holds the words the change touches with
    a surviving word of ours on each side of the change and one of them in the quote (a blog that quotes
    only the fodder "Vietnam war T-shirts": PART; every other word of the clue is then our own copy's), and
  * the page holds the clue's answer, and
  * what we hold fits as a damaged copy of the proposed clue (fits): its words survive in order, bar a
    misread or two, so another clue listed for the same answer is no cure.

The row's evidence is then rewritten to carry the proof, `Web page: <url> prints: <the page's words>`,
which proof_problems rechecks offline from the row alone (the served clue, the printed clue, the words
quoted): CI has no network. A page that refuses code (wordplays.com answers 401) cannot be cited; nothing
here works round that.
"""
import html.parser
import re
import sys
import time
import unicodedata
import urllib.parse

import http_fetch

WEB_PAGE = "Web page: "
PRINTS = " prints: "

#: Fetches of one page before it is called lacking the clue: a listing that shows a random few of
#: its clues (fsolver.com's "similar clues") may hold ours on a later one.
TRIES = 3
PAUSE = 4
MAX_BYTES = 4_000_000

_BLOCK = {"p", "div", "li", "ul", "ol", "tr", "td", "th", "table", "br", "h1", "h2", "h3", "h4", "h5", "h6",
          "section", "article", "blockquote", "dd", "dt", "dl", "header", "footer", "title"}


class _Lines(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if tag in _BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1
        if tag in _BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def page_lines(markup):
    """The visible text of a page, one string per block of it (list item, paragraph, table cell), spaces collapsed."""
    p = _Lines()
    p.feed(markup)
    p.close()
    lines = (" ".join(x.split()) for x in "".join(p.out).replace("\xa0", " ").splitlines())
    return [x for x in lines if x]


def _fold(text):
    """[(character, index in text)] of a text's letters and digits: accents folded, case dropped."""
    out = []
    for i, ch in enumerate(text or ""):
        for c in unicodedata.normalize("NFKD", ch).lower():
            if c.isalnum() and not unicodedata.combining(c):
                out.append((c, i))
    return out


def key(text):
    """A text's letters and digits only (what fetch_puzzle.clue_words keeps)."""
    return "".join(c for c, _ in _fold(text))


def words(text):
    """A text's words, folded: hyphened ones in pieces."""
    t = "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c))
    return re.findall(r"[^\W_]+", t.lower())


def spans(text, wanted):
    """[(start, end)] of the stretches of `text` whose letters and digits are `wanted` (a key), starting and
    ending at a word edge of the text."""
    folded = _fold(text)
    flat = "".join(c for c, _ in folded)
    out, at = [], flat.find(wanted) if wanted else -1
    while at >= 0:
        start, end = folded[at][1], folded[at + len(wanted) - 1][1] + 1
        if (start == 0 or not text[start - 1].isalnum()) and (end >= len(text) or not text[end].isalnum()):
            out.append((start, end))
        at = flat.find(wanted, at + 1)
    return out


def _near(a, b):
    import validate_committed
    return validate_committed.edit_distance(a, b) <= (1 if max(len(a), len(b)) <= 6 else 2)


def fits(held, new):
    """Whether `held` reads as a damaged copy of `new`: its words survive in order (a word may be a misread of
    the new one, run into its neighbour, or cut short), `new` having any more; at most one word of up to six,
    two of more, may be another word altogether (a misread, "veto" for "velocity"), and two always match."""
    h, n = words(held), words(new)
    if len(h) < 2:
        return False
    allowed = min(1 if len(h) <= 6 else 2, len(h) - 2)
    seen = {}

    def go(i, j, left):
        if i == len(h):
            return True
        if (i, j, left) in seen or j >= len(n):
            return False
        seen[(i, j, left)] = True
        if go(i, j + 1, left):
            return True
        if _near(h[i], n[j]) and go(i + 1, j + 1, left):
            return True
        for k in (2, 3):   # one held word where the new clue has two or three
            if j + k <= len(n) and _near(h[i], "".join(n[j:j + k])) and go(i + 1, j + k, left):
                return True
        if i + 1 < len(h) and _near(h[i] + h[i + 1], n[j]) and go(i + 2, j + 1, left):
            return True   # two held words where the new clue has one
        return bool(left) and go(i + 1, j + 1, left - 1)

    return go(0, 0, allowed)


def touched(held, new):
    """[word runs of `new`] any one of which a quote must hold for the change from `held` to be the page's: the
    words that differ with the held word beside them on both sides, else on one. None when the change has no held
    word on one side (a clue cut short at its end has no word to tell where the quote ends). Every word the
    change adds is then in the quote, and the clue's other words are our own copy's."""
    h, n = words(held), words(new)
    p = 0
    while p < min(len(h), len(n)) and h[p] == n[p]:
        p += 1
    s = 0
    while s < min(len(h), len(n)) - p and h[-1 - s] == n[-1 - s]:
        s += 1
    if p == 0 or s == 0 or p + s >= len(n):
        return None
    return [n[p - 1:len(n) - s + 1], n[p - 1:len(n) - s], n[p:len(n) - s + 1]]


def whole_edges(before, after):
    """Whether what a line holds before and after a clue leaves the clue whole: a number or "Down" label before,
    a printed count (and then anything) or nothing but marks after."""
    return (re.fullmatch(r"[\W_]*(?:\d{1,2}\s*(?:across|down|ac|dn|a|d)?[\W_]*)?(?:(?:across|down)[\W_]*)?",
                         before, re.IGNORECASE) is not None
            and re.match(r"[\W_]*(?:\(\s*\d[\d,\s\-.a-z]{0,24}\)|$)", after, re.IGNORECASE) is not None)


def bare(text):
    """A clue without the count it ends in: "(4)", "(5,3)", "(7, two words)"."""
    import validate_committed
    return re.sub(r"\s*\(\s*\d[\d,\s\-]*\)\s*$", "", validate_committed.count_off(text)).strip()


def holds_answer(lines, answer):
    """Whether the page's text holds the answer as a word (or words) of its own."""
    return bool(key(answer)) and bool(spans(" ".join(lines), key(answer)))


def find(lines, answer, served, printed):
    """The page's own words that prove `printed` (a clue, no count), or None: the clue whole on one line of
    `lines` (WHOLE), else the words the change from `served` touches, in one run of the page (PART). The
    page must also hold `answer`, and `served` must fit `printed`."""
    printed, served = bare(printed), bare(served)
    if not fits(served, printed) or not holds_answer(lines, answer):
        return None
    wanted = key(printed)
    for line in lines:
        for a, b in spans(line, wanted):
            if whole_edges(line[:a], line[b:]):
                return line[a:b]
    for run in touched(served, printed) or ():
        for line in lines + [" ".join(lines)]:
            for a, b in spans(line, "".join(run)):
                return line[a:b]
    return None


def proof_problems(served, printed, why):
    """What stops a row [served, printed, why] whose evidence opens WEB_PAGE being proved from the page it
    names, judged from the row alone (the words the page printed are in it): [] when it is."""
    if not why.startswith(WEB_PAGE):
        return ["the evidence does not open " + repr(WEB_PAGE)]
    url, _, quoted = why[len(WEB_PAGE):].partition(PRINTS)
    if not _url_ok(url.strip()) or not quoted.strip():
        return [f"a web page row says {WEB_PAGE}<https url>{PRINTS}<the page's words>; "
                f"the code writes it after fetching the page"]
    printed, served = bare(printed), bare(served)
    if not fits(served, printed):
        return [f"our {served!r} does not read as a damaged copy of {printed!r}: the words must survive in order, "
                f"bar a misread or two"]
    if key(quoted) == key(printed):
        return []
    if any("".join(run) in key(quoted) for run in touched(served, printed) or ()):
        return []
    return [f"the page's words {quoted!r} do not hold {printed!r} whole, nor the words the change touches"]


def _url_ok(url):
    p = urllib.parse.urlsplit(url)
    host = p.hostname or ""
    return (p.scheme in ("http", "https") and "." in host and not host.replace(".", "").isdigit()
            and host not in ("localhost",) and not host.endswith((".local", ".internal")))


def fetch_page(url, get=None):
    """The page's markup as text, or raises OSError/ValueError. `get(url)` is the test's stand-in."""
    if not _url_ok(url):
        raise ValueError(f"{url!r} is not a web page address")
    if get:
        return get(url)
    body = http_fetch.polite_bytes(url, ua=http_fetch.BROWSER_128_UA, timeout=30, backoff=())
    return body[:MAX_BYTES].decode("utf-8", "replace")


def evidence(url, served, printed, answer, get=None, sleep=time.sleep):
    """(evidence for the row, None) when the page at `url` proves `printed` as the clue for `answer`, else
    (None, why not). The page is fetched up to TRIES times while it answers but lacks the clue."""
    url = (url or "").strip()
    last = ""
    for attempt in range(TRIES):
        if attempt:
            sleep(PAUSE)
        try:
            lines = page_lines(fetch_page(url, get))
        except (OSError, ValueError) as err:
            return None, f"the page {url} could not be fetched ({type(err).__name__}: {err}), so it proves nothing"
        words_on_page = find(lines, answer, served, printed)
        if words_on_page:
            return f"{WEB_PAGE}{url}{PRINTS}{words_on_page}", None
        if not fits(served, bare(printed)):
            return None, (f"our {served!r} does not read as a damaged copy of {printed!r}: its words must survive "
                          f"in order bar a misread or two, so this is another clue, not ours mended")
        if not holds_answer(lines, answer):
            last = f"the page {url} does not hold the answer {answer}"
            break
        last = (f"the page {url} holds the answer {answer} but not the clue {printed!r} whole, nor the words it "
                f"changes beside ours")
    return None, last


def main(argv):
    if len(argv) != 4:
        raise SystemExit(__doc__)
    url, answer, served, printed = argv
    ev, why = evidence(url, served, printed, answer)
    print(ev or f"REFUSED: {why}")


if __name__ == "__main__":
    main(sys.argv[1:])
