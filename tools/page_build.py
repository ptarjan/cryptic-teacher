"""The build itself: what outputs() writes, in which order and in which process, and orphans(), what no build writes.

Part of tools/build_seo_pages.py, which imports every name here and is the command.
"""

import collections
import itertools
import os
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

import build_abbreviations  # one glossary, rendered into every page that shows it
import showcase  # which puzzles /showcase/ picks, and why
import puzzle_paths  # one puzzles/ for every tool
import page_archive  # last build's pages, read without unpacking them all
import page_cache  # last build's puzzle pages, reused when nothing moved
import parallel  # the corpus across the cores
import page_reuse
from page_html import BASE, PAGE_CARDS, ROOT
from page_write import relative_links, write_output
from page_rows import assert_names_all_papers, index_json, puzzles
from page_lists import hub_page, listing_pages, series_pages, showcase_list_pages, showcase_page
from page_ratings import difficulty_page, enjoyment_page, label_pages, set_setters, setter_pages
from page_progress import progress_page
from page_lexicon import letters_of
from page_learn import abbreviations_page, indicators_page, learn_page
from page_sitemap import sitemaps
from page_home import patch_homepage
from page_redirects import legacy_ids, legacy_redirects, renamed_ids_pages
from page_reuse import (
    CARRIED_FILE, carry_live, carry_stale, match_ahead, none_current, page_digest, puzzle_page_job, render_timed, reuse_first,
    series_neighbours)

#: Commands to wait on, for a build started before what it needs is there (tests.yml starts it beside the index
#: build): one that ends once last build's pages and the card heads are unpacked, and prints the key they were
#: restored under, and one that ends once puzzles/index.json and the --first-ids file are written.
STORE_WAIT = "CT_PAGE_STORE_WAIT"
INDEX_WAIT = "CT_INDEX_WAIT"
#: A file to make once index.html is written, before the puzzle pages: tests.yml starts the page checks then.
HOME_READY = "CT_HOME_READY"
#: And one that ends once nothing else is filling the disk. The store is 4.7 GB of objects; loaded while the index
#: build's puzzle files were still being unpacked it took the memory their unwritten bytes were held in, and both
#: went at the disk's speed: 24 to 63 s, not 5.
LOAD_WAIT = "CT_PAGE_LOAD_WAIT"
#: Last build's pages as the archive they were cached in, not unpacked (page_archive.py), for a bounded build.
PAGE_ARCHIVE = "CT_PAGE_ARCHIVE"


def glossary_blocks(pages):
    """{letters: {fragment: [candidate]}} for the letters the glossary has, over every page's own clue_blocks(): item 2
    both of a stored entry and of a puzzle_page_job() result. By fragment, so that clue_links() searches a fragment
    many clues share once a word, and no second pass over the 1.9 million candidates groups them."""
    keys = {letters_of(k) for said in build_abbreviations.by_word().values() for k in said}
    blocks = {}
    for page in pages:
        for key in page[2].keys() & keys:
            frags = blocks.get(key)
            if frags is None:
                frags = blocks[key] = {}
            for c in page[2][key]:
                at = frags.get(c[0])
                if at is None:
                    frags[c[0]] = [c]
                else:
                    at.append(c)
    return blocks


def best_found(results):
    """{indicator: the best candidate for it} over every page's own indicator_found(), the first of equals."""
    found = {}
    for r in results:
        for key, cand in r[3].items():
            if key not in found or found[key][0] < cand[0]:
                found[key] = cand
    return found


def glossary_puzzles(glossary):
    """The ids of the puzzles the glossary page's words link into, each once."""
    return [*dict.fromkeys(re.findall(r'[?]p=([^&"]+)&amp;c=', glossary))]


def once():
    """claim(path), which refuses a path claimed before."""
    claimed = set()

    def claim(p):
        # Before the write for every page but the puzzle pages, whose paths
        # are their ids and so cannot collide with each other.
        if p in claimed:
            raise SystemExit(f"{p.relative_to(ROOT)} is generated twice: two outputs "
                             "claim one URL, and only one of them could be served")
        claimed.add(p)
    return claim


