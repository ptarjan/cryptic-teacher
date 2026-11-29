#!/usr/bin/env python3
# tools/cache_sync.py lands CI's raw fetch cache artifacts on the media disk without ever
# replacing a file. A later copy that differs (a post edited upstream) is kept as a version,
# named by its content, and the artifact then counts as landed, so it is deleted and never
# downloaded again; the disk's copy stays as it was.
#
#     python3 tests/test_cache_sync.py
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TMP = tempfile.mkdtemp()
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(REPO)
import _path  # noqa: F401  puts tools/ on sys.path
import cache_sync as cs


def zipped(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    buf.seek(0)
    return zipfile.ZipFile(buf)


fails = 0


def check(what, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    fails += not ok


dest = Path(TMP) / "fifteensquared"
versions = Path(TMP) / ".versions" / "fifteensquared"
first = json.dumps({"id": 7, "date": "2026-01-01T00:00:00", "title": {"rendered": "A"}, "categories": [6],
                    "content": {"rendered": "first"}, "link": "x"}).encode()
later = first.replace(b"first", b"later")
(dest / "posts").mkdir(parents=True)
(dest / "posts" / "7.json").write_bytes(first)

art = {"posts/7.json": later, "posts/8.json": first.replace(b'"id": 7', b'"id": 8')}
added, same, versioned, differ = cs.land(zipped(art), dest, name="fifteensquared",
                                         versions=versions, artifact="cache-fifteensquared-1")
check("the new post is added", added == 1 and (dest / "posts" / "8.json").exists())
check("the edited post is kept as a version, nothing left unlanded", versioned == ["posts/7.json"] and not differ)
check("the disk's copy is never replaced", (dest / "posts" / "7.json").read_bytes() == first)
kept = list((versions / "posts" / "7.json").iterdir())
check("the version holds the later bytes", len(kept) == 1 and kept[0].read_bytes() == later)
ledger = [json.loads(line) for line in (versions / "versions.jsonl").read_text().splitlines()]
check("the ledger records it once, with its artifact",
      ledger == [{**ledger[0], "file": "posts/7.json", "version": kept[0].name,
                  "artifact": "cache-fifteensquared-1"}])

added, same, versioned, differ = cs.land(zipped(art), dest, name="fifteensquared",
                                         versions=versions, artifact="cache-fifteensquared-2")
check("the same copy in a later artifact is already there", (added, same, versioned, differ) == (0, 2, [], []))
check("and is not recorded again", len((versions / "versions.jsonl").read_text().splitlines()) == 1)

before = sorted(p for p in Path(TMP).rglob("*") if p.is_file())
added, same, versioned, differ = cs.land(zipped({"posts/7.json": later + b" "}), dest, dry=True,
                                         name="fifteensquared", versions=versions, artifact="a")
check("a dry run reports a new version", versioned == ["posts/7.json"])
check("and writes nothing", sorted(p for p in Path(TMP).rglob("*") if p.is_file()) == before)

added, same, versioned, differ = cs.land(zipped({"../evil.json": b"x"}), dest, name="fifteensquared",
                                         versions=versions, artifact="a")
check("an unsafe path keeps the artifact", len(differ) == 1 and not (Path(TMP) / "evil.json").exists())

sys.exit(1 if fails else 0)
