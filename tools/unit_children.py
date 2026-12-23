"""The units the dispatcher started (or took over): starting, reaping, limits, and the desktop yielding.

Moved whole out of tools/edition_queue.py (its size limit), where `_Children` is one of the bases of
_Dispatch. The class is unchanged: it reads edition_queue's module-level names (listed below for
the linter only), and edition_queue binds it to its own globals with class_rebind.rebind, so a
name patched on edition_queue is the one these methods see, as when they stood in that file.
This module imports nothing from edition_queue at run time.
"""
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the names the methods below look up in edition_queue's globals (class_rebind)
    from edition_queue import (
        ANSWERED_RESTARTS, BANDS, BRIEF_KEEP, BRIEF_WAIT, CLASS_YIELD, DEFER_BACKOFF, DEFER_BACKOFF_MAX,
        EXITS, FETCHERS, FIRST_READS_TALLY, GAME_DROP_EVERY, LISTENER_SECONDS, LOST_TRIES, MEDIA_TRIES,
        NEW_WORK, PENDING, Path, SCAN_FIRST, STOP_GRACE, UNIT_VALUE, alive, ask_yield_key, ask_yield_note,
        batch_kind, batch_mate_keys, batch_note, card_seconds, concurrent, fa, first_reads, game_scans, json,
        keep_defers, key_of, load_gated, log, mem_gate, mem_kind, needs_vlm, never_read_unit, note_again,
        note_reread, ocr_remote, os, overrun_key, overrun_note, overruns_load, overruns_save, plan_saved,
        prepare_shed, signal, solution_unit, spawn_unit, subprocess, sys, time, unit_argv, unit_code_key,
        unit_limit, vlm_reader, whole, yield_grace,
    )


