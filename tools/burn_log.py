#!/usr/bin/env python3
"""The burn's human log: .prereset.log, written from the burn's full output.

    tools/prereset_backfill.sh | python3 tools/burn_log.py .prereset.log

The burn prints everything it does to .prereset.debug.log (loss checks, push
batching, syncs, ledger, backlog lists, pool checkpoints, planner inputs). This
filter reads that same stream and writes only what Paul reads, one line each,
every line starting with the Alberta time (HH:MM):

    09:41 ✓ azed-2702 wrote hints
    09:42 ✗ everyman-3470 not filed: 1-down MUNTJAC has no clean parse — its work is kept and the next run starts from it, once the puzzle or our check changes
    09:45 ── 93 puzzles finished in the last hour · 25 ready to do · 98% of the week's quota used
    09:50 ⚠️ push failed: ...

A puzzle line is written when the puzzle ends, in plain words and with the paper's name
("Azed 2702", "Independent 1337"); a status line when the width or its limit changes (and
every few minutes otherwise): what was finished, what is ready, what waits for a solution, how much of
the week is used, and a slowdown or pause with its reason. Zero figures are left out. The width and
its limit stay in .prereset.debug.log; tools/burn_review.py reads them from the sidecar
<log>.width, which gets the old one-line form of every status line. A ⚠️ line is for a real problem.
Anything else is not here.

    --progress RUN_LOG   the job card's {"done", "total", "note"} (card_progress): puzzles finished so
                         far this run (each ending counted once), and what the burn is doing
"""
import collections
import contextlib
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
from zoneinfo import ZoneInfo

import transcripts
import wake_room
from ocr_log import PAPER_NAMES

ABT = ZoneInfo("America/Edmonton")
HEARTBEAT_S = 5 * 60       # the status line is written at least this often
IDLE_AFTER_S = 5 * 60      # nothing queued this long before the log says "idle"
FILL_WINDOW_S = 120        # starts this close together are one pool fill
DONE_KINDS = re.compile(r"^(Annotate|Backfill|Re-check)\b")
BAG_COUNT = re.compile(r"\b(\d+) puzzles\b")
PUZZLE = r"([a-z][a-z0-9]*-\d+)"


def puzzles_in(subject):
    """How many puzzles one burn commit finished: a bag's commit names its count
    ("Re-check against its blog: 12 puzzles", "Backfill x for 16 puzzles"), any other is one."""
    if not DONE_KINDS.match(subject):
        return 0
    m = BAG_COUNT.search(subject)
    return int(m.group(1)) if m else 1
# Which cap is named when several tie. "overnight" and "pace unknown" are burn_pace.named_caps's:
# the overnight cap is why the pace equals it, and with no pace the width is the last one held.
# "disk floor" is the planner's word for no room on the disk: a 0 of its own, whatever the others allow;
# "home hours" its word for the hours in which nothing starts here (tools/footprint.py), another such 0.
CAP_ORDER = ("disk floor", "home hours", "pressure", "load", "cpu", "memory", "ceiling", "overnight", "pace unknown", "quota pace")
PROBLEM = re.compile(
    r"^ERROR|Traceback \(most recent|could not push|push (failed|refused)|push_puzzle_commit.*(failed|rejected|conflict)"
    r"|lost track of its runs|cannot authenticate|^ALERT: |^the alert could not be sent|CI (is )?red|\bKilled\b|timed out|terminated by signal")
WASTE_SHARE = 0.15         # ⚠️ when more than this share of the last hour's finished puzzles changed nothing
WASTE_MIN = 20             # ... out of at least this many
SHORT_S = 15 * 60          # far fewer runs than the width, or behind pace, this long is a problem
STARVED_S = 30 * 60        # live runs averaging under STARVED_SHARE of a planned width of STARVED_MIN or more ...
STARVED_SHARE = 0.5        # ... over this long, with work queued the whole time: the launch loop is the bottleneck
STARVED_MIN = 4            # (the same share of the cloud's runs, for the puzzles that wait for the cloud)
BATCHES_SHARE = 0.75       # batches out under this share of those wanted are too few (they come and go all the time)
#: The pool's line. "(N for home)" is there while the rest of the queue waits for the cloud (tools/cloud_lane.sh
#: cloud_share): home is idle by design when it has none of its own. Those "being prepared" can start on neither side
#: until the lane's own code is done with them (cloud_ready).
POOL_LINE = re.compile(r"^--- pool of (\d+): (\d+) in flight \(\d+ running\), (\d+) queued(?: \((\d+) for home(?:, (\d+) being prepared)?\))?(?:, next (.*?))? ---$")
#: The burn's line for a nap at width 0, with the planner's reason (burn_pace.why_width).
NAP_LINE = re.compile(r"^--- paused: (.+); looks again every \d+ min ---$")
CLOUD_OUT = re.compile(r"^(\d+) of (\d+) batches out, (\d+) puzzles there")   # cloud_burn.status()
# ⚠️ above this many tokens per clue written in the last hour. Weighted (TokenIndex: cache reads at 0.1,
# so a bag's turns show): a finished 30-clue blog bag measured ~12k a clue, 18k when it hit its turn cap
# (11-03, 53 bags; 3-4k before cache reads were counted); a session per puzzle is several times that.
TOKENS_PER_CLUE_MAX = 30_000
TOKENS_MIN_CLUES = 5
COST_HOLD_S = 30 * 60      # the cost alert must hold this long: the shared meter is noisy
COST_FACTOR = 2.0          # ⚠️ when meter points per clue written pass this x the trailing average
WAKE_EVERY_S = 3600        # one wake per kind of warning per hour; the rest are counted
PARKED_BURST = 20          # puzzles of one failure class parked in an hour: a burst, woken again (once per 6 hours)
# What a park was refused before: "solving" is only puzzle_worker.sh worker_implausible (a clues-only
# puzzle's cold solve, refused by clues_only.not_solvable_why before any run). The guard working, and
# the scan room's repair list reads the same check, so it is a log line and a failed_inputs row, no wake.
LOG_ONLY_PARKS = ("solving",)
PARKED = re.compile(r"^  \[" + PUZZLE + r"\] not (annotating|solving): (.*)$")
WAKE_ROOM = os.environ.get("BURN_WAKE_ROOM", "cryptic-crosswords")
#: What puzzle_worker.sh worker_kept_words says became of a refused run's work.
KEPT_WORDS = r"(kept for the next run|nothing of it kept)"
GAVE_UP = re.compile(r"^  \[" + PUZZLE + r"\] (.*(?:solve rejected|rejected|(?<!rather than )discard|held|gave up|cannot be|could not be).*)$")
KINDS = (  # commit-message prefix -> what was done
    (re.compile(r"^Annotate\b"), "wrote hints"),
    (re.compile(r"^Re-check against its blog"), "re-checked against its blog"),
    (re.compile(r"^Backfill (\S+)"), lambda m: f"backfilled {m.group(1)}"),
)


#: backlog field -> (what the run does, what it did): the plain words for tools/annotation_backlog.json's keys.
PHRASES = {
    "wordplay.anagramCharade": ("re-shape anagram fodder filed as a charade", "re-shaped anagram fodder filed as a charade"),
    "wordplay.anaStandIn": ("re-shape anagram stand-ins", "re-shaped anagram stand-ins"),
    "wordplay.anaSelectEdge": ("re-shape anagram edge-letter picks", "re-shaped anagram edge-letter picks"),
    "wordplay.anaDoubleInd": ("re-shape anagrams with two indicators", "re-shaped anagrams with two indicators"),
    "wordplay.anaIsMove": ("re-shape anagrams that are a letter move", "re-shaped anagrams that are a letter move"),
    "wordplay.anaLoneEdge": ("re-shape anagram of a lone edge letter", "re-shaped anagram of a lone edge letter"),
    "wordplay.anaLiteralEdge": ("re-shape anagram holding a clue word at its edge", "re-shaped anagram holding a clue word at its edge"),
    "wordplay.delWide": ("re-shape deletion listing several pieces", "re-shaped deletion listing several pieces"),
    "wordplay.delStraddle": ("re-shape deletion across two pieces", "re-shaped deletion across two pieces"),
    "wordplay.delWrapsCharade": ("re-shape deletion wrapping a charade", "re-shaped deletion wrapping a charade"),
    "wordplay.charadeInCharade": ("flatten a charade inside a charade", "flattened a charade inside a charade"),
    "blocks.note": ("add block notes", "added block notes"),
    "explanation.surface": ("add surface reading", "added surface reading"),
    "explanation.definitionFit": ("add definition-fit notes", "added definition-fit notes"),
    "indicators.note": ("add indicator notes", "added indicator notes"),
    "features": ("add clue features", "added clue features"),
    "messages": ("add hidden-letter messages", "added hidden-letter messages"),
}


