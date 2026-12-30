# Archive coverage: every archive year as full as a modern one

A modern Times year files a puzzle for every edition, Monday to Saturday:
some 300 a year. Most archive years file
under 100. The goal is to bring every archive year close to the modern count
using archive.org's newspaper scans (and Trove for the Canberra Times), read by
CPU OCR with no Claude inference. Three pieces keep that work from being
forgotten.

## 1. The tracker: `tools/archive_coverage.py`

For each scanned series (`times`, `cryptic`, `ftcryptic`, `telegraph`) and
each year, it counts:

- **printed**: the editions the paper printed. This comes from the `PRINTED`
  table: the weekdays, the first day, and the gaps (the Times lock-out of
  1978-79). Christmas Day is never counted.
- **scanned**: how many of those archive.org holds a scan of.
- **filed**: how many of those dates have a puzzle file.

Every unfiled edition gets exactly one class, read off the filer's ledger
(`~/.cache/archive_org_editions/filed.jsonl`). The classes include not fetched,
not read, blank clues held back, no grid, clues don't fit, no reading parses,
not a grid, no crossword found, archive.org's date wrong, and no scan at
all. The 1930 Times (`pub_times`, one item per issue) is listed with the
Times, as `<item>/<item>`. Its clues print no counts, so a clue whose
number was lost would run into the one before under the grid's count; the
filer drops any clue next to a break in the grid's light order instead, and
such an issue files only when another reading has those clues whole.
Classes this pipeline can still
recover are listed first, largest first.

Two classes need code, not time (each class's fix text in `CLASSES` names
the next step):