class _Children:
    """The units this run started (or took over): starting, reaping, limits, and the desktop yielding."""

    def units_running(self):
        return list(self.running.items()) + list(self.adopted.items())

    def yield_stop(self, yielding):
        if not yielding:
            self.yield_held.clear()
        if not (yielding and os.environ.get("CT_YIELD_HOSTS", "").split()):
            self.yield_since[0] = self.yield_termed_at[0] = None
            self.yield_killed[0] = False
            return
        if str(yielding).startswith("desktop: not answering"):  # desktop_busy.NOT_ANSWERING
            # Unreachable, not busy: no new read starts (the gate), but running units are left to
            # finish or fail on their own, and no game timer starts.
            return
        now = time.monotonic()
        if self.yield_since[0] is None:
            self.yield_since[0] = now
            flag = os.environ.get("DURABLE_NOW")  # durable.sh commits what is filed now, before units stop
            if flag:
                try:
                    Path(flag).touch()
                except OSError:
                    pass
            log(f"yield: {yielding}; no read starts, the {len([1 for _, (u, _) in self.units_running() if u['kind'] == 'read'])} "
                f"running get {yield_grace()}s to finish, then are stopped and left until the PC is idle")
        if now - self.yield_since[0] < yield_grace():
            return
        fresh_pids = [pid for pid, (u, _) in self.units_running() if u["kind"] == "read" and pid not in self.yield_termed]
        if fresh_pids:
            if self.yield_termed_at[0] is None:
                self.yield_termed_at[0] = now
                log(f"yield: grace over, TERM to {len(fresh_pids)} unit(s), up to {STOP_GRACE}s")
            for pid in fresh_pids:
                self.yield_termed.add(pid)
                try:
                    os.killpg(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        if self.yield_termed_at[0] is not None and not self.yield_killed[0] and now - self.yield_termed_at[0] >= STOP_GRACE:
            self.yield_killed[0] = True
            for pid in list(self.yield_termed):
                if pid in self.running or pid in self.adopted:
                    try:
                        os.killpg(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def end_for_owner(self, n, why=""):
        """The owner is back at the desktop and Windows is short of RAM (mem_gate.CeilingController, away
        mode): TERM the `n` newest unit children (not fetches), KILL after STOP_GRACE. As in a game's yield,
        yield_termed makes reap count each one deferred, never a failure: it is left for the next plan and
        runs again once the ceiling has room. Returns how many were ended."""
        live = [(t0, pid, u) for pid, (u, t0) in self.units_running()
                if u["kind"] != "fetch" and pid not in self.yield_termed]
        pids = mem_gate.newest_units([(pid, t0) for t0, pid, _ in live], n)
        now = time.monotonic()
        for pid in pids:
            self.owner_shed[pid] = now
            self.yield_termed.add(pid)
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if pids:
            kinds = sorted({u["kind"] for _, pid, u in live if pid in pids})
            log(f"owner back: ended {len(pids)} {'/'.join(kinds)} unit(s) to give Windows its room ({why}); left for the next plan")
        return len(pids)

    def owner_escalate(self):
        """KILL the units end_for_owner TERMed that are still running STOP_GRACE later."""
        now = time.monotonic()
        for pid, at in list(self.owner_shed.items()):
            if pid not in self.running and pid not in self.adopted:
                del self.owner_shed[pid]
            elif now - at >= STOP_GRACE:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def drop_cache(self, now):
        cmd = os.environ.get("CT_GAME_DROP_CACHE", "").strip()
        if not cmd:
            return
        began, last = self.drop_at
        if last is None:
            if any(u["kind"] != "fetch" for _, (u, _) in self.units_running()) and now - began < 2 * STOP_GRACE + yield_grace():
                return
        elif now - last < GAME_DROP_EVERY:
            return
        self.drop_at[1] = now
        try:
            subprocess.Popen(["sh", "-c", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            log("game: dropping the VM's page cache so Windows gets the RAM back")
        except OSError as e:
            log(f"game: page-cache drop failed: {e}")

    def freeze(self, game):
        self.game_now[0] = game
        if not game:
            self.thaw()
            self.shed.clear()
            self.drop_at[:] = [None, None]
            return
        now = time.monotonic()
        if self.drop_at[0] is None:
            self.drop_at[0] = now
        live = sorted((t0, pid) for pid, (u, t0) in self.units_running() if u["kind"] == "scan" and pid not in self.shed)
        new = [pid for _, pid in live[game_scans():]]  # the oldest scans keep running
        for pid in new:
            self.shed[pid] = now
            self.yield_termed.add(pid)
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for pid, at in list(self.shed.items()):
            if pid not in self.running and pid not in self.adopted:
                del self.shed[pid]
            elif now - at >= STOP_GRACE:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        for b in self.beside:
            b.pause()
        if new:
            log(f"game: TERM to {len(new)} scan(s) beyond the {game_scans()} that may run on; they are left for after it")
        self.drop_cache(now)

    def thaw(self):
        """SIGCONT the stopped --beside filers, crediting them the time stopped."""
        for b in self.beside:
            b.resume()

    def brief_of(self, unit):
        """The prepare() result of read `unit`, made on a pool thread so the
        loop goes on reaping and starting others meanwhile: PENDING until it
        is made (asked again every pass), then the result, once."""
        key = key_of(unit)
        if key not in self.preparing:
            self.preparing[key] = (time.monotonic(), self.briefers.submit(lambda: prepare_shed(unit, self.cache, self.puzzles, self.reread)))
            concurrent.futures.wait([self.preparing[key][1]], timeout=BRIEF_WAIT)  # a quick one starts this pass
        if not self.preparing[key][1].done():
            return PENDING
        return self.preparing.pop(key)[1].result()

    def drop_stale_briefs(self):
        """Forget the briefs no pass asked for in BRIEF_KEEP seconds (a
        unit that left the plan), removing the file each made."""
        for key, (t, fut) in list(self.preparing.items()):
            if time.monotonic() - t >= BRIEF_KEEP and fut.done():
                del self.preparing[key]
                path = fut.result()
                if path and path is not SCAN_FIRST:
                    Path(path).unlink(missing_ok=True)

    def start(self, unit, mates=()):
        """Start `unit`; False when it is not started: a read whose own scan
        is stale or missing waits on a scan unit queued for it (first).
        PENDING while its brief is being made. `mates` (batch_mates): more
        answers-linked reads of its item read in the same process, whole
        (answers_only needs no desktop), each logged and tracked as a unit."""
        import local_mirror
        if local_mirror.waits(unit):
            return False  # its editions are not copied to this PC yet: not tried, nothing recorded
        mates = local_mirror.ready_only(mates)
        sys.stdout.flush()
        sys.stderr.flush()
        alone = self.losses.get(key_of(unit), 0) >= LOST_TRIES
        if mates and not alone:
            unit = {**unit, "batch": [v["rel"] for v in mates]}
        else:
            mates = ()
        argv = unit_argv(unit)
        if alone or mates or unit["kind"] != "read" or unit["paper"] not in fa.FILERS:
            made = None
        else:
            made = self.brief_of(unit)
            if made is PENDING:
                return PENDING
        if made == SCAN_FIRST and (unit["paper"], unit["rel"]) in self.scanned:
            made = whole(unit, "own scan stale or missing, scanned this run already")
        elif made == SCAN_FIRST:
            self.first.append({"kind": "scan", "paper": unit["paper"], "rel": unit["rel"], "rank": unit["rank"],
                          "reason": "its read's own scan is stale or missing"})
            return False
        env = {**os.environ, "CT_EDITION_UNIT": json.dumps({**self.spec, "unit": unit, "limit": self.limit_of(unit), **({"brief": made} if made else {})}),
               # setproctitle then keeps /proc/<pid>/environ (the title fits
               # in its argv), so the room tag the bridge's watchdog reads stays.
               "SPT_NOENV": "1"}
        if unit["kind"] == "read":
            # A read needing the VLM while it is down ends deferred, never read without it (vlm_reader.wanted).
            env[vlm_reader.DEFER_ENV] = "1"
            # ... and its ask the VLM has not answered is spooled for the drainer, not waited for (vlm_reader.SPOOL_ENV).
            if os.environ.get(vlm_reader.SPOOL_ENV, "1") != "0":
                env[vlm_reader.SPOOL_ENV] = "1"
        if alone:
            env["OCR_REMOTE"] = ""
        elif unit["kind"] != "fetch":
            # Its OCR is not moved onto this host while the desktop yields: it ends deferred, run again once idle.
            env[ocr_remote.DEFER] = "1"
        pid = spawn_unit(unit, argv, env)
        self.running[pid] = (unit, time.monotonic())
        self.tried.add(key_of(unit))
        if unit["kind"] == "read" and key_of(unit) not in self.card_mark:
            self.card_mark[key_of(unit)] = card_seconds(unit["rel"])  # its card seconds are what its edition takes from here to its end
        log(f"start {unit['kind']} {unit['rel']} ({unit['reason']}{': ' + unit['detail'] if unit.get('detail') else ''})"
            + (f" in a batch of {len(mates) + 1} ({batch_kind(unit)}: one setup, ~18 CPU-s saved a mate)" if mates else ""))
        for v in mates:
            self.tried.add(key_of(v))
            log(f"start {v['kind']} {v['rel']} ({v['reason']}) in the batch of {unit['rel']}")
        return True

    def ended(self, unit, t0):
        # Its desktop session has closed: desktop_room credits it back.
        if not load_gated(unit):
            now = time.time()
            self.closed.append((now - (time.monotonic() - t0), now))

    def reap(self):
        # A unit this process started before a re-exec is adopted and still its child.
        while self.running or self.adopted:
            try:
                pid, status, usage = os.wait4(-1, os.WNOHANG)
            except ChildProcessError:
                return
            if pid == 0:
                return
            if pid not in self.running and pid not in self.adopted:
                continue
            kind = mem_kind((self.running.get(pid) or self.adopted[pid])[0])
            if kind.split()[0] != "fetch":  # peak resident size (KiB on Linux), for the ceiling's step-up reserve
                mem_gate.record_peak(kind, usage.ru_maxrss if sys.platform == "darwin" else usage.ru_maxrss << 10)
            unit, t0 = self.running.pop(pid) if pid in self.running else self.adopted.pop(pid)
            self.ended(unit, t0)
            rc = os.waitstatus_to_exitcode(status)
            # A read that spooled an ask leaves a mark (vlm_reader.spooled_mark); gone with its process, whatever
            # its exit, so a reused pid never finds a stale one.
            spooled_marked = vlm_reader.spooled_mark(pid).exists()
            if spooled_marked:
                vlm_reader.spooled_mark(pid).unlink(missing_ok=True)
            if rc == -signal.SIGXCPU:  # the unit's own deadline (self_deadline): an overrun kill all the same
                log(f"{unit['kind']} {unit['rel']}{batch_note(unit)} ended itself past its deadline (SIGXCPU)")
                self.note_overrun(pid, unit)
            # TERMed or KILLed for a game (yield_stop): left for the next run, never a failure.
            parked = pid in self.yield_termed and rc in (-signal.SIGTERM, -signal.SIGKILL, 128 + signal.SIGTERM)
            self.yield_termed.discard(pid)
            if parked:
                self.tried.discard(key_of(unit))
                self.tried.difference_update(batch_mate_keys(unit))
                self.outcomes["deferred"] = self.outcomes.get("deferred", 0) + 1
                log(f"end {unit['kind']} {unit['rel']}{batch_note(unit)}: deferred (stopped for a game) in {time.monotonic() - t0:.0f}s")
                continue
            if rc == EXITS["lost"]:
                self.losses[key_of(unit)] = self.losses.get(key_of(unit), 0) + 1
            # The media share did not answer: deferred, and no unit starts until it does (media.hold).
            # One deferred for it MEDIA_TRIES times this run fails: that path's error, not an outage.
            media_retry = False
            if rc == EXITS["media"]:
                self.media_tries[key_of(unit)] = self.media_tries.get(key_of(unit), 0) + 1
                media_retry = self.media_tries[key_of(unit)] <= MEDIA_TRIES
                self.media.down()
            if rc == EXITS["vlm"]:
                if unit["kind"] == "read":
                    # Its job time is the cost of the read that finishes it: the yield rows (CLASS_YIELD, AGAIN_TALLY) charged a finishing run
                    # alone (12-16, 8 h: 2.9 of one reason's 4.3 job-hours were such runs), so a reason that took 2-4 times the time a
                    # never-read page does for the same puzzles read as paying. A read still waiting for its asks is charged to no one yet.
                    self.defer_secs[key_of(unit)] = self.defer_secs.get(key_of(unit), 0.0) + (time.monotonic() - t0)
                spooled_by = vlm_reader.spooled_by(pid)
                # 12-09: asks the drainer answered before the unit exited are no longer spooled_by it; the unit's mark
                # says it did spool (it was read as "the VLM is down": vlm_held, and every VLM start held 15 s).
                answered_end = spooled_marked and not spooled_by
                spooled_end = bool(spooled_by) or spooled_marked
                if unit["kind"] == "read":  # its new asks, kept across its deferred runs until it finishes (ask_yield_note)
                    self.new_asks[key_of(unit)] = self.new_asks.get(key_of(unit), 0) + (len(spooled_by) or int(answered_end))
                full_end = vlm_reader.full_mark(pid).exists()
                if full_end:
                    vlm_reader.full_mark(pid).unlink(missing_ok=True)
                    self.full_wait.pop(key_of(unit), None)
                    self.full_wait[key_of(unit)] = None  # started again once the spool has room for it
                if spooled_end or full_end:
                    n = self.defer_runs[key_of(unit)] = self.defer_runs.get(key_of(unit), 0) + 1
                    if n >= 2:
                        self.defer_until[key_of(unit)] = time.monotonic() + min(DEFER_BACKOFF_MAX, DEFER_BACKOFF * 2 ** (n - 2))
                    if self.defer_file:
                        keep_defers(self.defer_file, self.defer_runs, self.defer_until, self.defer_secs)
                if spooled_by:
                    self.spool_wait[key_of(unit)] = set(spooled_by)  # started again once the drainer has answered them
                    for k in batch_mate_keys(unit):  # a batch's editions share its pid's asks: none reread before they are answered
                        self.spool_wait[k] = set(spooled_by)
                    self.full_wait.pop(key_of(unit), None)  # its asks are spooled: the answers, not the cap, release it
                    self.answered_runs.pop(key_of(unit), None)
                elif answered_end and not full_end:
                    # Its asks are answered (cached): nothing to wait for, it starts at once (spool_wait with no
                    # pending ask). Not the VLM's loss: no vlm_held, no vlm_lost_at. A read that went on ending so
                    # without finishing falls back to the backoff above (defer_until).
                    n = self.answered_runs[key_of(unit)] = self.answered_runs.get(key_of(unit), 0) + 1
                    if n <= ANSWERED_RESTARTS:
                        self.spool_wait[key_of(unit)] = set()
                        for k in batch_mate_keys(unit):
                            self.spool_wait[k] = set()
                elif not full_end:
                    self.vlm_held.add(key_of(unit))
                    if unit["kind"] == "read" and needs_vlm(unit):
                        self.vlm_wet.add(ask_yield_key(unit))  # asked the VLM while it was down: its kind of read waits too (vlm_waits)
                    if not self.vlm_off:  # known down already: one more deferral must not put off the look for its return
                        self.vlm_lost_at[0] = time.monotonic()
            # 11-26: a read deferred for the VLM by an earlier run of the queue (defer_runs is kept across reloads,
            # new_asks is not) spooled its asks there; its finishing run here sees 0 and would mark its reason dry.
            asks_unseen = unit["kind"] == "read" and key_of(unit) in self.defer_runs and key_of(unit) not in self.new_asks
            carried = 0.0  # the job seconds of this read's earlier runs that ended deferred for the VLM (defer_secs), charged to its end
            if rc in (EXITS["deferred"], EXITS["lost"], EXITS["vlm"]) or media_retry:
                self.tried.discard(key_of(unit))  # started again once the desktop is idle, the VLM or the media share answers
                self.tried.difference_update(batch_mate_keys(unit))  # ... each batched edition on its own
                if unit.get("batch"):
                    self.unbatched.update(batch_mate_keys(unit))
                    self.unbatched.add(key_of(unit))
                if self.desktop_bound and unit["kind"] == "scan":
                    self.yield_held.add(key_of(unit))
            else:
                self.finished[key_of(unit)] = time.monotonic()
                for k in batch_mate_keys(unit):
                    self.finished[k] = self.finished[key_of(unit)]
                carried = self.defer_secs.pop(key_of(unit), 0.0)
                if self.defer_runs.pop(key_of(unit), None) is not None and self.defer_file:
                    self.defer_until.pop(key_of(unit), None)
                    keep_defers(self.defer_file, self.defer_runs, self.defer_until, self.defer_secs)
                self.defer_until.pop(key_of(unit), None)
                self.answered_runs.pop(key_of(unit), None)
            if unit["kind"] == "read" and rc not in (EXITS["deferred"], EXITS["lost"], EXITS["vlm"]) and not media_retry:
                asks = self.new_asks.pop(key_of(unit), 0)
                if rc == 0 and unit.get("reason") and needs_vlm(unit) and not asks_unseen:  # finished: the new asks of its whole read (the reason's window)
                    ask_yield_note(ask_yield_key(unit), asks)
            if unit["kind"] == "scan" and rc == 0:
                self.scanned.add((unit["paper"], unit["rel"]))
            elif unit["kind"] == "scan" and rc != EXITS["deferred"] and not media_retry:
                self.scan_failed.add((unit["paper"], unit["rel"]))
            what = {0: "done", 3: "busy (another unit has it)", 4: "held (a run holds the ledger)",
                    5: "failed, the source looks down", 6: "done, but throttled (429)",
                    7: "not started: the disk is full",
                    EXITS["media"]: "deferred (the media share is down)" if media_retry
                    else f"failed (the media share's error {MEDIA_TRIES + 1} times this run)",
                    EXITS["deferred"]: "deferred (the desktop is busy)",
                    EXITS["lost"]: "deferred (the desktop was lost)",
                    EXITS["vlm"]: "deferred (spooled)" if rc == EXITS["vlm"] and spooled_end
                    else "deferred: VLM spool full" if rc == EXITS["vlm"] and full_end else "deferred (the VLM is down)"}.get(rc, f"failed (rc={rc})")
            if rc == 0 and unit["kind"] in ("scan", "read"):
                card = self.card_taken(unit)
                wrote, new = BANDS.reaped_yield(unit, pid, UNIT_VALUE.priced(time.monotonic() - t0 + carried, card))
                note_reread(unit, wrote)  # a reread that left no tally wrote nothing
                # a first read that left no tally wrote nothing new; its seconds, and a never-scanned scan's, are its group's hours
                FIRST_READS_TALLY.note(unit, new, plan_saved.tally_identity(), UNIT_VALUE.priced(time.monotonic() - t0, card))
                self.value_noted(unit, new, time.monotonic() - t0 + carried, card)
            elif unit["kind"] in ("scan", "read"):
                BANDS.dropped(pid)
                if (unit["kind"] == "read" and not media_retry
                        and rc not in (EXITS["deferred"], EXITS["lost"], EXITS["vlm"], EXITS["media"])):
                    # A failed or killed read spent its unit time and wrote nothing: its class pays for it.
                    card = self.card_taken(unit)
                    CLASS_YIELD.note(unit, 0, UNIT_VALUE.priced(time.monotonic() - t0 + carried, card))
                    note_again(unit, 0, UNIT_VALUE.priced(time.monotonic() - t0 + carried, card))
                    self.value_noted(unit, 0, time.monotonic() - t0 + carried, card)
                    if rc not in (3, 4, 5, 7):  # not "busy", "held", "source down", "disk full": those say nothing of the page
                        FIRST_READS_TALLY.note(unit, 0, plan_saved.tally_identity(), UNIT_VALUE.priced(time.monotonic() - t0, card))
                elif not media_retry and rc not in (3, 4, 5, 7):
                    # A first read that ended deferred (its VLM asks spooled) or a scan that failed took job time and has no
                    # outcome to carry it: its group's hours (12-15: deferred runs were 24% of first reads' job-hours).
                    FIRST_READS_TALLY.cost(unit, time.monotonic() - t0, plan_saved.tally_identity())
            if unit["kind"] == "fetch":
                self.fetch_ended(unit, rc)
            self.outcomes[what.split(" ")[0]] = self.outcomes.get(what.split(" ")[0], 0) + 1
            log(f"end {unit['kind']} {unit['rel']}: {what} in {time.monotonic() - t0:.0f}s")
            for r in unit.get("batch") or ():
                log(f"end {unit['kind']} {r}: {what} in the batch of {unit['rel']}")

    def reap_adopted(self):
        for pid, (unit, t0) in list(self.adopted.items()):
            if not alive(pid):
                del self.adopted[pid]
                self.ended(unit, t0)
                if pid in self.yield_termed:  # stopped for a game: left for the next run
                    self.yield_termed.discard(pid)
                    self.tried.discard(key_of(unit))
                    self.tried.difference_update(batch_mate_keys(unit))
                    log(f"end {unit['kind']} {unit['rel']}{batch_note(unit)}: deferred (stopped for a game, taken over) in {time.monotonic() - t0:.0f}s")
                    continue
                self.finished[key_of(unit)] = time.monotonic()
                for k in batch_mate_keys(unit):
                    self.finished[k] = self.finished[key_of(unit)]
                if unit["kind"] in ("scan", "read"):
                    # Its exit code is not ours to read; its yield tally (if it left one) is, so units handed
                    # over at a reload (most long reads) count for their band, reason and class too.
                    card = self.card_taken(unit)
                    slot = time.monotonic() - t0 + self.defer_secs.pop(key_of(unit), 0.0)
                    got = BANDS.reaped_yield(unit, pid, UNIT_VALUE.priced(slot, card))
                    note_reread(unit, got[0])
                    FIRST_READS_TALLY.note(unit, got[1], plan_saved.tally_identity(), UNIT_VALUE.priced(time.monotonic() - t0, card))
                    self.value_noted(unit, got[1], slot, card)
                log(f"end {unit['kind']} {unit['rel']}: ended (taken over) in {time.monotonic() - t0:.0f}s")

    def card_taken(self, unit):
        """The card seconds read `unit`'s edition took since the read first started (card_mark), 0 for a scan."""
        if unit["kind"] != "read":
            return 0.0
        now = card_seconds(unit["rel"])
        return max(0.0, now - self.card_mark.pop(key_of(unit), now))

    def value_noted(self, unit, new, slot_s, card_s):
        """Take a finished read for its reason at its paper-decade (UNIT_VALUE), but for the reads that supply answers (solution_unit,
        a rate of their own that would lift every reason's prior) and the Listener's."""
        if unit["kind"] == "read" and unit.get("reason") and unit.get("paper") != "listener" and not solution_unit(unit):
            UNIT_VALUE.note(unit["reason"], first_reads.group_of(unit["rel"]), new, slot_s, card_s)

    def value_held(self, v):
        """Whether reread `v` waits for what its reason pays at its paper-decade (unit_value.held): measured, with the benefit of one
        standard error to a group with few reads, to write fewer new puzzles per slot-and-card second than never-read pages, while
        never-read pages wait. 12-17: the Down-clues reason held the corrections slot at 1.6 new a unit-hour, nearly all on Sunday Times
        pages of 1930-50s (card time 18 s an ask) that gave 11 in 9 slot-hours. It gives way as the other gates of RELAX_FIRST do."""
        if self.idle_relax >= 1 or v["kind"] != "read" or not v.get("reason") or never_read_unit(v) or not self.never_read_waits():
            return False
        group = first_reads.group_of(v["rel"])
        if not UNIT_VALUE.held(v["reason"], group, NEW_WORK):
            return False
        self.value_waits[(v["reason"], group)] = self.value_waits.get((v["reason"], group), 0) + 1
        return True

    def limit_of(self, unit):
        """Seconds `unit` may run before the queue kills it."""
        return (FETCHERS[unit["paper"]]["seconds"] if unit["kind"] == "fetch" else
                LISTENER_SECONDS if unit["paper"] == "listener" else
                unit_limit(unit, self.read_seconds) if unit["kind"] == "read" else self.scan_seconds)

    def note_overrun(self, pid, unit):
        # Every paper's reads and scans, the Listener's pages too (12-10: a Jumbo page ran its 1800 s and was
        # started again at once 116 times, the Listener being left out of the hold). Not one a game's yield, the
        # owner's memory shed or a reload already TERMed (yield_termed): its time ran out stopped, not hung.
        if unit["kind"] in ("read", "scan") and pid not in self.overrun_pids and pid not in self.yield_termed:
            # (noted once a kill; read again first, so another queue's notes are kept)
            self.overrun_pids.add(pid)
            self.overruns = overrun_note({**self.overruns, **overruns_load()}, overrun_key(unit), time.time(), unit_code_key(unit))
            overruns_save(self.overruns)

    def overdue(self):
        for pid, (unit, t0) in self.units_running():
            limit = self.limit_of(unit)
            if time.monotonic() - t0 > limit:
                log(f"{unit['kind']} {unit['rel']}{batch_note(unit)} ran past {limit}s; killed, left for the next run")
                self.note_overrun(pid, unit)
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
