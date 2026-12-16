#!/usr/bin/env python3
"""A new reread reason is tried on a few of its pages at once, so a fix is judged within about two hours of landing.

12-15: BAND_WIDTH (~100 pages due) had 3 reads in a day and its next page stood at place 2,180 of 47,164: each plan puts a
reason's pages where the plan's order puts them (rank, class, the older reasons' pages ahead), and the class caps then hold
the few that are reached (the fix share, the non-Times cap, the slot reserve, the reason cap).

The rule. A reason is on trial from the stamp of its REREAD (fix_reasons.STAMPS: when it landed) for TRIAL_DAYS, while fewer than
TRIAL_PAGES of its pages have been read since. The plan puts the pages it still needs (TRIAL_PAGES less the reads since) ahead
of every ordinary read, after the solution reads (which come ahead of every other reread), marks each one "trial", and the
queue starts a "trial" read past the class caps while

  - the running trial reads are under trial_cap(ceiling), a quarter of the unit ceiling (at least 1),
  - the reason's reads since landing and its running ones together are under TRIAL_PAGES,
  - the slots the never-read pages' floor (half the ceiling) keeps are left (the test the solution reads are held by).

A trial does not wait for solution reads as a fix reread does (fix_yields_to_solutions): ~1,000 are ready at once and that wait
never let one start. So at most a quarter of the slots go to trials together, whatever their number; the never-read pages keep
their half (a trial read is not counted as a never-read one, though it may be of the "again" class) and the solution reads, which
lead the plan and every fix reread, the other quarter and what the trials leave. At most
FRONT_MAX pages stand in front at a plan, the reasons that landed last first: about two hours of the trial slots (see FRONT_MAX). A reason beyond it keeps its place until the ones before it are done, and the next plan
brings it forward. Once its TRIAL_PAGES are read (or TRIAL_DAYS pass) a reason is back in its normal place.

Membership. A page due for an older reason shows that one (a page has one reason). The plan marks it "also": [the trial reasons
whose due() holds for its ledger row] (also_due, made where the paper's rows are in hand), and a page counts for, and is picked for,
every reason it is a member of (members). "Read since landing" is the larger of two counts: the class-yield rows of its
displayed reason ended since the stamp (read_rows; what the queue holds already), and Tally's, which credits every member and
counts the pages that became whole and that filed (a small json beside class_yield_new_puzzles.json, only what the first cannot
tell: membership and outcomes)."""
import contextlib
import json
import os
import threading
import time
from pathlib import Path

#: Pages of a reason read since it landed that complete its trial (FIRST_READS of edition_queue is 3: its measure needs
#: those and a unit-hour; five give the page spread over papers and a rate of whole puzzles a hundred rereads' worth would).
TRIAL_PAGES = 5
#: A reason is on trial this many days from its stamp: one that was never tried and is older than that is not brought forward. On
#: 12-16 (plan of 12-15 22:34): 24 reasons landed in the 2 days and are on trial, 18 of them with pages due (62 pages to bring
#: forward, 630 pages due in all); the 26 of 3 days add none; 1 day gives 14 reasons and 39 pages.
TRIAL_DAYS = 2
#: Most pages the trials of one plan put in front, newest reasons first. The class-yield rows of 12 h give a fix or "again" read a
#: mean of 90 s: 40 pages are ~1 unit-hour, an hour on the quarter of 10 slots (2) and two with the margin the Times' 30-minute reads
#: ask. A reason beyond it waits for the next plan, which brings it forward as those before it complete.
FRONT_MAX = 40
#: The trial reads at once are at most 1/SLOT_DIV of the unit ceiling.
SLOT_DIV = 4
#: The class-yield classes whose reads of a reason count for it as rows (the displayed reason).
CLASSES = ("fix", "again")


