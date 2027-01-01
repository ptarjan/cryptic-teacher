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
  judges it, and queues the puzzle again when that is right. What a usage limit cut off or left unstarted goes to a
  later batch by itself, and so does the rest of a batch whose session stopped without a report (`cloud_burn.SILENT_S`).
- If `start` fails, say what it printed in your last message and stop.

**A preamble nobody has read** is read by the batch as a step before the puzzle's first hint: `tools/read_preamble.py`,
home's own command, so its prompt, its one more try after a refused reply and its checks are the same. The reading is
committed in the session's clone, which no one else sees, so the hint run after it cannot change it, and it goes with the
result as `grants/<id>.json`. A job whose preamble could not be read is not run, and its puzzles are home's. Home files the
reading through the same checks (`cloud_burn.file_readings`) in a commit of its own, then applies the hints, which are judged
by it. If the puzzle has a reading by then, that one stands. A refused reading lands none of the hints. A
GitHub runner does the same: it publishes a turn's readings first, then judges the hints. A second reading, which a run
that withdrew asks for, is made at home.

**What a batch pushes.** One commit a job, on a branch that shares no history with `master`: `results/<id>/`,
a bag's under its first id, with the run's exit status, log, fill, annotations, the replies to its second look's calls (`asked`, which home
judges) and its rows of the shared tables. The last
commit is the report, with the trailers `Cloud-Usage`, `Cloud-Run` and `Cloud-Report`. A batch whose last runs were cut
off (a used-up quota) is reported by the script itself, without usage, since its session may be cut off as well.

**What happens to it.** The branch is data, never merged. `tools/cloud_burn.py` checks that each result
holds only the files such a run leaves, and the burn applies it to the committed puzzle with the checks a local
run gets, so a batch cannot publish anything by itself: a fill and its annotations through `worker_apply`
(`tools/puzzle_worker.sh`); hints on held answers through `cloud_burn.py hints`, which runs
`annotate_check.py` as the session did, on the file and the list of due clues as home has them. A hint with nothing
wrong on record is therefore never replaced, and one that does not spell the published answer is never written.
A bag's puzzles are judged one by one, and one that `master` changed since, by more than other hints, is dropped and queued again. A solve whose
puzzle was answered from another source while it was out is not dropped: its hints whose clue is unchanged and whose
answer agrees are landed as a bag's (`cloud_burn.mend`), once the burn's tree has those answers. The
leases that keep two machines off one puzzle are described in `tools/cloud_burn.py`. The branch is
deleted some hours after its report. Who applies a result, home or a GitHub runner, is a setting: "Who lands", below.

**What it cost.** `poll` writes the report's `Cloud-Usage` totals to the state folder's `log.jsonl`, which
outlives the branch. The daily review prices them beside home's sessions (`tools/burn_cloud.py`), and says what a clue cost against the
same kinds of puzzle in the week before (`like_for_like`). `tools/burn_cloud.py ledger` also gives each
batch taken in a ledger (`tools/annotate_ledger.py`) row a kind (cold solves, puzzles with answers, and the Listeners of each apart), with
its share of the batch's cost, the clues that gained a hint and those attempted without one; its wake rule
judges each kind's $/clue against that kind's own best.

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

A puzzle with a page image goes only while nothing asks for a look at it: no clue is withheld for its text, blank or
damaged (`cloud_burn.page_unasked`); one that does ask stays home, its page found on disk by name and not opened
(`cloud_burn.page_held`). One still to be solved whole goes with its damaged clues, and its packet names them as
possibly misprinted (`solve_packet.damaged`): the page would mend those few, and the rest is most of the work. No picture goes with any of these. The run is told that the page is kept elsewhere, and a clue it
withholds because its text looks damaged (`clue_cutoff.blames_text`) comes home marked `recheck`, so home's next run on the puzzle asks for that clue again with the page open. Its view names
the clues in doubt (`pageAway`), and a `printedClue` that rewords a clue by more than a misread, or cites a scan the run cannot have seen, is never a
stop there: the check withholds the clue itself, marked the same way, with the run's reading in the note (`annotate_check.drop_unread_rewords`).

**Page pictures.** A puzzle whose run must read its page is home's unless the setting names it:

```sh
python3 tools/cloud_burn.py pictures             # the setting: off unless set
python3 tools/cloud_burn.py pictures all         # or the ids of a few
python3 tools/cloud_burn.py pictures off
```