def write_part(part, check):
    """([(path, stale)], each kind of page's seconds, the page cards linked) of one part, its pages written.
    A kind is the first part of a path under the site: where the step's "other pages" time goes."""
    claim = once()
    cards, done, spent, last = set(PAGE_CARDS), [], collections.Counter(), time.monotonic()
    before = resource.getrusage(resource.RUSAGE_SELF)
    for p, text in part():
        claim(p)
        done.append((p, write_output(p, text, check)))
        now = time.monotonic()
        rel = p.relative_to(ROOT).parts
        kind_of = rel[0] if rel[0] != "puzzles" or len(rel) < 3 else (
            "puzzles/series" if rel[1] == "series" else "puzzles/<id>")
        spent[kind_of] += now - last
        last = now
    # For the log: a part that is slow in wall and not in cpu waits for a core or for memory.
    use = resource.getrusage(resource.RUSAGE_SELF)
    print(f"build_seo_pages: part {part.__name__} ended: cpu {use.ru_utime - before.ru_utime:.1f}s user "
          f"{use.ru_stime - before.ru_stime:.1f}s system, faults {use.ru_minflt - before.ru_minflt} minor "
          f"{use.ru_majflt - before.ru_majflt} major", file=sys.stderr)
    return done, spent, {k: v for k, v in PAGE_CARDS.items() if k not in cards}


def pages_of_index(stubs, check):
    """write_part() of each of the three parts of the site that need the index alone, a process each: none reads what
    another writes. outputs() runs this beside the puzzle pages and holds every path to theirs."""
    if os.environ.get(INDEX_WAIT):
        wait_for(INDEX_WAIT)
    idx = index_json()
    set_setters(idx)
    meta = {p["id"]: p for p in idx["puzzles"]}

    def lists():
        yield from legacy_redirects(stubs)
        live = meta.keys() | {p["id"] for p in idx.get("unlisted", [])}
        derived = list(legacy_ids(stubs, live))
        yield from derived
        yield from renamed_ids_pages(stubs, live | {path.parent.name for path, _ in derived})
        yield puzzle_paths.PUZZLE_DIR / "index.html", hub_page(idx)
        yield from series_pages(idx)

    def years():
        yield from listing_pages(idx)
        yield from setter_pages()

    def labels():
        yield ROOT / "learn" / "index.html", learn_page()
        yield ROOT / "difficulty" / "index.html", difficulty_page(idx)
        yield from label_pages(idx)
        yield ROOT / "progress" / "index.html", progress_page(idx)

    return [wait() for wait in [parallel.aside(write_part, part, check) for part in (lists, years, labels)]]


#: A file with the ids of the puzzles the glossary page links, which a build that reads its stored pages off an archive
#: leaves for the next one (tests.yml keeps it in a cache). It says which pages to hold as the archive goes by; one
#: missing, or old, costs time and nothing else.
LINKED = "CT_PAGE_LINKED"


def linked_before():
    """The ids an earlier build left at LINKED; none when there is no such file."""
    try:
        return Path(os.environ[LINKED]).expanduser().read_text(encoding="utf-8").split()
    except (KeyError, OSError):
        return []


def fingerprint_aside():
    """page_cache.fingerprint() begun in a process of its own, 2 s beside the puzzle list; the function returned waits
    for it and leaves in page_cache what it leaves behind (_CLEAN, which blob_id() reads)."""
    def both():
        return page_cache.fingerprint(), dict(page_cache._CLEAN)
    wait = parallel.aside(both)

    def got():
        fp, clean = wait()
        page_cache._CLEAN.clear()
        page_cache._CLEAN.update(clean)
        return fp
    return got


#: What outputs() made, held until the process ends: giving back its ~5 GB object by object takes seconds, the exit none.
_TO_THE_END = []


def wait_for(env):
    """Run the command env variable `env` holds; the last line it printed. One that fails ends the build."""
    out = subprocess.run(os.environ[env], shell=True, check=True, stdout=subprocess.PIPE, text=True).stdout
    return (out.strip().splitlines() or [""])[-1]


