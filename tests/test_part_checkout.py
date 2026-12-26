#!/usr/bin/env python3
# In a checkout with some of the puzzles, does every way of reading another fail the run?
#
#     python3 tests/test_part_checkout.py
#
# In a made-up repo of a few puzzles, checked out as a shard of tests.yml does it (tools/part_checkout.py): a listing says
# what it says in a full checkout; a script that reads an absent puzzle fails tools/run_scripts.py's run and is named,
# also when it swallows the error, reads it in a child, through a copy or a link, or by a glob in any of three languages;
# git still has every puzzle, and calls none of them changed.
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from _check import got_want_below_repr as check, fails

REPO = Path(__file__).resolve().parent.parent


def sh(root, *cmd, stdin=None):
    done = subprocess.run(cmd, cwd=root, input=stdin, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


NAMES = ["puzzles/.gitattributes", "puzzles/a/1990/a-1.blog", "puzzles/a/1990/a-1.json", "puzzles/a/1991/a-2.json",
         "puzzles/b/1990/b-1.json", "puzzles/b/1990/b-2.json", "puzzles/c/undated/c-1.json"]
# Each reads a puzzle that is not there, and ends 0 whatever it finds.
READS = {
    "by_open.py": "try: open('puzzles/b/1990/b-1.json').read()\nexcept Exception: pass",
    "by_parse.py": "import json\ntry: json.load(open('puzzles/b/1990/b-1.json'))\nexcept ValueError: pass",
    "by_glob.py": "import glob\nfor f in glob.glob('puzzles/**/*.json', recursive=True): open(f, 'rb').close()",
    "by_walk.py": "import os\nfor d, _, fs in os.walk('puzzles'):\n  for f in fs: os.close(os.open(os.path.join(d, f), os.O_RDONLY))",
    "by_map.py": "import mmap\nwith open('puzzles/c/undated/c-1.json', 'rb') as f: mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ)",
    "by_copy.py": "import os, shutil\nshutil.copytree('puzzles', os.environ['TMPDIR'] + '/p')",
    "by_child.py": "import subprocess\nsubprocess.run('cat puzzles/b/1990/b-1.json > /dev/null; true', shell=True)",
    "by_grep.sh": "grep -rlF nothing-says-this puzzles || true",
    "by_find.sh": "find puzzles -name '*.json' -exec cat {} + > /dev/null 2>&1 || true",
    "by_shell.sh": "for f in puzzles/*/*/*.json; do head -c 1 \"$f\" > /dev/null || true; done",
    "by_link.sh": "cp -al puzzles \"$TMPDIR/p\"; cat \"$TMPDIR\"/p/c/undated/c-1.json > /dev/null",
    "by_stream.js": "const fs = require('fs'); for (const f of fs.readdirSync('puzzles/b/1990')) { try { JSON.parse(fs.readFileSync('puzzles/b/1990/' + f)) } catch {} }",
    "by_late.sh": "(sleep 0.3; cat puzzles/b/1990/b-2.json) > /dev/null",
}
# Each asks only what the names or git can say, or reads what is there.
ASKS = {
    "by_names.py": "import glob, os\nfound = glob.glob('puzzles/*/*/*.json')\nassert len(found) == 5, found\nassert all(os.path.isfile(f) for f in found)",
    "by_held.sh": "test \"$(find puzzles -type f | wc -l)\" = 7 && cat puzzles/a/1990/a-1.json puzzles/a/1991/a-2.json | grep -c held",
    "by_git.sh": "git show HEAD:puzzles/b/1990/b-1.json | grep -q held && test -z \"$(git status --porcelain)\" && git diff --quiet HEAD && test \"$(git ls-files puzzles | wc -l)\" = 7",
    "by_names.js": "if (require('fs').readdirSync('puzzles/b/1990').length !== 2) process.exit(1)",
}


def repo(tmp, name, scripts):
    root = Path(tmp) / name
    (root / "tools").mkdir(parents=True)
    (root / "tests").mkdir()
    for tool in ("run_scripts.py", "part_checkout.py", "gitio.py"):
        shutil.copy(REPO / "tools" / tool, root / "tools")
    for path in NAMES:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(f'{{"held": "{path}"}}\n' if path.endswith("json") else "\n")
    (root / "index.html").write_text("page")
    (root / ".gitignore").write_text("__pycache__/\n")
    for script, body in scripts.items():
        (root / "tests" / script).write_text(body + "\n")
    (root / "tests/part_puzzles.txt").write_text(
        "# a comment\n@all-a: puzzles/a/\n" + "".join(f"tests/{s}: @all-a\n" for s in scripts) + "tests/sliced.py 1/2: puzzles/b/1990/b-2\ntests/bare.py: puzzles/a/*.json\n"
        "tests/half.py 0/2: every:2+0\ntests/half.py 1/2: every:2+1\n")
    for cmd in (["init", "-q", "-b", "master"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "all"]):
        subprocess.run(["git", *cmd], cwd=root, check=True)
    return root


def part(root, scripts):
    """The checkout again, as a shard has it: nothing but .git and the tool, then the tree, then the puzzles."""
    for path in root.iterdir():
        if path.name not in (".git", "tools"):
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    (root / ".git/index").unlink()
    tool = [sys.executable, "tools/part_checkout.py"]
    first = sh(root, *tool, "tree", "HEAD")
    gone = not (root / "puzzles").exists() and (root / "tests/part_puzzles.txt").exists()
    return first, gone, sh(root, *tool, "puzzles", stdin="".join(f"tests/{s}\n" for s in scripts))


def run(root, *scripts, more=()):
    return sh(root, sys.executable, "tools/run_scripts.py", "--jobs", "2", *more, stdin="".join(f"tests/{s}\n" for s in scripts))


with tempfile.TemporaryDirectory() as tmp:
    full = repo(tmp, "full", {**READS, **ASKS})
    code, out = run(full, *READS, *ASKS)
    check("in a full checkout every one of the scripts passes", (code, "absent" in out), (0, False))

    root = repo(tmp, "part", {**READS, **ASKS})
    first, gone, second = part(root, ASKS)
    check("the tree comes without the puzzles", (first[0], gone), (0, True))
    check("and then those of the table", (second[0], second[1].split(";")[0]), (0, "4 puzzle file(s) checked out for 4 script(s)"))
    check("the names are those of the commit", sorted(str(p.relative_to(root)) for p in (root / "puzzles").rglob("*") if p.is_file()), sorted(NAMES))
    check("a puzzle that is there is whole", (root / "puzzles/a/1991/a-2.json").read_text(), '{"held": "puzzles/a/1991/a-2.json"}\n')
    code, out = run(root, *ASKS)
    check("scripts that read what is there, list all, or ask git pass", (code, "(absent puzzles are watched: 2 folders, 0 opened)" in out), (0, True))
    if code:
        print(out)
    for script in READS:
        code, out = run(root, script)
        named = [line for line in out.splitlines() if "was opened and is not checked out" in line]
        check(f"{script}: the run fails and names it", (code, bool(named), f"running then: tests/{script}" in out), (1, True, True))
        check(f"{script}: by its own word it had passed", f"tests/{script} (" in out and ", exit 0, " in out, True)

    code, out = sh(root, sys.executable, "tools/part_checkout.py", "whole")
    check("the rest is checked out after all", (code, (root / "puzzles/b/1990/b-1.json").read_text()), (0, '{"held": "puzzles/b/1990/b-1.json"}\n'))
    check("and then every script passes, with the watch still on", (run(root, *READS, *ASKS)[0], sh(root, "git", "status", "--porcelain")), (0, (0, "")))

    # The fast tier's checkout: a few puzzles, and nothing of the others. A sweep would pass on those, and fails the run.
    asks = {"by_path.py": "import os\nopen('puzzles/a/1990/a-1.json').close()\nassert os.listdir('puzzles/a')",
            "by_missing.py": "open('puzzles/b/1990/b-1.json')"}
    root = repo(tmp, "light", {**READS, **asks})
    shutil.rmtree(root / "puzzles/b")
    shutil.rmtree(root / "puzzles/c")
    (root / "tests/light_puzzles.txt").write_text("# a comment\nlists: tests/by_walk.py\n/puzzles/a/1990/a-1.json\n")
    light = ("--light", "tests/light_puzzles.txt")
    code, out = run(root, "by_path.py", "by_walk.py", more=light)
    check("one that opens a puzzle by name passes, and one that may list them", (code, "2 script(s) passed" in out), (0, True))
    if code:
        print(out)
    for script in ("by_glob.py", "by_copy.py", "by_grep.sh", "by_find.sh", "by_shell.sh"):
        code, out = run(root, script, more=light)
        check(f"{script}: a sweep fails the run, once, and names it", (code, "FAILED: 1\n" in out, f"running then: tests/{script}\n" in out, "tests/corpus_tier.txt" in out),
              (1, True, True, True))
        check(f"{script}: by its own word it had passed there", f"tests/{script} (" in out and ", exit 0, " in out, True)
    check("a puzzle that is not there is no file", run(root, "by_missing.py", more=light)[0], 1)

    # What the table leaves out, or gets wrong, stops the checkout.
    root = repo(tmp, "wrong", {"x.py": "pass"})
    _, _, (code, out) = part(root, ["y.py"])
    check("a script the table does not list is refused", (code, "does not say which puzzles these read: tests/y.py" in out), (1, True))
    _, _, (code, out) = part(root, ["bare.py"])
    check("a folder's puzzles come without their sidecars", (code, out.split(";")[0], (root / "puzzles/a/1990/a-1.blog").read_text()[:15]),
          (0, "3 puzzle file(s) checked out for 1 script(s)", "NOT CHECKED OUT"))
    shutil.rmtree(root / ".git/ct-absent")
    _, _, (code, out) = part(root, ["sliced.py 1/2"])
    check("a slice has its own line", (code, out.split(";")[0]), (0, "2 puzzle file(s) checked out for 1 script(s)"))
    shutil.rmtree(root / ".git/ct-absent")
    _, _, (code, out) = part(root, ["sliced.py 0/2"])
    check("and the other slice, without one, is refused", code, 1)
    for half, there in (("0/2", ["a/1990/a-1.blog", "a/1990/a-1.json", "b/1990/b-1.json", "c/undated/c-1.json"]),
                        ("1/2", ["a/1991/a-2.json", "b/1990/b-2.json"])):
        shutil.rmtree(root / ".git/ct-absent", ignore_errors=True)   # there already, unless the step before was refused
        _, _, (code, out) = part(root, [f"half.py {half}"])
        held = [name for name in sorted(NAMES)[1:] if "NOT CHECKED OUT" not in (root / name).read_text()]
        check(f"half {half} of the puzzles in order, with their sidecars", (code, held), (0, [f"puzzles/{name}" for name in there]))
    table = root / "tests/part_puzzles.txt"
    for said, why in (("tests/x.py: puzzles/d/", "names puzzles this commit does not have: puzzles/d/"),
                      ("tests/x.py: every:9+9", "names puzzles this commit does not have: every:9+9"),
                      ("tests/x.py: every:0+1", "not a folder or a puzzle"),
                      ("tests/x.py: puzzles/a/1990/a-9", "names puzzles this commit does not have"),
                      ("tests/x.py: @none", "names @none"), ("tests/x.py: puzzles/", "not a folder or a puzzle"), ("tests/x.py", "no colon")):
        table.write_text(said + "\n")
        code, out = sh(root, sys.executable, "tools/part_checkout.py", "puzzles", stdin="tests/x.py\n")
        check(f"refused: {said}", (code, why in out), (1, True))

print("part_checkout: all checks passed" if not fails else f"part_checkout: {len(fails)} FAILED")
sys.exit(1 if fails else 0)
