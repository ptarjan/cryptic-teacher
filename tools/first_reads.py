#!/usr/bin/env python3
"""First reads of never-read pages: scout each paper-decade early, then order the rest by what its first reads filed.

12-03: edition_queue plans ~13,400 "never read" page reads in paper/date order, so whole paper-decades (Gale
Telegraph 1930s, 2,313 pages; Independent 1980s; FT 1960s) had no page tried, and others failed ~100% with nobody
seeing it. The rule (no paper or year named):

  group   a series' decade ("GaleTelegraph 1950s"), as tools_local/backlog_value.py groups.
  scout   a group with many unread pages (more than TARGET) and fewer than TARGET first reads with an outcome gets
          up to BATCH of its pages, spread evenly over its dates, ahead of every other never-read read (and the
          scans they wait on, scouts_scans), one page of each group in turn.
  order   the other never-read reads of a paper go by their group's measured NEW PUZZLES PER JOB-HOUR of the first
          reads it was given, scans and deferred runs of its pages included (value: (new + p*h) / (hours + h), p the
          rate of all groups together and h one average page's hours: what an unmeasured group gets), best first
          across ALL papers, date order kept inside a group; a page with held puzzles behind them, the pages of
          LAST_PAPERS behind all. Filed and failed reads count alike here (standing_counts): 12-15, the failures of a group filing
          0 of 16 aged out, it stood as unmeasured at 0.5, above every group that files a third of its pages, and all
          95 of its pages (puzzles held already) were read at once, for nothing, not its 4 scouts.
  age     a filed first read counts for OK_HOURS, a failed one only for FAIL_HOURS: a failing group gets fresh scouts
          every day. 12-10: failures stood 6 hours and only under one code identity, so 16 groups each owed 20 scouts
          (and their ~7 scans each) several times a day, every never-read slot and scan went to scouts, and new
          puzzles fell from 37 a half hour to 9.

12-15: the order went by SHARE of first reads that filed, a page counted once however many puzzles it held and
whatever its hours. Measured over 11 days (queue log), the share put Gale Sunday Times 1950s (0.56 filed, 2.3 new
puzzles per job-hour with the scans) ahead of Telegraph 1950s (0.33 filed, 3.4), as the first holds fewer puzzles a
page and takes 0.15 job-hours a page against 0.10 (45% of Telegraph 1930s' first-read hours were deferred runs that
filed nothing). The share stays for the scouts' due-ness (valid_counts) and as the order when no hours are measured.

Pure parts: group_of, valid_counts, arrange. The tally (Tally) is a small json file next to class_yield_new_puzzles.json.

12-10: a first read counted as filed when it wrote anything, so a page whose puzzle master already held (a rewrite, or
an answer filled in) scored as a find: FT 1970s/80s showed 58-79% and gave 26% and 3% new puzzles, and held 74% of the
never-read slots. A first read now counts only when it wrote a puzzle no file held before (Tally.note's `new`, from
YieldTee's tally); tally rows of the old shape (4 items, no new field) are ignored and dropped on the next write.
A never-read page whose scanned puzzles are all held already (unit "heldPuzzles", set by the planner) goes behind the
group's pages with none held, and is not chosen as a scout: it is still planned as never read because the held file
lacks answers (or the page is another day's), so its read can fill them (a reread), but it cannot add a puzzle."""
import json
import os
import re
import threading
import time
from pathlib import Path

import gale_citation

#: A group is scouted until it has this many first reads with an outcome (and only when it has more unread pages).
TARGET = 5
#: Pages of one group scouted per plan pass.
BATCH = 4
#: How long a filed first read still counts, and a failed one.
OK_HOURS = 72
FAIL_HOURS = 24
#: Outcome rows kept per group (the cost rows of the same span go with them).
KEEP = 60
REASON = "never read"
SCAN_REASON = "never scanned"
#: The last item of a cost row: time spent on a page of the group that is no outcome of its first read.
COST = "cost"


def tally_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "first_reads.json"


def shapes_path():
    return tally_path().with_name("first_reads_shapes.json")


#: {edition rel: whether Gale's index cites its page with no number} of the pages seen so far (shapes_path keeps it).
_SHAPES = {}
_SHAPES_LOADED = []
NO_NUMBER = " (citation prints no number)"
#: {edition rel: whether Gale's index cites no crossword to read (gale_citation.names_no_puzzle)} of the pages seen so far (puzzleless_path keeps it).
_PUZZLELESS = {}
NO_PUZZLE = " (citation names no crossword)"


