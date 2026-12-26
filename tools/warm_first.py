"""The pages the laptop has warmed (tools/laptop_ocr.py `collect --warm`) that the PC has not read since, so the queue reads them soon.

A warm result puts a page's recogniser words into this PC's caches, so a reread of that page is far faster than any other.
The caches are good only for the reading code they were made with (the readKey), so a warmed page should be read before
that code moves. `collect --warm` already records each one in the laptop state folder (CT_LAPTOP_STATE, default
~/.cache/laptop_ocr): done/warm_<kind>_<edition>_<readKey[:6]>.json ({"outcome": "warmed", "at": ...}) and the request
pending/<same name>.json ({"paper", "rel", "expect": {"readKey": ...}}). The queue never writes those.

warmed() is the set of (paper, rel) a page is warmed for the CURRENT readKey and not read since. A page leaves it
  - when its readKey is not the current one (the code moved), or
  - once the queue starts a read of it (note_started: ~/.cache/corpus_queue/warm_started.json, {"paper|rel": time}; a
    start after the warm result's time counts, a later warm result brings the page back).
Cost of a pass: one stat of done/ (the folder is listed and the new files parsed only when it changed), one of the started
file, and the current readKey, which a thread works out (code_reach.key: 14 s cold) and keeps for KEY_TTL seconds; until it is
known the set is empty and nothing moves. The set is a frozenset; version() changes whenever it does (queue memos use it).
"""
import json
import os
import threading
import time
from pathlib import Path

#: Seconds the current readKey is kept before it is asked of code_reach again (which keeps its own answer while tools/ is unchanged).
KEY_TTL = 120.0


def state_dir():
    return Path(os.environ.get("CT_LAPTOP_STATE") or Path(os.environ.get("HOME") or "/tmp") / ".cache" / "laptop_ocr")


def started_path():
    return Path(os.environ.get("CT_WARM_STARTED") or Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "warm_started.json")


def _own_read_key():
    """The readKey, or the one it stands for (code_pins): laptop_ocr.read_key asks here too."""
    import code_pins
    import code_reach
    key = code_reach.key("file_archive_org_puzzles", {"read_edition"}, opaque=code_reach.TRANSPORT + code_reach.SIZING)
    return code_pins.STANDS.get(key, key)


#: Where the current readKey comes from: a function with no arguments (tests put their own here).
READ_KEY = [_own_read_key]
_KEY = {"value": None, "at": -1e9, "busy": False}
#: {done file name: (paper, rel, readKey, at) or None (not whole / not a warm result)}: each parsed once.
_PARSED = {}
_DIR = {"sig": None, "names": ()}
_STARTED = {"sig": None, "rows": {}}
_MEMO = {"sig": None, "set": frozenset(), "version": 0}
_LOCK = threading.Lock()


def _ask_key():
    try:
        _KEY["value"] = READ_KEY[0]()
    except Exception:
        pass
    finally:
        _KEY["at"] = time.monotonic()
        _KEY["busy"] = False


def current_key(wait=False):
    """The current readKey, or None until the first answer is in. Asked in a thread (14 s cold); `wait` joins it (tests)."""
    if not _KEY["busy"] and time.monotonic() - _KEY["at"] >= KEY_TTL:
        _KEY["busy"] = True
        t = threading.Thread(target=_ask_key, daemon=True)
        t.start()
        if wait:
            t.join()
    return _KEY["value"]


def _stat(p):
    try:
        st = Path(p).stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _parse(state, name):
    try:
        done = json.loads((state / "done" / name).read_text())
        if done.get("outcome") != "warmed":
            return None
        pend = json.loads((state / "pending" / name).read_text())
        return (pend["paper"], pend["rel"], pend["expect"]["readKey"], float(done["at"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _entries(state):
    sig = _stat(state / "done")
    if sig != _DIR["sig"]:
        try:
            names = tuple(n for n in os.listdir(state / "done") if n.startswith("warm_") and n.endswith(".json"))
        except OSError:
            names = ()
        _DIR.update(sig=sig, names=names)
    for n in _DIR["names"]:
        if _PARSED.get(n, 0) in (0, None):  # not yet parsed, or not whole then (its pending file may be a moment behind)
            if n not in _PARSED or time.monotonic() - _RETRY.get(n, -1e9) > 60:
                _RETRY[n] = time.monotonic()
                _PARSED[n] = _parse(state, n)
    return [_PARSED[n] for n in _DIR["names"] if _PARSED.get(n)]


_RETRY = {}


def _started():
    p = started_path()
    sig = _stat(p)
    if sig != _STARTED["sig"]:
        try:
            rows = json.loads(p.read_text())
            rows = {str(k): float(v) for k, v in rows.items()} if isinstance(rows, dict) else {}
        except (OSError, ValueError, TypeError):
            rows = {}
        _STARTED.update(sig=sig, rows=rows)
    return _STARTED["rows"]


def warmed(state=None):
    """frozenset of the (paper, rel) warmed for the current readKey and not started since. Empty while the readKey is not known."""
    state = Path(state) if state else state_dir()
    with _LOCK:
        key = current_key()
        if key is None:
            return frozenset()
        sig = (key, _stat(state / "done"), _stat(started_path()), str(state))
        if sig == _MEMO["sig"]:
            return _MEMO["set"]
        started = _started()
        got = frozenset((p, r) for p, r, k, at in _entries(state) if k == key and started.get(f"{p}|{r}", -1.0) < at)
        if got != _MEMO["set"]:
            _MEMO["version"] += 1
        _MEMO.update(sig=sig, set=got)
        return got


def version():
    """A number that changes whenever warmed()'s answer does (after a call of warmed())."""
    return _MEMO["version"]


def is_warmed(unit):
    """Whether read `unit` (a plan dict) is a page warmed and not started since."""
    return unit.get("kind") == "read" and (unit.get("paper"), unit.get("rel")) in warmed()


def note_started(unit):
    """Record that a read of `unit` has started (so it leaves warmed()). A no-op for any page not warmed: no file is touched."""
    if not is_warmed(unit):
        return False
    p = started_path()
    with _LOCK:
        rows = dict(_started())
        rows[f"{unit['paper']}|{unit['rel']}"] = time.time()
        cut = time.time() - 14 * 86400
        rows = {k: v for k, v in rows.items() if v >= cut}
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(rows))
            os.replace(tmp, p)
        except OSError:
            pass
        _STARTED.update(sig=None)
        _MEMO.update(sig=None)
    return True
