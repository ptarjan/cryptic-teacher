#!/usr/bin/env python3
# A fill is mended by a patch file, not by a script the run's shell would refuse.
#
#     python3 tests/test_fill_patch.py
#
# apply_solution.merge_patch merges {entry: {field: value}} into a fill; scan_crop's
# command line answers "no crop" and --help with exit 0 (a non-zero exit was a failed
# tool call in every annotation session that asked).
import io
import contextlib
import _path  # puts tools/ on sys.path
import apply_solution as S
import scan_crop

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


fill = {"1-across": {"answer": "COPE", "definition": "Manage"}, "2-down": "DIG", "3-down": {"answer": "X"}}
S.merge_patch(fill, {"3-down": {"definition": "It's an \"x\" {y}"}, "2-down": {"definition": "Excavate"},
                     "1-across": {"definition": None}, "4-down": "OAK"})
check("a field is added to a dict entry", fill["3-down"] == {"answer": "X", "definition": "It's an \"x\" {y}"})
check("a bare-string entry keeps its answer when a field is added", fill["2-down"] == {"answer": "DIG", "definition": "Excavate"})
check("null removes a field", fill["1-across"] == {"answer": "COPE"})
check("a string is a whole new entry", fill["4-down"] == "OAK")
S.merge_patch(fill, {"4-down": None})
check("null drops an entry", "4-down" not in fill)

out = io.StringIO()
with contextlib.redirect_stdout(out):
    code = scan_crop.main(["--help"])
check("scan_crop --help exits 0", code == 0 and "scan_crop.py" in out.getvalue())
def no_scan(pid):
    raise scan_crop.NoCrop(f"{pid} was not filed off an archive.org scan")


scan_crop.crop = no_scan
out = io.StringIO()
with contextlib.redirect_stdout(out):
    code = scan_crop.main(["nosuch-1"])
check("scan_crop on a puzzle with no scan answers on stdout and exits 0", code == 0 and "no crop" in out.getvalue())

raise SystemExit(1 if fails else 0)