def unnumbered(sources):
    """Whether the Gale index entries `sources` (an edition's sources-*.json) cite their pages with no digit in the title:
    a page of such a print (1925-26 Telegraph "Today's Crossword Puzzle") has no number to file a puzzle under, while the
    same paper's later pages (cited "... No. 1,618") do. False when `sources` holds no citation."""
    cited = [s.get("cited") for s in sources if isinstance(s, dict) and s.get("cited")]
    return bool(cited) and not any(re.search(r"\d", c) for c in cited)


def puzzleless_path():
    return shapes_path().with_name("first_reads_puzzleless.json")


def _load_shapes():
    if not _SHAPES_LOADED:
        _SHAPES_LOADED.append(True)
        try:
            data = json.loads(puzzleless_path().read_text())
            _PUZZLELESS.update({k: bool(v) for k, v in data.items()} if isinstance(data, dict) else {})
        except (OSError, ValueError):
            pass
        try:
            data = json.loads(shapes_path().read_text())
            _SHAPES.update({k: bool(v) for k, v in data.items()} if isinstance(data, dict) else {})
        except (OSError, ValueError):
            pass


def warm_shapes(rels, root, budget_s=5.0, clock=time.monotonic):
    """Read the Gale index (sources-*.json under `root`/rel) of the Gale pages in `rels` not seen yet, for at most
    `budget_s` seconds of one plan pass (a Samba read is ~3 ms), and keep what was read in shapes_path()."""
    _load_shapes()
    end, new = clock() + budget_s, 0
    for rel in rels:
        if (rel in _SHAPES and rel in _PUZZLELESS) or not rel.startswith("Gale"):
            continue
        if clock() > end:
            break
        try:
            sources = []
            for f in sorted(Path(root, rel).glob("sources-*.json")):
                data = json.loads(f.read_text())
                sources += data if isinstance(data, list) else []
        except (OSError, ValueError):
            continue
        _SHAPES[rel] = unnumbered(sources)
        _PUZZLELESS[rel] = gale_citation.names_no_puzzle(sources)
        new += 1
    if new:
        try:
            path = shapes_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            for path, shapes in ((path, _SHAPES), (puzzleless_path(), _PUZZLELESS)):
                tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(shapes))
                os.replace(tmp, path)
        except OSError:
            pass
    return new


def group_of(rel):
    """A page's group: its series' decade (backlog_value.group), a page whose Gale citation prints no number a group of
    its own (warm_shapes), and so is a page whose citation names no crossword to read (an article, a letter, the Children's puzzle:
    NO_PUZZLE): its yield is measured apart from the decade's numbered pages (no paper or year named)."""
    _load_shapes()
    m = re.match(r"([A-Za-z]+?)(\d{4})[A-Z]", rel)
    if m:
        return f"{m[1]} {m[2][:3]}0s" + (NO_PUZZLE if _PUZZLELESS.get(rel) else NO_NUMBER if _SHAPES.get(rel) else "")
    m = re.search(r"(1[89]|20)\d\d", rel.rsplit("/", 1)[-1]) if "/" in rel else None
    return rel.split("/")[0].split(":")[0][:14] + (f" {m[0][:3]}0s" if m else "")


def is_first_read(u):
    return u.get("kind") == "read" and u.get("reason") == REASON


def is_cost(row):
    """Whether tally `row` is a cost row (the hours of a scan or a deferred run, no outcome), not a first read's outcome."""
    return len(row) > 6 and row[6] == COST


def row_secs(row):
    """The job seconds a tally `row` took, None for a row of the old shapes (no time kept)."""
    return row[5] if len(row) > 5 and isinstance(row[5], (int, float)) else None


def valid_counts(rows, now, code):
    """{group: [filed, outcomes]} of the tally `rows` ([when, group, new, code, 1, secs, kind]) that still stand: a filed one
    for OK_HOURS, a failed one for FAIL_HOURS, whatever code (`code`) read it. Cost rows are no outcome."""
    out = {}
    for row in rows:
        when, g, ok = row[:3]
        age = now - when
        if is_cost(row):
            continue
        if ok and age <= OK_HOURS * 3600 or (not ok and age <= FAIL_HOURS * 3600):
            n = out.setdefault(g, [0, 0])
            n[0] += 1 if ok else 0
            n[1] += 1
    return out


def standing_counts(rows, now):
    """{group: [filed, outcomes, new puzzles, job-hours, timed outcomes]} of every tally row of the last OK_HOURS, filed or
    failed: what the order goes by. valid_counts, which drops the failures sooner, only says when a group is due fresh
    scouts. The hours are those of the rows that kept their time: first reads' own, the scans and the deferred runs of
    their pages (cost rows); the new puzzles and timed outcomes only of the outcomes among them."""
    out = {}
    for row in rows:
        when, g, ok = row[:3]
        if now - when > OK_HOURS * 3600:
            continue
        n = out.setdefault(g, [0, 0, 0, 0.0, 0])
        secs = row_secs(row)
        if not is_cost(row):
            n[0] += 1 if ok else 0
            n[1] += 1
            if secs is not None:
                n[2] += int(ok)
                n[4] += 1
        if secs is not None:
            n[3] += secs / 3600.0
    return out


