#!/usr/bin/env python3
# Does page_folders keep page files off the media disk: read from this machine's folder, else the cache, else
# the desktop's copy, and waiting (never read from the disk) where none of them can give one?
#
#     python3 tests/test_page_folders.py
#
# tools/downloads.py's PAGE_FOLDERS, page_folder and local_copy. The media disk and this machine's folder are
# temp folders, the desktop a stand-in for saved_scans.from_desktop.
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
# This machine's own config is left out, and set before downloads reads it.
os.environ["CT_LOCAL_CONFIG"] = str(TMP / "none.json")
os.environ["CT_DOWNLOADS"] = str(TMP / "media" / "cryptic-setter-data")
os.environ["CT_MEDIA_COPIES"] = str(TMP / "cache")

import _path  # puts tools/ on sys.path
from _check import indented as check, fails
import downloads
import saved_scans

ROOT = TMP / "media" / "cryptic-setter-data"
HERE = TMP / "here" / "cryptic-setter-data" / "editions"
GALE = TMP / "here" / "Gale crosswords" / "Listener"
downloads.PAGE_FOLDERS = [str(HERE), str(GALE)]

check("a folder with its own entry is kept here", downloads.page_folder(TMP / "media" / "Gale crosswords" / "Listener") == GALE)
check("a folder under an entry keeps its media path", downloads.page_folder(ROOT / "editions" / "a") == ROOT / "editions" / "a")
check("a folder with no entry keeps its media path", downloads.page_folder(ROOT / "tls") == ROOT / "tls")

asked, there, away = [], {}, []


def desktop(names, seconds=0):
    asked.extend(names)
    if away:
        raise OSError("off")
    return {n: there[n] for n in names if n in there}


saved_scans.from_desktop = desktop


def page(name):
    path = ROOT / "editions" / "a" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"on the media disk")
    return path


def reads(path):
    try:
        return downloads.read_bytes(path)
    except downloads.PageWaiting:
        return "waiting"
    except FileNotFoundError:
        return "none"


local = page("leaf_1.jpg")
(HERE / "a").mkdir(parents=True)
(HERE / "a" / "leaf_1.jpg").write_bytes(b"here")
check("this machine's file is read, the desktop not asked", reads(local) == b"here" and not asked)

fetched = page("leaf_2.jpg")
there["cryptic-setter-data/editions/a/leaf_2.jpg"] = b"from the desktop"
check("a page not here is fetched from the desktop", reads(fetched) == b"from the desktop")
del asked[:]
check("and is then read off the cache", reads(fetched) == b"from the desktop" and not asked)

check("a page the desktop lacks waits, not read off the media disk", reads(page("leaf_3.jpg")) == "waiting")
check("a page that is nowhere is missing, not waiting", reads(ROOT / "editions" / "a" / "leaf_9.jpg") == "none")

away.append(1)
check("with the desktop off a page waits", reads(page("leaf_4.jpg")) == "waiting")
check("a waiting page defers its unit as a missing disk does", issubclass(downloads.PageWaiting, downloads.MediaMissing))
check("what is here is still read with the desktop off", reads(local) == b"here")

downloads._DESKTOP["failed"] = None
other = ROOT / "other" / "leaf_1.jpg"
other.parent.mkdir(parents=True)
other.write_bytes(b"on the media disk")
check("a page under no entry is read as before", reads(other) == b"on the media disk")
# The folder constants are set at import, so a second process reads them off a config that lists the folders.
listed = {name: str(TMP / "here" / "cryptic-setter-data" / folder)
          for name, folder in (("NATION_SCANS", "nation-scans"), ("BLOG_PREFETCH", "blog-prefetch"))}
config = TMP / "listed.json"
config.write_text(json.dumps({"media_root": str(TMP / "media"), "page_folders": list(listed.values())}))
env = {k: v for k, v in os.environ.items() if k != "CT_DOWNLOADS"} | {"CT_LOCAL_CONFIG": str(config)}
seen = json.loads(subprocess.run(
    [sys.executable, "-c", "import json, sys; sys.path.insert(0, sys.argv[1]); import downloads; "
     "print(json.dumps({n: str(getattr(downloads, n)) for n in sys.argv[2:]}))",
     str(Path(downloads.__file__).parent), *listed], env=env, capture_output=True, text=True, check=True).stdout)
for name, here in listed.items():
    check(f"{name} is kept where page_folders lists it", seen[name] == here)
# A page its listed folder lacks is read from the media disk, that file alone; one it holds is read there.
editions = TMP / "here" / "cryptic-setter-data" / "archive_org_editions"
there = TMP / "media" / "cryptic-setter-data" / "archive_org_editions" / "item"
there.mkdir(parents=True)
(there / "only-there.pdf").write_bytes(b"media")
(there / "both.pdf").write_bytes(b"media")
(editions / "item").mkdir(parents=True)
(editions / "item" / "both.pdf").write_bytes(b"here")
config.write_text(json.dumps({"media_root": str(TMP / "media"), "page_folders": [str(editions)]}))
got = subprocess.run(
    [sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import downloads; "
     "a = downloads.ARCHIVE_ORG / 'item'; "
     "print(downloads.ARCHIVE_ORG, downloads.read_bytes(a / 'both.pdf').decode(), "
     "downloads.read_bytes(a / 'only-there.pdf').decode())", str(Path(downloads.__file__).parent)],
    env=env | {"HOME": str(TMP / "home")}, capture_output=True, text=True, check=True).stdout.split()
check("a page is read in its listed folder, else singly off the media disk", got == [str(editions), "here", "media"])
sys.exit(1 if fails else 0)
