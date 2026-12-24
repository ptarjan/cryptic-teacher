#!/usr/bin/env python3
"""What share of the burn's model spend changed nothing on the site, by class, from its session transcripts and
its cloud batches.

    python3 tools/burn_nothing.py                   # the 24h ending now
    python3 tools/burn_nothing.py --since 2026-12-10T07:00:00+00:00 --json

Owner 12-10: "Make sure the burn is not wasteful at all. As we get near the end it should only spend when
it provides value." Every session of the burn (a transcript under projects/*prereset*/) is put in one class,
from its own records and what git says landed (no model call), and priced at the bill the CLI recorded
(cost-state), else at list price (token_prices.PRICES). A session with no cost-state record never exited by
itself: it was killed (a restart, a pause, a limit):

  value classes (the site changed)
    first_hints      an annotate run whose file passed its check and whose puzzle no earlier session of the window had done
    reopened         the solve a "Reopen <id> <clue>..." commit asked for (an answer with no parse was blanked, to be
                     solved once more), with work of its own landed
    second_run       a later run of a puzzle, with no Reopen, where it and an earlier run each landed work
    redo_failing     a shape-rule or blog redo that wrote: a hint that failed a rule or its blog is mended
    redo_passing     a field backfill that wrote: hints that already passed gain a field (the rule's tightening, paid once)
  classes that changed nothing
    repeat           a later annotate run of a puzzle where this run landed nothing, or no earlier run did (the 12-10
                     restart bug: the batch held the first run's files and the reset dropped them, so one of the two
                     paid runs bought nothing, even when the second one landed)
    no_change        a run that ended having written no annotation file ("produced no change")
    thrown_invalid   a run that wrote and whose last check still failed: its output is discarded
    cut_off          a run that ended mid-work (killed at a restart, pause or limit) without a final answer
  other              sessions of no class above (a cold solve, a second look): not counted either way

Cloud batches leave no transcript here; tools/burn_cloud.py gives one unit a puzzle sent, priced at its share of
the batch's total (a refused puzzle costs that share too):

  first_hints        landed
  not_landed, moved, not_back   changed nothing: refused by home's checks, changed meanwhile, no result home
  pending            no verdict yet: not counted either way

A home run of a puzzle the cloud had already landed is judged as a later run of it (repeat, second_run). The
shares are given together and for `home` and `cloud` apart.

What landed is read from origin/master: a commit under a subject in LANDING that changes the puzzle's file (a batch's
subject names no id, so the files say which). Each run claims one such commit of its own, the earliest unclaimed one
authored within COMMIT_LAG after the run ended, so two runs need two commits to have both landed. A later run whose
commit is still waiting its turn counts as a repeat until the commit lands.

`nothing_share` is the changed-nothing classes' share of the window's spend (the waste item is raised when the
share together, or home's, is over NOTHING_MAX). A merge loss (the replayed side kept) and
a thrown-away commit are not in a transcript: the burn log's lines say so ("json_merge: ... kept the replayed side"),
and the repeat class is where their cost shows.

tools/burn_review.py adds `nothing` to its waste list when the share is above NOTHING_MAX, so the daily review
reports it and wakes the room on it, as for any other waste item.
"""
import argparse
import collections
import datetime
import json
import pathlib
import re
import subprocess
import sys

import annotate_audit as audit
import burn_cloud
import token_prices
from turn_cost import CLAUDE_DIR

NOTHING_MAX = 0.03      # the share of spend that may change nothing before the review raises it
GLOB = "projects/*prereset*/*.jsonl"
SOLO = re.compile(r"Annotate the crossword (\S+) in this repo")
CHECK_ERRORS = re.compile(r"\b[1-9]\d* ERROR|\bSTOPPED\b")
VALUE = ("first_hints", "reopened", "second_run", "redo_failing", "redo_passing")
NOTHING = ("repeat", "no_change", "thrown_invalid", "cut_off", "not_landed", "moved", "not_back")
UNCOUNTED = ("other", "pending")   # neither value nor waste
REPO = pathlib.Path(__file__).resolve().parent.parent
# The subjects under which an annotate run's work reaches master (tools/puzzle_worker.sh): its hints, a reopening
# (which carries the hints that validated), or a wait for the preamble.
LANDING = ("Annotate ", "Reopen ", "Await the preamble ")
COMMIT_LAG = 2 * 3600       # seconds a run's commit may trail the run (batched commits wait their turn)
CLOCK_SLACK = 60            # a commit's time is in whole seconds, a transcript's is not


