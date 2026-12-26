#!/usr/bin/env python3
# tools/laptop_ocr.py collect over a PC copy of the media share (CT_LOCAL_MIRROR): an answer whose filing opens a page not
# copied yet is left pending with the page asked of the copier, the next answer is filed, and it is not tried again until
# the page is there; and an alert whose room is refused (tools/alert.sh) still reaches one.
#
#     python3 tests/test_laptop_collect_waits.py
#
# No OCR, no model, no bridge: temp dirs and stand-ins only.
import argparse
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import types
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
share = tmp / "share"
ready = share / ".mirror" / "ready.txt"
os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DOWNLOADS=str(share), CT_LOCAL_MIRROR=str(ready),
                  CT_MANIFEST=str(tmp / "manifest"), CT_LAPTOP_HOLD=str(tmp / "hold.json"))
os.chdir(REPO / "tools")
import _path  # puts tools/ on sys.path
import local_mirror
import laptop_hold
import laptop_ocr as lo
from _check import want_got_expected as check, fails

ITEM = "archive_org_editions/GaleTelegraph1959UKEnglish"
MARKER = share / ITEM / "1959-08-22"  # listed, not copied: mode 0 there, refused here by a stand-in (tests may run as root)
ready.parent.mkdir(parents=True)
MARKER.mkdir(parents=True)
rels = [f"GaleTelegraph1959UKEnglish/1959-09-0{n}" for n in (1, 2)]
ready.write_text("".join(r + "\n" for r in rels))

real_stat = os.stat


def stat(p, *a, **k):
    if str(p).startswith(str(MARKER)) and not opened:
        raise PermissionError(13, "Permission denied", str(p))
    return real_stat(p, *a, **k)


opened, tried, filed = [], [], []
os.stat = stat


def scan_unit(paper, rel, cache):
    tried.append(rel)
    if rel == rels[0]:  # a late titler opening a neighbouring edition
        try:
            os.stat(MARKER / "leaf_0.jpg")
        except Exception:  # as scan_anywhere's readers: the copy's miss must pass through
            pass
    filed.append(rel)
    return "scanned"


sys.modules["file_archive_org_puzzles"] = types.SimpleNamespace(FILERS={"telegraph": None}, CACHE=share, CROPS=tmp / "crops",
                                                                 scan_unit=scan_unit)
expect = {"versions": {}, "scanKey": "s"}
lo.expectations = lambda paper=None: {"versions": {}, "readKey": "r"}
state, results = tmp / "state", tmp / "results"
(state / "pending").mkdir(parents=True)
results.mkdir()
for n, rel in enumerate(rels):
    key = f"scan_{n}"
    header = {"key": key, "kind": "scan", "expect": expect, "made": expect, "got": {"found": {}}, "cropsBytes": 0, "sha1": "x"}
    lo.write_atomic(results / f"{key}.result", lo.dump(header, b""))
    lo.write_atomic(state / "pending" / f"{key}.json",
                    json.dumps({"kind": "scan", "paper": "telegraph", "rel": rel, "expect": expect}).encode())
empty = io.BytesIO()
tarfile.open(fileobj=empty, mode="w").close()
lo.install_crops = lambda fa, data: None
holds = [f"scan|telegraph|{r}" for r in rels]
laptop_hold.add(holds, 1)


def collect():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        lo.cmd_collect(argparse.Namespace(warm=False, share=str(tmp / "laptop"), results=str(results), state=str(state),
                                          compare=False, strict=False))
    return out.getvalue()


need = f"{ITEM}/1959-08-22"
said = collect()
check("the answer that needs the uncopied page waits for it", True, f"scan_0: later: waits for {need}" in said)
check("the next answer is filed", [rels[1]], filed)
check("only the filed one is marked done", ["scan_1.json"], sorted(p.name for p in (state / "done").iterdir()))
check("the waiting one keeps its hold", {holds[0]}, set(laptop_hold.load()))
wants = [json.loads(line) for line in (Path(str(ready) + ".wants")).read_text().splitlines()]
check("the page is asked of the copier, as the unit's", True,
      {"unit": f"scan|telegraph|{rels[0]}", "need": need, "op": "read"} in wants)
check("the guard is off after it", True, os.stat is stat)

tried.clear()
said = collect()
check("still not copied: not tried again", ([], True), (tried, f"scan_0: later: waits for {need}" in said))

opened.append(1)
with open(ready, "a") as f:
    f.write("GaleTelegraph1959UKEnglish/1959-08-22\n")
local_mirror.refresh(force=True)
collect()
check("copied: filed", [rels[0]], tried)
check("both done, no hold left", (2, {}), (len(list((state / "done").iterdir())), laptop_hold.load()))
os.stat = real_stat

# ---- the alert: a room the bridge refuses
(tmp / "house" / "tools").mkdir(parents=True)
wake = tmp / "house" / "tools" / "wake.sh"
wake.write_text(f'#!/bin/sh\necho "$2" >> "{tmp}/sent"\n[ "$2" != cryptic-crosswords ]\n')
wake.chmod(0o755)
env = {k: v for k, v in os.environ.items() if not k.startswith("ALERT_") and k != "HOUSEHOLD_LIVE_CHECKOUT"}
env.update(ALERT_ENV_FILE=str(tmp / "house" / ".env"), ALERT_STATE_DIR=str(tmp / "alerts"))
out = subprocess.run(["bash", "-c", '. "$1"; alert "a file refuses this account"', "_", str(REPO / "tools" / "alert.sh")],
                     env=env, capture_output=True, text=True).stdout
check("a refused room: the alert goes on to the room that does the work", ["cryptic-crosswords", "cryptic-desktop"],
      (tmp / "sent").read_text().split())
check("and counts as sent", False, "could not be sent" in out)

sys.exit(1 if fails else 0)
