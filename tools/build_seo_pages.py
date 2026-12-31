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

This file is the command (main()), and every name is imported here. The rest is in:
  page_build      the build: what is written, in which order and process (outputs()), and orphans()
  page_html       escaping, asset URLs, head, masthead, footer, and static_page(), a whole page that is no puzzle's
  page_write      relative links, end tags, the checks on a page, the write
  page_rows       the list of puzzles, and how one is named and dated
  page_badges     difficulty, enjoyment and setter badges
  page_puzzle     one puzzle's page
  page_lists      the hub, series, year and showcase pages
  page_ratings    /difficulty/, /enjoyment/, label and setter pages
  page_progress   /progress/
  page_trends     /progress/'s piles over time
  page_charts     the charts of the ratings and progress pages
  page_learn      /learn/, /abbreviations/, /indicators/
  page_lexicon    the abbreviations and indicators those list, and the clue each links to
  page_sitemap    the sitemaps
  page_home       the generated block of index.html
  page_redirects  redirects from old URLs
  page_reuse      the workers' renders, and reusing last build's pages

Usage:
  python3 tools/build_seo_pages.py            # write everything
  python3 tools/build_seo_pages.py --check    # exit 1 if anything is stale
"""

import atexit
import gc
import os
import sys
import time

import build_abbreviations  # one glossary, rendered into every page that shows it
import enjoyment  # the words /enjoyment/ explains
import puzzle_paths  # one puzzles/ for every tool
import page_card  # the card of every page that is not a puzzle

# The page builder is tools/page_*.py; this imports every name from them, so build_seo_pages.X finds each
# one and tools/page_cache.py's ROOTS resolve from here. A test that replaces a function or a global
# replaces it in the module that looks it up, not here.
from page_html import (
    BASE, FOOTER, FOOTER_BLOCK, PAGE_CARDS, ROOT, VIEWPORT, app_name, asset, _asset, breadcrumb_ld, cesc, _cesc_str,
    clue_html_text, esc, _esc_str, head, ld, masthead, pct, site_card_alt, site_url, solve_url,
    static_page)
from page_write import (
    ANSWER_LINK, OPTIONAL_END, PUZZLE_ROOT, READER_PAGES, ROW_LINK, ROW_LIST, assert_no_answer_links,
    assert_no_root_relative, omit_end_tags, relative_links, write_output)
from page_rows import (
    STUB_KEYS, assert_names_all_papers, datestr, display_number, index_json, kind, named, number_day, papers, position,
    publisher, puzzles, row_date, solved_stub, solved_stub_row)
from page_badges import (
    BADGE_KEY, LABEL_KINDS, STRIP_BINS, STRIP_MIN, diff_badge, difficulty_strip, harder_than, joy_badge, label_url,
    rating_badge, series_badge, setter_fans_badge, setter_fans_said, unrated_badge)
from page_lists import (
    RECENT, UNDATED, hub_link, hub_page, hub_row, listing_key, listing_page, listing_pages, listing_path, listings,
    london_today, reprint_rows, series_blurb, series_name, series_page, series_pages, series_path,
    showcase_list_pages, showcase_page, type_key, year_links)
from page_ratings import (
    COMPONENT, CTC_CHANNEL, DIFFICULTY_TEMPLATE, ENJOYMENT_TEMPLATE, EXAMPLE_CLUE, LABEL_CAP, SETTER_MIN_RATED,
    _SETTERS, difficulty_bands, difficulty_page, enjoyment_page, label_page, label_pages, newest_first, nice_example,
    paper_link, paper_sections, rated_row, set_setters, setter_bars, setter_href, setter_link, setter_page,
    setter_pages, setters_index, spaced, typical)
from page_charts import (
    CHART_DAYS, bands_chart, hbars, hint_chart, joy_key, joy_rows, kind_bar, nice_step, scatter, short_day, signed,
    svg, weights_chart)
from page_trends import (
    MARKS, RECOUNTED, RISE, SITE_KINDS, SURE, Trends, by_kind, changes, left_chart, marks, news, recount_note, window)
from page_puzzle import app_return, clue_html, landing_script, page_row, puzzle_page, unverified_note
from page_progress import (
    DATED, NO_DATE, PACE_DAYS, READING_DAYS, STAGES, at_stages, done_by, left_table, outside_section, paper_bars,
    pile_line, pile_list, progress_page, split_kinds, split_stages, waits)
from page_lexicon import (
    INDICATOR_KINDS, INDICATOR_TYPES, INDICATORS, KIND_TITLES, _NOT_AZ09, POSITIONAL_DELETIONS, ROLE_INDICATOR_TYPES,
    ROLE_MIN_SHARE, ROLE_MIN_USES, clue_blocks, clue_indicators, clue_links, fragment_re, indicator_candidates,
    indicator_found, indicator_label, indicator_lexicon, indicator_lexicon_hash, letters_of, _ordered,
    ranked_indicators, role_lexicon, type_label)
from page_learn import COMMON_TOP, LEARN_INLINE, abbreviations_page, indicators_page, learn_indicators, learn_page
from page_sitemap import RECENT_DAYS, SITEMAP_MAX, sitemap_urls, sitemaps, urlset
from page_home import CURRENT_DAYS, MONTHLY_DAYS, NAV_END, NAV_START, homepage_front, homepage_latest, homepage_nav, patch_homepage, start_puzzle
from page_redirects import BARE_NUMBER_URLS, bare_head, legacy_ids, legacy_redirects, moved_page, renamed_ids_pages
from page_reuse import (
    CARRIED_FILE, _MATCHED, _TIMES, budget_split, carry_live, carry_page, carry_stale, carry_verdict, _clue_matches,
    _lap, match_ahead, _matched_key, none_current, own_key, page_digest, page_key, puzzle_page_job, rematched, render_page, render_timed, restamp, reuse_first,
    reuse_page, reuse_verdict, reused_from_store, _save_times, series_neighbours, setter_rows, stamp_now, stored_copy)
from page_build import (
    HOME_READY, INDEX_WAIT, LINKED, LOAD_WAIT, PAGE_ARCHIVE, STORE_WAIT, Build, _TO_THE_END, best_found,
    fingerprint_aside, glossary_blocks, glossary_puzzles, linked_before, once, orphans, outputs, pages_of_index, took,
    wait_for, write_part)


def option(argv, name):
    """The word after `name` in argv, or None."""
    try:
        return argv[argv.index(name) + 1] if name in argv else None
    except IndexError:
        raise SystemExit(f"{name} takes a value")


def write_home(idx):
    """index.html as a full build leaves it, from the index: all the smoke test needs of a page build, which
    the index build does for it while it writes the index (index_build.INDEX_BESIDE)."""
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
    live = "--live" in sys.argv
    if live and (check or limit is None or first_ids):
        raise SystemExit("--live goes with --reuse-first --render-limit, and with neither --check nor --first-ids")
    for p, changed in outputs(check, first="--reuse-first" in sys.argv,
                              limit=None if limit is None else int(limit), first_ids=first_ids, live=live):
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
