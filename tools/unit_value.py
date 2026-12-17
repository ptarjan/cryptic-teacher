"""What a read costs the queue, and what its reason pays at a paper-decade, in new puzzles per second of the scarce resource.

12-17: the queue had 8 slots and one graphics card, and the card ran ~95% busy (26-40 ms a token written). A read's cost to the
class rates, the first-read order and the fix share was its slot seconds alone, so a Telegraph 1937 page that spooled 20 asks
(~110 card seconds, ~3 slot minutes) stood as cheap as a CPU-only reread, and a "Down clues" reread of Sunday Times 1950s pages
(18 card seconds an ask, 0.05 new puzzles a read) held the corrections slot on the pooled rate of the whole reason.

price     a read's seconds are its slot seconds scaled by half its slot time and half its card time, each against the queue's own
          average (so an average read costs its slot seconds, and the priors' "unit-hour" keeps its meaning); no card time measured
          (the ratio None) is today's price, the slot seconds. Equal weight is what a card and a slot both full are worth to each
          other: the ratio is the card seconds the queue's finished reads took per slot second, not a constant.
held      a (reason, paper-decade) whose reads are measured to write fewer new puzzles per priced second than never-read pages,
          counting its few reads at no more than one standard error above what they show (a Poisson count, shrunk to its reason's
          rate, then to all reads'): a group with little data is read until it shows, one with enough that pays too little waits.
          Nothing is dropped: the queue lets held reads start once a walk would leave slots empty (relax)."""
import json
import math
import os
import re
import threading
import time
from pathlib import Path

_ASK = re.compile(rb"\S+ vlm ask (\S+) .*? pms=(\d+) .*?gms=(\d+)")


def path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "unit_value.json"


def fold_card(acc, raw):
    """dir_cache.appended's fold of vlm_asks.log: {edition rel: card seconds} (prompt plus generation ms of each answered ask)."""
    m = _ASK.match(raw)
    if m:
        rel = m.group(1).decode("utf-8", "replace").split("/", 1)[-1]
        acc[rel] = acc.get(rel, 0.0) + (int(m.group(2)) + int(m.group(3))) / 1000.0


def price(slot_s, card_s, ratio):
    """`slot_s` slot seconds and `card_s` card seconds as one number of slot seconds: half the slot time plus half the card time over
    `ratio` (the card seconds the finished reads took per slot second). `ratio` None or 0 (no card time measured): the slot seconds."""
    if not ratio or ratio <= 0:
        return float(slot_s)
    return 0.5 * slot_s + 0.5 * card_s / ratio


def bounds(new, cost, prior_rate, prior_cost):
    """(mean, mean plus one standard error) of a rate from `new` puzzles in `cost` seconds, shrunk toward `prior_rate` by one
    average read's `prior_cost` seconds (a Gamma-Poisson count: the prior's puzzles are prior_rate * prior_cost)."""
    a = prior_rate * prior_cost + new
    b = prior_cost + cost
    if b <= 0:
        return prior_rate, prior_rate
    return a / b, (a + math.sqrt(a)) / b


def tally(rows, keep):
    """[new, seconds, reads] of the rows `keep(row)` takes: seconds are the rows' priced seconds (row[4], card folded in)."""
    out = [0.0, 0.0, 0]
    for r in rows:
        if keep(r):
            out[0] += r[3]
            out[1] += r[4]
            out[2] += 1
    return out


def reason_group_bounds(rows, reason, group):
    """(mean, optimistic) new puzzles per priced second of `reason`'s reads at paper-decade `group`: the group's reads shrunk to the
    reason's rate, that to all reads' (each by one average read's seconds), from rows [when, reason, group, new, priced seconds]."""
    every = tally(rows, lambda r: True)
    if not every[2] or every[1] <= 0:
        return None
    page = every[1] / every[2]
    rate = every[0] / every[1]
    mine = tally(rows, lambda r: r[1] == reason)
    rate, _ = bounds(mine[0], mine[1], rate, page)
    here = tally(rows, lambda r: r[1] == reason and r[2] == group)
    return bounds(here[0], here[1], rate, page)


def never_rate(rows, never):
    """New puzzles per priced second of the never-read reads (reasons in `never`) among `rows`, shrunk to all reads' by one read."""
    every = tally(rows, lambda r: True)
    if not every[2] or every[1] <= 0:
        return None
    mine = tally(rows, lambda r: r[1] in never)
    if not mine[2]:
        return None
    return bounds(mine[0], mine[1], every[0] / every[1], every[1] / every[2])[0]


