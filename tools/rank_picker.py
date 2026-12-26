"""Which units start, in what order: the queue by rank, the GPU-fill reads and the walk that starts them.

Moved whole out of tools/edition_queue.py (its size limit), where `_RankPicker` is one of the bases of
_Dispatch. The class is unchanged: it reads edition_queue's module-level names (listed below for
the linter only), and edition_queue binds it to its own globals with class_rebind.rebind, so a
name patched on edition_queue is the one these methods see, as when they stood in that file.
This module imports nothing from edition_queue at run time.
"""
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the names the methods below look up in edition_queue's globals (class_rebind)
    from edition_queue import (
        CLASS_YIELD, CORRECTS_HELD, IDLE_WALK, LOCAL_POOLS, PENDING, VLM_RECHECK, again_first, ask_yield_key,
        asks_nothing, batch_mates, collections, cpu_gate_reader, cpu_only_unit, desktop_room, fa, fills_gpu,
        fresh_turns, functools, game_scans, gpu_fill, idle_gate_reader, is_fix_reread, itertools, key_of,
        laptop_hold, ledger_retry, load_gated, local_cpu, log, low_yield_cap, mem_gate, mem_gate_reader,
        needs_vlm, never_read_unit, newest_first, newest_first_papers, non_times_unit, os, other_reason_waits,
        overrun_hold, overrun_key, read_waits, reads_class, rels_by_paper, share_local, slot_of,
        solution_unit, stale_rescan, time, transient_oserror, unit_code_key, vlm_feed_ahead, vlm_feed_reads,
        vlm_feed_scans, vlm_feed_target, vlm_fill_asks, vlm_reader, vlm_up, warm_first, warmed_forward,
    )


