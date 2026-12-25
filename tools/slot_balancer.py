"""How many units may start a pass: the unit ceiling, the caps and the CPU / RAM / VLM gates.

Moved whole out of tools/edition_queue.py (its size limit), where `_SlotBalancer` is one of the bases of
_Dispatch. The class is unchanged: it reads edition_queue's module-level names (listed below for
the linter only), and edition_queue binds it to its own globals with class_rebind.rebind, so a
name patched on edition_queue is the one these methods see, as when they stood in that file.
This module imports nothing from edition_queue at run time.
"""
from typing import TYPE_CHECKING

import hint_slot  # noqa: F401 - hint_picks imports it: loaded with the queue, so a change to it reloads the queue

if TYPE_CHECKING:  # the names the methods below look up in edition_queue's globals (class_rebind)
    from edition_queue import (
        CLASS_PRIOR_RATE, CLASS_YIELD, CORRECTION_SLOTS, CORRECTS_HELD, DESKTOP_FLOOR_MB, DESKTOP_SESSION_MB,
        GONE_PASS_SECS, LISTENER_BESIDE_TIMES, NEW_WORK, NON_TIMES_BESIDE_TIMES, TRIALS, UNIT_VALUE, _REDO,
        again_first, burn_gate_reader, collections, correcting_unit, corrections_held, cpu_only_unit,
        desktop_free, desktop_sessions, desktop_yielding, fa, feeding_scans, first_read_pages,
        first_read_work, fix_capped, fix_reread_gone, fix_share_open, fix_total, fix_yields_to_solutions,
        idle_gate_reader, idle_relax_level, is_fix_reread, itertools, key_of, ledger_retry, listener_free, local_cpu, log,
        mem_gate, mem_gate_reader, needs_vlm, never_read_floor, never_read_floor_held, never_read_unit,
        newest_first, newest_first_papers, non_times_held, non_times_unit, os, owed_reason, reads_class,
        reason_cap_for, reason_trials, registered_texts, scan_band_key, scan_queue, scan_share, scan_widen_room,
        serving_scan, slot_of, solution_unit, startable_fills, time, times_scan_room, times_scans_pending,
        times_startable, trial_stamps, vlm_drainer, vlm_feed_target, vlm_reader, vlm_spool_max,
        vlm_waiting_cap, warm_first,
    )


