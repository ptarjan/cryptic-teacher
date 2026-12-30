#!/usr/bin/env python3
# Does the burn's human log say, line by line, what each puzzle did and how wide it runs?
#
#     python3 tests/test_burn_log.py
#
# Raw burn lines in, human lines out (tools/burn_log.py); noise out.
import os
import pathlib
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import burn_log as B
from _check import label_last_indented as check, fails

T = 1_800_000_000  # a fixed instant; only the clock text depends on the zone
def run(lines, t=T):
    log = B.Log()
    out = []
    for i, line in enumerate(lines):
        out += log.feed(line, t + i)
    return out
def bare(lines):  # without the HH:MM stamp
    return [x.split(" ", 1)[1] for x in lines]

WIDTH = ("width 15 (cap: memory 15, cpu —, load 20, quota pace 22) · weekly 98% now, 19.4h to its reset, "
         "aiming 19.40h out; bridge 2.1 pts/h; was 21")
check(bare(run([WIDTH])), ["── 98% of the week's quota used, resets in 19h"],
      "a width line becomes a plain status line: no width, no limit")
check(bare(run(["width 22 (cap: memory 22, cpu —, load —, quota pace 22) · weekly 50% now, 80.0h to its reset"])),
      ["── 50% of the week's quota used"],
      "a width at its quota pace says only the week used")
check(bare(run(["width 0 (cap: memory 0, cpu —, load —, quota pace 0) · weekly 100% now, 3.0h to its reset"])),
      ["── paused: the week's quota is used up, resets in 3h"], "width 0 with the week spent is a pause")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, pressure 1, quota pace 5) · weekly 50% now, 80.0h to its reset; "
                 "pressure some avg10 34.00 avg60 20.00, full avg10 15.00 avg60 12.00, swap cycled 0.10 MB/min, held to 1; was 3"])),
      ["── slowed to 1 at a time: the machine is under heavy load · 50% of the week's quota used"],
      "a pressure hold is a slowdown with its reason, in words")
PWIDTH = "width 1 (cap: memory 9, cpu —, load —, pressure 1, quota pace 5) · weekly 50% now, 80.0h to its reset; 1 in flight"
PWHY = "  why: x · pressure some avg10 5.86 avg60 3.20, full avg10 2.10 avg60 1.40, swap cycled 29.37 MB/min, held to 1; was 1"
check(bare(run([PWIDTH, PWHY, PWHY])),
      ["── slowed to 1 at a time: the machine is under heavy load · 50% of the week's quota used"],
      "a why line after the width line adds its PSI numbers to the sidecar only: the status line says the same once")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, quota pace 1) · weekly 50% now, 80.0h to its reset, "
                 "overnight cap 1 to his wake Mon 07:00 Pacific; was 3"])),
      ["── 1 at a time overnight · 50% of the week's quota used"],
      "an overnight cap is named")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, overnight 1, quota pace rush, reset plan rushing) · "
                 "1 in flight · 0 committed last hour"])),
      ["── 1 at a time overnight"],
      "a rush held to the overnight cap names it from the caps, with no why line yet")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, pace unknown 1, quota pace —) · 1 in flight · 0 committed last hour"])),
      ["── 1 at a time: the usage pace is not known yet"],
      "a width held for want of a pace (meter unread, no rate yet) is named, not left bare")
check(bare(run(["width 1 (cap: memory 1, cpu —, load —, pace unknown 1, quota pace —) · 1 in flight"])),
      ["── slowed to 1 at a time: low memory"],
      "a machine cap at the same width is named before the unknown pace")
check(bare(run(["width 0 (cap: memory 9, cpu —, load —, quota pace 0) · weekly 50% now, 80.0h to its reset, "
                 "overnight cap 0 to his wake Mon 07:00 Pacific; was 1"])),
      ["── waiting: nothing may start right now · held by overnight cap 0 · weekly 50% used"],
      "a waiting line names its limit")
check(bare(run(["width 0 (cap: memory 15, cpu —, load —, disk floor 0, quota pace rush) · 15 in flight · 237 committed last hour"])),
      ["── waiting: nothing may start right now · the disk is under its free-space floor"],
      "a width of 0 the disk's floor set says so, not that memory allows 15")
check(bare(run(["width 0 (cap: memory 15, cpu —, load —, home hours 0, quota pace 3) · 0 in flight · 0 committed last hour"])),
      ["── waiting: nothing may start right now · outside this machine's hours"],
      "nor when the hours set it")
check(len(run([WIDTH, WIDTH])), 1,"the same width twice says nothing new")
RUSH = ("width 15 (cap: memory 15, cpu —, load —, quota pace rush) · weekly 6% now, 140.0h to its reset; "
        "bridge 2.1 pts/h; cores unread; memory 6.2 GB available less 4 GB kept free, 250 MB a run, "
        "swap 4.0/4.0 GB used; was 13")
check(bare(run([RUSH])), ["── 6% of the week's quota used"],
      "a rush at the memory limit is not a slowdown: the status says the week used")
check(bare(run(["  why: weekly 10% now; memory 6.9 GB available less 4 GB kept free, 250 MB a run, swap 3.3/4.0 GB used; was 12",
                 "width 11 (cap: memory 11, cpu —, load —, quota pace rush) · 0 in flight · 0 committed last hour"])),
      ["── working"],
      "the burn's width line takes the memory numbers from the why: line before it")
