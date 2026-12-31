#!/usr/bin/env python3
"""A saved Listener page's grids, found by a process of their own.

    python3 tools/grids_apart.py PAGE SHA CACHE

Finding them (file_gale_listener.page_grids) decodes the whole scan and loads the text readers. The search peaked at
2 GB inside the typed-page filer, which then held 500 MB of it to the end of the run. Here the search ends with its
process: page_grids writes its cache as ever and the filer reads the grids from it. The desktop finds them where it
answers (ocr_remote), as it does for the page reader's queue; OCR_REMOTE= (empty) keeps the search on this computer.
A search made here measures the page's rules a strip at a time (in_strips): memory only, no reading changes, so like
ort_memo it is put in from outside and moves no scan's or grid's code key.
"""
import os
import subprocess
import sys
from pathlib import Path

#: Lines measured at a time: listener_grid.runs_at_least counts in 4 bytes a pixel, several times over.
STRIP = 256


def page_grids(path, sha, cache=None):
    """file_gale_listener.page_grids(path, sha), any search made in a child process; a search that fails raises
    CalledProcessError, its own error already on stderr."""
    import file_gale_listener as fgl
    cache = Path(cache or fgl.GRIDS)
    if (got := fgl.cached_grids(sha, cache)) is not None:
        return got
    # Its words are caught and passed on: a caller's stderr may be no real file, which a child cannot write to.
    child = subprocess.run([sys.executable, __file__, str(path), sha, str(cache)], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True)
    sys.stderr.write(child.stdout)
    child.check_returncode()
    if (got := fgl.cached_grids(sha, cache)) is None:
        raise RuntimeError(f"{path}: its grids were searched for and are not in {cache}")
    return got


def in_strips(whole, strip=STRIP):
    """`whole` (listener_grid.runs_at_least) asked of `strip` lines at a time: a line's runs are its own."""
    import numpy as np

    def runs_at_least(mask, n, axis):
        if mask.ndim == 1:
            return whole(mask, n, axis)
        lines, out = np.moveaxis(mask, axis, -1), np.empty(mask.shape, bool)
        to = np.moveaxis(out, axis, -1)  # a view: `out` is written through it
        for i in range(0, len(lines), strip):
            to[i:i + strip] = whole(lines[i:i + strip], n, -1)
        return out
    return runs_at_least


def main(path, sha, cache):
    import desktop_hosts
    import file_gale_listener as fgl
    import scan_queue
    os.environ.setdefault("OCR_REMOTE", desktop_hosts.REMOTE)
    fgl.lg.runs_at_least = in_strips(fgl.lg.runs_at_least)
    # The lock file_gale_listener.find_grids takes: two runs wanting one page search it once.
    with scan_queue.lock(Path(cache) / f"{sha}.json", wait_for_it=True):
        fgl.page_grids(Path(path), sha, Path(cache))


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    main(*sys.argv[1:])
