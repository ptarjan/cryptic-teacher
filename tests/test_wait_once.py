#!/usr/bin/env python3
# The 1930 Times' four clue columns (vlm_four) and a Sunday Telegraph's list windows (list_texts) are independent asks:
# they are spooled together and waited for once (vlm.read_all), in the order they were read in one at a time. The drainer
# writes each ask's queue and server seconds at the END of its vlm_asks.log line, after everything the log's readers match.
#
#     python3 tests/test_wait_once.py
import os
import sys
import tempfile
from pathlib import Path

os.environ["CT_VLM_ASK_LOG"] = str(Path(tempfile.mkdtemp()) / "vlm_asks.log")  # never the host's real log
import _path  # puts tools/ on sys.path
import ask_log_fold
import file_archive_org_puzzles as fa
import vlm_reader as vlm

fails = 0


def check(what, want, got):
    global fails
    ok = want == got
    fails += not ok
    print(("  ok: " if ok else f"  FAIL (want {want!r}, got {got!r}): ") + what)


B = [(0, 0, 9, 9), (5, 5, 6, 6), (1, 1, 8, 8), (2, 2, 7, 7)]
check("every column is planned, a heading before the first and third",
      [("ACROSS", B[0]), (None, B[1]), ("DOWN", B[2]), (None, B[3])], fa.four_plan(B, None, 4))
check("a column the VLM is shown nothing of keeps its heading", [("ACROSS", None), (None, B[3])],
      fa.four_plan([None, None, None, B[3]], {0, 3}, 4))
check("`only` leaves the others out", [("DOWN", B[2])], fa.four_plan(B, {2}, 4))
check("a heading only where the window holds the column", [(None, B[1])], fa.four_plan([B[0], B[1]], {1}, 2))
check("a column with no box and no heading is no ask", [], fa.four_plan([None, None], None, 2)[1:])

# vlm_four reads its columns through ONE read_all, and puts the headings back in order.
calls = []
real = (vlm.boxes, vlm.crop, vlm.read_all, vlm.read)
vlm.boxes = lambda img, wins, cols: B
vlm.crop = lambda img, box: box
vlm.read_all = lambda images: calls.append(list(images)) or [f"col{im[0]}" for im in images]
vlm.read = lambda im: calls.append("alone") or "x"
try:
    got = fa.vlm_four(None, [[1, 2, 3, 4]], None)
finally:
    vlm.boxes, vlm.crop, vlm.read_all, vlm.read = real
check("one read_all for the four boxed columns, none read alone", [[B[0], B[1], B[2], B[3]]], calls)
check("the text keeps the old order", "ACROSS\ncol0\ncol5\nDOWN\ncol1\ncol2", got)

# Spooled from the batch is still a RuntimeError: the caller's `except RuntimeError` defers the read as before.
check("a batch that cannot settle stays a RuntimeError", True, issubclass(vlm.Spooled, RuntimeError))

# The seconds are the line's tail: the old matchers read the same asks.
check("seconds note", " q=2.5 s=14.0", vlm.seconds_note(2.5, 14.04))
check("a missing figure is left out", " s=1.0", vlm.seconds_note(None, 1.0))
vlm._log_ask("0123456789abcdef", {"unit": "telegraph/GaleTelegraph1962UKEnglish/1962-11-21", "prompt": "p", "why": "candidates:33-across"},
             queued=3.2, served=1.4)
vlm._log_ask("fedcba9876543210", {"unit": "ft/x/y", "prompt": "p"}, queued=0.5, served=20.0)
lines = Path(os.environ["CT_VLM_ASK_LOG"]).read_text().splitlines()
check("the line ends in why, then q and s", True, lines[0].endswith("why=candidates:33-across q=3.2 s=1.4"))
check("without a why, q and s follow the key", True, lines[1].endswith(" other fedcba987654 q=0.5 s=20.0"))
m = ask_log_fold._ASKED.match(lines[0])
check("ask_log_fold still reads the light", ("candidates", "33-across"), (m[2], m[3]) if m else None)
check("drain_gap's prefix still matches", True, bool(__import__("re").match(r"(\d\d):(\d\d):(\d\d) vlm ask ", lines[0])))
sys.exit(bool(fails))
