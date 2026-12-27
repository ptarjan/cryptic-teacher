#!/usr/bin/env python3
"""Generate the static, crawlable half of the site.

The app is one URL of JavaScript. That is fine for solving and useless for
being found: a crawler arriving at the homepage sees a headline, a tagline and
three buttons, and leaves, because the puzzle list, the clues and every word of
the annotations are built by app.js from data it never executes deeply enough
to index. Every word of original explanation — the only thing here nobody
else has written — would be invisible.

So this writes real HTML files alongside the app:

  puzzles/<id>/index.html  one page per puzzle: every clue, its answer, its
                           definition, its wordplay breakdown and its
                           walkthrough, as text in the document.
  puzzles/index.html       the archive hub: each series, its count, its years.
  puzzles/series/<series>/index.html
                           one landing page per series: its newest puzzle,
                           the twenty before it, and every year. The page a
                           search for "guardian cryptic crossword" wants.
  puzzles/series/<series>/<year>/index.html
                           one listing per series per year, linking every
                           puzzle; the hub reaches any puzzle in two clicks.
  learn/index.html         the lesson, from tools/tutorial.html — the only place
                           it is published.
  abbreviations/index.html the glossary, on its own URL. "cryptic crossword
                           abbreviations" is a question people type, and a
                           lookup table buried a third of the way down a
                           beginner's guide cannot answer it.
  indicators/index.html    every indicator in tools/data/lexicons/indicators.json,
                           by type and by how many clues use it. "cryptic
                           crossword indicators" is the other lookup people type.
  difficulty/index.html    how the difficulty badge is worked out and checked,
                           from tools/difficulty_page.html with every number
                           filled in from tools/difficulty.py and
                           tools/data/difficulty_check.json.
  enjoyment/index.html     where the heart badge, the Nice clue mark and the Solvers'
                           pick mark come from, with charts, from
                           tools/enjoyment_page.html filled in from tools/enjoyment.py,
                           tools/nice_clue.py, tools/solver_pick.py and this build's
                           puzzles (tools/enjoyment_stats.py).
  difficulty/<band>/, enjoyment/<word>/
                           one page per rating label: its puzzles by paper.
  setters/index.html, setters/<slug>/index.html
                           every setter with setters.MIN_PUZZLES or more puzzles:
                           typical difficulty and enjoyment, then their puzzles
                           by paper (tools/setters.py decides who has a page).
  progress/index.html     how much of the target (every puzzle a free copy is known
                           of) is hinted, each paper's piles and their plans
                           (tools/coverage_plans.py), and the puzzles left out, from
                           tools/data/progress.json and progress_counts.json with
                           this build's index as today, so filed/solved/hinted
                           are current at every deploy; known and downloaded
                           are the newest recorded night's.
  showcase/index.html      puzzles with something unusual about them: a message
                           hidden in the grid, a jigsaw, a record. Picked by
                           tools/showcase.py from facts every puzzle page's
                           render reads off its file, so it costs no extra pass.
  showcase/<slug>/index.html  one showcase section's whole list, or the top 100
                           of a ranking, linked from its section.
  sitemap.xml              a sitemap index: sitemap-recent.xml (the pages that
                           change daily and the last 60 days of puzzles) and
                           sitemap-archive-<n>.xml (every older puzzle), all
                           with real lastmod dates.

These pages are not doorways: each carries the annotation work for one specific
puzzle and exists to be read. They also cross-link back into the app with
?p=<id>, so someone who lands on an explanation can go and solve it with hints
instead — which is the point of the site.

What is deliberately NOT generated: a page per clue. Thirty clues a puzzle of
near-identical shell around two sentences of content is the exact
thin-content pattern that gets a site's whole crawl budget written off, and it
would bury the puzzle pages that are actually worth ranking.

This file runs the build (outputs(), its checks, main()). The pages are made by:
  page_html       escaping, asset URLs, head, masthead, footer
  page_write      relative links, end tags, the checks on a page, the write
  page_rows       the list of puzzles, and how one is named and dated
  page_badges     difficulty, enjoyment and setter badges
  page_puzzle     one puzzle's page
  page_lists      the hub, series, year and showcase pages
  page_ratings    /difficulty/, /enjoyment/, label and setter pages
  page_progress   /progress/
  page_lexicon    /learn/, /abbreviations/, /indicators/
  page_sitemap    the sitemaps
  page_home       the generated block of index.html
  page_redirects  redirects from old URLs
  page_reuse      the workers' renders, and reusing last build's pages

Usage:
  python3 tools/build_seo_pages.py            # write everything
  python3 tools/build_seo_pages.py --check    # exit 1 if anything is stale
"""

