"""countless_tail: a count-less last clue is laid from two agreeing readings; one reading alone or a clashing one is not."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa

lengths = {"1-across": 5, "41-across": 7, "2-down": 4}
laid = {"1-across": ("An easy one", "5", None), "2-down": ("Another one here", "4", None)}
a = "40 Some other (5)\n41 A jam day beyond\nthe looking-glass.\n7 Die true (anag.)."
b = "41 A jam day beyond\nthe looking glass."
c = "41 Something else entirely"
out, blank = fa.countless_tail({"ch": a, "en5": b, "vlm": c}, laid, {"41-across": "x"}, lengths)
assert out["41-across"] == ("A jam day beyond the looking-glass.", "7", None) and not blank, out
out, blank = fa.countless_tail({"ch": a, "vlm": c}, laid, {"41-across": "x"}, lengths)
assert "41-across" in blank, "one reading alone must not lay"
print("ok")
