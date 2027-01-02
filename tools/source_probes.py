"""The candidate sources tools/source_discovery.py asks about the puzzles no source holds.

One `Probe` row per candidate source: its URL template, the years it can possibly cover (`era`),
how long a miss stands (`recheck_days`) and its own check that a page really holds the puzzle
(`judge`). This is the single place a candidate source's era and recheck live; the runner reads the
registry (PROBES) and never names a source itself.

A probe turns a target (a series and a block of its "no source" keys, source_discovery.Target) into
asks: one URL (fetched through http_fetch.polite_reply, so HOSTS pacing and backoff apply) or one
search query (the real Chrome over CDP, the way tools/fetch_anagrammer.py reads a bot-walled site).
`judge` turns the answer into a Verdict: "hit" (the page holds the puzzle: a fetcher in HANDOFFS
takes it), "candidate" (something that looks like a source, to be looked at: a lead) or "miss".
Bumping a probe's `v` makes its ledger rows due again.

Paid or institutional archives (newspapers.com, ProQuest, the Nation's subscriber archive, the Times
Crossword Club) are PAYWALLED leads, recorded once, never fetched. SEEDED_MISSES are the sources the
hunts of 2026-12 already ruled out; they are written to the ledger once, so nothing asks again.
"""
import collections
import json
import os
import re
import urllib.parse
from pathlib import Path

import downloads

#: Where the standing job keeps its ledger, found.json, leads and saved pages.
STATE = Path(os.environ.get("SOURCE_DISCOVERY_STATE") or downloads.SOURCE_DISCOVERY)
FOUND = STATE / "found.json"

Target = collections.namedtuple("Target", "series first last unit dates")
Ask = collections.namedtuple("Ask", "key url via")
Reply = collections.namedtuple("Reply", "status body")
Verdict = collections.namedtuple("Verdict", "status evidence handoff keys", defaults=((), None, ()))


class Blocked(Exception):
    """A host refused us (403/429, a challenge page): the run stops asking it."""


class Failed(Exception):
    """A request that did not answer (timeout, 5xx after backoff)."""


#: How an error row's evidence opens when the browser, not the target, failed.
UNREACHABLE = "Chrome unreachable"


class Unavailable(Exception):
    """No browser to search with: says nothing about any target, so no row is written."""


#: Confirmed-source hand-offs: cause -> (the fetcher that takes it, what it takes). coverage.CAUSES
#: has one actionable ("discovered", cause) row for each.
HANDOFFS = {
    "ia-editions": ("tools/fetch_archive_org_editions.py", "a new archive.org item of a paper it already walks"),
    "wayback-crossword": ("tools/fetch_wayback.py", "a Wayback capture of a Guardian or Observer crossword page"),
    "wayback-paper": ("tools/privateeye_wayback.py", "a Wayback capture of another paper's crossword page"),
    "fan-blog": ("tools/fetch_wp_blog.py", "a fan-blog post with the clue text"),
    "trove-article": ("tools/fetch_trove.py", "a Trove article"),
    "answer-list": ("tools/file_answer_lists.py", "an answers-only page"),
}

#: Hosts whose answers are no news: the sources already used and the answer sites ruled out. A web
#: search result on one of these is never a lead.
KNOWN_DOMAINS = (
    "archive.org", "fifteensquared.net", "timesforthetimes.co.uk", "bigdave44.com", "theguardian.com",
    "thetimes.co.uk", "thetimes.com", "telegraph.co.uk", "independent.co.uk", "trove.nla.gov.au", "nla.gov.au",
    "andlit.org.uk", "crosswordgiant.com", "danword.com", "thewordfinder.com", "anagrammer.com",
    "wikipedia.org", "bing.com", "duckduckgo.com", "google.com", "youtube.com", "facebook.com", "reddit.com",
    "wordplays.com", "crosswordsolver.com", "crossword-solver.io", "nytimes.com", "amazon.com", "amazon.co.uk",
    "newspapers.com", "proquest.com", "britishnewspaperarchive.co.uk", "thenation.com",
    "crosswordtracker.com", "crosswordclue.com", "wordhippo.com", "dictionary.com",
)

