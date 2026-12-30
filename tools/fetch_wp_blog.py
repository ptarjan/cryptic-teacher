#!/usr/bin/env python3
"""Cache a crossword blog's WordPress posts, so we fetch each one once.

Two papers withhold what we need and a blog prints it: The Times withholds
its grids, and timesforthetimes.co.uk has solved every Times puzzle in public
since 2007; the Telegraph's archive is paywalled, and bigdave44.com has
hinted every Telegraph back-page and Toughie since 2009. Each post carries the
clue NUMBER under an Across/Down heading, the clue TEXT with its enumeration,
and the ANSWER, whose letter count is the light's length. Number + direction +
length is the complete input to `tools/reconstruct_grid.py`, so the geometry
the paper withholds is derivable from what the blog prints, and the answers
narrow a shortlist by where they cross.

Both blogs run WordPress, whose REST API hands the whole archive over in tens
of requests. The cache is the point: nothing already on disk is requested
again and a killed run resumes for free. Parsing lives elsewhere and reruns
against the cache as often as it likes, because every blogger formats their
prose differently.

  python3 tools/fetch_wp_blog.py timesforthetimes            # top up the cache
  python3 tools/fetch_wp_blog.py bigdave44 --full            # walk every page again
  python3 tools/fetch_wp_blog.py bigdave44 --status          # what is cached
  python3 tools/fetch_wp_blog.py timesforthetimes --since 2020-01-01
  python3 tools/fetch_wp_blog.py timesforthetimes --comments # the readers' comments

The comments are where solvers say which clue was their last one in, which
they failed, and what held them up: a per-clue record of where people are
slow. They are walked a month at a time, so a killed walk resumes at the newest
month on disk.

The API returns 403 to python-urllib's default User-Agent with nothing in the
error naming the header — the same trap fifteensquared sets.

fifteensquared is configured here too (FIFTEENSQUARED), and its posts walk is
the one below; tools/fetch_fifteensquared.py is its command and holds what only
it needs: categories found by name, comments cached per post.
"""

import argparse
import http.client
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

import downloads
import http_fetch
import media_manifest

DATA = downloads.JOBS_ROOT

#: Only the fields a parser or a grid needs. The API will otherwise send
#: rendered excerpts, yoast metadata and a _links block per post, which is most
#: of the bytes and none of the information.
FIELDS = "id,date,slug,link,title,content,categories"


@dataclass(frozen=True)
class Blog:
    name: str
    api: str
    #: Puzzle categories only. Announcements, site updates and meetups blog no
    #: grid, and a post with no clue list is a post the parser would have to
    #: learn to reject — cheaper never to fetch it.
    categories: dict = field(default_factory=dict)
    #: What a post row carries, and whether its cached JSON escapes non-ASCII (the caches hold what they hold).
    fields: str = FIELDS
    ascii: bool = False
    #: A walk goes on past a page with nothing new while the cache holds fewer of the category's posts than the
    #: pages above the last one: a hole a killed walk left. Without this, `--full` mends one.
    fills_holes: bool = False
    #: What a comment row carries. A blog whose commenters are counted once a person asks for the name too.
    comment_fields: str = "id,post,parent,date,content"
    #: The month its comments walk starts at (the blog's first post, not the site's).
    comments_from: date = date(2006, 10, 1)  # the oldest comment on timesforthetimes is 2006-10-31

    @property
    def cache(self):
        return DATA / self.name

    @property
    def posts(self):
        return self.cache / "posts"

    @property
    def comments(self):
        return self.cache / "comments"