It then goes with the cut pictures of its page (`tools/cloud_pictures.py`), once they are cut: `cloud_burn.py cut` does
that beside the pool, in the queue's order, and until then the puzzle is home's. They may not be public, so they are in a
private repository, which the routine clones beside this one. Home's file `pictures-repo`, in the folder of the settings, names it; no
file, log or message here does. That repository holds the pictures of what is out now and nothing else, as one commit replaced whole: each poll takes out what has come home. GitHub is
asked before every push whether it is private, and nothing is pushed on any answer but yes. A puzzle whose pictures
cannot be cut or sent is home's again. The session has the pictures only, not the page, so `scan_crop.py zoom` tells it
so. Its result says in its log how often the run opened a picture, and home judges it, never a GitHub runner, which has
no page to look at.

With two sources a session starts in the folder above both clones, so the task names every path in full, and the hooks of
`.claude/settings.json` are not loaded. What must hold there is in the code instead: `tools/cloud_run.sh start` installs
a pre-push hook (`tools/picture_guard.py`) and does not start without it, and what a run hands back goes through the same check
before it is committed. It refuses a picture under any name or encoding, and any file of the sources clone, and that
clone's name; the runs read a copy of the pictures in the batch's own folder.

**A code job with pictures.** A job that changes code and must look at page pictures, or at saved blog posts, runs in the
private repository alone and cannot push here. It leaves a patch there, and home judges and lands it:

```sh
python3 tools/cloud_pictures.py put JOB ID...    # the cut pictures and saved posts of these puzzles, under jobs/JOB/
python3 tools/cloud_patch.py brief JOB           # the lines its task needs
python3 tools/cloud_patch.py land JOB [TREE]     # once it has reported: PUSHED <sha>, or REFUSED <why>
python3 tools/cloud_pictures.py end JOB          # landed or given up: all of it is taken out
```

`tools/cloud_patch.py` says what it refuses. The rule on pictures is `banned` in `tools/picture_guard.py`: no commit may bring
a picture, any other binary or a long stretch of encoded bytes into this repository. `tools/push_checks.py` asks it of every
push, where only the site's icons and the word lists of `ALLOWED` may change. While a code job is out, the private
repository is only added to, so its session and the batches' polls do not lose each other's commits. `end` of the last one
makes it a single commit again.

What an earlier run left of a puzzle, its fill or hints (`tools/kept_fill.py`), goes with it: home pushes those files as the
one commit of `claude/kept-BATCH`, and the batch's runs start from them. When that push fails the batch does not go:
its puzzles stay in the queue for the next pick (`cloud_burn.wait_for_kept`). A run that a usage limit ended leaves what it
had written, which home keeps as it takes the result in, so the next batch pays for the rest only (`cloud_burn.keep_cut_off`).
The mark that has kept work used again goes when the puzzle lands.

The number of batches is 0 by default and read by the burn at every turn, so a change needs no restart. The width log
carries the same status words. A batch takes the first puzzles in the burn's order that need only this
repository: no page image that must be read (but see "Page pictures") and no preamble to read a
second time (`cloud_burn.home_only`). One with a cached blog post and all its answers goes without the post, which never leaves home: see
"Who lands". One that lacks answers waits only while the post's reader, run over it at the pick, would give some
(`apply_blog_answers.would_file`). The runner that judges the queue (below) has the posts too, and files all
of those before it judges, in one commit (`tools/file_posts.sh`); what it could not file, or has no post for, the lane files
beside the pool, by code alone (`cloud_burn.py posts`, `cloud_lane.sh cloud_posts`).
Page pictures not cut yet are cut at home, as they are private, beside that and three at a time (`cloud_burn.py cut`,
`cloud_cut`). No run starts here on either meanwhile (`cloud_burn.KINDS` "waits"),
and once done the puzzle is the cloud's. Otherwise it is a solve like any other, and
a change to the reader that lets it fill one makes that puzzle home's again. A puzzle held as its clues alone (`tools/clues_only.py`) is a solve like any other: the
session has its record from the repository, searches the grid itself and hands back the same fill and hints, and home or
the runner derives the grid from that fill again as it files it. Only those whose grid is made from a page kept
at home stay (`clues_only.from_the_record`). When such a puzzle's preamble must be read before its hints, the session's fill is
filed at home and the preamble read there. Puzzles with a few clues due go in bags, chosen as the burn chooses its own
(`tools/clue_bag.py`); a bag is never cut, so a batch may pass its size by the rest of one, and a bag of only a
few clues stays in the burn's queue while whole puzzles are queued (its docstring, "THE HOLD"). A puzzle that lacks
only answers sent back to be solved again may be in a bag too: its hint gives the answer, and home or the runner files
it only if a solve's own checks pass (`apply_solution.file_reopened`). On its own it is a solve. A puzzle whose
commit still waits for the burn's push is passed over until master has it, as the session reads master's file
(`cloud_burn.unpushed`). What must stay home is
remembered for a day (a preamble to read again for an hour) and does not count against the next pick, so a long stretch of it does not hold up what
stands behind. `python3 tools/cloud_burn.py count` tells of a queue on stdin how many can go and why the rest cannot.

