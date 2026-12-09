"""A held answer solutions.printed names is vouched like an annotated one (times-2464 26-across EDUCATE, 2026-12-09: annotationWithheld,
so no annotation; a page reread dropped it while its annotated siblings stood). Plain script, no pytest."""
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


def entry(number, direction, solution, **more):
    return {"number": number, "direction": direction, "length": len(solution), "solution": solution,
            "position": {"x": 0, "y": number}, "clue": {"text": "x"}, **more}


held = {"id": "times-0", "solutions": {"origin": "model", "printed": {"26-across": "EDUCATE", "1-down": "BAT"}},
        "entries": [entry(26, "across", "EDUCATE", annotationWithheld={"why": "w", "clue": "c"}),
                    entry(1, "down", "BAT"),
                    entry(2, "down", "TOE")]}
check("printed names it: vouched, annotation or none", {"26-across": "EDUCATE", "1-down": "BAT"},
      fa.vouched_held("times-0", held["entries"], fa.printed_named(held)))
check("not printed: bare", {}, fa.vouched_held("times-0", held["entries"]))
held["solutions"]["printed"]["1-down"] = "BIT"
check("printed names another word: not vouched", {"26-across": "EDUCATE"},
      fa.vouched_held("times-0", held["entries"], fa.printed_named(held)))
check("a reread silent on it leaves it standing", {"26-across": "EDUCATE"},
      fa.vouched_standing(held, {"2-down": "TOE"}))
check("a reread reading a different word does not", {},
      fa.vouched_standing(held, {"26-across": "ELEVATE"}))

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
