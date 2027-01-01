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
import _path  # puts tools/ on sys.path
import cache_sync as cs
from _check import plain as check, fails


def zipped(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    buf.seek(0)
    return zipfile.ZipFile(buf)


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

# --- handled runs and rate-limit deferral
cs.STATE = Path(TMP) / "state" / "cache-sync.json"
calls = []
RUNS = {"workflow_runs": [
    {"id": 1, "status": "completed", "run_attempt": 1, "updated_at": "t1"},
    {"id": 2, "status": "completed", "run_attempt": 1, "updated_at": "t2"},
    {"id": 3, "status": "in_progress", "run_attempt": 1, "updated_at": "t3"}]}
ARTS = {1: [{"id": 11, "name": "cache-fifteensquared-1", "expired": False, "created_at": "a"}], 2: []}


def fake_gh(*a, **k):
    calls.append(a[0])
    if "/runs?" in a[0]:
        return json.dumps(RUNS)
    return json.dumps({"artifacts": ARTS[int(a[0].split("/runs/")[1].split("/")[0])]})


def fresh():
    cs.run_artifacts.cache_clear()
    cs.UNHANDLED.clear()
    cs.ARTIFACT_RUN.clear()
    cs.KEPT.clear()
    cs.DONE.clear()
    calls.clear()


real_gh, cs.gh = cs.gh, fake_gh
fresh()
check("first listing asks per completed run", len(cs.run_artifacts("blog-fetch.yml")) == 1 and len(calls) == 3)
cs.DONE["blog-fetch.yml"] = {"timesforthetimes"}
cs.commit_handled("blog-fetch.yml")
check("not handled while a cache of the workflow is unsynced", not cs.STATE.exists())
cs.DONE["blog-fetch.yml"] = {"timesforthetimes", "bigdave44"}
cs.KEPT.add(cs.run_key(RUNS["workflow_runs"][0]))
cs.commit_handled("blog-fetch.yml")
fresh()
cs.run_artifacts("blog-fetch.yml")
check("a run with a kept artifact is asked again, the empty one is not", len(calls) == 2 and "runs/1/" in calls[1])
cs.DONE["blog-fetch.yml"] = {"timesforthetimes", "bigdave44"}
cs.commit_handled("blog-fetch.yml")
fresh()
cs.run_artifacts("blog-fetch.yml")
check("handled runs cost one listing call", len(calls) == 1)
RUNS["workflow_runs"][0]["run_attempt"] = 2
fresh()
check("a rerun of the same run id is seen again", len(cs.run_artifacts("blog-fetch.yml")) == 1 and len(calls) == 2)
cs.gh = real_gh

import subprocess


class R:
    returncode = 1
    stdout = ""
    stderr = "gh: API rate limit exceeded for user (HTTP 403)"


orig_run, subprocess.run = subprocess.run, lambda *a, **k: R()
try:
    cs.gh("x")
    check("a 403 naming the rate limit is RateLimited", False)
except cs.RateLimited:
    check("a 403 naming the rate limit is RateLimited", True)
R.stderr = "HTTP 403: Resource not accessible"
try:
    cs.gh("x")
except cs.RateLimited:
    check("a plain 403 is not deferred", False)
except RuntimeError:
    check("a plain 403 is not deferred", True)
subprocess.run = orig_run

cs.STATE.unlink()
check("deferral is one quiet line with success", cs.deferred(now=1000.0) == 0)
check("still quiet within the limit", cs.deferred(now=1000.0 + 3600 * 11) == 0)
check("alerts after many hours", cs.deferred(now=1000.0 + 3600 * 13) == 1)

# --- a local jobs_root has no media marker; the media disk without one is still refused
del os.environ["CT_DOWNLOADS"]  # downloads.ROOT is still TMP, read at import
cs.artifacts = lambda name: []
cs.CACHES["fifteensquared"] = Path(tempfile.mkdtemp()) / "fifteensquared"
check("a cache off the media disk is synced without the marker", cs.sync("fifteensquared") == 0)
cs.CACHES["fifteensquared"] = dest
check("a cache on the media disk still needs it", cs.sync("fifteensquared") == 1)

sys.exit(1 if fails else 0)
