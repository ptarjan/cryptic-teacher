# Nightly jobs

`tools/daily_update.sh` is a queue of small units (`tools/unit_queue.py`), not
one long run. The scheduler fires a tick every ten minutes. The tick only plans,
in seconds and from the main checkout: it asks `tools/daily_units.py` what is due,
and starts each due unit as a detached process with its own lock, time limit,
ledger row and worktree. The puzzles to annotate are chosen beside it, by
`tools/daily_update.sh pick`: that reads the whole set under the usage gates in a
tree of its own (minutes on a busy machine), and leaves its choice in
`daily-picks.json` for the ticks of the next two hours. The units are:

1. `fetch:<fetcher>`, hourly: the newest puzzle of each series. Only
   `fetch:fetch_privateeye` (its Wayback pass reads the Media disk) is
   local; the other five run in `.github/workflows/fetch-puzzles.yml`
   (`CI_FETCHERS`), which commits and pushes them itself. The
   fortnightly TLS (`fetch:tls_puzzles`, read off the issue's image) every
   six hours. Two
   series are not fetched, and `tools/daily_units.py` `SLOW_FETCHERS` says
   why: the Listener's clues are printed only behind the Times' paywall, and
   the Nation's weekly cryptic ended in April 2020. `tools/series_health.py`
   `STALE_AFTER_DAYS` alarms on a series silent past its cadence;
2. `ft-pdf`, weekly: the FT's printable PDFs, on the media disk. The FT rebuilt
   from fifteensquared's write-ups runs in CI (`ft-chain.yml`) after each fetch
   of the posts, to a wall-clock budget; what it leaves is due at its next run.
   `bucket:telegraph`, `xval:globe`, `azed` and `genius` run in CI
   (`telegraph-bucket.yml`, `daily-units.yml`), as do the Times and Telegraph
   blog chains (`blog-chain.yml`); each commits its own filings, e.g. "File
   azed-1738, azed-1739, azed-1740 and 14 more (azed backfill)";
3. `solutions`, every three hours: re-fetches any puzzle still waiting for
   published solutions (`--refresh-unsolved`), fills blank answers from the
   blogs' write-ups (`apply_blog_answers.py`), both in CI, and grades our own
   fills against every copy held, here;
4. `annotate:<id>`: Claude annotates one puzzle. Every new arrival (dated
   within the last two days, or given its official key since) gets one, plus
   up to `ANNOTATE_MAX` older un-annotated puzzles a day, newest first. Each is
   validated, committed and pushed on its own by `tools/puzzle_worker.sh`;
5. `miss:<id>:<entry>`, `reports`: Claude diagnoses a graded miss, and fixes
   the bad hints solvers reported from the site;
6. `blog-facts`, `ratings`, `checks`, `minute`: the derived tables and the
   alerts about a series gone quiet or a corpus defect.

Every unit ends with a `unit-time <key> <seconds>s rc=<n>` line in `.update.log`.
Staying local, and why: `solutions` (`cross_validate.py all --home`, the vote
on the puzzles GitHub leaves because a copy may be on the media disk alone, such
as the FT's PDFs and archive.org's scans; the rest is CI's, the vote on every
other puzzle included: `.github/workflows/cross-check.yml`, whose list of home's
part older than twelve hours fails the unit), `checks` (`hintless_overdue` reads the
local failure ledger and usage gate, `paid_work` the dropped runs' files and what `.failed_fills` keeps, `turn_cost` the
Claude transcripts) and
`cache-sync` (its whole job is writing the media disk).

A unit whose limit is over 30 minutes first waits, in its own process, for the
household's memory gate (`job_after.py space`, where that tool is): the wait is
outside its limit, holds no tree, counts against its class, and `status` shows
it. The queue's own memory, CPU and burn-first gates still decide what starts.

What a unit is charged at the memory gate is its own: `unit_queue.py run` writes
each run's peak memory in its end row, and the next start needs a quarter more than
the highest of the last five. Only the units `daily_units.LIGHT` names may be
charged under 600 MB; they wait for no CPU gate either (seconds of CPU at nice 19).
Those that read nothing under `puzzles/` (`TOOLS_ONLY`) run in trees with `tools/`
alone, beside the whole trees, so an hour-long unit holds none of them up. A unit's
limit counts from when its tree is ready; a setup over 30 s says in the log which
step took it.

Passes over most of the puzzle set go one at a time on a host (`tools/whole_set.py`):
a cross-check by hand while it lists the set and reads its sources' indexes, the
burn's re-plan, the Gale downloader's plan and an index made off the deploy's (ten minutes'
wait at most: trees and units stand still for it). A wait for the turn is added to the unit's
limit. The burn's cloud pick reads a few hundred puzzles and waits for none of them.