#: No date floor by default. Before about 2017 timesforthetimes prints the
#: answer and the wordplay but not the clue, and those years still carry the
#: numbers and letter-counts a grid is rebuilt from, so they are worth the
#: bytes. `--since` bounds a spot-check.
BLOGS = {b.name: b for b in (
    Blog("timesforthetimes", "https://timesforthetimes.co.uk/wp-json/wp/v2/",
         {11: "Daily Cryptic", 12: "Quick Cryptic", 21: "Weekend Cryptic",
          14: "Jumbo Cryptic", 13: "Mephisto", 24: "Monthly Club Special",
          26: "Other Crosswords"}),
    # A prize puzzle's hints go up on its print day under a Hints category,
    # and their post date is what dates it: its review follows entries closing.
    Blog("bigdave44", "https://bigdave44.com/wp-json/wp/v2/",
         {43: "DT Cryptic Crosswords", 11: "Toughie Crosswords",
          71: "ST Cryptic Crosswords", 7625: "Sunday Toughie Crosswords",
          24: "Saturday Hints", 26: "Sunday Hints", 7734: "Sunday Toughie Hints"},
         # Readers give their own stars in a comment ("2*/4*"), one person once: tools/enjoyment_gather.py.
         comment_fields="id,post,parent,author_name,date,content", comments_from=date(2009, 1, 1)),
)}

#: Not in BLOGS: those are the blogs this file's command walks. Its categories are looked up by name at each run.
FIFTEENSQUARED = Blog("fifteensquared", "https://fifteensquared.net/wp-json/wp/v2/",
                      fields="id,date,link,title,content,categories", ascii=True, fills_holes=True)


def get(url):
    """(parsed JSON, response headers). A 200 whose body is not JSON (an empty
    or half-sent answer the site gives now and then) is retried like a dropped
    connection or a busy server's 429 or 5xx (a 503 failed a whole scheduled
    run, 2026-11-17); see tools/http_fetch.py, which also paces the blogs. What
    outlasts the retries and is the site's doing is downloads.SourceUnavailable,
    a deferral; any other HTTP error, or a malformed URL, stays what it is."""
    try:
        reply = http_fetch.polite_reply(url, parse=json.loads)
    except urllib.error.HTTPError as e:
        if e.code in http_fetch.RETRY_STATUSES:
            raise downloads.SourceUnavailable(f"{url} -> HTTP {e.code} after every retry") from e
        raise
    except json.JSONDecodeError as e:
        raise downloads.SourceUnavailable(f"{url} answered with a body that is not JSON after every retry ({e})") from e
    except http.client.InvalidURL:
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
        raise downloads.SourceUnavailable(f"{url} unreachable after every retry ({type(e).__name__}: {e})") from e
    return reply.value, reply.headers


def store(directory, key, payload, ascii=True):
    """Write <directory>/<key>.json aside and rename it in: a killed run never leaves a half-written file the
    next would treat as already fetched, and blog_facts reads posts while a walk runs."""
    directory.mkdir(parents=True, exist_ok=True)
    tmp = directory / f".{key}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(payload, ensure_ascii=ascii), encoding="utf-8")
    tmp.replace(directory / f"{key}.json")


def cached_ids(blog):
    """The ids cached, off the SSD manifest fetch_category appends to."""
    downloads.require_disk(blog.posts)
    return media_manifest.post_ids(blog.posts)