import atexit
import collections
import gc
import itertools
import os
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

import build_abbreviations  # one glossary, rendered into every page that shows it
import enjoyment  # the words /enjoyment/ explains
import showcase  # which puzzles /showcase/ picks, and why
import puzzle_paths  # one puzzles/ for every tool
import page_archive  # last build's pages, read without unpacking them all
import page_cache  # last build's puzzle pages, reused when nothing moved
import parallel  # the corpus across the cores
import page_card  # the card of every page that is not a puzzle
import page_reuse

# The page builder is tools/page_*.py; this imports every name from them, so build_seo_pages.X finds each
# one and tools/page_cache.py's ROOTS resolve from here. A test that replaces a function or a global
# replaces it in the module that looks it up, not here.
from page_html import (
    BASE, FOOTER, FOOTER_BLOCK, PAGE_CARDS, ROOT, VIEWPORT, app_name, asset, _asset, breadcrumb_ld, cesc, _cesc_str,
    clue_html_text, esc, _esc_str, head, ld, masthead, pct, site_card_alt, site_url, solve_url)
from page_write import (
    ANSWER_LINK, OPTIONAL_END, PUZZLE_ROOT, READER_PAGES, ROW_LINK, ROW_LIST, assert_no_answer_links,
    assert_no_root_relative, omit_end_tags, relative_links, write_output)
from page_rows import (
    STUB_KEYS, assert_names_all_papers, datestr, display_number, index_json, kind, named, number_day, papers, position,
    publisher, puzzles, row_date, solved_stub, solved_stub_row)
from page_badges import (
    BADGE_KEY, LABEL_KINDS, STRIP_BINS, STRIP_MIN, diff_badge, difficulty_strip, harder_than, joy_badge, label_url,
    rating_badge, series_badge, setter_fans_badge, setter_fans_said)
from page_lists import (
    RECENT, UNDATED, hub_link, hub_page, hub_row, listing_key, listing_page, listing_pages, listing_path, listings,
    london_today, reprint_rows, series_blurb, series_name, series_page, series_pages, series_path,
    showcase_list_pages, showcase_page, type_key, year_links)
from page_ratings import (
    COMPONENT, CTC_CHANNEL, DIFFICULTY_TEMPLATE, ENJOYMENT_TEMPLATE, EXAMPLE_CLUE, LABEL_CAP, SETTER_MIN_RATED,
    _SETTERS, bands_chart, difficulty_bands, difficulty_page, enjoyment_page, hbars, joy_key, joy_rows, label_page,
    label_pages, newest_first, nice_example, paper_link, paper_sections, rated_row, scatter, set_setters, setter_bars,
    setter_href, setter_link, setter_page, setter_pages, setters_index, signed, spaced, svg, typical, weights_chart)
from page_puzzle import app_return, clue_html, landing_script, page_row, puzzle_page, unverified_note
from page_progress import (
    CHART_DAYS, DATED, NO_DATE, PACE_DAYS, READING_DAYS, STAGES, at_stages, done_by, hint_chart, kind_bar, left_table,
    nice_step, outside_section, paper_bars, pile_line, pile_list, progress_page, short_day, split_kinds, split_stages,
    waits)
from page_lexicon import (
    COMMON_TOP, INDICATOR_KINDS, INDICATOR_TYPES, INDICATORS, KIND_TITLES, LEARN_INLINE, _NOT_AZ09,
    POSITIONAL_DELETIONS, ROLE_INDICATOR_TYPES, ROLE_MIN_SHARE, ROLE_MIN_USES, abbreviations_page, clue_blocks,
    clue_indicators, clue_links, fragment_re, indicator_candidates, indicator_found, indicator_label, indicator_lexicon,
    indicator_lexicon_hash, indicators_page, learn_indicators, learn_page, letters_of, _ordered, ranked_indicators,
    role_lexicon, type_label)
