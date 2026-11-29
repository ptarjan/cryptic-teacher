"""TELE_HEAD_RISE: tele_head_top's loose read takes a heading standing over the title box by more than the box's height."""
import os, sys, types
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

d = types.SimpleNamespace(name="1978-09-07")
img = types.SimpleNamespace(width=fa.SCAN_WIDTH)
hit = {"box": [141, 2833, 951, 2873]}
gbox = [211, 3599, 929, 4365]
was = fa.tele_early_heading
try:
    fa.tele_early_heading = lambda *a, **k: (203, 2763, 454, 2793)
    assert fa.tele_head_top(d, img, hit, {}, gbox, True) == 2753
    assert fa.tele_head_top(d, img, hit, {}, gbox, False) is None  # the default read keeps its 100 px minimum
    fa.tele_early_heading = lambda *a, **k: (203, 2820, 454, 2830)  # rise 13 < box height 40
    assert fa.tele_head_top(d, img, hit, {}, gbox, True) is None
finally:
    fa.tele_early_heading = was

# TELE_HEAD_EARLIER: the loose read serves a 1969 page too; the default read still keeps its years.
d69 = types.SimpleNamespace(name="1969-09-10")
hit69, gbox69 = {"box": [311, 4175, 449, 4215]}, [250, 4300, 900, 4900]
try:
    fa.tele_early_heading = lambda *a, **k: (297, 3060, 598, 3096)
    assert fa.tele_head_top(d69, img, hit69, {}, gbox69, True) == 3050
    assert fa.tele_head_top(d69, img, hit69, {}, gbox69, False) is None
finally:
    fa.tele_early_heading = was
import fix_reasons
reason = fix_reasons.registered()["20261129_2359_tele_head_1969"]
row = {"edition": "GaleTelegraph1969UKEnglish/1969-09-10", "inputs": "x", "readAt": "2026-11-01T08:00:00+00:00",
       "verdicts": [{"lights": 30, "blank": {"1-across": "no reading laid a clue on it"}}]}
assert reason.due(row)
assert not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not reason.due(dict(row, edition="GaleTelegraph1971UKEnglish/1971-09-10"))
print("ok")
