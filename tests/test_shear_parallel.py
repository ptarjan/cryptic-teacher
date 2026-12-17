#!/usr/bin/env python3
# Does tools/shear_parallel.py give trove_solution_ocr.straightened() the same picture with its 82 shear scores made at once on
# idle cores (ocr_parallel's tokens) as scored one by one: the same shears (the first maximum wins, ties included), the library's
# own call when no core is idle, CT_OCR_PARALLEL=0 or the source is not the one the copy was made from, the tokens given back,
# and an error left for the library's own call to raise?
#
#     python3 tests/test_shear_parallel.py
#
# Offline: synthetic rule grids, no RapidOCR; token files in a temp dir.
import os
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

try:
    import numpy as np
    from PIL import Image
except ImportError:
    print("skip: no numpy or PIL")
    sys.exit(0)

import ocr_parallel as P
import shear_parallel as S
import trove_solution_ocr as T

P.CORES_DIR = Path(tempfile.mkdtemp()) / "ocr_cores"
P._cores = lambda: P.RESERVE + 1 + 6  # six idle cores beside this one unit

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: want [{want}] got [{got}]")
        fails += 1


def free_tokens():
    """How many of the six tokens are free: take them all, then give them back."""
    held = P.take(P.MAX_TOKENS)
    for fd in held:
        os.close(fd)
    return len(held)


def grid_image(tilt_x, tilt_y, size=120, cells=6):
    """A ruled grid whose rows tilt tilt_x px a row and columns tilt_y px a column, as a scan's do."""
    a = np.full((size, size), 255, dtype=np.uint8)
    step = size // cells
    for k in range(cells + 1):
        a[min(size - 1, k * step), :] = 0
        a[:, min(size - 1, k * step)] = 0
    img = Image.fromarray(a)
    return T.sheared(img, tilt_x, tilt_y)


check("the source pinned is straightened()'s", S.SOURCE, S.source_of(T.straightened))

original = T.straightened
wrapped = S.parallel(original, T.sheared, T.np, T.MAX_SHEAR, T.SHEAR_STEP)
if sys.platform.startswith("linux"):
    for tilt in [(0.0, 0.0), (0.012, -0.02), (-0.03, 0.01), (0.04, 0.04)]:
        img = grid_image(*tilt)
        want = np.asarray(original(img))
        got = np.asarray(wrapped(img))
        check(f"tilt {tilt}: the same straightened picture", True, want.shape == got.shape and bool((want == got).all()))
    check("tokens are given back", 6, free_tokens())

    # The first maximum wins: a flat picture scores every shear alike, so shear 0 is -MAX_SHEAR in both.
    flat = Image.fromarray(np.full((40, 40), 255, dtype=np.uint8))
    check("a flat picture: the same picture", True, bool((np.asarray(original(flat)) == np.asarray(wrapped(flat))).all()))

    # No token free: the library's own call.
    calls = []
    held = P.take(P.MAX_TOKENS)
    plain = S.parallel(lambda im: calls.append(1) or original(im), T.sheared, T.np, T.MAX_SHEAR, T.SHEAR_STEP)
    plain(grid_image(0.01, 0.01))
    for fd in held:
        os.close(fd)
    check("no idle core: the library's own call", 1, len(calls))

    # CT_OCR_PARALLEL=0: the library's own call.
    calls.clear()
    os.environ["CT_OCR_PARALLEL"] = "0"
    plain(grid_image(0.01, 0.01))
    del os.environ["CT_OCR_PARALLEL"]
    check("CT_OCR_PARALLEL=0: the library's own call", 1, len(calls))

    # A score that raises is left to the library's own call, which raises it alone.
    def boom(img, sx, sy):
        raise ValueError("bad shear")
    calls.clear()
    failing = S.parallel(lambda im: calls.append(1) or "own", boom, T.np, T.MAX_SHEAR, T.SHEAR_STEP)
    check("a raising score: the library's own answer", "own", failing(grid_image(0.01, 0.01)))
    check("a raising score: tokens are back", 6, free_tokens())

    # scores(): every index once, in the caller's order.
    seen = []
    out = S.scores(lambda i: seen.append(i) or i * i, 20, 3)
    check("scores: each index once, in order", (list(range(20)), [i * i for i in range(20)]), (sorted(seen), out))

# install() wraps the real one once and only the pinned source.
saved = T.straightened
S.install()
check("install wraps straightened", True, getattr(T.straightened, "parallel_shears", False))
once = T.straightened
S.install()
check("install is once", True, T.straightened is once)
T.straightened = saved
S.SOURCE = "0" * 16
S.install()
check("another source is left alone", True, T.straightened is saved)

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