check(B.limit_note("usage pace", False, "memory 9.0 GB available less 4 GB kept free"), None,
      "only a memory limit carries the memory numbers")

check(bare(run(["committed Annotate azed-2702"])), ["✓ Azed 2702 wrote hints"], "annotate commit")
check(bare(run(["reapply_annotation: puzzles/independent/1995/independent-2682.json: 12-across: annotation dropped, "
                "origin's clue words or answer differ (session AFRICANDER, origin AFRIKANDER)"])),
      ["✂ Independent 2682 12-across hint dropped on replay (session AFRICANDER, origin AFRIKANDER), left blank for the next run"],
      "a hint dropped on replay is said with both answers")
check(bare(run(["committed Backfill wordplay.anaLoneEdge for azed-2581"])),
      ["✓ Azed 2581 re-shaped anagram of a lone edge letter"], "backfill commit")
check(bare(run(["  [azed-2581] bag of 4 puzzles, 6 clues: wordplay.anaLoneEdge — with: a-1 b-2 c-3 "])),
      ["▶ bag of 4 puzzles, 6 clues: re-shape anagram of a lone edge letter"], "a backfill bag names its rule in plain words")
check(bare(run(["  [azed-2581] bag of 9 puzzles, 31 clues: annotate — with: a-1"])),
      ["▶ bag of 9 puzzles, 31 clues: write the missing hints"], "an annotate bag")
check(bare(run(["  [azed-2581] bag of 3 puzzles: wordplay.anaLoneEdge — with: a-1 b-2"])),
      ["▶ bag of 3 puzzles: re-shape anagram of a lone edge letter"], "a resumed bag, its clue count not known")
check(bare(run(["committed Re-check against its blog: times-25738"])),
      ["✓ Times 25738 re-checked against its blog"], "blog re-check commit")
check(bare(run(["  [everyman-3470] the run withdrew its own work, kept for the next run — 1-down MUNTJAC has no clean parse"])),
      ["✗ Everyman 3470 not filed: 1-down MUNTJAC has no clean parse — its work is kept and the next run starts from it, "
       "once the puzzle or our check changes",
       "⚠️ everyman-3470 withdrew its own work; triage it with `failed_inputs.py triage annotate`"],
      "a withdrawal keeps its reason in one line, then wakes the room to triage it (b4596de9b92)")
check(bare(run(["  [a-1] transient failure — its conversation is kept to resume at the next start"])),
      ["✗ a-1 cut off (limit or crash), will resume"], "a cut-off run")

noise = ["annotation loss check: 1 puzzle(s), none left short", "push_puzzle_commit: batched 4 commit(s); pushing in 45s",
         "  [azed-2702] started", "sync: tree at 34b6b4e82dd, 0 runs in flight", "annotate ledger: 0 sessions since 2026-11-03",
         "wordplay.anaSelectEdge backlog: azed-1 azed-2", "  weekly 99% -> 99% in 0.087h at width 6.18",
         "  [x-1] did not validate — handing the errors back rather than discarding the puzzle",
         "(JSON: `entries` is a list of strings", "  [a-1] bag of 4: 2 changed, 1 produced no change, 1 not shipped, 0 to solve again",
         "x-1 failed on this puzzle and is skipped until it changes"]
check(run(noise), [], "debug lines produce nothing")
check(bare(run(["  [a-1] bag hit its turn limit after 9 of 30 puzzles; 21 untouched go back in the queue (3 changed, 6 kept ours, 0 not shipped)"])),
      ["✂ bag hit its turn limit after 9 of 30 puzzles; 21 untouched go back in the queue"], "a bag stopped by its turn limit is one plain line")

EMPTY = "--- pool of 6: 0 in flight (0 running), 0 queued ---"
check(run([EMPTY]), [], "an empty queue for a moment is not idle")
log = B.Log()
log.feed(EMPTY, T)
check(bare(log.feed("sync: tree at x", T + 301)), ["── idle: nothing queued"], "idle after five empty minutes")
check(log.feed("sync: tree at x", T + 400), [], "idle is said once")

# Past its deadline the burn drains and runs its end-of-run passes (the validator's
# --tighten can take half an hour): no runs in flight then is meant, not short.
log = B.Log()
log.feed(WIDTH, T)
log.feed("deadline reached — stopping", T + 1)
log.feed("--- pool of 16: 0 in flight (0 running), 2 queued ---", T + 2)
check([x for x in log.feed("sync: tree at x", T + 2 + B.SHORT_S + 60) if "in flight against" in x], [],
      "a burn stopping at its deadline is not warned short of runs")

log = B.Log()
log.feed(WIDTH, T)
got = []
for i, line in enumerate(["wordplay.anagramCharade backlog: a-1 a-2", "--- pool of 15: 0 in flight (0 running), 290 queued ---"]):
    got += log.feed(line, T + 10 + i)
check(bare(got), ["── next: re-shape anagram fodder filed as a charade, 290 queued",
                  "── 290 ready to do · 98% of the week's quota used, resets in 19h"],
      "a switch of backlog is a next: line in plain words and a full status line")

log = B.Log()
log.backlog = {"wordplay.anagramCharade": {"azed-1759": 2, "azed-2689": 1}, "unknown.key": {"x-1": 3}}
log.feed(WIDTH, T)
got = []
for i, line in enumerate(["wordplay.anagramCharade backlog: azed-1759 azed-2689", "--- pool of 15: 0 in flight (0 running), 2 queued ---"]):
    got += log.feed(line, T + 10 + i)