class _SlotBalancer:
    """How many units may start this pass: the unit ceiling, the per-reason, CPU-only and non-Times
    caps, and the CPU / RAM / VLM gates, each logged once as it binds."""

    #: hint_picks' (queue, marks, marked units) of its last look, and how many of its own slots are free.
    hint_memo, hint_free = (None, None, ()), 0

    def drainer_early(self):
        # A fresh image (a re-exec, a new slice) makes its first plan before the dispatch loop starts,
        # minutes on a loaded host, while the units it adopted spool asks: 10-29 01:14-01:19 nothing
        # drained, and with a push every ~5 min the drainer was down most of the hour. So the drainer
        # starts as soon as anything is spooled, until the loop's own check runs (or an hour passes).
        end = time.monotonic() + 3600
        while not self.drainer_looped.is_set() and not self.drainer and time.monotonic() < end:
            if vlm_reader.spooled():
                vlm_drainer(self.drainer_stop, self.drainer)
                return
            self.drainer_looped.wait(5)

    def count_slots(self):
        self.busy = {key_of(u) for _, (u, _) in self.units_running()}
        # A read of an edition read before, waiting only on a new scan, starts
        # after the plan that follows its scans: the scan may leave it not due.
        self.rescanned = {(p, r) for (k, p, r), t in self.finished.items() if k == "scan" and t > (self.planned or 0)}
        # A read waits on the scans it needs while they run, and on its own
        # edition's planned scan until that ends done (a scan that failed or
        # was killed leaves the read for the next run); a days-after scan
        # still queued behind a full scan pool stands as last scanned.
        self.scanning = {(p, r) for k, p, r in self.busy if k == "scan"}
        # The (paper, rel) of every queued scan, made again only when one of
        # its lists is replaced or grows (~25k units, a pass a second).
        scan_lists = tuple((id(us), len(us)) for us in (self.fresh_scans, self.scans, self.first))
        if self.scan_keys[0] != scan_lists:
            self.scan_keys[:] = [scan_lists, frozenset((u["paper"], u["rel"]) for u in self.fresh_scans + self.scans + self.first),
                            (self.fresh_scans, self.scans, self.first)]  # held, so no id is reused while keyed
        self.unscanned = set(self.scan_keys[1])
        self.unscanned -= self.scanned
        self.free = dict(self.pools)
        for _, (u, _) in self.units_running():
            self.free[slot_of(u)] = self.free.get(slot_of(u), 0) - 1
        # The unit-children ceiling (mem_gate.unit_ceiling) over every pool but the
        # fetches: the pools' widths stay, the slots left are zeroed once it is met.
        self.ceiling_left = mem_gate.unit_ceiling() - sum(1 for _, (u, _) in self.units_running() if u["kind"] != "fetch")
        if self.ceiling_left <= 0:
            self.free.update({sl: 0 for sl in self.free if not sl.startswith("fetch ")})
            if not self.ceiling_bound and any(self.pools[sl] for sl in self.pools if not sl.startswith("fetch ")):
                self.ceiling_bound = True
                log(f"unit ceiling: {mem_gate.unit_ceiling()} unit children running; no read or scan starts until one exits")
        else:
            self.ceiling_bound = False

    def gate_vlm(self):
        vlm_waiting = vlm_reader.waiting_now()
        self.queued = vlm_reader.spooled()
        self.drainer_looped.set()  # the early start (drainer_early) is done: this check is the drainer's now
        if self.queued and (not self.drainer or not all(t.is_alive() for t in self.drainer)):
            vlm_drainer(self.drainer_stop, self.drainer)
        stage = (len(self.queued), len(self.spool_wait))
        if stage != self.stage_seen[0] and (stage[0] or self.stage_seen[0]) and time.monotonic() - self.stage_seen[1] >= 30:
            self.stage_seen[:] = [stage, time.monotonic()]
            log(f"vlm stage: {stage[0]} asks spooled, {stage[1]} reads waiting")
        # With the spool on, a spooled read holds no RAM and no slot, so it never counts: the gate is the
        # spool's depth (CT_VLM_SPOOL_MAX) plus the OTHER processes blocked in an ask. The queue's own mark
        # (its drainer threads asking, slots()+PIPELINE) is not one: counting it held every read start
        # while the GPU drained, so the CPU idled. Spool off: the old cap on reads waiting in the VLM's lock.
        spool_on = os.environ.get(vlm_reader.SPOOL_ENV, "1") != "0"
        if spool_on and (vlm_reader._waiting_dir() / str(os.getpid())).exists():
            vlm_waiting -= 1
        if spool_on:
            # A full spool does not stop reads: one that needs an uncached ask then ends deferred
            # ("VLM spool full", vlm_reader.ask_png) and waits in full_wait; OCR-only reads go on.
            self.vlm_full = vlm_waiting >= vlm_waiting_cap()
        else:
            vlm_waiting += len(self.queued) * vlm_waiting_cap() // vlm_spool_max()  # a full spool counts as a full cap
            self.vlm_full = vlm_waiting >= vlm_waiting_cap()
        if self.vlm_full != self.vlm_bound:
            self.vlm_bound = self.vlm_full
            if self.vlm_full:
                log(f"vlm-bound: {vlm_waiting} reads wait for the VLM (CT_VLM_WAITING {vlm_waiting_cap()}), "
                    f"{len(self.queued)} asks spooled (CT_VLM_SPOOL_MAX {vlm_spool_max()}); no read starts until it drains")
        # CPU round 2 (11-14): 1,445 reads ended "deferred: VLM spool full" (~40 s of OCR each, redone later)
        # because the spool, a few asks under its cap when they started, was filled by the reads already
        # running (6,054 spooled-ask deferrals, a few asks each). A fresh read starts only with room for
        # the asks of half the reads in flight (at most a third of the cap); those in flight are not held.
        reading = sum(1 for _, (u, _) in self.units_running() if u["kind"] == "read" and needs_vlm(u))
        reserve = min(reading // 2, vlm_spool_max() // 3)
        self.spool_cap_hit = len(self.queued) + reserve >= vlm_spool_max()
        # Of the reads held for a full spool only as many as the spool has room for start this pass, oldest first:
        # all at once they would OCR their pages and defer again as it fills.
        self.full_free = list(self.full_wait)[:max(0, vlm_spool_max() - len(self.queued) - reserve)]

    def gate_host(self):
        self.begun_now = self.charged = 0
        self.costs = None  # unit_costs, measured at this pass's first start
        self.held_back = self.cpu_held = self.idle_held = False
        # local_cpu units begun this pass, a core each, and those begun within the idle window before it: the
        # measured idle figure averages IDLE_SPAN_S, so a unit started a pass ago has not yet shown as load there
        # (a second would start on the same idle core).
        now = time.monotonic()
        self.local_now = sum(1 for _, (v, began) in self.units_running()
                             if local_cpu(v) and now - began < mem_gate.IDLE_SPAN_S)
        self.idle_read = {}
        self.starved = mem_gate.burn_starved(burn_gate_reader)
        if self.starved and not self.burn_bound:
            log(f"{mem_gate.burn_line(self.starved)} ({len(self.running) + len(self.adopted)} running are left alone)")
        self.burn_bound = bool(self.starved)
        # While the desktop yields, its OCR would fall back to this host's
        # CPU: only fetches start until it is idle again.
        self.yielding = desktop_yielding()
        if self.yielding and not self.desktop_bound:
            log(f"desktop-bound: desktop yielding ({self.yielding}); only fetches start until it is idle "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        self.desktop_bound = bool(self.yielding)
        self.yield_stop(self.yielding)
        self.game = bool(self.yielding) and str(self.yielding).startswith("game")  # desktop_busy's "game: ..."
        self.freeze(self.game)
        self.live_scans = sum(1 for pid, (u, _) in self.units_running() if u["kind"] == "scan")
        self.yield_opt_in = bool(os.environ.get("CT_YIELD_HOSTS", "").split())  # scans go on during a game only then
        self.desk_mem = desktop_free() if not self.yielding else None
        self.opened[:] = [s for s in self.opened if s > time.time() - 3600]
        self.closed[:] = [c for c in self.closed if c[1] > time.time() - 3600]
        self.desk_held = False
        self.vlm_now = []  # whether the VLM answers, asked once a pass and only when a read needs it
        self.full_held = set()  # reads this pass held for a full spool (full_wait)
        self.cap_held = set()  # of those, the fresh reads held for the spool's cap (spool_cap_hit), not for a read's own deferral
        self.scan_rates, self.reread_now = {}, CLASS_PRIOR_RATE  # set_caps, once a pass


    def cap_listener(self):
        # Paul 10-24: the plan held only Listener reads (local OCR, no VLM) and its fixed pool ran 8 of the
        # 24 ceiling slots, 16 idle. While no other read or scan is due (queued untried) or running, the
        # Listener pool takes every ceiling slot left; once one is, it is back to LISTENER_WORKERS.
        other_due = bool(self.other_keys - self.tried) or any(
            slot_of(v) != "listener" and v["kind"] != "fetch" for _, (v, _) in self.units_running())
        widen = not other_due and bool(self.listener_keys - self.tried)
        if widen:
            self.free["listener"] = listener_free(self.free.get("listener", 0), other_due, self.ceiling_left)
        if widen != self.listener_wide and (widen or self.listener_wide):
            n_listener = sum(1 for _, (v, _) in self.units_running() if slot_of(v) == "listener")
            log(f"listener pool: widened to {n_listener + max(0, self.free['listener'])}, nothing else due "
                f"(unit ceiling {mem_gate.unit_ceiling()})" if widen else
                f"listener pool: back to {self.pools['listener']} (CT_LISTENER_WORKERS), "
                + ("other work due" if other_due else "no Listener read left"))
        self.listener_wide = widen
        # Times first (Paul 10-24): while its work is due or running, the Listener keeps at most
        # LISTENER_BESIDE_TIMES units.
        # 12-02: Times fix rereads (hard failed pages, ~0 writes) are not "Times work due": only its answer-fill
        # and never-read work holds the other papers to NON_TIMES_BESIDE_TIMES (fix rereads share by yield).
        # 12-04: nor is Times work that is running already or that its reason's cap holds: no slot kept for it fills.
        self.times_due = times_startable(self.times_reasons, self.tried | self.busy, self.reason_live, self.reason_cap)
        self.non_times_live = sum(1 for _, (v, _) in self.units_running() if non_times_unit(v, self.times_papers))
        self.non_times_capped = False
        if self.times_due:
            n_listener = sum(1 for _, (v, _) in self.units_running() if slot_of(v) == "listener")
            self.free["listener"] = max(0, min(self.free.get("listener", 0), LISTENER_BESIDE_TIMES - n_listener))

    def share_scans(self):
        # Reads feed the VLM and file puzzles; scans only find them. While a read is due the scans
        # keep to scan_share of the unit ceiling, so they cannot crowd the reads out of it.
        # Paul 10-21: "Read the remaining times puzzles before doing ft". While the CT_NEWEST_FIRST papers'
        # scans are pending, their reads wait on them (1,123 Times answer fills behind ~1,200 scans), so FT
        # reads, FT scans and the scan share took the slots: the scans those reads need take every slot
        # the ready Times reads will not, and FT fills only what is left, plus the few gpu_fill reads that
        # keep an otherwise idle VLM fed.
        named_now = newest_first_papers()
        tf_pending = times_scans_pending(self.scan_keys[2], self.tried, self.busy, self.scanned) if named_now else []
        tf_ready = sum(1 for u, k in self.read_cands if u["paper"] in named_now and k not in self.tried and k not in self.busy
                       and not self.waits(u)) if named_now else 0
        # (Nor while the VLM is down: no read that asks it starts, so slots kept for them stand empty. 12-05: a chat
        # room's model held the card and 4 of 8 slots idled.)
        reads_due = not self.vlm_full and not self.yielding and not self.vlm_off and (
            tf_ready > 0 or (not tf_pending and any(k not in self.tried and not self.waits(u) for u, k in self.read_cands)))
        ready_first = sum(1 for u, k in self.read_cands if (u.get("reason") == "never read" or (u["paper"], u["rel"]) in _REDO)
                          and k not in self.tried and k not in self.busy and not self.waits(u)) if reads_due else 0
        share = scan_share(mem_gate.unit_ceiling(), reads_due, CLASS_YIELD.scan_value(), CLASS_YIELD.reread_rate(), ready_first,
                           sum(1 for us in self.scan_keys[2] for u in us if serving_scan(u)
                               and key_of(u) not in self.tried and key_of(u) not in self.busy
                               and (u["paper"], u["rel"]) not in self.scanned) if reads_due else 0)
        self.feed_scans(share)
        if self.feeder_cap is not None and self.ceiling_left > 0 and self.may_start():
            # 12-10: scans held to 3 of 3 while ~14,000 never-read pages waited on scans (and scanned ones ran out): the
            # scans a never-read read waits on count as never-read work, up to the never-read slots no ready read fills.
            live = sum(1 for _, (v, _) in self.units_running() if v["kind"] == "scan")
            self.free["scan"] = max(0, min(feeding_scans(share, self.feeder_cap) - live, self.ceiling_left))
        elif self.free.get("scan", 0) > 0 and share is not None:
            live = sum(1 for _, (v, _) in self.units_running() if v["kind"] == "scan")
            if live + self.free["scan"] > share:
                self.free["scan"] = max(0, share - live)
                if not self.scan_held and self.free["scan"] == 0:
                    self.scan_held = True
                    log(f"scan held for reads: {live} scans running of {share} allowed while reads are due "
                        f"(unit ceiling {mem_gate.unit_ceiling()})")
        if tf_pending and not self.yielding and self.ceiling_left > 0 and self.may_start():
            room = times_scan_room(len(tf_pending), tf_ready, self.free.get("scan", 0), self.free.get("read", 0), self.ceiling_left)
            if room > self.free.get("scan", 0):
                self.free["scan"] = room
                if not self.times_first[0]:
                    self.times_first[0] = True
                    log(f"times first: {len(tf_pending)} Times/Gale scans pending for {tf_ready} ready reads and "
                        f"the reads waiting on them; scans may use {room} slots, FT fills only what is left")
        elif self.times_first[0] and not tf_pending:
            self.times_first[0] = False
        self.widen_scans(share, tf_pending)
        if self.free.get("scan", 0) > 0 or share is None:
            self.scan_held = False

    def feed_scans(self, share):
        """While fewer scanned never-read pages are ready than the never-read slots (never_read_floor, less the never-read
        reads running) could start, the scans those pages' reads wait on (self.feeders) may fill the empty ones
        (self.feeder_cap of them) instead of keeping to the scan share `share`; the other scans keep to the share. Run
        before set_caps: no gate that needs its state is asked here."""
        self.feeders, self.feeder_cap, self.feeders_live, self.plain_live, self.scan_base = frozenset(), None, 0, 0, share or 0
        self.waited, self.waited_live = frozenset(), 0
        if share is None:
            return
        # Every scan a never-read read waits on counts as never-read work against the solution reads (fix_held); only the
        # best ones' scans pass the share. 12-11: every such page passed it, so later pages' scans took the slots.
        self.waited = frozenset(first_read_pages(u for u, k in self.read_cands if k not in self.tried and k not in self.busy))
        self.waited_live = sum(1 for _, (v, _) in self.units_running()
                               if v["kind"] == "scan" and (v["paper"], v["rel"]) in self.waited)
        never_live = sum(1 for _, (v, _) in self.units_running() if never_read_unit(v))
        room = never_read_floor(mem_gate.unit_ceiling()) - never_live
        # Only the best `room` never-read reads count (first_reads.arrange's order): a scanned page of a group that files
        # nothing is no reason to leave the better group's pages unscanned (12-10: 0 Telegraph 1960s scans started while
        # Sunday Times 1930s-50s pages, 0 of 19 new, were ready).
        best = list(itertools.islice((u for u, k in self.read_cands if never_read_unit(u) and k not in self.tried
                                 and k not in self.busy), max(room, 0)))
        ready = sum(1 for u in best if not self.waits(u))
        if ready >= room:
            return
        self.feeders = frozenset(first_read_pages(u for u in best if self.waits(u)))
        self.feeder_cap = room - ready
        for _, (v, _) in self.units_running():
            if v["kind"] == "scan":
                if (v["paper"], v["rel"]) in self.feeders:
                    self.feeders_live += 1
                else:
                    self.plain_live += 1

    def feeder_scan(self, v):
        """Whether `v` is a scan feed_scans lets use the never-read slots (a never-read read waits on it)."""
        return self.feeder_cap is not None and v["kind"] == "scan" and (v["paper"], v["rel"]) in self.feeders

    def scan_share_held(self, v, key):
        """Whether the split scan share refuses scan `v` (key_of): while feed_scans runs, the feeders keep to the never-read
        slots left or the scan share, whichever is more, and the other scans to the share (a Times scan or a fill's scan has its own room)."""
        if self.feeder_cap is None or v["kind"] != "scan" or key in self.fill_keys or newest_first(v):
            return False
        if self.feeder_scan(v):
            # 12-11: feeders kept to their cap even below the share, so with one never-read slot left one scan ran of the
            # 5 the share allows, and FT 1960s reads (38% new) ran while Independent 1990s pages (85%) stood unscanned.
            return self.feeders_live >= self.feeder_cap and self.feeders_live + self.plain_live >= self.scan_base
        return self.plain_live >= self.scan_base

    def scout_held(self, v):
        """Whether `v` is a scout unit (first_reads.arrange's scouts and the scans they wait on) while another runs: one
        scout unit at a time, read or scan (set_caps counts them)."""
        return bool(v.get("scout")) and self.scout_live >= 1

    def widen_scans(self, share, tf_pending):
        # 11-06: the plan held only Telegraph (never scanned + never read); every read waits on its own scan, the
        # scan pool (6) ran full at ~190 s a scan, so reads started ~2/min and the unit count sat at 13-18 of 24
        # with the CPU and VLM idle. While no read is ready (all wait on scans) and the pool is full, scans take
        # the ceiling slots left, up to scan_wide_max(); the ceiling, RAM and CPU gates still apply to each start.
        live = sum(1 for _, (v, _) in self.units_running() if v["kind"] == "scan")
        if (share is not None or tf_pending or self.times_due or self.yielding or self.vlm_full
                or self.free.get("scan", 0) > 0 or self.ceiling_left <= 0 or not self.may_start()):
            widen = False
        else:
            cands = [(v, k) for v, k in self.read_cands if k not in self.tried and k not in self.busy]
            ready = sum(1 for v, _ in cands if not self.waits(v))
            widen = ready == 0 and any(self.waits(v) for v, _ in cands)
        if widen:
            self.free["scan"] = scan_widen_room(live, self.pools["scan"], self.ceiling_left)
        if (widen and self.free.get("scan", 0) > 0) != self.scan_wide:
            self.scan_wide = not self.scan_wide
            log(f"scan pool: widened to {live + self.free.get('scan', 0)} (pool {self.pools['scan']}), every read waits on a scan "
                f"(unit ceiling {mem_gate.unit_ceiling()})" if self.scan_wide else
                f"scan pool: back to {self.pools['scan']}, reads are ready or nothing waits on a scan")

    def vlm_busy(self):
        """Whether the VLM has a backlog: asks spooled at or over the feed target (low_yield_cap)."""
        return len(self.queued) >= vlm_feed_target()

    def count_reasons(self):
        # 10-29: one fix-reread reason (~100 untitled 1939 pages) took every unit slot with ~18 min of OCR each
        # and the VLM got no asks. While other reads wait, units of one reason run at most reason_cap at once.
        self.reason_cap = reason_cap_for(mem_gate.unit_ceiling())
        self.yield_caps = {}
        self.fill_pass = {}  # (reason, is a gpu_fill pick) -> whether its reads pass the reason cap
        self.reason_live = {}
        if self.reason_cap:
            for _, (v, _at) in self.units_running():
                if v["kind"] != "fetch" and v.get("reason"):
                    self.reason_live[v["reason"]] = self.reason_live.get(v["reason"], 0) + 1


    def set_caps(self):
        # Paul 10-21: CPU-only units (answers-linked rereads, scans) filled the whole unit ceiling and the
        # GPU sat idle. While fills are wanted, that many ceiling slots (at most a third) are kept for them.
        self.reserve_hit = False
        self.solutions_ready_for = {}  # fix reason -> the solution reads ready to start that its reason waits for, counted when first asked this pass (fix_yields)
        self.outranked_memo = {}  # (solution reason, fix reason) -> whether the solution reason is measured to write less (solution_outranked), a pass's
        # While the GPU is underfed the CPU-only units (stale scans, answer-linked rereads) share at most a
        # third of the ceiling, so the rest goes to reads that ask the VLM.
        self.cpu_cap = mem_gate.unit_ceiling() // 3 if len(self.queued) < vlm_feed_target() and not self.vlm_off else None
        self.cpu_live = sum(1 for _, (v, _at) in self.units_running() if cpu_only_unit(v)) if self.cpu_cap is not None else 0
        self.cpu_capped = False
        self.reason_other = {}  # reason -> whether a unit of another reason is queued and untried
        # Fix rereads and never-read reads share the slots by measured writes per unit-hour (fix_quota).
        # A trial read (reason_trials) is no part of either class's count: it has its own share, a quarter of the ceiling at most.
        self.fix_live = sum(1 for _, (v, _at) in self.units_running() if reads_class(v) == "fix" and not v.get("trial"))
        self.never_floor = never_read_floor(mem_gate.unit_ceiling())
        self.never_live = sum(1 for _, (v, _at) in self.units_running() if never_read_unit(v) and not v.get("trial"))
        self.corrections_pay = {}  # reason -> whether its own fix rows write what never-read does (corrections_only), once a pass
        self.corrections_n = 0  # correcting reads the joint slot held in this pass's walk
        self.value_waits = {}
        self.corrections_live = sum(1 for _, (v, _at) in self.units_running() if self.corrections_only(v) and not v.get("trial"))
        self.trial_live = collections.Counter(v["trial"] for _, (v, _at) in self.units_running() if v.get("trial") and v.get("kind") == "read")
        self.trial_cap = reason_trials.trial_cap(mem_gate.unit_ceiling())
        self.trial_seen = {}  # reason -> its reads since landing, once a pass (trial_pass)
        self.trial_tally = TRIALS.get()
        self.scout_live = sum(1 for _, (v, _at) in self.units_running() if v.get("scout"))
        self.never_waits = None
        self.first_scans = None  # (paper, rel) of the pages queued never-read reads wait on (feeds_first_read), once a pass
        self.fix_exploring = sum(1 for _, (v, _at) in self.units_running()
                                 if reads_class(v) == "fix" and not v.get("trial") and not CLASS_YIELD.first_reads_done(v))
        self.fix_live_by = collections.Counter((v.get("reason") or "") for _, (v, _at) in self.units_running()
                                               if reads_class(v) == "fix" and not v.get("trial"))
        # The slots each due fix reason's own measured yield earns (fix_split), not the class's pooled rate: 12-13, the pooled
        # 4.66 against never-read 7.91 gave the whole class one slot while its best reasons wrote more than never-read.
        self.fix_split = CLASS_YIELD.split(self.fix_due(), mem_gate.unit_ceiling(), reason_cap_for(mem_gate.unit_ceiling()), self.fix_exploring)
        self.fix_quota = fix_total(self.fix_split)
        self.reason_rates = CLASS_YIELD.reason_rates()
        self.owed = owed_reason(self.fix_split.slots, self.fix_live_by, self.fix_left)
        self.owed_rate = self.reason_rates.get(self.owed, 0.0) if self.owed else 0.0
        self.scan_rates = {}  # paper-decade -> its scan_value, read once a pass (scan_better)
        self.reread_now = CLASS_YIELD.reread_rate()
        self.reads_wait = None
        self.fix_capped_n = 0
        self.reason_capped = []
        self.gate_hits = {}  # gate name -> units it refused in this pass's walk (log_idle_slots)
        # 12-03 13:35 UTC: the reserve counted VLM fills the fix share refuses (Times fix rereads), so 3 of 10
        # slots stayed held for reads that could not start while never-read pages waited. A fill counts toward
        # the reserve only if the fix share would let it start, as it counts only fills the non-Times cap lets.
        fills = [u for u in self.fill if not self.fix_held(u)]
        startable = startable_fills(fills, self.times_papers, self.times_due, self.non_times_live, NON_TIMES_BESIDE_TIMES)
        self.reserve = min(startable, max(1, mem_gate.unit_ceiling() // 3)) if startable else 0

    def scan_better(self, v):
        """Whether never-scanned scan `v` measures at least what the waiting rereads do (scan_pair_rate of its
        paper-decade against reread_rate); None when it is no such scan or nothing is measured yet."""
        key = scan_band_key(v)
        if key is None:
            return None
        if key not in self.scan_rates:
            self.scan_rates[key] = CLASS_YIELD.scan_value(key)
        got = self.scan_rates[key]
        return None if got is None else got[0] >= self.reread_now

    def non_times_gate(self, v):
        """Whether the non-Times cap refuses unit `v` now (the walk's gate); it gives way once a walk left slots empty.
        A never-scanned scan that measures at least the waiting rereads passes it, as a never-read read does,
        and first reads under their floor (12-08: the cap of 2 kept them from the slots never_read_floor held for them).
        A fix reread the fix share lets start passes too (fix_share_open): the share, not this cap, orders the fix rereads."""
        return (self.idle_relax < 1 and non_times_held(v, self.times_papers, self.times_due, self.non_times_live, NON_TIMES_BESIDE_TIMES)
                and not ((first_read_work(v) or self.feeds_first_read(v))
                         and (self.fix_live >= self.fix_quota or self.never_live < self.never_floor))
                and not self.scan_better(v)
                and not fix_share_open(v, self.fix_live, self.fix_quota, lambda: self.fix_held(v)))

    def feeds_first_read(self, v):
        """Whether `v` is a scan some queued, untried never-read read waits on (its own page or in its needs): first-read
        work as the read is, so the non-Times cap does not hold it while the read passes (first_read_pages; once a pass).
        12-10: 710 of 769 never-read Telegraph 1960s pages waited on a "scan stale" scan the cap held (Times work due,
        2 non-Times units running), while their reads, first-read work, would have passed."""
        if v.get("kind") != "scan":
            return False
        if self.first_scans is None:
            self.first_scans = first_read_pages(u for u, k in self.read_cands if k not in self.tried and k not in self.busy)
        return (v["paper"], v["rel"]) in self.first_scans

    def scan_unyielding(self, v):
        """Whether the scan-yield gate refuses never-scanned scan `v`: its paper-decade's scans measure below the
        waiting rereads and another scan runs already (one keeps measuring it). Not the Times papers' scans."""
        return (self.idle_relax < 1 and self.scan_better(v) is False and not newest_first(v)
                and any(w["kind"] == "scan" for _, (w, _) in self.units_running()))

    def trial_pass(self, v):
        """Whether read `v`, a page picked for its reason's trial (trial_forward, reason_trials: "trial"), starts past the class caps now
        (the non-Times cap, the fix share, the slot reserve, the cpu-only cap, the reason cap): the trial reads running are under a quarter of
        the unit ceiling, its reason's reads since landing and its running ones are under TRIAL_PAGES, and the slots the never-read pages'
        floor keeps are left (the test a solution read is held by). It does not yield to waiting solution reads as a fix reread does
        (fix_yields): with ~1,000 solution reads ready that yield never let a trial start; the quarter is the bound, and the solution
        reads keep the rest of the ceiling beside the never-read half."""
        reason = v.get("trial")
        if not reason or v.get("kind") != "read":
            return False
        if sum(self.trial_live.values()) >= self.trial_cap:
            return False
        if reason not in self.trial_seen:
            stamp = trial_stamps().get(reason)
            self.trial_seen[reason] = (reason_trials.TRIAL_PAGES if stamp is None or not reason_trials.on_trial(stamp, time.time()) else
                                       reason_trials.reads_since(reason, stamp, CLASS_YIELD.rows, self.trial_tally))
        if self.trial_seen[reason] + self.trial_live.get(reason, 0) >= reason_trials.TRIAL_PAGES:
            return False
        if never_read_floor_held(self.ceiling_left, self.never_live + self.waited_live, self.never_read_waits(), self.never_floor):
            return False
        return True

    def pool_slot(self, v):
        """Whether read `v` takes one of the Listener pool's own slots: the pool (Mephisto, Jumbo and TLS PDFs, Listener pages)
        has fewer than LISTENER_BESIDE_TIMES units running. The caps that order fix reasons (the fix share, the slots owed, the
        reason cap) do not hold such a read; the unit ceiling and the CPU, RAM and VLM gates do. 12-25: the pool's stamp rereads
        are "fix" reads of a reason measured at 0 new in 39 reads before the reader's fix, so the share gave it no slot and none
        of 2,498 due PDFs started in 1.7 h."""
        return (v.get("kind") == "read" and slot_of(v) == "listener"
                and sum(slot_of(w) == "listener" for _, (w, _) in self.units_running()) < LISTENER_BESIDE_TIMES)

    def hint_picks(self):
        """[(unit, key, slot)] of the reads that may start in the slots of their own for pages a request marks as blocking a
        puzzle's hints (hint_slot), self.hint_free of them now. They go first in the walk and pass the caps that order reads;
        the unit ceiling and the CPU, RAM and VLM gates hold them. Each is read whatever its row says ("force"). A marked
        edition the plan lacks gets a unit here, so a mark waits for no plan."""
        import local_mirror

        import hint_slot
        self.hint_free, marked = 0, hint_slot.marks()
        if not marked:
            return []

        def unread(v):
            paper = v["paper"]
            try:
                if paper not in self.stands:
                    self.stands[paper] = ledger_retry(fa.standing, fa.FILERS[paper], self.cache)
            except OSError:
                return False  # the ledger did not answer: asked again next pass
            row = self.stands[paper].get(v["rel"])
            return row is None or scan_queue.read_before(row, scan_queue.when(marked[v["rel"]]))

        running = sum(hint_slot.marked_read(v, marked, fa.FILERS) and unread(v) for _, (v, _at) in self.units_running())
        self.hint_free = hint_slot.slots(mem_gate.unit_ceiling()) - running
        if self.hint_free <= 0:
            return []
        if self.hint_memo[0] is not self.queue or self.hint_memo[1] is not marked:
            planned = {u["rel"] for u in self.first + self.fresh_reads + self.reads if u.get("kind") == "read"}
            made = [{"kind": "read", "paper": paper.key, "rel": rel, "reason": "annotation asked", "rank": 1, "needs": []}
                    for rel, paper in ((rel, fa.filer_of(rel)) for rel in marked if rel not in planned) if paper]
            units = [u for u in self.queue if hint_slot.marked_read(u, marked, fa.FILERS)] + local_mirror.ready_only(made)
            self.hint_memo = (self.queue, marked, units)
        return [({**u, "force": True}, key_of(u), slot_of(u)) for u in self.hint_memo[2]
                if key_of(u) not in self.tried and unread(u)]

    def fix_held(self, v):
        """Whether the fix share refuses unit `v` now (the walk's fix-share gate)."""
        if self.idle_relax >= 2 or v["kind"] != "read" or never_read_unit(v):
            return False
        # Whatever class the solution read is of: 12-11, 475 Canberra solution reads (classed "new") passed the floor, and ~10
        # never-read pages started in an hour.
        supplies = solution_unit(v)
        if reads_class(v) != "fix" and not supplies:
            return False
        if supplies or (v.get("reason") or "") in CORRECTS_HELD:
            # A solution read is no part of the fix share (it leads), but it leaves the last slot to the never-read pages.
            # Nor is a reread that corrects answers off a published solution (CORRECTS_HELD, the third tier): it stood
            # behind the share the solution reads themselves counted into (12-06 18:59: "5 fix rereads running of 4 slots").
            # The scans never-read reads wait on fill never-read slots too (feed_scans): else they and the floor both
            # take slots from the solution reads (12-10: none started while 16 such scans ran).
            return (never_read_floor_held(self.ceiling_left, self.never_live + self.waited_live, self.never_read_waits(), self.never_floor)
                    or (not supplies and self.value_held(v)) or self.corrections_capped(v))
        # A warmed page (warm_first: its recogniser words are cached here, good until the reading code moves) is not held by its
        # reason's share while the fix class has a slot left (fix_live < fix_quota): the solution reads (fix_yields) and the value hold
        # still come first, and the class's own quota stays.
        return self.fix_yields(v) or self.value_held(v) or (
            fix_capped(v, self.fix_split, self.fix_live_by.get(v.get("reason") or "", 0), self.fix_exploring, self.new_reads_wait())
            and not (self.fix_live < self.fix_quota and warm_first.is_warmed(v)))

    def slot_owed(self, v):
        """Whether the slot `v` would take is owed to a fix reason (owed_rate): `v` is an "again" read (again_first) of a reason measured to
        write less than the reason whose awarded slots (fix_split) stand unfilled with a read of it still to start. 12-16 18:50 on, 0 fix
        rereads ran of 5-8 slots while "again" reads of reasons writing 2-4 a unit-hour took every freed slot and the 2,800 reads of a
        reason writing 8 waited. Gives way as the other gates of RELAX_FIRST do: a walk that begins nothing frees it. Never-read reads, solution
        reads and unmeasured reasons are not held."""
        if self.idle_relax >= 1 or not self.owed or not again_first(v):
            return False
        mine = self.reason_rates.get(v.get("reason") or "")
        return mine is not None and mine < self.owed_rate

    def corrections_only(self, v):
        """Whether read `v` is a correcting one (correcting_unit) of a reason not measured to write what never-read does: a reason
        whose own fix rows write at least the never-read class's (fill_may_pass_cap) adds puzzles, it is no mere correction. Asked once
        a pass for each reason; one nothing is measured of counts as correcting."""
        if not correcting_unit(v):
            return False
        reason = v["reason"]
        if reason not in self.corrections_pay:
            self.corrections_pay[reason] = CLASS_YIELD.passes_cap(reason, unmeasured=False, cls="fix")
        return not self.corrections_pay[reason]

    def adds_puzzles_wait(self):
        """Whether work that can add a new puzzle is queued: a never-read or "again" read (never_read_waits), or a fix reason
        the share gives slots (fix_split: those that write what never-read does, and those not yet measured)."""
        return self.never_read_waits() or bool(self.fix_split.slots) or bool(self.fix_split.need)

    def corrections_capped(self, v):
        """Whether the correcting reads' joint slot (CORRECTION_SLOTS) is taken and `v` is one more (corrections_held)."""
        held = self.corrections_only(v) and corrections_held(self.corrections_live, self.adds_puzzles_wait())
        self.corrections_n += held
        return held

    def fix_yields(self, v):
        """Whether fix reread `v` waits for the solution reads ready to start (fix_yields_to_solutions); their count is worked out
        once a pass for each fix reason (set_caps) and counted no further than the unit ceiling. Not the solution reads of a reason
        measured to complete fewer new puzzles per unit-hour than `v`'s (solution_outranked): those no longer stand ahead of it."""
        if reads_class(v) != "fix":
            return False
        reason = v.get("reason") or ""
        if reason not in self.solutions_ready_for:
            self.solutions_ready_for[reason] = self.solutions_ready(max(1, mem_gate.unit_ceiling()), reason)
        return fix_yields_to_solutions(self.solutions_ready_for[reason], min(self.free.get("read", 0), max(0, self.ceiling_left)))

    def solutions_ready(self, limit, below=None):
        """How many solution reads (supply_cands: not tried, running, waiting on a scan or held for the VLM, nor gone: read_gone) could
        start now, counted no further than `limit`; with `below` (a fix reason), not those whose reason rates below it."""
        ready = 0
        for v, k in self.supply_cands:
            if ready >= limit:
                break
            if below is not None and self.outranked(v.get("reason") or "", below):
                continue
            if k not in self.tried and k not in self.busy and not self.waits(v) and not self.vlm_waits(v) and not self.read_gone(v):
                ready += 1
        return ready

    def outranked(self, reason, fix):
        """Whether solution reason `reason` is measured to write fewer new puzzles per unit-hour than fix reason `fix` (once a pass)."""
        if (reason, fix) not in self.outranked_memo:
            self.outranked_memo[reason, fix] = CLASS_YIELD.solution_outranked(reason, fix)
        return self.outranked_memo[reason, fix]

    def read_gone(self, u):
        """Whether fix reread `u`, planned earlier, finds nothing due of its edition's row now (fix_reread_gone), its scan standing: its
        process would start, load the ledger and end "not due" (12-16: ~15% of the heading rereads' starts). Asked of the units the
        walk would start and of those counted as ready, once each a pass; the cost is fa.fix_reason of one row, not a plan's."""
        if u["kind"] != "read" or u["paper"] not in fa.FILERS or not is_fix_reread(u) \
                or u.get("reason") not in registered_texts():
            return False  # (a reason due_reason gives before it asks fix_reason, as "answers linked late", is not the registry's to deny)
        try:
            row = self.stands[u["paper"]].get(u["rel"]) if self.stood(u) else None
        except OSError:
            return False  # the ledger or files did not answer: the walk's own check says so
        if row is None:
            return False  # its scan is to be made again (a rescan reason's read does that), or it has no row
        key = key_of(u)
        seen = self.gone_seen.get(key)
        if seen is None or seen[0] is not row:  # asked again only when its row is another (the ledger's fold keeps a row's identity)
            if self.gone_spent >= GONE_PASS_SECS:
                return False  # not asked this pass, nor kept: its process says "not due" at the cost of GONE_PASS_SECS, or the next pass asks
            began = time.monotonic()
            try:
                seen = self.gone_seen[key] = (row, fix_reread_gone(row))
            except Exception as e:  # fa.fix_reason shares a global with the brief threads: a raise leaves the unit to its process
                log(f"read {u['rel']}: still due not checked ({type(e).__name__}: {str(e)[:80]})")
                seen = self.gone_seen[key] = (row, False)
            self.gone_spent += time.monotonic() - began
            if self.gone_spent >= GONE_PASS_SECS:
                log(f"stale-plan checks: {self.gone_spent:.0f} s of this pass spent asking fa.fix_reason of rows read since the plan "
                    f"(a start that ends \"not due\" costs a slot ~{GONE_PASS_SECS:.0f} s); the rest of the pass starts and reaps, "
                    f"the rows not asked yet are left to their own process or the next pass")
        return seen[1]

    def reserve_held(self, v):
        """Whether the VLM-fill slot reserve refuses unit `v` now. It gives way once a walk left slots empty: the reads
        it kept them for could not start (12-05: 1-2 of 8 slots empty for 70 minutes, 37,448 units refused)."""
        return bool(self.idle_relax < 1 and self.reserve and self.ceiling_left <= self.reserve and key_of(v) not in self.fill_keys
                    and not solution_unit(v))

    def log_walk_bounds(self):
        if not self.skip_walk:
            if len(self.full_held) != self.spool_held[0] and (time.monotonic() - self.spool_held[1] >= 60 or len(self.full_held) // 10 != self.spool_held[0] // 10):
                self.spool_held[:] = [len(self.full_held), time.monotonic()]
                if self.full_held:
                    log(f"spool full: {len(self.full_held)} reads that ended deferred for it held until it is below its cap "
                        f"({len(self.queued)} asks spooled, CT_VLM_SPOOL_MAX {vlm_spool_max()}); reads with spooled asks go on")
            if self.reserve_hit and not self.reserve_bound:
                log(f"slot reserve: {self.reserve} of {mem_gate.unit_ceiling()} unit slots held for VLM-asking reads "
                    f"({len(self.queued)} asks spooled, target {vlm_feed_target()}); other starts wait")
            self.reserve_bound = self.reserve_hit
            if self.cpu_capped and not self.cpu_cap_bound:
                log(f"cpu-only cap: {self.cpu_live} stale scans/answer-linked rereads running of {self.cpu_cap} allowed "
                    f"while {len(self.queued)} asks spooled (target {vlm_feed_target()}); the rest wait for VLM-asking reads")
            self.cpu_cap_bound = self.cpu_capped
            if self.non_times_capped and not self.non_times_bound[0]:
                log(f"non-Times cap: {self.non_times_live} FT/other-paper scans and reads running of "
                    f"{NON_TIMES_BESIDE_TIMES} allowed (CT_NON_TIMES_BESIDE_TIMES) while Times work is due; "
                    f"the rest of the {mem_gate.unit_ceiling()} slots are for it")
            self.non_times_bound[0] = self.non_times_capped
            if self.fix_capped_n and not self.fix_cap_logged[0]:
                log(f"fix share: {self.fix_live} fix rereads running of {self.fix_quota} slots their reasons' yield earns "
                    f"({self.fix_split.explore} to measure {len(self.fix_split.need)} new reasons, {sum(self.fix_split.slots.values())} "
                    f"for {len(self.fix_split.slots)} reasons that write at least what never-read does, "
                    f"{CLASS_YIELD.rates()[1]:.2f} a unit-hour); never-read reads take the rest")
            self.fix_cap_logged[0] = bool(self.fix_capped_n)
            if self.corrections_n and not self.corrections_logged[0]:
                log(f"corrections: {self.corrections_live} rereads that only correct held puzzles running of {CORRECTION_SLOTS} slot for them all "
                    f"while work that adds new puzzles waits; the rest of the {mem_gate.unit_ceiling()} slots are for it")
            self.corrections_logged[0] = bool(self.corrections_n)
            waits = tuple(sorted(self.value_waits))
            if waits and waits != self.value_logged[0]:
                for reason, group in waits[:3]:
                    log(f"pays too little here: {self.value_waits[(reason, group)]} rereads of '{reason[:70]}' at {group} wait for never-read pages "
                        f"({UNIT_VALUE.say(reason, group, NEW_WORK)}); they start once a walk would leave slots empty")
            self.value_logged[0] = waits or None
            # Every reason held (not the first only: 12-03 'never read (Gale fetch)' hid 'never read' for an hour).
            reason_hit = tuple(sorted(set(self.reason_capped))) or None
            if reason_hit and reason_hit != self.reason_cap_logged[0]:
                for running, reason in reason_hit:
                    log(f"reason cap: {running} running of '{reason[:60]}' (cap {self.cap_for(reason)}); other work starts")
            self.reason_cap_logged[0] = reason_hit
            self.log_idle_slots()

    def log_idle_slots(self):
        """One line each time a walk leaves unit slots empty (ceiling slots left, no start this pass) while gates
        refused units, naming the gates and how many units each refused; again when the set of gates changes or
        every 10 minutes. Without it the once-per-change gate lines hid why 4 of 8 slots stayed empty."""
        # A reason cap holds a reason back only so OTHER work starts; a pass that left slots empty with the
        # cap among its refusals proves nothing else could start (some gate others_wait cannot see held it),
        # so the next pass lets the capped reason take the empty slots. 12-03: after gate_refuses landed, 4 of 8
        # slots still sat empty with 13,900 never-read units refused by the reason cap.
        # The same for the non-Times cap (Times work that cannot start keeps no slots) and then the fix share
        # (idle_relax_level); idle_walked is the level this walk ran at, which its idle_key must name.
        self.idle_walked = self.idle_relax
        self.idle_relax = idle_relax_level(self.idle_relax, self.begun_now, self.ceiling_left, self.gate_hits)
        self.reason_cap_idle = self.idle_relax >= 1
        if self.begun_now or self.ceiling_left <= 0 or not self.gate_hits:
            self.idle_slots_logged[0] = None
            return
        names = tuple(sorted(self.gate_hits))
        last = self.idle_slots_logged[0]
        if last is None or last[0] != names or time.monotonic() - last[1] >= 600:
            self.idle_slots_logged[0] = (names, time.monotonic())
            log(f"idle slots: {self.ceiling_left} of {mem_gate.unit_ceiling()} unit slots empty, nothing started this pass; "
                "units refused by " + ", ".join(f"{n} ({self.gate_hits[n]})" for n in names))

    def log_bounds(self):
        if self.held_back and not self.memory_bound:
            self.memory_bound = True
            log(f"memory-bound: {((mem_gate_reader or mem_gate.available)() or 0) >> 20} MB available, floor {mem_gate.FLOOR >> 20} MB, "
                f"memory pressure {mem_gate.pressure()} (max {mem_gate.psi_max()}), "
                f"{self.charged >> 20} MB charged to {self.begun_now} begun this pass; a unit costs "
                + ", ".join(f"{k} {v >> 20} MB" for k, v in sorted((self.costs or {}).items()))
                + f" (else {mem_gate.UNIT >> 20} MB); no unit starts until a later pass finds room "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        if self.desk_held and not self.desk_mem_bound:
            log(f"desktop-memory-bound: {self.desk_mem[1]} MB free there {time.time() - self.desk_mem[0]:.0f}s ago, "
                f"{desktop_sessions(self.desk_mem[0], self.opened, self.closed)} session(s) opened since and still open "
                f"at {DESKTOP_SESSION_MB} MB each, "
                f"floor {DESKTOP_FLOOR_MB} MB; only fetches start until it has room "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        self.desk_mem_bound = self.desk_held
        down = self.vlm_deferred - self.cap_deferred  # the reads that wait for the VLM itself
        if self.walked:
            self.vlm_pending[0] = down
        if down and (self.vlm_logged[0] is None or time.monotonic() - self.vlm_logged[0] >= 600):
            self.vlm_logged[:] = [time.monotonic(), down]
            log(f"VLM down ({vlm_reader.cause() or 'unreachable'}): {down} scans deferred; their reads start once it answers, "
                f"scans, fetches and reads that do not ask it go on ({len(self.running) + len(self.adopted)} running)")
        if self.cap_deferred and time.monotonic() - self.cap_logged >= 600:
            self.cap_logged = time.monotonic()
            log(f"VLM ask list full, the VLM is up: {self.cap_deferred} reads that may ask it wait until its {len(self.queued)} spooled asks "
                f"drain below the cap of {vlm_spool_max()}; reads that ask it nothing go on ({len(self.running) + len(self.adopted)} running)")
        if self.cpu_held and not self.cpu_bound:
            self.cpu_bound = True
            log(f"cpu-bound: load over {mem_gate.LOAD_PER_CORE:g} per core; only units the desktop reads start until it falls "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        if self.idle_held and not self.idle_bound:
            idle = (idle_gate_reader or mem_gate.idle_cores)()
            log(f"idle-bound: {idle if idle is None else round(idle, 1)} idle core(s), {self.local_now} local unit(s) "
                f"begun this pass; no unit that works on this host's CPU (local_cpu) starts until a core "
                f"is idle, those waiting on the desktop or the network go on "
                f"({sum(local_cpu(v) for _, (v, _) in self.units_running())} local running are left alone)")
        self.idle_bound = self.idle_held
