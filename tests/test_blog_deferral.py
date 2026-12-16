#!/usr/bin/env python3
# A blog that will not answer properly defers its unit; our own bugs still fail it. And a runner
# whose cache held no posts builds an empty manifest instead of a traceback.
#
#     python3 tests/test_blog_deferral.py
#
# On 2026-12-16 the daily genius and azed units ran cold, asked fifteensquared for its category
# list, were answered with a non-JSON body four times and died on a JSONDecodeError traceback
# (rc 1, a red run); the manifest step before them died on a missing posts folder. Everything
# here is a temp cache and a local HTTP server on a free port; nothing touches the real site.
import errno
import http.client
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TMP = tempfile.mkdtemp()
os.environ["CT_DOWNLOADS"] = TMP
import _path  # puts tools/ on sys.path

fails = 0


def check(what, expected, got):
    global fails
    if expected == got:
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: expected [{expected}], got [{got}]")
        fails += 1


def outcome(fn, *args):
    """The exception class name fn raised, else 'returned'."""
    try:
        fn(*args)
        return "returned"
    except SystemExit as e:
        return f"SystemExit({e.code})"
    except BaseException as e:
        return type(e).__name__


class Site(http.server.BaseHTTPRequestHandler):
    status, body = 200, b""

    def do_GET(self):
        self.send_response(Site.status)
        self.send_header("Content-Length", str(len(Site.body)))
        self.end_headers()
        self.wfile.write(Site.body)

    def log_message(self, *a):
        pass