check(bare(got)[0], "── next: re-shape anagram fodder filed as a charade: 2 puzzles, 3 clues", "next: gives the totals")
# A field whose own list is "none" (its file rows are stale allowances or held rows nothing runs) is not
# announced as its file's count: the pool is what the burn queued (12-10: "wordplay.anaApart: 23 puzzles").
log = B.Log()
log.backlog = {"wordplay.anagramCharade": {"azed-1759": 2, "azed-2689": 1}}
log.feed(WIDTH, T)
got = []
for i, line in enumerate(["wordplay.anagramCharade backlog: none", "--- pool of 15: 0 in flight (0 running), 5 queued ---"]):
    got += log.feed(line, T + 10 + i)
check(bare(got)[0], "── next: 5 queued, none of it re-shape anagram fodder filed as a charade", "next: an empty list is not announced as the field's work")
log.touched = lambda subject, pid: ["14A"]
check(bare(log.feed("committed Backfill wordplay.anagramCharade for azed-2689", T + 30)),
      ["✓ Azed 2689 re-shaped anagram fodder filed as a charade in 1 clue (14A)"], "a commit names the rule, count and clues")
log.touched = lambda subject, pid: ["1A", "3D"]
check(bare(log.feed("committed Backfill wordplay.anagramCharade for azed-1759", T + 31)),
      ["✓ Azed 1759 re-shaped anagram fodder filed as a charade in 2 clues (1A, 3D)"], "several clues")
log.touched = lambda subject, pid: []
check(bare(log.feed("committed Annotate azed-2689", T + 31.5)), ["✓ Azed 2689 kept its hints"],
      "a run whose commit changed no hint does not claim to have written them")
check(bare(log.feed("committed Backfill wordplay.anagramCharade for azed-2689", T + 32)),
      ["· Azed 2689 nothing to change (1 clue) [re-shape anagram fodder filed as a charade]"], "a run that changed nothing is quiet")