def took(what, since):
    """One phase's seconds on stderr, for the deploy log: which part of the
    step to look at when its budget is hit."""
    print(f"build_seo_pages: {what} by {time.monotonic() - since:.1f}s", file=sys.stderr)


def orphans(files):
    """Per-puzzle output directories under puzzles/ that this run does not write.

    Output is decided by the index, so the set of directories that should exist
    is known exactly on every run; a directory outside that set is one no future
    run will ever rewrite. Left alone they accumulate silently — a renamed
    puzzle leaves its old page behind serving stale content at a live URL,
    with nothing on disk to say it is dead.

    The rule is narrow on purpose, because this walks the directory that also
    holds the site's real data:

      * only direct child DIRECTORIES of puzzles/, and the listing directories
        puzzles/series/<series>/<year>/, are candidates, so no flat
        puzzles/<series>-<number>.* file can be reached at all;
      * a source folder, puzzles/<series>/ (or authored/) holding
        <year>/<id>.json files, is never a candidate;
      * a directory qualifies only if its entire content is one index.html,
        which is the exact shape this generator creates;
      * and only if that index.html is not one this run is about to write.

    A bare-numeric directory legacy_redirects() still writes (one of
    BARE_NUMBER_URLS) is NOT an orphan; any other one is, and goes. The test for a dead page is "this run
    does not write it", never a guess from the name.

    Anything that does not fit the shape is returned as a leftover rather than
    removed — an unexpected file under puzzles/ is a question, not a target.
    """
    # Strings and scandir, not Paths: ~70k directories, and Path objects built,
    # hashed and sorted for each were ~8s of a ~10s step (run 44984839816).
    # scandir's entries know their type without a stat. The same candidates,
    # the same tests, the same answer.
    series_dir = os.fspath(puzzle_paths.PUZZLE_DIR / "series")
    sources = {os.path.dirname(os.path.dirname(os.fspath(p))) for p in puzzle_paths.puzzle_files()}
    wanted = {os.path.dirname(os.fspath(p)) for p in files} | {series_dir} | sources
    dead, unexpected = [], []

    def consider(entry):
        if entry.path in wanted or not entry.is_dir():
            return
        (dead if os.listdir(entry.path) == ["index.html"] else unexpected).append(Path(entry.path))

    with os.scandir(puzzle_paths.PUZZLE_DIR) as top:
        for entry in top:
            consider(entry)
    # series/<series>/<year>/ is the one nested shape, so it gets the same test.
    if os.path.isdir(series_dir):
        with os.scandir(series_dir) as listed:
            for each in [e.path for e in listed if e.is_dir()]:
                with os.scandir(each) as years:
                    for entry in years:
                        consider(entry)
    return sorted(dead), sorted(unexpected)


