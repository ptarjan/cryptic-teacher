#!/usr/bin/env python3
"""Name the published site, then check that it links up.

  python3 tools/stage_site.py --list LIST  # REPO's site, as a tar file list
  python3 tools/stage_site.py --check LIST # every link in a listed site
  python3 tools/stage_site.py              # REPO -> REPO/_site, linked
  python3 tools/stage_site.py SRC OUT      # any built tree

.github/workflows/pages.yml uploads the site, not the checkout. The checkout also
holds tools/ and its data, the puzzle sources (puzzles/<series>/<year>/<id>.json,
which the browser never reads: it loads the flat puzzles/<id>.js shim built from
each one, so no PUBLISH glob reaches into a series folder),
docs, scratch and the card manifest. None of it is part of the site. So the
site is what PUBLISH names and nothing else, and a new directory has to be
named here to ship.

A file PUBLISH forgets is caught rather than silently 404ing: every src=, href=
and og:image in every published page, and every file puzzles/index.json names,
has to resolve inside the site, or this exits 1 listing what is missing.

The build uses --list and --check, not the _site/ tree: hard-linking ~138k
files into _site/ (67k directories) was 23s of a 45s step (run 38385716791),
for a tree whose only reader was tar. --list writes what tar should archive
(the directories, then the files, each ./-relative to REPO), so tar reads the
checkout itself; --check reads the pages where they are. The link check is
its own invocation so the workflow can run it beside the upload.

The shims ship gzipped. Pages counts the artifact's files uncompressed against
its 1 GB, and the ~45k shims were ~530 MB of it; gzip -9 takes them to ~180 MB
(0.335 of raw, measured 10-13 over the whole corpus). Pages cannot serve a
.gz with Content-Encoding, so only a file the app fetches itself can ship
compressed: app.js fetches puzzles/<id>.js.gz and inflates it in the page
(DecompressionStream, or inflate.js where a browser lacks it). So the site
carries puzzles/<id>.js.gz in place of puzzles/<id>.js; the .js stays in the
checkout for file:// and every tool and harness that reads it. Each .gz is
written beside its shim and rewritten only when the shim's bytes change
(SHIM_GZ_MANIFEST, cached with the shims), so a deploy compresses only what
moved.
"""
import fnmatch
import gzip
import hashlib
import json
import os
import posixpath
import re
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import parallel  # the pages across the cores

REPO = Path(__file__).resolve().parent.parent
ORIGIN = "https://cryptic.paultarjan.com"

# Globs relative to the repo root. Root-level globs are by type so that a new
# icon or script at the root ships without an edit here; *.md does not match.
PUBLISH = [
    "CNAME", "*.html", "*.js", "*.css", "*.png", "*.ico", "*.svg", "*.xml",
    "*.txt", "*.webmanifest",
    "vendor/*", "sync/*.js",
    "og/*.png", "og/page/*.png",
    "learn/index.html", "abbreviations/index.html", "indicators/index.html",
    "difficulty/index.html", "enjoyment/index.html", "progress/index.html",
    "difficulty/*/index.html", "enjoyment/*/index.html", "setters/index.html", "setters/*/index.html",
    "showcase/index.html", "showcase/*/index.html",
    "puzzles/index.html", "puzzles/index.json", "puzzles/*.js",
    "puzzles/idx/*",
    "puzzles/*/index.html", "puzzles/series/**/*",
]

# A puzzle's shim, which ships as SHIM.gz; no other .js is published there.
SHIM = re.compile(r"puzzles/[^/]+\.js")
# md5 of each shim's bytes as of its .gz: not published (no PUBLISH glob).
SHIM_GZ_MANIFEST = "puzzles/shims.gz.json"

LINK = re.compile(r'''\b(?:src|href)="([^"]*)"|'''
                  r'''property="og:image"\s+content="([^"]*)"''')


_WILD = re.compile(r"[*?\[]")


