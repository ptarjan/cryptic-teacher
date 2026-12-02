"""TELE_HEAD_FIRST: a Gale Telegraph clues-over start inside the grid is raised to the heading row before the crash guard drops it."""
import inspect, os, sys
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

# The guard (a top at or under the grid's top is dropped) comes after the Telegraph heading read in _read_window_routed (_read_window wraps it in prize_route).
src = inspect.getsource(fa._read_window_routed)
assert src.index("tele_head_top(d, img, hit, found, gbox)") < src.index("if top is not None and top >= gbox[1]:")
assert src.count("if top is not None and top >= gbox[1]:") == 1

import fix_reasons
reason = fix_reasons.registered()["20261130_2359_tele_head_first"]
g = reason.due.__globals__
was = g["REREAD"]
g["REREAD"] = "2026-12-01T00:00:00+00:00"  # the placeholder is the lander's to stamp; the test stands in a later push
try:
    row = {"edition": "GaleTelegraph1971UKEnglish/1971-10-27", "inputs": "x", "readAt": "2026-11-30T04:28:00+00:00",
           "verdicts": [{"gridBox": "under its clues, the whole grid ink", "lights": 28, "complete": False,
                         "blank": {f"{n}-down": "no reading laid a clue on it" for n in range(1, 20)}}]}
    assert reason.due(row)
    assert not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))  # read after the push
    assert not reason.due(dict(row, readAt="2026-11-28T11:37:00+00:00"))  # read before the crash guard
    assert not reason.due(dict(row, edition="GaleTimes1971UKEnglish/1971-10-27"))
    v = dict(row["verdicts"][0], clueTop="its heading over the clue columns")
    assert not reason.due(dict(row, verdicts=[v]))
    v = dict(row["verdicts"][0], blank={"5-down": "no reading laid a clue on it"})
    assert not reason.due(dict(row, verdicts=[v]))  # one blank of 28 lights: not the shape
    v = {"gridBox": "under its clues, the whole grid ink", "refused": "no reading parses", "cause": "no-reading-parses"}
    assert reason.due(dict(row, verdicts=[v]))
finally:
    g["REREAD"] = was
print("ok")
