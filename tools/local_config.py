"""This machine's own details, kept out of the repo.

The repo is public, so nothing that says where the maintainer's machines are
(addresses, ssh users and key files, the media disk's mount, home directories)
is tracked. It lives in one untracked JSON file, by default
~/.config/cryptic-teacher/local.json (CT_LOCAL_CONFIG names another), e.g.:

    {"desktop_user": "gpuuser",
     "desktop_addresses": ["192.0.2.10", "100.64.0.10"],
     "vlm_port": 8000,
     "desktop_home": "C:\\\\ocr",
     "mac_host": "user@mac.example",
     "mac_ssh_key": "~/.ssh/id_ed25519",
     "media_root": "/mnt/media",
     "household_dir": "~/github/household",
     "ledger_root": "",
     "desktop_ledger_mirror": "",
     "host_disk_file": "",
     "small_footprint": false}

small_footprint (true or false) and the small_footprint_* settings name no
machine: they are what this machine can afford (tools/footprint.py).

host_disk_file is for a container whose disk is a file on its host's: a JSON file
{"free_gb": 40} the host keeps current, on the disk it speaks for. df there shows
the image's room, not the host's (footprint.free_bytes).

pile_feed is the desktop's folder of its reader's daily event files, "D:/..." (tools/pile_track.py).

desktop_media_copy is the desktop's copy of the media disk, "<container>:<folder>" (tools/saved_scans.py copies a scan
this machine lacks from it, and downloads asks it for a page before the media disk).

page_folders says where page files are (downloads.PAGE_FOLDERS): the folders of the media disk this machine keeps on
its own disk, each a local directory whose path ends with the folder's own from the media disk's root
(".../cryptic-setter-data/listener", ".../Gale crosswords/Listener"). Their page files are never read off the media
disk: what the folder and the cache lack is fetched from desktop_media_copy, and waits while that can't be asked.

media_copies_gb is the gigabytes of media files this machine keeps on its own disk (downloads.local_copy): a copy
goes only to make room, and a settled page or Trove article is not asked of the media disk again. 0 keeps the
small, day-long cache.

ledger_root is a folder on this machine's own disk for the scan ledgers (<it>/archive_org_editions/, downloads.ledger);
"" keeps them beside the scans. desktop_ledger_mirror is the folder on the desktop, a path in its WSL with no spaces,
where tools/pc_ledgers.py keeps the desktop's copy of them.

Every key can also be given by environment variable, CT_<KEY IN CAPITALS>
(CT_DESKTOP_ADDRESSES="a b"), which wins over the file: the tests set these to
fake values. A key set nowhere takes the neutral default below, which names no
real machine: a caller needing a host that is unset fails on the empty value
(require() says which key), it never reaches a stranger's machine.
"""
import json
import os
from pathlib import Path

PATH = Path(os.path.expanduser(os.environ.get("CT_LOCAL_CONFIG") or "~/.config/cryptic-teacher/local.json"))

#: key -> neutral default.
DEFAULTS = {
    "desktop_user": "",
    "desktop_addresses": [],
    "vlm_port": 0,
    "desktop_home": "",
    "mac_host": "",
    "mac_ssh_key": "",
    "media_root": "~/media",
    # A folder on the local disk for the recurring jobs' own caches (downloads.JOBS_ROOT), so
    # they do not read the media disk. Empty: they stay under media_root.
    "jobs_root": "",
    "household_dir": "~/github/household",
    "host_disk_file": "",
    "pile_feed": "",
    "desktop_media_copy": "",
    "media_copies_gb": 0,
    "page_folders": [],
    "ledger_root": "",
    "desktop_ledger_mirror": "",
    "small_footprint": False,
    "small_footprint_unit_trees": 1,
    "small_footprint_burn_width": 4,
    "small_footprint_free_gb": 5,
    "small_footprint_hours": "",
}


def _file():
    try:
        got = json.loads(PATH.read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def get(key):
    """`key`'s value: the CT_<KEY> environment variable, else the file's, else
    the default. A list-valued key from the environment is split on commas and
    whitespace, an int one is parsed, a true/false one is true for 1, true, yes
    or on."""
    default = DEFAULTS[key]
    env = os.environ.get("CT_" + key.upper())
    if env is not None:
        if isinstance(default, bool):
            return env.strip().lower() in ("1", "true", "yes", "on")
        if isinstance(default, list):
            return env.replace(",", " ").split()
        return int(env) if isinstance(default, int) else env
    got = _file().get(key)
    if got is None or type(got) is not type(default):
        return default
    return got


def path(key):
    """`key`'s value as a path string with ~ expanded."""
    return os.path.expanduser(get(key))


def require(key):
    """`key`'s value, or a SystemExit naming the key when it is unset."""
    got = get(key)
    if not got:
        raise SystemExit(f"{key} is not set: add it to {PATH} or export CT_{key.upper()}")
    return got


if __name__ == "__main__":
    # For shell callers: `python3 tools/local_config.py household_dir` prints
    # the value (a list one a line, a string ~-expanded).
    import sys
    if len(sys.argv) != 2 or sys.argv[1] not in DEFAULTS:
        sys.exit("usage: local_config.py " + "|".join(DEFAULTS))
    _v = get(sys.argv[1])
    print("\n".join(_v) if isinstance(_v, list) else os.path.expanduser(str(_v)))
