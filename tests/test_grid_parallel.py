#!/usr/bin/env python3
# Does tools/grid_parallel.py give read_lights the same answers with its recogniser reads made at once on idle cores
# (ocr_parallel's tokens) as read one by one, make each read once, leave the reads to the caller's thread when no core is
# idle or CT_OCR_PARALLEL=0, give the tokens back, and leave a read that raises for the real run to raise? And are
# ocr_parallel's share() and busy_threads() what they say: more than MAX_EXTRA threads only where the box has idle cores
# and the widest group leaves work for them?
#
#     python3 tests/test_grid_parallel.py
#
# Offline: fake reads, no onnxruntime, no RapidOCR; token files in a temp dir.
import fcntl
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import types

import _path  # puts tools/ on sys.path
import numpy as np

import grid_ocr_cache as G
import grid_parallel as GP
import ocr_parallel as P

P.CORES_DIR = Path(tempfile.mkdtemp()) / "ocr_cores"
G.version = lambda models: "test"

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: want [{want}] got [{got}]")
        fails += 1


def img(w, h=10):
    return np.zeros((h, w, 3), dtype=np.uint8)


# share() and busy_threads(): the tokens' count and the groups' padded areas.
if sys.platform.startswith("linux"):
    P._cores = lambda: P.RESERVE + 1 + 5
    check("one unit, five idle: the share is five", 5, P.share())
    P._cores = lambda: P.RESERVE + 1 + 30
    check("a very idle box: at most MAX_SHARE", P.MAX_SHARE, P.share())
    other = P._open("unit_1", True)
    fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    P._STATE["count"] = (0.0, 0)
    P._cores = lambda: P.RESERVE + 2 + 3
    check("two units, three idle: never under MAX_EXTRA", P.MAX_EXTRA, P.share())
    os.close(other)
    P._STATE["count"] = (0.0, 0)

same = [img(100) for _ in range(14)]
check("equal lines: groups of 6, 6, 2 keep three busy", 3, P.busy_threads(same, P.groups(same, 6)))
lone = [img(1000)] + [img(10) for _ in range(30)]
check("one very wide line: its group and the rest keep two busy", 2, P.busy_threads(lone, P.groups(lone, 6)))
many = [img(100) for _ in range(60)]
if sys.platform.startswith("linux"):
    P._cores = lambda: P.RESERVE + 1 + 5
    check("ten equal groups, five idle: five extras", 5, P.extras(many, P.groups(many, 6)))
    check("three equal groups: as before, two extras", 2, P.extras(same, P.groups(same, 6)))
    check("one very wide line: never under MAX_EXTRA, as before", 3, P.extras(lone, P.groups(lone, 6)))

# plan() notes the reads a run would make and makes none; keep() gives them to recognised().
made = []
who = set()
meet = threading.Barrier(2)
first_two = threading.Semaphore(2)


def make(key, vi, ri):
    def read():
        made.append((key, vi, ri))
        who.add(threading.get_ident())
        if first_two.acquire(blocking=False) and PARALLEL_RUN.is_set():
            meet.wait(60)
        time.sleep(0.002)
        if key == BAD and PARALLEL_RUN.is_set() and BAD_ONCE.acquire(blocking=False):
            raise ValueError("bad read")
        return f"{key[0]}{key[1]}{vi}{ri}", [0.25 * (1 + ri), 0.5]
    return read


BAD = None
BAD_ONCE = threading.Semaphore(1)
PARALLEL_RUN = threading.Event()


def lights(lts, crop, rendered=None):
    """A stand-in for trove_solution_ocr.read_lights: every light in two renderings by two models, each read kept by its cells."""
    full = {}
    for key, cells in lts.items():
        cut = [crop(r, c) for r, c in cells]
        for vi in range(2):
            for ri in range(2):
                full.setdefault(key, []).append(G.recognised(cut, vi, ri, ("m0", "m1"), make(key, vi, ri)))
    return full, rendered


# Twenty lights of three cells each, no two with the same cell images (a light's reads are kept by its cells).
lts = {(n, d): [(n + (20 if d == "down" else 0), c) for c in range(3)] for n in range(1, 11) for d in ("across", "down")}


def crop(r, c):
    return np.full((6, 5), (r * 7 + c * 13) % 250, dtype=np.uint8)


def fresh():
    G._MEMO.clear()
    G.COUNTS.update(hit=0, miss=0)
    made.clear()
    who.clear()


fresh()
serial, _ = lights(lts, crop)
serial_counts = dict(G.COUNTS)
check("serial: every light, rendering and model read once", 20 * 4, len(made))
check("serial: one thread", 1, len(who))

fresh()
planned = G.plan(lambda: lights(lts, crop))
check("plan: every read noted", 20 * 4, len(planned))
check("plan: none made", 0, len(made))
check("plan: nothing kept", 0, len(G._MEMO))
check("plan: nothing counted", {"hit": 0, "miss": 0}, dict(G.COUNTS))
got = G.plan(lambda: lights(lts, crop))
check("plan again: the same keys", sorted(planned), sorted(got))
G.keep({k: read() for k, read in planned.items()})
made.clear()
again, _ = lights(lts, crop)
check("kept reads are found, not read", 0, len(made))
check("kept reads give the serial answers", serial, again)
check("kept reads are counted as the serial read counts them", serial_counts, dict(G.COUNTS))