def trial_cap(ceiling):
    """The most trial reads running together: a quarter of `ceiling`, at least one."""
    return max(1, int(ceiling) // SLOT_DIV)


def members(unit):
    """The reasons `unit` is due for: the one it shows, and the trial reasons the plan marked it also due for."""
    return (unit.get("reason") or "", *(unit.get("also") or ()))


def on_trial(stamp, now):
    """Whether a reason stamped `stamp` (epoch seconds, None: unknown) is inside its TRIAL_DAYS at `now`: landed, not yet old."""
    return stamp is not None and 0 <= now - stamp <= TRIAL_DAYS * 86400


def read_rows(rows, reason, stamp):
    """How many class-yield `rows` ([when, class, reason, wrote, secs]) are reads of `reason` (as shown) ended since `stamp`."""
    return sum(1 for when, c, r, _w, _s in rows if r == reason and c in CLASSES and when >= stamp)


def reads_since(reason, stamp, rows, tally):
    """Pages of `reason` read since it landed: the larger of the class-yield rows (displayed reason) and the tally (members)."""
    return max(read_rows(rows, reason, stamp), tally.get(reason, {}).get("reads", 0))


def needs(stamps, now, rows, tally):
    """{reason: pages still to read} of the reasons on trial (on_trial), newest first. `stamps`: {reason: epoch}."""
    out = {}
    for reason, stamp in sorted(stamps.items(), key=lambda kv: -kv[1]):
        if on_trial(stamp, now):
            left = TRIAL_PAGES - reads_since(reason, stamp, rows, tally)
            if left > 0:
                out[reason] = left
    return out


def spread(units, ready):
    """`units` (one reason's candidates, plan order) in the order a trial takes them: the papers take turns, inside a paper the
    decades do, and inside a decade the pages whose scans stand (ready(unit)) before those that wait, then the plan's order."""
    by = {}
    for n, u in enumerate(units):
        by.setdefault(u.get("paper"), {}).setdefault(str(u.get("date") or "")[:3], []).append((not ready(u), n, u))
    per_paper = []
    for decades in by.values():
        lanes = sorted((sorted(v, key=lambda t: t[:2]) for v in decades.values()), key=lambda v: v[0][:2])
        mine, i = [], 0
        while any(lanes):  # the decades take turns
            lane = lanes[i % len(lanes)]
            if lane:
                mine.append(lane.pop(0))
            i += 1
        per_paper.append(mine)
    per_paper.sort(key=lambda m: m[0][:2])
    order = []
    for i in range(max((len(m) for m in per_paper), default=0)):  # the papers take turns
        order.extend(m[i][2] for m in per_paper if i < len(m))
    return order


def pick(reads, need, ready=lambda u: True, skip=lambda u: False, front_max=FRONT_MAX):
    """[(unit's index in `reads`, the reason it is picked for)] of the pages a plan brings forward: for each reason of `need`
    ({reason: pages wanted}, newest first) up to that many of the reads it has a member in, spread (spread), not a read of
    `skip` (a solution read already leads) nor one picked for another reason, at most `front_max` in all."""
    cand = {r: [] for r in need}
    for n, u in enumerate(reads):
        if u.get("kind") != "read" or u.get("trial"):
            continue
        mine = [r for r in members(u) if r in cand]
        if mine and not skip(u):
            for r in mine:
                cand[r].append(u)
    where = {id(u): n for n, u in enumerate(reads)}
    out, used = [], set()
    have = {}  # pages already marked (a plan made again from one that was): they count, so a re-run adds none
    for u in reads:
        if u.get("trial"):
            have[u["trial"]] = have.get(u["trial"], 0) + 1
    front_max -= sum(have.values())
    for reason, want in need.items():
        got = have.get(reason, 0)
        for u in spread([u for u in cand[reason] if id(u) not in used], ready):
            if got >= want or len(out) >= front_max:
                break
            used.add(id(u))
            out.append((where[id(u)], reason))
            got += 1
    return out


def forward(reads, picks, at):
    """`reads` with the units at the indexes of `picks` marked {"trial": reason} and moved (in the order picked) to just before
    index `at` of the rest; every other unit keeps its order."""
    if not picks:
        return reads
    chosen = {n for n, _ in picks}
    front = [{**reads[n], "trial": r} for n, r in picks]
    rest = [u for n, u in enumerate(reads) if n not in chosen]
    before = sum(1 for n in range(min(at, len(reads))) if n not in chosen)
    return rest[:before] + front + rest[before:]


def also_due(reads, row_of, dues, shown, around=None):
    """`reads` with each unit of a reason in `shown` (the registered fix reasons: a page that has none is a first read or a request)
    given "also": [the reasons of `dues` ({reason: due(row)}) other than its own whose due() holds for its ledger row `row_of(rel)`],
    where there are some. Any failure of a due() is no membership; a unit with no row is left as it is. `around(row)`: a context
    manager the row's dues are asked in (the queue's: fa's memo of the older reasons' chain, which each registered due asks of the
    row again: ~40 ms a row without it, over 19,000 rows)."""
    out = []
    for u in reads:
        row = row_of(u["rel"]) if u.get("kind") == "read" and (u.get("reason") in shown or u.get("again")) else None
        also = []
        if row:
            with (around(row) if around else contextlib.nullcontext()):
                for text, due in dues.items():
                    if text == u.get("reason"):
                        continue
                    try:
                        if due(row):
                            also.append(text)
                    except Exception:
                        continue
        out.append({**u, "also": also} if also else u)
    return out


def tally_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "reason_trials.json"


class Tally:
    """{reason: {"reads", "whole", "filed", "logged"}}: the reads of a reason's members since it landed (members), kept in a
    json file the planner's fork reads. Only the queue writes it. A reason whose stamp is gone from `stamps` (older than
    TRIAL_DAYS) is dropped at the next write."""

    def __init__(self, path=tally_path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()

    def get(self):
        try:
            got = json.loads(Path(self.path()).read_text())
            return got if isinstance(got, dict) else {}
        except (OSError, ValueError):
            return {}

    def note(self, unit, whole, filed, stamps):
        """Take the end of a read of `unit` that made `whole` puzzles whole and wrote `filed` files, for every reason on trial
        it is a member of. The log line of each trial this ends (a read's end completes at most a few), else []."""
        if unit.get("kind") != "read":
            return []
        now = self.clock()
        mine = [r for r in dict.fromkeys(members(unit)) if on_trial(stamps.get(r), now)]
        if not mine:
            return []
        done = []
        with self.lock:
            got = {r: v for r, v in self.get().items() if on_trial(stamps.get(r), now)}
            for r in mine:
                v = got.setdefault(r, {"reads": 0, "whole": 0, "filed": 0, "logged": False})
                v["reads"] += 1
                v["whole"] += 1 if whole else 0
                v["filed"] += 1 if filed else 0
                if v["reads"] >= TRIAL_PAGES and not v["logged"]:
                    v["logged"] = True
                    done.append(f"reason trial done: {r[:90]!r}: {v['reads']} pages read, {v['whole']} became whole, "
                                f"{v['filed']} filed")
            try:
                path = Path(self.path())
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(got))
                os.replace(tmp, path)
            except OSError:
                pass
        return done


def stamps_of(registered_stamps, when):
    """{reason text: its REREAD as epoch seconds} of `registered_stamps` ({text: ISO stamp or None}); `when`: the ISO parser."""
    out = {}
    for text, stamp in registered_stamps.items():
        t = when(stamp) if stamp else None
        if t is not None:
            out[text] = t.timestamp()
    return out