def _walk(src, parts, rel, listing, found):
    """Add to found every file under src/rel that the glob segments parts
    name. Like Path.glob: * matches any name (dotfiles too), ** any depth of
    real directories, and a file is a symlink's target if it points at one.
    listing(dir) is one os.scandir per directory, kept, so the four
    puzzles/ globs read the 90k-entry folder once and stat nothing: the
    kind of an entry comes with the listing."""
    if not parts:
        return
    head, rest = parts[0], parts[1:]
    here = f"{rel}/{head}" if rel else head
    if head == "**":
        _walk(src, rest, rel, listing, found)
        for name, entry in listing(rel):
            if entry.is_dir(follow_symlinks=False):
                _walk(src, parts, f"{rel}/{name}" if rel else name, listing, found)
        return
    if not _WILD.search(head):
        if rest:
            if (src / here).is_dir():
                _walk(src, rest, here, listing, found)
        elif (src / here).is_file():
            found.add(here)
        return
    match = re.compile(fnmatch.translate(head)).match
    for name, entry in listing(rel):
        if not match(name):
            continue
        child = f"{rel}/{name}" if rel else name
        if rest:
            if entry.is_dir():
                _walk(src, rest, child, listing, found)
        elif entry.is_file():
            found.add(child)


def select(src):
    """The published files under src, as sorted relative paths with /."""
    cache = {}

    def listing(rel):
        if rel not in cache:
            try:
                with os.scandir(src / rel if rel else src) as it:
                    cache[rel] = [(e.name, e) for e in it]
            except OSError:
                cache[rel] = []
        return cache[rel]

    found = set()
    # Two globs may name one file (puzzles/*/index.html and
    # puzzles/series/**/* both match puzzles/series/index.html): a set.
    for pattern in PUBLISH:
        _walk(src, pattern.split("/"), "", listing, found)
    return sorted(found)


#: (src, manifest) for gzip_shim(), set by publish() before its workers fork.
_GZ = None


def gzip_shim(rel):
    """Write src/rel.gz unless the manifest says it already holds rel's
    bytes; (rel, md5 of rel)."""
    src, manifest = _GZ
    js = f"{src}/{rel}"
    gz = js + ".gz"
    # A .gz newer than its shim, with the shim's digest on record, was made
    # from these bytes: a shim written since (a changed puzzle) is newer than
    # the .gz and is read. ~90k shims are ~500MB to read and hash on every
    # deploy otherwise. tar keeps whole seconds, which keeps the order.
    # Plain os.stat on str paths: Path.stat() costs several times as much per
    # call, and this runs 180k times.
    known = manifest.get(rel)
    if known:
        try:
            if os.stat(gz).st_mtime >= os.stat(js).st_mtime:
                return rel, known
        except OSError:
            pass
    with open(js, "rb") as f:
        data = f.read()
    digest = hashlib.md5(data).hexdigest()
    if manifest.get(rel) != digest or not os.path.isfile(gz):
        tmp = gz + ".tmp"
        # mtime=0: the same shim always makes the same bytes.
        with open(tmp, "wb") as f:
            f.write(gzip.compress(data, 9, mtime=0))
        os.replace(tmp, gz)
    return rel, digest


def published(rel):
    """The path rel is published at: a shim as its .gz."""
    return rel + ".gz" if SHIM.fullmatch(rel) else rel