A slow or failing unit holds up only itself: a failure is retried after ten
minutes, doubling each time, and a unit past its limit is killed and alerted.
A puzzle published mid-morning is fetched within the hour and annotated at the
next tick. `python3 tools/unit_queue.py status daily` shows what ran, how it
ended and what is running; `UNIT_QUEUE_DRY=1 tools/daily_update.sh` is a tick
that only says what it would start.

It works newest first because that is where readers are: a puzzle gets most of
its visits in the week it comes out. Working oldest first would leave the top of
the site without hints forever. One puzzle a day would never catch up, because
the tracked series publish several puzzles a day between them.

<!-- KNOBS-START generated by tools/build_readme.py — do not edit -->
The two scheduled jobs split the quota deliberately: the nightly's units, started by a tick every ten minutes, annotate every puzzle from the last two days plus at most 3 a day from the backlog, and only below 90% of the week (re-checked as each puzzle starts), while the hourly one spends everything else with no gate: as many runs as land the weekly meter at its limit right at the weekly reset, net of the bridge's own spend, until the weekly meter is spent or the week resets.
<!-- KNOBS-END -->

The hourly job is `tools/prereset_backfill.sh`.

Its shell keeps the planned number of model runs going and does nothing slow
itself. A run that finished is landed (checked, committed, pushed, its queue rows
settled) in a background subshell, at most `CT_LAND_LANES` (5) at their checks at once, the oldest
finished first:

- **Side by side:** the checks. A bag's puzzles share one validator and one loss
  check; if either refuses, each puzzle is checked by itself and a failing one
  goes to its own fix run.
- **One landing at a time** (`worker_in_turn`): the answers carried to a reprint,
  the commit and its push. The puzzles that wait for the turn at the same time go
  in one commit (`worker_commit_soon`), and one by one if that commit is refused.
  Every step on the git index holds `ct-index.lock`.
- **The shell's alone:** the queue and the list of failed runs. A landing hands its
  outcome back in `/tmp/ct-prereset-<id>.land`.

The hourly sync, a reload and the re-exec onto new shell code wait until no
landing is under way, and no landing starts while they wait; model runs go on.
A run that finishes meanwhile keeps its `.rc` file, which is how the shell after a
re-exec finds it. A landing that was killed is done once more, less what it had
committed.

The raw logs of the long jobs are for debugging; the logs Paul reads are written
from them in plain words, one line per unit:

<!-- LOGS-START generated by tools/build_readme.py — do not edit -->
- `tools/burn_log.py` — The burn's human log: .prereset.log, written from the burn's full output.
- `tools/ocr_log.py` — The OCR queue's human log: one plain-words line per unit, written from the queue's raw log.
<!-- LOGS-END -->


## A dropped job loses minutes, not the run

Every long job (the full OCR pass, the book reads, the daily run, the
pre-reset burn) can be stopped, OOM-killed or rebooted at any moment, and what
it filed before then must still reach `origin/master`. A scan filer marks a
source read in its ledger outside the repo, so a puzzle filed off it but never
committed is never filed again. These mechanisms, one shared helper
(`tools/durable.sh`):

- **Commit as it goes.** While a job files, what it filed is committed and
  pushed every `DURABLE_EVERY` seconds by `tools/push_puzzle_commit.sh`,
  which does not touch the working tree the job is still writing into.
