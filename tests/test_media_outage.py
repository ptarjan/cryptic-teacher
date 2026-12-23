#!/usr/bin/env python3
# Is the media disk's absence an outage everywhere, and never a puzzle's own failure?
#
#     python3 tests/test_media_outage.py
#
# 12-05: Media dropped off, its mount point stayed as an empty folder, and six cold solves
# ended "solve rejected" with a FileNotFoundError on a cached blog post, each recorded in the
# failure ledger as the puzzle's own. Checked here, in a temp downloads root with the disk's
# absence stubbed (downloads.disk_missing): a missing file under the media root is an outage
# (media_down); the blog-post reader raises MediaMissing; the failure ledger refuses the
# reason; the burn's hold (prereset_plan.media_held) covers the series that read the posts and
# no other; gale_inbox's progress page makes no write attempt.
import errno
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path

tmp = tempfile.mkdtemp()
os.environ["CT_DOWNLOADS"] = os.path.join(tmp, "dl")
os.environ["FAILED_INPUTS_FILE"] = os.path.join(tmp, "failed.json")
# alert.sh sends through the wake.sh beside its env file: a stub here that keeps what it is handed.
os.makedirs(os.path.join(tmp, "household", "tools"))
sent = Path(tmp) / "sent"
wake = Path(tmp) / "household" / "tools" / "wake.sh"
wake.write_text(f'#!/bin/sh\nprintf "%s\\n" "$3" >>"{sent}"\n')
wake.chmod(0o755)
os.environ["ALERT_ENV_FILE"] = os.path.join(tmp, "household", ".env")
os.environ["ALERT_STATE_DIR"] = os.path.join(tmp, "alerts")
os.environ.pop("CT_MEDIA_REFUSED_LOG", None)
fails = 0


def same(name, got, want):
    global fails
    if got == want:
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    want {want}\n    got  {got}")
        fails += 1


