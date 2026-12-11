#!/usr/bin/env python3
# Does the burn's human log say, line by line, what each puzzle did and how wide it runs?
#
#     python3 tests/test_burn_log.py
#
# Raw burn lines in, human lines out (tools/burn_log.py); noise out.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import burn_log as B

fails = 0
def check(got, want, what):
    global fails
    ok = got == want
    print(f"  {'ok' if ok else 'FAIL'}: {what}" + ("" if ok else f"\n    got {got!r}, wanted {want!r}"))
    fails += not ok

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
check(bare(run([WIDTH])), ["── 15 at once (memory) · 0 done/h · 0 no-change/h · weekly 98% used"],
      "a width line becomes a status line naming the cap that binds")
check(bare(run(["width 22 (cap: memory 22, cpu —, load —, quota pace 22) · weekly 50% now, 80.0h to its reset"])),
      ["── 22 at once (memory) · 0 done/h · 0 no-change/h · weekly 50% used"],
      "a tie between caps names the first in order")
check(bare(run(["width 0 (cap: memory 0, cpu —, load —, quota pace 0) · weekly 100% now, 3.0h to its reset"])),
      ["── paused: weekly 100% used, resets in 3h"], "width 0 with the week spent is a pause")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, pressure 1, quota pace 5) · weekly 50% now, 80.0h to its reset; "
                 "pressure some avg10 34.00 avg60 20.00, full avg10 15.00 avg60 12.00, swap cycled 0.10 MB/min, held to 1; was 3"])),
      ["── 1 at once (held by pressure: PSI some avg10 34.00, full avg60 12.00, swap cycled 0.10 MB/min, held to 1) · "
       "0 done/h · 0 no-change/h · weekly 50% used"], "a pressure hold names its PSI")
PWIDTH = "width 1 (cap: memory 9, cpu —, load —, pressure 1, quota pace 5) · weekly 50% now, 80.0h to its reset; 1 in flight"
PWHY = "  why: x · pressure some avg10 5.86 avg60 3.20, full avg10 2.10 avg60 1.40, swap cycled 29.37 MB/min, held to 1; was 1"
check(bare(run([PWIDTH, PWHY, PWHY])),
      ["── 1 at once (held by pressure) · 0 done/h · 0 no-change/h · weekly 50% used",
       "── 1 at once (held by pressure: PSI some avg10 5.86, full avg60 1.40, swap cycled 29.37 MB/min, held to 1) · "
       "0 done/h · 0 no-change/h · weekly 50% used"],
      "a why line after the width line restates the pressure status once, with its PSI")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, quota pace 1) · weekly 50% now, 80.0h to its reset, "
                 "overnight cap 1 to his wake Mon 07:00 Pacific; was 3"])),
      ["── 1 at once (held by overnight cap 1) · 0 done/h · 0 no-change/h · weekly 50% used"],
      "an overnight cap is named")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, overnight 1, quota pace rush, reset plan rushing) · "
                 "1 in flight · 0 committed last hour"])),
      ["── 1 at once (held by overnight cap 1) · 0 done/h · 0 no-change/h · rushing"],
      "a rush held to the overnight cap names it from the caps, with no why line yet")
check(bare(run(["width 1 (cap: memory 9, cpu —, load —, pace unknown 1, quota pace —) · 1 in flight · 0 committed last hour"])),
      ["── 1 at once (pace unknown: the last width held) · 0 done/h · 0 no-change/h"],
      "a width held for want of a pace (meter unread, no rate yet) is named, not left bare")
check(bare(run(["width 1 (cap: memory 1, cpu —, load —, pace unknown 1, quota pace —) · 1 in flight"])),
      ["── 1 at once (memory) · 0 done/h · 0 no-change/h"],
      "a machine cap at the same width is named before the unknown pace")
check(bare(run(["width 0 (cap: memory 9, cpu —, load —, quota pace 0) · weekly 50% now, 80.0h to its reset, "
                 "overnight cap 0 to his wake Mon 07:00 Pacific; was 1"])),
      ["── waiting: nothing may start right now · held by overnight cap 0 · weekly 50% used"],
      "a waiting line names its limit")
