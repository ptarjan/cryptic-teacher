#!/usr/bin/env python3
"""First reads of never-read pages: scout each paper-decade early, then order the rest by what its first reads filed.

12-03: edition_queue plans ~13,400 "never read" page reads in paper/date order, so whole paper-decades (Gale
Telegraph 1930s, 2,313 pages; Independent 1980s; FT 1960s) had no page tried, and others failed ~100% with nobody
seeing it. The rule (no paper or year named):

  group   a series' decade ("GaleTelegraph 1950s"), as tools_local/backlog_value.py groups.
  scout   a group with many unread pages (more than TARGET) and fewer than TARGET first reads with an outcome gets
          up to BATCH of its pages, spread evenly over its dates, ahead of every other never-read read (and the
          scans they wait on, scouts_scans), one page of each group in turn.
  order   the other never-read reads of a paper go by their group's measured share of first reads that filed
          ((ok + p) / (n + 1), p the share of all groups together: what an unmeasured group gets), best first across
          ALL papers, date order kept inside a group; a page with held puzzles behind them, the pages of LAST_PAPERS
          behind all. Filed and failed reads count alike here (standing_counts): 12-15, the failures of a group filing
          0 of 16 aged out, it stood as unmeasured at 0.5, above every group that files a third of its pages, and all
          95 of its pages (puzzles held already) were read at once, for nothing, not its 4 scouts.
  age     a filed first read counts for OK_HOURS, a failed one only for FAIL_HOURS: a failing group gets fresh scouts
          every day. 12-10: failures stood 6 hours and only under one code identity, so 16 groups each owed 20 scouts
          (and their ~7 scans each) several times a day, every never-read slot and scan went to scouts, and new
          puzzles fell from 37 a half hour to 9.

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

#: A group is scouted until it has this many first reads with an outcome (and only when it has more unread pages).
TARGET = 5
#: Pages of one group scouted per plan pass.
BATCH = 4
#: How long a filed first read still counts, and a failed one.
OK_HOURS = 72
FAIL_HOURS = 24
#: Tally rows kept per group.
KEEP = 60
REASON = "never read"


def tally_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "first_reads.json"


def shapes_path():
    return tally_path().with_name("first_reads_shapes.json")


#: {edition rel: whether Gale's index cites its page with no number} of the pages seen so far (shapes_path keeps it).
_SHAPES = {}
_SHAPES_LOADED = []
NO_NUMBER = " (citation prints no number)"


def unnumbered(sources):
    """Whether the Gale index entries `sources` (an edition's sources-*.json) cite their pages with no digit in the title:
    a page of such a print (1925-26 Telegraph "Today's Crossword Puzzle") has no number to file a puzzle under, while the
    same paper's later pages (cited "... No. 1,618") do. False when `sources` holds no citation."""
    cited = [s.get("cited") for s in sources if isinstance(s, dict) and s.get("cited")]
    return bool(cited) and not any(re.search(r"\d", c) for c in cited)


def _load_shapes():
    if not _SHAPES_LOADED:
        _SHAPES_LOADED.append(True)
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
        if rel in _SHAPES or not rel.startswith("Gale"):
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
        new += 1
    if new:
        try:
            path = shapes_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(_SHAPES))
            os.replace(tmp, path)
        except OSError:
            pass
    return new


def group_of(rel):
    """A page's group: its series' decade (backlog_value.group), a page whose Gale citation prints no number a group of
    its own (warm_shapes): its yield is measured apart from the decade's numbered pages (no paper or year named)."""
    _load_shapes()
    m = re.match(r"([A-Za-z]+?)(\d{4})[A-Z]", rel)
    if m:
        return f"{m[1]} {m[2][:3]}0s" + (NO_NUMBER if _SHAPES.get(rel) else "")
    m = re.search(r"(1[89]|20)\d\d", rel.rsplit("/", 1)[-1]) if "/" in rel else None
    return rel.split("/")[0].split(":")[0][:14] + (f" {m[0][:3]}0s" if m else "")


def is_first_read(u):
    return u.get("kind") == "read" and u.get("reason") == REASON


def valid_counts(rows, now, code):
    """{group: [filed, outcomes]} of the tally `rows` ([when, group, ok, code]) that still stand: a filed one
    for OK_HOURS, a failed one for FAIL_HOURS, whatever code (`code`) read it."""
    out = {}
    for when, g, ok, *_ in rows:
        age = now - when
        if ok and age <= OK_HOURS * 3600 or (not ok and age <= FAIL_HOURS * 3600):
            n = out.setdefault(g, [0, 0])
            n[0] += 1 if ok else 0
            n[1] += 1
    return out


def standing_counts(rows, now):
    """{group: [filed, outcomes]} of every tally row of the last OK_HOURS, filed or failed: what the order goes by.
    valid_counts, which drops the failures sooner, only says when a group is due fresh scouts."""
    out = {}
    for when, g, ok, *_ in rows:
        if now - when <= OK_HOURS * 3600:
            n = out.setdefault(g, [0, 0])
            n[0] += 1 if ok else 0
            n[1] += 1
    return out


def share(counts, g):
    """Group `g`'s share of first reads that filed, drawn by one read towards the share of all groups together (0.5 when
    nothing is measured): a group with no outcome stands among the measured ones, not above them."""
    filed, read = (sum(c[i] for c in counts.values()) for i in (0, 1))
    ok, n = counts.get(g, (0, 0))
    return (ok + (filed / read if read else 0.5)) / (n + 1)


def spread(pages, k):
    """`k` of `pages` (in order), evenly spread over the whole run."""
    if k >= len(pages):
        return list(pages)
    return [pages[int((i + 0.5) * len(pages) / k)] for i in range(k)]


def arrange(reads, counts, exempt=(), last=(), order=None):
    """(reads in the new order, scouts, held) for the plan's `reads` (units in dispatch order).
    Only the slots of never-read reads of papers not in `exempt` change hands; every other unit keeps its place.
    `scouts` are the units leading (copies marked "scout": the queue runs at most one scout unit at a time), then
    every other never-read read of every paper, best group first (12-10: equal turns by paper gave a group yielding
    51% new puzzles the same share of slots as papers yielding none); a page whose puzzles are held already goes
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
    shares = {g: share(order, g) for g in by_group}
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
    held = sorted(((g, *order[g], len(us)) for g, us in by_group.items()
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
    """The first reads' outcomes, [when, group, new puzzle 0/1, code identity, 1], in a file the planner's fork reads."""

    def __init__(self, path=tally_path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()

    def rows(self):
        try:
            # Five items: [when, group, new 0/1, code, 1]; the last marks a row scored by new puzzles. A row without it
            # was scored by "wrote anything" and counts for nothing.
            return [r for r in json.loads(Path(self.path()).read_text())
                    if isinstance(r, list) and len(r) == 5 and r[4] == 1]
        except (OSError, ValueError):
            return []

    def note(self, unit, filed, code):
        """Take the end of a first read of `unit` (`filed`: how many puzzles it wrote that no file held before) read
        under `code`."""
        if not is_first_read(unit) or unit.get("paper") == "listener":
            return
        with self.lock:
            now = self.clock()
            rows = [r for r in self.rows() if now - r[0] <= OK_HOURS * 3600]
            rows.append([now, group_of(unit["rel"]), 1 if filed else 0, code, 1])
            kept, seen = [], {}
            for r in reversed(rows):
                seen[r[1]] = seen.get(r[1], 0) + 1
                if seen[r[1]] <= KEEP:
                    kept.append(r)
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
