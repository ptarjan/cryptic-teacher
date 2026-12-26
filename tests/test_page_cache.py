#!/usr/bin/env python3
# The deploy reuses last build's puzzle pages (tools/page_cache.py) unless
# something a puzzle page is made from moved. The build-wide part of that key
# is the code build_seo_pages' puzzle-page path reaches (tools/code_reach.py)
# plus the data files that code names: a fetcher, a test, the hub page's code,
# a comment or a doc leaves every page reusable; an edit to the
# page's code or to a table it reads re-renders them all.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sys
from pathlib import Path
import _path  # puts tools/ on sys.path
import builder_src
import page_cache as pc

src = open("tools/build_seo_pages.py", encoding="utf-8").read()
real_git = pc._git
base = pc.fingerprint()
assert base, "test_page_cache: no fingerprint in a checkout"

def fp(texts=None, blob_of=None):
    """The fingerprint with `texts` standing in for tools/ modules and
    `blob_of` ({path: sha}) for the index's blob of those files."""
    def git(*args):
        out = real_git(*args)
        if blob_of and args[:2] == ("ls-files", "-s"):
            lines = []
            for line in out.split("\0"):
                if line and line.split("\t", 1)[1] in blob_of:
                    meta, path = line.split("\t", 1)
                    mode, _, stage = meta.split()
                    line = f"{mode} {blob_of[path]} {stage}\t{path}"
                lines.append(line)
            out = "\0".join(lines)
        return out
    pc._git = git
    try:
        return pc.fingerprint(texts)
    finally:
        pc._git = real_git

def same(label, got):
    if got != base:
        sys.exit(f"test_page_cache: {label}: re-renders every page, should reuse them")

def moved(label, got):
    if got is None or got == base:
        sys.exit(f"test_page_cache: {label}: reuses stale pages")

def edit(old, new):
    """The builder module that holds `old`, with it replaced."""
    texts = {f.stem: f.read_text(encoding="utf-8") for f in builder_src.files(".")}
    held = [m for m, text in texts.items() for _ in range(text.count(old))]
    assert len(held) == 1, f"test_page_cache: {old!r} is in the page builder {len(held)} times, not once"
    return {held[0]: texts[held[0]].replace(old, new)}

same("the same tree twice", pc.fingerprint())
same("a comment", fp({"build_seo_pages": src + "\n# a comment\n"}))
same("the hub page's code", fp(edit("def hub_page(idx):", "def hub_page(idx, unused=None):")))
same("a fetcher nothing reaches", fp({"fetch_telegraph": "def nothing():\n    return 1\n"}))
moved("the puzzle page's code", fp(edit("def puzzle_page(puz, meta, prev_p, next_p):", "def puzzle_page(puz, meta, prev_p, next_p, unused=None):")))
# Only the page-writing half of puzzle_page_job is fingerprinted (render_page); the job's reuse,
# timing and bookkeeping, and the laps inside render_page, change no page.
same("render timing: _lap", fp(edit("    t[0] += now[0] - last[0]", "    t[0] += 0 + now[0] - last[0]")))
same("render timing: _save_times", fp(edit('    _TIMES["jobs"] += 1', '    _TIMES["jobs"] += 1 + 0')))
same("puzzle_page_job's reuse step", fp(edit('mark = _lap("reuse-check", mark)', 'mark = _lap("reuse-check", mark) or mark')))
same("reuse_first", fp(edit("def reuse_first(n, none_can=False):", "def reuse_first(n, none_can=False, unused=None):")))
# A real edit to the code that writes a page re-renders every page.
moved("render_page's code", fp(edit("    text = omit_end_tags(relative_links(page, PUZZLE_ROOT))\n    file_facts", "    text = omit_end_tags(relative_links(page, PUZZLE_ROOT)) + ' '\n    file_facts")))
moved("a new signature on render_page", fp(edit("def render_page(i, mark):", "def render_page(i, mark, unused=None):")))
moved("write_output's assertions", fp(edit("    assert_no_root_relative(p, text)", "    assert_no_root_relative(p, text + '')")))
moved("restamp", fp(edit("def restamp(path, moved, check):", "def restamp(path, moved, check, unused=None):")))
moved("clue_html", fp(edit("def clue_html(e, blog_note=True, pid=None, puz=None, anchor=None):", "def clue_html(e, blog_note=True, pid=None, puz=None, anchor=None, unused=None):")))
# The app is the files of web/app/: pages are keyed on the ladder parsed from them, not their bytes.
import app_src
Z0 = "0" * 40
for f in app_src.FILES:
    same(f"{f}, whose bytes a page does not print", fp(blob_of={f: Z0}))
