"""READ_TWICE_GIVEN: fa.twice_given names the wrong light of a held read_twice pair where a reread confirms the other and prints a clue
of its own; keep_held_clues takes it, improves-style counts hold, and nothing good is blanked (plain script, no pytest)."""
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


def page(*texts):
    es = [{"number": i + 1, "direction": "across", "length": 5, "position": {"x": 0, "y": 2 * i},
           "clue": {"text": t, "enumeration": "5"} if t is not None else {"text": "", "enumeration": "5"}} for i, t in enumerate(texts)]
    return {"id": "x-9", "number": 9, "source": {"acquiredBy": fa.TOOL}, "dimensions": {"cols": 15, "rows": 15}, "entries": es}


held = page("A girl in glass the company has since broken up", "A girl in glass", "Fixed allowance in proportion")
check("the held pair is found", [("1-across", "2-across")], fa.read_twice(held))
right = "In short, the company has since broken up"
check("the reread confirms 2, prints its own 1", {"1-across"},
      set(fa.twice_given(held, page(right, "A girl in glass", "Fixed allowance in proportion"))))
check("the reread confirms 1, prints its own 2", {"2-across"},
      set(fa.twice_given(held, page("A girl in glass the company has since broken up", "Cut it down to size", "Fixed allowance in proportion"))))
check("the reread repeats both: nothing", {}, fa.twice_given(held, page(held["entries"][0]["clue"]["text"], "A girl in glass", "x")))
check("the reread changes both: no light confirmed", {}, fa.twice_given(held, page(right, "Cut it down to size", "x")))
check("the reread leaves the wrong light blank: nothing is blanked", {}, fa.twice_given(held, page("", "A girl in glass", "x")))
check("the reread leaves the confirmed light blank", {}, fa.twice_given(held, page(right, "", "x")))
check("the reread's clue is the other's words again: no", {}, fa.twice_given(held, page("A girl in glass maybe", "A girl in glass", "x")))
check("a changed count is the reread's slip", {}, fa.twice_given(held, page(right, "A girl in glass", "x") | {"entries": [
    {**e, "clue": {**e["clue"], "enumeration": "6"} if e["number"] == 1 else e["clue"]} for e in page(right, "A girl in glass", "x")["entries"]]}))
check("no pair held, nothing given", {}, fa.twice_given(page("Large bird to study", "Fixed allowance"), page("Large bird to study it", "Other")))
check("no reread, nothing given", {}, fa.twice_given(held, {"entries": []}))

# keep_held_clues: the given light takes the reread's clue, the confirmed one and the third keep theirs
reread = page(right, "A girl in glass", "Fixed allowance in proportion")
kept = fa.keep_held_clues(reread, held)
check("the wrong light is not kept", False, "1-across" in kept)
check("the reread's clue stands on it", right, reread["entries"][0]["clue"]["text"])
# a reread that prints the held pair unchanged still keeps the held clues (no change)
same = page(held["entries"][0]["clue"]["text"], "A girl in glass", "Fixed allowance in proportion")
fa.keep_held_clues(same, held)
check("an unchanged reread keeps the held clue", held["entries"][0]["clue"]["text"], same["entries"][0]["clue"]["text"])
# improves(): the same counts filled, yet the reread that prints the wrong light its own clue replaces the file; one that does not, no
import json
import tempfile
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "x-9.json"
    path.write_text(json.dumps(held))
    check("improves: the reread gives the wrong light its clue", True, fa.improves(page(right, "A girl in glass", "Fixed allowance in proportion"), path))
    check("improves: an unchanged reread is none", False, fa.improves(page(held["entries"][0]["clue"]["text"], "A girl in glass", "Fixed allowance in proportion"), path))
    check("improves: a reread blanking the wrong light is none", False, fa.improves(page("", "A girl in glass", "Fixed allowance in proportion"), path))
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