def cloud_burn_width():
    """The runs a cloud batch has at once."""
    import cloud_burn
    return cloud_burn.RUN_WIDTH


def phrase(field):
    """(base, past) for a backlog field; the key itself when it has no phrase."""
    return PHRASES.get(field) or (field, f"backfilled {field}")


MEM_DETAIL = re.compile(r"memory ([\d.]+) GB available(?: less ([\d.]+) GB kept free)?"
                        r"(?:, \d+ MB a run)?(?:, swap ([\d.]+)/([\d.]+) GB used)?")


PRESSURE_DETAIL = re.compile(r"pressure some avg10 ([\d.]+) avg60 [\d.]+, full avg10 [\d.]+ avg60 ([\d.]+), "
                             r"swap cycled ([\d.]+) MB/min(?:, held to (\d+))?")
NIGHT_DETAIL = re.compile(r"overnight cap (\d+)")


def limit_note(limit, rush, rest, width=None):
    """The limit as the status line shows it. Memory comes with what it is made of
    (Paul 11-03: "it says memory is the limiter but memory looks fine": 6 GB available,
    of which the planner keeps 4 GB free, with swap full); a rush, where the planner asks
    for as many runs as memory holds, says so instead of passing for a usage pace."""
    if limit == "pressure":
        p = PRESSURE_DETAIL.search(rest or "")
        return (f"held by pressure: PSI some avg10 {p.group(1)}, full avg60 {p.group(2)}, swap cycled {p.group(3)} MB/min"
                + (f", held to {p.group(4)}" if p.group(4) else "")) if p else "held by pressure"
    if limit == "overnight":
        return f"held by overnight cap {width}" if width is not None else "held by overnight cap"
    if limit == "disk floor":
        return "the disk is under its free-space floor"
    if limit == "home hours":
        return "outside this machine's hours"
    if limit == "ceiling":
        return "held by this machine's small-footprint ceiling"
    if limit == "pace unknown":
        return "pace unknown: the last width held"
    n = NIGHT_DETAIL.search(rest or "")  # a log from before the width line named the overnight cap
    if limit in (None, "usage pace") and n and width is not None and int(n.group(1)) == width:
        return f"held by overnight cap {n.group(1)}"
    if limit != "memory":
        return None
    m = MEM_DETAIL.search(rest)
    note = "memory"
    if m:
        note += f": {m.group(1)} GB free" + (f", {m.group(2)} GB kept back" if m.group(2) else "")
        if m.group(3) and float(m.group(4)) > 0 and float(m.group(3)) >= 0.9 * float(m.group(4)):
            note += ", swap full"
    return note + (" · rushing" if rush else "") if (m or rush) else None


NAMED_ID = re.compile(r"\b(" + "|".join(sorted(PAPER_NAMES, key=len, reverse=True)) + r")-(\d+)\b")
NAMED_MARKS = ("✓", "✗", "·", "✂", "▶")


def paper(series):
    """The paper's name for a series id ("ftcryptic" -> "FT"); the id itself for one with no name."""
    return PAPER_NAMES.get(series, series)


def named(text):
    """Puzzle ids in plain words: "independent-1337" -> "Independent 1337"."""
    return NAMED_ID.sub(lambda m: f"{paper(m.group(1))} {m.group(2)}", text)


def papers_phrase(series):
    """Paper names, commonest first, as a list in words: "Independent, FT and Telegraph"."""
    names = [paper(name) for name, _ in collections.Counter(series).most_common()]
    if len(names) > 3:
        names = names[:3] + [f"{len(names) - 3} more"]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def clip(text, n=150):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def stamp(now):
    return datetime.datetime.fromtimestamp(now, ABT).strftime("%H:%M")