# The wrapper: the same answers, each read once, more than one thread, the tokens back.
if sys.platform.startswith("linux"):
    P._STATE["off"] = False
    P._cores = lambda: P.RESERVE + 1 + 5
    wrapped = GP.parallel(lights, lambda: None)
    check("wrapper marked", True, wrapped.parallel_lights)
    fresh()
    PARALLEL_RUN.set()
    out, _ = wrapped(lts, crop)
    check("wrapper: the serial answers", serial, out)
    check("wrapper: each read once", sorted({(k, vi, ri) for k in lts for vi in range(2) for ri in range(2)}), sorted(made))
    check("wrapper: more than one thread read", True, len(who) > 1)
    check("wrapper: counted as the serial read counts", serial_counts, dict(G.COUNTS))
    held = P.take(5)
    check("wrapper: tokens given back", 5, len(held))
    for fd in held:
        os.close(fd)

    # No idle core: the caller's thread reads all, as unwrapped.
    P._cores = lambda: P.RESERVE + 1
    fresh()
    first_two = threading.Semaphore(0)
    out, _ = wrapped(lts, crop)
    check("no idle core: the serial answers", serial, out)
    check("no idle core: one thread", 1, len(who))
    check("no idle core: each read once", 20 * 4, len(made))

    # The kill switch.
    P._cores = lambda: P.RESERVE + 1 + 5
    fresh()
    os.environ["CT_OCR_PARALLEL"] = "0"
    out, _ = wrapped(lts, crop)
    del os.environ["CT_OCR_PARALLEL"]
    check("kill switch: the serial answers on one thread", (serial, 1), (out, len(who)))

    # A read that raises in a thread is left out and read again by the real run (here it raises only the first time, so the
    # real run's read answers): the answers are the serial ones and that read was made twice.
    BAD = (3, "down")
    fresh()
    first_two = threading.Semaphore(2)
    meet.reset()
    out, _ = wrapped(lts, crop)
    check("a read that raised in a thread is read again: the serial answers", serial, out)
    check("  once more than the others", 20 * 4 + 1, len(made))
    BAD = None

    # A read that always raises: the real run raises it, as unwrapped would.
    def always(lts_, crop_, rendered=None):
        for key, cells in lts_.items():
            cut = [crop_(r, c) for r, c in cells]
            G.recognised(cut, 0, 0, ("m0",), lambda: (_ for _ in ()).throw(ValueError("always")))
        return {}, rendered

    fresh()
    try:
        GP.parallel(always, lambda: None)(lts, crop)
        check("an always-failing read raises", True, False)
    except ValueError:
        check("an always-failing read raises", True, True)
    held = P.take(5)
    check("  and the tokens are back", 5, len(held))
    for fd in held:
        os.close(fd)

    # recognisers() failing in the wrapper does not stop the real run.
    def broken():
        raise ImportError("no onnxruntime")

    fresh()
    first_two = threading.Semaphore(0)
    out, _ = GP.parallel(lights, broken)(lts, crop)
    check("recognisers() raising: the real run still reads", serial, out)

# The real read_lights: its read is a lambda over the loop's light, rendering and model, so a read made after the loop must
# still be of its own light. read_word is a stand-in whose word is the image it was given and the model asked.
if sys.platform.startswith("linux"):
    import hashlib
    import trove_solution_ocr as T

    def fake_word(image, rec):
        d = hashlib.sha256(image.tobytes() + bytes([rec])).digest()
        return "".join(chr(65 + b % 26) for b in d[:3]), [0.5 + b / 512 for b in d[3:6]]

    T.read_word, T.rec_models, T.recognisers = fake_word, lambda: ["m0", "m1"], lambda: [0, 1]
    noise = np.random.default_rng(1).integers(0, 255, (21, 3, 24, 20), dtype=np.uint8)
    T_lts = {(n, "across"): [(n, c) for c in range(3)] for n in range(1, 21)}
    fresh()
    want = T.read_lights(T_lts, lambda r, c: noise[r, c])
    want_kept = dict(G._MEMO)
    fresh()
    P._cores = lambda: P.RESERVE + 1 + 5
    got = GP.parallel(T.read_lights, T.recognisers)(T_lts, lambda r, c: noise[r, c])
    check("the real read_lights: the serial answers", True, want == got)
    check("  and every key keeps its own light's read", True, want_kept == G._MEMO)
    check("  which are not all one word", True, len({w for w, _ in want_kept.values()}) > 20)
    fresh()
    late = G.plan(lambda: T.read_lights(T_lts, lambda r, c: noise[r, c]))
    G.keep({k: one() for k, one in late.items()})
    check("  read after the loop, on one thread: the same", True, want_kept == G._MEMO)

# install(): read_lights rebound once.
fake = types.ModuleType("trove_solution_ocr")
fake.read_lights = lights
fake.recognisers = lambda: None
sys.modules["trove_solution_ocr"] = fake
GP.install()
first = fake.read_lights
GP.install()
check("install rebinds read_lights once", (True, True), (first is not lights, fake.read_lights is first))

sys.exit(1 if fails else 0)