try:
    import downloads
    import fetch_fifteensquared as fsq
    import fetch_wp_blog as wp
    import http_fetch
    import media_manifest

    # Local site, no waiting between attempts.
    server = http.server.HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fsq.BASE = f"http://127.0.0.1:{server.server_port}/wp-json/wp/v2"
    http_fetch.DEFAULTS["backoff"] = (0, 0)

    # 1. What outlasts the retries and is the site's doing is a deferral.
    Site.status, Site.body = 200, b""
    check("an empty 200 after every retry is SourceUnavailable",
          "SourceUnavailable", outcome(fsq.get, "categories"))
    Site.body = b"<html>Just a moment...</html>"
    check("a challenge page is too", "SourceUnavailable", outcome(fsq.get, "categories"))
    Site.status, Site.body = 503, b"down"
    check("a 503 that stays is too", "SourceUnavailable", outcome(fsq.get, "categories"))
    Site.status, Site.body = 429, b"slow down"
    check("and a 429", "SourceUnavailable", outcome(fsq.get, "categories"))
    fsq.BASE = "http://127.0.0.1:9/wp-json/wp/v2"   # nothing listens on the discard port
    check("an unreachable site is too", "SourceUnavailable", outcome(fsq.get, "categories"))
    fsq.BASE = f"http://127.0.0.1:{server.server_port}/wp-json/wp/v2"

    # 2. What is ours stays a failure.
    Site.status, Site.body = 403, b"forbidden"
    check("a 403 (the User-Agent trap) still ends the run", "SystemExit", outcome(fsq.get, "categories")[:10])
    Site.status, Site.body = 404, b"gone"
    check("a 404 still ends the run", "SystemExit", outcome(fsq.get, "categories")[:10])
    real_base = fsq.BASE
    fsq.BASE = "http://127.0.0.1:%d/wp-json/wp/v2 bad"  # a space in the URL: ours, never retried
    check("a malformed URL is not a deferral", "InvalidURL", outcome(fsq.get, "categories"))
    fsq.BASE = real_base
    Site.status, Site.body = 200, json.dumps([{"id": 7, "slug": "guardian"}]).encode()  # no "name"
    check("a changed JSON shape is a KeyError, not a deferral", "KeyError", outcome(fsq.resolve_categories))
    Site.body = json.dumps({"not": "a list"}).encode()
    check("a changed JSON type is not a deferral either",
          False, outcome(fsq.resolve_categories) == "SourceUnavailable")

    # 3. The held copy of the category list answers without the site; with none, the site's silence defers.
    held = {k: i for i, k in enumerate(fsq.CATEGORIES, 1)}
    fsq.CACHE.mkdir(parents=True, exist_ok=True)
    (fsq.CACHE / "categories.json").write_text(json.dumps(held), encoding="utf-8")
    real_polite = http_fetch.polite_reply
    http_fetch.polite_reply = lambda *a, **k: (_ for _ in ()).throw(AssertionError("asked the site"))
    try:
        check("a held category list is used, the site not asked", held, fsq.cached_categories())
    finally:
        http_fetch.polite_reply = real_polite
    (fsq.CACHE / "categories.json").unlink()
    Site.status, Site.body = 200, b""
    check("no held list and a silent site: SourceUnavailable", "SourceUnavailable", outcome(fsq.cached_categories))
    (fsq.CACHE / "categories.json").write_text("{not json", encoding="utf-8")
    check("a corrupt held list is our bug: a JSON error, not a deferral",
          "JSONDecodeError", outcome(fsq.cached_categories))
    (fsq.CACHE / "categories.json").unlink()

    # 4. deferrable() turns it into rc 75; anything else still raises.
    def silent():
        fsq.cached_categories()
    check("deferrable returns 75 for a silent blog", 75, downloads.deferrable(silent))
    check("and 75 is DEFERRED_RC", downloads.DEFERRED_RC, 75)
    check("deferrable lets a bug through", "ZeroDivisionError", outcome(downloads.deferrable, lambda: 1 / 0))

    # 4b. fetch_wp_blog.py the same: bigdave44 answered non-JSON four times and turned its fetch red (2026-12-16).
    local = f"http://127.0.0.1:{server.server_port}/wp-json/wp/v2/posts"
    for status, body in ((200, b""), (200, b"<html>Just a moment...</html>"), (503, b"down"), (429, b"slow down")):
        Site.status, Site.body = status, body
        check(f"fetch_wp_blog.get: {status} {body[:6]!r} that stays is a deferral", "SourceUnavailable", outcome(wp.get, local))
    for status in (400, 403, 404):   # 400 is "past the last page": callers read its code
        Site.status, Site.body = status, b"no"
        check(f"fetch_wp_blog.get: a {status} stays an HTTPError", "HTTPError", outcome(wp.get, local))
    check("fetch_wp_blog.get: a malformed URL is ours", "InvalidURL", outcome(wp.get, "http://127.0.0.1:%d/x bad"))

    def wp_main(**fakes):
        """main()'s status for one blog with its fetchers faked; argv and the fetchers are put back."""
        held, argv = {k: getattr(wp, k) for k in fakes}, sys.argv
        sys.argv = ["fetch_wp_blog.py", "bigdave44"]
        for k, v in fakes.items():
            setattr(wp, k, v)
        try:
            return wp.main()
        finally:
            sys.argv = argv
            for k, v in held.items():
                setattr(wp, k, v)

    def raises(e):
        def fake(*a):
            raise e
        return fake
    quiet, bad = raises(downloads.SourceUnavailable("silent")), raises(wp.FetchError("HTTP 403"))
    fine = {"cached_ids": lambda blog: {}, "fetch_category": lambda *a: None, "fetch_categories": lambda *a: None}
    check("main: all well is 0", 0, wp_main(**fine))
    check("main: a silent blog is 75", 75, wp_main(**{**fine, "fetch_category": quiet}))
    check("main: a silent category list is 75", 75, wp_main(**{**fine, "fetch_categories": quiet}))
    check("main: a real failure beside a silence is 1", 1, wp_main(**{**fine, "fetch_category": bad, "fetch_categories": quiet}))

    # 5. Uncaught, in a fresh process: exit 75 with one quiet line, no traceback; a bug exits 1 with one.
    def run(code):
        return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, 'tools'); import downloads; {code}"],
                              capture_output=True, text=True, cwd=REPO, env=dict(os.environ))
    p = run("raise downloads.SourceUnavailable('blog did not answer')")
    check("an uncaught SourceUnavailable exits 75", 75, p.returncode)
    check("with one deferred line and no traceback",
          True, p.stderr.startswith("deferred, the source is not answering") and "Traceback" not in p.stderr)
    p = run("raise ValueError('a bug')")
    check("an uncaught bug exits 1 with its traceback", (1, True), (p.returncode, "Traceback" in p.stderr))

    # 6. fetch_fifteensquared run as a script keeps its exit 75 for the fetch workflow, and only for the site.
    check("the fetch script's UNREACHABLE is the one deferred status", downloads.DEFERRED_RC, fsq.UNREACHABLE)

    # 7. A runner whose cache has no posts or comments folder: an empty manifest, not a traceback.
    import io
    posts, comments = Path(TMP) / "someblog" / "posts", Path(TMP) / "someblog" / "comments"
    check("the folder is missing", False, posts.exists())
    out = io.StringIO()
    check("a missing posts folder builds an empty manifest", [], media_manifest.build_posts(posts, out=out))
    check("which is built, and has no posts", (True, {}), (media_manifest.built(media_manifest.posts_name(posts)),
                                                          media_manifest.posts(posts)))
    check("a missing comments folder too", [], media_manifest.build_comments(comments, out=io.StringIO()))
    proc = subprocess.run([sys.executable, "tools/media_manifest.py", "build", "posts-fifteensquared"],
                          capture_output=True, text=True, cwd=REPO, env=dict(os.environ))
    check("the workflow's own command, with no posts folder, succeeds",
          (0, False), (proc.returncode, "Traceback" in proc.stderr))
    # ... and it still lists what is there.
    posts.mkdir(parents=True)
    (posts / "12.json").write_text(json.dumps({"id": 12, "date": "2026-01-02T00:00:00", "link": "x",
                                                 "title": {"rendered": "t"}, "content": {"rendered": ""},
                                                 "categories": [3]}), encoding="utf-8")
    check("a folder with a post lists it", [12], [r["id"] for r in media_manifest.build_posts(posts, out=io.StringIO())])
    # Only a missing folder is empty: a failed listing (a stale share) is raised, not read as "no posts".
    real_scandir = os.scandir

    def stale(path):
        raise OSError(errno.ESTALE, "Stale file handle", os.fspath(path))
    os.scandir = stale
    try:
        check("a stale listing is not an empty folder", "OSError", outcome(media_manifest.build_posts, posts))
    finally:
        os.scandir = real_scandir
finally:
    shutil.rmtree(TMP, ignore_errors=True)

if fails:
    print(f"{fails} failure(s)")
    sys.exit(1)
print("all ok")
