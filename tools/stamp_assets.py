#!/usr/bin/env python3
"""Cache-bust asset URLs with content hashes.

GitHub Pages serves app.css/app.js with `cache-control: max-age=14400`, so a
phone can keep showing a four-hour-old stylesheet even after a reload. Rewriting
the references as `app.css?v=<hash>` makes every deploy a new URL, so changes
show up on the next load with no hard refresh.

The social card is an asset like any other: Discord, Slack, iMessage and
Twitter cache an unfurl against the image URL, so a new picture at an unchanged
URL is never seen. A cache you cannot purge is a cache you have to out-name. So every static file whose URL is written into a
page is stamped, and `--check` sweeps the generated pages too: an unstamped
reference is a fix that will not reach anyone who has already seen the old one.

Stamping happens at build time, not in the repository. The committed
index.html carries bare `app.js` / `app.css` references: a hash written into a
tracked file changes on every commit that touches an asset, which is pure churn
and the one thing the nightly job's rebase conflicts in. The deploy workflow
runs this script on its own checkout, so what ships is stamped and what is
stored is not. `--unstamp` puts a working tree back to the stored form.

Usage:
  python3 tools/stamp_assets.py           # rewrite index.html
  python3 tools/stamp_assets.py --publish # the deploy: stamp, and drop its comments
  python3 tools/stamp_assets.py --check   # exit 1 if any stamp is stale
  python3 tools/stamp_assets.py --unstamp # strip stamps, for what gets committed
"""

import functools
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = ROOT / "index.html"
SITE = "https://cryptic.paultarjan.com/"
# The generated pages write these as absolute URLs and index.html as relative
# ones; both forms are stamped, so the same file is one cache entry either way.
ASSETS = ["app.css", "site.css", "app.js",
          "site.js", "landing.js", "piles.js", "abbreviations.js", "qr.js", "quotes.js", "idx.js", "sync/merge.js",
          "sync/events.js",
          "og.png", "favicon.svg", "favicon.ico", "apple-touch-icon.png"]


def _build_abbreviations():
    import build_abbreviations
    build_abbreviations.write(build_abbreviations.OUT, build_abbreviations.render())


def _web_build(*args):
    subprocess.run(["node", str(ROOT / "tools" / "web_build.js"), *args], check=True)


@functools.cache
def _build_app():
    _web_build()


# The gitignored assets a pure function of tracked files builds, so stamping a
# checkout that has never built one builds it instead of stopping: a fresh
# worktree has no abbreviations.js.
WEB_BUILT = {"app.css", "site.css", "app.js", "site.js", "landing.js", "piles.js", "qr.js"}   # tools/web_build.js
BUILDERS = {"abbreviations.js": _build_abbreviations, **dict.fromkeys(WEB_BUILT, _build_app)}
#: Built again even when on disk: a copy left from before an edit to web/
#: would be stamped, and waited for, as the current one.
REBUILT = WEB_BUILT


def digest(rel):
    # Several of these are generated and gitignored, so a clone has the page
    # that references them before it has them. Build the ones BUILDERS can;
    # for the rest say which one is missing and that it is built rather than
    # let pathlib raise about a bare path.
    path = ROOT / rel
    if rel in BUILDERS and (rel in REBUILT or not path.exists()):
        BUILDERS[rel]()
    if not path.exists():
        raise SystemExit(f"cannot stamp {rel}: it is not on disk. It is generated "
                         f"output — build it before anything stamps a page that "
                         f"references it.")
    return hashlib.md5(path.read_bytes()).hexdigest()[:8]


def asset_url(rel, base=""):
    """The stamped URL for an asset — for pages generated whole, which are
    written correctly in the first place rather than rewritten afterwards."""
    return f"{base}{rel}?v={digest(rel)}"


def ref(rel):
    """Matches a quoted reference to `rel`, absolute or relative (from the root
    or from a page further down, "../../"), stamp or not."""
    return re.compile(r'(["\'])((?:' + re.escape(SITE) + r'|(?:\.\./)+)?)'
                      + re.escape(rel) + r'(\?v=[0-9a-f]+)?\1')


def stamp(text):
    for rel in ASSETS:
        text = ref(rel).sub(
            lambda m: f'{m.group(1)}{m.group(2)}{rel}?v={digest(rel)}{m.group(1)}',
            text)
    return text


def unstamp(text):
    """The inverse of stamp(): the form index.html is stored in."""
    for rel in ASSETS:
        text = ref(rel).sub(lambda m: f'{m.group(1)}{m.group(2)}{rel}{m.group(1)}', text)
    return text


def unstamped(path):
    """Asset references on a page that carry no ?v= — i.e. URLs that will go on
    serving whatever a cache already holds, however often the bytes change."""
    text = path.read_text(encoding="utf-8")
    return [rel for rel in ASSETS
            if any(not m.group(3) for m in ref(rel).finditer(text))]


def pages():
    """Every published page. tools/ is skipped: og_card.html is the source the
    social card is rendered from, not something a browser ever loads."""
    return sorted(p for p in ROOT.glob("**/*.html")
                  if "tools" not in p.relative_to(ROOT).parts)


def main():
    original = INDEX_HTML.read_text(encoding="utf-8")
    if "--unstamp" in sys.argv:
        bare = unstamp(original)
        if bare != original:
            INDEX_HTML.write_text(bare, encoding="utf-8")
            print("unstamped index.html")
        else:
            print("index.html carries no stamps")
        return 0
    stamped = stamp(original)
    if "--check" in sys.argv:
        if stamped != original:
            print("STALE: index.html asset stamps are out of date — "
                  "run python3 tools/stamp_assets.py")
            return 1
        bare = [(p.relative_to(ROOT), rels) for p in pages()
                if (rels := unstamped(p))]
        if bare:
            for page, rels in bare:
                print(f"UNSTAMPED: {page} references {', '.join(rels)} "
                      "with no ?v= — caches will keep serving the old bytes")
            print("Generated pages: fix asset_url() use in "
                  "tools/build_seo_pages.py. Hand-written: run stamp_assets.py.")
            return 1
        print("asset stamps up to date")
        return 0
    if stamped != original:
        INDEX_HTML.write_text(stamped, encoding="utf-8")
        print("stamped: " + ", ".join(f"{a}?v={digest(a)}" for a in ASSETS))
    else:
        print("asset stamps already up to date")
    # Only on the deploy's own checkout: --unstamp cannot put comments back.
    if "--publish" in sys.argv:
        _web_build("--html", str(INDEX_HTML))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