from page_sitemap import RECENT_DAYS, SITEMAP_MAX, sitemap_urls, sitemaps, urlset
from page_home import CURRENT_DAYS, MONTHLY_DAYS, NAV_END, NAV_START, homepage_latest, homepage_nav, patch_homepage
from page_redirects import BARE_NUMBER_URLS, bare_head, legacy_ids, legacy_redirects, moved_page, renamed_ids_pages
from page_reuse import (
    CARRIED_FILE, _MATCHED, _TIMES, budget_split, carry_stale, _clue_matches, _lap, match_ahead, _matched_key,
    none_current, page_digest, page_key, puzzle_page_job, rematched, render_page, render_timed, restamp, reuse_first,
    reuse_page, reuse_verdict, reused_from_store, _save_times, series_neighbours, setter_rows, stored_copy)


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


def outputs(check=False, first=False, limit=None, first_ids=None):
    """Every generated file as (path, stale): the puzzle pages first, written
    across the cores by puzzle_page_job(), then the rest, one at a time.

    first=True (`--reuse-first`) checks the pages the store can reuse in this
    process and sends only the rest to the workers (reuse_first); it is the
    deploy's fast path for a push that only added puzzles. `limit`
    (`--render-limit N`, with first) bounds the render: of the
    pages whose key moved, those whose id is in the file `first_ids` and those with no
    stored page on disk are rendered, then the newest up to N pages, and the
    rest stay as the last build wrote them (carry_stale), their facts read from
    the stored entry. That build's store is then not saved.

    Pages are written as they are made and only their paths kept, because the
    site does not fit in memory: tens of thousands of puzzle pages.
    """
    started = time.monotonic()
    # Of the code and the tracked files it names, none of which the index build writes (it restamps index.html).
    fingerprint = fingerprint_aside() if os.environ.get(INDEX_WAIT) else page_cache.fingerprint
    solved = puzzles()
    stubs = [stub for _, stub in solved]
    neighbours = series_neighbours(stubs)
    took("the puzzle list", started)
    # Begun before the stored pages are loaded: forked with those 5 GB in memory, whatever the two then touched was
    # copied, and carrying the pages took 20 s, not 2 (lab run 51146552098).
    apart = parallel.aside(pages_of_index, stubs, check)
    if os.environ.get(STORE_WAIT):
        os.environ["PAGE_STORE_MATCHED"] = wait_for(STORE_WAIT)
        took("the wait for the stored pages", started)
    archive = ahead = None
    if os.environ.get(PAGE_ARCHIVE):
        if not first or limit is None or check:
            raise SystemExit(f"{PAGE_ARCHIVE} goes with --reuse-first --render-limit: only those pages are written")
        # Handed over as they pass: the pages a build bounded so renders, and some for the new ones among them.
        linked = linked_before()
        archive = page_archive.opened(os.environ[PAGE_ARCHIVE], [*(stub["id"] for stub in stubs[:limit + 500]), *linked])
        took("the archive of the stored pages", started)
        if archive and linked:
            # Of those, not the pages this build may render: its workers write them. All are there before they begin.
            mine = {stub["id"] for stub in stubs[:limit + 500]}
            ahead = parallel.aside(archive.write_held, [i for i in linked if i not in mine])
    if os.environ.get(LOAD_WAIT):
        wait_for(LOAD_WAIT)
        took("the wait to load the store", started)
    stored = archive.store() if archive else page_cache.load()
    took("the page store's load", started)
    # A bounded build asks this of every page it does not render, which is nearly all.
    on_disk = None
    if first and limit is not None and not check:
        ids = [stub["id"] for stub in stubs]
        on_disk = [archive.hash.get(i) for i in ids] if archive else parallel.pmap(page_digest, ids, chunksize=256)
        took("the hashes of the stored pages", started)
    if os.environ.get(INDEX_WAIT):
        fp = fingerprint()
        took("the page fingerprint", started)
        if first:   # what else can be known of the stored pages without the index
            none_can = page_cache.by_other_code(fp) or none_current(stored)
            took("whether any is current", started)
            if limit is not None and stored:
                match_ahead(stored)
                took("the stored indicators matched again", started)
        if archive and stored:
            # Nearly the pages this build's glossary will link, as it carries nearly every page the last one made. Where an
            # earlier build left word of them (LINKED) they are in memory, and the few that are not are made (opened_too):
            # looked for here, they were another pass through the archive, 14 s of two cores beside the render.
            if not linked:
                ahead = parallel.aside(lambda: archive.write(
                    i for i in glossary_puzzles(abbreviations_page(glossary_blocks(stored.values()))) if i not in archive.held))
        wait_for(INDEX_WAIT)
        took("the wait for the index", started)
    first_ids = set(Path(first_ids).read_text(encoding="utf-8").split()) if first_ids else frozenset()
    idx = index_json()
    # The whole-site copy checks go before this process writes any page; a refusal ends the build.
    home = patch_homepage(idx)
    set_setters(idx)
    # The manifest is hand-written and generates nothing, but it is copy about
    # the whole site — an installed icon's description — so it is held to the
    # same rule as the pages that are generated.
    assert_names_all_papers("site.webmanifest",
                            (ROOT / "site.webmanifest").read_text(encoding="utf-8"), idx)
    meta = {p["id"]: p for p in idx["puzzles"]}
    claim = once()

    claim(home[0])
    yield home[0], write_output(*home, check)
    if os.environ.get(HOME_READY):
        Path(os.environ[HOME_READY]).touch()
    took("the index", started)

    def words():
        glossary = abbreviations_page(glossary_blocks(results))
        yield ROOT / "abbreviations" / "index.html", glossary
        if archive:
            ids = glossary_puzzles(glossary)
            if os.environ.get(LINKED):
                Path(os.environ[LINKED]).expanduser().write_text("\n".join(ids), encoding="utf-8")
            since = time.monotonic()
            opened_too(ids)
            took("the carried pages the smoke test opens", since)

    # A process of its own: behind the glossary it added its seconds to the longest of these.
    def indicators():
        # Relative, like the puzzle pages: thousands of example links.
        yield ROOT / "indicators" / "index.html", relative_links(indicators_page(best_found(results)), "../")

    def picks():
        facts = [r[4] for r in results if r[4]["id"] in meta]
        yield ROOT / "enjoyment" / "index.html", enjoyment_page(idx, facts)
        secs = showcase.sections(facts)
        yield ROOT / "showcase" / "index.html", showcase_page(secs, meta)
        yield from showcase_list_pages(secs, meta)
        yield from sitemaps(idx, [f"{BASE}/showcase/{slug}/"
                                  for slug, *_, full in secs if full])

    def opened_too(ids):
        """The puzzle pages the smoke test opens and this build carries, on disk: the clues the glossary links
        (static_checks.js follows each) and the first puzzle with no hints (degraded_open.js). Those not written ahead
        are taken from memory or made here: another pass through the archive takes longer than rendering a few."""
        plain =(p["id"] for p in idx["puzzles"] if not p.get("annotated") and p.get("hasSolutions") and "blog" not in p)
        ids = [*ids, *itertools.islice(plain, 10)]
        archive.write(i for i in ids if i in archive.held)
        at = {stub["id"]: i for i, stub in enumerate(stubs)}
        # In this process alone: with nothing stored, each is rendered.
        page_reuse._PAGES = solved, neighbours, meta, check, fp, {}
        made = [puzzle_page_job(at[i]) for i in ids if i in at and not (puzzle_paths.PUZZLE_DIR / i / "index.html").exists()]
        print(f"build_seo_pages: {len(ids)} carried page(s) the smoke test opens, {len(made)} rendered for it", file=sys.stderr)

    if not os.environ.get(INDEX_WAIT):
        fp = fingerprint()
        took("the page fingerprint", started)
        if first:
            none_can = page_cache.by_other_code(fp) or none_current(stored)
    if not fp:
        stored = {}
    page_reuse._PAGES, page_reuse._ARCHIVE = (solved, neighbours, meta, check, fp, stored), archive
    keep, reused, why = {}, 0, collections.Counter()
    if ahead and linked:
        ahead()
        took("the wait for the pages an earlier glossary linked", started)
    if first:
        if archive and not none_can:
            archive.write_all()   # reuse_page() opens each page it asks about
        got, missed = reuse_first(len(solved), none_can)
        took("the reuse check", started)
        CARRIED_FILE.unlink(missing_ok=True)
        if limit is not None and not check and fp:
            carried, missed = carry_stale(missed, limit, first_ids, on_disk)
            got.update(carried)
            took(f"carrying {len(carried)} page(s)", started)
        # Of an archive's pages, one not held is of the `first_ids` or new, and is rendered: finding those ~60 took a
        # second pass through the whole archive, 13 s beside a push's other work.
        got.update(zip(missed, render_timed(missed)))
        took(f"the render of {len(missed)} page(s)", started)
        results = [got[j] for j in range(len(solved))]
    else:
        results = parallel.pmap(puzzle_page_job, range(len(solved)))
    if ahead and not linked:
        ahead()
        took("the wait for the pages the glossary links", started)
    for path, stale, *_, kept in results:
        if kept:
            reused += kept[2]
            keep[kept[0]] = kept[1]
            if kept[3]:
                why[kept[3]] += 1
        claim(path)
        yield path, stale
    # The pages made of what the puzzle pages hold, in this process and one after another. Forked, each copied what it
    # walked of the 5 GB of stored pages (a reference counted is a write), this process's walk beside them too, and the
    # runner swapped: 35 s of a push's build for 10 s of work.
    made_of_pages = [write_part(part, check) for part in (words, indicators, picks)]
    page_reuse._PAGES = page_reuse._ARCHIVE = None
    if fp:
        print(f"page cache: reused {reused} of {len(solved)} puzzle page(s)", file=sys.stderr)
        if why:
            print("page cache: rendered because " + ", ".join(
                f"{k} {n}" for k, n in why.most_common(12)), file=sys.stderr)
        if os.environ.get("GITHUB_OUTPUT"):  # the deploy saves the store after a big render
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write(f"rendered={len(solved) - reused}\n")
                # In Save the puzzle pages' cache key, where the next build's
                # tools/cache_warmth.py reads it back.
                out.write(f"fingerprint={fp}\n")
        # A bounded build's entries are not all this fingerprint's: not saved.
        if not check and limit is None and not page_cache.may_skip_save(len(solved) - reused, fp):
            page_cache.save(keep)
            took("the page store's save", started)
    took("the puzzle pages", started)

    spent = collections.Counter()
    for done, took_each, cards in [*apart(), *made_of_pages]:
        spent.update(took_each)
        PAGE_CARDS.update(cards)
        for p, stale in done:
            claim(p)   # against the puzzle pages and the other parts: write_part() saw only its own
            yield p, stale
    print("build_seo_pages: other pages by kind: " + ", ".join(
        f"{k} {v:.1f}s" for k, v in spent.most_common(8)), file=sys.stderr)
    took("the other pages", started)
    _TO_THE_END.append(locals())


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