def share(counts, g):
    """Group `g`'s share of first reads that filed, drawn by one read towards the share of all groups together (0.5 when
    nothing is measured): a group with no outcome stands among the measured ones, not above them."""
    filed, read = (sum(c[i] for c in counts.values()) for i in (0, 1))
    ok, n = counts.get(g, (0, 0))[:2]
    return (ok + (filed / read if read else 0.5)) / (n + 1)


def value(counts, g):
    """What group `g`'s first reads are worth: new puzzles per job-hour (counts: standing_counts'), drawn by one average page's
    hours towards the rate of all groups together, so a group with no hours measured stands among the measured ones (not
    above them) and a group's first few reads do not rule on it. The hours are the pages' whole cost: their scans and
    their deferred runs too, as the job-hours the slots spend. The share of first reads that filed (share) when no hours
    are measured at all. A first read counts a puzzle only when no file held it before (Tally.note's `new`)."""
    new, hours, timed = (sum(c[i] for c in counts.values() if len(c) > i) for i in (2, 3, 4))
    if hours <= 0 or not timed:
        return share(counts, g)
    mine = counts.get(g, ())
    gnew, ghours = (mine[2], mine[3]) if len(mine) > 3 else (0, 0.0)
    page = hours / timed
    return (gnew + new / hours * page) / (ghours + page)


def spread(pages, k):
    """`k` of `pages` (in order), evenly spread over the whole run."""
    if k >= len(pages):
        return list(pages)
    return [pages[int((i + 0.5) * len(pages) / k)] for i in range(k)]


def arrange(reads, counts, exempt=(), last=(), order=None):
    """(reads in the new order, scouts, held) for the plan's `reads` (units in dispatch order).
    Only the slots of never-read reads of papers not in `exempt` change hands; every other unit keeps its place.
    `scouts` are the units leading (copies marked "scout": the queue runs at most one scout unit at a time), then
    every other never-read read of every paper, best group first by `value` (12-10: equal turns by paper gave a group
    yielding 51% new puzzles the same share of slots as papers yielding none); a page whose puzzles are held already goes
    behind the others, and the units of `last` (LAST_PAPERS) behind those. `held` [(group, filed, outcomes, pages)]
    are the groups behind a better group of their paper. `counts` says which groups are due scouts; `order`
    (standing_counts; `counts` when None) is what the groups are ordered by."""
    order = counts if order is None else order
    slots = [i for i, u in enumerate(reads) if is_first_read(u) and u.get("paper") not in exempt]
    if not slots:
        return reads, [], []
    by_group = {}
    for i in slots:
        by_group.setdefault(group_of(reads[i]["rel"]), []).append(reads[i])
    picked = []
    for g, us in by_group.items():
        n = counts.get(g, (0, 0))[1]
        if len(us) > TARGET and n < TARGET:
            pool = sorted(us, key=lambda u: u.get("date") or u["rel"])
            # a page whose puzzles are held already cannot show whether the group yields new ones
            picked += spread([u for u in pool if not u.get("heldPuzzles")] or pool, min(BATCH, TARGET - n))
    shares = {g: value(order, g) for g in by_group}
    lead = {id(u) for u in picked}
    scouts = [{**u, "scout": True} for u in picked]
    # the remaining units of every paper, best group first (stable: the old order inside a group and among equals)
    rest = [reads[i] for i in slots if id(reads[i]) not in lead]
    rest.sort(key=lambda u: (u.get("paper") in last, bool(u.get("heldPuzzles")), -shares[group_of(u["rel"])]))
    out = list(reads)
    for i, u in zip(slots, scouts + rest):
        out[i] = u
    best = {}
    for g, us in by_group.items():
        p = us[0].get("paper")
        best[p] = max(best.get(p, 0), shares[g])
    held = sorted(((g, *order[g][:2], len(us)) for g, us in by_group.items()
                   if g in order and shares[g] < best[us[0].get("paper")]), key=lambda t: -t[3])
    return out, scouts, held


