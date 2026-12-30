#!/usr/bin/env python3
# A clue typed anagram gets the anagram ring: app.js deals the whole-answer
# anagram's fodder, else the longest part-anagram's, and the validator warns
# (ratcheted as assembly.anagrams) when a clue typed anagram names no fodder.
#
#     python3 tests/test_anagram_ring.py
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

import validate_annotations as v
from _check import plain as check, fails


def warns(ann):
    w = []
    v.check_anagram_has_fodder("1A", ann, w)
    return w


check("typed anagram with no assembly.anagrams warns",
      len(warns({"type": ["anagram", "container"]})) == 1)
check("typed anagram with a part-anagram is fine",
      warns({"type": ["anagram", "container"],
             "assembly": {"anagrams": [{"fodder": "CODHE", "gives": "CHOED"}]}}) == [])
check("a cycling clue's permutation in assembly.anagrams needs no anagram type",
      warns({"type": ["cycling"], "assembly": {"anagrams": [{"fodder": "SEAT", "gives": "EATS"}]}}) == [])
w = warns({"type": ["anagram"]})
check("the warning is counted by the assembly.anagrams ratchet",
      v.count_backlog(w)["assembly.anagrams"] == 1)
check("over the puzzle's allowance it is an error",
      v.backlog_errors("p-1", w, {"assembly.anagrams": {}}) != [])
check("within the allowance it is not",
      v.backlog_errors("p-1", w, {"assembly.anagrams": {"p-1": 1}}) == [])
if fails:
    sys.exit(1)

JS = r"""
const src = require("./tools/app_src").read(".");
const wp = src.indexOf("  const wpLetters"), s = src.indexOf("  function ringAnagram"), e = src.indexOf("function ringFodder");
// wpLetters asks ownLetters of a text with no A-Z letter, which reads ALPHABETS.
const lift = (from, to) => { const i = src.indexOf(from); return src.slice(i, src.indexOf(to, i) + to.length); };
const own = lift("  const ALPHABETS = {", "\n  };\n") + lift("  function ownLetters", "\n  }\n");
const f = new Function(own + src.slice(wp, src.indexOf("\n", wp)) + "\n" + src.slice(s, src.indexOf("\n  }\n", e) + 4) + "; return { ringFodder };")();
let fails = 0;
const check = (name, got, want) => {
  const ok = got === want; fails += !ok;
  console.log((ok ? "ok   " : "FAIL ") + name + (ok ? "" : ` (got ${got})`));
};
check("a whole-answer anagram deals its fodder",
  f.ringFodder({ answer: "ORDNELSON", assembly: { anagrams: [{ fodder: "LONDONERS", gives: "ORDNELSON" }] } }), "LONDONERS");
check("a part-anagram deals its fodder (CHO(MP)ED)",
  f.ringFodder({ answer: "CHOMPED", assembly: { anagrams: [{ fodder: "COD HE", gives: "CHOED" }] } }), "CODHE");
check("the whole-answer anagram wins over a longer part",
  f.ringFodder({ answer: "ABCDE", assembly: { anagrams: [{ fodder: "ZYXWVUT", gives: "TUVWXYZ" }, { fodder: "EDCBA", gives: "ABCDE" }] } }), "EDCBA");
check("no anagram, no fodder", f.ringFodder({ answer: "X" }), "");
check("a Greek anagram deals its own letters",
  f.ringFodder({ answer: "ΝΗΣΙΣ", assembly: { anagrams: [{ fodder: "ΣΗΣ ΙΝ", gives: "ΝΗΣΙΣ" }] } }), "ΣΗΣΙΝ");
process.exit(fails ? 1 : 0);
"""
sys.stdout.flush()
sys.exit(subprocess.run(["node", "-"], input=JS, text=True).returncode)
