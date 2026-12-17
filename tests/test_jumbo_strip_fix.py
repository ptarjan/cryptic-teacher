"""STRIP_FIX of tools/gale_jumbo_read.py: a Jumbo page read with the VLM's columns asked and a light still blank for a reason the
VLM's clue lays on is read again once, now with the OCR of each strip the VLM saw as a second reader of its words
(plain script over made-up rows, no OCR, no VLM)."""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj

fails = []


def check(label, want, got):
    if want != got:
        fails.append(f"{label}: wanted {want!r}, got {got!r}")


# the 1011 and 879 shapes: lists found, the VLM asked, one light blank
row = {"file": "x", "version": gj.VERSION, "vlmColumns": 4, "agreed": 57, "lights": 58, "blank": ["7-down"],
       "why": {"7-down": "no clue read for it"}, "vlmPickFix": gj.VLM_PICK_FIX}
check("unstamped row due", True, gj.strip_due(row))
check("stamped row not due", False, gj.strip_due({**row, "stripFix": gj.STRIP_FIX}))
check("whole row not due", False, gj.strip_due({**row, "whole": True}))
check("refused row not due", False, gj.strip_due({**row, "refused": "no grid on the page"}))
check("no VLM asked not due", False, gj.strip_due({**row, "vlmColumns": 0}))
check("lists not found not due", False, gj.strip_due({**row, "agreed": 10}))
check("count-short blank not due", False, gj.strip_due({**row, "why": {"7-down": "its count (4) is short of the light's 6"}}))
check("no row not due", False, gj.strip_due(None))
check("a row of the VLM_PICK_FIX stamp's age is due too", True, gj.strip_due({k: v for k, v in row.items() if k != "vlmPickFix"}))

stamps = {"lostFix": 1, "lostMany": 1, "disputeFix": 1, "lostShort": 1, "vlmAllFix": 1, "printedFix": 1, "opensFix": 1, "resumeFix": 1,
          "hangFix": 1, "answerFix": 1, "maskFix": 1, "listFix": 1, "pickFix": 1, "headsFix": 1, "titleFix": 1, "columnFix": 1,
          "windowRead": 1, "positionFix": 1}
check("read_done sees it due", False, gj.read_done({**row, **stamps}))
check("read_done once stamped", True, gj.read_done({**row, **stamps, "stripFix": gj.STRIP_FIX}))
check("a page the VLM never saw is not due", True, gj.read_done({**row, **stamps, "vlmColumns": None}))

# the read lays the strips' OCR as a second reader and says so on the row
src = inspect.getsource(gj.read_one_page)
check("read_one_page asks vlm_mended for the strips' OCR", True, "strip_ocr=True" in src)
check("read_one_page stamps the row", True, 'verdict["stripFix"] = STRIP_FIX' in src)
if fails:
    print("\n".join(fails))
    sys.exit(1)
print("ok")