class Build:
    """One run of outputs(): its steps, in the order it takes them, and what they hand on. The object is held to the
    end of the process (_TO_THE_END), and so is all it holds.

    solved, stubs, neighbours   the puzzle list
    apart, ahead                the work begun beside this process: each waits for its own when called
    archive, stored             last build's pages: the archive they are read from, and the store's entries
    linked                      the ids an earlier build's glossary linked (LINKED)
    fp, none_can                this build's page fingerprint, and whether no stored page can be current
    idx, meta                   the index, and its rows by id
    results                     puzzle_page_job()'s result for each puzzle"""

    def __init__(self, check, first, limit, first_ids, live=False):
        self.check, self.first, self.limit, self.first_ids, self.live = check, first, limit, first_ids, live
        self.started = time.monotonic()
        self.bounded = first and limit is not None and not check and not live
        self.index_beside = bool(os.environ.get(INDEX_WAIT))
        self.archive = self.ahead = self.on_disk = self.fp = self.none_can = None
        self.linked = []
        self.claim = once()

    def took(self, what):
        took(what, self.started)

    def list_puzzles(self):
        """The puzzle list, with the fingerprint and the pages that need the index alone begun beside it."""
        # Of the code and the tracked files it names, none of which the index build writes (it restamps index.html).
        self.fingerprint = fingerprint_aside() if self.index_beside else page_cache.fingerprint
        self.solved = puzzles()
        self.stubs = [stub for _, stub in self.solved]
        self.neighbours = series_neighbours(self.stubs)
        self.took("the puzzle list")
        # Begun before the stored pages are loaded: forked with those 5 GB in memory, whatever the two then touched was
        # copied, and carrying the pages took 20 s, not 2 (lab run 51146552098).
        self.apart = parallel.aside(pages_of_index, self.stubs, self.check)

    def open_archive(self):
        """PAGE_ARCHIVE opened, and the pages an earlier glossary linked begun out of it."""
        if not self.bounded:
            raise SystemExit(f"{PAGE_ARCHIVE} goes with --reuse-first --render-limit: only those pages are written")
        # Handed over as they pass: the pages a build bounded so renders, and some for the new ones among them.
        near = [stub["id"] for stub in self.stubs[:self.limit + 500]]
        self.linked = linked_before()
        self.archive = page_archive.opened(os.environ[PAGE_ARCHIVE], [*near, *self.linked])
        self.took("the archive of the stored pages")
        if self.archive and self.linked:
            # Of those, not the pages this build may render: its workers write them. All are there before they begin.
            mine = set(near)
            self.ahead = parallel.aside(self.archive.write_held, [i for i in self.linked if i not in mine])

    def load_store(self):
        """Last build's pages: the store's entries, and for a bounded build the hash of each page on disk."""
        if os.environ.get(STORE_WAIT):
            os.environ["PAGE_STORE_MATCHED"] = wait_for(STORE_WAIT)
            self.took("the wait for the stored pages")
        if os.environ.get(PAGE_ARCHIVE):
            self.open_archive()
        if os.environ.get(LOAD_WAIT):
            wait_for(LOAD_WAIT)
            self.took("the wait to load the store")
        self.stored = self.archive.store() if self.archive else page_cache.load()
        self.took("the page store's load")
        # A bounded build asks this of every page it does not render, which is nearly all.
        if self.bounded:
            ids = [stub["id"] for stub in self.stubs]
            self.on_disk = [self.archive.hash.get(i) for i in ids] if self.archive \
                else parallel.pmap(page_digest, ids, chunksize=256)
            self.took("the hashes of the stored pages")

    def ask_fingerprint(self):
        self.fp = self.fingerprint()
        self.took("the page fingerprint")
        if self.first:
            self.none_can = page_cache.by_other_code(self.fp) or none_current(self.stored)

    def before_index(self):
        """What can be known of the stored pages without the index, then the wait for the index."""
        self.ask_fingerprint()
        if self.first:
            self.took("whether any is current")
            if self.limit is not None and self.stored:
                match_ahead(self.stored)
                self.took("the stored indicators matched again")
        if self.archive and self.stored and not self.linked:
            # Nearly the pages this build's glossary will link, as it carries nearly every page the last one made. Where
            # an earlier build left word of them (LINKED) they are in memory, and the few that are not are made
            # (opened_too): looked for here, they were another pass through the archive, 14 s of two cores beside the
            # render.
            archive, stored = self.archive, self.stored
            self.ahead = parallel.aside(lambda: archive.write(
                i for i in glossary_puzzles(abbreviations_page(glossary_blocks(stored.values()))) if i not in archive.held))
        wait_for(INDEX_WAIT)
        self.took("the wait for the index")

    def read_index(self):
        """The index, and the homepage made of it as (path, text)."""
        self.first_ids = set(Path(self.first_ids).read_text(encoding="utf-8").split()) if self.first_ids else frozenset()
        self.idx = index_json()
        # The whole-site copy checks go before this process writes any page; a refusal ends the build.
        home = patch_homepage(self.idx)
        set_setters(self.idx)
        # The manifest is hand-written and generates nothing, but it is copy about
        # the whole site — an installed icon's description — so it is held to the
        # same rule as the pages that are generated.
        assert_names_all_papers("site.webmanifest",
                                (ROOT / "site.webmanifest").read_text(encoding="utf-8"), self.idx)
        self.meta = {p["id"]: p for p in self.idx["puzzles"]}
        return home

    def write_homepage(self, home):
        self.claim(home[0])
        yield home[0], write_output(*home, self.check)
        if os.environ.get(HOME_READY):
            Path(os.environ[HOME_READY]).touch()
        self.took("the index")

    def render_first(self):
        """Every puzzle's result, the pages the store can give checked in this process and the rest sent to the workers."""
        if self.archive and not self.none_can:
            self.archive.write_all()   # reuse_page() opens each page it asks about
        got, missed = reuse_first(len(self.solved), self.none_can)
        self.took("the reuse check")
        CARRIED_FILE.unlink(missing_ok=True)
        if self.bounded and self.fp:
            carried, missed = carry_stale(missed, self.limit, self.first_ids, self.on_disk)
            got.update(carried)
            self.took(f"carrying {len(carried)} page(s)")
        if self.live and self.fp:
            carried, missed = carry_live(missed, self.limit)
            got.update(carried)
            self.took(f"carrying {len(carried)} page(s)")
        # Of an archive's pages, one not held is of the `first_ids` or new, and is rendered: finding those ~60 took a
        # second pass through the whole archive, 13 s beside a push's other work.
        got.update(zip(missed, render_timed(missed)))
        self.took(f"the render of {len(missed)} page(s)")
        return [got[j] for j in range(len(self.solved))]

    def make_puzzle_pages(self):
        """Every puzzle's page on disk and its result in `results`."""
        if not self.fp:
            self.stored = {}
        page_reuse._PAGES = self.solved, self.neighbours, self.meta, self.check, self.fp, self.stored
        page_reuse._ARCHIVE = self.archive
        if self.ahead and self.linked:
            self.ahead()
            self.took("the wait for the pages an earlier glossary linked")
        self.results = self.render_first() if self.first else parallel.pmap(puzzle_page_job, range(len(self.solved)))
        if self.ahead and not self.linked:
            self.ahead()
            self.took("the wait for the pages the glossary links")

    def tell_puzzle_pages(self):
        """(path, stale) of each puzzle page, counting what was reused and why the others were not."""
        self.keep, self.reused, self.why = {}, 0, collections.Counter()
        for path, stale, *_, kept in self.results:
            if kept:
                self.reused += kept[2]
                self.keep[kept[0]] = kept[1]
                if kept[3]:
                    self.why[kept[3]] += 1
            self.claim(path)
            yield path, stale

    def words(self):
        glossary = abbreviations_page(glossary_blocks(self.results))
        yield ROOT / "abbreviations" / "index.html", glossary
        if self.archive:
            ids = glossary_puzzles(glossary)
            if os.environ.get(LINKED):
                Path(os.environ[LINKED]).expanduser().write_text("\n".join(ids), encoding="utf-8")
            since = time.monotonic()
            self.opened_too(ids)
            took("the carried pages the smoke test opens", since)

    # A part of its own: behind the glossary it added its seconds to the longest of these.
    def indicators(self):
        # Relative, like the puzzle pages: thousands of example links.
        yield ROOT / "indicators" / "index.html", relative_links(indicators_page(best_found(self.results)), "../")

    def picks(self):
        facts = [r[4] for r in self.results if r[4]["id"] in self.meta]
        yield ROOT / "enjoyment" / "index.html", enjoyment_page(self.idx, facts)
        secs = showcase.sections(facts)
        yield ROOT / "showcase" / "index.html", showcase_page(secs, self.meta)
        yield from showcase_list_pages(secs, self.meta)
        yield from sitemaps(self.idx, [f"{BASE}/showcase/{slug}/"
                                       for slug, *_, full in secs if full])

    def opened_too(self, ids):
        """The puzzle pages the smoke test opens and this build carries, on disk: the clues the glossary links
        (static_checks.js follows each) and the first puzzle with no hints (degraded_open.js). Those not written ahead
        are taken from memory or made here: another pass through the archive takes longer than rendering a few."""
        plain = (p["id"] for p in self.idx["puzzles"]
                 if not p.get("annotated") and p.get("hasSolutions") and "blog" not in p)
        ids = [*ids, *itertools.islice(plain, 10)]
        self.archive.write(i for i in ids if i in self.archive.held)
        at = {stub["id"]: i for i, stub in enumerate(self.stubs)}
        # In this process alone: with nothing stored, each is rendered.
        page_reuse._PAGES = self.solved, self.neighbours, self.meta, self.check, self.fp, {}
        made = [puzzle_page_job(at[i]) for i in ids
                if i in at and not (puzzle_paths.PUZZLE_DIR / i / "index.html").exists()]
        print(f"build_seo_pages: {len(ids)} carried page(s) the smoke test opens, {len(made)} rendered for it", file=sys.stderr)

    def write_pages_of_pages(self):
        """The pages made of what the puzzle pages hold, in this process and one after another. Forked, each copied
        what it walked of the 5 GB of stored pages (a reference counted is a write), this process's walk beside them
        too, and the runner swapped: 35 s of a push's build for 10 s of work."""
        self.made_of_pages = [write_part(part, self.check) for part in (self.words, self.indicators, self.picks)]
        page_reuse._PAGES = page_reuse._ARCHIVE = None

    def keep_store(self):
        """What was reused, said to the log and to the deploy, and this build's store saved for the next."""
        if self.fp:
            rendered = len(self.solved) - self.reused
            print(f"page cache: reused {self.reused} of {len(self.solved)} puzzle page(s)", file=sys.stderr)
            if self.why:
                print("page cache: rendered because " + ", ".join(
                    f"{k} {n}" for k, n in self.why.most_common(12)), file=sys.stderr)
            if os.environ.get("GITHUB_OUTPUT"):  # the deploy saves the store after a big render
                with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                    out.write(f"rendered={rendered}\n")
                    # In Save the puzzle pages' cache key, where the next build's
                    # tools/cache_warmth.py reads it back.
                    out.write(f"fingerprint={self.fp}\n")
            # A bounded build's entries are not all this fingerprint's: not saved, but for a live one's, whose next
            # deploy goes on from them (carry_live).
            if not self.check and (self.limit is None or self.live) and not page_cache.may_skip_save(rendered, self.fp):
                page_cache.save(self.keep)
                self.took("the page store's save")
        self.took("the puzzle pages")

    def tell_other_pages(self):
        """(path, stale) of every page written in parts, here or beside this process."""
        spent = collections.Counter()
        for done, took_each, cards in [*self.apart(), *self.made_of_pages]:
            spent.update(took_each)
            PAGE_CARDS.update(cards)
            for p, stale in done:
                self.claim(p)   # against the puzzle pages and the other parts: write_part() saw only its own
                yield p, stale
        print("build_seo_pages: other pages by kind: " + ", ".join(
            f"{k} {v:.1f}s" for k, v in spent.most_common(8)), file=sys.stderr)
        self.took("the other pages")


