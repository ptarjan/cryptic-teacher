#!/usr/bin/env python3
# Does each daily fetcher still take the same commands, print the same lines and
# exit with the same codes through tools/fetch_common.py?
#
#     python3 tests/test_fetch_common.py
#
# Each fetcher is driven through its own main() on saved pages: no network, no
# corpus. A "disk" is a temporary folder, and the write is the bare JSON.
import contextlib
import io
import json
import os
import sys
import tempfile
import urllib.error
from datetime import date
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fetch_common
import fetch_observer as obs
import fetch_puzzle

failures = []


def check(what, got, want):
    if got != want:
        failures.append(f"{what}: got {got!r}, want {want!r}")


written = []


def write(path, puzzle, generator=None):
    written.append((puzzle["id"], generator))
    path.write_text(json.dumps(puzzle), encoding="utf-8")
    return path


fetch_puzzle.write_puzzle_file = write
fetch_common.time.sleep = lambda seconds: None


def run(module, *argv):
    """(exit code, printed lines) of one command."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = module.main(list(argv))
    return code, out.getvalue().splitlines()


def refused(module, *argv):
    try:
        run(module, *argv)
    except SystemExit as err:
        return str(err)
    return None


def gone(url):
    return urllib.error.HTTPError(url, 404, "Not Found", None, None)


# ---------- the Observer ----------

disk = Path(tempfile.mkdtemp())
reindexed = []
UUID = "00000000-0000-0000-0000-000000000001"
API = f"{obs.API_BASE}/api/mobile/v1"
DATA = {"meta": {"number": 4200},
        "grid": [[{"Blank": "", "Number": "1" if x == 0 else ""} for x in range(5)]],
        "copy": {"words": [{"id": 1, "x": "1-5", "y": "1"}],
                 "clues": [{"title": "Across", "clues": [
                     {"word": 1, "number": 1, "length": 5, "clue": "Work out this one", "format": "5"}]}],
                 "settings": {}}}
PAGES = {
    obs.TOPICS_URL: '<a href="/puzzles/everyman/article/everyman-no-4200">',
    obs.ARTICLE_URL.format(num=4200): rf'\"type\":\"puzzle\",\"uuid\":\"{UUID}\"',
    f"{API}/puzzle-data/{UUID}/": json.dumps(
        {"number": 4200, "date": f"{date.today().isoformat()}T12:00:00Z",
         "files": {"data.json": "/data.json"}}),
}


def observer_page(url):
    if url == f"{API}/data.json":
        return json.dumps(DATA)
    if url in PAGES:
        return PAGES[url]
    raise gone(url)


obs.http_get = observer_page
obs.puzzle_path = lambda series, num: disk / f"{series}-{num}.json"
obs.puzzle_files = lambda *series: sorted(disk.glob("*.json"))
obs.read_puzzle_view = fetch_puzzle.read_puzzle_file
obs.reindex_changed = lambda: reindexed.append(1)
held = disk / "everyman-4200.json"

check("observer --latest, new", run(obs, "--latest"), (0, ["fetched everyman-4200", "everyman-4200"]))
check("observer generator", written[-1], ("everyman-4200", "tools/fetch_observer.py"))
check("observer --latest, held", run(obs, "--latest"), (3, ["up-to-date 4200"]))
check("observer --latest reindexes nothing", len(reindexed), 0)
puzzle = json.loads(held.read_text())
puzzle["entries"][0]["annotation"] = {"note": "ours"}
held.write_text(json.dumps(puzzle))
check("observer --number, held", run(obs, "--number", "4200"), (0, ["refreshed everyman-4200"]))
check("observer keeps our annotation", json.loads(held.read_text())["entries"][0].get("annotation"),
      {"note": "ours"})
check("observer --number reindexes", len(reindexed), 1)
check("observer --backfill", run(obs, "--backfill", "2"),
      (0, ["skip 4199: HTTP 404", "backfill done: 0 fetched, 1 already present, 1 unavailable"]))
check("observer --extend", run(obs, "--extend", "2"),
      (0, ["skip 4199: HTTP 404", "skip 4198: HTTP 404",
           "extend done: 0 fetched, 0 already present, 2 unavailable"]))
check("observer --refresh-unsolved, withheld", run(obs, "--refresh-unsolved"),
      (0, ["4200: still within its competition window — solutions still withheld",
           "refresh-unsolved: 0/1 puzzle(s) gained solutions"]))
DATA["copy"]["settings"]["solution"] = "SOLVE"
check("observer --refresh-unsolved, published", run(obs, "--refresh-unsolved"),
      (0, ["solutions now published for 4200", "refresh-unsolved: 1/1 puzzle(s) gained solutions"]))
check("observer filled the answer", json.loads(held.read_text())["entries"][0]["solution"], "SOLVE")
check("observer --help", run(obs, "--help")[0], 0)
check("observer no arguments", run(obs), run(obs, "-h"))
check("observer unknown", refused(obs, "--bogus"), "Don't understand argument: --bogus")
check("observer --number alone", refused(obs, "--number"),
      "--number needs a puzzle number, e.g. --number 4097")

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("ok")