class _RankPicker:
    """Which units start, in what order: the queue by rank, the urgent ones first, the GPU-fill reads, and
    the walk that starts what the slots and gates leave room for."""

    #: Whether the last look found the VLM down (vlm_waits).
    vlm_off = False
    #: Of the reads vlm_deferred counts, those held for the spool's cap (the VLM is up and answering; its ask list is full).
    cap_deferred = 0
    #: feed_scans' state (a pass's): the pages never-read reads wait on, the never-read slots they may fill (None: the scan
    #: share holds every scan), the feeder and other scans running, the scan share; set_caps' count of running scout units.
    feeders, feeder_cap, feeders_live, plain_live, scan_base, scout_live = frozenset(), None, 0, 0, 0, 0
    waited, waited_live = frozenset(), 0

    def vlm_waits(self, u):
        """Whether read `u` waits for the VLM: it needs it (needs_vlm,
        or it ended deferred for it) and it is down."""
        if u["kind"] == "read" and key_of(u) in self.full_wait and key_of(u) not in self.spool_wait:
            # Ended deferred for a full spool with no ask spooled (any paper, needs_vlm or not): its
            # OCR would be redone for nothing. A read with spooled asks is in spool_wait and never held here.
            if key_of(u) not in self.full_free:
                self.full_held.add(key_of(u))
                return True  # not again until the spool has room for it
            self.full_wait.pop(key_of(u), None)
        if u["kind"] != "read" or not (key_of(u) in self.vlm_held or needs_vlm(u)):
            return False
        if self.spool_cap_hit and key_of(u) not in self.spool_wait and key_of(u) not in self.full_wait and not solution_unit(u) \
                and not asks_nothing(u):
            # The spool is at its cap: a fresh read that may ask would OCR its pages (~25 CPU-s),
            # be refused ("VLM spool full") and start again once held, churning while the drainer
            # works. It waits here, free, until the spool is below its cap. A read that asks nothing (asks_nothing: answers only, or
            # its reason's last reads asked nothing new) has no ask to refuse, and the VLM-down branch below lets it start too:
            # 12-16, the reason that filed most per job-hour (31 new in 4 h, 7 asks in 54 reads) stood held with the rest.
            self.full_held.add(key_of(u))
            self.cap_held.add(key_of(u))
            return True
        if key_of(u) in self.spool_wait:
            if any(vlm_reader.pending(k) for k in self.spool_wait[key_of(u)]):
                return True
            del self.spool_wait[key_of(u)]  # answered: its asks hit the cache now
            # ... and it starts at once: the backoff spares OCR redone for asks still unanswered, and
            # 10-24 held reads whose asks an idle drainer answered in seconds for 120 s+ (the GPU at 0%).
            self.defer_until.pop(key_of(u), None)
        elif self.defer_until.get(key_of(u), 0) > time.monotonic():
            return True  # deferred again and again for its asks: backed off (DEFER_BACKOFF)
        if not self.vlm_now:
            self.vlm_now.append(time.monotonic() - self.vlm_lost_at[0] >= VLM_RECHECK and vlm_up())
            self.vlm_off = not self.vlm_now[0]
            if self.vlm_now[0] and (self.vlm_held or self.vlm_wet):
                log(f"VLM back: {len(self.vlm_held)} read(s) deferred for it start again"
                    + (f", {len(self.vlm_wet)} kind(s) of read held for its asks" if self.vlm_wet else ""))
                self.vlm_held.clear()
                self.vlm_wet.clear()
            if self.vlm_now[0]:
                self.vlm_logged[0] = None
        # A paper and reason whose read ended deferred for the VLM while it was down are held with it, even though their
        # last reads asked nothing new (asks_nothing): 12-09, 40 such reads did 30-700 s of OCR each, met the VLM held
        # by a chat model and were thrown away. Cleared with vlm_held when the VLM is back.
        return not self.vlm_now[0] and (key_of(u) in self.vlm_held or ask_yield_key(u) in self.vlm_wet or not asks_nothing(u))

    def load_queue(self):
        self.vlm_deferred = self.cap_deferred = 0
        # The whole-corpus re-reads (fa.BLANKET) wait until nothing more
        # urgent is left to start, in any pool: new and fixed work first
        # (a read waiting for the VLM holds none back).
        lists = (self.first, self.fresh_scans, self.fresh_reads, self.scans, self.reads, self.fetches)
        sig = tuple((id(l), len(l)) for l in lists)
        warm = warm_first.warmed()  # one stat a pass; the queue is laid out again when the set changes
        sig += (warm_first.version(),)
        import local_mirror
        sig += (local_mirror.version(),)
        self.times_papers = newest_first_papers()
        if self.queue_memo[0] != sig:
            scans_q, reads_q = fresh_turns(self.fresh_scans, self.scans), warmed_forward(fresh_turns(self.fresh_reads, self.reads), warm)
            scans_q, reads_q = local_mirror.ready_only(scans_q), local_mirror.ready_only(reads_q)
            q = local_mirror.ready_only(self.first) + scans_q + reads_q + local_mirror.ready_only(self.fetches)
            self.qkeys, self.qslots, self.last_of = [key_of(u) for u in q], [slot_of(u) for u in q], {}
            for i, sl in enumerate(self.qslots):
                self.last_of[sl] = i
            body = scans_q + reads_q
            cands = [(u, key_of(u), slot_of(u)) for u in body
                     if (u["rank"] < fa.BLANKET or newest_first(u)) and self.pools.get(slot_of(u))]
            first_at = {}  # each urgent candidate's key: its first index in cands
            for i, (_, k, _) in enumerate(cands):
                first_at.setdefault(k, i)
            read_cands = [(v, key_of(v)) for v in reads_q if slot_of(v) == "read"]
            self.queue_memo[:] = [sig, q, self.qkeys, self.qslots, self.last_of, cands,
                             read_cands, lists,  # lists held: no id reused
                             frozenset(first_at), first_at,
                             # A whole-corpus re-read (fa.BLANKET) waits behind the Listener's due reads anyway, so it
                             # is not "other work due": 10-24 five held FT/Guardian --reread units kept the pool at 8
                             # of 24 slots while it, in turn, held them (load 8, one File in 25 min).
                             frozenset(k for u, k, sl in zip(q, self.qkeys, self.qslots) if sl != "listener" and not sl.startswith("fetch ")
                                       and (u["rank"] < fa.BLANKET or newest_first(u))),
                             frozenset(k for k, sl in zip(self.qkeys, self.qslots) if sl == "listener"),
                             {k: u.get("reason") for u, k, sl in zip(q, self.qkeys, self.qslots) if sl in ("read", "scan")
                              and u["paper"] in self.times_papers and not is_fix_reread(u) and reads_class(u) != "fix"
                              and not stale_rescan(u)},
                             # The reads that can supply missing answers (gpu_fill's `prefer`), in the queue's order.
                             [(v, k) for v, k in read_cands if solution_unit(v)]]
        (_, self.queue, self.qkeys, self.qslots, self.last_of, self.urgent_cands, self.read_cands, _, self.urgent_keys, self.urgent_first,
         self.other_keys, self.listener_keys, self.times_reasons, self.supply_cands) = self.queue_memo

    def find_urgent(self):
        # Whether an untried urgent unit is not waiting for the VLM. The untried keys come from one set
        # difference (stored hashes, C speed), not a key built and looked up per candidate each pass
        # (~half the loop's CPU while all are tried); the walk then starts at the first untried one, so
        # vlm_waits is asked of the same units in the same order as a walk of them all.
        untried_urgent = self.urgent_keys - self.tried
        self.urgent = bool(untried_urgent) and any(
            k not in self.tried and not self.vlm_waits(u)
            for u, k, _ in itertools.islice(self.urgent_cands, min(map(self.urgent_first.__getitem__, untried_urgent)), None))

    def start_reads(self):
        # A pass with no free slot starts nothing; and once a gate holds
        # one unit back it holds every later one (begun_now only grows), so
        # the gates are read at most once a unit begun, not once a unit due.
        self.mem_read, self.cpu_read = {}, {}
        # Each ledger read once a pass, not once a queued scan: a scan unit
        # checks its row again before it scans (scan_unit's "current").
        self.stands = {}
        self.gone_spent = 0.0  # the seconds read_gone has spent this pass (GONE_PASS_SECS)
        self.stand_keys, self.cache_s = {}, os.fspath(self.cache)  # current_keys by paper, a pass's; the cache's str, not a Path to fspath each ask


    def stood(self, u):
        paper = fa.FILERS[u["paper"]]
        if u["paper"] not in self.stands:
            self.stands[u["paper"]] = ledger_retry(fa.standing, paper, self.cache)
        return fa.scan_stands(paper, u["rel"], self.cache_s, self.stands[u["paper"]], self.stand_keys, u.get("reason") in fa.HOST_REASONS)

    def stage_reads(self):
        self.scanning_by = rels_by_paper(self.scanning)  # kept in step as scans begin below

        # Whether a read waits on a scan; a partial, not a closure: no Python frame of its own.
        self.waits = functools.partial(read_waits, scanning=self.scanning_by, unscanned=self.unscanned,
                                  rescanned=rels_by_paper(self.rescanned))

    def begin_pick(self):
        # A fresh scan is never held for a backlog's reads (fed).
        self.firsts = {key_of(u) for u in self.first + self.fresh_scans}
        self.ready = []
        self.heads = {}  # rank: the scans the next full read pool at that rank needs, or None (not full)

        self.walked = self.may_start() and any(v > 0 for v in self.free.values())

    def ready_reads(self):
        # 10-30: a read whose reason is at its cap is not ready: the walk skips it while a scan waits, so
        # counting it held every scan back as "fed" for reads that could not start (load 8 on 28 threads).
        # 12-10: the same for every other gate the walk applies (gate_refuses: the fix share, the non-Times cap, the
        # slot reserve, the cpu-only cap): 12,791 never-read reads planned, 73 ready, and the fix rereads the share
        # refused ("units refused by fix share (37384)") still made a full pool that held every stale scan the
        # never-read Telegraph pages wait on (710 of 769 of the 1960s ones, none started since 12-09).
        return [v for v, k in self.read_cands if k not in self.tried and k not in self.busy and not self.waits(v) and not self.vlm_waits(v)
                and not self.gate_refuses(v)]

    def fed(self, u):
        """Whether scan `u` only feeds a backlog: the next full read pool
        of ready reads ranked as it or more urgent, in the queue's order,
        are there and none needs it. Then its desktop CPU (scans run above
        reads there) is the reads' instead. Worked out once a pass per
        rank: a pass asks it of every queued scan (~12k)."""
        if self.vlm_full:
            return False  # reads cannot start (vlm-bound), so no scan is held for their CPU
        if u.get("scout"):
            return False  # the sample page waiting on it decides which pages are read next (first_reads)
        if self.feeder_scan(u):
            return False  # never-read work while the never-read slots outnumber the ready reads (feed_scans)
        if u.get("fix"):
            # Paul 11-14: "Things you're fixing should be at the front of the queue". A fix scan (a kept fix
            # reread's "needs", only_evidence) is never held for the ready reads' CPU: rank 2, it was "fed" by
            # the pool of ready reads while rank-1 never-scanned scans (no full pool of reads) started, so 4,019
            # fix scans (37 SIDES_HEADED rereads) waited for hours.
            return False
        if not self.ready:
            self.ready.append(self.ready_reads())
        if u["rank"] not in self.heads:
            nxt = [v for v in self.ready[0] if v["rank"] <= u["rank"]][:self.pools["read"]]
            self.heads[u["rank"]] = ({(v["paper"], r) for v in nxt for r in v["needs"]}
                                if len(nxt) >= self.pools["read"] else None)
        needed = self.heads[u["rank"]]
        return needed is not None and (u["paper"], u["rel"]) not in needed

    def fill_scan(self, u):
        """The queued scan read `u` waits on (its own, not yet done), or None."""
        if (u["paper"], u["rel"]) not in self.unscanned:
            return None
        if self.scan_of_rel[0] is not self.scan_keys[2]:
            self.scan_of_rel[:] = [self.scan_keys[2], {(s["paper"], s["rel"]): s for us in self.scan_keys[2] for s in us}]
        return self.scan_of_rel[1].get((u["paper"], u["rel"]))

    def rereads_room(self):
        """The free read slots left once the solution reads ready to start (supply_cands: not tried, running, waiting on a scan
        or held for the VLM) have each one: how many fill picks that are rereads supplying no missing answers may start now
        (gpu_fill's rereads_room). Worked out once a pass, counting no further than the slots."""
        slots = min(self.free.get("read", 0), max(0, self.ceiling_left))
        return slots - self.solutions_ready(slots)

    def feed_gpu(self):
        # An idle GPU is a bug: with the VLM stage short of asks, other papers' never-read reads (which
        # ask the VLM) go ahead of the CT_NEWEST_FIRST papers' OCR-only rereads (gpu_fill).
        fills_running = sum(1 for _, (v, _at) in self.units_running() if fills_gpu(v))
        self.fill = gpu_fill(self.read_cands, self.tried, self.busy, self.waits, self.vlm_waits, len(self.queued), self.vlm_full or self.spool_cap_hit,
                        fills_running,
                        # Paul 10-21: "you should also be letting things through which use gpu so it doesn't sit
                        # idle". Fills run up to CT_VLM_FEED_READS at once (each spends minutes on OCR before
                        # its first ask), never past the free read slots; Times work still starts first.
                        min(vlm_feed_reads(), fills_running + self.free.get("read", 0)),
                        self.fill_scan, self.scanning,
                        # Paul 10-23: no fill read ready, GPU 0%: the scans they wait on start, a few at once.
                        min(vlm_feed_scans(), max(1, mem_gate.unit_ceiling() // 3)),
                        vlm_feed_ahead(), vlm_fill_asks(), self.supply_cands, self.rereads_room()
                        ) if (self.free.get("read", 0) > 0 and self.may_start() and not self.yielding and not self.starved) else []
        self.fill_keys = {key_of(u) for u in self.fill}
        fill_scans = sum(1 for u in self.fill if u["kind"] == "scan")
        if fill_scans and self.free.get("scan", 0) < fill_scans and self.ceiling_left > 0:
            # The scan share held scans for reads, but no fill read can start until these end.
            self.free["scan"] = min(fill_scans, self.ceiling_left)
            if fill_scans != self.fill_scan_logged[0]:
                log(f"vlm feed: no VLM-asking read ready ({len(self.queued)} asks spooled, target {vlm_feed_target()}); "
                    f"{fill_scans} scan(s) they wait on start ahead of the queue")
        self.fill_scan_logged[0] = fill_scans

    def pool_before_fills(self):
        """Work out fed()'s pool now when fills start ahead of the queue. After set_caps: ready_reads asks this pass's gates
        (12-10 05:27: asked before the first set_caps, no never_live yet, and the queue died on its start)."""
        if self.fill and self.free.get("scan", 0) > 0 and not self.vlm_full:
            # The fill reads start ahead of the queue: the pool fed() asks about is the one before they begin,
            # else a scan no read waits on is "not fed" the moment they take the last read slot and starts
            # ahead of them (the queue lists scans first).
            self.ready.append(self.ready_reads())

    def fill_bypass(self, u):
        """Whether unit `u` passes the reason cap: its reason's measured yield is at least the never-read class's
        (fill_may_pass_cap; once a pass per reason), or it is a gpu_fill pick of a reason not measured yet. The cap
        keeps one slow reason from taking every slot; a reason that files more per unit-hour than the rest is what
        the slots are for. 12-03 17:00-23:00 UTC: Jumbo pages took 35 of 71 unit-hours at ~1.2 new files each while
        the dailies' 'never read' (3.4-5.7) sat at its cap of 3-5: the slots its cap left empty then let every
        capped reason through (reason_cap_idle), the Jumbo pages first."""
        fill = key_of(u) in self.fill_keys
        if not fill and u["kind"] != "read":
            return False
        if u["kind"] == "read" and getattr(self, "fix_live", 0) < getattr(self, "fix_quota", 0) and warm_first.is_warmed(u):
            return True  # a warmed page (its words are cached here) is not held by its reason's cap while the fix share has a slot
        reason = u.get("reason") or ""
        if (reason, fill) not in self.fill_pass:
            self.fill_pass[reason, fill] = CLASS_YIELD.passes_cap(reason, unmeasured=fill)
        return self.fill_pass[reason, fill]

    def others_wait(self, reason):
        if self.reason_cap_idle:
            return False  # the last pass left slots empty under the cap: nothing else could start
        if reason not in self.reason_other:
            self.reason_other[reason] = other_reason_waits(
                reason, zip(self.queue, self.qkeys, self.qslots), self.tried, self.free,
                self.gate_refuses)
        return self.reason_other[reason]

    def gate_refuses(self, v):
        """Whether another gate of the walk would refuse unit `v` now, whatever its reason: the non-Times cap,
        the fix share, the VLM-fill slot reserve, the cpu-only cap, or its own reason's cap. The per-reason cap
        holds a reason back only for other work that can START. 12-03 13:05 UTC: 2 of 8 slots ran the 13,534
        'never read' units (cap 2) while the only other units queued were Times fix rereads the fix share
        refused (and Gale-fetch ones at their own cap): the cap counted them as waiting work, the fix share
        held them, and 4 slots stayed empty for an hour. A held-back class that cannot start holds nothing."""
        if self.trial_pass(v):
            return False
        if self.non_times_gate(v):
            return True
        if self.scout_held(v):
            return True
        if not self.pool_slot(v) and self.fix_held(v):
            return True
        if self.reserve_held(v):
            return True
        if (self.cpu_cap is not None and self.cpu_live >= self.cpu_cap and cpu_only_unit(v) and key_of(v) not in self.fill_keys
                and not self.feeder_scan(v) and not (self.listener_wide and slot_of(v) == "listener")):
            return True
        if (self.reason_cap and v.get("reason") and not self.fill_bypass(v)
                and self.reason_live.get(v["reason"], 0) >= self.cap_for(v["reason"])):
            return True
        return False

    def fix_due(self):
        """{reason: fix rereads queued} (the queue as last made, once for each queue): the reasons fix_split shares the fix
        slots among. A solution read and a reread that corrects answers are no part of the fix share (fix_held), nor is a
        whole-corpus re-read behind more urgent work."""
        if self.fix_due_memo[0] is not self.queue:
            mine = {key_of(u): u.get("reason") or "" for u in self.queue
                    if u["kind"] == "read" and reads_class(u) == "fix" and (u.get("reason") or "") not in CORRECTS_HELD
                    and (u["rank"] < fa.BLANKET or newest_first(u)) and not solution_unit(u)}
            self.fix_due_memo[:] = [self.queue, collections.Counter(mine.values()), mine]
        # Not the reads this run began (tried: running, finished or deferred ones stay in the queue until the next plan): 12-16, 4 of 7 slots
        # stood awarded to a reason of 27 queued reads that had none left to start, and the reasons behind it were awarded none.
        left = collections.Counter(self.fix_due_memo[1])
        for k in self.tried:
            if k in self.fix_due_memo[2]:
                left[self.fix_due_memo[2][k]] -= 1
        for reason, n in self.fix_live_by.items():  # the running ones count toward what a reason may hold
            left[reason] += n if reason in self.fix_due_memo[1] else 0
        self.fix_left = +left
        return self.fix_left

    def new_reads_wait(self):
        """Whether a never-read (not fix) read is queued, untried and with room in its pool (computed once a
        pass). The non-Times cap does not count: it gives way to never-read reads once the fix rereads hold
        their share (start loop), so counting it here kept the share from ever capping (12-02: times_due
        stayed true on ~100 non-fix Times units, 6 of 8 slots ground Times fix rereads while 11,000
        never-read Telegraph reads got 2)."""
        if self.reads_wait is None:
            self.reads_wait = any(
                reads_class(v) == "new" and k not in self.tried and k not in self.busy and self.free.get(slot, 0) > 0
                and (v["rank"] < fa.BLANKET or newest_first(v))
                for v, k, slot in zip(self.queue, self.qkeys, self.qslots))
        return self.reads_wait

    def never_read_waits(self):
        """Whether a never-read read (NEW_WORK) is queued, untried and with room in its pool (computed once a pass)."""
        if self.never_waits is None:
            self.never_waits = any(
                never_read_unit(v) and k not in self.tried and k not in self.busy and self.free.get(slot, 0) > 0
                and (v["rank"] < fa.BLANKET or newest_first(v))
                for v, k, slot in zip(self.queue, self.qkeys, self.qslots))
        return self.never_waits

    def idle_key(self, gates, relax=None):
        """What a walk of the queue (~12k units) that begins nothing
        depends on: the plan, the units running and tried, the gates it
        read (`gates`: the (mem, cpu, idle) readings by their arguments),
        and the IDLE_WALK slot of time (a ledger another process moved,
        the VLM back, a desktop session aged out: noticed within
        IDLE_WALK seconds)."""
        return (self.planned, self.plan_done, self.fresh_at, len(self.queue), len(self.first), len(self.tried), len(self.scanned), len(self.scan_failed),
                sum(self.losses.values()), len(self.vlm_held), len(self.spool_wait), len(self.full_wait), self.spool_cap_hit, self.vlm_full, tuple(self.running), tuple(self.adopted), tuple(sorted(self.free.items())),
                len(self.stopped), self.urgent, tuple(self.fill_keys), bool(self.starved), bool(self.yielding), self.desk_mem, len(self.opened), len(self.closed),
                int(time.monotonic() // IDLE_WALK), self.idle_relax if relax is None else relax, warm_first.version(), gates)

    def gates_again(self, gates):
        """The gates the last idle walk read, read again with the same
        arguments: once each, as that walk did."""
        mem, cpu, idle = gates
        return (tuple((k, mem_gate.room(k[0], mem_gate_reader, unit=k[1])) for k, _ in mem),
                tuple((k, mem_gate.cpu_room(k, cpu_gate_reader)) for k, _ in cpu),
                tuple((k, mem_gate.idle_room(k, idle_gate_reader)) for k, _ in idle))

    def skip_idle_walk(self):
        # A pass the last idle one's state and gates stand for would begin
        # nothing again: its outcome stands, the walk is skipped. The state
        # is compared first: the gates are read only when it matches.
        self.skip_walk = (self.walked and self.idle_walk[0] is not None and self.idle_key(self.idle_walk[0][-1]) == self.idle_walk[0]
                     and self.gates_again(self.idle_walk[0][-1]) == self.idle_walk[0][-1])
        if self.skip_walk:
            self.held_back, self.desk_held, self.cpu_held, self.idle_held, self.vlm_deferred, self.cap_deferred = self.idle_walk[1]

    def cap_for(self, reason):
        """The most units of `reason` at once while other work waits: low_yield_cap of what its yield earns."""
        caps = self.yield_caps  # worked out once a pass
        if reason not in caps:
            caps[reason] = CLASS_YIELD.cap_of(reason, self.reason_cap)
        return low_yield_cap(reason, caps[reason], self.vlm_busy())

    def walk(self):
        # The walk ends past the last unit of any pool with a free slot: no later unit can start.
        reach = max((self.last_of.get(sl, -1) for sl, v in self.free.items() if v > 0), default=-1)
        may_start, free, tried = self.may_start, self.free, self.tried  # the walk's hot lines (same objects all pass)
        order = (itertools.chain(((v, key_of(v), slot_of(v)) for v in self.fill), zip(self.queue, self.qkeys, self.qslots))
                 if reach >= 0 and not self.skip_walk else ())
        if reach >= 0 and not self.skip_walk and all(free.get(sl, 0) > 0 and self.last_of.get(sl, -1) >= 0 for sl in LOCAL_POOLS):
            order = share_local(list(order), {sl: self.pools[sl] - free[sl] for sl in LOCAL_POOLS}, tried)
        # Pages whose hints wait go first, in slots of their own (hint_picks); their places in the queue stand as they were.
        hints = self.hint_picks() if reach >= 0 and not self.skip_walk else []
        hint_begun = set()  # begun from `hints` this walk: a unit still being briefed (PENDING) is not asked again below
        for i, (u, ukey, uslot) in enumerate(itertools.chain(hints, order), -len(self.fill) - len(hints)):
            hint = i < -len(self.fill)
            if (hint and self.hint_free <= 0) or (hints and ukey in hint_begun):
                continue
            if u is None:
                continue
            if i > reach or self.media.held():
                break  # (the media share noted down this pass: nothing more starts until it answers)
            if not may_start() or free[uslot] <= 0 or ukey in tried:
                continue
            if self.overruns and overrun_key(u) in self.overruns:
                wait = overrun_hold(self.overruns[overrun_key(u)], time.time(), code=unit_code_key(u))
                if wait > 0:
                    # Not this run: `tried` also keeps it out of the VLM feed's picks (gpu_fill).
                    self.tried.add(ukey)
                    log(f"overrun hold: {u['kind']} {u['rel']} was killed at its limit {self.overruns[overrun_key(u)][0]} time(s); "
                        f"not started again for {wait / 3600:.1f} h ({u.get('reason') or 'no reason'})")
                    continue
            if laptop_hold.held(u):  # on the laptop's list (tools/laptop_ocr.py): not started here until the hold's expiry
                self.tried.add(ukey)
                continue
            trial = self.trial_pass(u)  # a trial read passes the class caps below (the memory, load and VLM gates still hold it)
            passes = trial or hint  # ... as does a read in the slots for pages whose hints wait
            if not passes and self.non_times_gate(u):
                # Times first: the slots left are for its scans and reads. A never-read read of another paper
                # passes once the fix rereads (the Times' included) hold the share their yield earns: the
                # slots past that share are the never-read reads', whichever paper. A fix reread of another paper
                # passes while the share has room and holds it not (fix_share_open): the share is measured by yield.
                self.non_times_capped = True
                self.gate_hits["non-Times cap"] = self.gate_hits.get("non-Times cap", 0) + 1
                continue
            if self.scout_held(u):
                self.gate_hits["scout cap"] = self.gate_hits.get("scout cap", 0) + 1
                continue
            if self.scan_share_held(u, ukey):
                self.gate_hits["scan share"] = self.gate_hits.get("scan share", 0) + 1
                continue
            if self.scan_unyielding(u) and ukey not in self.fill_keys and ukey not in self.firsts:
                # Its paper-decade's scans bring fewer new files per unit-hour than the rereads waiting (12-04:
                # long FT scans found no puzzle while reads waited); one scan keeps measuring it.
                self.gate_hits["scan yield"] = self.gate_hits.get("scan yield", 0) + 1
                continue
            own = passes or self.pool_slot(u)  # ... and one in the Listener pool's own slots passes the fix-reason caps
            # (Fill picks too: a GPU-fill fix reread starts only inside the share, or as the one exploring read.)
            if not own and self.fix_held(u):
                self.fix_capped_n += 1  # the fix rereads hold their share of slots by yield; never-read reads start
                self.gate_hits["fix share"] = self.gate_hits.get("fix share", 0) + 1
                continue
            if not own and self.slot_owed(u):
                self.gate_hits["fix slots owed"] = self.gate_hits.get("fix slots owed", 0) + 1
                continue
            if not passes and not uslot.startswith("fetch ") and self.reserve_held(u):
                self.reserve_hit = True  # the last slots are for reads that ask the VLM
                self.gate_hits["slot reserve"] = self.gate_hits.get("slot reserve", 0) + 1
                continue
            if (not passes and self.cpu_cap is not None and self.cpu_live >= self.cpu_cap and cpu_only_unit(u) and ukey not in self.fill_keys
                    and not self.feeder_scan(u) and not (self.listener_wide and uslot == "listener")):  # no VLM-asking read is due to keep slots for
                self.cpu_capped = True  # the GPU is underfed: the rest of the ceiling is for reads that ask the VLM
                self.gate_hits["cpu-only cap"] = self.gate_hits.get("cpu-only cap", 0) + 1
                continue
            if (not own and self.reason_cap and u["kind"] != "fetch" and u.get("reason") and not solution_unit(u) and not again_first(u) and not self.fill_bypass(u)
                    and self.reason_live.get(u["reason"], 0) >= self.cap_for(u["reason"]) and self.others_wait(u["reason"])):
                self.reason_capped.append((self.reason_live.get(u["reason"], 0), u["reason"]))
                self.gate_hits["reason cap"] = self.gate_hits.get("reason cap", 0) + 1
                continue  # waits (not dropped): other work starts first
            if self.urgent and u["kind"] != "fetch" and u["rank"] >= fa.BLANKET and not newest_first(u):
                continue
            # Held before its ledger row is checked: stood() stats the
            # edition's files, and a held scan is asked again every pass.
            if u["kind"] == "scan" and ukey not in self.firsts and ukey not in self.fill_keys and self.fed(u) and not newest_first(u):
                continue
            try:
                stands_now = u["kind"] == "scan" and u["paper"] in fa.FILERS and self.stood(u)
            except OSError as e:  # its ledger or files on the media share, which did not answer (10-20, 10-23)
                if transient_oserror(e):
                    continue  # 11-16: EAGAIN on the CIFS ledger outlasted its retries: skip this unit this pass, not the queue
                if not self.media.down(e):
                    raise
                break
            if stands_now:
                # Scanned since the plan was made (a kept plan, a read, another queue): its reads may go on.
                self.tried.add(ukey)
                self.scanned.add((u["paper"], u["rel"]))
                continue
            if u["kind"] == "read" and self.waits(u):
                if (u["paper"], u["rel"]) in self.unscanned and (u["paper"], u["rel"]) in self.scan_failed:
                    self.tried.add(ukey)
                continue
            if u["kind"] == "read" and not hint and self.read_gone(u):
                # Read or rescanned since the plan: no fix reason is due of its row now, so its process would only say "not due".
                self.tried.add(ukey)
                log(f"read {u['rel']}: no fix reason is due of its row now, not started ({(u.get('reason') or '')[:60]})")
                continue
            # A game stops the VLM: no read starts (nor a scan its desktop deferred) while it yields;
            # scans and fetches go on (CPU work).
            # Nor does a scan during a game beyond CT_GAME_SCAN_WORKERS running (the rest are shed).
            if self.starved or self.yielding:
                self.gate_hits["burn/desktop yield"] = self.gate_hits.get("burn/desktop yield", 0) + 1
            if self.starved or (self.yielding and (u["kind"] == "read" or ukey in self.yield_held
                                         or (u["kind"] == "scan" and (not self.yield_opt_in or (self.game and self.live_scans >= game_scans()))))):
                continue
            if self.vlm_waits(u):
                counted = ukey not in self.spool_wait and ukey not in self.full_wait and ukey not in self.defer_until  # a read for the drainer is no "VLM down"
                self.vlm_deferred += counted
                self.cap_deferred += counted and ukey in self.cap_held  # ... nor one held for the spool's cap: the VLM answers
                continue
            if self.vlm_full and u["kind"] == "read":
                self.gate_hits["vlm-bound"] = self.gate_hits.get("vlm-bound", 0) + 1
                continue
            if self.costs is None:
                self.costs = mem_gate.unit_costs({pid: slot_of(v) for pid, (v, _) in self.units_running()})
            cost = self.costs.get(uslot, mem_gate.UNIT)
            if not self.held_back and (self.charged, cost) not in self.mem_read:
                self.mem_read[self.charged, cost] = mem_gate.room(self.charged, mem_gate_reader, unit=cost)
            if self.held_back or not self.mem_read[self.charged, cost]:
                self.held_back = True
                self.gate_hits["memory"] = self.gate_hits.get("memory", 0) + 1
                continue
            if not load_gated(u):
                if self.desk_held or not desktop_room(self.desk_mem, self.opened, self.closed):
                    self.desk_held = True
                    continue
            if load_gated(u):
                if not self.cpu_held and self.begun_now not in self.cpu_read:
                    self.cpu_read[self.begun_now] = mem_gate.cpu_room(self.begun_now, cpu_gate_reader)
                if self.cpu_held or not self.cpu_read[self.begun_now]:
                    self.cpu_held = True
                    self.gate_hits["cpu load"] = self.gate_hits.get("cpu load", 0) + 1
                    continue
            local = local_cpu(u)
            if local:
                if not self.idle_held and self.local_now not in self.idle_read:
                    self.idle_read[self.local_now] = mem_gate.idle_room(self.local_now, idle_gate_reader)
                if self.idle_held or not self.idle_read[self.local_now]:
                    self.idle_held = True
                    self.gate_hits["idle cores"] = self.gate_hits.get("idle cores", 0) + 1
                    continue
            # Answers-linked rereads of one item go in one process: the setup is ~all of their cost.
            # (An edition of a batch that ended deferred is read alone from then on: one needing the VLM's
            # asks would end its whole batch again, the other editions unread.)
            began = self.start(u, [] if hint or ukey in self.unbatched else batch_mates(
                u, self.read_cands, self.tried, self.busy | self.unbatched,
                lambda v: not self.waits(v) and not self.vlm_waits(v) and key_of(v) not in self.firsts))
            if not began and began is not PENDING:
                self.unscanned.add((u["paper"], u["rel"]))
                continue
            if hint:
                self.hint_free -= 1
                hint_begun.add(ukey)
                if began is not PENDING:
                    log(f"hint slot: started {u['rel']}, its page blocks a puzzle's hints")
            if ukey in self.fill_keys:
                log(f"vlm feed: start {ukey[0]} {ukey[1]} {ukey[2]} ({u.get('reason') or 'rank ' + str(u['rank'])}; "
                    f"{len(self.queued)} asks spooled, target {vlm_feed_target()})")
            # A unit whose brief is being made holds its slot and its gates' charges as if begun.
            self.local_now += local
            self.begun_now += 1
            self.live_scans += u["kind"] == "scan"
            self.cpu_live += cpu_only_unit(u)
            self.non_times_live += non_times_unit(u, self.times_papers)
            if trial:
                self.trial_live[u["trial"]] += 1
                self.trial_seen.pop(u["trial"], None)
            if u["kind"] == "read":
                warm_first.note_started(u)  # a warmed page leaves the warmed set once its read starts
            self.fix_live += reads_class(u) == "fix" and not trial
            if reads_class(u) == "fix" and not trial:
                self.fix_live_by[u.get("reason") or ""] += 1
            self.never_live += never_read_unit(u) and not trial
            self.corrections_live += self.corrections_only(u) and not trial
            self.scout_live += bool(u.get("scout"))
            if u["kind"] == "scan":
                self.waited_live += (u["paper"], u["rel"]) in self.waited
                if self.feeder_scan(u):
                    self.feeders_live += 1
                else:
                    self.plain_live += 1
            # A fix reason's first (measuring) reads take one slot past the share together: count each one
            # begun in this walk, else every new reason in one walk got its own (12-02: four 1930s Gale
            # Times first reads started in one walk at 23:58 UTC while the share held 1 slot).
            self.fix_exploring += reads_class(u) == "fix" and not trial and not CLASS_YIELD.first_reads_done(u)
            if self.reason_cap and u["kind"] != "fetch" and u.get("reason"):
                self.reason_live[u["reason"]] = self.reason_live.get(u["reason"], 0) + 1
            self.charged += cost
            if began is not PENDING and not load_gated(u):
                self.opened.append(time.time())
            self.free[uslot] -= 1
            if not uslot.startswith("fetch "):
                self.ceiling_left -= 1
                if self.ceiling_left <= 0:
                    self.free.update({sl: 0 for sl in self.free if not sl.startswith("fetch ")})
            if self.free[uslot] <= 0:
                reach = max((self.last_of.get(sl, -1) for sl, v in self.free.items() if v > 0), default=-1)
            if began is PENDING:
                continue
            if u["kind"] == "scan":
                self.scanning.add((u["paper"], u["rel"]))
                self.scanning_by.setdefault(u["paper"], set()).add(u["rel"])

    def remember_idle_walk(self):
        if self.walked and not self.skip_walk and not self.begun_now:
            self.idle_walk[:] = [self.idle_key((tuple(sorted(self.mem_read.items())), tuple(sorted(self.cpu_read.items())),
                                      tuple(sorted(self.idle_read.items()))), self.idle_walked),
                            (self.held_back, self.desk_held, self.cpu_held, self.idle_held, self.vlm_deferred, self.cap_deferred)]
        elif not self.skip_walk:
            self.idle_walk[:] = [None, None]