def outputs(check=False, first=False, limit=None, first_ids=None, live=False):
    """Every generated file as (path, stale): the puzzle pages first, written
    across the cores by puzzle_page_job(), then the rest, one at a time.

    first=True (`--reuse-first`) checks the pages the store can reuse in this
    process and sends only the rest to the workers (reuse_first); it is the
    deploy's fast path for a push that only added puzzles. `limit`
    (`--render-limit N`, with first) bounds the render: of the
    pages whose key moved, those whose id is in the file `first_ids` and those with no
    stored page on disk are rendered, then the newest up to N pages, and the
    rest stay as the last build wrote them (carry_stale), their facts read from
    the stored entry. That build's store is then not saved. `live` (`--live`, with
    `limit`) is the deploy's bounded build, whose pages go to readers: a page is
    carried only when nothing of its own moved, with today's asset stamps, and
    the store is saved, so each deploy renders the next N (page_reuse.carry_live).

    Pages are written as they are made and only their paths kept, because the
    site does not fit in memory: tens of thousands of puzzle pages.
    """
    build = Build(check, first, limit, first_ids, live)
    build.list_puzzles()
    build.load_store()
    if build.index_beside:
        build.before_index()
    yield from build.write_homepage(build.read_index())
    if not build.index_beside:
        build.ask_fingerprint()
    build.make_puzzle_pages()
    yield from build.tell_puzzle_pages()
    build.write_pages_of_pages()
    build.keep_store()
    yield from build.tell_other_pages()
    _TO_THE_END.append(build)
