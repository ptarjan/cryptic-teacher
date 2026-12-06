"""fa.foreign_cleared: a held file that holds another held puzzle's answers at the same lights (a reading off the neighbour's
grid, a heading read as two numbers) has them blank; a file with no such owner, a hand-read or annotated light, and a file
keyed by a blog's write-up stay whole. Pure on made-up files in a temp dir."""
import copy
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


WORDS = ["QUIXOTRY", "ZEPHYRUS", "JUMBLEXT", "WHIZKIDS", "FJORDING", "SPHYNXES"]


OWNER_CLUES = ["Weather vane atop spire", "Dog chasing tail round oven", "Fruit sold by Ned", "Cheese on toast",
               "Old boat sinking fast", "Hasty retreat in rain", "Mountain pass guard", "River crossing point"]
MY_CLUES = ["Gardener's tool, heavy", "Sailor sees island", "Fine wine, drunk quietly", "Stone from quarry near here",
            "Quick reply from Sue", "Tea party in town", "Metal worker upset", "Winter sport in Alps"]


def puzzle(pid, words, clue_tag):
    entries = []
    for i, w in enumerate(words):
        entries.append({"number": str(i + 1), "direction": "across", "position": {"x": 0, "y": 2 * i}, "length": len(w),
                        "clue": {"text": f"{clue_tag[i % len(clue_tag)]} ({len(w)})"}, "solution": w})
    return {"id": pid, "entries": entries, "source": {"acquiredBy": fa.TOOL}}


tmp = Path(tempfile.mkdtemp())
owner = puzzle("tst-6", WORDS + ["MAXIMILLY", "QUARTZOID"], OWNER_CLUES)  # two lights more: the held file is not a whole twin


def held(words, path=None, **extra):
    p = {**puzzle("tst-5", words, MY_CLUES), **extra}
    path = path or tmp / "tst-5.json"
    path.write_text(json.dumps(p))
    return path


def clear(path, load=None):
    verdict = {}
    got = fa.foreign_cleared(verdict, {"id": "tst-5"}, "tst", path, load=load or (lambda pid: copy.deepcopy(owner) if pid == "tst-6" else None))
    return got, verdict


got, verdict = clear(held(WORDS))
same("every answer the owner holds at the same lights is cleared", [True] * len(WORDS), [e["solution"] is None for e in got["entries"]])
same("the verdict lists the lights", len(WORDS), len(verdict["foreignCleared"]))

got, verdict = clear(held(WORDS[:5] + ["OTHERWORD"]))
same("five of six shared: those five go, the sixth stays", [True] * 5 + [False], [e["solution"] is None for e in got["entries"]])

got, verdict = clear(held(["AAAAAAAA", "BBBBBBBB", "CCCCCCCC", "DDDDDDDD", "EEEEEEEE", "FFFFFFFF"]))
same("answers the owner does not hold are left whole", None, got)

got, verdict = clear(held(WORDS, solutions={"blog": {}}))
same("a blog's write-up is left whole", None, got)

same("no owner held: left whole", None, clear(held(WORDS), load=lambda pid: None)[0])
same("no held file: nothing", None, fa.foreign_cleared({}, {"id": "tst-5"}, "tst", tmp / "none.json", load=lambda pid: None))

if fails:
    raise SystemExit(1)
print("ok")