def fetch_comments(blog):
    """Every comment on the blog, one file per calendar month, oldest first.

    The API stops serving a walk by page number after about 11,600 rows, with
    a short page and no error, so the walk goes a month at a time instead. A
    month before the newest one on disk is final; that one and every month
    after it are refetched."""
    blog.comments.mkdir(parents=True, exist_ok=True)
    have = sorted(media_manifest.comment_keys(blog.comments))
    month = date.fromisoformat(have[-1] + "-01") if have else blog.comments_from
    today = datetime.now(UTC).date()
    while month <= today:
        after = month.replace(month=month.month % 12 + 1,
                              year=month.year + (month.month == 12))
        rows, page = [], 1
        while True:
            url = (f"{blog.api}comments?per_page=100&page={page}&order=asc"
                   f"&orderby=date&after={month}T00:00:00&before={after}T00:00:00"
                   f"&_fields={blog.comment_fields}")
            try:
                got, headers = get(url)
            except urllib.error.HTTPError as e:
                raise FetchError(f"comments {month:%Y-%m} page {page}: HTTP {e.code}") from e
            rows += got
            total = int(headers.get("X-WP-Total") or 0)
            if not got or page >= int(headers.get("X-WP-TotalPages") or 0):
                break
            page += 1
        if len({r["id"] for r in rows}) != len(rows):
            raise FetchError(f"comments {month:%Y-%m}: duplicate ids across pages")
        if len(rows) != total:
            # X-WP-Total also counts comments on posts an anonymous reader
            # cannot read, which the API drops from each page after paging.
            # The same count restricted to the posts the walk saw has no
            # hidden rows in it, so it must equal what was served.
            posts = ",".join(map(str, sorted({r["post"] for r in rows})))
            _, h = get(f"{blog.api}comments?per_page=1&post={posts}"
                       f"&after={month}T00:00:00&before={after}T00:00:00&_fields=id")
            visible = int(h.get("X-WP-Total") or 0)
            if len(rows) != visible:
                raise FetchError(f"comments {month:%Y-%m}: served {len(rows)} rows, "
                                 f"the API counts {visible} on the same posts")
            print(f"  comments {month:%Y-%m}: {len(rows)} rows; "
                  f"{total - len(rows)} more are on posts the API hides", flush=True)
        store(blog.comments, f"{month:%Y-%m}", rows)
        media_manifest.record_comments(blog.comments, f"{month:%Y-%m}")
        print(f"  comments {month:%Y-%m}", flush=True)
        month = after
    return len(media_manifest.comment_keys(blog.comments))


class FetchError(Exception):
    """The API refused a page, so the category's walk did not finish."""


def fetch_category(blog, cid, name, since=None, pages_cap=None, full=False, ask=None):
    """Walk one category newest first, and stop at the first page that is
    already wholly cached: everything older than it was cached by an earlier
    walk. That makes a top-up one page per category rather than the whole
    archive, which at the crawl delay is twenty-odd minutes.

    A blog with `fills_holes` stops there only past the first page and once the
    cache holds every full page's worth of the category. `full` walks every
    page, for a cache an interrupted walk left with a hole below its newest
    page. `pages_cap` is an explicit spot-check bound, never a top-up: a default
    that caps pages truncates the archive without ever saying so.

    `ask(query)` is (posts, total pages) for one page, for a caller with its own
    handling of a refused page; by default a refusal is FetchError. Returns how
    many posts were new.
    """
    have = cached_ids(blog)
    held = (sum(cid in r["categories"] for r in media_manifest.posts(blog.posts).values())
            if blog.fills_holes else None)
    page, total_pages, new = 1, 1, 0

    def from_api(query):
        try:
            posts, headers = get(blog.api + "posts?" + urllib.parse.urlencode(query))
        except urllib.error.HTTPError as e:
            raise FetchError(f"{name} page {page}: HTTP {e.code} {e.reason}") from e
        pages = int(headers.get("X-WP-TotalPages") or 1)
        if page == 1:
            span = f" since {since}" if since else ""
            print(f"  {name}: {headers.get('X-WP-Total')} posts{span}, {pages} page(s)", flush=True)
        return posts, pages

    while page <= total_pages and (pages_cap is None or page <= pages_cap):
        query = {
            "categories": cid, "per_page": 100, "page": page,
            "orderby": "date", "order": "desc", "_fields": blog.fields,
        }
        if since:
            query["after"] = since + "T00:00:00"
        posts, total_pages = (ask or from_api)(query)
        if not posts:
            break
        fresh = [p for p in posts if p["id"] not in have]
        for p in posts:
            # A post edited since it was cached (retitled, corrected) is stored
            # again from the page already in hand, and read again by its parsers.
            edited = p["id"] in have and media_manifest.edited_recently(blog.posts, p)
            if edited or p["id"] not in have:
                store(blog.posts, p["id"], p, blog.ascii)
                media_manifest.record_post(blog.posts, p)
                have.add(p["id"])
            if edited:
                print(f"  {name}: post {p['id']} was edited, cached again", flush=True)
        caught_up = held is None or (page > 1 and held + new >= 100 * (total_pages - 1))
        if not fresh and not full and caught_up:
            break
        new += len(fresh)
        print(f"  {name} page {page}/{total_pages}: +{len(fresh)} new", flush=True)
        page += 1
    if pages_cap is not None and pages_cap < total_pages and page > pages_cap:
        print(f"  {name}: STOPPED at --pages {pages_cap} of {total_pages} pages", flush=True)
    return new


