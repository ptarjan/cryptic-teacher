"""Filed Listeners typed again, as two readers type a page: what .github/workflows/typed-dry-run.yml tries itself on.

    python3 tests/_typed_sample.py make DIR N      # the branch folder of N of them, as tools/typed_dry_run.py lays it
    python3 tests/_typed_sample.py gone DIR        # take them out of this checkout and its origin/master (a runner's)
    python3 tests/_typed_sample.py passed DIR N    # whether the verdicts in DIR pass all N
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path

import typed_dry_run as dry

REPO = Path(__file__).resolve().parent.parent


def plain(puzzle):
    """Whether the typed form says all there is of `puzzle`: every light numbered, clued and counted in plain print."""
    import reconstruct_grid as rg
    entries = puzzle["entries"]
    if "bars" not in puzzle or puzzle["source"].get("acquiredBy") != "tools/file_gale_listener.py" or puzzle.get("numeric") \
            or any(puzzle.get(k) for k in ("unclued", "unnumberedRuns", "marked", "dotted", "asymmetric")):
        return False
    for e in entries:
        text, count = e["clue"].get("text") or "", e["clue"].get("enumeration") or ""
        if e.get("group") or not re.fullmatch(r"\d+(?:[,-]\d+)*", count) or sum(map(int, re.findall(r"\d+", count))) != e["length"] \
                or not re.fullmatch(r"[ -'*-~\u2014\u2026]+", text) or e["clue"].get("asPrinted"):
            return False
    return {(n, d): cells[0] for (n, d), cells in rg.light_cells(puzzle["bars"]).items()} \
        == {(e["number"], e["direction"]): (e["position"]["y"], e["position"]["x"]) for e in entries}


def typed(clue):
    """The clue's words as a reader types them: what is printed in italics _so_."""
    text = clue["text"]
    for r in reversed(clue.get("italics") or []):
        at, end = r["at"], r["at"] + r["length"]
        text = f"{text[:at]}_{text[at:end]}_{text[end:]}"
    return text


def lay(puzzle, folder, numbers=True, readers=("one", "two")):
    """Write the typed files of `puzzle` for each reader under `folder`, its printed numbers with `numbers`."""
    pid, entries = puzzle["id"], puzzle["entries"]
    note = [f"{k}: {puzzle[k]}" for k in ("title", "setter", "preamble") if puzzle.get(k)]
    for reader in readers:
        at = folder / reader
        at.mkdir(parents=True, exist_ok=True)
        (at / f"{pid}.txt").write_text("".join(f"{e['direction'][0].upper()} {e['number']} {typed(e['clue'])} "
                                               f"({e['clue']['enumeration']})\n" for e in entries), encoding="utf-8")
        (at / f"{pid}.grid").write_text("\n".join(puzzle["bars"]) + "\n", encoding="utf-8")
        (at / f"{pid}.note.txt").write_text("\n".join(note) + "\n", encoding="utf-8")
        if numbers:
            starts = {(e["position"]["y"], e["position"]["x"]): e["number"] for e in entries}
            (at / f"{pid}.numbers").write_text("".join(f"{n} {y} {x}\n" for (y, x), n in sorted(starts.items())), encoding="utf-8")


def fact(puzzle):
    """What typed_dry_run.listener_facts tells of the page, had it a picture and a reading at home."""
    n = puzzle["number"]
    return {"reading": {"id": puzzle["id"], "number": n, "series": "listener", "setter": puzzle.get("setter"), "date": puzzle["date"],
                        "name": f"Listener crossword No {n:,}: {puzzle.get('title', '')}",
                        "source": {"publisher": "The Listener", "retrievedFrom": "gale", "file": "", "url": puzzle["source"]["url"]}},
            "unchecked": [dry.OWN_READING, dry.PICTURE], "stem": puzzle["id"]}


def make(folder, n):
    """Lay the first `n` plain Listeners of the checkout in `folder`, every other one without its printed numbers."""
    pages = {}
    for path in sorted((REPO / "puzzles" / "listener").glob("19[5-9]*/*.json")):
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        if plain(puzzle):
            lay(puzzle, folder / "readings", numbers=len(pages) % 2 == 0)
            pages[puzzle["id"]] = fact(puzzle)
            if len(pages) == n:
                break
    (folder / "facts.json").write_text(json.dumps({"pages": pages, "told": {}, "oneReader": False, "replace": False}), encoding="utf-8")


def gone(folder):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("this takes puzzles out of the checkout: a runner's alone")
    for pid in json.loads((folder / "facts.json").read_text(encoding="utf-8"))["pages"]:
        for path in (REPO / "puzzles" / "listener").glob(f"*/{pid}.json"):
            path.unlink()
    for args in (("commit", "-qam", "sample"), ("update-ref", "refs/remotes/origin/master", "HEAD")):
        subprocess.run(["git", "-c", "user.name=sample", "-c", "user.email=sample@localhost", *args], cwd=REPO, check=True)


def passed(folder, n):
    rows = [json.loads(line) for line in (folder / "verdicts.jsonl").read_text(encoding="utf-8").splitlines()]
    bad = [r for r in rows if not r["result"].startswith("passes on Actions; not checked there: ")]
    print(*(f"{r['id']} {r['result']}" for r in bad), f"{len(rows) - len(bad)} of {n} pass", sep="\n")
    return len(rows) == n and not bad and len(list((folder / "show").glob("*.json"))) == n


if __name__ == "__main__":
    what, where = sys.argv[1], Path(sys.argv[2])
    if what == "make":
        make(where, int(sys.argv[3]))
    elif what == "gone":
        gone(where)
    else:
        sys.exit(0 if passed(where, int(sys.argv[3])) else 1)