# The solver's code is not in the key: a page is keyed by what the solver made
# of its puzzle (the index row's pageView), so a solver-only commit moves no key
# and only a puzzle whose view changed re-renders.
import re

def body_edit(module, name):
    """tools/<module>.py with the first `return` of `name` changed."""
    text = open(f"tools/{module}.py", encoding="utf-8").read()
    head, sep, rest = text.partition(f"def {name}(")
    assert sep, f"test_page_cache: no {module}.{name}"
    rest2 = re.sub(r"\n    return ", "\n    return 0 or ", rest, count=1)
    assert rest2 != rest, f"test_page_cache: {module}.{name} has no top-level return"
    return {module: head + sep + rest2}

same("a solver function body (wordplay)", fp(body_edit("wordplay", "slipped_run")))
same("annotation.view_puzzle's body", fp(body_edit("annotation", "view_puzzle")))
same("fetch_puzzle.with_blog_facts' body", fp(body_edit("fetch_puzzle", "with_blog_facts")))
same("indicator_keys.clue_pairs' body", fp(body_edit("indicator_keys", "clue_pairs")))
same("the row cache's cached_map", fp(body_edit("row_cache", "cached_map")))
moved("annotation.whole_answer, which a page calls itself", fp(body_edit("annotation", "whole_answer")))
import app_tables
real_source = app_tables.source
app_src = real_source()

def app_fp(text):
    app_tables.source = lambda: text
    try:
        return pc.fingerprint()
    finally:
        app_tables.source = real_source

same("app.js with a comment added", app_fp(app_src + "\n// a comment\n"))
same("app.js with browser code added", app_fp(app_src + "\nfunction unused() {}\n"))
first = app_tables.ladder(app_src)[0][0]
moved("app.js with a rung label changed", app_fp(app_src.replace(f'{first}: "', f'{first}: "X', 1)))
Z = "0" * 40
moved("a table the page reads", fp(blob_of={"tools/data/clue_types.json": Z}))
# The two lexicons every "daily blog-facts" commit rewrites: a page's own
# checks cover them (page_cache PER_ENTRY, OPAQUE), so they re-render nothing.
same("the indicator lexicon, re-matched per stored page",
     fp(blob_of={"tools/data/lexicons/indicators.json": Z}))
same("the blocks lexicon, read only to stamp an asset each page re-checks",
     fp(blob_of={"tools/data/lexicons/blocks.json": Z, "tools/data/lexicons/abbreviations.json": Z}))
same("the stylesheet, linked by a stamp the stored pages are rewritten for", fp(blob_of={"style.css": Z}))
same("a test, a doc", fp(blob_of={"tests/test_validate_scope.sh": Z, "docs/APP.md": Z}))
same("setter_error.json, keyed per puzzle in page_key", fp(blob_of={"tools/data/setter_error.json": Z}))
same("the homepage, restamped by every reindex", fp(blob_of={"index.html": Z}))

code = pc.reached()
# A root or an OPAQUE name that names nothing drops out silently, and its pages stop updating.
gone = sorted(set(pc.ROOTS) - {name for _, name in code})
assert not gone, f"test_page_cache: ROOTS that reach nothing: {gone}"
gone = [o for o in pc.OPAQUE if o.startswith("page_") and not hasattr(__import__(o.split(".")[0]), o.split(".")[1])]
assert not gone, f"test_page_cache: OPAQUE names nothing: {gone}"
left = sorted(k for k in code if k[0] == "code_reach")
assert not left, f"test_page_cache: code_reach is in the page fingerprint again: {left[:3]}"
paths =["tools/data/lexicons/indicators.json", "style.css", "index.html", "docs/indicators.json",
         "puzzles/times/2002/times-21965.json", "puzzles/times/2002/times-21965.blog", "tools/fetch_puzzle.py",
         "tools/data/clue_types.json", "tools/data/lexicons/blocks.json"]
got = pc.inputs(code, paths)
assert got == ["tools/data/clue_types.json"], f"test_page_cache: inputs {got}"

