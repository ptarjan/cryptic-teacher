"""The queue reading a PC copy of the media share (CT_LOCAL_MIRROR=<ready file>): a unit whose editions are
not all copied yet is left out of the queue and waits, never tried, so nothing is recorded about it.

The ready file is appended to by tools_local/media_copy.py, one "<item>/<edition dir>" a line, after that
edition's folder is complete. Unset: every function here is a no-op. Fetches (they would write new editions into
the copy) and the Listener, Trove and Nation units (what they read is not all copied) wait while it is set."""
import builtins
import io
import json
import os
import time

#: Seconds between looks at the ready file (a new line lays the whole queue out again).
EVERY = 60

_STATE = {"path": None, "pos": 0, "ready": set(), "at": 0.0}


def path():
    return os.environ.get("CT_LOCAL_MIRROR") or None


def version(now=None):
    """The number of editions ready, the file read at most every EVERY seconds; 0 when off."""
    p = path()
    if not p:
        return 0
    now = time.monotonic() if now is None else now
    if _STATE["path"] != p:
        _STATE.update(path=p, pos=0, ready=set(), at=0.0)
    elif now - _STATE["at"] < EVERY:
        return len(_STATE["ready"])
    _STATE["at"] = now
    try:
        with open(p, "rb") as f:
            if os.fstat(f.fileno()).st_size < _STATE["pos"]:
                _STATE.update(pos=0, ready=set())
            f.seek(_STATE["pos"])
            data = f.read()
    except FileNotFoundError:
        _STATE.update(pos=0, ready=set())
        return 0
    end = data.rfind(b"\n") + 1
    _STATE["ready"].update(data[:end].decode().split("\n")[:-1])
    _STATE["pos"] += end
    return len(_STATE["ready"])


def waits(unit):
    """Whether `unit` must wait for the copy."""
    if not path():
        return False
    version()
    if unit.get("kind") == "fetch" or unit.get("paper") in ("listener", "trove", "nationmag"):
        return True
    ready = _STATE["ready"]
    return any(rel not in ready for rel in (unit["rel"], *(unit.get("needs") or ()), *wants().get(_key(unit), ())))


class NotCopied(BaseException):
    """A unit touched an edition not copied yet. A BaseException: no `except Exception` or `except OSError` between
    here and unit_main may turn it into "that file is not there" and record a verdict."""


def _key(unit):
    return "|".join((unit.get("kind") or "", unit.get("paper") or "", unit.get("rel") or ""))


_WANTS = {"at": None, "rows": {}}


def wants():
    """{unit key: editions it turned out to need beyond its own and its "needs"}, off <ready file>.wants."""
    p = (path() or "") + ".wants"
    try:
        st = os.stat(p)
    except FileNotFoundError:
        return {}
    if _WANTS["at"] != (p, st.st_size):
        rows = {}
        with open(p) as f:
            for line in f:
                if line.endswith("\n"):
                    r = json.loads(line)
                    rows.setdefault(r["unit"], set()).add(r["need"])
        _WANTS.update(at=(p, st.st_size), rows=rows)
    return _WANTS["rows"]


def want(unit, rel):
    with open(path() + ".wants", "a") as f:
        f.write(json.dumps({"unit": _key(unit), "need": rel}) + "\n")


def guard(root=None):
    """In a unit's process: a refused access to an uncopied edition's placeholder raises NotCopied."""
    if not path():
        return
    top = os.path.join(os.path.abspath(root or os.environ["CT_DOWNLOADS"]), "archive_org_editions") + os.sep

    def wrap(mod, name):
        real = getattr(mod, name)

        def guarded(p, *a, **k):
            try:
                return real(p, *a, **k)
            except PermissionError:
                s = os.path.abspath(os.fsdecode(p)) if isinstance(p, (str, bytes, os.PathLike)) else ""
                parts = s[len(top):].split(os.sep) if s.startswith(top) else []
                if len(parts) < 2:
                    raise
                raise NotCopied("/".join(parts[:2])) from None
        setattr(mod, name, guarded)
    for mod, name in ((os, "stat"), (os, "lstat"), (os, "listdir"), (os, "scandir"), (os, "open"), (builtins, "open"), (io, "open")):
        wrap(mod, name)


def ready_only(units):
    """`units` without those that wait."""
    return [u for u in units if not waits(u)] if path() else units