**Who judges what can go.** A GitHub runner (`.github/workflows/burn-facts.yml`) reads every puzzle the burn may queue each
time `master` has moved, and pushes the answers as the one commit of the branch `burn-facts` (`tools/burn_facts.py`): whether it is a solve,
how many clues are due, whether its cached blog post gives answers, whether a clue asks for the page, which launch checks refuse it, and its index row. A pick fetches
that file and opens no puzzle. A puzzle `master` changed since it was judged waits for the next file. Home adds what only it
has: the leases, the failure ledger, the page images and a blog post the runner has not got. With no file younger than an hour and a half a pick reads
the puzzles itself; the burn's re-plan and its reader of changed puzzles wait for the runner's next file instead, read at
home only when the newest is six hours old (`burn_facts.SILENT_S`), and a home reading under way stops, keeping what it
read, once a file arrives (`prereset_plan.facts_came`). Each re-plan's line in the burn's log says how long it took and
whose reading it went by. A run of the workflow judges for 50 minutes and asks for the next as it ends, also when GitHub lost its runner. The burn's re-plan goes by the same file (`prereset_plan.replan`), so it waits for no
other pass over the set: the file's first line has the lists made of every puzzle (the oldest of each series, `/showcase/`'s
picks, the indicators no hint links yet), and each puzzle's line which held puzzles it copies, which clues look cut short
and whether a reread may change an answer. A puzzle new in it joins the queue at the next plan, a quarter of an hour
at most; one that has nothing left to do leaves. A puzzle changed here and not on `master` yet is judged here.

**What home starts meanwhile.** While batches are set, the burn starts a run at home only on a puzzle the cloud cannot do:
something it needs is stored only at home. Those are a page image that must be read, a blog post that gives answers not
filed yet or a cloud result of it did not pass (or an index of the posts that does not read), a second reading of its preamble, a clue list whose grid is made
from a page here, and a conversation whose session is on this machine. A puzzle the launch checks refuse is brought to home
too, for the record; if they let it by after all it is the cloud's (`cloud_lane.sh cloud_only`). All else waits for a batch, bags
and hand requests too, the requests first. The pool's line says "N queued (M for home, K being prepared)": M could start here, K wait for the step above, and
the log rings when K has not fallen for half an hour (`burn_log.py` "unready"). And once an hour the log says why:
"cloud: M of N ready puzzles are home's; 290: it has a page image to read; ...". `cloud_burn.py count` says the same of a
queue on stdin.

What fails is tried again in the cloud, not at home. A session that would not start waits 5 minutes for the next, then
10, 20 and 30. A result that did not land, a run cut off and a batch that fell silent go in a later batch. A puzzle sent three times in
a week with nothing landed rests a day after each further try, off the queue. Fewer puzzles than make a batch wait a quarter of an hour
for more, then go as a small one. Hints written in the cloud that do not validate at home get no fix run here: the failing clues are dropped and are due
again. The status line then says "the cloud takes no work: WHY", and the burn's alarm rings for an idle cloud with puzzles
waiting; home takes everything only when the setting is 0.

