"""TRIMMED_HELD / SUB_POOLED (times-940, 1933-02-10): a held clue the reread has only a neighbour's words out of is the held clue less
those words, the words no other clue has staying (plain script, no pytest)."""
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


def puzzle(**clues):
    return {"id": "times-0", "entries": [{"number": int(k.split("_")[0]), "direction": k.split("_")[1],
                                          "clue": {"text": t}} for k, t in clues.items()]}


held = puzzle(**{"5_down": "China town, to find bred in the.", "17_down": "Not what one likes to find bred in the bone.",
                 "8_down": "City famed for its dogs are in the war-good temper, ren already hidden",
                 "2_down": "Come along, the dogs are in the warren already hidden",
                 "9_down": "Tidy up the garden and mend fence, to find bred in the."})
reread = puzzle(**{"5_down": "China town.", "17_down": "Not what one likes to find bred in the bone.",
                   "8_down": "City famed good temper.", "2_down": "Come along, the dogs are in the warren already hidden",
                   "9_down": "Tidy up the garden."})
got = fa.trimmed_lights(held, reread)
check("the neighbour's run goes", "China town.", got.get("5-down"))
check("a clue the reread leaves is not trimmed", None, got.get("17-down"))
check("words no other clue has stay, the neighbour's go", "City famed for its good temper.", got.get("8-down"))
check("the reread's lost words stay", "Tidy up the garden and mend fence.", got.get("9-down"))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