def publish(src):
    """select(src) with every shim swapped for its .gz, compressing the
    shims whose .gz is missing or stale."""
    global _GZ
    t0 = time.monotonic()
    files = select(src)
    print(f"stage_site: selected {len(files)} files in {time.monotonic() - t0:.1f}s", file=sys.stderr)
    shims = [f for f in files if SHIM.fullmatch(f)]
    if not shims:
        return files
    path = src / SHIM_GZ_MANIFEST
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    _GZ = src, manifest
    try:
        done = dict(parallel.pmap(gzip_shim, shims, chunksize=512))
    finally:
        _GZ = None
    path.write_text(json.dumps(done, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    print(f"stage_site: {len(shims)} shims' .gz checked by {time.monotonic() - t0:.1f}s", file=sys.stderr)
    return sorted(published(f) for f in files)


def stage(src, out):
    """Link PUBLISH into out; the set of paths staged, relative, with /."""
    if out.exists():
        shutil.rmtree(out)
    staged, made = set(publish(src)), set()
    for rel in staged:
        dest = out / rel
        if dest.parent not in made:
            dest.parent.mkdir(parents=True, exist_ok=True)
            made.add(dest.parent)
        try:
            os.link(src / rel, dest)
        except OSError:
            shutil.copy2(src / rel, dest)
    return staged


def tar_list(files):
    """files as a `tar --no-recursion -T` list: every directory, parents
    first, then the files, each ./-relative, as tar of a staged tree wrote."""
    dirs = {"."}
    for rel in files:
        d = posixpath.dirname(rel)
        while d and d not in dirs:
            dirs.add(d)
            d = posixpath.dirname(d)
    return ["./" if d == "." else f"./{d}" for d in sorted(dirs)] + [f"./{rel}" for rel in files]


def read_list(path):
    """The files a tar_list() names, relative, with /: every entry but the
    directories, which are exactly the entries some other entry sits in."""
    entries = {line[2:] for line in Path(path).read_text(encoding="utf-8").splitlines()
               if line != "./"}
    return entries - {posixpath.dirname(e) for e in entries}


def target(page, url):
    """The staged path a link on page (itself a staged path) asks for, or None
    if it is off-site."""
    if url.startswith(ORIGIN):
        url = url[len(ORIGIN):] or "/"
    parts = urlsplit(url)
    if parts.scheme or parts.netloc or not parts.path:
        return None
    path = unquote(parts.path)
    joined = path if path.startswith("/") else posixpath.join(posixpath.dirname(page), path)
    t = posixpath.normpath("/" + joined).lstrip("/")
    return posixpath.join(t, "index.html") if path.endswith("/") or not t else t


#: (out, staged, verdicts) for page_missing(), set by check() before its workers fork.
_CHECK = None


LINK_BYTES = re.compile(LINK.pattern.encode())


def _rooted(url):
    """True if url names the same file from every page."""
    return url.startswith("/") or url.startswith(ORIGIN + "/") or url == ORIGIN


def page_missing(page):
    """The broken links on one staged page, as check() reports them."""
    out, staged, seen = _CHECK
    with open(out / page, "rb") as f:
        raw = f.read()
    missing = []
    page_dir = posixpath.dirname(page)
    for m in LINK_BYTES.finditer(raw):
        # Matched on bytes (no decode of the whole page); the URL between two
        # ASCII quotes decodes the same alone as in place.
        url = (m.group(1) if m.group(1) is not None else m.group(2)).decode("utf-8", "replace")
        # The nav links of every page are the same few dozen: a rooted URL
        # does not depend on the page, so one verdict serves them all.
        # Verdicts are kept per worker.
        where = "" if _rooted(url) else page_dir
        key = where, url
        ok = seen.get(key)
        if ok is None:
            t = target(posixpath.join(where, "x"), url)
            ok = seen[key] = t is None or t in staged
        if not ok:
            missing.append(f"{page} -> {url}")
    return missing


def check(out, staged):
    """Every broken link in the staged site, as 'page -> url' lines. A link
    to a directory without its trailing slash counts as broken on purpose:
    Pages answers it with a redirect, not the page."""
    global _CHECK
    _CHECK = out, staged, {}
    pages = sorted(p for p in staged if p.endswith(".html"))
    missing = [line for lines in parallel.pmap(page_missing, pages) for line in lines]
    _CHECK = None
    index = json.loads((out / "puzzles/index.json").read_text(encoding="utf-8"))
    for p in index["puzzles"] + index.get("unlisted", []):
        if published(f"puzzles/{p['file']}") not in staged:
            missing.append(f"puzzles/index.json -> {published('puzzles/' + p['file'])}")
    return missing


def report(where, missing):
    if missing:
        print(f"stage_site: {len(missing)} link(s) in {where} point at nothing "
              "(a file PUBLISH does not name, or a page linking a file that "
              "was never built):", file=sys.stderr)
        for line in missing[:50]:
            print("  " + line, file=sys.stderr)
        return 1
    return 0


def main(argv):
    if argv[:1] == ["--list"] and len(argv) == 2:
        t0 = time.monotonic()
        files = publish(REPO)
        Path(argv[1]).write_text("".join(f"{line}\n" for line in tar_list(files)), encoding="utf-8")
        print(f"stage_site: {len(files)} files listed in {argv[1]} in {time.monotonic() - t0:.1f}s")
        return 0
    if argv[:1] == ["--check"] and len(argv) == 2:
        t0 = time.monotonic()
        missing = check(REPO, read_list(argv[1]))
        print(f"stage_site: checked in {time.monotonic() - t0:.1f}s")
        if report(argv[1], missing):
            return 1
        print("stage_site: every link resolves")
        return 0
    src = Path(argv[0]) if argv else REPO
    out = Path(argv[1]) if len(argv) > 1 else src / "_site"
    t0 = time.monotonic()
    staged = stage(src, out)
    t1 = time.monotonic()
    missing = check(out, staged)
    print(f"stage_site: linked in {t1 - t0:.1f}s, checked in {time.monotonic() - t1:.1f}s")
    if report(out, missing):
        return 1
    print(f"stage_site: {len(staged)} files staged in {out}, every link resolves")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
