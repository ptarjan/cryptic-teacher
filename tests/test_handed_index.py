#!/usr/bin/env python3
# Does a job that takes the index another job of its run built end with that very index, and refuse any other?
#
#     python3 tests/test_handed_index.py
#
# Two made-up checkouts of one commit: one builds an index (files written by hand here) and packs it, the other takes
# it (tools/handed_index.py). Then the wait for it (tools/cache_bg.sh, CB_POLL) against a stand-in for actions/cache,
# and tools/ci_corpus_index.sh choosing between the two: it builds its own whenever the handed one is not taken.
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import handed_index as H

fails = 0
OLD = 1_700_000_000   # when the deploy's shims were written


def check(name, ok, seen=""):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f"\n    {seen}"))
    fails += not ok


def git(root, *args):
    # No upkeep behind the commit: it is detached, and the folder is copied while it still runs.
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "maintenance.auto=false", *args], cwd=root, check=True, capture_output=True)


def put(path, text, at=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if at:
        os.utime(path, (at, at))


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".git/" not in p.as_posix()}


def restored(root):
    """The shims the deploy's cache brings: a-1 to a-3, and one whose puzzle is gone."""
    for name in ("a-1", "a-2", "a-3", "gone-9"):
        put(root / "puzzles" / f"{name}.js", f"old {name}", OLD)


def built(root):
    """What an index build leaves: a-2's shim is new, a-1's and a-3's are vouched for by the record."""
    restored(root)
    put(root / "puzzles/a-2.js", "newer a-2")
    put(root / "puzzles" / H.shim_record.RECORD, json.dumps({f"{n}.js": [
        hashlib.md5(f"old {n}".encode()).hexdigest()[:8], len("old a-1"), OLD] for n in ("a-1", "a-2", "a-3")}))
    put(root / "puzzles/index.json", json.dumps({"puzzles": [{"file": "a-1.js"}, {"file": "a-2.js"}], "unlisted": [{"file": "a-3.js"}]}))
    put(root / "puzzles/idx/head-live.json", "head")
    put(root / "puzzles/idx/part/1.json", "part")
    put(root / "abbreviations.js", "glossary")


def taken(tar, root, make=lambda names: {}):
    """Why `take` refused, or ""."""
    try:
        H.take(tar, root, make)
        return ""
    except H.Unfit as err:
        return str(err)


def handing(tmp):
    one = tmp / "one"
    put(one / "puzzles/a/2020/a-1.json", "{}")
    put(one / ".gitignore", "*.js\nindex.json\nidx\nshims.md5.json\n")
    git(one, "init", "-q")
    git(one, "add", ".")
    git(one, "commit", "-qm", "one")

    def another(name):
        shutil.copytree(one, tmp / name)
        restored(tmp / name)
        return tmp / name

    two, moved, short, later, again, older = map(another, ("two", "moved", "short", "later", "again", "older"))
    built(one)
    tar = tmp / "handed.tar"
    H.pack(tar, one)
    inside = subprocess.run(["tar", "--zstd", "-tf", tar], capture_output=True, text=True, check=True).stdout.split()
    check("a shim the record does not vouch for travels, the others do not",
          "puzzles/a-2.js" in inside and "puzzles/a-1.js" not in inside and "puzzles/a-3.js" not in inside, inside)

    soon = time.time() + 5   # a checkout that wrote its sources after the index was made
    os.utime(two / "puzzles/a/2020/a-1.json", (soon - 5, soon - 5))
    check("it is taken", taken(tar, two) == "")
    check("every file is the builder's, and the shim of no puzzle is gone", tree(two) == tree(one),
          {k for k in tree(two).keys() | tree(one).keys() if tree(two).get(k) != tree(one).get(k)})
    check("and it is newer than the sources", all((two / f).stat().st_mtime >= soon - 5 for f in ("puzzles/index.json", "puzzles/idx/head-live.json")))

    # A deploy saved its shims between the two restores.
    put(again / "puzzles/a-1.js", "old a-1", OLD + 60)
    check("a shim of another time and the same bytes is the builder's", taken(tar, again) == "" and tree(again) == tree(one))
    check("and has the recorded time from here on", (again / "puzzles/a-1.js").stat().st_mtime == OLD)
    put(older / "puzzles/a-1.js", "older a-1", OLD - 60)
    (older / "puzzles/a-3.js").unlink()
    asked = []

    def make(names):
        asked.extend(names)
        return {n: f"old {n[:-3]}" for n in names}

    check("an older shim and a missing one are written here", taken(tar, older, make) == "" and tree(older) == tree(one), asked)
    check("and no other is", asked == ["a-1.js", "a-3.js"], asked)

    def refused(name, root, tar, why, make=lambda names: {}):
        before = tree(root)
        said = taken(tar, root, make)
        check(f"refused, and nothing touched: {name}", why in said and tree(root) == before, said)

    put(moved / "puzzles/a-3.js", "old a-X", OLD + 60)   # the restore brought another deploy's shims
    refused("a shim here is not the one it was built with", moved, tar, "1 shim(s) here are not the ones it was built with, a-3.js")
    refused("one that is written here and comes out different", moved, tar, "a-3.js", lambda names: {n: "old a-Y" for n in names})
    (short / "puzzles/a-1.js").unlink()
    refused("a shim is missing here", short, tar, "a-1.js for one")
    git(later, "commit", "-qm", "two", "--allow-empty")
    refused("another commit's", later, tar, "built at")
    cut = tmp / "cut.tar"
    cut.write_bytes(tar.read_bytes()[:-40])
    refused("a file that stops short", short, cut, "unreadable")
    part = tmp / "part"
    part.mkdir()
    subprocess.run(["tar", "--zstd", "-xf", tar, "-C", part], check=True)
    (part / "puzzles/idx/part/1.json").unlink()
    subprocess.run(["tar", "--zstd", "-cf", tmp / "part.tar", "-C", part, H.MANIFEST, "abbreviations.js", "puzzles"], check=True)
    refused("one of its files is not in it", short, tmp / "part.tar", "puzzles/idx/part/1.json for one")