- **A reread never shortens a clue by itself.** `scan_queue.file_puzzle` keeps the
  held clue, with its hint, when the new reading only loses words of it, and
  names the light in the verdict's `heldClues` (`keep_longer_text`). The shorter
  reading stands when readers of two OCR engines print it, when the lost words
  are another clue's, and when a person typed it off the page.
- **A bad puzzle or correction row never stops a push, and does not go out.**
  That script checks each push (`tools/push_checks.py --hold`). A stale
  `seeClue` stamp is cleared. A clue set back to the raw reading its
  `source_clue_wrong` row corrects goes out as the row prints it (`set_back`;
  the writer, `puzzle_write.prepared`, does the same). A changed puzzle with a new validator error, and a
  new or edited `source_clue_wrong` or `source_answer_wrong` row that does not
  hold, are left off `origin/master` by a commit on top and kept at
  `refs/push-held/<commit>`; a row the push broke by changing its puzzle is
  pushed and named in an alert.
  The validator's answer on each puzzle is kept for the rest of the push, so a
  check cut off (`CT_ROWS_TIMEOUT`, 120 s) is asked on from there, and one that
  stands still is asked for everything but the puzzles left, which it names
  (`--quick`). A check cut off, or over 10 s, writes a line to stderr with the
  seconds of each part, and how many of them went on waiting for a CPU
  (`tools/push_record.py`).
- **A long-lived reader reads its rows again.** The page queue and the units it
  forks outlive the moves of their tree, so correction rows are read off the disk
  again beside each held file (`source_rows.refresh_rows`).
- **A daily unit that cannot rebase publishes commit by commit.**
  `tools/push_puzzle_commit.sh --run` publishes every commit
  `origin/master` lacks, so a puzzle that cannot be merged is left out alone
  and redone from master by the next run. The unit then ends unfinished (rc 1,
  with an alert). A commit that deletes a copy folded into an original waits
  while the original's `source.reprintedIn` credit is not going out
  (`tools/drop_credit.py`).
- **A commit that no longer replays holds nothing back.** `push_puzzle_commit.sh`
  merges a puzzle clue by clue. What still conflicts is compared with master
  (`tools/already_landed.py`): a change master holds, or held and has since
  written over, is dropped without a word. Anything master lacks is kept at
  `refs/push-batch/conflicts/<commit>` and named once, by puzzle, in an alert,
  while the commits after it go out and the tree moves to current code. To land
  a kept one, run `tools/push_puzzle_commit.sh <commit>`; its ref goes when it
  is published whole.
- **Two trees filing one puzzle meet at the push.** A Canberra Times reprint
  and its Guardian original filed in two trees never conflict. Both push
  scripts ask `tools/push_fold.py` to compare the puzzles a push files with
  those pushed since it was made: the reprint is folded into its original in a
  commit on top. A pair sharing its clues that cannot be folded has the pushed
  one left off, as above, with both ids and the reason in the alert.
- **Commit on stop.** SIGTERM, SIGINT or SIGHUP ends the job's child, commits
  and pushes, then exits; `tools/corpus_queue.py stop` sends the pass TERM and
  waits up to `STOP_GRACE` seconds before it kills anything.
- **Salvage on start.** A SIGKILL runs no trap. A job that sets
  `CT_SALVAGE_PATHS` before sourcing `tools/nightly_worktree.sh` has its last
  run's uncommitted files under those paths, and any commit a failed push
  left, pushed before the worktree is reset.
- **Never held on old code.** The full pass moves its tree to `origin/master`
  after every checkpoint, and its units start as fresh processes off the tree.
  A commit `origin` refuses at push (exit 4 of `push_puzzle_commit.sh`; no check
  does today) can't block that move: it is kept under `refs/durable/refused/<commit>`, the tree
  moves anyway, and then its sources are read again with the new code from
  their cached readings, so nothing is OCR'd twice.

Puzzle files are written whole (a temp file renamed into place), and a `.json`
that does not parse is never committed. Downloads live under one root (see
"Downloaded source material" in [LAYOUT.md](LAYOUT.md)) and derived caches under `~/.cache`, never
`/tmp`, and every fetcher skips what it already has, so a restart resumes. `tests/test_durable.sh` kills a fake job each way
and fails if a scheduled job with no timeout, or one over 15 minutes, does not
use these mechanisms.

