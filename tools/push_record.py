"""What the checks of one push did: how long each part took, and the answers the next ask of them need not find again.

tools/push_puzzle_commit.sh gives its checks one folder for a run ($CT_PUSH_RECORD) and a wall-clock limit for each ask.
The checks run at the share of the machine their caller has, which for a burn is the smallest there is, so the seconds
an ask takes say as much of the load as of the push (30 Dec 2026: 4 seconds of work took over 120). So:

    push_record.start("push_checks")      # in main: a limit that runs out (SIGTERM) now says which part it cut
    push_record.phase("schema")           # ends the part before
    push_record.once(name, ask, *args)    # ask(*args), or its answer to the same arguments earlier in this run
    push_record.finish("the push")        # a line for the log, where the whole took over SLOW seconds

A part is written "validator 40.4s (15.2 working, 24.1 waiting for a CPU)"; what those two leave is waiting for the
disk, a lock or git. In the folder, `phase` holds the part being asked and `known` an answer a line.
"""
import hashlib
import json
import os
import signal
import sys
import time

FOLDER = "CT_PUSH_RECORD"
SLOW = 10

_name = "push"
_parts = []         # [name, clocks at its start, the clocks at its end, answers found in it, the last thing asked]
_known = {}
_quick = False
_skipped = []


def _clocks():
    """(wall, CPU of this process and its children, wait of this process for a CPU), in seconds."""
    used = os.times()
    try:
        with open("/proc/self/schedstat") as f:
            waited = int(f.read().split()[1]) / 1e9
    except (OSError, IndexError):
        waited = 0.0
    return time.monotonic(), sum(used[:4]), waited


def _path(name):
    folder = os.environ.get(FOLDER)
    return os.path.join(folder, name) if folder else None


def start(name, quick=False):
    """Begin the record of the check `name`. With `quick`, `once` answers only from what an earlier ask found."""
    global _name, _quick
    _name, _quick = name, quick
    _parts.clear()
    _known.clear()
    _skipped.clear()
    if (path := _path("known")) and os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    _known.update([json.loads(line)])
                except ValueError:   # an ask cut off as it wrote
                    continue
    signal.signal(signal.SIGTERM, _cut_off)
    phase("start")


def phase(name):
    now = _clocks()
    if _parts:
        _parts[-1][2] = now
    _parts.append([name, now, None, 0, None])
    if path := _path("phase"):
        with open(path, "w") as f:
            f.write(f"{_name}: {name}\n")


def summary():
    """Every part so far, with its seconds."""
    now, out = _clocks(), []
    for name, began, ended, answers, _ in _parts:
        wall, cpu, waited = (b - a for a, b in zip(began, ended or now))
        if wall >= 0.05:
            many = f", {answers} answered" if answers else ""
            out.append(f"{name} {wall:.1f}s ({cpu:.1f} working, {waited:.1f} waiting for a CPU{many})")
    return ", ".join(out)


def _load():
    try:
        return f"load {os.getloadavg()[0]:.0f} on {os.cpu_count()} CPUs"
    except OSError:
        return "load unknown"


def _say(text):
    print(f"{_name}: {text}", file=sys.stderr, flush=True)


def _cut_off(*_):
    name, *_, asked = _parts[-1]
    _say(f"cut off after {_clocks()[0] - _parts[0][1][0]:.1f}s in {name}{f', at {asked}' if asked else ''}, {_load()}: {summary()}")
    raise SystemExit(124)


def once(label, ask, *args):
    """ask(*args), a list; found once for the same `args` (text, bytes, None) in a run. `label` names it in the log."""
    key = hashlib.sha1(repr((ask.__name__, args)).encode()).hexdigest()
    if _parts:
        _parts[-1][4] = label
    if key in _known:
        return _known[key]
    if _quick:
        _skipped.append(label)
        return []
    found = _known[key] = ask(*args)
    if _parts:
        _parts[-1][3] += 1
    if path := _path("known"):
        with open(path, "a") as f:
            f.write(json.dumps([key, found]) + "\n")
    return found


def finish(size):
    """The last part is over: say how long each took, if together they were slow, and what a quick ask left unasked."""
    if _skipped:
        _say(f"{len(_skipped)} left unasked: {' '.join(_skipped)}")
    if (wall := _clocks()[0] - _parts[0][1][0]) > SLOW:
        _say(f"{wall:.1f}s for {size}, {_load()}: {summary()}")
