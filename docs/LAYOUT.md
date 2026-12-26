# Repository layout

Where the repo keeps things: `tools/` holds the scripts, `tests/` the tests, `docs/` the
prose, `puzzles/` and `clues_only/` the data, and `.github/workflows/` the CI.
For any one file, read its own docstring or header comment.

## Layers in tools/

`tools/` is flat. What keeps it apart is a table: `tools/data/layers.json` gives
every `tools/*.py` a layer, and `tests/test_layers.py` fails on a tool with no
layer and on an import against the direction. A new tool takes one line: its name
in the `modules` of the layer whose job it does. Each layer imports itself and:

| Layer | Holds | Also imports |
|---|---|---|
| base | paths, http, git, files, locks, caches; knows no puzzle | nothing |
| model | what a puzzle, light, clue, count, annotation and wordplay tree is | base |
| rules | is this right? validators, integrity, detectors; never writes | base, model |
| store | put it on disk: writer, index, shims, held clues, difficulty | base, model, rules |
| scan | pictures and OCR to clues and grids | base, model, rules, store |
| sources | one filer or fetcher per paper, blog parsers, cross-checks | base, model, rules, store, scan |
| hints | write, check, mend and queue annotations; cold solves; blog and letter facts | base, model, rules, store |
| site | pages, cards, progress | base, model, rules, store, hints |
| ops | burn width, queues, CI, reports | every layer; nothing else imports it |

The wrong-way imports there already were are the table's `exceptions`, a list
that only shrinks: removing one means deleting its line and lowering `CEILING` in
the test.

## Downloaded source material

Everything a fetcher downloads lives outside the repo under one root on a
data disk (set in `tools/downloads.py` or by `CT_DOWNLOADS`; `python3
tools/downloads.py` prints it), one folder per source. `tools/downloads.py` is
the only place a folder is named, and `tests/test_downloads.py` fails on a
download path spelled anywhere else.

| Folder | What is in it | Filled by |
|---|---|---|
| archive_org_editions/ | archive.org newspaper scans and the filer's ledger | `tools/fetch_archive_org_editions.py` |
| archiveorg-source/ | the archive.org filer's reading of each puzzle | `tools/file_archive_org_puzzles.py` |
| trove/, trove-clues/ | Trove articles and the clue-column crops of each scan | `tools/fetch_trove.py` |
| ia-books/, book-reprints/ | borrowed and public archive.org book text; reprinted leaves | `tools/borrow_book_texts.py`, `tools/acquire_book.py` |
| ia-acquire/ | per-book acquisition reports | `tools/acquire_book.py` |
| ft-pdf/, genius/, listener/, andlit-azed/ | publisher PDFs and archive pages | the series' own `*_puzzles.py` |
| NAME-source/ | each cross-checked source's cache (Guardian, Telegraph, Independent, Globe) | `tools/cross_validate.py`; telegraph-source/ is written only by the `telegraph-bucket.yml` CI job (`tools/fetch_telegraph.py --holes all`), landed by `tools/cache_sync.py` |
| times-feed/, times-listing/ | the Times puzzle feed and its Wayback listing | `tools/fetch_times_feed.py`, `tools/fetch_times_listing.py` |
| fifteensquared/, timesforthetimes/, bigdave44/, georgeho/ | solving blogs' posts and comments | `tools/fetch_wp_blog.py`; timesforthetimes/ and bigdave44/ posts (and the Times comments) are written only by the `blog-fetch.yml` CI job, landed by `tools/cache_sync.py`; fifteensquared/ posts are written only by the `fifteensquared-fetch.yml` CI job (`tools/fetch_fifteensquared.py`), landed by `tools/cache_sync.py` |
| youtube/CHANNEL/subs/ | solve-along video subtitles | `tools/ctc_transcripts.py` reads them |
| cross-validate/ | per-source cross-validation reports | `tools/cross_validate.py` |
| probes/ | pages saved by hand while probing a new source; nothing reads them | by hand |

Two things stay elsewhere: Gale's pages, in their own folder on the same
data disk (`tools/gale_inbox.py`), and caches a tool
rebuilds from these (crops, OCR and VLM readings, ledgers of job state) in
`~/.cache`.
