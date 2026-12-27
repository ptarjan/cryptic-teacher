#!/usr/bin/env python3
"""The corpus index, handed from the CI job that built it to jobs of the same run.

    handed_index.py pack TAR    # after `fetch_puzzle.py --reindex`: prunes as prune_shims.py does, then packs
    handed_index.py pack-pruned TAR    # the same where the build has pruned (tools/ci_corpus_index.sh)
    handed_index.py take TAR    # puts it in this checkout, or exits 1 having changed nothing, and says why

tests.yml: the smoke jobs build the index first thing and save TAR in a cache named by the commit, the run and
its attempt; the shards that read the index take it (tools/ci_corpus_index.sh), and build their own when it has
not come or does not fit. Every one of them built the same index before, 20 to 30 s of all its cores.

TAR holds what the build wrote and not the ~111,000 shims, which both sides restore from the deploy's cache. The
two restores may bring different ones (a deploy can save between them), so a shim is in TAR unless
tools/shim_record.py's record vouches for it by size and time, and `take` holds every other shim of the index
to that record. One whose size or time is another's is judged by its bytes: the same hash is the same shim, saved by
another deploy. One that is missing, or older than its puzzle, is written here as the build would, and has to
come out with the build's hash. Any that does not refuses the whole index (as more than REMAKE_MAX to write do, unwritten).

tools/light_index.py packs one built where there are no shims (pack_light): its TAR has each shim's hash and no record,
so `take` holds this checkout's shims, by its own record of them, to those hashes. It has index.html as well, as
build_seo_pages.write_home leaves it, for a taker that sets CT_INDEX_HOME.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import prune_shims
import shim_record

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = "handed-index.json"
#: What `--reindex` and the glossary build write beside the shims, from the repo's root.
BUILT = ("abbreviations.js", "puzzles/index.json")
WHOLE = (*BUILT, f"puzzles/{shim_record.RECORD}")
#: Set by the job whose tests open the home page (smoke): the rest leave the tracked file alone.
HOME = "CT_INDEX_HOME"


#: More shims than this to write means a restore that brought next to nothing: a build of its own is as quick. Reading
#: one to hash it is a fiftieth of that, so there is no most of those: a deploy that has just written 5,222 shims saves
#: them without a record of any (shim_record.RACY_NS), and every job of the next push refused its index (51172664653).
REMAKE_MAX = 2000


class Unfit(Exception):
    """Why a handed index is not this checkout's."""


