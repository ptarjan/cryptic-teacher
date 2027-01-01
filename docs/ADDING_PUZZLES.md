# Adding puzzles

## Running the site

The puzzle list the app opens with, and the script form of each puzzle, are
generated from the committed puzzle files, and `app.js` is built from
`web/app/`. None of them is committed. After a fresh clone, build them. It takes
about ten seconds, and needs Node but no packages:

```
python3 tools/fetch_puzzle.py --reindex
python3 tools/build_abbreviations.py
node tools/web_build.js
```

This writes `puzzles/index.json`, `puzzles/idx/`, and one
`puzzles/<series>-<n>.js` per puzzle. It leaves `index.html` alone: the
`?v=` hashes are stamped by the deploy workflow (see "Cache busting" in
`APP.md`).

Then do one of these:

- Open `index.html` directly in a browser. It works from `file://`.
- Run `python3 -m http.server 8017` in the repo root and visit
  <http://localhost:8017/>.
- Host on GitHub Pages. `.github/workflows/pages.yml` runs the same reindex
  command on its own checkout before it builds, so there is nothing to commit.
  All paths are relative and `.nojekyll` is included.

Re-run the reindex after fetching or annotating anything, if you want to see it
in the browser. The tools rebuild the index themselves before reading it:
`tools/smoke_test.js`, `tests/test_push_hold.js`, `tools/puzzle_integrity.py`
and `tools/build_readme.py` all do.

## Fetching and annotating

For the Guardian series:

```
python3 tools/fetch_puzzle.py 30123           # one puzzle
python3 tools/fetch_puzzle.py --latest        # newest of every Guardian series (no-op if already present)
python3 tools/fetch_puzzle.py --backfill 30   # the last 30, skipping ones you have
```

Other papers have their own `tools/fetch_*.py` scripts, listed in
`tools/`.

Then annotate the new puzzle file (`python3 tools/puzzle_paths.py cryptic-30123`
its path), by hand or with Claude Code
using `tools/annotate_prompt.md`, and check it:

```
python3 tools/validate_annotations.py 30123
python3 tools/fetch_puzzle.py --reindex
```


Pages typed off their pictures are filed by `tools/file_typed_pages.py`. Two readers' files must be two typings:
never write one grid or numbers file into both folders. A grid settled another way (by the clue counts, the bars measured
on the scan, the printed solution, or two differing readings and an enlargement) goes in a `--grids` line naming its
method, its evidence and who settled it (`tools/settled_grid.py`). Where the clues name squares and no light
(an `own-names` row), the evidence is two `.grid` files, each with the `.numbers` read beside it (`settled_grid.own_names`). The filer runs the evidence again and keeps the line in
`tools/data/settled_grids.tsv`. To try them without loading the home
server, `python3 tools/typed_dry_run.py --readings DIR --out ROWS.jsonl --show DIR` has GitHub Actions judge them by
way of a throwaway branch. It sends typed text and a few plain facts only, and each verdict names the checks that need a
file only home has; the filer makes those when it files.

A Listener page's grids are found by a child process (`tools/grids_apart.py`), and cached, so the filer never holds a
decoded scan. That search is nearly all of a run's time and memory; a page whose grids are cached skips it.

Every paper's page is checked against its saved scan. A scan this machine lacks is copied from the desktop's copy of the
media disk (`tools/saved_scans.py`; `desktop_media_copy` in `tools/local_config.py`), that file alone, and deleted when the
page is done. One that can't be reached holds the page and the row says why; a Listener's row also says how many scans were
searched and how many grids they showed (`scans`).

## Checking your work

```
python3 tools/build_seo_pages.py        # the crawlable pages (generated, not committed)
node tools/smoke_test.js                # the app, driven headless against a sample of the corpus
python3 tools/validate_annotations.py   # no argument: every puzzle
python3 tools/build_readme.py --check   # the generated regions of the docs still describe this repo
```

The smoke test reads `/learn/` and `/abbreviations/` the way a visitor gets
them, so build those pages first (about half a minute). The smoke test tells
you if they are missing.

If you edit `web/` or a puzzle file, rebuild and restamp the
static pages. Otherwise the suite fails on hundreds of stale `?v=` references:

```
python3 tools/build_seo_pages.py && python3 tools/stamp_assets.py
bash tools/make_og.sh --all         # only redraws cards whose page would come out different
```

`tools/smoke_test.js` is the most important check. It runs the real `app.js`
against a fake DOM and the real puzzle files, so bad data fails it as readily
as bad code. For example: a rung that gives the answer away early, a
highlight that does not sit where the annotation says, or a sound clue that
never prints what it sounds like. **Assertions match the markup the app
emits, never an English phrase.** Annotation prose is written by a model and
will eventually contain any sentence you might use as a signal.

CI runs it through a per-puzzle result cache (`tools/ci_cache.js`). A pass
stands while the puzzle as the browser gets it and the JavaScript and data the
test runs on it are both unchanged. Every push checks a fixed sample and some
of the puzzles with no standing pass, new and edited ones first.
`.github/workflows/nightly-smoke.yml` works through thousands more each night,
so a change to the app or the test covers the whole corpus within a few nights.
Its summary names each failing assertion once, with a count and example puzzles.

## Generated regions of the docs

`tools/build_readme.py` generates one region of `README.md` (the hint
ladder), one of `docs/NIGHTLY.md` (the scheduling
defaults). Each region sits between `<!-- NAME-START -->` and
`<!-- NAME-END -->` markers. The sources are the puzzle files, `app.js`,
`git ls-files` and the shell scripts.

- **Do not hand-edit inside the markers.**
- `python3 tools/build_readme.py` rewrites the regions.
  `python3 tools/build_readme.py --check` exits 1 if they are out of date.
- The check fails instead of leaving a wrong sentence. That happens when a quoted
  default has been renamed. A rung renamed in
  `app.js` renames itself in the README.
- Each region has one builder function in `tools/build_readme.py`:
  `build_ladder()` reads `tools/data/site_words.json` for the rung list, and
  `build_knobs()` parses the defaults out of the shell scripts (`KNOB_FILES`).
- To put a number in the prose, add it to the builder in
  `tools/build_readme.py`. A number typed by hand is never checked again.

## A puzzle filed under the wrong number

`python3 tools/renumber_puzzle.py OLD_ID NEW_ID [--date YYYY-MM-DD]` moves it by id with every list keyed by it. Commit each move on its own, the freed number first in a chain.