check(len(run([WIDTH, WIDTH])), 1,"the same width twice says nothing new")
RUSH = ("width 15 (cap: memory 15, cpu —, load —, quota pace rush) · weekly 6% now, 140.0h to its reset; "
        "bridge 2.1 pts/h; cores unread; memory 6.2 GB available less 4 GB kept free, 250 MB a run, "
        "swap 4.0/4.0 GB used; was 13")
check(bare(run([RUSH])), [("── 15 at once (memory: 6.2 GB free, 4 GB kept back, swap full · rushing) · 0 done/h · "
                           "0 no-change/h · weekly 6% used")],
      "a memory limit says what memory holds, and a rush is said, not shown as a pace that ties memory")
check(bare(run(["  why: weekly 10% now; memory 6.9 GB available less 4 GB kept free, 250 MB a run, swap 3.3/4.0 GB used; was 12",
                 "width 11 (cap: memory 11, cpu —, load —, quota pace rush) · 0 in flight · 0 committed last hour"])),
      ["── 11 at once (memory: 6.9 GB free, 4 GB kept back · rushing) · 0 done/h · 0 no-change/h"],
      "the burn's width line takes the memory numbers from the why: line before it")
check(B.limit_note("usage pace", False, "memory 9.0 GB available less 4 GB kept free"), None,
      "only a memory limit carries the memory numbers")

check(bare(run(["committed Annotate azed-2702"])), ["✓ azed-2702 wrote hints"], "annotate commit")
check(bare(run(["reapply_annotation: puzzles/independent/1995/independent-2682.json: 12-across: annotation dropped, "
                "origin's clue words or answer differ (session AFRICANDER, origin AFRIKANDER)"])),
      ["✂ independent-2682 12-across hint dropped on replay (session AFRICANDER, origin AFRIKANDER), left blank for the next run"],
      "a hint dropped on replay is said with both answers")
check(bare(run(["committed Backfill wordplay.anaLoneEdge for azed-2581"])),
      ["✓ azed-2581 re-shaped anagram of a lone edge letter"], "backfill commit")
check(bare(run(["  [azed-2581] bag of 4 puzzles, 6 clues: wordplay.anaLoneEdge — with: a-1 b-2 c-3 "])),
      ["▶ bag of 4 puzzles, 6 clues: re-shape anagram of a lone edge letter"], "a backfill bag names its rule in plain words")
check(bare(run(["  [azed-2581] bag of 9 puzzles, 31 clues: annotate — with: a-1"])),
      ["▶ bag of 9 puzzles, 31 clues: write the missing hints"], "an annotate bag")
check(bare(run(["  [azed-2581] bag of 3 puzzles: wordplay.anaLoneEdge — with: a-1 b-2"])),
      ["▶ bag of 3 puzzles: re-shape anagram of a lone edge letter"], "a resumed bag, its clue count not known")
check(bare(run(["committed Re-check against its blog: times-25738"])),
      ["✓ times-25738 re-checked against its blog"], "blog re-check commit")
check(bare(run(["  [everyman-3470] the run withdrew its own work, so nothing it wrote ships — 1-down MUNTJAC has no clean parse"])),
      ["✗ everyman-3470 gave up: 1-down MUNTJAC has no clean parse — skipped until the puzzle changes",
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
                  "── 15 at once (memory) · 0 done/h · 0 no-change/h · 290 queued · weekly 98% used"],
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
      ["✓ azed-2689 re-shaped anagram fodder filed as a charade in 1 clue (14A)"], "a commit names the rule, count and clues")
log.touched = lambda subject, pid: ["1A", "3D"]
check(bare(log.feed("committed Backfill wordplay.anagramCharade for azed-1759", T + 31)),
      ["✓ azed-1759 re-shaped anagram fodder filed as a charade in 2 clues (1A, 3D)"], "several clues")
log.touched = lambda subject, pid: []
check(bare(log.feed("committed Backfill wordplay.anagramCharade for azed-2689", T + 32)),
      ["· azed-2689 nothing to change (1 clue) [re-shape anagram fodder filed as a charade]"], "a run that changed nothing is quiet")
