"""TAIL_RUN_ON: split_run_on splits the last clue of a list at the next number up to one past the highest number the lists name, so a
Telegraph or Times grid's 37 and 38 across, run into 36's words, are clues of their own (plain script)."""
import importlib.util
from pathlib import Path

import _path  # puts tools/ on sys.path
import clue_repair

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def clue(number, text, enum=None):
    return {"tokens": [{number}], "text": text, "enums": {enum} if enum else set(), "see": None}


def heads(parsed, way):
    return [next(iter(c["tokens"][0])) for c in parsed[way]]


down = [clue(2, "Down clue here"), clue(9, "The kind of mother")]
parsed = {"across": [clue(1, "First clue"), clue(35, "Use oar"), clue(36, "Some little society 37 A gas")], "down": down}
got = clue_repair.split_run_on(parsed)[0]
check("37 across, run into 36's words, is split off", heads(got, "across") == [1, 35, 36, 37] and got["across"][3]["text"] == "A gas")
check("36's own words are kept", got["across"][2]["text"] == "Some little society")
two = {"across": [clue(1, "First clue"), clue(36, "Some little society 37 A gas 38 Another one here")], "down": down}
got = clue_repair.split_run_on(two)[0]
check("37 and 38 across, both run on, are both split off", heads(got, "across") == [1, 36, 37, 38])
low = {"across": [clue(1, "First clue"), clue(35, "Some little society 36 A gas")], "down": down}
check("a number up to 36 splits as before", heads(clue_repair.split_run_on(low)[0], "across") == [1, 35, 36])
far = {"across": [clue(1, "First clue"), clue(36, "Some little society 45 A gas")], "down": down}
check("a number past one more than the lists' highest is left in the words", heads(clue_repair.split_run_on(far)[0], "across") == [1, 36])
low_far = {"across": [clue(1, "First clue"), clue(12, "Some little society 40 A gas")], "down": down}
check("a tail number far past the lists' highest is left, as before", heads(clue_repair.split_run_on(low_far)[0], "across") == [1, 12])
whole = {"across": [clue(1, "First clue (5)", "5"), clue(37, "A gas", "3")], "down": down}
check("a list that was whole is not touched", clue_repair.split_run_on(whole)[0] == whole)
shared = {"across": [clue(1, "First clue"), clue(2, "Some little society 3 A gas")], "down": [clue(3, "Down three")]}
check("a number the other list has is not split at the tail (unchanged)", heads(clue_repair.split_run_on(shared)[0], "across") == [1, 2])
path = Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261231_2359_tail_run_on.py"
spec = importlib.util.spec_from_file_location("reasons_tail_run_on", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check("the reason lists its pages", len(mod.ids()) >= 20 and "telegraph-2255" in mod.ids())
check("a row with no inputs is not due", mod.due({}) is False and mod.due(None) is False)
raise SystemExit(1 if fails else 0)
