# Cloud workers

Protocol for a Claude Code cloud session that was handed work on this repository. The task text says what
the work is; this file says how it is done here.

## A hint batch

The hint burn (`tools/prereset_backfill.sh`) can lend part of its queue to cloud sessions. Such a task is
headed "Hint batch" and names a batch, a branch `claude/burn-<batch>` and the ids of some puzzles.

**Rules for the session**

- Run the four commands of the task, in order, and nothing else. `tools/cloud_run.sh` starts one worker
  for each puzzle, several at a time; those do the solving and the hints. Do not solve, hint, mend or judge a
  puzzle yourself, and do not edit files.
- Push nothing yourself. The script pushes to `claude/burn-<batch>` and to nothing else. Never push to
  `master`, never open a pull request.
- `wait` returns after about nine minutes. Call it again until it says `all done`. A session that ends its turn
  earlier stops its workers with it.
- A puzzle that failed needs nothing from you: the machine that sent the batch reads the same result,
  judges it, and queues the puzzle again when that is right.
- If `start` fails, say what it printed in your last message and stop.

**What a batch pushes.** One commit a puzzle, on a branch that shares no history with `master`:
`results/<id>/` with the run's exit status, log, fill, annotations and its rows of the shared tables. The last
commit is the report, with the trailers `Cloud-Usage`, `Cloud-Run` and `Cloud-Report`.

**What happens to it.** The branch is data, never merged. `tools/cloud_burn.py` checks that each result
holds only the files a run leaves, and the burn applies the fill and the annotations to the committed puzzle
with the checks a local run gets (`tools/puzzle_worker.sh`), so a batch cannot publish anything by itself. The
leases that keep two machines off one puzzle are described in `tools/cloud_burn.py`. The branch is
deleted some hours after its report.

## Running batches

```sh
python3 tools/cloud_burn.py batches          # the setting: how many at once, how many puzzles each
python3 tools/cloud_burn.py batches 1 4      # one batch of four puzzles at a time
python3 tools/cloud_burn.py batches 0        # off; what is out still comes home
python3 tools/cloud_burn.py status           # what is out, back and landed
```

The setting is off by default and read by the burn at every turn, so a change needs no restart. The width log
carries the same status words. A batch takes the first puzzles in the burn's order that need only this
repository: cold solves with no page image to read, no blog post to compare with, no unread preamble and no grid
search (`cloud_burn.home_only`). The rest stay with the local burn.
