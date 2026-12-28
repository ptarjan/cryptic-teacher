#!/usr/bin/env python3
# Does tools/tgrh_push.py delete a staged folder only once the far side holds
# it whole? The far side is this machine: the fake runner runs the PC's own
# commands locally, in a temp dir.
#
#     python3 tests/test_tgrh_push.py
import _path  # puts tools/ on sys.path
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import tgrh_push as t

tmp = Path(tempfile.mkdtemp())
staging, dest = tmp / "staging", tmp / "dest"


def run(command, data):
    res = subprocess.run(command.split(" -- ", 1)[1], shell=True, input=data, capture_output=True, check=False)
    return res.returncode, (res.stdout + res.stderr).decode()


def stage(name="1953-12-24", body=b"page"):
    folder = staging / "Item" / name
    folder.mkdir(parents=True)
    (folder / "GALE_IO1.pdf").write_bytes(body)
    (folder / "manifest.json").write_text(json.dumps({"files": [
        {"name": "GALE_IO1.pdf", "size": len(body), "sha256": hashlib.sha256(body).hexdigest()}]}))
    return folder


def push(runner=run):
    return t.push(staging, str(dest), runner, lambda *a: None)


def away(command, data):
    raise t.Unreachable


folder = stage()
assert push(away) == 0 and len(list(folder.iterdir())) == 2 and not (staging / "received.txt").exists()
# A damaged copy is not renamed, and stays staged.
assert push(lambda c, d: run(c, d.replace(b"page", b"pbge") if "tar -C" in c else d)) == 0
assert folder.exists() and not (dest / "Item" / "1953-12-24").exists()
# Anything the manifest does not name keeps the folder.
(folder / "note").write_text("x")
assert push() == 0 and (folder / "GALE_IO1.pdf").exists()
(folder / "note").unlink()
assert push() == 1 and not folder.exists()
assert (dest / "Item" / "1953-12-24" / "GALE_IO1.pdf").read_bytes() == b"page"
assert (staging / "received.txt").read_text() == "IO1\n"
# A stop after the rename, part way through deleting: delivered, finished off.
(stage() / "GALE_IO1.pdf").unlink()
assert push() == 1 and not folder.exists() and (staging / "received.txt").read_text() == "IO1\n"
# The PC has since moved it to tgrh_held: delivered still, and not sent again.
(tmp / "tgrh_held").mkdir()
(dest / "Item").rename(tmp / "tgrh_held" / "Item")
stage()
assert push() == 1 and not folder.exists() and not (dest / "Item").exists()
# A date's second page is counted in the log.
stage("1953-12-24~IO1")
lines = []
assert t.push(staging, str(dest), run, lines.append) == 1 and "1 of them <date>~<docId>" in lines[-1], lines
# Another page under a name the PC already has stays staged.
stage(body=b"other")
assert push() == 0 and (folder / "GALE_IO1.pdf").read_bytes() == b"other"
shutil.rmtree(tmp)
print("test_tgrh_push: ok")
# The PC holds another page of the date (one with no grid): this one goes beside it, on the next pass.
folder = staging / "Item" / "1953-12-24"
folder.mkdir()
(folder / "GALE_IO2.pdf").write_bytes(b"right")
(folder / "manifest.json").write_text(json.dumps({"files": [
    {"name": "GALE_IO2.pdf", "size": 5, "sha256": hashlib.sha256(b"right").hexdigest()}]}))
assert push() == 0 and not folder.exists() and folder.with_name("1953-12-24~IO2").is_dir()
assert push() == 1 and (dest / "Item" / "1953-12-24~IO2" / "GALE_IO2.pdf").read_bytes() == b"right"
# The same page with another manifest stays here.
folder = stage(body=b"page, again")
assert push() == 0 and folder.is_dir()