def fetch_categories(blog):
    """Cache the blog's category list as {id: name}. A post names its setter
    by category on bigdave44, and new setters arrive as new categories."""
    names, page = {}, 1
    while True:
        q = urllib.parse.urlencode({"per_page": 100, "page": page, "_fields": "id,name,parent"})
        cats, headers = get(blog.api + "categories?" + q)
        names.update({c["id"]: {"name": c["name"], "parent": c["parent"]} for c in cats})
        if page >= int(headers.get("X-WP-TotalPages") or 1):
            break
        page += 1
    store(blog.cache, "categories", names, blog.ascii)


def status(blog):
    ids = cached_ids(blog)
    print(f"{len(ids)} post(s) cached in {blog.posts}")
    if not ids:
        return
    by_cat, years = {}, {}
    for p in blog.posts.glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        for c in d.get("categories", []):
            by_cat[c] = by_cat.get(c, 0) + 1
        years[d["date"][:4]] = years.get(d["date"][:4], 0) + 1
    for c, n in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        print(f"  {n:>6}  {blog.categories.get(c, 'category ' + str(c))}")
    print("  years: " + ", ".join(f"{y}:{n}" for y, n in sorted(years.items())))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("blog", choices=sorted(BLOGS))
    ap.add_argument("--since",
                    help="earliest post date to fetch (default: the whole archive)")
    ap.add_argument("--category", action="append",
                    help="one category name; repeatable, default all puzzle ones")
    ap.add_argument("--pages", type=int,
                    help="stop after N pages per category — a spot-check, not a top-up")
    ap.add_argument("--full", action="store_true",
                    help="walk every page, not just down to the first cached one")
    ap.add_argument("--status", action="store_true", help="what is cached, then exit")
    ap.add_argument("--comments", action="store_true",
                    help="top up the readers' comments instead of the posts")
    a = ap.parse_args()
    blog = BLOGS[a.blog]

    blog.posts.mkdir(parents=True, exist_ok=True)
    if a.status:
        status(blog)
        return 0

    if a.comments:
        try:
            last = fetch_comments(blog)
        except downloads.SourceUnavailable as e:
            print(f"deferred: fetch_wp_blog {blog.name} --comments: {e}", file=sys.stderr)
            return downloads.DEFERRED_RC
        except FetchError as e:
            print(f"ERROR: fetch_wp_blog {blog.name} --comments: {e}", file=sys.stderr)
            return 1
        print(f"comments: {last} month(s) on disk")
        return 0

    wanted = blog.categories
    if a.category:
        names = {n.lower(): c for c, n in blog.categories.items()}
        try:
            wanted = {names[n.lower()]: n for n in a.category}
        except KeyError as e:
            print(f"unknown category {e}; known: {', '.join(blog.categories.values())}")
            return 2

    before = len(cached_ids(blog))
    failed, deferred = [], []
    for cid, name in wanted.items():
        try:
            fetch_category(blog, cid, name, a.since, a.pages, a.full)
        except downloads.SourceUnavailable as e:
            deferred.append(str(e))
        except FetchError as e:
            failed.append(str(e))
    try:
        fetch_categories(blog)
    except downloads.SourceUnavailable as e:
        deferred.append(f"categories: {e}")
    except urllib.error.HTTPError as e:
        failed.append(f"categories: {e}")
    after = len(cached_ids(blog))
    print(f"cached {after} post(s), {after - before} new")
    for why in failed:
        print(f"ERROR: fetch_wp_blog {blog.name}: {why}", file=sys.stderr)
    for why in deferred:
        print(f"deferred: fetch_wp_blog {blog.name}: {why}", file=sys.stderr)
    if failed:
        return 1
    return downloads.DEFERRED_RC if deferred else 0


if __name__ == "__main__":
    sys.exit(main())