try:
    import corroborate
    import downloads
    import failed_inputs
    import gale_inbox
    import prereset_plan

    # A disk is there when its folder lists the marker.
    listed = Path(tmp) / "listed"
    same("an absent folder lists no marker", downloads.lists_marker(listed), False)
    listed.mkdir()
    same("an empty folder lists no marker", downloads.lists_marker(listed), False)
    (listed / ".on-media-disk").touch()
    same("a folder with the marker lists it", downloads.lists_marker(listed), True)

    # A share too busy to list (EAGAIN) is asked again, not a crash.
    real, busy = os.listdir, [1]

    def once_busy(d):
        if busy:
            busy.pop()
            raise BlockingIOError(11, "busy", str(d))
        return real(d)
    os.listdir = once_busy
    try:
        same("a busy share is asked again", downloads.lists_marker(listed), True)
    finally:
        os.listdir = real

    state = {"missing": True}
    downloads.disk_missing = lambda: state["missing"]
    post = downloads.ROOT / "fifteensquared" / "posts" / "1.json"
    enoent = FileNotFoundError(errno.ENOENT, "No such file or directory", str(post))
    elsewhere = FileNotFoundError(errno.ENOENT, "No such file or directory", os.path.join(tmp, "other", "x.json"))
    # CT_DOWNLOADS is the media root here, so "elsewhere" must be outside it.
    elsewhere.filename = "/nowhere/else.json"

    # 1. one place: media_down.
    same("a missing file under the media root, disk missing, is an outage", downloads.media_down(enoent), True)
    wrapped = RuntimeError("solve")
    wrapped.__cause__ = enoent
    same("the same, wrapped as a cause", downloads.media_down(wrapped), True)
    same("a missing file elsewhere stays an error", downloads.media_down(elsewhere), False)
    state["missing"] = False
    same("a missing file with the disk there is a missing file", downloads.media_down(enoent), False)

    # A refusal (EACCES, EPERM) is an outage only on a network share or with the disk missing:
    # on a disk of our own it is another account's file, to fail in sight (12-23).
    real_mount = downloads._share_mount
    try:
        for code in (errno.EACCES, errno.EPERM):
            name = errno.errorcode[code]
            refused = PermissionError(code, os.strerror(code), str(post))
            downloads._share_mount = lambda: None
            state["missing"] = False
            same(f"{name} with the disk there and no share is not an outage", downloads.media_down(refused), False)
            same(f"{name} there is still no verdict on the source", downloads.media_failure(refused), True)
            downloads._share_mount = lambda: ["rw"]
            same(f"{name} on a share is an outage", downloads.media_down(refused), True)
            downloads._share_mount = lambda: None
            state["missing"] = True
            same(f"{name} with the disk missing is an outage", downloads.media_down(refused), True)
    finally:
        downloads._share_mount = real_mount
    same("a refusal off the media root is neither", downloads.media_failure(
        PermissionError(errno.EACCES, "Permission denied", "/nowhere/else.json")), False)

    # A refusal ends a run 75 like an outage, but says what it is, and is heard: one alert over every file.
    denied = downloads.ROOT / "a.pdf"
    run = lambda body: subprocess.run([sys.executable, "-c", f"import sys, downloads\n{body}"],
                                      capture_output=True, text=True)
    raised = f"raise PermissionError(13, 'Permission denied', {os.fspath(denied)!r})"
    for how, got in (("uncaught", run(raised)),
                     ("in deferrable", run(f"def main():\n {raised}\nsys.exit(downloads.deferrable(main))"))):
        line = next((x for x in got.stderr.splitlines() if x.startswith("deferred:")), "")
        same(f"a refusal {how} exits 75", got.returncode, downloads.DEFERRED_RC)
        same(f"and {how} says permission denied, naming the path, never that the disk is away",
             (line.startswith(f"{downloads.REFUSED_LINE} ({denied})"), "not mounted" in got.stderr,
              downloads.STOP_NOW in got.stderr, "end your turn" in line), (True, False, False, True))
    run(f"raise PermissionError(13, 'Permission denied', {os.fspath(downloads.ROOT / 'b.pdf')!r})")
    same("three refusals send one alert, naming the first file",
         (sent.read_text().count("refuses this account"), str(denied) in sent.read_text()), (1, True))

    # And no such reason is ever filed against a puzzle.
    for reason in (f"{downloads.REFUSED_LINE} ({denied}) -- x", f"PermissionError: [Errno 13] Permission denied: '{denied}'",
                   f"cp: cannot open '{denied}': Permission denied"):
        same(f"failed_inputs refuses: {reason[:40]}", failed_inputs.media_outage(reason), True)
    same("a refusal off the media root is the run's own", failed_inputs.media_outage(
        "PermissionError: [Errno 13] Permission denied: '/nowhere/else.json'"), False)
    state["missing"] = True

    # the post reader: an absent disk is no absent post.
    corroborate._posts["ids"] = {"independent-8564": [1]}
    puzzle = {"id": "independent-8564", "series": "independent", "entries": []}
    try:
        corroborate.fifteensquared.every(puzzle)
        raised = None
    except downloads.MediaMissing as e:
        raised = e
    same("the blog-post reader raises MediaMissing while the disk is missing", raised is not None, True)
    same("and that is an outage by media_down", raised is not None and downloads.media_down(raised), True)
    corroborate._posts.clear()

    # failed_inputs recognises it.
    same("MEDIA_DOWN reads the uncaught-hook line", bool(failed_inputs.MEDIA_DOWN.search(
        "deferred: media disk not mounted (/x)")), True)
    same("a FileNotFoundError on a post is an outage while the disk is missing", failed_inputs.media_outage(
        f"FileNotFoundError: [Errno 2] No such file or directory: '{post}'"), True)
    state["missing"] = False
    same("and a puzzle's own FileNotFoundError, disk there, is not", failed_inputs.media_outage(
        f"FileNotFoundError: [Errno 2] No such file or directory: '{post}'"), False)
    state["missing"] = True
    same("an unrelated reason is not", failed_inputs.media_outage("clue 5 across has no definition"), False)

    # 2. the burn's hold.
    same("a blog series' cold solve is held while the disk is missing", prereset_plan.media_held("independent-8564"), True)
    same("a series with no blog is not held", prereset_plan.media_held("timesjumbo-445"), False)
    state["missing"] = False
    same("nothing is held once the disk is back", prereset_plan.media_held("independent-8564"), False)
    state["missing"] = True

    # 3. the progress page: no write attempt while the disk is missing.
    page = Path(tmp) / "Checklist.html"
    page.write_text("<p>x</p>")
    gale_inbox.PUBLISHED = Path(tmp) / "published.json"
    calls = []
    gale_inbox.put = lambda *a: calls.append(a)
    same("publish returns False without a write attempt while the disk is missing",
         (gale_inbox.publish(path=page, out=io.StringIO()), calls), (False, []))
    state["missing"] = False
    same("and writes once the disk is back", (gale_inbox.publish(path=page, out=io.StringIO()), len(calls)), (True, 1))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("media outage: all checks passed" if fails == 0 else f"media outage: {fails} FAILED")
sys.exit(1 if fails else 0)
