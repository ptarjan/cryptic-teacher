"""COLUMN_GLUE: glue_suspect and the reason's due (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


vlm_alone = {"id": "times-1", "wrote": True, "complete": True, "readings": ["vlm", "ch"],
             "unparsed": {"ch": "x", "en5": "y", "times": "z"}}
loose = {"id": "times-2", "wrote": True, "complete": True, "readings": ["ch", "times", "vlm"], "looseLaid": 28,
         "imageDisagrees": "1-across: the enumeration reads as ['10'], the grid holds 8 letters"}
stray = {**loose, "readings": ["ch", "times"], "imageDisagrees": "clue [] names no light"}
vlm_loose = {**loose, "readings": ["en5", "vlm"], "imageDisagrees": "clue [] names no light"}
check("vlm alone", True, fa.glue_suspect(vlm_alone))
check("loose with a count off its light", True, fa.glue_suspect(loose))
check("a stray clue the readers laid is no glue", False, fa.glue_suspect(stray))
check("a list laid loosely from the VLM's reading", True, fa.glue_suspect(vlm_loose))
check("refused", False, fa.glue_suspect({**loose, "refused": "x"}))
import importlib.util
spec = importlib.util.spec_from_file_location("column_glue", Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261203_2359_column_glue.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
names = mod._carried()
check("list holds times-2185's edition", True, "GaleTimes1937UKEnglish/1937-02-16" in names)
check("list holds times-1752's edition (VLM reading laid loosely)", True, "GaleTimes1935UKEnglish/1935-09-24" in names)
check("list is not empty", True, len(names) > 500)
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