def light(tmp):
    """The index of a job that had no shims (tools/light_index.py): it has their hashes, and each taker holds its own to them."""
    one = tmp / "one"
    put(one / "puzzles/a/2020/a-1.json", "{}")
    put(one / "index.html", "as committed")
    put(one / ".gitignore", "*.js\nindex.json\nidx\nshims.md5.json\n")
    git(one, "init", "-q")
    git(one, "add", "-A")
    git(one, "commit", "-qm", "one")
    at = {name: tmp / name for name in ("same", "home", "moved", "short", "none")}
    for root in at.values():
        shutil.copytree(one, root)
        built(root)   # the deploy's shims with their record; a-2's is not the new one yet
        put(root / "puzzles/a-2.js", "old a-2", OLD)
        shutil.rmtree(root / "puzzles/idx")
    put(one / "puzzles/index.json", "the index")
    put(one / "puzzles/idx/head-live.json", "head")
    put(one / "abbreviations.js", "glossary")
    put(one / "index.html", "with its links")
    put(one / "puzzles/a-2.js", "newer a-2")   # the one row it made
    md5 = lambda text: hashlib.md5(text.encode()).hexdigest()[:8]
    hashes = {"a-1.js": md5("old a-1"), "a-2.js": md5("newer a-2"), "a-3.js": md5("old a-3")}
    tar = tmp / "light.tar"
    H.pack_light(tar, hashes, one)
    check("light: taken", taken(tar, at["same"]) == "")
    got = tree(at["same"])
    check("light: the index, the shim it made and none of no puzzle", (got["puzzles/index.json"], got["puzzles/a-2.js"], "puzzles/gone-9.js" in got)
          == (b"the index", b"newer a-2", False), sorted(got))
    check("light: the tracked home page is left alone", got["index.html"] == b"as committed")
    os.environ[H.HOME] = "1"
    check("light: and comes for the job that opens it", taken(tar, at["home"]) == "" and tree(at["home"])["index.html"] == b"with its links")
    del os.environ[H.HOME]
    # The record vouches for a shim, but for another hash than the index has: it is written here, or the index refused.
    H.pack_light(tar, {**hashes, "a-1.js": md5("fresh a-1")}, one)
    check("light: a shim of another hash is written here", taken(tar, at["moved"], lambda names: {n: f"fresh {n[:-3]}" for n in names}) == ""
          and tree(at["moved"])["puzzles/a-1.js"] == b"fresh a-1")
    before = tree(at["short"])
    check("light: or, when it does not come out so, all of it refused", "a-1.js for one" in taken(tar, at["short"]) and tree(at["short"]) == before)
    H.pack_none(tar, "too much is new", one)
    check("light: word that there is none is a refusal", taken(tar, at["none"]) == "too much is new")