def read(path):
    """One transcript's facts: {start, end, usd, first_user, wrote, clues, checked, last_check_failed, ended}, or
    None. `clues` counts the entries of the annotation files it Wrote."""
    first_user, start, end = None, None, None
    turns, calls, checks, writes = {}, {}, {}, {}
    wrote = exited = False
    billed = None
    last_type = last_stop = None
    last_check = None
    try:
        fh = open(path, "rb")
    except OSError:
        return None
    with fh:
        for raw in fh:
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            if rec.get("type") == "cost-state":
                # Written when the CLI exits by itself: the run's own bill. A killed run leaves none.
                exited, billed = True, rec.get("totalCostUSD")
                continue
            if not rec.get("timestamp"):
                continue
            end = audit.parse_ts(rec["timestamp"])
            start = start or end
            msg = rec.get("message") or {}
            kind = rec.get("type")
            content = msg.get("content")
            hooked = audit.hook_report(rec)
            if hooked:      # the check a hook ran on the run's Write of its file
                last_check = hooked[2]
                continue
            if kind == "user":
                if first_user is None and not (isinstance(content, list) and any(
                        isinstance(b, dict) and b.get("type") == "tool_result" for b in content)):
                    first_user = audit.text_of(content)
                for b in content if isinstance(content, list) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in checks:
                        last_check = audit.text_of(b.get("content"))
                last_type = "user"
            elif kind == "assistant":
                mid = msg.get("id") or rec.get("uuid")
                turns[mid] = (msg.get("model"), msg.get("usage") or {})
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict) or b.get("type") != "tool_use":
                        continue
                    inp = b.get("input") or {}
                    target = inp.get("file_path") or ""
                    cmd = inp.get("command") or ""
                    if b.get("name") in ("Write", "Edit", "MultiEdit") and audit.WRITE_ANN.search(target):
                        wrote = True
                        if b.get("name") == "Write":
                            writes[target] = len(audit.ENTRY_KEY.findall(inp.get("content") or ""))
                    if b.get("name") == "Bash" and ("annotate_check" in cmd or "annotate_bag.py check" in cmd):
                        checks[b.get("id")] = True
                last_type, last_stop = "assistant", msg.get("stop_reason")
    if first_user is None or not turns:
        return None
    costs = [token_prices.cost(m, u) for m, u in turns.values() if not str(m).startswith("<")]
    usd = None if None in costs else sum(costs)   # a model with no price row: unknown, not $0
    if isinstance(billed, (int, float)) and billed > 0:
        usd = float(billed)
    return {"start": start, "end": end, "usd": usd, "first_user": first_user.strip(), "wrote": wrote,
            "clues": audit.clues_written(writes),
            "checked": last_check is not None, "last_check_failed": bool(last_check and CHECK_ERRORS.search(last_check)),
            "ended": exited}


def kind_of(first_user):
    """(job, id): job is annotate, bag, field, shape, blog or other; id the solo run's puzzle."""
    if first_user.startswith(audit.BAG_PREFIX):
        return "bag", None
    m = SOLO.search(first_user)
    if m and audit.session_kind(first_user) == "annotate":
        return "annotate", m.group(1)
    if audit.session_kind(first_user) == "hint":
        if "blog" in first_user[:400]:
            return "blog", None
        if "shape rule" in first_user[:600]:
            return "shape", None
        return "field", None
    return "other", None


