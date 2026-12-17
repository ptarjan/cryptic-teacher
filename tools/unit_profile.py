"""Where a queue unit's main thread spends its wall time, written as one JSON line when the unit ends. Speed-neutral by design:
no read changes, no key moves (no module a scan or solution key reaches imports this one; edition_queue installs it at a
unit's start, like framing_memo and grid_parallel).

A daemon thread takes the main thread's stack about once a second (sys._current_frames: ~50-100 microseconds a sample, a
few dozen frames walked, nothing written meanwhile), folds it into counts in memory, and finish() appends one line to
FILE: {"at", "unit": rel, "paper", "kind", "reason", "wall", "samples", "exit", "inner", "chain", "leaf"}.
  inner  {"module:function": n}  the innermost function of our own code (tools/) on the stack
  chain  {"a>b>c": n}            our own functions, outermost first (the CHAIN innermost ones)
  leaf   {"module:function": n} the very innermost frame, ours or a library's (select, run, wait_answered: what it waits on)
Each map keeps its KEEP most common keys. Names only: no paths, no arguments, no values.

An error inside it is swallowed and never reaches a read. CT_UNIT_PROFILE=0 turns it off. finish() is called by
edition_queue when the unit's work ends (returns, defers, errors or sys.exit), and by atexit as a backstop: a unit forked by
unit_zygote leaves by os._exit, which skips atexit, so the explicit call is the one that counts; it writes once.

Reading it:  python3 tools/unit_profile.py report [hours]   (default 24): the share of unit wall time by innermost function, by
paper-decade, for reads over and under SLOW seconds."""
import collections
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

FILE = Path(os.environ.get("CT_UNIT_PROFILE_FILE") or Path.home() / ".cache" / "corpus_queue" / "unit_profile.jsonl")
#: The file rotates once (to FILE.1, replacing it) when it holds this many bytes.
MAX_BYTES = 8 << 20
#: Seconds between samples, keys kept per map, own-function frames kept per chain, seconds a read is slow.
EVERY = 1.0
KEEP = 40
CHAIN = 14
SLOW = 300

_TOOLS = os.path.dirname(os.path.realpath(__file__)) + os.sep
_STATE = {"on": False}


def name_of(code):
    return f"{os.path.basename(code.co_filename)[:-3] if code.co_filename.endswith('.py') else os.path.basename(code.co_filename)}:{code.co_name}"


class _Own(dict):
    """{filename: whether it is under tools/}, each file's realpath worked out once."""
    def __missing__(self, name):
        try:
            got = os.path.realpath(name).startswith(_TOOLS)
        except Exception:
            got = False
        self[name] = got
        return got


_OWN = _Own()


def fold(frame, counts):
    """Add the stack `frame` (innermost first via f_back) to counts {"inner", "chain", "leaf"} (Counters)."""
    own = []
    leaf = None
    f = frame
    while f is not None:
        code = f.f_code
        if leaf is None:
            leaf = name_of(code)
        if _OWN[code.co_filename]:
            own.append(name_of(code))
        f = f.f_back
    if leaf is not None:
        counts["leaf"][leaf] += 1
    if own:
        counts["inner"][own[0]] += 1
        counts["chain"][">".join(reversed(own[:CHAIN]))] += 1


def top(counter):
    return dict(counter.most_common(KEEP))


def line_of(state, status=None, wall=None):
    """The JSON-able record of a finished unit `state` (its wall seconds `wall`, else now's)."""
    unit = state["unit"] or {}
    wall = time.monotonic() - state["start"] if wall is None else wall
    return {"at": round(time.time(), 1), "unit": unit.get("rel"), "paper": unit.get("paper"),
            "kind": unit.get("kind"), "reason": (unit.get("reason") or "")[:120], "wall": round(wall, 1),
            "samples": state["samples"], "exit": status if isinstance(status, (int, str, type(None))) else repr(status),
            "inner": top(state["counts"]["inner"]), "chain": top(state["counts"]["chain"]),
            "leaf": top(state["counts"]["leaf"])}


