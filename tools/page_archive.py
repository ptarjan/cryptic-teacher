"""Last build's puzzle pages, read as the deploy's cache archive streams by instead of unpacked.

    old = page_archive.opened(".page-cache.tar", ids)   # cache_tar.sh pack pages; None when there is none (a cold cache)
    old.hash          # {id: page_cache.file_hash() of puzzles/<id>/index.html as archived}
    old.store()       # page_cache.load()'s answer, from the archived store
    old.scratch(id)   # a held page's copy outside the tree, for one to be written once, with its new text
    old.write(ids)    # those pages, on disk: at once for the `ids` given above, by a second pass for others
    old.write_all()   # every one

The push's page build (tests.yml, --render-limit) hashes ~108,000 archived pages, to know that each is the one the
store describes, and rewrites 4,000. They are 4.5 GB: unpacked beside the index build and the browser's 3.3 GB of
puzzle files they filled the memory a runner may hold unwritten, every write then went at the disk's speed, and an
unpacking of 6 s took 14 to 36. Here each page is hashed as it passes, and only the pages the build restamps or
renders are written. The rest are the carried ones: tests/test_og_tags.js skips them (the nightly renders and checks
every page), and the few the smoke test opens it takes out of the archive (tools/smoke/harness.js builtPage).
"""
import atexit
import os
import pickle
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import page_cache
import puzzle_paths

BLOCK = 512
PAGE = re.compile(r"puzzles/([^/]+)/index\.html")


def members(stream):
    """(name, bytes) of each file in an uncompressed tar, in turn. Python's tarfile makes an object a member, 8 s for
    these; the headers GNU tar writes for short names need only three of their fields. One of any other kind (a
    long name's, a link's) is refused, not skipped."""
    while len(head := stream.read(BLOCK)) == BLOCK and head[0]:   # two empty blocks end an archive
        name, kind = head[:100].rstrip(b"\0").decode("utf-8"), head[156:157]
        if kind != b"0" or head[345] or head[124] & 0x80:
            raise ValueError(f"tar member {name!r} of kind {kind!r}")
        size = int(head[124:136].rstrip(b"\0 "), 8)
        data = stream.read(size)
        if len(data) != size or len(stream.read(-size % BLOCK)) != -size % BLOCK:
            raise ValueError(f"tar member {name!r} is cut short")
        yield name, data
    if len(head) != BLOCK:
        raise ValueError("the archive has no end")
    while stream.read(1 << 20):   # to its last byte, so that zstd ends well
        pass


def opened(tar, ids=()):
    """The archive at `tar`; None, and why, when there is none to read."""
    tar = Path(tar)
    if not tar.exists():
        print(f"page archive: no {tar.name} (a cold cache)", file=sys.stderr)
        return None
    try:
        return Archive(tar, set(ids))
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        print(f"page archive: unreadable {tar.name} ({err!r}); rendering every page", file=sys.stderr)
        return None


class Archive:
    def __init__(self, tar, ids):
        self.tar, self.hash, self.held, self.pickled = tar, {}, {}, None
        # For scratch(): in memory where there is such a place, and gone with the process that opened the archive.
        self.folder = tempfile.mkdtemp(prefix="ct-page-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        atexit.register(shutil.rmtree, self.folder, True)
        with subprocess.Popen(["zstd", "-dqc", str(tar)], stdout=subprocess.PIPE, bufsize=1 << 22) as zstd:
            for name, data in members(zstd.stdout):
                if page := PAGE.fullmatch(name):
                    self.hash[page[1]] = sha256(data).hexdigest()
                    if page[1] in ids:
                        self.held[page[1]] = data
                elif name == page_cache.STORE.name:
                    self.pickled = data
        if zstd.returncode:
            raise subprocess.CalledProcessError(zstd.returncode, "zstd")

    def store(self):
        """Once: the bytes are let go."""
        data, self.pickled = self.pickled, None
        try:
            return pickle.loads(data) if data else {}
        except Exception as err:  # a torn or foreign file is a cold cache, as in page_cache.load
            print(f"page archive: unreadable store ({err!r}); rendering every page", file=sys.stderr)
            return {}

    def write(self, ids):
        """The archived pages of `ids` on disk, but for those already there."""
        far = []
        for pid in ids:
            path = puzzle_paths.PUZZLE_DIR / pid / "index.html"
            if pid not in self.hash or path.exists():
                continue
            if pid in self.held:
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(self.held[pid])
            else:
                far.append(f"{puzzle_paths.PUZZLE_DIR.name}/{pid}/index.html")
        if far:
            subprocess.run(["tar", "-xf", str(self.tar.resolve()), "-C", str(puzzle_paths.PUZZLE_DIR.parent), "-T", "-"],
                           input="\n".join(far), text=True, check=True)

    def write_held(self, ids):
        """write(), of the held pages of `ids` alone and eight at a time: each waits for a disk that is still taking the
        checkout, 7 ms a page, and one after the other the glossary's 1,700 took 14 s."""
        with ThreadPoolExecutor(8) as pool:
            for _ in pool.map(lambda pid: self.write([pid]), [pid for pid in ids if pid in self.held]):
                pass

    def scratch(self, pid):
        """A copy of a held page outside the tree, this process's one such file, for a reader that will write the
        page's new text in its place; None for one not held."""
        if pid not in self.held:
            return None
        at = Path(self.folder) / f"{os.getpid()}.html"
        at.write_bytes(self.held[pid])
        return at

    def write_all(self):
        self.write(self.hash)
