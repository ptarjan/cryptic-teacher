# Cloud workers

Protocol for a Claude Code cloud session that was handed work on this repository. The task text says what
the work is; this file says how it is done here.

## A hint batch

The hint burn (`tools/prereset_backfill.sh`) can lend part of its queue to cloud sessions. Such a task is
headed "Hint batch" and names a batch, a branch `claude/burn-<batch>` and its jobs. A job is one run: a puzzle's id
(solve it cold, then hint it), `hint:ID` (its answers are held: hint it) or `hint:ID,ID,...` (a bag: the few clues
due on each of several puzzles, in one run).

**Rules for the session**

- Run the four commands of the task, in order, and nothing else. `tools/cloud_run.sh` starts one worker
  for each job, several at a time; those do the solving and the hints. Do not solve, hint, mend or judge a
  puzzle yourself, and do not edit files.
- Push nothing yourself. The script pushes to `claude/burn-<batch>` and to nothing else. Never push to
  `master`, never open a pull request.
- `wait` returns after about nine minutes. Call it again until it says `all done`. A session that ends its turn
  earlier stops its workers with it.
- A puzzle that failed needs nothing from you: the machine that sent the batch reads the same result,
  judges it, and queues the puzzle again when that is right.
- If `start` fails, say what it printed in your last message and stop.

**What a batch pushes.** One commit a job, on a branch that shares no history with `master`: `results/<id>/`,
a bag's under its first id, with the run's exit status, log, fill, annotations, the replies to its second look's calls (`asked`, which home
judges) and its rows of the shared tables. The last
commit is the report, with the trailers `Cloud-Usage`, `Cloud-Run` and `Cloud-Report`.

**What happens to it.** The branch is data, never merged. `tools/cloud_burn.py` checks that each result
holds only the files such a run leaves, and the burn applies it to the committed puzzle with the checks a local
run gets, so a batch cannot publish anything by itself: a fill and its annotations through `worker_apply`
(`tools/puzzle_worker.sh`); hints on held answers through `cloud_burn.py hints`, which runs
`annotate_check.py` as the session did, on the file and the list of due clues as home has them. A hint with nothing
wrong on record is therefore never replaced, and one that does not spell the published answer is never written.
A bag's puzzles are judged one by one, and one that `master` changed since is dropped and queued again. The
leases that keep two machines off one puzzle are described in `tools/cloud_burn.py`. The branch is
deleted some hours after its report.

**What it cost.** `poll` writes the report's `Cloud-Usage` totals to the state folder's `log.jsonl`, which
outlives the branch. The daily review prices them beside home's sessions (`tools/burn_cloud.py`).

## Running batches

```sh
python3 tools/cloud_burn.py batches          # the setting: how many at once, how many puzzles each
python3 tools/cloud_burn.py batches 1 4      # one batch of four puzzles at a time
python3 tools/cloud_burn.py batches 0        # off; what is out still comes home
python3 tools/cloud_burn.py status           # what is out, back and landed
python3 tools/cloud_burn.py session claude-haiku-5-5 once   # the next batch's own session on that model
python3 tools/cloud_burn.py session off      # the default model again
```

A batch's own session only starts the runs, waits and reports; `session` names its model, for one batch (`once`) or
until it is set to off, which is the default. The runs that solve keep theirs. A batch whose session stops early is
handled as any other: what its runs pushed is landed, and the rest goes back to the queue when its time is up.

The setting is off by default and read by the burn at every turn, so a change needs no restart. The width log
carries the same status words. A batch takes the first puzzles in the burn's order that need only this
repository: no page image to read, no blog post to compare with, no unread preamble and no grid search
(`cloud_burn.home_only`). Puzzles with a few clues due go in bags, chosen as the burn chooses its own
(`tools/clue_bag.py`); a bag is never cut, so a batch may pass its size by the rest of one, and a bag of only a
few clues stays in the burn's queue while whole puzzles are queued (its docstring, "THE HOLD"). What must stay home is
remembered for a day and does not count against the next pick, so a long stretch of it does not hold up what
stands behind. `python3 tools/cloud_burn.py count` tells of a queue on stdin how many can go and why the rest cannot.

**What home starts meanwhile.** While the cloud takes work, the burn starts at home only what is home's: the
puzzles above that must stay, those its launch checks refuse, those the cloud had and did not land, conversations
begun at home, and hand requests (which a batch may take too: whichever has a place first). The rest of the
Annotate queue waits for the cloud, bags too; the pool's line says "N queued (M for home)". The backfills and the
second look are home's as before. Home takes everything again by itself when the setting is 0 or the record says the
cloud takes no work: a batch would not start, the newest batch old enough to judge (three times the slowest first
result of the last fifty) brought nothing back, or the branches cannot be read. The status line then ends "home takes
everything: WHY". The next session that starts, or the next result that comes home, hands the work back. The rule
is `tools/cloud_burn.py`'s (`Whose`, `not_taking`); an idle home with nothing of its own is no fault to the burn's
alarm or the daily review, and an idle cloud with puzzles waiting is.
