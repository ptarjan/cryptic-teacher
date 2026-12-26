#!/usr/bin/env python3
"""Is the split of file_archive_org_puzzles.py ("fa") since a commit a pure move, and which pins keep what was read before it?

    python3 tools/pure_move.py BASE          # the checks, then the pins this tree needs; exits 1 when a check fails
    python3 tools/pure_move.py BASE --brief  # the checks only

BASE is the commit the split started from (after a rebase, the new origin/master: run it again, the keys are other ones).
Its tools/ is unpacked beside, and each tree answers for itself in a process of its own:

  - every public and private name fa had is there, bound to a value of the same type;
  - every module-level definition of BASE's fa stands once, in fa or a tools/fa_*.py, with the same syntax tree;
  - the scan keys, the solution key, the solved-grid key, the Listener's join key and the read keys, worked out by fa's own functions but over
    code_reach.named_code (which leaves out the module that holds a definition), are equal.

A key as filed (code_reach.key) hashes each definition with its module's name, so a move changes it though the code is the
same. The pins printed say which old key each new one stands for: a _SPLIT_FIX table, _SOLUTION_PINS and _SOLVED_PINS in fa
(scans, solution readings, solved grids) and code_pins.STANDS (the readKey of laptop_ocr and warm_first, the Listener's join_key). A _SPLIT_FIX's
"gale" key goes in prize_rescan's list too, or that paper's 2005-06 days are scanned again. The readKey covers _SOLVED_PINS:
write the pins in fa first, run this again, and take the STANDS line from that second run. "stand: yes" ends it.

ast.dump, so every key, differs between Python versions: run this with the queue's (3.12). It says so when BASE's own pins do
not name BASE's keys. code_reach's store does not tell the versions apart, so this uses one of its own."""
import ast
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FA = "file_archive_org_puzzles"
#: Edited on purpose by a split: the pins and what reads them, and scan_keys, which reads the Papers from their module.
EDITED = {"scan_keys", "paper_defs", "prize_rescan", "_SOLUTION_PINS", "_SOLVED_PINS"}
#: The definitions a read starts from (laptop_ocr.read_key, late_key), and others whose keys are asked for a cache.
ROOTS = ("read_edition", "scan_anywhere", "suspect_held_file")

ASK = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import code_reach as c, code_facts, file_archive_org_puzzles as fa, file_gale_listener as gl, laptop_ocr
code_facts.seed()
opaque, me = c.TRANSPORT + c.SIZING, fa.__name__
def keys():
    for kept in (fa._SCAN_KEYS, fa._SOLUTION_KEY):
        kept.clear()
    key = {p.key: n for n, p in vars(fa).items() if type(p) is fa.Paper and n.isupper()}
    scan, sized = fa.scan_keys(opaque), fa.scan_keys(c.TRANSPORT)
    fa.solution_key()
    return {"scan": {k: scan[n] for k, n in key.items()}, "sized": {k: sized[n] for k, n in key.items()},
            "join": c.key("file_gale_listener", set(gl.JOIN_CODE), opaque=(*c.TRANSPORT, "code_pins")),
            "solution": fa._SOLUTION_KEY[0], "solved": c.key(me, {"read_solution", "page"}, opaque=opaque),
            **{r: c.key(me, {r}, opaque=opaque) for r in %r}}
out = {"keys": keys(), "names": {n: type(v).__name__ for n, v in vars(fa).items()}, "solutionStands": fa.solution_key(),
       "readStands": laptop_ocr.read_key(), "joinStands": gl.join_key(),
       "solutionPins": fa._SOLUTION_PINS, "solvedPins": fa._SOLVED_PINS,
       "current": {p.key: sorted(fa.current_keys(p)) for p in vars(fa).values() if type(p) is fa.Paper}}
# _SOLVED_PINS is reached by a read, and pinning a split edits it: it says only that a kept reading stands.
c.key = lambda module, roots, texts=None, opaque=c.TRANSPORT: c.text_key_of(
    c.reach(module, roots, texts, opaque=opaque + (me + "._SOLVED_PINS",)))