def option(argv, name):
    """The word after `name` in argv, or None."""
    try:
        return argv[argv.index(name) + 1] if name in argv else None
    except IndexError:
        raise SystemExit(f"{name} takes a value")


def write_home(idx):
    """index.html as a full build leaves it, from the index: all the smoke test needs of a page build, which
    the index build does for it while it writes the index (fetch_puzzle.INDEX_BESIDE)."""
    write_output(*patch_homepage(idx), False)


def main():
    if "--home" in sys.argv:  # index.html alone, as a full build leaves it
        write_home(index_json())
        return 0
    # The page store and the puzzle list are millions of objects that live to the end, and each full collection
    # walked every one: a loop over the 111,000 puzzles that takes a tenth of a second took five.
    gc.disable()
    check = "--check" in sys.argv
    # Each file is compared, written and dropped as it is made; only the paths
    # are kept, for orphans().
    files, stale = set(), []
    limit, first_ids = option(sys.argv, "--render-limit"), option(sys.argv, "--first-ids")
    if limit is not None and not (limit.isdigit() and "--reuse-first" in sys.argv):
        raise SystemExit("--render-limit takes a page count, and goes with --reuse-first")
    for p, changed in outputs(check, first="--reuse-first" in sys.argv,
                              limit=None if limit is None else int(limit), first_ids=first_ids):
        files.add(p)
        if changed:
            stale.append(p)
    since = time.monotonic()
    dead, unexpected = orphans(files)
    for d in unexpected:
        print(f"LEFTOVER: {d.relative_to(ROOT)} is not a generated page directory "
              "— left alone")
    if check:
        for d in sorted(dead):
            print(f"ORPHAN: {d.relative_to(ROOT)}")
        if stale or dead:
            for p in sorted(stale):
                print(f"STALE: {p.relative_to(ROOT)}")
            print("run python3 tools/build_seo_pages.py")
            return 1
        print(f"{len(files)} generated page(s) up to date")
        return 0
    for d in dead:
        (d / "index.html").unlink()
        d.rmdir()
        if d.parent.parent == puzzle_paths.PUZZLE_DIR / "series" and not any(d.parent.iterdir()):
            d.parent.rmdir()          # a series with no listing pages left
    page_card.write_spec(PAGE_CARDS)
    took("the orphan scan and the page card list", since)
    print(f"{len(files)} page(s); wrote {len(stale)} changed; "
          f"{len(dead)} orphan(s) removed")
    return 0


if __name__ == "__main__":
    status = main()
    atexit._run_exitfuncs()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status)   # not an exit that frees every object first (_TO_THE_END)