# A page's key holds the part of its index row the page prints (page_row),
# so a reindex that moves only the difficulty index, its basis, the tags or
# the file stamp reuses every page; a moved percentile, band, annotation or
# listing year re-renders it. puzzle_page() reads the row only through
# page_row(), and the reused page's showcase facts take the row's fresh.
import copy
import build_seo_pages as B
import page_lexicon
import page_reuse as R  # where the render, the reuse check and the restamp look their globals up
import showcase
from pathlib import Path

row = {"id": "cryptic-30000", "number": 30000, "series": "cryptic", "date": "2026-05-01",
       "file": "cryptic-30000.js", "v": "aaaa", "pageView": "view0", "annotated": True, "tags": [],
       "difficulty": {"band": "Moderate", "index": -0.148, "percentile": 32, "basis": ["rarity"]}}
puz = {"id": "cryptic-30000", "number": 30000, "series": "cryptic", "date": "2026-05-01",
       "setter": "Pan", "dimensions": {"cols": 15, "rows": 15}, "entries": []}
pf = Path("tests/test_page_cache.py")

def key(r):
    R._PAGES = [(pf, {"id": row["id"], "series": "cryptic"})], [(None, None)], {row["id"]: r}, True, "fp", {}
    try:
        return B.page_key(0)
    finally:
        R._PAGES = None

def changed(**edits):
    r = copy.deepcopy(row)
    for k, v in edits.items():
        if k in ("index", "basis", "band", "percentile"):
            r["difficulty"][k] = v
        else:
            r[k] = v
    return r

k0, page0 = key(row), B.puzzle_page(puz, row, None, None)
for label, r in (("the difficulty index", changed(index=0.5)), ("the basis", changed(basis=["device"])),
                 ("the tags", changed(tags=["big-grid"])), ("the file stamp", changed(v="bbbb"))):
    if key(r) != k0:
        sys.exit(f"test_page_cache: {label} moved: re-renders a page that does not print it")
    if B.puzzle_page(puz, r, None, None) != page0:
        sys.exit(f"test_page_cache: {label} moved the page but not its key: reuses a stale page")
for label, r in (("the percentile", changed(percentile=33)), ("the band", changed(band="Hard")),
                 ("the annotation", changed(annotated=False)), ("the date", changed(date="2025-05-01")),
                 ("the row", None)):
    if key(r) == k0:
        sys.exit(f"test_page_cache: {label} moved: reuses a stale page")
    if B.puzzle_page(puz, r, None, None) == page0:
        sys.exit(f"test_page_cache: {label} is keyed but the page does not print it")
# A moved view of this puzzle re-renders its page alone; the stub is keyed too.
if key(changed(pageView="view1")) == k0:
    sys.exit("test_page_cache: this puzzle's view moved but its key did not")
if key(changed(pageView="view0")) != k0:
    sys.exit("test_page_cache: the same view gave another key")
# setter_error.json is keyed "puzzle id/entry id": a page's key holds its own
# puzzle's rows, so a row filed for another puzzle (a burn commit) moves no key.
import json
import tempfile
real_root = R.ROOT
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "tools/data").mkdir(parents=True)
    table = Path(tmp) / "tools/data/setter_error.json"
    rows = {"cryptic-30000/1-across": ["a", "b", "why"], "cryptic-30001/2-down": ["c", "d", "why"]}
    R.ROOT, R._SETTER_ROWS = Path(tmp), (None, {})
    try:
        def keyed(rs):
            table.write_text(json.dumps(rs), encoding="utf-8")
            return key(row)
        base = keyed(rows)
        other = dict(rows, **{"cryptic-30001/3-down": ["e", "f", "new"]})
        if keyed(other) != base:
            sys.exit("test_page_cache: another puzzle's setter_error row moved this page's key")
        mine = dict(rows, **{"cryptic-30000/4-down": ["g", "h", "new"]})
        if keyed(mine) == base:
            sys.exit("test_page_cache: this puzzle's setter_error row did not move its key")
    finally:
        R.ROOT, R._SETTER_ROWS = real_root, (None, {})

# A stored page keeps its indicator candidates unmatched: matched against a
# moved lexicon they give what a fresh render's clue_indicators() would.
ipuz = {"id": "cryptic-30000", "number": 30000, "series": "cryptic", "date": "2026-05-01",
        "entries": [{"number": 1, "direction": "across", "annotation": {
            "indicators": [{"text": "wildly", "for": "anagram"}, {"text": "about", "for": "container"}]}}]}
