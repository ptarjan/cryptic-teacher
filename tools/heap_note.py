#!/usr/bin/env python3
"""What the queue's parent process holds in memory, noted by itself: one json line each EVERY seconds.

12-17: the parent stood at 2.4 GB (290 MB just after a re-exec), and every cache loaded alone in another process
explained about 1.1 GB of it. A process cannot be read from outside here, so it says itself: its private memory,
how many Python objects are live (memory far above ~80 bytes each is pages the heap cannot give back, not rows),
what malloc holds in use and free, and the biggest containers and memos any loaded tool keeps at module level.
Lengths only, so a note takes well under a second and touches no row. CT_HEAP_NOTE=0: none.

`python3 tools/heap_note.py [file]` prints the last notes.
"""
import ctypes
import json
import os
import sys
import time

EVERY = 900.0
TOP = 25
#: A container's own containers are counted one level down, up to this many of them.
LOOK = 200_000
_LAST = [None]


class _Mallinfo2(ctypes.Structure):
    _fields_ = [(n, ctypes.c_size_t) for n in ("arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks", "fsmblks",
                                               "uordblks", "fordblks", "keepcost")]


def malloc_mb():
    """(MB in use, MB free but held, MB in separate mappings) of glibc's malloc, or None where it cannot say."""
    try:
        ask = ctypes.CDLL("libc.so.6").mallinfo2
    except (OSError, AttributeError):
        return None
    ask.restype = _Mallinfo2
    m = ask()
    return m.uordblks >> 20, m.fordblks >> 20, m.hblkhd >> 20


def private_mb():
    try:
        with open("/proc/self/smaps_rollup") as f:
            return sum(int(line.split()[1]) for line in f if line.startswith("Private_")) >> 10
    except (OSError, ValueError, IndexError):
        return None


def entries(value):
    """Entries of a container and of the containers directly in it."""
    n = len(value)
    if n <= LOOK:
        inner = list(value.values()) if isinstance(value, dict) else list(value)
        n += sum(len(v) for v in inner if isinstance(v, (dict, list, tuple, set, frozenset)))
    return n


def biggest(modules=None, top=TOP):
    """[(entries, "module.name")] of the biggest module-level containers and lru_cache memos, biggest first. An
    object two modules name is counted once."""
    seen, out = set(), []
    for mod, m in list((modules if modules is not None else sys.modules).items()):
        for name, value in list(getattr(m, "__dict__", {}).items()):
            if id(value) in seen or name.startswith("__"):
                continue
            try:
                if isinstance(value, (dict, list, set, tuple)):
                    n = entries(value)
                elif callable(getattr(value, "cache_info", None)):
                    n = value.cache_info().currsize
                else:
                    continue
            except Exception:  # changed by another thread while counted, or no such thing as a length
                continue
            seen.add(id(value))
            if n:
                out.append((n, f"{mod}.{name}"))
    return sorted(out, reverse=True)[:top]


def note(path, now=None, every=EVERY):
    """Append this process's note to `path`, at most once per `every` seconds; whether it did. Never raises."""
    now = time.monotonic() if now is None else now
    if os.environ.get("CT_HEAP_NOTE", "1") in ("", "0") or (_LAST[0] is not None and now - _LAST[0] < every):
        return False
    _LAST[0] = now
    try:
        began = time.monotonic()
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "pid": os.getpid(), "privateMB": private_mb(),
               "blocks": sys.getallocatedblocks(), "mallocMB": malloc_mb(), "biggest": biggest()}
        row["took"] = round(time.monotonic() - began, 2)
        with open(path, "a") as f:
            f.write(json.dumps(row) + "\n")
        return True
    except Exception:
        return False


def main(argv):
    path = argv[1] if len(argv) > 1 else os.path.expanduser("~/.cache/corpus_queue/parent_heap.jsonl")
    with open(path) as f:
        rows = [json.loads(line) for line in f][-4:]
    for r in rows:
        print(r["at"], "private", r["privateMB"], "MB; live objects", r["blocks"], "; malloc used/free/mapped", r["mallocMB"])
    if rows:
        for n, name in rows[-1]["biggest"]:
            print(f"{n:>10}  {name}")


if __name__ == "__main__":
    main(sys.argv)
