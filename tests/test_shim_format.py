#!/usr/bin/env python3
# Does every shim put exactly browser_puzzle() into window.CRYPTIC_PUZZLES?
#
#     python3 tests/test_shim_format.py
#
# A shim packs each entry into an array (shims.pack_entry) and carries
# the JavaScript that unpacks it (shims.SHIM_UNPACK). The packer is
# Python and the unpacker is JavaScript, so nothing but this holds them to be
# inverses: every puzzle in the corpus, plus entries shaped to fall off the
# packed path, is written as a shim, evaluated the way the app and the Node
# harnesses evaluate one, and compared key for key with what Python says the
# browser should hold.
# Three slices (tests/_slices.py), each with every third puzzle of the sample.
# In CI a puzzle whose shim was found right is judged again when its file, what its shim draws on, the code of either
# side or Node moves (tests/_swept.py); the entries made up here and the fixtures are judged every time.
import _slices; _slices.start(__file__, globals(), slices=3)
import copy
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
import _swept
import fetch_puzzle as fp
import index_build
import puzzle_io
import shims
import shape_queue

STRIDE = 20
# The re-annotation list stands still while this runs: its files are not statted again for every puzzle (5 s of 24).
LISTED = shape_queue.stamp()
shape_queue.stamp = lambda: LISTED
#: This run's slice of the sample; slice 0 also has the made-up entries and the fixtures.
SLICE, SLICES = (int(x) for x in os.environ["CI_SLICE"].split("/"))

JS = r"""
const fs = require("fs"), path = require("path");
const dir = process.argv[2];
const sorted = (v) => Array.isArray(v) ? v.map(sorted)
  : v && typeof v === "object"
    ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v;
// The corpus's expected puzzles together outgrow one JS string (Node caps it near
// 512 MB), so "want" is read a line at a time, never whole.
function* lines(file) {
  const fd = fs.openSync(file, "r"), buf = Buffer.alloc(1 << 20);
  let rest = Buffer.alloc(0), got;
  while ((got = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
    rest = Buffer.concat([rest, buf.subarray(0, got)]);
    for (let nl; (nl = rest.indexOf(10)) >= 0; rest = rest.subarray(nl + 1)) {
      if (nl) yield rest.subarray(0, nl).toString("utf8");
    }
  }
  fs.closeSync(fd);
  if (rest.length) yield rest.toString("utf8");
}
const win = {};
let bad = 0, n = 0;
for (const line of lines(path.join(dir, "want"))) {
  const id = JSON.parse(line).id;
  new Function("window", fs.readFileSync(path.join(dir, "shims", id + ".js"), "utf8"))(win);
  const got = JSON.stringify(sorted(win.CRYPTIC_PUZZLES[id]));
  n++;
  // JavaScript lists whole-number keys first and by value ("2", "3", "10"), Python by their letters: both sides are
  // spelled by JavaScript before they are called different.
  if (got !== line && got !== JSON.stringify(sorted(JSON.parse(line))) && bad++ < 3) {
    let i = 0;
    while (got[i] === line[i]) i++;
    console.log(`  FAIL: ${id} unpacks differently at char ${i}:\n    want ${line.slice(i - 60, i + 60)}\n    got  ${got.slice(i - 60, i + 60)}`);
  }
}
if (bad) { console.log(`shim_format: ${bad} of ${n} shims do not unpack to browser_puzzle()`); process.exit(1); }
console.log(`shim_format: all ${n} shims unpack to browser_puzzle()`);
"""