When the quota pace allows more runs than go here and in the setting's batches, more batches go: one for each six runs,
or part of six, up to twice the setting (`MOST_TIMES`) and no more than what is queued for the cloud fills
(`cloud_lane.sh cloud_width`, the file `extra` of the state folder). This machine's memory and cores are no part of it.
The pace alarm then goes by the batches: it rings when fewer are out than wanted with work waiting, or when the most
allowed is not enough and the queue would last to the reset; and by the width here when home's own queue is held back.
The field and blog backfills and the second look are home's as before: a batch has no job for them.

**The nightly's arrivals.** `daily_update.sh` leaves a puzzle to the burn when the burn runs, the cloud takes work, and
the puzzle is lent out or waits in the burn's queue (`.ct-runs/prereset_backfill/.queue`) as the cloud's
(`cloud_burn.py nightly`). It runs the rest itself: what is home's, what the burn has not queued yet, and everything
while the setting is 0 or the burn is down. A puzzle with no clue a run could write is run by neither. The pick asks,
and the unit asks again with its lock held.

## Who lands

```sh
python3 tools/cloud_burn.py land             # the setting: who checks and publishes what comes back
python3 tools/cloud_burn.py land cloud       # a GitHub runner, for the batches sent from now on
python3 tools/cloud_burn.py land home        # this machine, the default; it takes back what no runner has published
tools/cloud_publish.sh replay BATCH...       # judge pushed batches from the commits they read, and publish nothing
```

With `cloud`, the workflow `.github/workflows/cloud-landings.yml` runs `tools/cloud_publish.sh`: `master`'s own
code and the shell functions home lands with (`cloud_unpack`, `cloud_apply`, `worker_apply`), several results at a
time, and one commit for all that passed in a turn. One run at a time, by the workflow's concurrency group. The
session's branch is still only data, and the session still has no way to `master`.

**The runner only publishes.** A puzzle that passes every check is published. One with an answer the second look doubts is
published without that answer, which is sent back once to be solved again, as at home, in a commit "Reopen N puzzles". Anything
else is left to home, which judges it again from the start and alone files failures, withdraws, mends or asks a model.
`cloud_burn.py land-again MOST` hands results that wait at home to the runner once more, for when it has learned to land them.
So a not-landed row is always home's, and so is its reason. A puzzle with a cached blog post is always left to home
(`"post"` in its job): the runner that lands has no posts, and home's apply compares every answer with the post
(`apply_solution.check_sources`), as for a run of its own. One that fails there stays home for its next run
(`cloud_burn.POST_HOME`), as only home can tell a run what the post says. Work kept of such a puzzle is never pushed
to the public branch a session starts from (`push_kept`), as it may quote the post. A bag goes as a whole: one puzzle left leaves them all.

**The ledger** is the branch `burn-landings`, one commit holding `landings.json`: the batches offered to the runner, and
for each result `landed` or `home` with why. The runner moves it in the same atomic push as the puzzles, and every
writer moves it only from the state it read, so a result is on `master` exactly when the ledger says `landed`. Home
lands a result itself only after `home` stands there. It takes one back when the runner left it, when it has waited
`WAIT_S` (`tools/cloud_landings.py`) and the runner has said nothing of any result for as long, when the runner takes no
more of its batch (`MARGIN_S` before the leases end), or when the setting is home again. A workflow that is down costs
that wait and nothing else, and one that is only behind keeps its queue.

**When master moved first.** A session reads `master`, which can be ahead of home's tree. Before home lands a result it
looks at each puzzle on `master` as the last poll fetched it: one whose answers, or hints, are there already is settled
with no check, no failure record and no second run (`cloud_burn.py there`). A ledger that cannot be read or written
settles nothing: the runner's results wait for a later poll, and the log says what git said. A batch the ledger lacks
because its offer did not get through is offered again at each poll once its session has pushed.

**A push that times out.** Every small push from home (kept work, offers, the ledger, deleted branches) goes through
`cloud_burn.py push`, which tries again after each of `PUSH_WAITS` seconds and says so only when the last try fails too.
Before the poll pushes, it has one index cover the clone's packs when more than 40 lie outside it
(`gitio.py index_packs`): git looks for an object in every pack that has no such index. It repacks nothing.

**What home does after.** It reads the ledger at every poll, writes the landed rows, clears the puzzle's failures, asks
for the scan of a misread clue again, and keeps the puzzle leased until its own tree has the published file.

The workflow uses its own `github.token`, whose pushes start no other workflow, so the script starts `check.yml`
itself after each push; that tests the commits and builds the site as any push does.
