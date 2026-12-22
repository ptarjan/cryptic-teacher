#!/usr/bin/env python3
# Is the index built without the puzzle files the one a full checkout builds, and is a wrong one found out?
#
#     python3 tests/test_light_index.py
#
# A scratch repository of a few copied puzzles, at two commits. The rows of the first are kept (tools/row_cache.py);
# then the second's index is built twice from copies of that store: in a full clone, and by tools/light_index.py in a
# clone that has none of the puzzle files, with tools/light_puzzles.sh fetching what it asks for.
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
fails = 0


def check(name, ok, seen=""):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f"\n    {seen}"))
    fails += not ok


def git(root, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "maintenance.auto=false", *args],
                          cwd=root, check=True, capture_output=True, text=True).stdout


PROG = """
import os
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import puzzle_paths
puzzle_paths.PUZZLE_DIR = Path.cwd() / "puzzles"
import fetch_puzzle
fetch_puzzle.SIDECAR_LISTING_MIN = 0   # the sidecars listed off git, as over the whole corpus
import light_index
light_index.HASHES = Path(sys.argv[2])
light_index.FEW = int(os.environ.get("FEW", light_index.FEW))
if sys.argv[3] == "full":
    fetch_puzzle.reindex()
elif sys.argv[3] == "list":
    if sys.argv[4] == "git":
        light_index.look_to_git()
    for pid, path in sorted(puzzle_paths.folder_listing("times").items()):
        print("listed", pid, path.relative_to(Path.cwd()))
else:
    light_index.main(sys.argv[2:])
"""


def run(tree, store, *args, **env):
    done = subprocess.run([sys.executable, "-c", PROG, str(REPO / "tools"), str(store.parent / "hashes.json"), *args], cwd=tree,
                          capture_output=True, text=True, timeout=600,
                          env={**os.environ, "CT_ROWS_STORE": str(store), "CT_ALLOW_FULL_REINDEX": "1", "CT_SHIMS_WAIT": "true", **env})
    return done.returncode, done.stdout + done.stderr


def built(tree):
    """{path: bytes} of the index in `tree`."""
    at = tree / "puzzles"
    return {p.relative_to(at).as_posix(): p.read_bytes() for p in (at / "index.json", *(at / "idx").rglob("*")) if p.is_file()}