check(bare(run(["  [azed-2422] skipped: already fully hinted and nothing is due on it"])),
      ["· azed-2422 nothing to change (already hinted)"], "a skipped puzzle is quiet")
log2 = B.Log()
check(bare(log2.feed("committed Backfill some.unknownKey for azed-5", T)), ["✓ azed-5 backfilled some.unknownKey"],
      "a field with no phrase shows its key")

log = B.Log()
got = []
for i in range(15):
    got += log.feed(f"  [azed-{1000 + i}] started", T + 5 * i)
got += log.feed("sync: tree at x", T + 200)
check(bare(got), ["▶ started 15: azed-1000, azed-1001, azed-1002, … (+12)"], "a pool fill is one line")
log = B.Log()
log.feed("  [azed-1] started", T)
check(log.feed("sync: tree at x", T + 200), [], "one or two starts are not a fill")

log = B.Log()
got = []
for line in ["=== pre-reset backfill re-execed onto 35ec545 2026-11-03 10:00 ===", WIDTH,
             "--- pool of 15: 3 in flight (3 running), 40 queued ---", "adopted 3 runs in flight: 1 2 3"]:
    got += log.feed(line, T)
check(bare(got), ["── restarted on 35ec545, 3 runs carried on",
                  "── 15 at once (memory) · 0 done/h · 0 no-change/h · 40 queued · weekly 98% used"],
      "a restart says so and restates the status at once")

log = B.Log()
log.feed(WIDTH, T)
check(bare(log.feed("sync: tree at x", T + 301)), ["── 15 at once (memory) · 0 done/h · 0 no-change/h · weekly 98% used"],
      "the status is written every five minutes")

check(bare(run(["ERROR: boom", "ERROR: boom"])), ["⚠️ ERROR: boom"], "a problem is said once inside the repeat window")

# Waste: a run that changed nothing is a quiet line, and an hour of them is one warning and one wake.
log = B.Log()
sent = []
log.notify = sent.append
got = log.feed("Annotate azed-9 produced no change", T)
check(bare(got), ["· azed-9 nothing to change [annotate]"], "no-change run, quiet line")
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
check([x for x in bare(first) if x.startswith("✗")], [f"✗ times-10 not annotating: {B.clip(why)} — skipped until the puzzle changes"],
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
check([x for x in bare(out_h) if x.startswith("✗")], [f"✗ timesquick-21 not annotating: {B.clip(quick_set_held.HELD)} — skipped until the puzzle changes"],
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
                       "--- pool of 4: 3 in flight (2 running), 7481 queued, next a b ---\n"]),
      {"done": 1, "total": 7485, "note": "2 at once"}, "card progress")


def wdr(pid, t, why="1-down has no clean parse"):
    return wd.feed(f"  [{pid}] the run withdrew its own work, so nothing it wrote ships — {why}", T + t)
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
check([x for x in bare(out_g) if x.startswith("✗")], [f"✗ book-40001 not solving: {B.clip(junk)} — skipped until the puzzle changes"],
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

# Tokens per clue: one run per puzzle at 17k tokens a clue is an alarm; the status line shows the rate.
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
check(any("45k tok/clue" in x for x in log.feed("sync: tree at x", T + 400)), True, "the status line carries tokens per clue")
log = B.Log()
log.tokens_of = lambda pid: 12_000
lines = []
for i in range(8):
    lines += log.feed(f"committed Backfill wordplay.anaStandIn for azed-{100 + i}", T + i)
check([x for x in lines if "tokens per clue" in x], [], "12k tokens a clue (a bag) is fine")

# A blog re-check, kept-only or changed, counts its tokens too: the status line shows tok/clue during it.
log = B.Log()
log.tokens_of = lambda pid: 8_000
log.feed(WIDTH, T)
for i in range(3):
    log.feed(f"Re-check against its blog: quiptic-{200 + i} kept ours on 2 clues", T + 10 + i)
    log.feed(f"committed Re-check against its blog: quiptic-{200 + i}", T + 10 + i)
check(any("4k tok/clue" in x for x in log.feed("sync: tree at x", T + 400)), True,
      "blog re-checks (6 clues, 24k tokens) show tok/clue on the status line")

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

sys.exit(1 if fails else 0)
