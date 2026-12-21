"""CUT_UNFILED: CUT_CLOSEUP's held file for a page with no corpus file is the page's unfiled copy (cut_held_path), the corpus file first;
the reread reason is due only for the pages of tools/data/cut_unfiled_pages.json read before its stamp. Pure, on a temp copy (plain script)."""
import importlib.util
import json
import os
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
here = os.path.dirname(os.path.abspath(__file__))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


old = fa.CROPS, dict(fa._HELD_PATH), fa.CUT_UNFILED
try:
    with tempfile.TemporaryDirectory() as tmp:
        fa.CROPS = Path(tmp)
        fa._HELD_PATH.clear()
        (Path(tmp) / "unfiled").mkdir()
        copy_at = Path(tmp) / "unfiled" / "telegraph-9999.json"
        same("no corpus file, no copy: none", None, fa.cut_held_path("telegraph", 9999))
        copy_at.write_text(json.dumps({"entries": []}))
        same("the unfiled copy stands for a page with no corpus file", copy_at, fa.cut_held_path("telegraph", 9999))
        same("a copy of another number is not it", None, fa.cut_held_path("telegraph", 9998))
        held = Path(tmp) / "telegraph-9999-filed.json"
        held.write_text("{}")
        fa._HELD_PATH["telegraph", 9999] = held
        same("the corpus file comes first", held, fa.cut_held_path("telegraph", 9999))
        fa._HELD_PATH["telegraph", 9999] = Path(tmp) / "gone.json"
        same("a corpus path with no file falls to the copy", copy_at, fa.cut_held_path("telegraph", 9999))
        fa.CUT_UNFILED = False
        same("switched off, the copy is not asked about", None, fa.cut_held_path("telegraph", 9999))
finally:
    fa.CROPS, fa.CUT_UNFILED = old[0], old[2]
    fa._HELD_PATH.clear()
    fa._HELD_PATH.update(old[1])

# the reread reason
spec = importlib.util.spec_from_file_location("cut_unfiled", os.path.join(here, "..", "tools", "reasons", "20261231_2359_zzzzzzzzzzzz_cut_unfiled.py"))
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)
pages = sorted(reason.PAGES)
same("pages are listed", True, len(pages) >= 10)
same("no row, not due", False, reason.due({}))
same("a page of the list read before the stamp is due", True,
     reason.due({"edition": pages[0], "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00"}))
same("the same page read after the stamp is not due", False,
     reason.due({"edition": pages[0], "inputs": "x", "readAt": "2999-01-01T00:00:00+00:00"}))
same("another page is not due", False,
     reason.due({"edition": "GaleTelegraph1900UKEnglish/1900-01-01", "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00"}))
print("ok" if not fails else f"{fails} failed")
assert not fails