class Log:
    """Raw burn lines in, human lines out (returned, so a test can read them)."""

    def __init__(self, repo=None):
        self.repo = repo          # the burn's worktree: its commits are the done count
        self.done_cache = (0.0, 0)
        self.queued = None
        self.wait_solution = {}   # planner line -> puzzles it says wait for their solution (a cold solve, a reread)
        self.width_lines = []     # the old one-line status lines, for the sidecar (tools/burn_review.py)
        self.nothing_since = None
        self.next_work = None     # (name, ids) of the backlog line last seen
        self.fill = []            # ids started in the pool fill being gathered
        self.fill_at = 0.0
        self.restart = None
        self.pool_raw = self.width_raw = None
        self.backlog = None       # field -> {puzzle: clues}, read when a backlog starts
        self.backlog_file = None  # ((inode, size, mtime), parsed) of the backlog file last read
        self.snap = {}            # field -> its counts when its backlog started
        self.width = None
        self.cloud = (0.0, "")    # when the cloud lane last spoke (tools/cloud_lane.sh), and what, for the sidecar
        self.limit = None
        self.why_said = ""        # the last "  why:" line, for the pressure and overnight notes
        self.width_rest, self.width_rush = "", False   # the latest width line's tail and rush flag
        self.limit_note = None    # the limit as shown: memory with its numbers, a rush said
        self.reset_plan = None    # the planner's rush decision: "pacing to ... reset, 0 of 15 manual resets left"
        self.mem_said = ""        # the last "  why:" line: the burn prints the width's inputs there
        self.week = None          # (percent used, hours to reset)
        self.done = collections.deque()  # times of the last hour's finished puzzles
        self.said_status = (None, None)
        self.said_text = " " * 6
        self.status_at = 0.0
        self.outcomes_since = 0
        self.idle = False
        self.problems = {}        # text -> when last said
        self.events = collections.deque()    # (time, "ok"|"nc", rule) of finished puzzles
        self.nc_lines = collections.deque(maxlen=3)   # the last no-change lines: evidence
        self.kept = {}   # puzzle -> clues a blog re-check kept ours on, until its commit line
        self.unchanged = set()   # puzzles whose run "produced no change", until a commit line of theirs
        self.fail_count = collections.Counter()       # puzzle -> failures and no-changes
        self.waste_tier = 0
        self.waste_said = 0.0
        self.repeats = []         # puzzles past their second failure since the last repeat line
        self.repeat_said = -WAKE_EVERY_S
        self.warned = set()       # one-shot warnings already said
        self.active = {}          # warning kind -> text while it holds
        self.since = {}           # warning kind -> when its condition began
        self.raw = collections.deque(maxlen=3)        # the last raw lines: evidence
        self.pool = None          # (width, in flight, queued for home, queued for the cloud) of the latest pool line
        self.unready = None       # (how many of the queue are being prepared, since when that has not fallen)
        self.share = None         # how many of the queue are home's, while the rest waits for the cloud
        self.cloud_hist = collections.deque()  # (time, runs going, runs wanted) in the cloud, of the last STARVED_S
        self.batches = None       # (time, out, wanted, wanted is the most allowed, puzzles back an hour) of the cloud
        self.pool_steady = False  # the latest pool line came at the same width as the one before
        self.held = False         # the planner holds the burn at 0, the cloud lane too: an idle pool is meant
        self.pool_hist = collections.deque()   # (time, *pool) of the pool lines of the last STARVED_S
        self.stopping = False     # the burn said it is stopping (deadline, pause): an empty pool is meant
        self.need = None          # runs the week needs, from the latest width line
        self.meters = collections.deque(maxlen=400)   # (time, points spent, commits since the last, clues since the last)
        self.commits_since_meter = 0
        self.clues_since_meter = 0
        self.last_meter = collections.deque(maxlen=3)
        self.wakes = []           # (time, kind, text) sent
        self.wake_at = {}         # kind -> last wake time
        self.wake_more = collections.Counter()
        self.parked = {}          # failure class -> times its puzzles were parked, last hour
        self.wd_pending = []      # (puzzle, start of its reason) of withdrawals not yet in a wake
        self.wd_woke = -1e18      # when the last withdrawal wake went out
        self.parked_woke = {}     # failure class -> when a burst of it last woke the room
        self.notify = None        # callable(text) that files a wake
        self.on_record = None     # callable(failure class, puzzle) -> the ledger holds another puzzle of the class
        self.tokens_of = None     # callable(puzzle) -> tokens its backfill session spent
        self.cost_hist = collections.deque()   # (time, tokens, clues) of the last 6 hours: the trailing baseline for the cost alert
        self.costs = collections.deque()   # (time, tokens, clues, rule, puzzle) of the last hour's backfills

    def out(self, now, mark, text):
        return f"{stamp(now)} {mark} {named(text) if mark in NAMED_MARKS else text}"

    def load_backlog(self):
        """tools/annotation_backlog.json of the burn's worktree: field -> {puzzle: clues}."""
        if self.backlog is not None:
            return self.backlog
        try:
            path = os.path.join(self.repo, "tools", "annotation_backlog.json")
            st = os.stat(path)
            key = (st.st_ino, st.st_size, st.st_mtime_ns)
            # Re-parsed only when the file changed: it is big, and a backlog line comes every few minutes.
            if self.backlog_file is not None and self.backlog_file[0] == key:
                return self.backlog_file[1]
            with open(path) as f:
                data = json.load(f)
            parsed = {k: v for k, v in data.items() if isinstance(v, dict)}
            self.backlog_file = (key, parsed)
            return parsed
        except (OSError, ValueError, TypeError):
            return {}

    def touched(self, subject, pid):
        """The clue labels (14A, 3D) the commit with this subject changed in puzzle pid, [] when it left
        the puzzle's file alone; None when the history cannot say.

        A puzzle whose file is as it was is in no commit by name (puzzle_worker.worker_commit_batch): its rows ride in
        "<what>: queue rows of N puzzles, no puzzle file changed", or in "<what> N puzzles" whose body names the others."""
        if not self.repo:
            return None
        import annotation  # here, not at the top: most log lines never need it
        try:
            git = ["git", "-C", self.repo]
            log = subprocess.run(git + ["log", "-n", "40", "--format=%H%x1f%s%x1f%b%x1e"], capture_output=True, text=True,
                                 timeout=20, check=True).stdout.split("\x1e")
            rows = [r.strip("\n").split("\x1f") for r in log if r.strip()]
            unnamed = False     # a batch of this kind that does not name the puzzle was met
            # A bag's puzzles ride in one commit, "<what> N puzzles" with the ids in its body.
            lead = subject.rsplit(" ", 1)[0] + " "
            batches = (lead.rstrip() + ": queue rows of ", lead)
            sha = None
            for r in (r for r in rows if len(r) > 2):       # newest first
                if r[1] == subject or (r[1].startswith(lead) and r[1].endswith(" puzzles") and pid in r[2].split()):
                    sha = r[0]
                    break
                if r[1].startswith(batches) and re.search(r" \d+ puzzles\b", r[1]):
                    unnamed = True
                    if pid in self.unchanged:
                        return []   # its run changed nothing, so an older commit that names it is another run's
            if sha is None:
                return [] if unnamed else None
            names = subprocess.run(git + ["diff-tree", "--no-commit-id", "--name-only", "-r", sha],
                                   capture_output=True, text=True, timeout=20, check=True).stdout.split()
            # The puzzle's own file: a shard of the redo list can bear a puzzle's name (tools/data/.../times-14.json).
            path = next((n for n in names if n.startswith(("puzzles/", "clues_only/")) and n.endswith(f"/{pid}.json")), None)
            if path is None:
                return []   # a commit of its queue rows alone

            def entries(rev):
                raw = subprocess.run(git + ["show", f"{rev}:{path}"], capture_output=True, text=True,
                                     timeout=30, check=True).stdout
                puzzle = json.loads(raw)
                annotation.drop_retired_flags(puzzle)  # landing drops them from every clue: not a hint written
                return {(e["number"], e["direction"]): e for e in puzzle["entries"]}
            before, after = entries(sha + "^"), entries(sha)
            keys = sorted(k for k in after if after[k] != before.get(k))
            return [f"{n}{d[:1].upper()}" for n, d in keys]
        except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError):
            return None

    def finished(self, now, ok, pid=None, rule=None, nochange=False, clues=None):
        """Record a puzzle's end; returns ⚠️ lines when it is a puzzle's second failure."""
        self.outcomes_since += 1
        if ok and not nochange:
            self.done.append(now)
            self.commits_since_meter += 1
            self.clues_since_meter += clues or 1  # per clue: a 1-hint mend and a 29-hint puzzle are not one unit
            self.events.append((now, "ok", rule))
        if nochange:
            self.events.append((now, "nc", rule))
        if pid and (nochange or not ok):
            self.fail_count[pid] += 1
            if self.fail_count[pid] == 2 and pid not in self.warned:
                self.warned.add(pid)
                # The first is said at once; the rest of the hour's are one summary line (checks).
                if now - self.repeat_said >= WAKE_EVERY_S:
                    self.repeat_said = now
                    return self.warn(now, f"repeat:{pid}", f"{pid} failed or changed nothing twice",
                                     list(self.nc_lines)[-2:] + [f"rule: {rule or 'annotate'}"], wake=False)
                self.repeats.append(pid)
        return []

    def window(self, now):
        """(no-change count, finished count by commits, top rule and its count) over the last hour."""
        while self.events and self.events[0][0] < now - 3600:
            self.events.popleft()
        nc = collections.Counter(r for _, k, r in self.events if k == "nc")
        total_nc = sum(nc.values())
        top = nc.most_common(1)[0] if nc else (None, 0)
        return total_nc, self.last_hour(now), top

    def tokens_window(self, now):
        """(tokens per clue written in the last hour, clues, the costliest rule and its rate, evidence)."""
        while self.costs and self.costs[0][0] < now - 3600:
            self.costs.popleft()
        clues = sum(c for _, _, c, _, _ in self.costs)
        if clues < TOKENS_MIN_CLUES:
            return None
        by_rule = collections.defaultdict(lambda: [0, 0])
        for _, tok, c, rule, _ in self.costs:
            by_rule[rule][0] += tok
            by_rule[rule][1] += c
        rule, (tok, c) = max(by_rule.items(), key=lambda kv: kv[1][0])
        evidence = [f"{pid}: {tok // 1000}k tokens for {plural(c, 'clue')}" for _, tok, c, _, pid in list(self.costs)[-3:]]
        return sum(t for _, t, _, _, _ in self.costs) / clues, clues, (rule, tok / c), evidence

    def cost(self, now, pid, rule, clues, counted=True):
        """The session's tokens for puzzle pid, against the clues it wrote or checked, into the hour's
        tokens-per-clue window (a backfill, or a blog re-check solo or bagged)."""
        tok = self.tokens_of(pid) if (self.tokens_of and counted) else None
        if tok:
            self.costs.append((now, tok, clues or 1, rule, pid))
            self.cost_hist.append((now, tok, clues or 1))

    def warn(self, now, kind, text, evidence, wake=True, wake_kind=None, keep=3):
        """A ⚠️ line, plus a wake (at most one per kind of warning per hour) with its evidence."""
        line = self.out(now, "⚠️", text)
        key = wake_kind or kind.split(":")[0]
        if not wake:
            return [line]
        if now - self.wake_at.get(key, -WAKE_EVERY_S) >= WAKE_EVERY_S:
            more = self.wake_more.pop(key, 0)
            body = "Burn: " + text + (f" ({more} more warnings of this kind in the last hour)" if more else "")
            body += "".join("\n  " + clip(e, 200) for e in list(evidence)[-keep:])
            self.wake_at[key] = now
            self.wakes.append((now, key, body))
            if self.notify:
                self.notify(body)
        else:
            self.wake_more[key] += 1
        return [line]

    def flush_withdrawals(self, now):
        """The wake for withdrawals the room has not been told of: at most one an hour, listing every one
        since the last wake (id and the start of its reason). One that arrives in the quiet hour waits here
        and goes out with the next wake: on the next withdrawal or, with none, on the next log line of any
        kind once the hour is up (feed calls this; burn_log has no timer of its own)."""
        if not self.wd_pending or now - self.wd_woke < WAKE_EVERY_S:
            return []
        pending, self.wd_pending, self.wd_woke = self.wd_pending, [], now
        self.wake_at.pop("withdrawal", None)
        lead = (f"{pending[0][0]} withdrew its own work; triage it with" if len(pending) == 1
                else f"{len(pending)} puzzles withdrew their own work since the last wake; triage them with")
        return self.warn(now, "withdrawal", f"{lead} `failed_inputs.py triage annotate`",
                         [f"{i}: {r}" for i, r in pending], keep=len(pending))

    def park(self, now, pid, what, reason):
        """A gate refused a puzzle before a session and recorded it in the failed-inputs ledger
        (12-03: 1,267 puzzles sat there unseen since 11-24, because only withdrawals woke the
        room). The first puzzle of a failure class wakes the room once, naming the class (the
        ledger remembers it: each reload starts this filter afresh, see on_record); after
        that a burst of PARKED_BURST in an hour wakes it again, at most once per 6 hours, and
        the rest are log lines. `failed_inputs.py triage annotate` lists every class."""
        try:
            import failed_inputs
            cls = failed_inputs.reason_class(reason)
        except Exception:
            cls = re.sub(r"\d+", "N", reason)[:90]
        if what in LOG_ONLY_PARKS or held_on_purpose(reason):
            return [self.out(now, "✗", f"{pid} not {what}: {clip(reason)} — skipped until the puzzle changes")]
        first = cls not in self.parked and not (self.on_record and self.on_record(cls, pid))
        self.parked.setdefault(cls, collections.deque())
        times = self.parked[cls]
        times.append(now)
        while times and now - times[0] > 3600:
            times.popleft()
        out = [self.out(now, "✗", f"{pid} not {what}: {clip(reason)} — skipped until the puzzle changes")]
        burst = len(times) >= PARKED_BURST and now - self.parked_woke.get(cls, -1e18) >= 6 * 3600
        if first or burst:
            if burst:
                self.parked_woke[cls] = now
            lead = (f"{pid} was parked, not {what}" if first else f"{len(times)} puzzles parked in the last hour")
            out += self.warn(now, "parked", f"{lead}: {clip(reason, 160)}; every class: `failed_inputs.py triage annotate`",
                             [f"{pid}: {reason[:200]}"], wake_kind=("parked-burst:" if burst else "parked:") + cls)
        return out

    def condition(self, now, kind, bad, text, evidence, clear_text, held_for=0):
        """Warn once when `bad` has held for held_for seconds, and say once when it clears."""
        if bad:
            self.since.setdefault(kind, now)
            if kind not in self.active and now - self.since[kind] >= held_for:
                self.active[kind] = text
                return self.warn(now, kind, text, evidence)
            return []
        self.since.pop(kind, None)
        if kind in self.active:
            del self.active[kind]
            return [self.out(now, "──", f"cleared: {clear_text}")]
        return []

    def hold(self, on):
        """A planner's hold begins or ends. Time on the other side of it is no evidence of starving, so the
        samples go: after a hold the STARVED_S starts again."""
        if on != self.held:
            self.held = on
            self.pool_hist.clear()
            self.cloud_hist.clear()
            self.unready = None

    def checks(self, now):
        """The warnings that hold over time: wasted runs, too few runs, behind pace, cost."""
        out = []
        if self.repeats and now - self.repeat_said >= WAKE_EVERY_S:
            ids, self.repeats, self.repeat_said = self.repeats, [], now
            # A storm of repeats is the waste warning's own evidence: it shares its hourly wake.
            out += self.warn(now, "repeat:more", f"{plural(len(ids), 'more puzzle')} failed or changed nothing twice in the last hour",
                             [", ".join(ids[:12])], wake=len(ids) >= 10, wake_kind="waste")
        nc, done, (top, top_n) = self.window(now)
        total = nc + done
        share = nc / total if total else 0.0
        rule = phrase(top)[0] if top and top != "annotate" else top
        tier = 0 if total < WASTE_MIN or share <= WASTE_SHARE else 1 + (share > 2 * WASTE_SHARE) + (share > 3 * WASTE_SHARE)
        if tier > self.waste_tier >= 1 and now - self.waste_said >= 600:  # worse than when it was said: the new number
            self.waste_said = now
            out += self.warn(now, "waste", f"wasted runs worse: {nc} of {total} puzzles ({share:.0%}) in the last hour changed "
                             f"nothing, most from {rule} ({top_n})", self.nc_lines)
        self.waste_tier = max(self.waste_tier, tier) if tier else 0
        out += self.condition(
            now, "waste", total >= WASTE_MIN and share > WASTE_SHARE,
            f"wasted runs: {nc} of {total} puzzles ({share:.0%}) in the last hour changed nothing, most from {rule} ({top_n})",
            self.nc_lines, f"wasted runs down to {share:.0%}")
        if self.pool:
            w, n, q, _ = self.pool
            out += self.condition(
                now, "short", w > 0 and n < 0.75 * w and q > 0 and not self.stopping and not self.held and self.pool_steady,
                f"only {n} runs in flight against a width of {w}, with {q} queued", [self.pool_raw] if self.pool_raw else [],
                f"{n} of {w} runs in flight", SHORT_S)
        out += self.condition(now, "starved", *self.starved(now))
        n, since = self.unready or (0, now)
        out += self.condition(
            now, "unready", now - since >= STARVED_S and not self.stopping and not self.held,
            f"{n} queued puzzles wait to be prepared and none has been for {STARVED_S // 60} min (cloud_lane.sh cloud_ready)",
            [self.pool_raw] if self.pool_raw else [], "queued puzzles are being prepared again")
        out += self.condition(now, "pace", *self.behind(now), "back on pace", SHORT_S)
        tw = self.tokens_window(now)
        out += self.condition(
            now, "tokens", bool(tw and tw[0] > TOKENS_PER_CLUE_MAX),
            (f"tokens per clue: {phrase(tw[2][0])[0]} ran at {tw[2][1] / 1000:.0f}k tokens per clue written over the last hour "
             f"({plural(tw[1], 'clue')} in all, {tw[0] / 1000:.0f}k overall; one run per puzzle; a bag is about 12k)")
            if tw else "", tw[3] if tw else [], "tokens per clue back under 30k")
        # Per clue written, not per puzzle: the queue moves between one-hint mends and whole
        # puzzles of ~29 hints, and a per-puzzle rate called that mix change a cost spike.
        recent = [(p, c, k) for t, p, c, k in self.meters if t > now - 3600]
        trail = [(p, c, k) for t, p, c, k in self.meters if now - 6 * 3600 < t <= now - 3600]
        pr, cr, kr = (sum(x[i] for x in recent) for i in range(3))
        pt, ct, kt = (sum(x[i] for x in trail) for i in range(3))
        # A window of meter rows that wrote no clues has no rate: it never alarms, and the
        # message (built whether or not it alarms) must not divide by it either.
        rate_r, rate_t = (pr / kr if kr else 0.0), (pt / kt if kt else 0.0)
        # The meter is shared with other rooms, so it alone cannot say this burn got costlier: the
        # ledger's own tokens per clue must also have more than doubled (last hour vs 1h-6h before).
        while self.cost_hist and self.cost_hist[0][0] < now - 6 * 3600:
            self.cost_hist.popleft()
        lr = [(tok, c) for t, tok, c in self.cost_hist if t > now - 3600]
        lt = [(tok, c) for t, tok, c in self.cost_hist if t <= now - 3600]
        lkr, lkt = sum(c for _, c in lr), sum(c for _, c in lt)
        ledger_up = bool(lkr >= 20 and lkt >= 40
                         and sum(t for t, _ in lr) / lkr > COST_FACTOR * sum(t for t, _ in lt) / lkt)
        costly = bool(cr >= 5 and ct >= 20 and pt >= 40 and pr >= 20 and kr and kt
                      and rate_r > COST_FACTOR * rate_t and ledger_up)
        out += self.condition(
            now, "cost", costly,
            f"cost per clue doubled: {pr} meter points for {kr} clues ({cr} puzzles) committed in the last hour, "
            f"against {rate_t * 1000:.1f} points per 1000 clues before",
            self.last_meter, "cost per clue back to normal", COST_HOLD_S)
        return out

    def lent(self, now):
        """(runs going here, home's puzzles queued, the cloud's, batches out, wanted, at most, back an hour) while the
        cloud takes work and both it and the pool have spoken; None otherwise."""
        if self.share is None or not self.pool or not self.batches or now - self.batches[0] >= SHORT_S:
            return None
        return self.pool[1:] + self.batches[1:]

    def runs_out(self, now):
        """Whether what is queued is done before the week's reset at the rate the cloud brings it back: more runs at
        once would then spend no more of the week."""
        lent = self.lent(now)
        return bool(lent and lent[-1] and self.week and self.queued / lent[-1] < self.week[1])

    def behind(self, now):
        """condition() arguments for the pace alarm: fewer runs than spend the week by its reset. While the cloud takes
        work it is judged by the batches too: too few of those wanted out, or the most that may be out not enough with
        work to last; and by home's width only when home has more of its own queued than it runs at once."""
        ok = (False, "", [])
        if self.width is None or self.need is None or self.stopping or self.held:
            return ok
        short = f"{self.need} needed to spend the week by its reset"
        home = (self.width < self.need and self.limit != "memory",
                f"behind pace: {self.width} at once, {short}" + (f" (limit: {self.limit})" if self.limit else ""),
                [self.width_raw] if self.width_raw else [])
        lent = self.lent(now)
        if not lent:
            return home
        import cloud_burn
        live, own, waiting, out, want, at_most, _ = lent
        if self.need <= live + out * cloud_burn.RUN_WIDTH:
            return ok
        said = [x for x in (f"cloud: {self.cloud[1]}", self.pool_raw) if x]
        if out < BATCHES_SHARE * want and waiting >= (want - out) * cloud_burn.RUN_WIDTH:
            return True, f"behind pace in the cloud: {out} of {want} batches out, with {waiting} puzzles waiting for it", said
        if at_most and self.need > live + want * cloud_burn.RUN_WIDTH and not self.runs_out(now):
            return True, f"behind pace in the cloud: {out} of {want} batches out, the most the setting allows, {short}", said
        return home if own > self.width else ok

    def starved(self, now):
        """condition() arguments for the starved alarm: over the last STARVED_S the pool lines (the first at
        least that old) all held work queued at a width of STARVED_MIN or more, and the mean in-flight runs
        stayed under STARVED_SHARE of the mean width. Unlike "short" this is an average, not the latest line,
        so a pool that refills between launch windows is not woken for. Queued means queued for home: with none
        of its own home is idle by design, and the same is asked of the cloud, for the puzzles that wait for it.
        The width counts only as far as the queue could fill it: runs going plus puzzles waiting. A queue that
        has nearly run out leaves slots empty through no fault. A hold the planner chose (self.held) is none either."""
        if self.held:
            return False, "", [], "the burn is holding back on purpose"

        def over(hist):
            """(the samples, their means) over the last STARVED_S; none when there are too few to say."""
            old = [p for p in hist if p[0] < now - STARVED_S]
            base = old[-1:] + [p for p in hist if p[0] >= now - STARVED_S]
            if self.stopping or not old or len(base) < 3:
                return [], ()
            return base, [sum(col) / len(base) for col in zip(*base)]
        base, mean = over(self.pool_hist)
        cloud, there = over(self.cloud_hist)
        wanted = min(there[2], there[1] + mean[4]) if base and cloud else 0
        if base and cloud and all(p[4] > 0 for p in base) and there[1] < STARVED_SHARE * wanted:
            return (True, f"starved: the cloud ran {there[1]:.1f} of {wanted:.1f} runs wanted over the last {STARVED_S // 60} min, "
                    f"with {self.pool[3]} puzzles waiting for it", [f"cloud: {self.cloud[1]}", self.pool_raw], "")
        if not base or any(p[3] <= 0 for p in base) or min(p[1] for p in base) < STARVED_MIN:
            return False, "", [], "the runs have work again, or none is left for them"
        live = mean[2]
        width = min(mean[1], live + mean[3])
        bad = live < STARVED_SHARE * width
        return (bad, f"starved: live runs averaged {live:.1f} of a planned width of {width:.1f} over the last "
                f"{STARVED_S // 60} min, with work queued (the launch loop is the limit)",
                [self.pool_raw] if self.pool_raw else [], f"live runs back over {STARVED_SHARE:.0%} of the width")

    def last_hour(self, now):
        """Puzzles committed in the last hour, from the burn's own commit history (a restart
        loses nothing); the lines this filter saw are the fallback."""
        while self.done and self.done[0] < now - 3600:
            self.done.popleft()
        if self.repo and now - self.done_cache[0] >= 60:
            try:
                import subprocess
                res = subprocess.run(["git", "-C", self.repo, "log", "--since=1 hour ago", "--format=%s"],
                                     capture_output=True, text=True, timeout=20, check=True)
                self.done_cache = (now, sum(puzzles_in(x) for x in res.stdout.splitlines()))
            except (OSError, ValueError, subprocess.SubprocessError):
                self.done_cache = (now, -1)
        return self.done_cache[1] if self.done_cache[1] >= 0 and self.repo else len(self.done)

    def status(self, now, force=False, quiet_same=False):
        """The full status line, whenever the width or its limit changed, five minutes passed,
        or the caller forces it (after a restart, a "next:" or an "idle:" line). quiet_same: no line
        when it would say what the last one said (the width and limit's numbers are in the sidecar)."""
        if self.width is None or self.restart:  # a restart says its own status first
            return []
        changed = (self.width, self.limit, self.reset_plan) != self.said_status
        if not (changed or force or now - self.status_at >= HEARTBEAT_S):
            return []
        self.said_status, self.status_at = (self.width, self.limit, self.reset_plan), now
        week = f"weekly {self.week[0]:g}% used" if self.week else None
        if self.width == 0:
            if self.week and self.week[0] >= 99:
                return [self.out(now, "──", f"paused: the week's quota is used up, resets in {self.week[1]:.0f}h")]
            return [self.out(now, "──", "waiting: nothing may start right now"
                             + (f" · {self.limit_note or self.limit}" if self.limit_note or self.limit else "")
                             + (f" · {week}" if week else ""))]
        nc, done, _ = self.window(now)
        # The old one-line form, with the width and its limit, goes to the sidecar for tools/burn_review.py.
        share = f" ({nc / (nc + done):.0%})" if nc + done else ""
        shown = self.limit_note or self.limit
        parts = [f"{self.width} at once" + (f" ({shown})" if shown else ""),
                 f"{done} done/h", f"{nc} no-change/h{share}"]
        tw = self.tokens_window(now)
        if tw:
            parts.append(f"{tw[0] / 1000:.0f}k tok/clue")
        if self.queued is not None:
            parts.append(f"{self.queued} queued" + ("" if self.share is None else f" ({self.share} for home)"))
        if week:
            parts.append(week)
        if self.reset_plan:
            parts.append(self.reset_plan)
        if now - self.cloud[0] < SHORT_S:
            parts.append(f"cloud {self.cloud[1]}")
        self.width_lines.append(self.out(now, "──", " · ".join(parts)))
        said = []
        if done:
            said.append(f"{plural(done, 'puzzle')} finished in the last hour")
        if nc:
            said.append(f"{nc} tried without success")
        if self.queued:
            said.append(f"{self.queued} ready to do")
        waiting = sum(self.wait_solution.values())
        if waiting:
            said.append(f"{waiting} more wait for their solutions")
        lent = self.lent(now)
        if lent and self.need and self.need > lent[0] + lent[3] * cloud_burn_width() and self.runs_out(now):
            said.append("the queued work runs out before the week's quota does")
        slow = self.slowdown()
        if slow:
            said.append(slow)
        if self.week:
            said.append(f"{self.week[0]:g}% of the week's quota used"
                        + (f", resets in {self.week[1]:.0f}h" if self.week[0] >= 90 else ""))
        text = self.out(now, "──", " · ".join(said) or "working")
        same, self.said_text = quiet_same and text[6:] == self.said_text[6:], text
        return [] if same else [text]

    def slowdown(self):
        """Why the burn runs fewer puzzles at once than it could, in words; None when it runs flat out
        (a rush at the memory limit, a pace the quota allows)."""
        n = self.width
        if self.limit == "pressure":
            return f"slowed to {n} at a time: the machine is under heavy load"
        if self.limit in ("load", "cpu"):
            return f"slowed to {n} at a time: the machine is busy"
        if self.limit == "overnight" or "overnight" in (self.limit_note or ""):
            return f"{n} at a time overnight"
        if self.limit == "pace unknown":
            return f"{n} at a time: the usage pace is not known yet"
        if n < 8 and self.limit == "memory":
            return f"slowed to {n} at a time: low memory"
        return None

    def nothing(self, now, pid, rule, allowed):
        """A run that changed nothing: a quiet line, and it counts as waste."""
        line = self.out(now, "·", f"{pid} nothing to change" + (f" ({plural(allowed, 'clue')})" if allowed else "")
                        + (f" [{phrase(rule)[0]}]" if rule not in ("annotate", "blog re-check") else f" [{rule}]"))
        self.nc_lines.append(line)
        return [line] + self.finished(now, True, pid, rule, nochange=True)

    def flush_fill(self, now, force=False):
        """One ▶ line for a pool fill (three or more runs started within FILL_WINDOW_S)."""
        if not self.fill or not (force or now - self.fill_at >= FILL_WINDOW_S):
            return []
        ids, self.fill = self.fill, []
        if len(ids) < 3:
            return []
        more = f", … (+{len(ids) - 3})" if len(ids) > 3 else ""
        return [self.out(self.fill_at, "▶", f"started {len(ids)}: {', '.join(ids[:3])}{more}")]

    def feed(self, line, now=None):
        now = time.time() if now is None else now
        line = line.rstrip("\n")
        m = re.match(r"^  \[" + PUZZLE + r"\] started", line)
        if m:
            if not self.fill:
                self.fill_at = now
            self.fill.append(m.group(1))
            return self.flush_fill(now)
        self.raw.append(line)
        # Any line carries the five-minute status: the burn's width and pool lines can be far apart.
        return (self.flush_fill(now) + self.handle(line, now) + self.flush_withdrawals(now) + self.idle_check(now) + self.status(now)
                + self.checks(now))

    def idle_check(self, now):
        """"idle" only once nothing has been queued for IDLE_AFTER_S: the pool also shows an
        empty queue for a moment between two backlogs."""
        if self.nothing_since is None or self.idle or now - self.nothing_since < IDLE_AFTER_S:
            return []
        self.idle = True
        return [self.out(now, "──", "idle: nothing queued")] + self.status(now, force=True)

    def handle(self, line, now):
        m = re.match(r"^(?:weekly window at|  why: weekly) (\d+)(?:% now, ([\d.]+)h to its reset|%, resets in ([\d.]+)h)", line)
        if m and not self.week:   # before the first width line says it
            self.week = (float(m.group(1)), float(m.group(2) or m.group(3)))
        m = re.match(r"^--- cloud: (.+) ---$", line)
        if m:
            self.cloud = (now, m.group(1))
            m = CLOUD_OUT.match(m.group(1))
            if m:
                import cloud_burn
                out, want, there = map(int, m.groups())
                width = cloud_burn.RUN_WIDTH
                self.cloud_hist.append((now, min(there, out * width), want * width))
                back = re.search(r"(\d+) back/h", self.cloud[1])
                self.batches = (now, out, want, cloud_burn.AT_MOST in self.cloud[1], int(back[1]) if back else 0)
                while self.cloud_hist[0][0] < now - STARVED_S - 600:
                    self.cloud_hist.popleft()
            return []
        m = re.match(r"^\s+(\d+) (?:puzzles lack answers and wait for their solution|unhinted puzzles wait on their solution reread)", line)
        if m:  # the planner's two figures of puzzles left out until a solution lands (both lines, each its own key)
            self.wait_solution["cold" if "lack answers" in line else "reread"] = int(m.group(1))
            return []
        if line.startswith("  why: ") and (MEM_DETAIL.search(line) or PRESSURE_DETAIL.search(line)):
            if MEM_DETAIL.search(line):
                self.mem_said = line
            self.why_said = line
            # The planner's why line follows the width line, whose status line was already written
            # without these numbers: restate it once when they change the limit's note.
            if self.width and self.limit in ("pressure", None, "usage pace") and not self.restart:
                note = limit_note(self.limit, self.width_rush, f"{self.width_rest} {line}", self.width)
                if note != self.limit_note:
                    self.limit_note = note
                    return self.status(now, force=True, quiet_same=True)
            return []
        old = re.match(r"^width (\d+): need (\d+) .*?\(([\d.]+)% now, ([\d.]+)h to its reset.*?memory cap (\w+), "
                       r"cpu cap (\w+).*?load cap (\w+)", line)
        if old:  # the format before 11-03, so a replay of the older log works
            line = (f"width {old.group(1)} (cap: memory {old.group(5)}, cpu {old.group(6)}, load {old.group(7)}, "
                    f"quota pace {old.group(2)}) · weekly {old.group(3)}% now, {old.group(4)}h to its reset")
        m = re.match(r"^width (\d+) \(cap: ([^)]*)\)(?: · (.*))?$", line)
        if m:
            self.width_raw = line
            # burn_pace.rush_choice's words, ";" for "," so the caps split keeps them whole.
            rp = re.search(r"reset plan ([^,]*)", m.group(2))
            self.reset_plan = rp.group(1).replace("; ", ", ") if rp else None
            caps = {}
            for part in m.group(2).split(", "):
                name, _, val = part.rpartition(" ")
                caps[name] = int(val) if val.isdigit() else None
            caps.setdefault("quota pace", None)
            self.width = int(m.group(1))
            self.limit = next((n for n in CAP_ORDER if caps.get(n) == self.width), None)
            self.need = caps.get("quota pace")
            if self.limit == "quota pace":
                self.limit = "usage pace"
            # The burn's width line ends "· N in flight"; the planner's inputs (memory among them)
            # follow on a "  why:" line, so the last one seen stands in until the next arrives.
            self.width_rest, self.width_rush = m.group(3) or "", "quota pace rush" in m.group(2)
            self.limit_note = limit_note(self.limit, "quota pace rush" in m.group(2),
                                         (m.group(3) if MEM_DETAIL.search(m.group(3) or "") else self.mem_said) if self.limit == "memory"
                                         else f"{m.group(3) or ''} {self.why_said}",
                                         self.width)
            w = re.search(r"weekly ([\d.]+)% now, ([\d.]+)h to its reset", m.group(3) or "")
            if w:
                self.week = (float(w.group(1)), float(w.group(2)))
            self.idle = False
            # At 0, a quota that allows no run anywhere holds the cloud too, with runs still in flight and
            # no nap line yet; one that allows some leaves the cloud lane going. (A width over 0 ends a hold
            # at its pool line.)
            if self.width == 0:
                if 0 in (self.need, caps.get("overnight")):
                    self.hold(True)
                elif self.need:
                    self.hold(False)
            return self.status(now)
        m = NAP_LINE.match(line)
        if m:
            import burn_pace
            if burn_pace.held_by_plan(m.group(1)):
                self.hold(True)
            return []
        m = re.match(r"^weekly (\d+)% -> (\d+)%", line.strip())
        if m:
            self.last_meter.append(line.strip())
            self.meters.append((now, int(m.group(2)) - int(m.group(1)), self.commits_since_meter, self.clues_since_meter))
            self.commits_since_meter = self.clues_since_meter = 0
            if self.week:
                self.week = (float(m.group(2)), self.week[1])
            return []
        m = POOL_LINE.match(line)
        if m:
            self.queued = int(m.group(3))
            self.share = None if m.group(4) is None else int(m.group(4))
            own = self.queued if self.share is None else self.share
            waits = int(m.group(5) or 0)
            if not waits:
                self.unready = None
            elif self.unready is None or waits < self.unready[0]:
                self.unready = (waits, now)
            pool = (int(m.group(1)), int(m.group(2)), own, self.queued - own - waits)
            # The in-flight count on a pool line is what was running when that width was chosen, and
            # no newer pool line may come for 15 min while a raised width fills (11-12 22:23: "6 of
            # 11" stood until 22:38, though the runs had started). Only a pool line at the width the
            # last one had is a sample of the burn filling its pool; a changed width restarts the clock.
            self.pool_steady = bool(self.pool) and pool[0] == self.pool[0]
            if not self.pool_steady and "short" not in self.active:
                self.since.pop("short", None)
            if pool[0] > 0:
                self.hold(False)
            self.pool, self.pool_raw = pool, line.strip("- ")
            self.pool_hist.append((now,) + pool)
            while self.pool_hist and self.pool_hist[0][0] < now - STARVED_S - 600:
                self.pool_hist.popleft()
            if pool[1] == 0 and self.queued == 0:
                self.nothing_since = self.nothing_since or now
                return self.status(now)
            self.nothing_since, self.idle = None, False
            if self.next_work:
                field, listed, self.next_work = self.next_work[0], set(self.next_work[1]), None
                # What the burn lists for the pool (the backlog line, after its own filters), not the whole
                # field's file: 12-10 "next: wordplay.anaApart: 23 puzzles, 23 clues" was printed over and
                # over for a pool whose own list was "none" (the 23 were stale allowances and a held row).
                counts = {k: v for k, v in (self.snap.get(field) or {}).items() if k in listed}
                totals = (f": {plural(len(counts), 'puzzle')}, {plural(sum(counts.values()), 'clue')}"
                          if counts else f", {self.queued} queued")
                if listed == {"none"}:   # its list is empty: what is queued is other rules' work (12-11 "anaApart, 5 queued")
                    totals = f"{self.queued} queued, none of it {phrase(field)[0]}"
                    return [self.out(now, "──", f"next: {totals}")] + self.status(now, force=True)
                return [self.out(now, "──", f"next: {phrase(field)[0]}{totals}")] + self.status(now, force=True)
            return self.status(now)
        m = re.match(r"^(\S+) backlog: (.*)$", line)
        if m:
            field = m.group(1)
            counts = self.load_backlog().get(field)
            if counts is not None:
                self.snap[field] = dict(counts)
            self.next_work = (field, m.group(2).split())
            return []
        if line.startswith("  not a backfill"):
            self.next_work = None
            return []
        m = re.match(r"^=== pre-reset backfill re-execed onto (\w+)", line)
        if m:
            self.restart = m.group(1)
            return []
        m = re.match(r"^adopted (\d+) runs in flight", line)
        if m and self.restart:
            sha, self.restart = self.restart, None
            self.said_status = (None, None)  # the next width line, or the one known, restates it
            return [self.out(now, "──", f"restarted on {sha}, {m.group(1)} runs carried on")] + self.status(now, force=True)
        m = re.match(r"^reapply_annotation: \S*?/" + PUZZLE + r"\.json: (\d+-(?:across|down)): annotation dropped, "
                     r"origin's clue words or answer differ(?: \((.*)\))?$", line)
        if m:  # push_puzzle_commit's replay onto a re-read: the hint of a light whose answer or clue changed is dropped
            return [self.out(now, "✂", f"{m.group(1)} {m.group(2)} hint dropped on replay"
                             + (f" ({clip(m.group(3))})" if m.group(3) else "") + ", left blank for the next run")]
        m = re.match(r"^committed (.*)$", line)
        if m:
            msg = m.group(1)
            ids = re.findall(PUZZLE, msg)
            if not ids:
                return []
            pid = ids[-1]
            field = (re.match(r"^Backfill (\S+) for ", msg) or [None, None])[1]
            if field:
                what = phrase(field)[1]
            elif re.match(r"^Re-check against its blog", msg):
                what = "re-checked against its blog"
            elif re.match(r"^Annotate\b", msg):
                what = "wrote hints"
            else:
                what = msg
            kept = self.kept.pop(pid, None) if what == "re-checked against its blog" else None
            labels = self.touched(msg, pid) if not kept else None
            if pid in self.unchanged:
                self.unchanged.discard(pid)
                if not labels:
                    return []   # the commit of the rows of a run whose "nothing to change" is said and counted
            if kept:  # a re-check that filed "ours stands" and left the puzzle alone: work, not waste
                self.finished(now, True, pid, "blog re-check")
                self.cost(now, pid, "blog re-check", kept)
                return [self.out(now, "✓", f"{pid} kept ours on {plural(kept, 'clue')} against its blog")]
            allowed = (self.snap.get(field) or {}).get(pid) if field else None
            rule = field or ("blog re-check" if "Re-check" in msg else "annotate")
            if labels == [] and field:
                return self.nothing(now, pid, rule, allowed)
            n = len(labels) if labels else allowed
            where = f" in {plural(n, 'clue')}" if n else ""
            if what == "wrote hints" and labels == []:
                what, where = "kept its hints", ""
            elif what == "wrote hints" and n:  # "wrote 28 hints", not "hints written in 28 clues"
                what, where = f"wrote {plural(n, 'hint')}", ""
            if labels and len(labels) <= 8:
                where += f" ({', '.join(labels)})"
            self.finished(now, True, pid, rule, clues=n)
            self.cost(now, pid, rule, n, field or what == "re-checked against its blog")
            return [self.out(now, "✓", f"{pid} {what}{where}")]
        m = re.match(r"^  \[" + PUZZLE + r"\] bag of (\d+) puzzles(?:, (\d+) clues)?: (\S+)", line)
        if m:  # pool_bag: one session for several puzzles of the same rule
            rule = m.group(4)
            words = "write the missing hints" if rule == "annotate" else phrase(rule)[0]
            clues = f", {m.group(3)} clues" if m.group(3) else ""
            return [self.out(now, "▶", f"bag of {m.group(2)} puzzles{clues}: {words}")]
        m = re.match(r"^  \[" + PUZZLE + r"\] (bag hit its turn limit after .*?)(?: \(\d+ changed.*)?$", line)
        if m:  # puzzle_worker.worker_finish_bag: what it finished shipped, the rest is requeued
            return [self.out(now, "✂", m.group(2))]
        m = re.match(r"^  \[" + PUZZLE + r"\] skipped: already fully hinted", line)
        if m:
            return [self.out(now, "·", f"{m.group(1)} nothing to change (already hinted)")]
        m = re.match(r"^Re-check against its blog:? " + PUZZLE + r" kept ours on (\d+) clues?$", line)
        if m:  # remembered for the "committed" line that follows
            self.kept[m.group(1)] = int(m.group(2))
            return []
        m = re.match(r"^(.*) " + PUZZLE + r" produced no change$", line)
        if m:
            self.unchanged.add(m.group(2))
            field = (re.match(r"^Backfill (\S+) for", m.group(1)) or [None, None])[1]
            rule = field or ("blog re-check" if "Re-check" in m.group(1) else "annotate")
            return self.nothing(now, m.group(2), rule, (self.snap.get(field) or {}).get(m.group(2)) if field else None)
        m = PARKED.match(line)
        if m:
            return self.park(now, m.group(1), m.group(2), m.group(3))
        m = re.match(r"^  \[" + PUZZLE + r"\] the run withdrew its own work, " + KEPT_WORDS + " — (.*)$", line)
        if m:
            # Nobody read these reasons and the same puzzles were bought again and withdrawn
            # again (11-03: ~50 retries), so withdrawals wake the room to triage them, once an hour, every one listed
            # (`failed_inputs.py triage annotate`; the record is held until it is cleared).
            self.wd_pending.append((m.group(1), m.group(3)[:100]))
            kept = "its work is kept and the next run starts from it" if m.group(2) == "kept for the next run" else "skipped"
            woke = self.flush_withdrawals(now)
            return [self.out(now, "✗", f"{m.group(1)} not filed: {clip(m.group(3))} — {kept}, once the puzzle or our check changes")] + \
                (woke or self.warn(now, "withdrawal", f"{m.group(1)} withdrew its own work; triage it with "
                                   f"`failed_inputs.py triage annotate`", [], wake=False)) + \
                self.finished(now, False, m.group(1), "annotate")
        m = re.match(r"^  \[" + PUZZLE + r"\] (transient failure) — its conversation is kept", line)
        if m:
            return [self.out(now, "✗", f"{m.group(1)} cut off (limit or crash), will resume")]
        m = re.match(r"^  \[" + PUZZLE + r"\] failed with the weekly meter below", line)
        if m:
            return [self.out(now, "✗", f"{m.group(1)} stopped by the usage limit, dropped for this run")]
        m = GAVE_UP.match(line)
        if m:
            return [self.out(now, "✗", f"{m.group(1)} {clip(m.group(2))}")] + self.finished(now, False, m.group(1), "annotate")
        if re.match(r"^(deadline reached|paused \()", line):
            self.stopping = True
            return [self.out(now, "──", f"stopping: {clip(line)}")]
        if PROBLEM.search(line):
            text = clip(line.removeprefix("ALERT: "), 200)
            if now - self.problems.get(text, -1e18) < 6 * 3600:
                return []
            self.problems[text] = now
            # An "ALERT: " line is alert.sh's (tools/alert.sh), which wakes the room with it itself: a second wake
            # from here said the same thing twice. One it could not send says so, and that line wakes.
            return self.warn(now, "problem", text, list(self.raw)[:-1], wake=not line.startswith("ALERT: "))
        return []


