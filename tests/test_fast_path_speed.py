#!/usr/bin/env python3
# The puzzle fast path's time is spent where nothing can be skipped without
# changing the site, so the parts that were skipped have to be exact: the
# orphan scan finds what the Path-based walk it replaced found, the page store
# is left unwritten only when the workflow will not pack it either, and a shim
# is read for its .gz only when the .gz can be stale.
import gzip
import os
import sys
import tempfile
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import build_seo_pages as b
import page_cache
import page_reuse
import puzzle_paths
import stage_site

# --- orphans(): a tree with every shape the rule names.
with tempfile.TemporaryDirectory() as d:
    root = Path(d) / "puzzles"

    def mk(rel, text):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    live = mk("times-1/index.html", "x")           # written this run
    mk("times-2/index.html", "x")                  # dead: only an index.html
    mk("times-3/index.html", "x")                  # unexpected: more than that
    mk("times-3/extra.txt", "x")
    mk("idx/a.json", "x")                          # unexpected, not dead
    mk("cryptic/2020/cryptic-1.json", "{}")        # a source folder
    mk("times-1.js", "x")                          # a file, never a candidate
    mk("series/times/2020/index.html", "x")        # dead listing
    mk("series/cryptic/2021/index.html", "x")      # written this run
    mk("series/index.html", "x")
    kept = {live, root / "series/cryptic/2021/index.html", root / "series/index.html"}
    saved = puzzle_paths.PUZZLE_DIR, puzzle_paths.puzzle_files
    puzzle_paths.PUZZLE_DIR = root
    puzzle_paths.puzzle_files = lambda *a: [root / "cryptic/2020/cryptic-1.json"]
    try:
        dead, unexpected = b.orphans(kept)
    finally:
        puzzle_paths.PUZZLE_DIR, puzzle_paths.puzzle_files = saved
    assert dead == sorted([root / "times-2", root / "series/times/2020"]), dead
    assert unexpected == sorted([root / "times-3", root / "idx"]), unexpected

# --- may_skip_save(): the workflow's Pack condition, inverted.
fp = "a" * 64
matched = f"seo-pages-{fp}-{'b' * 40}"
env = {"PAGE_STORE_MATCHED": matched, "PAGE_STORE_SKIP_UP_TO": "800"}
skip = page_cache.may_skip_save
assert skip(0, fp, env) and skip(800, fp, env), "a small render on a matching store need not save"
assert not skip(801, fp, env), "over the bar the workflow packs, so the store is written"
assert not skip(5, "c" * 64, env), "a store of another fingerprint is packed, so written"
assert not skip(5, None, env), "no fingerprint: the store is off, nothing to say"
assert not skip(5, fp, {}), "a local build always writes"
assert not skip(5, fp, {**env, "PAGE_STORE_MATCHED": ""}), "no restored store: written"
assert not skip(5, fp, {**env, "PAGE_STORE_SKIP_UP_TO": ""}), "no bar named: written"

# --- by_other_code(): the restored store can hold no page of this build only when its key names another fingerprint.
other = page_cache.by_other_code
assert other("c" * 64, env), "a store of another fingerprint: no key of it is a page's of this build"
assert not other(fp, env), "the store of this fingerprint is asked page by page"
assert not other(fp, {}) and not other(None, env), "nothing said of the store, or no fingerprint: asked"
asked = []
kept_verdict, page_reuse.reuse_verdict = page_reuse.reuse_verdict, lambda i: asked.append(i)
try:
    assert b.reuse_first(3, none_can=True) == ({}, [0, 1, 2]), "every page is left to carry or render"
finally:
    page_reuse.reuse_verdict = kept_verdict
assert asked == [0], "one page is asked, for the tables the workers share, and no other"
# none_current(): one entry whose every asset is as it was asked for is enough to ask the pages.
kept_asset, page_reuse._asset = page_reuse._asset, lambda rel: f"{rel}?v=2"
try:
    now, old = (("a.js", "a.js?v=2"),), (("a.js", "a.js?v=2"), ("b.css", "b.css?v=1"))
    assert b.none_current({"k": (old,), "l": (old,)}), "each entry holds a moved stamp"
    assert not b.none_current({"k": (old,), "l": (now,)}), "one entry is current"
    assert not b.none_current({"k": ((),)}), "a page that asked for no asset is current"
    assert b.none_current({}), "an empty store has no page to give"
    # Cards cut to their headers share one stamp, read once; whole cards are each asked.
    with tempfile.TemporaryDirectory() as d:
        kept_root, page_reuse.ROOT = page_reuse.ROOT, Path(d)
        read = []
        page_reuse._asset = lambda rel: read.append(rel) or f"{rel}?v=2"
        try:
            (Path(d) / "og").mkdir()
            cards = {i: ((("og/%d.png" % i, "og/%d.png?v=1" % i),),) for i in range(3)}
            for size, asked_of in ((24, 1), (25, 3)):
                for i in cards:
                    (Path(d) / f"og/{i}.png").write_bytes(b"x" * size)
                read.clear()
                assert b.none_current(cards), "every card's stamp moved"
                assert len(set(read)) == asked_of, f"{size}-byte cards: read {read}"
                assert not b.none_current({**cards, 3: ((("og/2.png", "og/2.png?v=2"),),)}), "one card is current"
                # A puzzle filed after the cards were cached: its stored page names a card not on disk yet.
                read.clear()
                assert b.none_current({9: ((("og/9.png", "og/9.png?v=1"),),), **cards}), "a card not on disk counts as moved"
                assert "og/9.png" not in read and len(set(read)) == asked_of, f"{size}-byte cards: read {read}"
        finally:
            page_reuse.ROOT = kept_root
finally:
    page_reuse._asset = kept_asset

# --- gzip_shim(): reads only a shim newer than its .gz.
with tempfile.TemporaryDirectory() as d:
    src = Path(d)
    (src / "puzzles").mkdir()
    rel = "puzzles/a-1.js"
    js, gz = src / rel, src / (rel + ".gz")
    js.write_text("one")
    manifest = {}
    stage_site._GZ = src, manifest
    _, digest = stage_site.gzip_shim(rel)                         # no .gz: made
    assert gzip.decompress(gz.read_bytes()) == b"one"
    manifest[rel] = digest
    os.utime(js, (1000, 1000))
    os.utime(gz, (2000, 2000))
    js.write_text("two")
    os.utime(js, (1000, 1000))                                    # bytes moved, mtime did not
    assert stage_site.gzip_shim(rel) == (rel, digest), "a shim older than its .gz is taken as unchanged"
    assert gzip.decompress(gz.read_bytes()) == b"one"
    os.utime(js, (3000, 3000))                                    # a shim written after the .gz
    _, new = stage_site.gzip_shim(rel)
    assert new != digest and gzip.decompress(gz.read_bytes()) == b"two", "a newer shim is gzipped again"
    gz.unlink()
    manifest[rel] = new
    stage_site.gzip_shim(rel)
    assert gz.is_file(), "a missing .gz is made whatever the manifest says"
    stage_site._GZ = None
print("test_fast_path_speed: all passed")