- **no crossword found** (Times): the filer reads garbled titles ("Tfee Th:es
  Crossword PuzzleNo 16,587") and the fetcher also fetches the page densest
  with clue counts when no title is in the text (`DENSE_ENUMS`, bumping
  `DETECTOR_VERSION`). What is left needs a grid search by image over
  every leaf.
- **no grid** (Times): when the clue OCR is too poor (1970s-80s scans) to
  lay `LOOSE_SHARE` of the scanned grid's lights and no grid can be rebuilt
  from those clues, the scan's grid stands and the unlaid lights go blank,
  so those editions count as **blank clues**. What is left are crops
  `trove_grid.read_grid` cannot measure (stippled or faint).
- **FT 1981** (285 editions) is held only as image PDFs with no OCR. The
  fetcher lists them as editions and reads each PDF by image
  (`fetch_pdf_edition`): the page whose grid-shaped ink `trove_grid` reads
  is saved greyed at the scans' width, and the filer reads the "F.T.
  CROSSWORD PUZZLE No. 4,534" title over it by OCR. The crossword is on the
  TV page. They count as not fetched until the hourly pass reaches them.

When measured on 2026-10-06, blank clues were mostly the VLM being down, not
faint print: 4,283 of the 4,425 Times editions had been read while llama-swap on the
GPU host was dead, and 88% of those verdicts held a blank clue, against 8% of
the editions read with the VLM. Re-reading a 20-edition sample with the VLM
cut 82 blanks to 18, and 14 of the 20 came out complete. The print was
legible in every case checked. So an edition read without the VLM is due
again whenever the VLM answers (`due_reason`), and the bucket drains as the
full pass reads it. That day a read with the VLM took a median of 48 s an
edition (21-290 s); the VLM server takes one request at a time, so more
workers do not go faster.

`--json FILE` writes the same data as JSON. `--save` keeps it in
`~/.cache/archive_coverage/latest.json`, and the next run prints each year's
change against it.

## 2. The standing job: `tools/ocr_full_pass.sh`, kept running by `tools/corpus_queue.py`

There is one corpus OCR job, and it takes no edition list. `ocr_full_pass.sh`
runs each scan filer over its whole cache. The filers decide what is due
(`due_reason` in `tools/file_archive_org_puzzles.py` and
`tools/file_trove_puzzles.py`):

- never read;
- its inputs changed (new files, or the solutions it can see);
- (archive.org) its titles changed since its verdicts, after a scan by new code;
- read without the VLM, and the VLM answers now;
- read before `REREAD_BEFORE` in `ocr_full_pass.sh`.

The pass is one queue of small units (`tools/edition_queue.py`), each its
own process with its own time limit, lock and appended ledger row: an
edition's scan, an edition's, Trove article's or saved Listener page's
read, and an archive.org edition's or Trove article's (or its clue zones')
fetch. Each kind runs in a pool of its own, so fetches (network and the
OCR host's CPU) never wait on reads (the GPU host's VLM) nor reads on them;
within a pool the most urgent go first (pages Paul saved by hand, then
never read and the sources annotation asked to have read again, then
inputs moved, then `REREAD_BEFORE`), and the queue is planned again every
minute, so what a fetch lands is read minutes later. A read waits only on
the scans its solution needs, and scans run above reads on the OCR host.
The pass runs in hour slices; a slice hands its running units to the next
rather than waiting for them. Running it again is always safe: a pass with
nothing due ends in minutes.

So nothing is ever queued by hand:

- **A reader change** that should change past readings sets `REREAD_BEFORE`
  to the time it landed. The next pass reads again everything read before it.
- **A VLM outage** leaves the sources read during it without a `vlm` stamp.
  That includes outages that start mid-run: a failed ask marks the VLM down
  for the rest of that worker's run. The first pass after the VLM answers
  again reads those sources again.

An edition-list job cannot be written: `tests/test_corpus_queue.py` fails if a
queue file or a job argument appears.

`python3 tools/corpus_queue.py tick` starts the pass whenever no corpus job is
running. Another job counts as running in two cases:

- the pid in `~/.cache/corpus_queue/running.json` is alive, with the same
  kernel start time (a pass started by hand is recorded with `adopt PID`);
- a scan filer holds a ledger lock (`tools/scan_queue.py` `lock()`), such as
  a filer run by hand.

The pass runs in its own worktree. Each filer runs in hour-long slices, each
slice is under a hard `timeout`, and the puzzles it files are committed and
pushed as it reads (`tools/durable.sh`). Each filer's ledger is saved after every source, so
a killed pass resumes where it stopped. It logs to
`~/.cache/corpus_queue/full_pass.log`.

The pass's last step fetches from archive.org and Trove at the same time,
each for at most an hour, for the next pass to read. A pass that finishes
having fetched something starts the next one at once (`corpus_queue.py chain`,
a `tick --chained`), so a fetch backlog runs back to back. The first pass that
fetches nothing leaves the next start to the hourly tick.

The hourly tick also checks that the pass is making progress:

- It wakes the room once when the log stops growing for an hour.
- It kills whatever is left of a dead pass's session before it starts
  anything.
- A launch that ends unfinished without reading a source or fetching a scan
  (no ledger or fetch cache moved) is a dead launch. Two in a row hold the pass, and the room is told.

To stop the pass, run `corpus_queue.py stop`, which kills its whole session
and holds it. To let it start again, run `corpus_queue.py release`. `status`
shows whether it is running, held or idle, and how the last pass ended.

## 3. The schedule: `household-plugins/cryptic-corpus-queue` and `household-plugins/cryptic-archive-coverage`

- **`cryptic-corpus-queue`** runs `tools/corpus_queue.sh tick` every hour at
  :35. It wakes the room on a stall and when it holds the pass. Each tick, held
  or not, first runs `tools/pc_ledgers.py`: the ledger rows the gaming PC's
  reads left in `_from_pc` are appended to `filed.jsonl`
  and `filed-gale.jsonl` (`tools/merge_pc_rows.py`), once per file, after its
  `.sha256` checks out. A line
  that is no ledger row is set aside in `<name>.bad` beside the file and the
  rest are merged; a file that is not whole (wrong sum, cut short) is left out.
  Either wakes the room once.
  Where the local config names a `ledger_root`, the ledgers and the reread
  requests are on this machine's disk there, not beside the scans, and the PC
  works from a copy on its own disk (`desktop_ledger_mirror`), written over
  ssh and compared whole by sha256. The ledgers on the Media drive are drained
  and fed only until the PC uses the mirror and they have been quiet for a day.
  The same mirror brings the PC's live Trove filer ledger here
  (`_manifests/trove-filed.live.jsonl`, the PC's to write, one way), which the
  coverage ledger reads in place of the Media drive's once there is a copy.
- **`cryptic-archive-coverage`** runs `tools/coverage_try.sh daily` at 05:50, and again
  at 09:50 and 13:50 for a day whose ledger is not saved yet: the
  coverage ledger (`tools/coverage.py`, see "The coverage ledger" below).
  The ledger takes this tracker's classes for the scan series and adds every
  other source (blogs, FT PDFs, Gale, Trove, books). It queues the top
  recoverable buckets and any regression for #cryptic-crosswords, and stays
  silent when there are none.

## 4. The coverage ledger: `tools/coverage.py`

`tools/coverage.py` answers "which puzzles exist that we have not filed, and
whose fix gets them?" for every series and source at once, so nobody has to
spot a gap by hand. It reads caches and puzzle files only and takes seconds.

- **Unit**: one puzzle of one series, deduplicated. Dailies the scan tracker
  knows (`times`, `cryptic`, `ftcryptic`, `telegraph`) are counted by print
  date back to their first crossword. Every other numbered series is counted
  by number from `first_number()` to the highest one held or listed. `canberra`
  counts the Trove articles its filer read as a cryptic, one a print date; a date
  whose article prints a held Times, Guardian or book puzzle is filed as that puzzle
  (`tools/credit_canberra_reprints.py`, nightly) and is not read again. A Times date `london_numbers.json`
  gives a filed `canberra` puzzle's article (matched or bracketed) counts as held. A Guardian puzzle
  not held that it printed counts under `cryptic` as `trove`/`canberra-reprint`. `book` counts each
  registered book's positions: the largest of its printed count, its estimated
  count and what its last read split.
- **Before cryptics** (`drop_before_cryptics`): a missing puzzle printed before
  `cryptic_epoch.EARLIEST_YEAR` is in no count. A numbered one is dated by its downloaded pages, else by
  its estimated print date, and one numbered above any filed from that year on is never dropped.
- **A page's puzzle** (`page_number`): the number it was read as, unless the filer refused that
  number as not its date's; then the page counts for the puzzle its date estimates.
- **Held is not misnumbered**: a page read whole is `clue-checks` (the filer's clue checks hold it),
  `blank-clues` (the reading left some blank) or `read-not-filed` (written, not on master). Only
  `filed-other-date` and `number-date-mismatch` are a wrong number or date.
- **Buckets**: each missing puzzle is in exactly one `(source, cause)` bucket
  from `CAUSES`. Each bucket names its owning module and fix. The cause is
  read off the pipeline's own fields (a verdict's `cause`, `blank`, `grid`,
  a report's `status`), never off its prose. When a record holds only prose,
  the puzzle goes in a `*-no-cause` bucket, and the missing enum is itself the
  work. When two sources claim one puzzle, a source that can still deliver
  wins. A puzzle no source claims is `none / no-source`: finding a source is
  research, not a module fix.
- **Blog and FT PDF causes**: a Times or Telegraph blog post with no clues
  (`times_grids.has_clues`) is `answers-only`, exhausted on the blog. A
  rebuilt grid's filer writes `filings.jsonl` beside `grids.jsonl`, one row
  per grid with a `file_blog_puzzles.CAUSES` key or `filed`.
  `ft_pdf_puzzles.py fetch` records a `FETCH_CAUSES` key per failure in
  `fetch_failed.json`; only `transient` is fetched again. Its index, ledger
  and failures live beside the media manifests on the SSD
  (`media_manifest.ssd_file`, `ft-pdf-*`), and `file` reads a refused PDF
  again only when what it was judged on has changed.
- **Reading it**: `python3 tools/coverage.py` lists the recoverable buckets
  first, largest first. Then come the unrecoverable ones, then each series'
  exist/filed/missing. `--json` writes the same data.
- **Daily**: the `cryptic-archive-coverage` plugin runs
  `tools/coverage_try.sh daily` at 05:50, 09:50 and 13:50, until the day's is saved; with none
  by 14:45 `tools/pile_track.py` wakes the room once. It saves
  `~/.cache/coverage_ledger/<date>.json` and `latest.json`, and diffs against
  the previous run. It queues a note for #cryptic-crosswords
  (`wake.sh -q`) only when there is work: the top three recoverable buckets
  with their counts, owners and changes, plus any regression (a series filing
  fewer puzzles, or a no-cause bucket that was empty before). A run with
  neither queues nothing.

## What /progress/ shows

Each bucket of the coverage ledger has one plan in `tools/coverage_plans.py`: what gets it done, in a reader's
words, its state and the room that owns it. The page's target is every known puzzle but those
`coverage_plans.outside()` (no free copy known), which are listed apart with their count and why. `progress_record.py
counts` commits each paper's piles and the day each last shrank to `tools/data/progress_counts.json`;
`progress.split()` adds them up against the build's own puzzles. The nightly ledger (`coverage.py daily`) tells
the room of a bucket with no plan, and writes which pile each missing puzzle is in to `piles.json`, with a row a
puzzle (series, number, pile, bucket, print dates, estimated date) in `missing.json`.

The same recording adds the night to `tools/data/pile_nights.json` (a line a day, merged per day), which
`tools/page_trends.py` draws: the puzzles left by day, each pile's small line and change, and what changed since the
night before. It keeps the ledger's buckets, so a new plan redraws every night alike. A change of the ledger's own
rules that moves puzzles between buckets, or in or out of the target, adds its first night to
`page_trends.RECOUNTED` with a reader's words for it: no change is told across that night, as it would show counting
as work. A night is drawn when both its ledger and its row in
`tools/data/progress.json` are held. The count runs once a local day, as soon as that day's ledger is saved
(`daily_units.DAY_ROWS`), and fills any night no run recorded from its saved ledger (`progress_record.py
backfill-piles` does the same by hand). A yesterday with no night is alerted. The page draws its live counts as
`progress.live_day`, the history's day, so a build after London midnight opens no empty day.
The row is `ratings.yml`'s: a run GitHub starts late files it under the day it was due (`progress.due_day`), and a
second run the same day records it where the first did not.

`tools/pile_track.py` (the `cryptic-pile-track` job, every five minutes) reads that map and the logs of the work
itself, keeps when each pile was last worked on and last finished one, and wakes the pile's owner after an hour with
no work. A pile whose work no log shows is said to be so, and alarms only after a day with nothing finished. Work with
no log is recorded with `pile_track.py note PAPER PILE`; a pile that waits for something says so with `pile_track.py
wait PAPER PILE --until TIME --why TEXT`, which holds its alarm until then. A reason can stop being true before that,
so a waiting pile nobody has checked for three hours is named to its room, which proves the wait and answers with
`pile_track.py checked PAPER PILE --found TEXT`. For the answers, hints, download and unlisted piles
`tools/pile_reasons.py` first sorts every puzzle by what the hint writer and the downloader keep; where that accounts
for all of them it writes the check and the reason itself, and otherwise the wake names the puzzles left over. A date the archive answered with no crossword in the
issue is such a reason too. While
the burn's pacer holds it at no runs, a place in the burn's queue is a reason until the time the pacer wrote down.