def scouts_scans(scans, scouts):
    """`scans` with those the `scouts` need (their own edition and `needs`) first and marked "scout" (the queue
    starts such a scan where it would start the never-read page waiting on it), the order otherwise kept."""
    need = {(u.get("paper"), r) for u in scouts for r in [u["rel"], *(u.get("needs") or ())]}
    if not need:
        return scans
    # One scout of every group first, then each group's second: a scout's scans (its own edition and its solution's
    # hosts, about 7) run together, so no group waits for the whole of the groups before it (12-04: in date order the
    # newest groups' 70 scans ran first and no 1920s-40s Telegraph page was tried).
    turn, seen = {}, {}
    for u in scouts:
        g = group_of(u["rel"])
        k = seen[g] = seen.get(g, -1) + 1
        for r in [u["rel"], *(u.get("needs") or ())]:
            key = (u.get("paper"), r)
            turn[key] = min(turn.get(key, (k, g)), (k, g))
    mine = [{**s, "scout": True} for s in scans if (s.get("paper"), s.get("rel")) in need]
    mine.sort(key=lambda s: turn[(s.get("paper"), s.get("rel"))])
    return mine + [s for s in scans if (s.get("paper"), s.get("rel")) not in need]


def log_line(reads, scouts, held):
    """The one line a plan pass says about first reads ('' when there is nothing to say)."""
    unread = {}
    for u in reads:
        if is_first_read(u):
            g = group_of(u["rel"])
            unread[g] = unread.get(g, 0) + 1
    parts = []
    if scouts:
        n = {}
        for u in scouts:
            n[group_of(u["rel"])] = n.get(group_of(u["rel"]), 0) + 1
        parts.append("scouting " + ", ".join(f"{g} ({k} of {unread.get(g, 0):,} pages)" for g, k in sorted(n.items())))
    if held:
        parts.append("; ".join(f"{g} {ok} of {n} filed, held behind others ({pages:,} pages)" for g, ok, n, pages in held[:8])
                     + (f"; and {len(held) - 8} more" if len(held) > 8 else ""))
    return "first reads: " + "; ".join(parts) if parts else ""


class Tally:
    """The first reads' outcomes, [when, group, new puzzles, code identity, 1, job seconds], and the cost rows (the seconds of a
    never-scanned page's scan or of a first read that ended deferred: [when, group, 0, code, 1, seconds, "cost"]), in a file the
    planner's fork reads."""

    def __init__(self, path=tally_path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()

    def rows(self):
        try:
            # [when, group, new, code, 1]: the 1 marks a row scored by new puzzles (a row without it was scored by "wrote
            # anything" and counts for nothing); the seconds after it, and "cost", are newer: a row without them stands as
            # an outcome with no time kept (standing_counts).
            return [r for r in json.loads(Path(self.path()).read_text())
                    if isinstance(r, list) and 5 <= len(r) <= 7 and r[4] == 1]
        except (OSError, ValueError):
            return []

    def note(self, unit, filed, code, secs=None):
        """Take the end of a first read of `unit` (`filed`: how many puzzles it wrote that no file held before) read
        under `code`, taking `secs` job seconds; a never-scanned page's scan is a cost of its group (cost)."""
        if unit.get("kind") == "scan":
            self.cost(unit, secs, code)
            return
        if not is_first_read(unit) or unit.get("paper") == "listener":
            return
        self.append([self.clock(), group_of(unit["rel"]), int(filed or 0), code, 1] + ([] if secs is None else [round(secs, 1)]))

    def cost(self, unit, secs, code):
        """Take `secs` job seconds spent on `unit` that no first read's outcome carries: a scan of a never-scanned page, a
        first read that ended deferred (12-15: 24% of first reads' job-hours, 45% for Telegraph 1930s), against the group the
        page belongs to: a group is worth what its pages bring for ALL the hours they took."""
        if secs is None or unit.get("paper") == "listener":
            return
        if not (is_first_read(unit) or unit.get("kind") == "scan" and unit.get("reason") == SCAN_REASON):
            return
        self.append([self.clock(), group_of(unit["rel"]), 0, code, 1, round(secs, 1), COST])

    def append(self, row):
        with self.lock:
            now = self.clock()
            rows = [r for r in self.rows() if now - r[0] <= OK_HOURS * 3600]
            rows.append(row)
            kept, seen = [], {}
            for r in reversed(rows):
                # KEEP outcomes of a group, and the cost rows since the oldest of them
                if seen.get(r[1], 0) >= KEEP:
                    continue
                kept.append(r)
                if not is_cost(r):
                    seen[r[1]] = seen.get(r[1], 0) + 1
            try:
                path = Path(self.path())
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(kept[::-1]))
                os.replace(tmp, path)
            except OSError:
                pass

    def counts(self, code):
        return valid_counts(self.rows(), self.clock(), code)

    def standing(self):
        return standing_counts(self.rows(), self.clock())