def parse_landings(log):
    """{id: [(author time, subject)] oldest first} from git's "%x00%at%x09%s" records with their file names."""
    out = collections.defaultdict(list)
    for block in log.split("\0")[1:]:
        head, *paths = block.strip().split("\n")
        at, subject = head.split("\t", 1)
        if subject.startswith(LANDING):
            for path in paths:
                if path.endswith(".json"):
                    out[pathlib.PurePosixPath(path).stem].append((int(at), subject))
    return {pid: sorted(commits) for pid, commits in out.items()}


def landings_since(since):
    """parse_landings of the puzzle commits on origin/master since `since`."""
    cmd = ["git", "log", f"--since={since.isoformat()}", "--format=%x00%at%x09%s", "--name-only",
           "origin/master", "--", "puzzles"]
    return parse_landings(subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, check=True).stdout)


def follows_reopen(commits, start):
    """Was the last of `commits` made before `start` a Reopen: is this run the solve it asked for?"""
    before = [subject for at, subject in commits if at <= start]
    return bool(before) and before[-1].startswith("Reopen ")


def classify(sessions, landings, cloud=(), repeats=None):
    """[(class, usd)] for the sessions [{start, end, usd, first_user, ...}] in start order; `landings` as
    parse_landings gives them, `cloud` as burn_cloud.landed does. Into `repeats` goes, for each home run of a
    puzzle the cloud had landed, the clues that run wrote."""
    done, landed, claimed, had = set(), set(), set(), set()
    out = []
    cloud = sorted(cloud, key=lambda c: c[2])

    def cloud_until(t):
        # What the cloud landed by now: it holds the puzzle's first hints, and the commit that landed it is its own.
        while cloud and cloud[0][2] <= t:
            pid, sent, at = cloud.pop(0)
            done.add(pid)
            landed.add(pid)
            had.add(pid)
            own = max((i for i, (when, _) in enumerate(landings.get(pid, []))
                       if (pid, i) not in claimed and sent - CLOCK_SLACK <= when <= at + CLOCK_SLACK), default=None)
            if own is not None:
                claimed.add((pid, own))

    for s in sorted(sessions, key=lambda s: s["start"]):
        cloud_until(s["start"].timestamp())
        job, pid = kind_of(s["first_user"])
        if job == "annotate" and pid in had and repeats is not None:
            repeats.append(s.get("clues", 0))
        if job == "other":
            out.append(("other", s["usd"]))
            continue
        if not s["ended"]:
            cls = "cut_off"
        elif not s["wrote"]:
            cls = "no_change"
        elif s["checked"] and s["last_check_failed"]:
            cls = "thrown_invalid"
        elif job == "annotate":
            commits, finished = landings.get(pid, []), s["end"].timestamp()
            own = next((i for i, (at, _) in enumerate(commits)
                        if (pid, i) not in claimed and finished - CLOCK_SLACK <= at <= finished + COMMIT_LAG), None)
            if own is not None and follows_reopen(commits, s["start"].timestamp()):
                cls = "reopened"
            elif pid not in done:
                cls = "first_hints"
            else:
                cls = "second_run" if own is not None and pid in landed else "repeat"
            done.add(pid)
            if own is not None:
                claimed.add((pid, own))
                landed.add(pid)
        elif job == "bag":
            cls = "first_hints"
        else:
            cls = {"field": "redo_passing", "shape": "redo_failing", "blog": "redo_failing"}[job]
        out.append((cls, s["usd"]))
    return out


