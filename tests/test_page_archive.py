#!/usr/bin/env python3
# Does tools/page_archive.py say of last build's archived pages what unpacking them would, put on disk only the
# pages asked for, and take a torn archive for a cold cache and not for a short list of pages?
#
#     python3 tests/test_page_archive.py
import os
import pickle
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

import _path  # puts tools/ on sys.path
import page_archive
import page_cache
import puzzle_paths

REPO = Path(__file__).resolve().parent.parent
PAGES = {f"cryptic-{i}": os.urandom(n) for i, n in enumerate((900, 0, 512, 70000, 1024, 3))}

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for pid, body in PAGES.items():
        (root / "puzzles" / pid).mkdir(parents=True)
        (root / "puzzles" / pid / "index.html").write_bytes(body)
    (root / page_cache.STORE.name).write_bytes(pickle.dumps({"key": ("entry",)}))
    # The deploy's own packing, so a change to it that this cannot read is seen here.
    subprocess.run(["env", f"CACHE_TAR_ROOT={tmp}", "bash", str(REPO / "tools" / "cache_tar.sh"), "pack", "pages", "p.tar"],
                   cwd=root, check=True, capture_output=True)
    subprocess.run(["rm", "-r", "puzzles"], cwd=root, check=True)
    puzzle_paths.PUZZLE_DIR = root / "puzzles"
    puzzle_paths.PUZZLE_DIR.mkdir()

    def on_disk():
        return {p.parent.name: p.read_bytes() for p in puzzle_paths.PUZZLE_DIR.glob("*/index.html")}

    old = page_archive.opened(root / "p.tar", ["cryptic-0", "cryptic-9"])
    assert old.hash == {pid: sha256(body).hexdigest() for pid, body in PAGES.items()}
    assert old.store() == {"key": ("entry",)}
    assert not on_disk(), "a page was written that nothing asked for"
    # A copy of one held, for the build to restamp: outside the tree, and of the others none.
    copy = old.scratch("cryptic-0")
    assert copy.read_bytes() == PAGES["cryptic-0"] and root not in copy.parents and not on_disk()
    assert old.scratch("cryptic-3") is None and old.scratch("cryptic-9") is None
    # Held pages alone, side by side: one not held is no reason for a second pass.
    old.write_held(["cryptic-0", "cryptic-3", "cryptic-9"])
    assert on_disk() == {"cryptic-0": PAGES["cryptic-0"]}, sorted(on_disk())
    # One handed over as it passed, one fetched by a second pass, one that is not archived.
    old.write(["cryptic-0", "cryptic-3", "cryptic-9"])
    assert on_disk() == {pid: PAGES[pid] for pid in ("cryptic-0", "cryptic-3")}, sorted(on_disk())
    # A page on disk is newer than the archive's: it stays.
    (puzzle_paths.PUZZLE_DIR / "cryptic-0" / "index.html").write_bytes(b"rendered")
    old.write_all()
    assert on_disk() == {**PAGES, "cryptic-0": b"rendered"}, sorted(on_disk())

    whole = (root / "p.tar").read_bytes()
    plain = subprocess.run(["zstd", "-dqc", "p.tar"], cwd=root, check=True, capture_output=True).stdout
    for name, body in {"cut short in its packing": whole[:len(whole) // 2], "no archive": b"not one",
                       "an archive that ends in a page": subprocess.run(
                           ["zstd", "-qc"], input=plain[:len(plain) // 2], check=True, capture_output=True).stdout}.items():
        (root / "bad.tar").write_bytes(body)
        assert page_archive.opened(root / "bad.tar") is None, name
    assert page_archive.opened(root / "none.tar") is None
print("page archive: ok")
