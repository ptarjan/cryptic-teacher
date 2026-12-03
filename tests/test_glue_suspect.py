"""COLUMN_GLUE: glue_suspect and carried_ids (plain script, no pytest)."""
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
stray = {**loose, "imageDisagrees": "clue [] names no light"}
check("vlm alone", True, fa.glue_suspect(vlm_alone))
check("loose with a count off its light", True, fa.glue_suspect(loose))
check("a stray clue is no glue", False, fa.glue_suspect(stray))
check("refused", False, fa.glue_suspect({**loose, "refused": "x"}))
held = {"id": "times-1", "wrote": True, "complete": True, "answersOnly": True, "readings": ["held"]}
check("verdict row", {"times-1"}, fa.carried_ids({"verdicts": [vlm_alone]}))
check("answers-only row keeps the mark", {"times-1"}, fa.carried_ids({"verdicts": [held], "glueSuspect": ["times-1"]}))
check("a full reread drops it", set(), fa.carried_ids({"verdicts": [{**vlm_alone, "unparsed": {}}], "glueSuspect": ["times-1"]}))
check("no mark, no carry", set(), fa.carried_ids({"verdicts": [held]}))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