def analyse(start, end=None):
    """{classes: {class: {calls, usd}}, nothing_share, ...} for the burn's home sessions that began in [start, end)
    and its cloud batches that reported in it, together, with `home` and `cloud` apart. A cloud "call" is one
    puzzle sent. `cloud_repeats` counts the home runs in the window of puzzles the cloud had landed."""
    floor = start.timestamp() - 86400
    sessions = []
    for path in CLAUDE_DIR.glob(GLOB):
        try:
            if path.stat().st_mtime < floor:
                continue
        except OSError:
            continue
        s = read(path)
        if s and s["start"] >= start and (end is None or s["start"] < end):
            sessions.append(s)
    # From a day before the window: the Reopen that a run at its start answers is older than the run.
    since = start - datetime.timedelta(days=1)
    batches = burn_cloud.load()
    repeats = []
    home = classify(sessions, landings_since(since), burn_cloud.landed(batches, since.timestamp()), repeats)
    until = (end or datetime.datetime.now(datetime.timezone.utc)).timestamp()
    cloud = burn_cloud.classified(batches, start.timestamp(), until)
    return dict(combine(home, cloud), cloud_repeats={"puzzles": len(repeats), "clues": sum(repeats)})


def combine(home, cloud):
    return dict(summarise(home + cloud), home=summarise(home), cloud=summarise(cloud))


def summarise(classified):
    classes = collections.defaultdict(lambda: {"calls": 0, "usd": 0.0})
    unpriced = 0
    for cls, usd in classified:
        if usd is None:
            unpriced += 1
            continue
        classes[cls]["calls"] += 1
        classes[cls]["usd"] += usd
    total = sum(c["usd"] for k, c in classes.items() if k not in UNCOUNTED)
    nothing = sum(classes[k]["usd"] for k in NOTHING if k in classes)
    calls = sum(c["calls"] for k, c in classes.items() if k not in UNCOUNTED)
    nothing_calls = sum(classes[k]["calls"] for k in NOTHING if k in classes)
    return {"classes": {k: {"calls": v["calls"], "usd": round(v["usd"], 2)} for k, v in classes.items()},
            "usd": round(total, 2), "calls": calls, "nothing_usd": round(nothing, 2), "nothing_calls": nothing_calls,
            "nothing_share": round(nothing / total, 4) if total else 0.0, "unpriced": unpriced}


def item(res):
    """The review's waste item for a window whose changed-nothing share is above NOTHING_MAX, else None. Home's
    own share over it raises it too: cloud spend must not water it down."""
    share = max(res["nothing_share"], (res.get("home") or {}).get("nothing_share", 0.0))
    if share <= NOTHING_MAX:
        return None
    parts = ", ".join(f"{k} {res['classes'][k]['calls']} calls ${res['classes'][k]['usd']:.2f}"
                      for k in NOTHING if k in res["classes"])
    sides = "".join(f"; {side} {res[side]['nothing_share']:.1%} of ${res[side]['usd']:.2f}"
                    for side in ("home", "cloud") if res.get(side))
    return {"key": "nothing", "label": "model calls that changed nothing on the site",
            "spend_share": share, "wall_share": 0.0, "weight": share,
            "evidence": f"{res['nothing_calls']} of {res['calls']} sessions and cloud puzzles, ${res['nothing_usd']:.2f} of "
                        f"${res['usd']:.2f} ({parts}){sides}; tools/burn_nothing.py has the split"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--hours", type=float, default=24)
    ap.add_argument("--since")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    end = datetime.datetime.now(datetime.timezone.utc)
    start = audit.parse_ts(args.since) if args.since else end - datetime.timedelta(hours=args.hours)
    res = analyse(start, end)
    if args.json:
        print(json.dumps(res, indent=1))
        return 0
    for side, r in (("together", res), ("home", res["home"]), ("cloud", res["cloud"])):
        print(f"{side}: {r['calls']} sessions or cloud puzzles, ${r['usd']:.2f}; changed nothing: {r['nothing_calls']}, "
              f"${r['nothing_usd']:.2f} ({r['nothing_share']:.1%})")
        if r["unpriced"]:
            print(f"  {r['unpriced']} more ran a model tools/token_prices.py has no row for: cost unknown, left out")
        for k, v in sorted(r["classes"].items(), key=lambda kv: -kv[1]["usd"]):
            print(f"  {k:<15} {v['calls']:>5} calls  {v['usd'] * 100:>8.0f} cents")
    return 0


if __name__ == "__main__":
    sys.exit(main())