def held(rows, reason, group, never):
    """Whether reads of `reason` at `group` wait: their optimistic rate (reason_group_bounds) is under the never-read reads' (never_rate).
    False while either is unmeasured, and for a reason that only corrects (corrects_only). The two share one unit: priced seconds."""
    if corrects_only(rows, reason):
        return False
    bar = never_rate(rows, never)
    got = reason_group_bounds(rows, reason, group)
    return bar is not None and got is not None and got[1] < bar


def corrects_only(rows, reason):
    """Whether `reason` has read in the window and added no new puzzle anywhere (a reread there only to correct held puzzles, such as
    held clues with a neighbour's words): its corrections were promised and keep the one corrections slot, whatever never-read pays."""
    mine = tally(rows, lambda r: r[1] == reason)
    return mine[2] > 0 and mine[0] == 0


def summary(rows, reason, group, never):
    """The words for a held (reason, group): its reads, new puzzles and priced hours here, and never-read's rate an hour."""
    here = tally(rows, lambda r: r[1] == reason and r[2] == group)
    bar = never_rate(rows, never) or 0.0
    return (f"{here[2]} reads at {group} gave {here[0]:.0f} new puzzles in {here[1] / 3600:.1f} slot-and-card hours, "
            f"never-read pages {bar * 3600:.1f} an hour")


class UnitValue:
    """The finished reads of the last `hours`, [when, reason, group, new, priced seconds, slot seconds, card seconds], in a file the
    hourly reload keeps. Priced seconds are fixed when the row is noted, at the then-measured ratio; the ratio is the window's card
    seconds per slot second."""

    def __init__(self, hours, file=path, clock=time.time, card_price=None):
        # card_price: whether card seconds are in the price (CT_CARD_PRICE=1); off, a read costs its slot seconds, as it did.
        self.hours, self.file, self.clock = hours, file, clock
        self.card_price = os.environ.get("CT_CARD_PRICE") == "1" if card_price is None else card_price
        self.rows, self.loaded, self.lock = [], False, threading.Lock()
        self.memo = None

    def load(self):
        if self.loaded:
            return
        self.loaded = True
        try:
            rows = json.loads(Path(self.file()).read_text())
            self.rows = [r for r in rows if isinstance(r, list) and len(r) == 7] + self.rows
        except (OSError, ValueError):
            pass

    def ratio(self):
        """Card seconds per slot second of the window's reads, None until a card second is measured."""
        if not self.card_price:
            return None
        slot = sum(r[5] for r in self.rows)
        card = sum(r[6] for r in self.rows)
        return card / slot if slot > 0 and card > 0 else None

    def priced(self, slot_s, card_s):
        with self.lock:
            self.load()
            return price(slot_s, card_s, self.ratio())

    def note(self, reason, group, new, slot_s, card_s):
        """Take a finished read; returns its priced seconds."""
        with self.lock:
            self.load()
            now = self.clock()
            cost = price(slot_s, card_s, self.ratio())
            self.rows.append([now, reason, group, int(new or 0), cost, float(slot_s), float(card_s)])
            self.rows = [r for r in self.rows if now - r[0] <= self.hours * 3600]
            self.memo = None
            try:
                p = Path(self.file())
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(self.rows))
                os.replace(tmp, p)
            except OSError:
                pass
            return cost

    def held(self, reason, group, never):
        """held() on the window's rows, the never-read rate worked out once a minute (asked for every unit a walk looks at)."""
        with self.lock:
            self.load()
            now = self.clock()
            if self.memo is None or not 0 <= now - self.memo[0] < 60:
                self.memo = (now, {}, never_rate([[r[0], r[1], r[2], r[3], r[4]] for r in self.rows], never))
            key = (reason, group)
            if key not in self.memo[1]:
                rows = [[r[0], r[1], r[2], r[3], r[4]] for r in self.rows]
                got = reason_group_bounds(rows, reason, group)
                bar = self.memo[2]
                self.memo[1][key] = (bar is not None and got is not None and got[1] < bar and not corrects_only(rows, reason))
            return self.memo[1][key]

    def say(self, reason, group, never):
        with self.lock:
            self.load()
            return summary([[r[0], r[1], r[2], r[3], r[4]] for r in self.rows], reason, group, never)