def head(root):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def shims_on_disk(folder):
    """{name: [size, mtime in whole seconds]} of the shims in `folder`."""
    out = {}
    with os.scandir(folder) as entries:
        for e in entries:
            if e.name.endswith(".js") and e.is_file():
                st = e.stat()
                out[e.name] = [st.st_size, st.st_mtime_ns // 10**9]
    return out


def vouched(record, name, sig):
    """Whether the record holds this shim's hash at this size and time."""
    known = record.get(name)
    return isinstance(known, list) and known[1:] == sig


def written(names):
    """{shim name: the text the index build writes for it} from this checkout's puzzle files; one of no puzzle is left out."""
    import puzzle_io
    import shims
    import puzzle_paths
    out = {}
    for name in names:
        path = puzzle_paths.find(name.removesuffix(".js"))
        if path and path.exists():
            out[name] = shims.shim_text(path, puzzle_io.read_puzzle_view(path))
    return out


def mended(folder, record, here, other, make):
    """({name: text or None}, [names]) of the shims `other`, which the record does not vouch for here: the text to write
    for one that has to be made (`make`), None for one that is the build's but for its time; and those that are neither.
    `record` is the build's: [hash, size, time] by name, or the hash alone."""
    def same(name, data):
        known = record.get(name)
        if isinstance(known, str):
            return hashlib.md5(data).hexdigest()[:8] == known
        return isinstance(known, list) and len(data) == known[1] and hashlib.md5(data).hexdigest()[:8] == known[0]

    mend = {n: None for n in other if n in here and same(n, (folder / n).read_bytes())}
    left = [n for n in other if n not in mend]
    if len(left) > REMAKE_MAX:
        return {}, left
    if left:
        mend.update((n, text) for n, text in make(left).items() if same(n, text.encode("utf-8")))
    return mend, [n for n in other if n not in mend]


def pack(tar, root=ROOT, pruned=False):
    folder = root / "puzzles"
    if not pruned:
        prune_shims.prune(folder)
    record = json.loads((folder / shim_record.RECORD).read_text(encoding="utf-8"))
    shims = shims_on_disk(folder)
    loose = sorted(n for n, sig in shims.items() if not vouched(record, n, sig))
    files = [*WHOLE, *(f"puzzles/{n}" for n in loose),
             *sorted(p.relative_to(root).as_posix() for p in (folder / "idx").rglob("*") if p.is_file())]
    _write(tar, root, files, {"shims": sorted(shims)})
    print(f"handed index: packed {len(files)} file(s), {len(loose)} of them shims, {tar.stat().st_size / 1e6:.1f} MB")


def _write(tar, root, files, told):
    with tempfile.TemporaryDirectory(dir=tar.parent) as tmp:
        (Path(tmp) / MANIFEST).write_text(json.dumps({"commit": head(root), "files": files, **told}))
        part = Path(tmp) / "part"
        subprocess.run(["tar", "--zstd", "-cf", part, "-C", tmp, MANIFEST, "-C", root, "--null", "-T", "-"],
                       input="\0".join(files), text=True, check=True)
        os.replace(part, tar)   # whole or not at all: the save waits for the name


def pack_light(tar, hashes, root=ROOT):
    """What tools/light_index.py built: `hashes` is {shim name: md5[:8]} of every row; the shims on disk are those it made."""
    folder = root / "puzzles"
    made = sorted(shims_on_disk(folder).keys() & hashes.keys())
    files = [*BUILT, "index.html", *(f"puzzles/{n}" for n in made),
             *sorted(p.relative_to(root).as_posix() for p in (folder / "idx").rglob("*") if p.is_file())]
    _write(tar, root, files, {"hashes": hashes})
    print(f"handed index: packed {len(files)} file(s), {len(made)} of them shims, {tar.stat().st_size / 1e6:.1f} MB")


def pack_none(tar, why, root=ROOT):
    """Word that there is no index to wait for."""
    _write(tar, root, [], {"none": why})


def take(tar, root=ROOT, make=written):
    folder = root / "puzzles"
    with tempfile.TemporaryDirectory(dir=tar.parent) as tmp:
        new = Path(tmp)
        done = subprocess.run(["tar", "--zstd", "-xf", tar, "-C", tmp], capture_output=True, text=True)
        if done.returncode:
            raise Unfit(f"unreadable: {done.stderr.strip()[-300:]}")
        try:
            told = json.loads((new / MANIFEST).read_text())
            if "none" in told:
                raise Unfit(told["none"])
            hashes = told.get("hashes")
            record = json.loads(((folder if hashes else new / "puzzles") / shim_record.RECORD).read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            raise Unfit(f"incomplete: {err}")
        if told["commit"] != head(root):
            raise Unfit(f"built at {told['commit']}, and this is {head(root)}")
        if absent := [f for f in {*(BUILT if hashes else WHOLE), *told["files"]} if not (new / f).is_file()]:
            raise Unfit(f"{len(absent)} of its files are not in it, {min(absent)} for one")
        if not os.environ.get(HOME):
            told["files"] = [f for f in told["files"] if f != "index.html"]
        came, here, want = shims_on_disk(new / "puzzles"), shims_on_disk(folder), set(hashes or told["shims"])
        other = [n for n in want - came.keys() if n not in here or not vouched(record, n, here[n])
                 or (hashes and record[n][0] != hashes[n])]
        mend, other = mended(folder, hashes or record, here, sorted(other), make)
        if other:
            raise Unfit(f"{len(other)} shim(s) here are not the ones it was built with, {min(other)} for one")
        # From here on it is put in place. A build that has to start over after this writes all of it again.
        shutil.rmtree(folder / "idx", ignore_errors=True)
        for name in here.keys() - want:
            (folder / name).unlink()
        for name, text in mend.items():   # and at the recorded time, for the readers of the record
            if text is not None:
                (folder / name).write_text(text, encoding="utf-8")
            if not hashes:
                os.utime(folder / name, (record[name][2],) * 2)
        for f in told["files"]:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(new / f, root / f)
    # tools/reindex.js asks whether the index is newer than its sources, which this checkout may have written since
    # the index was made; the commit, above, is what says they are the same.
    now = time.time()
    for f in told["files"]:
        if f.startswith("puzzles/idx/") or f == "puzzles/index.json":
            os.utime(root / f, (now, now))
    print(f"handed index: took {len(told['files'])} file(s) built at {told['commit'][:11]}; "
          f"{len(want - came.keys())} shims are the ones it was built with ({len(mend)} of another time here, "
          f"{sum(t is not None for t in mend.values())} of them written again), {len(here.keys() - want)} removed")


def main(argv):
    if len(argv) != 3 or argv[1] not in ("pack", "pack-pruned", "take"):
        sys.exit(__doc__.split("\n\n")[1])
    try:
        tar = Path(argv[2]).resolve()
        take(tar) if argv[1] == "take" else pack(tar, pruned=argv[1] == "pack-pruned")
    except Unfit as err:
        sys.exit(f"handed index: not taken: {err}")


if __name__ == "__main__":
    main(sys.argv)
