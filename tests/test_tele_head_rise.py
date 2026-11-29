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
print("ok")