## Waiting for solutions: cold solving

The Guardian withholds solutions to its Saturday *Prize* crossword for about a
week. `--refresh-unsolved` re-checks every night until they appear.

So that the newest puzzle is not left without hints for that week, a puzzle
with no answers is *solved* from the clues alone, but only as the first half of
annotating it: the nightly and the burn place it in their annotation queue, and
`tools/puzzle_worker.sh` has one run solve it and then annotate it. The script
then applies that fill again from the committed puzzle; if the applier refuses
it, nothing the run wrote ships and the solve ledger records why. Nothing is
solved that the run will not annotate.

- `tools/solve_packet.py` gives the model the clues and the grid's crossing map.
- `tools/solve_prompt.md` gives it the method.
- `tools/apply_solution.py` is the only way the answers reach the puzzle file.
  It writes nothing unless every entry is answered, every answer has the length
  the grid needs, and all crossing letters agree (around 60 on a 15x15 grid).
- The answers are marked with a `solutions` detail (`model`, `date`, `check`)
  in the file and `solutionsUnofficial` in the index (`true`, `"prize"` for a
  recent puzzle awaiting its key, `"few"` for one or two answers ours;
  `provenance.unverified`). The site says so wherever it shows them: the prize
  wording only for `"prize"`, otherwise that we have not found the paper's
  printed solution, with "N of M" where the paper's own answers or a write-up
  stand behind some, each counted apart (the shim's `printedAnswers` and
  `writeupAnswers`; `provenance.answer_sources`).
- The puzzle keeps being re-fetched. When the official key lands, it replaces
  the model's answers and prints a `BLIND SOLVE GRADED` line with the score. The
  annotation of any clue the model got wrong is thrown away, so the queue
  rewrites it.

## Scheduling

The household bridge runs every scheduled job. Each one's cron line, script,
log and timeout are in `household-plugins/<name>/plugin.toml`. **There must be
exactly one schedule.** A second scheduler is not a fallback: both copies would
annotate the same backlog out of the same weekly quota.

The two annotating jobs are `cryptic-daily` (`*/10 * * * *`, the tick of
`tools/daily_update.sh`) and `cryptic-prereset` (`5 * * * *`,
`tools/prereset_backfill.sh`). While the burn runs, the daily units leave the
backlog to it and annotate only new arrivals, so the two never buy the same
puzzle, and both leave one the burn has lent to a cloud session
(`docs/cloud-workers.md`, off unless its setting says otherwise). `cryptic-books` (`*/10 * * * *`, `tools/acquire_books.sh`) is the same
shape: one book's read a unit (`tools/book_units.py`).
`tools/acquire_books.sh unit <key>` typed by hand goes through the queue too
(`unit_queue.py hand`): the unit's lock, a slot tree, its limit and ledger rows.
It exits 75, having run nothing, when every tree is busy.