ipage = 'id="1-across"'
cands = B.indicator_candidates(ipuz, ipage)
real = page_lexicon.indicator_lexicon
for lex in ({"anagram": {"WILDLY": 3}}, {"anagram": {"WILD": 1}, "container": {"ABOUT": 9}}, {}):
    page_lexicon.indicator_lexicon = lambda lex=lex: lex
    try:
        want = {}
        B.clue_indicators(want, ipuz, ipage)
    finally:
        page_lexicon.indicator_lexicon = real
    if B.indicator_found(cands, lexicon=lex) != want:
        sys.exit(f"test_page_cache: re-matched candidates under {lex} are not a fresh render's")
if not B.indicator_found(cands, lexicon={"anagram": {"WILDLY": 3}}):
    sys.exit("test_page_cache: the candidates matched nothing")
# A worker matches a moved entry's candidates again (rematched) and the parent
# puts them in its result and its entry; an unmoved entry's stand as stored.
page_lexicon.indicator_lexicon = lambda: {"anagram": {"WILDLY": 3}}
try:
    now = B.indicator_lexicon_hash()
    entry = lambda lex: ((), "digest", {}, cands, lex, {"stored": 1}, {"tags": []}, ())
    R._PAGES = [(pf, {"id": "cryptic-30000"})], [(None, None)], {}, True, "fp", {"moved": entry("old"), "same": entry(now)}
    want = B.indicator_found(cands)
    for k, found in (("moved", want), ("same", {"stored": 1})):
        got = B.reused_from_store(0, k, B.rematched(k))
        if got[3] != found or got[5][1][5] != found or got[5][1][4] != now:
            sys.exit(f"test_page_cache: the {k} entry's indicators are {got[3]}, not {found}")
    # A build that waits for its index matches the moved entries meanwhile, and only those.
    B.match_ahead(R._PAGES[5])
    if B._MATCHED != {"moved": want}:
        sys.exit(f"test_page_cache: matched ahead {B._MATCHED}, not the moved entry's {want}")
finally:
    B._MATCHED.clear()
    page_lexicon.indicator_lexicon, R._PAGES = real, None
# /indicators/ lists only words with an example clue to click.
real_roles = page_lexicon.role_lexicon
page_lexicon.indicator_lexicon = lambda: {"anagram": {"WILDLY": 3, "NOVEL": 2}}
page_lexicon.role_lexicon = lambda: {}
try:
    ipg = B.indicators_page({("anagram", "WILDLY"): ((), "cryptic-30000", "1-across")})
finally:
    page_lexicon.indicator_lexicon, page_lexicon.role_lexicon = real, real_roles
if "wildly" not in ipg or "novel" in ipg:
    sys.exit("test_page_cache: /indicators/ lists a word with no example clue")

fresh = changed(index=0.5, tags=["big-grid"])
if showcase.with_meta(showcase.file_facts(puz), fresh) != showcase.facts(puz, fresh):
    sys.exit("test_page_cache: a reused page's showcase facts are not the fresh row's")

# A stored page whose linked assets moved is rewritten to the render the new
# stamps give: the old ?v= values, in every form the page carries them, become
# the new ones and nothing else changes.
import tempfile
stamps = {"style.css": "11111111", "og/x-1.png": "22222222"}
real_asset = R._asset
R._asset = lambda rel: f"{B.BASE}/{rel}?v={stamps[rel]}"
try:
    def render():
        return B.relative_links(
            f'<link href="{R._asset("style.css")}"><meta property="og:image" content="{R._asset("og/x-1.png")}">\n'
            f'<script>{{"image": "{R._asset("og/x-1.png")}"}}</script>', B.PUZZLE_ROOT)
    old_text = render()
    asked = [(rel, R._asset(rel)) for rel in sorted(stamps)]
    stamps = {"style.css": "33333333", "og/x-1.png": "22222222"}
    moved = [(rel, url) for rel, url in asked if R._asset(rel) != url]
    assert [rel for rel, _ in moved] == ["style.css"], moved
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "index.html"
        f.write_bytes(old_text.encode("utf-8"))
        got = B.restamp(f, moved, False)
        if got != render() or f.read_bytes() != render().encode("utf-8"):
            sys.exit("test_page_cache: a restamped page is not the render with the new stamps")
        if B.restamp(f, moved, False) is not None:
            sys.exit("test_page_cache: a page lacking the old stamp was restamped")
finally:
    R._asset = real_asset
print("test_page_cache: all passed")
