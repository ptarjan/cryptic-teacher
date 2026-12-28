#!/usr/bin/env python3
# Do the Trove clue vote (file_trove_puzzles.vote_anywhere) and the solution
# image match (trove_solution_ocr.fits_anywhere) take the desktop's answer
# when ocr_remote.call() gives one, the same answer here when it gives None
# (no desktop, a game, a failed call), and do CALLS name the functions that
# run there?
#
#     python3 tests/test_desktop_offload.py
#
# No ssh, no OCR: ocr_remote.call is replaced, the images are drawn.
import pickle
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

import _path  # puts tools/ on sys.path
import numpy as np
from PIL import Image

import file_trove_puzzles as ftp
import gale_docs
import ocr_remote
import trove_solution_ocr as tso
from _check import want_got_expected as check, fails


@contextmanager
def calling(fn):
    """ocr_remote.call replaced by fn(name, *args, data=b'', **kw); local_slot a no-op."""
    real, slot = ocr_remote.call, ocr_remote.local_slot
    ocr_remote.call = fn
    ocr_remote.local_slot = contextmanager(lambda: (yield))
    try:
        yield
    finally:
        ocr_remote.call, ocr_remote.local_slot = real, slot


for name, target in (("clue_vote", "file_trove_puzzles.vote_there"), ("solution_fits", "trove_solution_ocr.fits_there"),
                     ("gale_lattice", "gale_inbox.lattice_there"), ("gale_preview", "gale_docs.preview_there")):
    check(f"CALLS names {name}", target, ocr_remote.CALLS.get(name))

# The vote: the stage's answer travels pickled; None (or an empty reply) runs it here.
ftp.VOTE_STAGES["probe"] = lambda *a: ("here", a)
asked = []


def desktop(name, *args, data=b"", **kw):
    asked.append((name, args))
    return {}, pickle.dumps(("there", pickle.loads(data)), protocol=4)


with calling(desktop):
    check("vote taken from the desktop", ("there", (1, {"k": ("t", None, None)})),
          ftp.vote_anywhere("probe", 1, {"k": ("t", None, None)}))
check("vote asked as clue_vote with its stage", [("clue_vote", ("probe",))], asked)
with calling(lambda *a, **k: None):
    check("vote falls back when the desktop is out", ("here", (1, 2)), ftp.vote_anywhere("probe", 1, 2))
with calling(lambda *a, **k: ({}, b"")):
    check("vote falls back on an empty reply", ("here", (3,)), ftp.vote_anywhere("probe", 3))
check("vote_there runs the stage on the pickled arguments", ({}, pickle.dumps(("here", (4, 5)), protocol=4)),
      ftp.vote_there(pickle.dumps((4, 5), protocol=4), "probe"))

# A page preview's grid check: the desktop's answer once its session is open, else the same check here.
gale_docs.preview_barred = lambda jpeg: jpeg == b"barred"
sent = []


def eyes(name, *args, data=b"", **kw):
    sent.append((name, args, data))
    return gale_docs.preview_there(data, *args)


hosts, opened_session = ocr_remote.hosts, ocr_remote.session
with calling(eyes):
    check("no desktop: the preview is checked here", (True, []), (gale_docs.shows_grid(b"barred", "mephisto"), sent))
    ocr_remote.hosts = lambda: ["u@pc"]
    ready = threading.Event()
    ocr_remote.session = lambda: ready.wait(60)
    check("its session still opening: here, not waited for", (True, []),
          (gale_docs.shows_grid(b"barred", "mephisto"), sent))
    ready.set()
    gale_docs._EYES[1].result()
    check("its session open: checked there", ([True, False], [("gale_preview", ("preview_barred",), b"barred"),
                                                             ("gale_preview", ("preview_barred",), b"other")]),
          ([gale_docs.shows_grid(b, "mephisto") for b in (b"barred", b"other")], sent))
with calling(lambda *a, **k: None):
    check("the desktop out: checked here", True, gale_docs.shows_grid(b"barred", "mephisto"))
ocr_remote.hosts, ocr_remote.session = hosts, opened_session

# The match: a drawn 15x15 solution image, sent with one rival image.
tmp = Path(__file__).resolve().parent.parent / "tools" / "fixtures" / "trove"
solution = next(tmp.glob("*/grid.jpg"), None)
if solution is None:
    print("skip the match: no fixture images")
else:
    grid = ["".join(r) for r in ftp.trove_grid.read_grid(solution)[0] or []]
    gray = np.asarray(Image.open(solution).convert("L"))
    here = tso.fits(gray, grid, [solution]) if grid else None
    with calling(lambda *a, **k: None):
        check("match falls back to fits() here", here, tso.fits_anywhere(solution, grid, [solution]) if grid else None)
    packed = []

    def fits_desktop(name, *args, data=b"", **kw):
        packed.append((name, args[1]))
        got, back = tso.fits_there(data, *args)
        return {"fit": None if got["fit"] is None else [got["fit"][0], got["fit"][1]]}, back

    if grid:
        with calling(fits_desktop):
            check("match taken from the desktop, the same", here, tso.fits_anywhere(solution, grid, [solution]))
        check("match sends each image's size", [("solution_fits", [solution.stat().st_size] * 2)], packed)

print("all ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