The frequent ticks check for work before their worktree setup (a fetch, the
main checkout's follow, a `reset --hard` of the whole tree: ~3 s of CPU each):
`cryptic-gale-inbox` asks `tools/gale_idle.py`, and a tick with nothing to do
exits there. It still runs a full tick every 15 minutes, which is what
carries a pushed fix into its worktree.

`cryptic-books` does the same through `python3 tools/unit_queue.py idle books`
(`unit_queue.why_run`), asked by `tools/acquire_books.sh` before its worktree setup:
a tick is skipped when it could start nothing, as the host is over the memory or CPU
gate, or the planner (`book_units.plan`, marked `SELF_PLANNING` because it reads only
the ledger and `book_queue.py`) names no due unit. `cryptic-daily` always plans, with no
tree; `idle daily` decides whether it starts a new choice of puzzles beside that, which
it does not over those gates. Each queue still runs in full (daily: a choice) once an
hour (`FULL_EVERY`, stamped in
`$XDG_STATE_HOME/cryptic-teacher/units/<queue>.full_tick`).

`tools/build_abbreviations.table()` (2.4 s of CPU to build, paid by every
import of `blog_facts`) is cached in `~/.cache/cryptic-abbreviations-table.json`,
keyed on the bytes of the three lexicons and of `build_abbreviations.py`
itself, so an edit to any of them rebuilds it. `$ABBREVIATIONS_CACHE` moves it.

The shared repo's git config (`.git/config`, so every worktree) sets
`core.untrackedCache=true` (a whole-tree `git status` beside the ~66k untracked
`puzzles/<id>/` shims: 2.4 s to 0.36 s) and `index.version=4` (index 5.9 to
3.9 MB, about 40% less CPU per `git add`); `git config --unset` undoes either.
Not set: `feature.manyFiles`, whose `index.skipHash` older git on the Mac may
not read. No repack: the 33 packs cost no measurable time per commit. A pathspec
with `*` for the series folder (`puzzles/*/*/<id>.json`) opens every shim
folder, ~2 s of CPU a call, so `puzzle_spec` (tools/puzzle_worker.sh) names
the series.

- Output (stdout and stderr) goes to `.update.log` and `.prereset.log`. Both are
  untracked on purpose.
- Each script takes its own lock, so a fire while the last run is still going
  exits at once: `tools/nightly_worktree.sh` holds a `flock` on the job's
  worktree, and `tools/prereset_backfill.sh` a `.prereset.lock` directory.
  Two overlapping backfills would spend the same quota window. A unit of a
  queue holds its own lock and one of the queue's trees (`<tree>-1`,
  `<tree>-2` ..., named to `tools/nightly_worktree.sh` by `CT_JOB`).
- A job that only reads code (`tools/annotate_audit.sh`) sets `CT_SNAPSHOT`
  and runs from a `git archive` of those paths at `origin/master`, with no
  worktree: no checkout, reset or fast-forward to pay for.

## The `claude` credential

A scheduled run needs the `claude` CLI already logged in, as the user the
scheduler runs as.

- This works wherever the credential is a readable file:
  `~/.claude/.credentials.json`, or a directory named by `CLAUDE_CONFIG_DIR`.
- It does not work where the credential is in a desktop keyring that only a GUI
  login session can unlock. **On macOS**, the CLI keeps its OAuth token in the
  login keychain. cron runs outside that session, so every run fails with
  `Not logged in · Please run /login` and the backlog never drains. On macOS,
  schedule the jobs with a per-user LaunchAgent in `gui/<uid>` instead of cron,
  and remove the plugin's schedule when you add it; do not run both.
- A scheduler gives a job a bare `PATH` that does not include the `claude`
  CLI. The scripts source `tools/claude_path.sh` to find it.

## Small footprint

A machine short of disk or memory sets `small_footprint` in its local.json;
what that changes, and the keys beside it, are in `tools/footprint.py`.

`small_footprint_hours` (`"01:00-07:00"`, Edmonton time) keeps heavy work to the
hours a machine is not wanted for other things. Outside them the burn starts no
hint run and the queue no heavy daily unit (`daily_units.waits_for_hours`);
what is in flight finishes and lands, hand requests, newest-puzzle fetches and
the annotations of what they bring start at once, and the burn's cloud lane goes
on picking, sending and landing by the quota alone (`burn_pace.widths`).
`python3 tools/footprint.py hours` says what is in force.

With it on, a job tree's `puzzles/` is the main checkout's own files under a
second name, read-only (`tools/link_tree.py` says why that is safe). Where they
cannot be linked (one disk mounted twice), a job's tree is written out whole if
the disk has ample room (`tools/footprint.py whole`), else the job stops and
says so. To switch it on, set the key; each job's
next start links its tree, one made whole before too (about a minute, once). To
switch it off, set it to false: linked trees stay as they are and stay safe, new
ones are written out whole. To be rid of the links, run
`python3 tools/tree_sweep.py idle --hours 0 --force`, which removes every tree
nothing is using or keeps work in, and `git config --unset core.trustctime`.
`python3 tools/link_tree.py status TREE` says how much of a tree is its own
(`du` on one tree counts the shared files too). A tree is shared again once a
day, and at once when a narrowed one is made whole; one left with over a quarter
of its puzzles unshared is said in the job's log.
