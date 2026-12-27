#!/usr/bin/env python3
"""Put each page a fetcher lays out on the gaming PC's own disk too, under the names it has on the media share,
for the scan reader, which reads only from there.

A fetcher calls stage() with the bytes it already holds: they are kept in SPOOL, one folder a page with a
manifest.json, and send_soon() copies what SPOOL holds to DEST/<item>/<edition>/ in a thread of its own, so a PC that is
off or slow neither fails nor slows the download: the page stays in SPOOL for a later pass. On the PC the files land in a
hidden folder beside, are checked against the manifest, and only then renamed in; into an edition already there (its
second page) they go file by file, pages.json last. Only then is the page dropped from SPOOL. While SPOOL holds SPOOL_MAX, a new page is
not kept but named in UNSENT, to be copied by hand.

    python3 tools/page_push.py    # one pass over what is waiting
"""
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import threading
import time
from pathlib import Path

import tgrh_push

#: Where the pages go, as the PC's WSL names D:\\cryptic-archive\\new-pages.
DEST = "/mnt/d/cryptic-archive/new-pages"
SPOOL = Path(os.path.expanduser("~/.cache/gale_inbox/new_pages"))
UNSENT = SPOOL.with_name("new_pages_unsent.txt")
SPOOL_MAX = 5 * 10 ** 9
_SENDER = []


def waiting(spool=None):
    """The whole pages in `spool`, oldest first."""
    return sorted(p for p in (spool or SPOOL).glob("[0-9]*") if (p / "manifest.json").is_file())


def stage(item, name, files, spool=None, log=print):
    """Keep `files` ({file name: bytes}) of edition `item`/`name` for the PC; whether they were kept. Never raises
    for a disk's sake: the page is already on the media share."""
    spool = spool or SPOOL
    try:
        spool.mkdir(parents=True, exist_ok=True)
        held = sum(f.stat().st_size for p in spool.iterdir() if p.is_dir() for f in p.iterdir())
        if held >= SPOOL_MAX:
            with open(UNSENT if spool == SPOOL else spool.with_name(UNSENT.name), "a") as f:
                f.write(f"{item}/{name}\n")
            log(f"new-pages: {held / 1e9:.1f} GB waits for the PC already; {item}/{name} is not kept for it")
            return False
        at = f"{time.time_ns()}.{item}.{name}"
        tmp = spool / f".{at}"
        tmp.mkdir()
        for n, data in files.items():
            (tmp / n).write_bytes(data)
        (tmp / "manifest.json").write_text(json.dumps({"item": item, "name": name, "files": [
            {"name": n, "size": len(d), "sha256": hashlib.sha256(d).hexdigest()} for n, d in files.items()]}))
        tmp.rename(spool / at)
        return True
    except OSError as ex:
        log(f"new-pages: {item}/{name} is not kept for the PC: {type(ex).__name__}: {ex}")
        return False


def deliver(folder, dest, run):
    """None once the PC holds the page `folder` whole under `dest`, else why it does not."""
    m = json.loads((folder / "manifest.json").read_text())
    item, name, names = m["item"], m["name"], sorted((f["name"] for f in m["files"]), key=lambda n: n == "pages.json")
    if not all(tgrh_push.NAME.fullmatch(n) for n in (item, name, *names)):
        return "a name in it is not a plain file name"
    final, part = f"{dest}/{item}/{name}", f"{dest}/{item}/.{folder.name.split('.')[0]}.part"
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        for n in names:
            t.add(folder / n, arcname=n)
    rc, out = run(f'wsl -d {tgrh_push.DISTRO} -- sh -c "mkdir -p {part} ; tar -C {part} -xf -"', tar.getvalue())
    if rc:
        return f"copy failed ({rc}): {out[-300:]}"
    rc, out = tgrh_push.bash(run, f"""cd {part} || exit 1
python3 - <<'P' || exit 1
import hashlib, json, os, sys
bad = [f['name'] for f in json.loads('''{json.dumps(m["files"])}''') if not os.path.isfile(f['name'])
       or os.path.getsize(f['name']) != f['size'] or hashlib.sha256(open(f['name'], 'rb').read()).hexdigest() != f['sha256']]
print('bad', bad)
sys.exit(bool(bad))
P
cd {dest}/{item} || exit 1
if [ -e {final} ]; then
  for f in {" ".join(names)}; do mv -f {part}/$f {final}/$f || exit 1; done
  rmdir {part}
else
  mv -T {part} {final} || exit 1
fi
echo STATE=delivered
""")
    return None if rc == 0 and "STATE=delivered" in out else f"check failed ({rc}): {out[-300:]}"


def push(spool=None, dest=DEST, run=tgrh_push.ssh_run, log=print):
    """One pass over `spool`, oldest first; how many pages the PC took. Ends at once when the PC does not answer."""
    spool, done = spool or SPOOL, 0
    if not waiting(spool):
        return 0
    with tgrh_push.alone(spool) as mine:
        for folder in waiting(spool) if mine else ():
            try:
                why = deliver(folder, dest, run)
            except tgrh_push.Unreachable:
                log(f"new-pages: the PC does not answer; {len(waiting(spool))} page(s) wait for it")
                break
            except (OSError, ValueError, KeyError) as ex:
                why = f"{type(ex).__name__}: {ex}"
            rel = "/".join(folder.name.split(".", 2)[1:])
            if why:
                log(f"new-pages: {rel} waits still: {why}")
                continue
            shutil.rmtree(folder)
            done += 1
            log(f"{time.strftime('%H:%M:%S')} new-pages: {rel} is on the PC")
    return done


def send_soon(log=print):
    """Start a pass in a thread of its own, unless one is running: a page staged meanwhile goes with the next."""
    if _SENDER and _SENDER[0].is_alive():
        return
    _SENDER[:] = [threading.Thread(target=push, kwargs={"log": log}, daemon=True)]
    _SENDER[0].start()


if __name__ == "__main__":
    print(f"{push()} page(s) sent, {len(waiting())} waiting")
    sys.exit(0)
