"""Where a paper's plan child spends its time, so the next live plan profiles itself (12-10: a whole plan took 3,160 s and
py-spy cannot attach to a child it did not start).

edition_queue.planned_paper turns this on in each paper's own child: the stage functions of fa's planner and of the reason
registry are wrapped (rebound on their module, as edition_queue does fa.paper_of; no source of fa is edited, so no key or
identity moves) with a timer that adds each outermost call's wall seconds and counts the calls. At the end of the child
one note says the paper's total and its largest stages ("plan stages gale: 412s; fix_reasons.rescans 131s x22,631, ...").
A stage that calls another is counted whole, so the stages overlap and do not sum to the total. Only a child that took
SHOW_AFTER seconds says anything. CT_PLAN_STAGES=0 turns it off. Every failure here is swallowed: a timer never changes
a plan."""
import functools
import os
import threading
import time

#: fa's planner stages, in the order a plan runs them (names missing from the module are left out).
FA_STAGES = ("_planned_known", "edition_dirs", "held_files", "held_dates", "input_hash", "scan_current", "scan_of",
             "sister_solutions", "solution_sources", "_edition_reason", "due_reason", "fix_reason", "specific_fix_reason",
             "unit_skip", "likely", "_row_likely", "_text_linked", "solution_hosts", "host_rescans", "inputs_of",
             "seen_solutions", "short_cause", "held_short")
#: The reason registry's two loops over every row.
REGISTRY_STAGES = ("due", "rescans")
#: Seconds a paper's plan must take for the note to be written, and how many stages it names.
SHOW_AFTER = 20.0
SHOWN = 12


def enabled():
    return os.environ.get("CT_PLAN_STAGES", "1") not in ("", "0")


class Stages:
    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self.secs, self.calls = {}, {}
        self.depth = threading.local()
        self.undo = []  # (module, name, original function)

    def wrap(self, label, fn):
        stages = self

        @functools.wraps(fn)
        def timed(*args, **kwargs):
            active = stages.depth.__dict__
            inside = active.get(label, 0)
            active[label] = inside + 1
            began = stages.clock()
            try:
                return fn(*args, **kwargs)
            finally:
                active[label] = inside
                stages.calls[label] = stages.calls.get(label, 0) + 1
                if not inside:  # a recursive call is inside its outer one's time already
                    stages.secs[label] = stages.secs.get(label, 0.0) + stages.clock() - began
        timed.stage_timed = True
        return timed

    def install(self, module, names, prefix=""):
        """Rebind each plain function `names` of `module` to its timed copy (not a cached one, a class, or one done already)."""
        for name in names:
            fn = getattr(module, name, None)
            if not hasattr(fn, "__code__") or hasattr(fn, "cache_clear") or getattr(fn, "stage_timed", False):
                continue
            setattr(module, name, self.wrap(prefix + name, fn))
            self.undo.append((module, name, fn))

    def stop(self):
        for module, name, fn in reversed(self.undo):
            setattr(module, name, fn)
        self.undo.clear()

    def line(self, key, total):
        """The note for paper `key` whose plan took `total` seconds, or "" when it was quick."""
        if total < SHOW_AFTER:
            return ""
        top = sorted(((s, label) for label, s in self.secs.items() if s >= 1.0), reverse=True)[:SHOWN]
        return f"plan stages {key}: {total:.0f}s; " + ", ".join(f"{label} {s:.0f}s x{self.calls.get(label, 0):,}" for s, label in top)


def start(fa, fix_reasons=None):
    """A Stages with fa's planner stages (and the registry's) wrapped, or None when off or when it could not be done."""
    if not enabled():
        return None
    stages = Stages()
    try:
        stages.install(fa, FA_STAGES)
        stages.install(fix_reasons if fix_reasons is not None else fa.fix_reasons, REGISTRY_STAGES, "fix_reasons.")
    except Exception:
        stages.stop()
        return None
    return stages