class TokenIndex:
    """Tokens each backfill session spent, by puzzle: input + output + cache writes + cache reads
    at 0.1 (a turn re-reads the whole conversation, so reads are what a long session costs: left
    out, a bag of 57 turns and one of 20 looked alike), from the CLI's transcripts. Scanned in
    a thread so the filter never stalls the pipe the burn writes to."""

    # A backfill's prompt, the blog re-check's solo one, and a bag's (tools/annotate_bag_prompt.md,
    # under a shape or blog preface or alone): a bag names its puzzles after "this one session:", and
    # its tokens are shared out evenly among them.
    PREFIXES = ("In this repo, add the missing", "In this repo, the annotated crossword",
                "These crosswords are already annotated", "Annotate these crosswords in this one session:")
    BAG_IDS = re.compile(r"this one session: (.*?)\. Read tools/_bag_")

    def __init__(self, root=None):
        self.root = pathlib.Path(root or os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")
        self.by_pid = {}
        self.seen = {}
        self.state = {}  # path -> inode, byte offset read so far, and the running sums
        self.cold = set()  # transcripts already older than the window, stat'ed again only hourly
        self.cold_at = 0.0

    def take(self, state, rec):
        msg = rec.get("message") or {}
        if rec.get("type") == "user" and state["first"] is None:
            content = msg.get("content")
            state["first"] = content if isinstance(content, str) else json.dumps(content)
            if not state["first"].startswith(self.PREFIXES):
                state["skip"] = True
        elif rec.get("type") == "assistant" and msg.get("id") not in state["ids"]:
            state["ids"].add(msg.get("id"))
            u = msg.get("usage") or {}
            state["tokens"] += (u.get("input_tokens", 0) + u.get("output_tokens", 0)
                                + u.get("cache_creation_input_tokens", 0)
                                + 0.1 * u.get("cache_read_input_tokens", 0))

    def scan(self, window_s=3 * 3600):
        now = time.time()
        floor = now - window_s
        # Thousands of old transcripts sit beside the live ones; stat'ing each every tick rereads
        # their inodes from disk once the page cache has dropped them, so a cold one is rechecked
        # only hourly (a resumed old session is rare and counts an hour late at worst).
        recheck = now - self.cold_at > 3600
        if recheck:
            self.cold_at = now
        for path in transcripts.files(self.root / "projects", project="*cryptic*"):
            if path in self.cold and not recheck:
                continue
            try:
                mtime = path.stat().st_mtime
            except OSError:
                self.cold.discard(path)
                continue
            if mtime < floor:
                self.cold.add(path)
                continue
            self.cold.discard(path)
            if self.seen.get(path) == mtime:
                continue
            self.seen[path] = mtime
            try:
                st = path.stat()
                state = self.state.get(path)
                if state is None or state["tail"].moved(st):
                    state = self.state[path] = {"tail": transcripts.Tail(st.st_ino), "first": None, "tokens": 0.0,
                                                "ids": set(), "skip": False}
                if not state["skip"] and st.st_size > state["tail"].off:
                    for rec in state["tail"].records(path):
                        self.take(state, rec)
                        if state["skip"]:   # not a backfill's: dropped at its first line, never read whole
                            break
            except OSError:
                continue
            first, tokens = state["first"], state["tokens"]
            if first and first.startswith(self.PREFIXES):
                tokens = int(tokens)
                bag = self.BAG_IDS.search(first) if first.startswith(self.PREFIXES[2:]) else None
                if bag:
                    members = bag.group(1).split()
                    for pid in members:
                        self.by_pid[pid] = tokens // len(members)
                    continue
                members = list(dict.fromkeys(re.findall(r"/" + PUZZLE + r"\.json", first)))
                if members:
                    self.by_pid[members[0]] = tokens

    def __call__(self, pid):
        return self.by_pid.get(pid)

    def keep_fresh(self, every=300):
        def loop():
            while True:
                with contextlib.suppress(Exception):  # a bad transcript must not end the thread
                    self.scan()
                time.sleep(every)
        threading.Thread(target=loop, daemon=True).start()


def held_on_purpose(reason):
    """Whether a park's reason is a known hold, one a gate sets on purpose for #cryptic-desktop's reread and releases by
    itself (12-05 13:13 ABT: 20 parked led with quick_set_held's hold and hid ~14 real withdrawals). Each text is read
    from the module that defines it, so its wording lives once. A hold stays in the ledger and the triage list; it only
    leaves this alarm's count and lead."""
    try:
        import grid_halfturn
        import quick_set_held
    except ImportError:
        return False
    text = (reason or "").strip()
    return text in (quick_set_held.HELD, quick_set_held.HELD_BOOK) or text.startswith(grid_halfturn.HELD.split("{", 1)[0])


def class_on_record(cls, pid):
    """Whether the failed-inputs ledger already holds another puzzle parked for this class of
    reason: the room was told of the class then (12-05: each reload told it again)."""
    try:
        import failed_inputs
        records = json.loads(failed_inputs.LEDGER.read_text()).get("annotate") or {}
        return any(i != pid and failed_inputs.reason_class(rec.get("reason")) == cls for i, rec in records.items())
    except (ImportError, OSError, ValueError, AttributeError):
        return False


def send_wake(text):
    """Wake the room: a warning is news it must act on, so no -q (that only files a note for its
    next turn). Only warnings call this, at most one per kind per hour (Log.warn)."""
    wake_room.wake(text, WAKE_ROOM, quiet=False, limit=1800, silent=True)


def replay(path, start=0, end=None, repo=None):
    """Feed an old log through the summariser on a clock the meter lines keep (each
    'weekly A% -> B% in Xh' moves it X hours): prints what it would have written and woken."""
    log = Log(repo)
    index = TokenIndex()
    index.scan(window_s=36 * 3600)
    log.tokens_of = index
    t = 1_800_000_000.0
    lines = __import__("pathlib").Path(path).read_text(errors="replace").splitlines()[start:end]
    for raw in lines:
        m = re.match(r"^\s*weekly \d+% -> \d+% in ([\d.]+)h", raw)
        out = log.feed(raw, t)
        if m:
            t += float(m.group(1)) * 3600
        for text in out:
            print(text)
    print(f"--- {len(lines)} lines, {t - 1_800_000_000:.0f}s of meter time; wakes that would have gone out:")
    for when, kind, body in log.wakes:
        print(f"  +{(when - 1_800_000_000) / 3600:.1f}h [{kind}] {body}")
    return 0


def ended_by(line):
    """What one burn line ends: (a puzzle id or None, puzzles counted). The same endings Log.handle writes
    as ✓ or ✗, so the card moves as each puzzle finishes; a later commit of the same puzzle is not another."""
    m = re.match(r"^committed (.*)$", line)
    if m:
        msg = m.group(1)
        ids = re.findall(PUZZLE, msg)
        n = puzzles_in(msg)
        if n > 1:
            return None, n
        return (ids[-1], 1) if ids and n else (None, 0)
    for pat in (r"^  \[" + PUZZLE + r"\] skipped: already fully hinted",
                r"^(?:.*) " + PUZZLE + r" produced no change$",
                r"^  \[" + PUZZLE + r"\] the run withdrew its own work",
                r"^  \[" + PUZZLE + r"\] failed with the weekly meter below"):
        m = re.match(pat, line)
        if m:
            return m.group(1), 1
    m = PARKED.match(line) or GAVE_UP.match(line)
    return (m.group(1), 1) if m else (None, 0)


def card_progress(lines):
    """The job card's progress, from this run's full output: {"done", "total", "note"}. done is the puzzles
    that have ended so far (each once, as it ends, not when its commit lands), total those plus what the
    latest pool line says is still in flight or queued. The note (the card cuts it at 80) says what the
    burn is doing; with nothing counted yet, planning has a note and no bar."""
    ended, count, total = set(), 0, 0
    flying, nxt = {}, []        # id -> started; the pool line's "next" ids
    planning, paused, rate = False, "", 0
    waits = {}
    empty = False
    for line in lines:
        line = line.rstrip("\n")
        if m := re.match(r"^  \[" + PUZZLE + r"\] started", line):
            flying[m.group(1)] = True
            continue
        pid, n = ended_by(line)
        if n:
            if pid is None or pid not in ended:
                count += n
                if pid:
                    ended.add(pid)
            flying.pop(pid, None)
            total = max(total, count)
        elif m := POOL_LINE.match(line.rstrip()):
            left = int(m.group(2)) + int(m.group(3))
            total = count + left
            empty = left == 0
            planning, paused = False, ""
            nxt = re.findall(PUZZLE, m.group(6) or "")
            if m.group(2) == "0":
                flying = {}
        elif m := re.match(r"^--- (paused: .*?)(?:; .*)? ---$", line):
            paused = m.group(1)[:80]
        elif re.match(r"^un-annotated backlog, newest first: \(.*planning|^--- re-planning the queue", line):
            planning = True
        elif re.match(r"^--- re-plan done", line):
            planning = False
        elif m := re.search(r"(\d+) committed last hour", line):
            rate = int(m.group(1))
        elif m := re.match(r"^\s+(\d+) (puzzles lack answers and wait for their solution|unhinted puzzles wait on their solution reread|OCR'd puzzles wait on a re-read)", line):
            waits[m.group(2)[:8]] = int(m.group(1))
    out = {}
    if total:
        out.update(done=count, total=total)
    elif count:
        out["done"] = count
    if paused:
        note = paused
    elif planning and not flying and not total:
        note = "Choosing the next puzzles"
    elif empty and not flying:
        wait = sum(waits.values())
        note = (f"Nothing ready; {wait:,} puzzles left are waiting for solutions or scan re-reads" if wait
                else "Nothing ready to do")
    elif flying or nxt:
        ids = list(flying) or nxt
        note = "Writing hints for " + papers_phrase(re.sub(r"-\d+$", "", i) for i in ids)
        if rate:
            note += f" · {rate} puzzles an hour"
    else:
        note = ""
    if note:
        out["note"] = note[:80]
    return out


def main(argv):
    if argv[1] == "--progress":
        with open(argv[2], errors="replace") as f:
            print(json.dumps(card_progress(f)))
        return 0
    if argv[1] == "--replay":
        return replay(argv[2], int(argv[3]) if len(argv) > 3 else 0, int(argv[4]) if len(argv) > 4 else None,
                      argv[5] if len(argv) > 5 else None)
    path = argv[1]
    log = Log(argv[2] if len(argv) > 2 else None)
    log.notify = send_wake
    log.on_record = class_on_record
    log.tokens_of = TokenIndex()
    log.tokens_of.keep_fresh()
    fresh = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", buffering=1) as out:
        if fresh:
            out.write(f"{stamp(time.time())} ── burn log (Alberta time); full detail in .prereset.debug.log\n")
        for raw in sys.stdin:
            out.writelines(text + "\n" for text in log.feed(raw))
            if log.width_lines:   # the width and limit, for tools/burn_review.py (the status line no longer says them)
                with open(path + ".width", "a") as side:
                    side.writelines(text + "\n" for text in log.width_lines)
                log.width_lines.clear()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
