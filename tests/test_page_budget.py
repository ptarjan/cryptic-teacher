#!/usr/bin/env python3
# A bounded page build (build_seo_pages.py --render-limit, the push's) renders
# what must be rendered and the newest up to its limit, and carries the rest.
# A deploy's (--live) carries only a page whose own puzzle has not moved, with
# today's asset stamps, and the next deploys go on with what it left.
# Run: python3 tests/test_page_budget.py
import json
import os
import re
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import build_seo_pages as b
import page_build
import page_cache
import page_reuse
import puzzle_paths
import puzzle_tags
import series
import solver_pick

ids = [f"p{n}" for n in range(10)]            # newest first
missed = list(range(10))
adoptable = {i: f"k{i}" for i in range(10) if i not in (4, 7)}   # 4 and 7 have no page on disk

render, carry = b.budget_split(missed, ids, adoptable, {"p9"}, 5)
assert render == [0, 1, 4, 7, 9], render        # no page on disk, a first id, then the newest to the limit
assert carry == [2, 3, 5, 6, 8], carry
assert sorted(render + carry) == missed

render, carry = b.budget_split(missed, ids, adoptable, set(), 0)
assert render == [4, 7] and len(carry) == 8, (render, carry)   # a new page is never carried

render, carry = b.budget_split(missed, ids, adoptable, set(), 100)
assert render == missed and carry == [], "a limit above the misses renders them all"

assert b.option(["x", "--render-limit", "5"], "--render-limit") == "5"
assert b.option(["x"], "--render-limit") is None

# With the times the stored pages were rendered, half the room goes to those rendered longest ago.
render, carry = b.budget_split(missed, ids, adoptable, set(), 6, {i: 9 - i if i != 5 else 0 for i in adoptable})
assert render == [0, 1, 4, 5, 7, 9], render     # 4 and 7 must; 5 and 9 are the longest ago; then the newest

#: The variables a build reads or writes through, which a deploy sets here and CI may set around the tests.
NAMES = ("PAGE_STORE_MATCHED", "PAGE_STORE_SKIP_UP_TO", "GITHUB_OUTPUT")


def set_name(name, value):
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value


class Site:
    """A dozen puzzles, newest first, and the deploys that ship their pages: build_seo_pages' own build around a stand-in
    render, which prints the code that made it, the puzzle's clue and each asset's stamp."""

    def __init__(self, tmp):
        self.root = Path(tmp)
        self.log = self.root / "rendered"       # a render may run in a worker
        self.ids = [f"cryptic-{30000 - n}" for n in range(12)]
        self.meta = {i: {"id": i, "pageView": f"view {i}", "setter": ""} for i in self.ids}
        self.assets = {"site.css": 1, "old.js": 1}
        self.links = ("site.css", "old.js")
        self.matched, self.picks = "", {}
        for i in self.ids:
            self.edit(i, f"clue of {i}")
        page_reuse._asset, page_reuse.render_page = self.asset, self.render
        puzzle_paths.PUZZLE_DIR = self.root / "puzzles"
        page_cache.STORE = self.root / "store.pickle"
        page_build.CARRIED_FILE = self.root / "carried"
        solver_pick.picks = lambda pid, *_: self.picks.get(pid, set())

    def edit(self, pid, clue):
        (self.root / f"{pid}.json").write_text(json.dumps({"clue": clue}), encoding="utf-8")

    def asset(self, rel):
        if rel not in self.assets:
            raise SystemExit(f"cannot stamp {rel}")     # as stamp_assets.digest() does
        return f"https://x/{rel}?v={self.assets[rel]:08d}"

    def render(self, i, mark):
        pid = self.ids[i]
        text = " ".join([f"<p>{self.code}", (self.root / f"{pid}.json").read_text(encoding="utf-8"),
                         *(f"../../{r}?v={self.assets[r]:08d}" for r in self.links)])
        asked = tuple((r, self.asset(r)) for r in self.links)
        with open(self.log, "a", encoding="utf-8") as out:
            out.write(pid + "\n")
        facts = {"id": pid, "tags": []}     # as showcase.file_facts() gives them
        return (facts, text, {}, {}, facts,
                (asked, page_cache.text_hash(text), {}, [], page_reuse.indicator_lexicon_hash(), {}, facts, ()), mark)

    def deploy(self, code, limit=4):
        """One run of pages.yml under `code`: the ids it rendered. No `limit`: the daily run, or a forced one."""
        self.code = code
        self.log.write_text("", encoding="utf-8")
        fp = page_cache.text_hash(f"{code} {page_cache.VERSION}")
        set_name("PAGE_STORE_MATCHED", self.matched)
        build = b.Build(False, True, limit, None, live=limit is not None)
        build.solved = [(self.root / f"{i}.json", {"id": i, "series": "cryptic", "number": int(i[8:])}) for i in self.ids]
        build.stubs = [stub for _, stub in build.solved]
        build.neighbours, build.meta = [(None, None)] * len(self.ids), self.meta
        build.fp, build.stored = fp, page_cache.load()
        build.none_can = page_cache.by_other_code(fp) or b.none_current(build.stored)
        build.make_puzzle_pages()
        list(build.tell_puzzle_pages())
        build.keep_store()
        self.matched = f"seo-pages-{fp}-sha"
        return sorted(self.log.read_text(encoding="utf-8").split(), reverse=True)

    def page(self, pid):
        return (self.root / "puzzles" / pid / "index.html").read_text(encoding="utf-8")

    def made_by(self, code):
        return [i for i in self.ids if f"<p>{code} " in self.page(i)]

    def strip_own_keys(self):
        """The store as builds before the own key saved it."""
        page_cache.save({k: e[:8] for k, e in page_cache.load().items()})