def append(record, path=None):
    """One line to `path` (FILE), the file rotated once past MAX_BYTES; a single O_APPEND write, so units ending together
    do not interleave."""
    path = Path(path or FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if path.stat().st_size > MAX_BYTES:
            os.replace(path, str(path) + ".1")
    except OSError:
        pass
    data = (json.dumps(record, separators=(",", ":")) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def start(unit=None, ident=None, every=None):
    """Begin sampling the calling thread (or thread `ident`) for `unit` (the queue's dict). Never raises."""
    try:
        if os.environ.get("CT_UNIT_PROFILE") == "0" or _STATE["on"]:
            return
        ident = threading.get_ident() if ident is None else ident
        state = {"unit": {k: unit.get(k) for k in ("rel", "paper", "kind", "reason")} if unit else {}, "start": time.monotonic(),
                 "at": time.time(), "samples": 0, "done": False, "stop": threading.Event(), "lock": threading.Lock(),
                 "counts": {k: collections.Counter() for k in ("inner", "chain", "leaf")}}
        _STATE.update(on=True, state=state)

        def run():
            while not state["stop"].wait(EVERY if every is None else every):
                try:
                    frame = sys._current_frames().get(ident)
                    if frame is not None:
                        with state["lock"]:
                            if state["done"]:
                                return
                            fold(frame, state["counts"])
                            state["samples"] += 1
                    del frame
                except Exception:
                    pass
        threading.Thread(target=run, name="unit_profile", daemon=True).start()
        import atexit
        atexit.register(finish)
    except Exception:
        pass


def finish(status=None, path=None):
    """Stop sampling and append the unit's line, once. Never raises."""
    try:
        state = _STATE.get("state")
        if not _STATE["on"] or state is None:
            return
        with state["lock"]:
            if state["done"]:
                return
            state["done"] = True
        state["stop"].set()
        append(line_of(state, status), path)
    except Exception:
        pass


# ---- reading it ---------------------------------------------------------------------------------------------------------

def decade_of(rec):
    """"GaleTelegraph 1960s" of a record: the paper's name from its edition, the decade from the edition's date."""
    rel = rec.get("unit") or ""
    m = re.match(r"([A-Za-z]+?)\d{4}\D*/(\d{4})", rel) or re.match(r"([A-Za-z]+?)\d{4}.*?(\d{4})", rel)
    if m:
        return f"{m.group(1)} {int(m.group(2)) // 10 * 10}s"
    return f"{rec.get('paper') or '?'} ?"


def shares(records, key="inner"):
    """{name: share of the records' summed wall time}: each record's wall spread over its samples' counts. Records with
    no samples count in the total as 'unsampled' (a unit shorter than one sample)."""
    total = sum(r.get("wall") or 0 for r in records)
    out = collections.Counter()
    for r in records:
        n = r.get("samples") or 0
        wall = r.get("wall") or 0
        if not n:
            out["(unsampled)"] += wall
            continue
        seen = sum((r.get(key) or {}).values())
        for name, c in (r.get(key) or {}).items():
            out[name] += wall * c / n
        if n > seen:
            out["(other)"] += wall * (n - seen) / n
    return {k: v / total for k, v in out.items()} if total else {}


def load(hours=24, now=None, paths=None):
    cut = (time.time() if now is None else now) - hours * 3600
    out = []
    for p in paths or (str(FILE) + ".1", FILE):
        try:
            for ln in open(p):
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("at", 0) >= cut:
                    out.append(r)
        except OSError:
            continue
    return out


def report(hours=24, out=print, paths=None, now=None, rows=12):
    recs = [r for r in load(hours, now, paths) if r.get("kind") == "read"]
    out(f"{len(recs)} reads in the last {hours:g} h, {sum(r.get('wall') or 0 for r in recs) / 3600:.1f} unit-hours")
    groups = [("all reads", recs)]
    groups += [(f"{d}", [r for r in recs if decade_of(r) == d]) for d in sorted({decade_of(r) for r in recs})]
    for title, rs in groups:
        for label, sel in (("under", [r for r in rs if (r.get("wall") or 0) <= SLOW]),
                           ("over", [r for r in rs if (r.get("wall") or 0) > SLOW])):
            if not sel:
                continue
            out(f"\n{title}, reads {label} {SLOW} s: {len(sel)} reads, {sum(r.get('wall') or 0 for r in sel) / 3600:.1f} unit-hours")
            for name, share in sorted(shares(sel).items(), key=lambda x: -x[1])[:rows]:
                out(f"  {100 * share:5.1f}%  {name}")
    return recs


if __name__ == "__main__":
    if sys.argv[1:2] == ["report"]:
        report(float(sys.argv[2]) if len(sys.argv) > 2 else 24)
    else:
        print(__doc__)