out["code"] = keys()
print(json.dumps(out))
''' % (ROOTS,)


def ask(tools, store):
    """What the tree at `tools` says of itself: its keys, its keys with the modules left out ("code"), fa's names and pins."""
    r = subprocess.run([sys.executable, "-c", ASK, str(tools)], capture_output=True, text=True,
                       env={**os.environ, "XDG_CACHE_HOME": str(store)})
    if r.returncode:
        sys.exit(f"{tools}: {r.stderr[-3000:]}")
    return json.loads(r.stdout.splitlines()[-1])


def definitions(paths):
    """{name: [ast.dump of each module-level statement that defines it]} over the files `paths`."""
    out = {}
    for path in paths:
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                names = [n.id for t in (node.targets if isinstance(node, ast.Assign) else [node.target]) for n in ast.walk(t)
                         if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
            else:
                continue
            for name in names:
                out.setdefault(name, []).append(ast.dump(node))
    return out


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    base, fails = argv[0], []

    def check(what, wrong):
        print(f"{'FAIL' if wrong else 'ok  '} {what}" + (f": {wrong}" if wrong else ""))
        if wrong:
            fails.append(what)
    with tempfile.TemporaryDirectory(prefix="pure_move_") as tmp:
        tmp = Path(tmp)
        got = subprocess.run(["git", "-C", str(ROOT), "archive", base, "tools"], check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(tmp)], input=got, check=True)
        with ThreadPoolExecutor(2) as pool:
            was, now = pool.map(ask, (tmp / "tools", ROOT / "tools"), (tmp / "was", tmp / "now"))
        old = definitions([tmp / "tools" / f"{FA}.py", *sorted((tmp / "tools").glob("fa_*.py"))])
    new = definitions([ROOT / "tools" / f"{FA}.py", *sorted((ROOT / "tools").glob("fa_*.py"))])
    check("fa has every name it had, of the same type", sorted(n for n, t in was["names"].items() if now["names"].get(n) != t))
    check("each definition stands as it was, once", sorted(n for n in old if n not in EDITED and new.get(n) != old[n]))
    print("     new definitions:", ", ".join(sorted(set(new) - set(old))) or "none")
    for k in was["code"]:
        check(f"named_code is equal: {k}", [was["code"][k], now["code"][k]] if was["code"][k] != now["code"][k] else None)
    w, n = was["keys"], now["keys"]
    stands = was["solutionStands"] in was["solutionPins"].values() or was["solutionStands"] == w["solution"]
    check("BASE's pins know BASE's keys (else another Python made them)",
          None if stands and w["solution"] in was["solutionPins"] else f"{w['solution']} under Python {sys.version.split()[0]}")
    lost = {p: sorted(set(ks) - set(now["current"].get(p, ()))) for p, ks in was["current"].items()}
    lost = {p: ks for p, ks in lost.items() if ks}
    unpinned = [*lost, *(["solution"] if was["solutionStands"] != now["solutionStands"] else []),
                *(["solved"] if was["solvedPins"].get(w["solved"], w["solved"]) != now["solvedPins"].get(n["solved"], n["solved"]) else [])]
    unpinned += [k for k in ("readStands", "joinStands") if was[k] != now[k]]
    print("scans, solution readings, solved grids, warmed reads and Listener joins made before stand:", "yes" if not unpinned else f"NOT YET: {', '.join(unpinned)}")
    if "--brief" not in argv:
        print("_SPLIT_FIX = {")
        for p in sorted(w["scan"]):
            print(f'    "{p}": ("{w["scan"][p]}", "{w["sized"][p]}", "{n["scan"][p]}"),')
        print("}")
        print(f'_SOLUTION_PINS  "{n["solution"]}": "{was["solutionStands"]}",')
        print(f'_SOLVED_PINS    "{n["solved"]}": "{was["solvedPins"].get(w["solved"], w["solved"])}",')
        print(f'code_pins.STANDS  "{n["read_edition"]}": "{w["read_edition"]}",  # the readKey')
        print(f'code_pins.STANDS  "{n["join"]}": "{was["joinStands"]}",  # file_gale_listener.join_key')
        print(f'not pinned: the late titlers\' {w["scan_anywhere"]} -> {n["scan_anywhere"]}, suspect {w["suspect_held_file"]} -> {n["suspect_held_file"]}')
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