def fixture(tmp):
    """The repository, its two commits, and the puzzles the second changed."""
    origin = tmp / "origin"
    year = REPO / "puzzles/times/2018"
    held = [p for p in sorted(year.glob("times-*.json")) if p.with_suffix(".blog").exists()][:7]
    into = origin / "puzzles/times/2018"
    into.mkdir(parents=True)

    def file(p):
        for f in (p, p.with_suffix(".blog")):
            shutil.copy(f, into / f.name)
    for p in held[:6]:
        file(p)
    (origin / ".gitignore").write_text("puzzles/*.js\npuzzles/*.json\npuzzles/idx\nabbreviations.js\n")
    (origin / "index.html").write_text("home")
    git(origin, "init", "-qb", "master")
    git(origin, "config", "uploadpack.allowFilter", "true")
    git(origin, "config", "uploadpack.allowAnySHA1InWant", "true")
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "one")
    # The second commit: a puzzle edited, another's sidecar gone, one more deleted, one new.
    edited, bare, gone, new = held[0], held[1], held[2], held[6]
    puzzle = json.loads((into / edited.name).read_text(encoding="utf-8"))
    puzzle["entries"][0]["clue"]["text"] += " mended"
    (into / edited.name).write_text(json.dumps(puzzle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    git(origin, "rm", "-q", f"puzzles/times/2018/{bare.stem}.blog", f"puzzles/times/2018/{gone.name}", f"puzzles/times/2018/{gone.stem}.blog")
    file(new)
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "two")
    return origin, {edited.stem, bare.stem, new.stem}, {p.stem for p in held} - {gone.stem}


def main(tmp):
    origin, changed, names = fixture(tmp)
    tree = tmp / "tree"   # one path for every build: outside the repository a row is kept by its file's whole path

    def clone(commit, *how):
        git(tmp, "clone", "-q", *how, f"file://{origin}", str(tree))
        if how:
            git(tree, "sparse-checkout", "set", "--no-cone", "/*", "!/puzzles/")
        git(tree, "checkout", "-q", commit)

    def store(name, of=None):
        at = tmp / name / "rows.sqlite"
        at.parent.mkdir()
        if of:
            for f in of.parent.glob("rows.sqlite*"):
                shutil.copy(f, at.parent / f.name)
        return at

    first = store("first")
    clone("master~1")
    rc, said = run(tree, first, "full")
    check("the first commit's index is built", rc == 0, said)
    tree.rename(tmp / "one")

    clone("master")
    rc, said = run(tree, store("full", first), "full")
    check("and the second's, from its files", rc == 0, said)
    want = built(tree)
    shims = {p.name: hashlib.md5(p.read_bytes()).hexdigest()[:8] for p in (tree / "puzzles").glob("*.js")}
    check("it has every puzzle", set(shims) == {f"{n}.js" for n in names}, sorted(shims))
    listed = lambda how: [x for x in run(tree, first, "list", how)[1].splitlines() if x.startswith("listed ")]
    on_disk_list = listed("disk")
    check("a series' files are listed off the disk", len(on_disk_list) == len(names), on_disk_list)
    full = tmp / "two"
    tree.rename(full)

    # No puzzle file, no shim; the store and the sidecars' hashes of the first commit.
    rows = store("light", first)
    clone("master", "--no-checkout", "--filter=blob:none")
    (tree / "abbreviations.js").write_text("glossary")
    ask, tar = tmp / "ask", tmp / "light.tar"
    ask.mkdir()
    check("the light checkout has no puzzle", not (tree / "puzzles").exists())
    fetcher = subprocess.Popen(["bash", str(REPO / "tools/light_puzzles.sh"), str(ask)], cwd=tree, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={k: v for k, v in os.environ.items() if k != "TOKEN"})
    try:
        rc, said = run(tree, rows, "build", str(tar), CT_PUZZLE_ASK=str(ask))
    finally:
        (ask / "stop").touch()
        told = fetcher.communicate(timeout=60)[0]
    check("the index is built without them", rc == 0, said + told)
    got = built(tree)
    check("and is the full build's, byte for byte", got == want, sorted(k for k in got.keys() | want.keys() if got.get(k) != want.get(k)))
    on_disk = {p.stem for p in tree.glob("puzzles/times/2018/*.json")}
    check("having fetched the changed puzzles alone", on_disk == changed, (sorted(on_disk), sorted(changed), said))
    check("a series is listed off git, as a build with many rows to make asks (run 51185608972)", listed("git") == on_disk_list, listed("git"))
    unpacked = tmp / "unpacked"
    unpacked.mkdir()
    subprocess.run(["tar", "--zstd", "-xf", str(tar), "-C", str(unpacked)], check=True)
    note = json.loads((unpacked / "handed-index.json").read_text())
    check("what it hands on has the hash of each shim of the full build", note["hashes"] == shims)
    made = {f for f in note["files"] if f.endswith(".js") and f.startswith("puzzles/") and not f.startswith("puzzles/idx/")}
    check("and the shims of the changed puzzles", made == {f"puzzles/{n}.js" for n in changed}, made)
    tree.rename(tmp / "bare")

    # New code makes every row again: that is left to the full checkouts, and said.
    clone("master", "--no-checkout", "--filter=blob:none")
    none = tmp / "none.tar"
    rc, said = run(tree, store("empty"), "build", str(none), CT_PUZZLE_ASK=str(ask), FEW="3")
    check("too many files to fetch: none built, and the others told", rc == 0 and "files to fetch, and 3 is the most" in said and none.exists(), said)
    broken = tmp / "broken.tar"
    rc, said = run(tree, store("empty-again"), "build", str(broken), CT_PUZZLE_ASK=str(tmp / "no-such-folder"))
    check("a build that breaks fails, and the others are told there is none", rc != 0 and broken.exists(), said)
    shutil.rmtree(tree)

    # Held to a build from the files, in the full clone.
    full.rename(tree)
    rows = store("held", first)
    rc, said = run(tree, rows, "check", str(tar))
    check("a full checkout finds it to be its own", rc == 0 and "are the ones this checkout's files make" in said, said)
    check("and is left as it was", built(tree) == want)
    late = tmp / "late.tar"
    rc, said = run(tree, rows, "check", str(late), CT_LIGHT_WAIT=f"cp '{tar}' '{late}'")
    check("one that comes while it builds is the one it is held to", rc == 0 and "are the ones this checkout's files make" in said, said)
    index = unpacked / "puzzles/index.json"
    marred = json.loads(index.read_text(encoding="utf-8"))
    marred["puzzles"][0]["name"] += " (marred)"
    index.write_text(json.dumps(marred, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    subprocess.run(["tar", "--zstd", "-cf", str(tmp / "bad.tar"), "-C", str(unpacked), "."], check=True)
    rc, said = run(tree, rows, "check", str(tmp / "bad.tar"))
    check("one with a wrong row is found out, by name", rc != 0 and "1 row(s)" in said and marred["puzzles"][0]["file"] in said, said)
    file = tree / f"puzzles/times/2018/{min(names - changed)}.json"
    puzzle = json.loads(file.read_text(encoding="utf-8"))
    puzzle["entries"][0]["clue"]["text"] += " moved"
    file.write_text(json.dumps(puzzle, ensure_ascii=False), encoding="utf-8")
    rc, said = run(tree, rows, "check", str(tar))
    check("as is one that other files make", rc != 0 and file.stem in said, said)
    check("none at all is no failure", run(tree, rows, "check", str(tmp / "away.tar"))[0] == 0)
    check("nor is word that there is none", run(tree, rows, "check", str(none))[0] == 0)


with tempfile.TemporaryDirectory() as scratch:
    main(Path(scratch).resolve())
print(f"{fails} failure(s)" if fails else "all passed")
sys.exit(1 if fails else 0)