# A run that changed no hint still commits its queue rows ("committed Annotate <id>"): its one line is "nothing to change".
log.touched = lambda subject, pid: []
_done = len(log.done)
check(bare(log.feed("Annotate azed-2690 produced no change", T + 33)), ["· Azed 2690 nothing to change [annotate]"], "a no-change run")
check(log.feed("committed Annotate azed-2690", T + 34), [], "... whose rows are committed says nothing more")
check((len(log.done), log.fail_count["azed-2690"]), (_done, 1), "... and is one run that changed nothing, counted once")
log.touched = lambda subject, pid: ["1A"]
check(bare(log.feed("committed Annotate azed-2690", T + 35)), ["✓ Azed 2690 wrote 1 hint (1A)"], "a later commit that writes one says so")
import subprocess
import tempfile
with tempfile.TemporaryDirectory() as _repo:
    def _git(*a):
        subprocess.run(["git", "-C", _repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    def _put(name, text):
        path = pathlib.Path(_repo, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        _git("add", "-A")
    _git("init", "-q")
    _put("puzzles/times/1930/times-14.json", '{"entries": [{"number": 1, "direction": "across"}]}')
    _git("commit", "-qm", "File times-14")
    _put("tools/data/shape_reannotate/times-14.json", "[]")
    _git("commit", "-qm", "Annotate times-14")
    real = B.Log()
    real.repo = _repo
    check(real.touched("Annotate times-14", "times-14"), [], "a commit of queue rows alone changed no clue, its shard named like the puzzle")
    _put("puzzles/times/1930/times-14.json", '{"entries": [{"number": 1, "direction": "across", "annotation": {}}]}')
    _git("commit", "-qm", "Annotate times-14")
    check(real.touched("Annotate times-14", "times-14"), ["1A"], "a commit of the puzzle's file names its clue")
    check(real.touched("Annotate times-15", "times-15"), None, "a puzzle no commit could hold is unknown")
    # The next run changes nothing: its rows ride in a batch that does not name it (worker_commit_batch).
    _put("tools/data/shape_reannotate/times-14.json", "[1]")
    _git("commit", "-qm", "Annotate: queue rows of 2 puzzles, no puzzle file changed")
    check(real.touched("Annotate times-15", "times-15"), [], "a batch of queue rows alone changed no clue")
    real.feed("Annotate times-14 produced no change", T)
    check(real.feed("committed Annotate times-14", T + 1), [], "... and an older commit that names the puzzle is not this run's")
    _put("puzzles/times/1930/times-16.json", '{"entries": []}')
    _git("commit", "-qm", "Annotate 3 puzzles", "-m", "times-16 times-17 times-18")
    check(real.touched("Annotate times-15", "times-15"), [], "nor did a batch whose body names the others")
check(bare(run(["  [azed-2422] skipped: already fully hinted and nothing is due on it"])),
      ["· Azed 2422 nothing to change (already hinted)"], "a skipped puzzle is quiet")
log2 = B.Log()
check(bare(log2.feed("committed Backfill some.unknownKey for azed-5", T)), ["✓ Azed 5 backfilled some.unknownKey"],
      "a field with no phrase shows its key")

log = B.Log()
got = []
for i in range(15):
    got += log.feed(f"  [azed-{1000 + i}] started", T + 5 * i)
got += log.feed("sync: tree at x", T + 200)
check(bare(got), ["▶ started 15: Azed 1000, Azed 1001, Azed 1002, … (+12)"], "a pool fill is one line")
log = B.Log()
log.feed("  [azed-1] started", T)
check(log.feed("sync: tree at x", T + 200), [], "one or two starts are not a fill")

log = B.Log()
got = []
for line in ["=== pre-reset backfill re-execed onto 35ec545 2026-11-03 10:00 ===", WIDTH,
             "--- pool of 15: 3 in flight (3 running), 40 queued ---", "adopted 3 runs in flight: 1 2 3"]:
    got += log.feed(line, T)
check(bare(got), ["── restarted on 35ec545, 3 runs carried on",
                  "── 40 ready to do · 98% of the week's quota used, resets in 19h"],
      "a restart says so and restates the status at once")

log = B.Log()
log.feed(WIDTH, T)
check(bare(log.feed("sync: tree at x", T + 301)), ["── 98% of the week's quota used, resets in 19h"],
      "the status is written every five minutes")

check(bare(run(["ERROR: boom", "ERROR: boom"])), ["⚠️ ERROR: boom"], "a problem is said once inside the repeat window")

# alert.sh wakes the room itself, so its printed line is shown here and wakes nobody a second time.
log = B.Log()
sent = []
log.notify = sent.append
check(bare(log.feed("ALERT: could not push x", T)), ["⚠️ could not push x"], "an alert's line is shown")
check(sent, [], "and wakes nobody: alert.sh did")
log.feed("the alert could not be sent: wake.sh failed", T + 1)
check(len(sent), 1, "one that could not be sent wakes")

# Waste: a run that changed nothing is a quiet line, and an hour of them is one warning and one wake.
log = B.Log()
sent = []
log.notify = sent.append
got = log.feed("Annotate azed-9 produced no change", T)
check(bare(got), ["· Azed 9 nothing to change [annotate]"], "no-change run, quiet line")
lines = []
for i in range(30):
    lines += log.feed(f"Annotate x-{i} produced no change", T + 10 + i)
for i in range(10):
    lines += log.feed(f"committed Annotate y-{i}", T + 50 + i)
warns = [x for x in lines if "⚠️" in x]
check(len(warns) >= 1 and "wasted runs" in warns[0], True, "an hour of no-change runs warns")
check(len(sent), 1, "the warning wakes the room once")
check(sent[0].startswith("Burn: wasted runs") and sent[0].count("\n") == 3, True, "the wake carries the line and three lines of evidence")
more = log.feed("ERROR: boom", T + 100) + log.feed("ERROR: other", T + 101)
check(len(sent), 2, "a different kind of warning wakes once")
log.feed("ERROR: third thing", T + 102)
check(len(sent), 2, "a second ERROR inside the hour is counted, not sent")
for pid in ("p-1", "p-1"):
    rep = log.feed(f"Annotate {pid} produced no change", T + 200)
check([x for x in rep if "twice" in x][:1] != [], True, "the same puzzle twice is a warning line")
check(len(sent), 2, "a repeat puzzle alone does not wake")
ordinary = B.Log()
ordinary.notify = sent.append
ordinary.feed(WIDTH, T)
ordinary.feed("committed Annotate z-1", T + 1)
check(len(sent), 2, "a status or a commit never wakes")

# A gate that parks puzzles before a session (clue_answer_fit, 12-03: 1,267 parked unseen): one wake per
# failure class, another only for a burst of one.
parker = B.Log()
sent_p = []
parker.notify = sent_p.append
why = "its clues belong to times-9's answers, not its own: 8 of 30 clues show times-9's answers' letters, 0 of 30 show its own; refetch it"
first = parker.feed(f"  [times-10] not annotating: {why}", T)
check([x for x in bare(first) if x.startswith("✗")], [f"✗ Times 10 not annotating: {B.clip(why.replace('times-9', 'Times 9'))} — skipped until the puzzle changes"],
      "a parked puzzle is a log line with its reason")
check(len(sent_p), 1, "the first puzzle of a failure class wakes the room")
check("failed_inputs.py triage annotate" in sent_p[0] and "times-10" in sent_p[0], True, "the wake names the puzzle and where to list every class")
for i in range(11, 11 + B.PARKED_BURST - 2):
    parker.feed(f"  [times-{i}] not annotating: " + why.replace("times-9", f"times-{i}").replace("8 of 30", "5 of 28"), T + i)
check(len(sent_p), 1, "more puzzles of the same class do not wake again")
parker.feed(f"  [times-99] not annotating: {why}", T + 99)
check(len(sent_p), 2, "a burst of one class wakes once more")
parker.feed(f"  [times-100] not annotating: {why}", T + 100)
check(len(sent_p), 2, "and only once per six hours")
parker.feed("  [azed-1] not annotating: its clue list cannot fit the grid: 40 clues for 30 entries", T + 101)
check(len(sent_p), 3, "a different class wakes at once")

# A known hold (quick_set_held, grid_halfturn) is a log line: it neither counts toward the burst nor leads the alarm.
import quick_set_held, grid_halfturn
held_log = B.Log()
sent_h = []
held_log.notify = sent_h.append
for i in range(B.PARKED_BURST + 2):
    out_h = held_log.feed(f"  [timesquick-{i}] not annotating: {quick_set_held.HELD}", T + i)
held_log.feed("  [cyclops-5] not annotating: " + grid_halfturn.HELD.format(n=2, x=3, y=4), T + 50)
check(len(sent_h), 0, "a known hold never wakes, however many")
check([x for x in bare(out_h) if x.startswith("✗")], [f"✗ Times Quick 21 not annotating: {B.clip(quick_set_held.HELD)} — skipped until the puzzle changes"],
      "a hold is still a log line")
withdrew = "the run withdrew its own work: it ran annotate_check.py --withdraw: held printed answer {} is wrong"
for i, a in enumerate(["ABC", "XYZ"]):
    held_log.feed(f"  [times-{200 + i}] not annotating: " + withdrew.format(a), T + 60 + i)
check(len(sent_h), 2, "real withdrawals still wake after holds (two classes: the answer's letters split them)")

# The run's own withdrawals wake at most once an hour; each wake lists every one since the last, and one that
# arrives in the quiet hour goes out with the next wake, or on the first log line after the hour is up.
wd = B.Log()
sent_w = []
wd.notify = sent_w.append
check(B.card_progress(["committed Annotate ftcryptic-8696\n",
                       "--- pool of 4: 3 in flight (2 running), 7481 queued, next independent-1 telegraph-2 ftcryptic-3 ---\n"]),
      {"done": 1, "total": 7485, "note": "Writing hints for Independent, Telegraph and FT"}, "card progress")
# planning at the start: a note and no bar; then the pool and its runs; each ending moves done once
PLAN = ["un-annotated backlog, newest first: (14:10, planning; progress lines follow)\n",
        "  5940 puzzles lack answers and wait for their solution (cold solves are held), left out\n"]
check(B.card_progress(PLAN), {"note": "Choosing the next puzzles"}, "card: planning has a note and no 0/0 bar")
POOL = ["width 4 (cap: memory 4) · 0 in flight · 55 committed last hour\n",
        "--- pool of 4: 0 in flight (0 running), 3 queued, next independent-1 independent-2 ftcryptic-3 ---\n",
        "  [independent-1] started\n", "  [independent-2] started\n", "  [ftcryptic-3] started\n"]
check(B.card_progress(PLAN + POOL),
      {"done": 0, "total": 3, "note": "Writing hints for Independent and FT · 55 puzzles an hour"}, "card: the pool, what it writes and its pace")
check(B.card_progress(PLAN + POOL + ["Annotate independent-1 produced no change\n"]), {"done": 1, "total": 3,
      "note": "Writing hints for Independent and FT · 55 puzzles an hour"}, "card: a no-change run ends a puzzle")
check(B.card_progress(PLAN + POOL + ["committed Annotate independent-1\n", "committed Annotate independent-1\n",
                                     "  [independent-2] the run withdrew its own work, nothing of it kept — x\n"])["done"],
      2, "card: a puzzle counts once however many lines end it")
check(B.card_progress(PLAN + POOL + ["committed Annotate independent-1\n", "committed Annotate independent-2\n",
                                     "committed Backfill x for 4 puzzles\n"])["done"], 6,
      "card: a bag's commit counts its puzzles")
check(B.card_progress(PLAN + POOL + ["committed Annotate independent-1\n", "committed Annotate independent-2\n",
                                     "committed Annotate ftcryptic-3\n", "--- pool of 4: 0 in flight (0 running), 0 queued ---\n"]),
      {"done": 3, "total": 3, "note": "Nothing ready; 5,940 puzzles left are waiting for solutions or scan re-reads"},
      "card: an empty queue says what is left waiting")
check(B.card_progress(["--- pool of 4: 0 in flight (0 running), 0 queued ---\n"]), {"note": "Nothing ready to do"}, "card: empty, no waiting figures")
check(B.card_progress(POOL + ["--- paused: weekly 100% used; waiting ---\n"])["note"], "paused: weekly 100% used", "card: a pause is the note")
# the status line: what finished, what is ready, what waits, the week; zeros left out
st = B.Log()
for line in [PLAN[1], "  505 unhinted puzzles wait on their solution reread (860 listed in all), left out until it lands",
             "width 16 (cap: memory 16, cpu —, load —, quota pace rush, reset plan rushing; 7 of 30 manual resets left) · weekly 75% now, 116.8h to its reset",
             "--- pool of 16: 0 in flight (0 running), 25 queued, next a-1 ---"]:
    st.feed(line, T)
st.done.extend([T] * 55)
st.events.extend([(T, "nc", "annotate")] * 3)
check(bare(st.status(T + 1, force=True)),
      ["── 55 puzzles finished in the last hour · 3 tried without success · 25 ready to do · 6445 more wait for their solutions"
       " · 75% of the week's quota used"], "the status line says only what matters, in words")
check(st.width_lines[-1].split(" ", 1)[1].startswith("── 16 at once (memory"), True,
      "the old one-line form, width and limit, goes to the sidecar")
check(B.named("independent-1337 and ftcryptic-7805 and zzz-9"), "Independent 1337 and FT 7805 and zzz-9", "ids read as paper names")


def wdr(pid, t, why="1-down has no clean parse"):
    return wd.feed(f"  [{pid}] the run withdrew its own work, kept for the next run — {why}", T + t)
wdr("sundaytimes-3479", 0, "held printed answer ABC is wrong")
check(len(sent_w), 1, "a lone withdrawal still wakes")
for i in range(1, 4):
    wdr(f"times-{i}", 600 * i, f"held printed answer Q{i} is wrong")
check(len(sent_w), 1, "withdrawals inside the quiet hour do not wake")
wdr("times-4", 3700, "held printed answer Z is wrong")
check(len(sent_w), 2, "the next withdrawal after the hour wakes")
check(all(f"times-{i}: held printed answer" in sent_w[-1] for i in (1, 2, 3, 4)) and "4 puzzles withdrew" in sent_w[-1]
      and "sundaytimes-3479" not in sent_w[-1], True, "the wake lists every withdrawal since the last, id and the start of its reason")
wdr("times-5", 3800)
wd.feed("committed Annotate y-1", T + 3800 + 100)
check(len(sent_w), 2, "one in the next quiet hour waits")
wd.feed("committed Annotate y-2", T + 3700 + 3601)
check(len(sent_w), 3, "and is woken once the hour is up, on any log line, with no further withdrawal")
check("times-5: 1-down has no clean parse" in sent_w[-1], True, "listed in that wake")
wd.feed("committed Annotate y-3", T + 3700 + 3700)
check(len(sent_w), 3, "nothing pending, nothing sent")

# A reload starts the filter afresh: a class the ledger already holds is not told again.
reloaded = B.Log()
sent_r = []
reloaded.notify = sent_r.append
reloaded.on_record = lambda cls, pid: True
reloaded.feed(f"  [times-101] not annotating: {why}", T)
check(len(sent_r), 0, "a class the ledger already holds does not wake after a reload")

# A clues-only puzzle parked by worker_implausible ("not solving") is the guard working: logged, never a wake.
guard = B.Log()
sent_g = []
guard.notify = sent_g.append
junk = "clue 8 of down holds a clue number and text: an OCR misread, the solve would be refused"
out_g = guard.feed(f"  [book-40001] not solving: {junk}", T)
check([x for x in bare(out_g) if x.startswith("✗")], [f"✗ Book 40001 not solving: {B.clip(junk)} — skipped until the puzzle changes"],
      "a solve-guard park is still a log line with its reason")
guard.feed("  [book-40002] not solving: no grid can hold this clue list: its across lengths are not symmetric", T + 1)
check(len(sent_g), 0, "a solve-guard park never wakes the room")
guard.feed(f"  [times-10] not annotating: {why}", T + 2)
check(len(sent_g), 1, "an annotate park still wakes")

# Cost per clue doubled: needs the ledger's own tokens per clue to double, held 30 minutes; the shared meter alone never warns.
def cost_log(meter, ledger_recent_tok):
    lg = B.Log()
    for i in range(5):  # trail: 500 clues at 10k tokens each
        lg.cost_hist.append((T - 5000 - i * 600, 1_000_000, 100))
    for i in range(3):  # recent: 300 clues
        lg.cost_hist.append((T - 1000 - i * 100, ledger_recent_tok * 100, 100))
    for p, c, k, t in meter:
        lg.meters.append((t, p, c, k))
    return lg
def cost_warns(lg):
    out = []
    for dt in (0, 600, 1900, 2000):
        out += [x for x in lg.checks(T + dt) if "cost per clue" in x]
    return out
# Meter rows of 4-9 points over ~1000 clues against a flat ledger: noise, no warning.
quiet = [(4, 2, 200, T - 6000), (4, 2, 200, T - 5000), (9, 3, 250, T - 900), (9, 3, 250, T - 800)] + [(9, 3, 250, T - 700)]
check(cost_warns(cost_log(quiet, 10_000)), [], "a few meter points over 1000 clues on a flat ledger never warn")
# Even a meter that more than doubles with a flat ledger (other rooms' usage) does not warn.
loud = [(10, 5, 100, T - 5000 - i * 600) for i in range(5)] + [(25, 5, 100, T - 1000 - i * 100) for i in range(3)]
check(cost_warns(cost_log(loud, 10_000)), [], "a doubled meter with a flat ledger does not warn")
got = cost_warns(cost_log(loud, 25_000))
check(len(got) == 1 and "cost per clue doubled" in got[0], True, "a doubled ledger rate held 30 minutes warns")
check([x for x in cost_log(loud, 25_000).checks(T) if "cost per clue" in x], [], "and not at the first instant")

# Tokens per clue: one run per puzzle at 17k tokens a clue is an alarm; the sidecar's status line shows the rate.
log = B.Log()
sent = []
log.notify = sent.append
log.tokens_of = lambda pid: 45_000
log.feed(WIDTH, T)
lines = []
for i in range(6):
    lines += log.feed(f"committed Backfill wordplay.anaStandIn for azed-{100 + i}", T + 10 + i)
check(any("tokens per clue: re-shape anagram stand-ins ran at 45k tokens per clue" in x for x in lines), True,
      "45k tokens a clue warns, naming the rule")
check(len(sent), 1, "and wakes the room once")
log.feed("sync: tree at x", T + 400)
check(any("45k tok/clue" in x for x in log.width_lines), True, "the sidecar status line carries tokens per clue")
log = B.Log()
log.tokens_of = lambda pid: 12_000
lines = []
for i in range(8):
    lines += log.feed(f"committed Backfill wordplay.anaStandIn for azed-{100 + i}", T + i)
check([x for x in lines if "tokens per clue" in x], [], "12k tokens a clue (a bag) is fine")

# The cloud lane's line (tools/cloud_lane.sh) is said in the sidecar beside the width, and not in the log itself.
log = B.Log()
log.feed(WIDTH, T)
check(log.feed("--- cloud: 1 of 2 batches out, 40 puzzles there, 12 back/h, 9 landed/h ---", T + 1), [], "the cloud line is not a log line")
log.feed("sync: tree at x", T + 400)
check(any("cloud 1 of 2 batches out" in x and "9 landed/h" in x for x in log.width_lines), True,
      "the sidecar status line carries the cloud's runs and landings")

# A blog re-check, kept-only or changed, counts its tokens too: the sidecar's status line shows tok/clue during it.
log = B.Log()
log.tokens_of = lambda pid: 8_000
log.feed(WIDTH, T)
for i in range(3):
    log.feed(f"Re-check against its blog: quiptic-{200 + i} kept ours on 2 clues", T + 10 + i)
    log.feed(f"committed Re-check against its blog: quiptic-{200 + i}", T + 10 + i)
log.feed("sync: tree at x", T + 400)
check(any("4k tok/clue" in x for x in log.width_lines), True,
      "blog re-checks (6 clues, 24k tokens) show tok/clue on the sidecar status line")

# The starved alarm: live runs averaging under half of a planned width of 4+ for 30 minutes, work queued.
def pools(width, flights, queued=20, step=300):
    log = B.Log()
    log.feed(WIDTH, T)
    got = []
    for i, n in enumerate(flights):
        got += log.feed(f"--- pool of {width}: {n} in flight ({n} running), {queued} queued ---", T + 1 + i * step)
        got += log.feed("sync: tree at x", T + 2 + i * step)
    return [x for x in got if "starved" in x]
check(len(pools(14, [6] * 8)), 1, "7 of 14 runs for 35 minutes with work queued is starved")
check(pools(14, [6] * 5), [], "less than 30 minutes of pool lines is not yet starved")
check(pools(14, [6, 7, 6, 14, 13, 14, 13, 14]), [], "a pool that refills (mean over half) is not starved")
check(pools(14, [2] * 8, queued=0), [], "nothing queued: nothing to launch")
check(pools(3, [0] * 8), [], "a planned width under 4 is not watched")
# While the cloud takes work home starts only its own: idle with none is by design, an idle cloud is not.
def shared(own, out, there, flights=0, n=8, queued=900):
    log = B.Log()
    log.feed(WIDTH, T)
    got = []
    for i in range(n):
        at = T + 1 + i * 300
        got += log.feed(f"--- cloud: {out} of 6 batches out, {there} puzzles there, 9 back/h ---", at)
        got += log.feed(f"--- pool of 14: {flights} in flight (0 running), {queued} queued ({own} for home), next a-1 ---", at + 1)
        got += log.feed("sync: tree at x", at + 2)
    return [x for x in got if "starved" in x or "in flight against" in x], " ".join(log.width_lines)
check(shared(0, 6, 90)[0], [], "home idle with nothing of its own while the cloud works is no fault")
check("900 queued (0 for home)" in shared(0, 6, 90)[1], True, "the width log says home's share")
check(["the cloud ran 0.0 of 36.0" in x for x in shared(0, 0, 0)[0]], [True], "both idle with work queued is one")
check(len([x for x in shared(50, 6, 90)[0] if "starved: live runs" in x]), 1, "so is home idle with its own work queued")
check(shared(50, 6, 90, flights=14)[0], [], "both at work is none")
# Puzzles the lane's own code is still to make ready can start on neither side: no slot is empty for want of them, but
# it is said when none of them gets done (12-29: "2 runs in flight against a width of 4, with 99 queued").
def preparing(counts, own=0):
    log = B.Log()
    log.feed(WIDTH, T)
    got = []
    for i, n in enumerate(counts):
        got += log.feed(f"--- pool of 14: 0 in flight (0 running), {own + n} queued ({own} for home, {n} being prepared), next a-1 ---",
                        T + 1 + i * 300)
    return [x for x in got if "starved" in x or "in flight against" in x or "wait to be prepared" in x]
check(preparing([99] * 5), [], "home is not short of runs for puzzles that cannot start")
check(preparing(range(99, 79, -1)), [], "nor is it said while they are being done")
check(["99 queued puzzles wait to be prepared" in x for x in preparing([99] * 9)], [True], "none done in half an hour is said, once")
check(any("in flight against a width of 14, with 30 queued" in x for x in preparing(range(99, 90, -1), own=30)), True,
      "home short of runs with its own work queued is said as before")
# A queue that has nearly run out cannot fill the width: 2 puzzles waiting do not want 36 cloud runs.
check(shared(0, 2, 12, queued=2)[0], [], "a cloud with 12 runs going and 2 puzzles waiting is not starved")
check(len(shared(0, 2, 12, queued=40)[0]), 1, "with 40 waiting it is")
check(pools(14, [4] * 8, queued=2), [], "nor is home with 4 runs going and 2 puzzles waiting")

# A hold the planner chose (the overnight cap, on pace) starts nothing at home or in the cloud: an idle pool is meant.
OVERNIGHT = ("--- paused: holding back so the other rooms alone can't use up the weekly quota before the owner wakes "
             "(Sun 08:00 ABT); looks again every 5 min ---")
ON_PACE = "--- paused: on pace: the weekly quota is on track without more runs; looks again every 5 min ---"
AT_14 = "--- pool of 14: {n} in flight ({n} running), 18 queued (12 for home), next a-1 ---"
AT_0 = "--- pool of 0: {n} in flight ({n} running), 18 queued (12 for home), next a-1 ---"
NO_CLOUD = "--- cloud: 0 of 7 batches out, 0 puzzles there, 0 back/h ---"
def alarms(log, start, minutes, *first, pool=None):
    """The starved and short warnings: `first` fed at minute `start`, then the idle cloud every 5 minutes to
    minute `start + minutes`, each time followed by the pool line `pool`."""
    got = []
    for line in first:
        got += log.feed(line, T + 60 * start)
    for at in range(start, start + minutes + 1, 5):
        got += log.feed(NO_CLOUD, T + 60 * at + 1)
        got += log.feed(pool or "sync: tree at x", T + 60 * at + 2)
    return [x for x in got if "starved:" in x or "in flight against" in x]
def busy(flights=14, minutes=20):
    """A burn `minutes` into a width of 14 with the cloud idle and 6 puzzles waiting for it."""
    log = B.Log()
    log.feed(WIDTH, T)
    for at in range(0, minutes + 1, 5):
        log.feed(NO_CLOUD, T + 60 * at + 1)
        log.feed(AT_14.format(n=flights), T + 60 * at + 2)
    return log
for name, nap in (("overnight", OVERNIGHT), ("on pace", ON_PACE)):
    check(alarms(busy(), 25, 45, AT_0.format(n=0), nap), [], f"{name} hold: an idle cloud is no alarm")
QUOTA_0 = "width 0 (cap: memory 4, cpu 3, load 3, quota pace 0, overnight 0) · weekly 80% now, 20h to its reset"
check(alarms(busy(), 25, 45, QUOTA_0, AT_0.format(n=3)), [], "a hold with runs still in flight, no nap line yet")
check(alarms(busy(flights=3, minutes=10), 11, 25, QUOTA_0), [], "nor is the pool short between the hold's width and pool lines")
# This machine's own width 0 leaves the cloud lane going: an idle cloud with puzzles waiting is still a fault.
MEMORY_0 = "width 0 (cap: memory 0, cpu 3, load 3, quota pace 9) · weekly 80% now, 20h to its reset"
CLOSED = "--- paused: outside this machine's hours, hand requests aside; the cloud lane goes on ---"
held = alarms(busy(), 25, 30, AT_0.format(n=0), OVERNIGHT)
for name, lines in (("memory", (MEMORY_0,)), ("closed hours", (MEMORY_0, CLOSED))):
    got = alarms(busy(), 25, 30, *lines, AT_0.format(n=0))
    check((held, ["the cloud ran 0.0 of 6.0" in x for x in got]), ([], [True]),
          f"width 0 for {name}, unlike a hold: the idle cloud alarms")
def lifted(minutes):
    """40 minutes of overnight hold, then `minutes` at a width of 14 with nothing going anywhere."""
    log = busy()
    during = alarms(log, 25, 40, AT_0.format(n=0), OVERNIGHT)
    after = alarms(log, 70, minutes, "width 14 (cap: memory 14, quota pace 20)", AT_14.format(n=0),
                   pool=AT_14.format(n=0))
    return [x for x in during if "starved:" in x], len([x for x in after if "starved:" in x])
check(lifted(25), ([], 0), "a hold is quiet, and under 30 minutes after it is not yet starved")
check(lifted(35), ([], 1), "a hold is quiet, and 30 minutes idle after it is starved")
# Behind pace: with the queue the cloud's it is the batches that are judged, whatever holds this machine's own width.
def paced(out, want, need=1396, own=0, queued=1747, back=20, most=False, minutes=20):
    log = B.Log()
    got = []
    width = f"width 3 (cap: memory 11, cpu 5, load 3, pressure 3, quota pace {need}) · weekly 29% now, 11.0h to its reset"
    cap = ", the most the setting allows" if most else ""
    for at in range(0, minutes + 1, 5):
        t = T + 60 * at
        got += log.feed(f"--- cloud: {out} of {want} batches out, 452 puzzles there, {back} back/h{cap} ---", t)
        got += log.feed(f"--- pool of 3: 2 in flight (1 running), {queued} queued ({own} for home), next a-1 ---", t + 1)
        got += log.feed(width, t + 2)
    return [x for x in got if "behind pace" in x], log
got = paced(12, 28)[0]
check(["in the cloud: 12 of 28 batches out" in x and "pressure" not in x for x in got], [True],
      "too few batches out is said of the cloud")
check(paced(12, 28, minutes=10)[0], [], "not before it has lasted")
check(paced(22, 28)[0], [], "batches that come and go are no alarm")
check(paced(12, 28, need=60)[0], [], "nor fewer than wanted while those out keep the pace")
check(["the most the setting allows" in x for x in paced(28, 28, most=True)[0]], [True],
      "the cap on batches holding the pace is said")
got, log = paced(28, 28, most=True, back=684)
check(got, [], "too little queued to last the week is no alarm")
check("runs out before" in " ".join(log.status(T + 1500, force=True)), True, "it is in the status line")
check(["3 at once" in x and "limit: pressure" in x for x in paced(14, 14, own=86)[0]], [True],
      "home's own queue held back still alarms")

# The planner's own reasons: the chosen ones are holds, the machine's are not.
import prereset_plan
from _planner import WHY_CASES
check([prereset_plan.held_by_plan(why) for _, why in WHY_CASES if why],
      [True, False, False, False, True], "which of the planner's reasons for width 0 are holds")

sys.exit(1 if fails else 0)