def site(test):
    kept = [(m, n, getattr(m, n)) for m, n in (
        (page_reuse, "_asset"), (page_reuse, "render_page"), (puzzle_paths, "PUZZLE_DIR"), (page_cache, "STORE"),
        (page_cache, "VERSION"), (page_build, "CARRIED_FILE"), (solver_pick, "picks"))]
    were = {n: os.environ.get(n) for n in NAMES}
    for n in NAMES:
        set_name(n, None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            test(Site(tmp))
    finally:
        for n, value in were.items():
            set_name(n, value)
        for module, name, value in kept:
            setattr(module, name, value)
        page_reuse._PAGES = page_reuse._LIVE = None


def a_code_change_drains_over_the_deploys(s):
    assert s.deploy("one") == s.ids, "a cold cache renders every page whatever the limit"
    assert s.deploy("one") == [], "nothing moved"
    seen = []
    for left in (8, 4, 0):
        did = s.deploy("two")
        assert len(did) == 4 and not set(did) & set(seen), did
        seen += did
        assert len(s.made_by("one")) == left
    assert sorted(seen) == sorted(s.ids) and s.deploy("two") == []


def code_that_changes_every_deploy_still_reaches_the_oldest(s):
    s.deploy("c0")
    seen = set()
    for n in range(1, 7):
        # Each deploy comes a minute after the last.
        page_cache.save({k: (*e[:9], e[9] - 60) for k, e in page_cache.load().items()})
        did = s.deploy(f"c{n}")
        assert len(did) == 4 and s.ids[0] in did, did
        seen |= set(did)
    assert seen == set(s.ids), sorted(set(s.ids) - seen)


def an_edited_puzzle_is_never_carried(s):
    s.deploy("one")
    old = s.ids[-3:]
    s.edit(old[0], "edited")
    s.meta[old[1]]["pageView"] = "another view"
    s.picks[old[2]] = {"1-across"}
    did = s.deploy("two", limit=1)
    assert did == old, f"what was edited, past the limit, and nothing else: {did}"
    assert "edited" in s.page(old[0])
    # And one edited while its page waits to be rendered.
    s.edit(s.ids[5], "edited too")
    assert s.deploy("two", limit=1) == [s.ids[5]] and "edited too" in s.page(s.ids[5])
    # A page on disk that is not the one the store describes is no page to carry.
    (s.root / "puzzles" / s.ids[6] / "index.html").write_text("torn", encoding="utf-8")
    assert s.deploy("two", limit=1) == [s.ids[6]]


def the_first_deploy_reads_a_store_with_no_own_keys(s):
    s.deploy("one")
    s.strip_own_keys()
    s.edit(s.ids[9], "edited")
    did = s.deploy("two")
    assert len(did) == 4 and s.ids[9] in did and "edited" in s.page(s.ids[9]), did
    assert all(len(e) == 10 for e in page_cache.load().values()), "the carried entries have an own key from here on"
    late = s.made_by("one")[-1]
    s.edit(late, "edited")
    assert late in s.deploy("two") and "edited" in s.page(late)


def an_old_store_no_key_vouches_for_is_rendered(s):
    s.deploy("one")
    s.strip_own_keys()
    s.matched = ""
    assert s.deploy("two") == s.ids, "with no fingerprint named, nothing says an old entry's puzzle is unmoved"
    s.strip_own_keys()
    page_cache.VERSION += "0"
    assert s.deploy("three") == s.ids, "a bumped VERSION takes no old entry"


def carried_pages_load_the_assets_of_today(s):
    s.deploy("one")
    s.assets["site.css"] = 2
    did = s.deploy("two")
    assert len(did) == 4 and len(s.made_by("one")) == 8, did
    assert all("site.css?v=00000002" in s.page(i) and "old.js?v=00000001" in s.page(i) for i in s.ids), "one moved"
    assert len(s.deploy("two")) == 4, "a restamped page is still the one its entry describes"
    # An asset that is gone: no page that links it stays up, and asking for its stamp does not end the build.
    del s.assets["old.js"]
    s.links = ("site.css",)
    assert s.deploy("three") == s.ids and not any("old.js" in s.page(i) for i in s.ids)


def every_page_at_once(s):
    s.deploy("one")
    s.deploy("two")
    assert len(s.deploy("two", limit=None)) == 8 and s.made_by("two") == s.ids, "no limit: all that are left"
    page_cache.VERSION += "0"
    assert s.deploy("two") == s.ids, "a bumped VERSION renders every page, in a bounded run too"


def a_push_checks_bounded_build_saves_no_store(s):
    s.deploy("one")
    was = page_cache.STORE.read_bytes()
    build = b.Build(False, True, 4, None)
    build.solved, build.reused, build.why, build.keep, build.fp = s.ids, 0, {}, {}, "f" * 64
    build.keep_store()
    assert page_cache.STORE.read_bytes() == was


for test in (a_code_change_drains_over_the_deploys, code_that_changes_every_deploy_still_reaches_the_oldest,
             an_edited_puzzle_is_never_carried, the_first_deploy_reads_a_store_with_no_own_keys,
             an_old_store_no_key_vouches_for_is_rendered, carried_pages_load_the_assets_of_today, every_page_at_once,
             a_push_checks_bounded_build_saves_no_store):
    site(test)

# The own key holds the puzzle's rows of the tables only the fingerprint covers.
kept = page_reuse.page_key, solver_pick.picks, puzzle_tags.blogged_ninas, series.book_row
try:
    page_reuse.page_key = lambda i, under=None: under
    book = series.BOOK_SERIES
    page_reuse._PAGES = ([(None, {"id": f"{book}-1", "series": book, "number": 1})],)

    def key(picks=(), ninas=(), row="one"):
        solver_pick.picks, puzzle_tags.blogged_ninas = lambda pid: set(picks), lambda: set(ninas)
        series.book_row = lambda s, n: {"title": row}
        return page_reuse.own_key(0)

    assert key() == key(), "the same rows, the same key"
    assert len({key(), key(picks=["1-across"]), key(ninas=[f"{book}-1"]), key(row="two")}) == 4
finally:
    page_reuse.page_key, solver_pick.picks, puzzle_tags.blogged_ninas, series.book_row = kept
    page_reuse._PAGES = None

# The deploy is bounded, but for the daily run and one asked for whole.
pages = (Path(__file__).resolve().parent.parent / ".github/workflows/pages.yml").read_text(encoding="utf-8")
runs = re.findall(r"build_seo_pages\.py (--reuse-first.*)", pages)
assert runs == ["--reuse-first ${{ (github.event_name == 'schedule' || inputs.full || inputs.render_all) && ' ' || "
                "'--render-limit 4000 --live' }}"], runs
assert re.search(r"\n      render_all:\n(?: {8}.*\n)*? {8}type: boolean\n", pages), "no render_all input"
print("ok: the bounded page build")