#: How each series names its paper in a query.
PAPER_TERMS = {
    "cryptic": "Guardian", "everyman": "Everyman Observer", "azed": "Azed", "listener": "Listener",
    "telegraph": "Daily Telegraph", "sundaytel": "Sunday Telegraph", "times": "Times",
    "sundaytimes": "Sunday Times", "mephisto": "Mephisto", "ftcryptic": "Financial Times",
    "independent": "Independent", "indysunday": "Independent on Sunday", "nation": "Nation",
    "tls": "TLS", "beelzebub": "Independent on Sunday Beelzebub",
}
#: The setters of the pile's eras, by series, for the "<setter> crossword archive" search.
SETTERS = {
    "cryptic": ("Araucaria", "Bunthorne", "Custos", "Paul", "Rufus"), "azed": ("Azed", "Ximenes"),
    "everyman": ("Everyman",), "nation": ("Frank W. Lewis", "Lewis"), "listener": ("Listener setters",),
    "mephisto": ("Mephisto",), "telegraph": ("Telegraph cryptic setter",),
}


def paper_term(series):
    import series as series_meta
    return PAPER_TERMS.get(series) or series_meta.meta(series).get("publisher") or series


def years(target):
    """(first year, last year) of the print dates `target` spans, or None when they are not known."""
    if not target.dates or not all(target.dates):
        return None
    return int(target.dates[0][:4]), int(target.dates[1][:4])


def in_era(probe, target):
    """Whether `probe` can cover `target` (its years overlap the probe's era, or are not known)."""
    span = years(target)
    return span is None or (span[0] <= probe.era[1] and probe.era[0] <= span[1])