def write_shims(out):
    (out / "shims").mkdir()
    # Already a view (it names its series, which no file stores), so browser_puzzle
    # takes it as given: the packer, not view(), is what these entries exercise.
    odd = {"id": "odd-1", "series": "odd", "number": 1, "dimensions": {"cols": 3, "rows": 3},
           "source": {"acquiredBy": "tests/test_shim_format.py", "url": "x"},
           # whole floats, which JavaScript spells as integers
           "drawn": [{"dashed": True, "points": [[1.0, -0.0], [1.5, 2.0]]}],
           "entries": [
               # packed, with extras
               {"number": 1, "direction": "across",
                "position": {"x": 0, "y": 0}, "length": 3,
                "clue": {"text": "A b", "enumeration": "3", "separators": [{"at": 1, "mark": ","}],
                         "italics": [{"at": 2, "length": 1}]},
                "solution": "ABC",
                "annotation": {"type": ["anagram"], "answer": "ABC",
                               "assembly": {"pieces": ["A"], "anagrams": [{"fodder": "CAB", "gives": "ABC"}]},
                               "features": {"joke": None}}},
               # packed, nothing extra, a clue that is only text (packed as the string)
               {"number": 2, "direction": "across",
                "position": {"x": 0, "y": 2}, "length": 3, "clue": {"text": "f", "enumeration": "3"}, "solution": "FGH"},
               # packed, a blank clue
               {"number": 1, "direction": "down",
                "position": {"x": 0, "y": 0}, "length": 3, "clue": {"missing": True}, "solution": None},
               # not packable: no position, an unknown direction, a string number
               {"number": 2, "direction": "down", "length": 3,
                "clue": {"text": "c", "enumeration": "3"}, "solution": "CDE"},
               {"number": 3, "direction": "sideways",
                "position": {"x": 1, "y": 1}, "length": 1, "clue": {"text": "d", "enumeration": "1"}, "solution": "D"},
               {"number": "4", "direction": "across",
                "position": {"x": 2, "y": 2}, "length": 1, "clue": {"text": "e", "enumeration": "1"}, "solution": "E"},
           ]}
    cases = [] if SLICE else [(Path(f"puzzles/{odd['id']}.json"), odd)]
    # The corpus is ~60k puzzles, more than CI's timeout allows at ~20 ms of
    # browser_puzzle each. The packer's branches depend on an entry's shape, which
    # every series repeats, so every STRIDE-th file (in sorted order, so the same
    # ones every run) stands for the rest.
    files = fp.puzzle_files()
    fixtures = sorted(Path("tools/fixtures/format-puzzles").rglob("*.json"))
    frozen = {f.stem for f in fixtures}
    global KEPT, KEYS
    KEPT = _swept.Kept(f"shim_format-{SLICE}", {"shims": {"shim_text", "browser_puzzle"}, "puzzle_io": {"read_puzzle_file"}}, __file__,
                       more=subprocess.run(["node", "--version"], capture_output=True, text=True, check=True).stdout)
    sample = [f for f in files[::STRIDE][SLICE::SLICES] if f.stem not in frozen]
    keys = {f: KEPT.key(f, *index_build.index_row_deps(f, {"id": f.stem})) for f in sample} if KEPT.at else {}
    for f in sample:
        if keys.get(f) in KEPT:
            KEPT.get(keys[f])
        else:
            cases.append((f, puzzle_io.read_puzzle_file(f)))
            KEYS.append(keys.get(f))
    print(f"shim_format: {len(sample)} puzzles of the corpus, {len(sample) - len(KEYS)} of them found right before, as they and the code are now")

    # The format fixtures (tools/fixtures/format-puzzles) join the corpus: a file
    # stores no name, series or derived annotation field, and browser_puzzle reads
    # annotation.view_puzzle(), so the browser gets every one of them. Their shims
    # below hold the JavaScript unpack to those derived fields too.
    bad = [] if len(fixtures) >= 4 else [f"found {len(fixtures)} format fixtures, want 4"]
    fixed = {}
    for path in fixtures:
        p = puzzle_io.read_puzzle_file(path)
        b = shims.browser_puzzle(p)
        bad += [f"{p['id']}: the file stores {k}" for k in ("name", "series") if k in p]
        bad += [f"{p['id']}: the browser gets no {k}" for k in ("name", "series") if not b.get(k)]
        anns = [(i, e["annotation"]) for i, e in enumerate(b["entries"]) if e.get("annotation")]
        bad += [] if anns else [f"{p['id']}: the browser gets no annotation"]
        bad += [f"{p['id']} entries[{i}]: the browser's annotation lacks {k}"
                for i, a in anns for k in ("type", "answer", "blocks") if not a.get(k)]
        bare = lambda e: {k: v for k, v in e.items() if k != "annotation"}
        bad += [f"{p['id']} entries[{i}]: differs outside its annotation"
                for i, (x, y) in enumerate(zip(p["entries"], b["entries"])) if bare(x) != bare(y)]
        print(f"shim_format: {p['id']} shows the browser its name, series and {len(anns)} derived annotations")
        fixed[p["id"]] = (path, p)
    if bad:
        print("  FAIL: " + "\n  FAIL: ".join(bad))
        sys.exit(1)
    # A fixture is a frozen copy of a corpus file: its shim takes that file's place
    # (shims are named by id), and one the corpus no longer holds is added.
    cases = [(path, p) for path, p in cases if p["id"] not in fixed] + ([] if SLICE else list(fixed.values()))
    global CASES
    CASES = cases
    # The corpus is tens of thousands of puzzles at ~20 ms of browser_puzzle each, so
    # a serial pass outlasts CI's timeout: fan it over every CPU, in file order.
    with multiprocessing.Pool(os.cpu_count() or 1) as pool, \
            open(out / "want", "w", encoding="utf-8") as want:
        for pid, shim, line in pool.imap(render, range(len(cases)), chunksize=64):
            (out / "shims" / f"{pid}.js").write_text(shim, encoding="utf-8")
            want.write(line)


CASES = []
#: The verdicts kept between runs, and the keys of those this run makes.
KEPT, KEYS = None, []


def render(i):
    """(id, shim text, expected line) of CASES[i]; browser_puzzle runs once."""
    path, puzzle = CASES[i]
    browsed = shims.browser_puzzle(puzzle)
    line = json.dumps(browsed, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")) + "\n"
    real = shims.browser_puzzle
    shims.browser_puzzle = lambda _p: copy.deepcopy(browsed)
    try:
        return puzzle["id"], shims.shim_text(path, puzzle), line
    finally:
        shims.browser_puzzle = real


with tempfile.TemporaryDirectory() as tmp:
    os.chdir(REPO)
    write_shims(Path(tmp))
    status = subprocess.run(["node", "-", tmp], input=JS, text=True).returncode
    if status == 0:
        for key in KEYS:
            KEPT.put(key)
        KEPT.save()
    sys.exit(status)