def waiting(tmp):
    """cache_bg.sh against a stand-in that has the cache from the third time it is asked."""
    entry = tmp / "action/dist/restore-only/index.js"
    put(entry, """const fs = require("fs"), n = Number(fs.existsSync("asked") && fs.readFileSync("asked", "utf8")) + 1;
fs.writeFileSync("asked", String(n));
if (n >= Number(process.env.FROM)) { fs.writeFileSync("came", process.env.INPUT_KEY);
  fs.appendFileSync(process.env.GITHUB_OUTPUT, "cache-hit<<D\\ntrue\\nD\\n"); }
""")

    def ask(name, since, poll):
        at = tmp / name
        at.mkdir()
        done = subprocess.run(["bash", REPO / "tools/cache_bg.sh", "run", "restore", "handed"], cwd=at, capture_output=True, text=True,
                              env={**os.environ, "RUNNER_TEMP": str(at), "CB_ACTION_DIR": str(tmp / "action"), "ACTIONS_RUNTIME_TOKEN": "t",
                                   "CB_KEY": "index-1", "CB_PATH": "x", "FROM": str(since), **({"CB_POLL": poll} if poll else {})})
        return done.returncode, int((at / "asked").read_text()), (at / "came").exists()

    check("asked for until it is there", ask("polls", 3, "30") == (0, 3, True))
    check("given up in the end", ask("late", 99, "2")[::2] == (1, False))
    check("a restore that does not wait asks once", ask("once", 99, "") == (0, 1, False))


def choosing(tmp):
    """tools/ci_corpus_index.sh with its programs stubbed: what it ran, by whether the index came and fitted."""
    root = tmp / "choose"
    for name in ("cache_bg.sh", "cache_tar.sh", "bg_job.sh"):
        put(root / "tools" / name, f'echo "{name} $*" >> ran\n')
    for name in ("build_abbreviations", "fetch_puzzle"):   # the second says what it was told to do beside its writing
        put(root / "tools" / f"{name}.py",
            f"import os\nprint({name!r}, *os.environ.get('CT_INDEX_BESIDE', '').split(), file=open('ran', 'a'))\n")
    put(root / "tools/handed_index.py", "import os, sys\nprint('handed', sys.argv[1], file=open('ran', 'a'))\nsys.exit(int(os.environ.get('UNFIT', 0)))\n")
    shutil.copy(REPO / "tools/ci_corpus_index.sh", root / "tools")

    def ran(**env):
        (root / "ran").unlink(missing_ok=True)
        done = subprocess.run(["bash", "tools/ci_corpus_index.sh"], cwd=root, capture_output=True, text=True,
                              env={**os.environ, "CT_SHIMS_WAIT": "echo shims >> ran", **env})
        return done.returncode, (root / "ran").read_text().split("\n")[:-1]

    here, away = str(root / "here"), str(root / "away")
    put(root / "here", "tar")
    wait = "cache_bg.sh wait restore handed"
    check("one that came is taken once the shims are there, and nothing is built", ran(CT_INDEX_TAKE=here) == (0, [wait, "shims", "handed take"]))
    check("and a page build beside it is told", ran(CT_INDEX_TAKE=here, CT_INDEX_READY=str(root / "ready"))[0] == 0 and (root / "ready").exists())
    own = ["build_abbreviations", "fetch_puzzle prune_shims.prune_named"]
    check("one that did not come is built here", ran(CT_INDEX_TAKE=away) == (0, [wait, *own]), ran(CT_INDEX_TAKE=away))
    check("so is one that does not fit", ran(CT_INDEX_TAKE=here, UNFIT="1") == (0, [wait, "shims", "handed take", *own]))
    early = "cache_bg.sh wait restore light"
    check("the one built without the puzzle files is taken before any other", ran(CT_INDEX_LIGHT=here, CT_INDEX_TAKE=here) == (0, [early, "shims", "handed take"]))
    check("without it, the one another job built", ran(CT_INDEX_LIGHT=away, CT_INDEX_TAKE=here) == (0, [early, wait, "shims", "handed take"]))
    check("without either, its own", ran(CT_INDEX_LIGHT=away, CT_INDEX_TAKE=away) == (0, [early, wait, *own]))
    check("a job that took it has nothing to pack", ran(CT_INDEX_LIGHT=here, CT_INDEX_HAND=away)
          == (0, [early, "shims", "handed take", "bg_job.sh start pack-index true"]))
    check("the job that hands it on packs it after the build, beside what follows",
          ran(CT_INDEX_HAND=here) == (0, [*own, f"bg_job.sh start pack-index python3 tools/handed_index.py pack-pruned {here}"]))
    # Both stubs print what the variable holds; the reindex is the one that is told of the shims too.
    check("and what the caller wants done beside the writing is", ran(CT_INDEX_BESIDE="a.b")[1] == [own[0] + " a.b", own[1] + " a.b"])


with tempfile.TemporaryDirectory() as scratch:
    for part in (handing, light, waiting, choosing):
        at = Path(scratch) / part.__name__
        at.mkdir()
        part(at)
print(f"{fails} failure(s)" if fails else "all passed")
sys.exit(1 if fails else 0)