def samples(target, n=3):
    """Up to `n` keys spread through the target's block (first, middle, last)."""
    if target.unit == "numbers":
        keys = sorted({target.first, (target.first + target.last) // 2, target.last})
    else:
        keys = sorted({target.first, target.last})
    return keys[:n]


def key_phrase(target, key):
    """How a printed issue's key reads in a query: "No 3,100" or "12 March 1950"."""
    if target.unit == "numbers":
        return f"No {key}"
    import datetime
    d = datetime.date.fromisoformat(key)
    return f"{d.day} {d.strftime('%B')} {d.year}"


#: Series whose title opens with something other than the words of paper_term().
TITLE_HEADS = {"everyman": "everyman", "beelzebub": "beelzebub", "telegraph": r"(?:daily\W+)?telegraph"}
#: Words a title may carry between the paper and the number without naming a different puzzle.
FILLER_WORDS = {"cryptic", "crossword", "puzzle", "no", "number", "nº"}


def number_pattern(n):
    """A whole puzzle number as printed (2073, 2,073, 27,737), never the tail of a longer one: 737 is not in
    "27,737", "17737" or "2737"."""
    return rf"(?<![\d,]){n}(?!\d|,\d)|(?<![\d,]){n:,}(?!\d|,\d)"


def kind_words(series):
    """The words of the series' kind that paper_term() does not already carry ("jumbo", "quick", "toughie"):
    a post of another series of the same paper must name them, and a plain cryptic's must not."""
    import series as series_meta
    kind = series_meta.meta(series).get("kind") or ""
    head = set(re.findall(r"[a-z]+", paper_term(series).lower()))
    return [w for w in re.findall(r"[a-z]+", kind.lower()) if w not in head and w not in FILLER_WORDS]


def query_term(series):
    """How the paper and kind read in a search: "Times Jumbo", "Telegraph Toughie", "Guardian"."""
    return " ".join([paper_term(series), *(w.title() for w in kind_words(series))])


def names_number(series, n, text, anchored=True):
    """Whether `text` (a post title, or a page's visible text) names puzzle `n` of `series`: the paper's own
    name, only filler or the series' kind words, then the whole number. A different paper's number (Financial
    Times 17,737), a different series of the paper (Times Jumbo, Times Quick) and a longer number all fail."""
    import html as htmllib
    text = htmllib.unescape(text).lower()
    head = TITLE_HEADS.get(series) or r"\W+".join(re.escape(w) for w in paper_term(series).lower().split())
    start = r"\A\W*(?:the\W+)?" if anchored else r"(?<![\w])"
    own = kind_words(series)
    for m in re.finditer(rf"{start}{head}\b([^\d]{{0,40}}?)(?:{number_pattern(n)})", text):
        words = set(re.findall(r"[a-zº]+", m.group(1)))
        if set(own) <= words and words <= set(own) | FILLER_WORDS:
            return True
    return False


def domain_of(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def known_domain(url):
    host = domain_of(url)
    return any(host == d or host.endswith("." + d) for d in KNOWN_DOMAINS)


# ---- archive.org -------------------------------------------------------------------------------

def known_identifiers():
    """The archive.org identifiers the editions fetcher already lists (its group listings)."""
    import fetch_archive_org_editions as fe
    out = set()
    try:
        for row in fe.held_rows(fe.IA_GROUPS).values():
            out |= {d.get("identifier") for d in row.get("docs") or []}
    except OSError:
        pass
    return out


def group_title(title):
    """Whether an archive.org item's title is one the editions fetcher's groups read."""
    import fetch_archive_org_editions as fe
    return any(re.search(g[2], title or "") for g in fe.GROUPS)


def ia_asks(probe, target):
    span = years(target) or probe.era
    term = paper_term(target.series)
    q = f'{probe.query.format(term=term)} AND date:[{span[0]}-01-01 TO {span[1]}-12-31]'
    url = ("https://archive.org/advancedsearch.php?q=" + urllib.parse.quote(q)
           + "&fl[]=identifier&fl[]=title&fl[]=date&rows=100&sort[]=addeddate+desc&output=json")
    return [Ask(q, url, "http")]


def ia_judge(probe, target, ask, reply):
    try:
        docs = json.loads(reply.body)["response"]["docs"]
    except (ValueError, KeyError, TypeError):
        return Verdict("error", ["not a search answer"])
    held = known_identifiers()
    term = paper_term(target.series).split()[0].lower()
    new = [d for d in docs if d.get("identifier") not in held and term in (d.get("title") or "").lower()]
    if not new:
        return Verdict("miss", [f"{len(docs)} items, none new"])
    evidence = [f"{d['identifier']} {d.get('date', '')[:10]} {d.get('title', '')}" for d in new[:10]]
    dated = [str(d["date"])[:10] for d in new if d.get("date") and group_title(d.get("title"))]
    if target.unit == "dates" and dated:
        keys = [k for k in dated if target.first <= k <= target.last]
        if keys:
            return Verdict("hit", evidence, "ia-editions", tuple(keys))
    return Verdict("candidate", evidence)


# ---- Wayback and other web archives -------------------------------------------------------------

#: series -> index pages of the online era whose Wayback playback lists the puzzles.
PLAY_BASES = {
    "everyman": ("http://observer.guardian.co.uk/everyman/", "http://www.guardian.co.uk/crossword/"),
    "azed": ("http://observer.guardian.co.uk/azed/", "http://www.guardian.co.uk/crossword/"),
    "cryptic": ("http://www.guardian.co.uk/crossword/",),
}
#: series -> (url prefix, pattern the captured url must match) for the CDX walks.
CDX_PREFIXES = {
    "nation": ("thenation.com/doc/", r"crossword"),
    "independent": ("independent.co.uk/life-style/crosswords", r"crossword"),
    "indysunday": ("independent.co.uk/life-style/crosswords", r"crossword"),
    "listener": ("listenercrossword.com/", r"\d{4}"),
}
CDX = {"web.archive.org": "https://web.archive.org/cdx/search/cdx", "arquivo.pt": "https://arquivo.pt/wayback/cdx"}
CLUE_LINE = re.compile(r"\(\d{1,2}(?:[,-]\d{1,2})*\)\s*$", re.M)


def play_asks(probe, target):
    span = years(target)
    if span is None:
        return []
    out = []
    for year in range(max(span[0], probe.era[0]), min(span[1], probe.era[1]) + 1):
        for base in PLAY_BASES.get(target.series, ()):
            out.append(Ask(f"{year} {base}", f"https://web.archive.org/web/{year}id_/{base}", "http"))
    return out


def play_judge(probe, target, ask, reply):
    if reply.status == 404:
        return Verdict("miss", ["no capture"])
    if reply.status != 200:
        return Verdict("error", [f"HTTP {reply.status}"])
    body = reply.body
    if target.unit == "numbers":
        # The visible text only: 2844 in a Vignette link ("/guardian/0,2844,,00.html") is no puzzle number.
        text = re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->", "", body))
        wanted = {n for n in range(target.first, target.last + 1) if names_number(target.series, n, text, anchored=False)}
        if wanted and len(CLUE_LINE.findall(body)) >= 20:
            return Verdict("hit", [ask.url, f"numbers {sorted(wanted)[:5]}"], "wayback-crossword", tuple(sorted(wanted)))
        if wanted:
            return Verdict("candidate", [ask.url, f"numbers {sorted(wanted)[:5]} on the page"])
    return Verdict("miss", [f"{len(body)} bytes, nothing of the block"])


def cdx_asks(probe, target):
    prefix = CDX_PREFIXES.get(target.series)
    span = years(target)
    if not prefix or span is None:
        return []
    first, last = max(span[0], probe.era[0]), min(span[1], probe.era[1])
    q = urllib.parse.urlencode({"url": prefix[0], "matchType": "prefix", "output": "json", "fl": "timestamp,original",
                                "filter": "statuscode:200", "from": str(first), "to": str(last), "limit": "300"})
    return [Ask(f"{prefix[0]} {first}-{last}", f"{CDX[probe.host]}?{q}", "http")]


def cdx_judge(probe, target, ask, reply):
    if reply.status in (401, 403, 429):
        return Verdict("blocked", [f"HTTP {reply.status}"])
    if reply.status != 200:
        return Verdict("error", [f"HTTP {reply.status}"])
    try:
        rows = json.loads(reply.body) if reply.body.strip() else []
    except ValueError:
        return Verdict("error", ["not JSON"])
    rows = [r for r in rows if r and r[0] != "timestamp"]
    pattern = re.compile(CDX_PREFIXES[target.series][1], re.I)
    hits = [f"{t} {u}" for t, u in rows if pattern.search(u)]
    return Verdict("candidate", hits[:10]) if hits else Verdict("miss", [f"{len(rows)} captures, none a crossword"])


# ---- fan blogs ----------------------------------------------------------------------------------

#: blog -> (host, first year of its posts: its era starts there).
BLOGS = {"fifteensquared": ("www.fifteensquared.net", 2008), "timesforthetimes": ("timesforthetimes.co.uk", 2008),
         "bigdave44": ("bigdave44.com", 2009)}


def wp_asks(probe, target):
    if target.unit != "numbers":
        return []
    term = query_term(target.series)
    return [Ask(f"{term} {n}", f"https://{probe.host}/wp-json/wp/v2/posts?per_page=10&_fields=id,link,title,date,content&"
                + urllib.parse.urlencode({"search": f"{term} {n}"}), "http") for n in samples(target)]


#: A clue's printed letter count, "(7)" or "(2-3,4)", and how many of them a post that prints its clues has at least.
LETTER_COUNT = re.compile(r"\(\d[\d\s,'\u2019-]*\)")
MIN_CLUES = 10


#: A post is written up to about this long after its puzzle's block: a prize puzzle's waits for the closing date.
POST_LAG_DAYS = 180


def posted_late(target, post):
    """Whether `post` is dated long after the block's print dates: its title has another puzzle's number by a slip
    (fifteensquared's post of 19 Oct 2014 titled "Azed 2120" is No 2210's, of 12 Oct 2014; 2120 is January 2013's)."""
    import datetime
    last = (target.dates or (None,))[-1]
    if not last or not post.get("date"):
        return False
    days = datetime.date.fromisoformat(post["date"][:10]) - datetime.date.fromisoformat(str(last))
    return days.days > POST_LAG_DAYS


def wp_judge(probe, target, ask, reply):
    if reply.status != 200:
        return Verdict("error", [f"HTTP {reply.status}"])
    try:
        posts = json.loads(reply.body)
    except ValueError:
        return Verdict("error", ["not JSON"])
    n = int(ask.key.rsplit(" ", 1)[1])
    found = [p for p in posts if names_number(target.series, n, p["title"]["rendered"])]
    blog = probe.name.removeprefix("wp_")
    held = cached_post_ids(blog)
    fresh = [p for p in found if p.get("id") not in held]
    printed = [p for p in fresh if len(LETTER_COUNT.findall(_plain(p["content"]["rendered"]))) >= MIN_CLUES]
    own = [p for p in printed if not posted_late(target, p)]
    if own:
        return Verdict("hit", [p["link"] for p in own[:3]], "fan-blog", (n,))
    if printed:
        return Verdict("candidate", [f"No {n}: {p['link']} is dated {p['date'][:10]}, long after it" for p in printed[:3]])
    if fresh:
        return Verdict("miss", [f"No {n}: {p['link']} prints no clues" for p in fresh[:3]])
    if found:
        return Verdict("miss", [f"No {n}: {p['link']} is already in the blog cache" for p in found[:3]])
    return Verdict("miss", [f"{len(posts)} posts, none of No {n}"])


def cached_post_ids(blog):
    """The post ids tools/fetch_wp_blog.py already holds for `blog` ({} for a blog it does not cache, or when the
    cache is not reachable). A post already cached is no new source: the parser has read it, and what it could
    not build (timesforthetimes' 2008-13 Jumbo posts comment on 13-38 of ~60 lights, no clues) a hit cannot mend."""
    import fetch_wp_blog
    if blog not in fetch_wp_blog.BLOGS:
        return set()
    try:
        return fetch_wp_blog.cached_ids(fetch_wp_blog.BLOGS[blog])
    except (OSError, fetch_wp_blog.FetchError):
        return set()


# ---- web search through the real Chrome -----------------------------------------------------------

def search_asks(probe, target):
    """Queries a person would type for the target: the paper and a few of its keys."""
    term = paper_term(target.series)
    if probe.name == "web_search_setters":
        span = years(target)
        return [Ask(f'"{s}" crossword archive {span[0] if span else ""}'.strip(), "", "browser")
                for s in SETTERS.get(target.series, ())]
    return [Ask(f'"{term} crossword" "{key_phrase(target, k)}"', "", "browser") for k in samples(target)]


def search_judge(probe, target, ask, reply):
    """A result on a domain nobody has used whose snippet names the paper and a key of the block or
    (for a setter query) the setter: a lead, never a hit (no clue text was read)."""
    term = paper_term(target.series).split()[0].lower()
    leads = []
    for url, title, snippet in parse_results(reply.body):
        if known_domain(url):
            continue
        text = f"{title} {snippet}".lower()
        if term not in text and probe.name != "web_search_setters":
            continue
        keyed = any(re.search(number_pattern(k), text) for k in samples(target)
                    if isinstance(k, int)) or any(str(k)[:4] in text for k in samples(target) if isinstance(k, str))
        if keyed or probe.name == "web_search_setters":
            leads.append(f"{url} | {title[:80]}")
    return Verdict("candidate", leads[:5]) if leads else Verdict("miss", ["no new domain names the block"])


def _plain(html):
    import html as htmllib
    return htmllib.unescape(re.sub(r"<[^>]+>", "", html)).strip()


def _bing_target(href):
    """Bing's click-through link's real address (its u=a1<base64> parameter), else the link."""
    import base64
    u = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query).get("u", [""])[0]
    if u.startswith("a1"):
        try:
            return base64.urlsafe_b64decode(u[2:] + "=" * (-len(u[2:]) % 4)).decode("utf-8", "replace")
        except ValueError:
            pass
    return href


def parse_results(page):
    """[(url, title, snippet)] of one Bing or DuckDuckGo result page."""
    out = []
    for block in re.findall(r'<li class="b_algo"[^>]*>(.*?)</li>', page, flags=re.S):
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, flags=re.S)
        if m:
            snip = re.search(r"<p[^>]*>(.*?)</p>", block, flags=re.S)
            out.append((_bing_target(m.group(1).replace("&amp;", "&")), _plain(m.group(2)), _plain(snip.group(1)) if snip else ""))
    if not out:
        for m in re.finditer(r'class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=class="result__a"|$)', page, flags=re.S):
            href = urllib.parse.parse_qs(urllib.parse.urlsplit(m.group(1)).query).get("uddg", [m.group(1)])[0]
            snip = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', m.group(3), flags=re.S)
            out.append((href, _plain(m.group(2)), _plain(snip.group(1)) if snip else ""))
    return out


# ---- the registry ---------------------------------------------------------------------------------

class Probe(collections.namedtuple("Probe", "name kind series era recheck_days v query host asks judge browser")):
    """One candidate source. `series` is a tuple of series keys or None for any; `era` the years it can
    cover; `recheck_days` how long a miss stands; `query` and `host` the template and host `asks` use."""


def _probe(name, kind, series, era, recheck, asks, judge, query="", host="", browser=False, v=1):
    return Probe(name, kind, series, era, recheck, v, query, host, asks, judge, browser)


PROBES = [
    _probe("ia_new_items", "ia_search", None, (1900, 2030), 30, ia_asks, ia_judge,
           query="title:({term}) AND mediatype:texts", host="archive.org"),
    _probe("ia_sim_periodicals", "ia_search", None, (1900, 2030), 30, ia_asks, ia_judge,
           query="(identifier:sim_* OR collection:pub_*) AND title:({term})", host="archive.org"),
    _probe("wayback_guardian_play", "wayback_play", ("everyman", "azed", "cryptic"), (1999, 2005), 180,
           play_asks, play_judge, host="web.archive.org", v=2),
    _probe("wayback_cdx_papers", "wayback_cdx", tuple(CDX_PREFIXES), (1996, 2010), 180, cdx_asks, cdx_judge,
           host="web.archive.org"),
    _probe("arquivo_cdx", "memento_cdx", tuple(CDX_PREFIXES), (1996, 2010), 180, cdx_asks, cdx_judge, host="arquivo.pt"),
    *[_probe(f"wp_{name}", "wp_search", None, (year, 2030), 90, wp_asks, wp_judge, host=host,
             v=6)
      for name, (host, year) in BLOGS.items()],
    _probe("web_search_numbered", "web_search", None, (1900, 2030), 180, search_asks, search_judge, browser=True),
    _probe("web_search_setters", "web_search", tuple(SETTERS), (1900, 2030), 365, search_asks, search_judge,
           browser=True),
]

#: Paid or institutional archives: (domain, name, series, first year, last year, what it holds). Recorded
#: once as paywalled leads, one row each, never asked.
PAYWALLED = [
    ("newspapers.com", "newspapers.com", "cryptic", 1929, 1999, "the Guardian 1821-2026 (pre-1999 cryptics)"),
    ("newspapers.com", "newspapers.com", "everyman", 1945, 2003, "the Observer, Everyman Nos 1-2964"),
    ("newspapers.com", "newspapers.com", "azed", 1972, 2005, "the Observer, Azed Nos 1-1733"),
    ("newspapers.com", "newspapers.com", "telegraph", 1925, 2008, "the Daily Telegraph"),
    ("newspapers.com", "newspapers.com", "indysunday", 1990, 2016, "the Independent"),
    ("proquest.com", "ProQuest Historical Guardian/Observer", "cryptic", 1929, 1999, "institutional, on-site, terms ban bulk"),
    ("proquest.com", "ProQuest Historical Guardian/Observer", "everyman", 1945, 2003, "institutional, on-site, terms ban bulk"),
    ("thenation.com", "thenation.com subscriber archive", "nation", 1970, 2007, "issue PDFs of 1970-2007"),
    ("thetimes.co.uk", "Times Crossword Club", "listener", 2015, 2026, "the Listener from 2015, subscribers only"),
]

#: (probe name, host, why, memory file): sources the hunts already ruled out, recorded once as a miss.
SEEDED_MISSES = [
    ("papers_past", "paperspast.natlib.govt.nz", "Incapsula blocks it, even in a real Chrome", "cryptic-new-sources-dailies"),
    ("crosswordgiant", "crosswordgiant.com", "robots.txt bans us", "cryptic-last-clue-sites"),
    ("danword", "danword.com", "no ids, junk answers", "cryptic-last-clue-sites"),
    ("thewordfinder", "thewordfinder.com", "no ids, junk answers", "cryptic-last-clue-sites"),
    ("google_news_archive", "news.google.com", "browse only; no London reprint found", "cryptic-source-hunt-12-08"),
    ("newspapersg", "eresources.nlb.gov.sg", "JS challenge", "cryptic-source-hunt-12-08"),
    ("christchurch_press", "paperspast.natlib.govt.nz", "source unidentified", "cryptic-source-hunt-12-08"),
    ("georgeho_cryptonite", "cryptics.georgeho.org", "already used", "cryptic-settled-fetch-sources"),
    ("samaan_uploader", "archive.org", "no new items since 2018-04", "cryptic-source-discovery-design"),
    ("ukwa_cdx", "webarchive.org.uk", "CDX answers 403", "cryptic-source-discovery-design"),
    ("wayback_cdx_guardian_hosts", "web.archive.org", "CDX 403 for the Guardian hosts; playback works", "cryptic-source-discovery-design"),
    ("arquivo_guardian", "arquivo.pt", "7 captures of guardian.co.uk, all 301s, 2018-25", "cryptic-source-discovery-design"),
]


def probe_version(name):
    """The current `v` of the probe called `name` (1 for one no longer registered)."""
    return next((p.v for p in PROBES if p.name == name), 1)


def found_rows():
    """The confirmed hand-offs in found.json ({probe, series, keys, handoff, evidence, at, v}); [] when none.
    A row recorded by an older version of its probe (its judge since fixed) is superseded: not returned, and
    the probe's rerun at the new version records the genuine ones again."""
    try:
        rows = json.loads(FOUND.read_text())["rows"]
    except (OSError, ValueError, KeyError):
        return []
    return [r for r in rows if r.get("v", 1) == probe_version(r.get("probe"))]
