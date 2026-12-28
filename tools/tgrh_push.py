#!/usr/bin/env python3
"""Copy the Telegraph pages staged here (gale_fetch.TGRH_STAGING) to the
gaming PC, and delete each one only once the PC holds it whole.

For each complete folder (<item>/<name>/ with a manifest.json): copy it to
DEST/<item>/.<name>.part, check every manifest file's size and sha256 there
and that nothing is extra, rename it to <name>, record the docId in
received.txt, then delete the manifest's files and the emptied folder. A
folder already at the destination, or in tgrh_held, with the same manifest is delivered; with
another, it stays staged and is reported, as is a folder holding anything its
manifest does not name. Safe to rerun after a stop at any step. An
unreachable PC leaves everything staged.

    python3 tools/tgrh_push.py [--staging DIR] [--dest DIR]
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

import desktop_hosts

DISTRO = "Ubuntu-24.04"
#: Where the pages go, as the PC's WSL names it.
DEST = "/mnt/d/cryptic-archive/tgrh_in"
#: Beside DEST, with the same <item>/<name> layout: the PC moves each folder it takes here.
HELD = "tgrh_held"
TIMEOUT = 600
#: A folder or file name that needs no quoting on either side's shell.
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._~-]*")


class Unreachable(Exception):
    pass


def ssh_run(command, data):
    """(exit status, output) of `command` on the PC with `data` on its stdin,
    over the first address that answers; raises Unreachable when none does."""
    from desktop_busy import SSH
    for host in desktop_hosts.remotes():
        try:
            res = subprocess.run([*SSH, host, command], input=data, capture_output=True, timeout=TIMEOUT, check=False)
        except (subprocess.TimeoutExpired, OSError):
            desktop_hosts.forget()
            continue
        if res.returncode != 255:  # ssh's own failure
            return res.returncode, (res.stdout + res.stderr).decode(errors="replace")
        desktop_hosts.forget()
    raise Unreachable


def bash(run, script):
    return run(f"wsl -d {DISTRO} -- bash -s", script.encode())


def deliver(folder, dest, run):
    """None once the PC holds `folder` whole, else why it does not."""
    body = (folder / "manifest.json").read_bytes()
    names = [f["name"] for f in json.loads(body)["files"]] + ["manifest.json"]
    item, name = folder.parent.name, folder.name
    if not all(NAME.fullmatch(n) for n in (item, name, *names)):
        return "a name in it is not a plain file name"
    other = sorted({p.name for p in folder.iterdir()} - set(names))
    if other:
        return f"holds what its manifest does not name: {', '.join(other)}"
    final, part = f"{dest}/{item}/{name}", f"{dest}/{item}/.{name}.part"
    held = f"{dest.rsplit('/', 1)[0]}/{HELD}/{item}/{name}"
    pdf = next((n for n in names if n.startswith("GALE_") and n.endswith(".pdf")), None)
    # dest first: the PC moving it meanwhile is then found in held.
    rc, out = bash(run, f's=absent\nfor d in {final} {held}; do [ -e $d ] || continue\n'
                        f'h=$(sha256sum $d/manifest.json | cut -d" " -f1)\n'
                        f'if [ "$h" = {hashlib.sha256(body).hexdigest()} ]; then s=same; break; fi\n'
                        f'if [ -e $d/{pdf} ]; then s=different; else s=another; fi; done\n'
                        f'if [ $s = absent ]; then rm -rf -- {part} || exit 1; fi; echo STATE=$s\n')
    if rc == 0 and "STATE=same" in out:
        return None
    if rc == 0 and "STATE=different" in out:
        return f"{item}/{name} is on the PC with another manifest"
    if rc == 0 and "STATE=another" in out:
        # The page got before had no grid, and this one was found for its date since: beside it, as an asked page goes.
        beside = folder.with_name(f"{name}~{pdf[5:-4]}") if pdf and "~" not in name else None
        if beside and not beside.exists():
            folder.rename(beside)
            return f"the PC holds another page of that date: goes as {beside.name}"
        return f"{item}/{name} is on the PC with another page"
    if rc or "STATE=absent" not in out:
        return f"asking failed ({rc}): {out[-300:]}"
    missing = [n for n in names if not (folder / n).is_file()]
    if missing:
        return f"missing here: {', '.join(missing)}"
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        for n in names:
            t.add(folder / n, arcname=n)
    rc, out = run(f'wsl -d {DISTRO} -- sh -c "mkdir -p {part} ; tar -C {part} -xf -"', tar.getvalue())
    if rc:
        return f"copy failed ({rc}): {out[-300:]}"
    rc, out = bash(run, f"""cd {part} || exit 1
python3 - <<'P' && cd .. && mv -T .{name}.part {name} && echo STATE=delivered
import hashlib, json, os, sys
m = json.load(open('manifest.json'))['files']
bad = [f['name'] for f in m if not os.path.isfile(f['name']) or os.path.getsize(f['name']) != f['size']
       or hashlib.sha256(open(f['name'], 'rb').read()).hexdigest() != f['sha256']]
extra = sorted(set(os.listdir('.')) - {{f['name'] for f in m}} - {{'manifest.json'}})
print('bad', bad, 'extra', extra)
sys.exit(bool(bad or extra))
P
""")
    return None if rc == 0 and "STATE=delivered" in out else f"check failed ({rc}): {out[-300:]}"


def receive(staging, docs):
    """Add `docs` to `staging`'s received.txt, on disk before returning."""
    path = staging / "received.txt"
    held = path.read_text() if path.exists() else ""
    new = [d for d in docs if d not in held.split()]
    if not new:
        return
    with open(path, "a") as f:
        f.write(("\n" if held and not held.endswith("\n") else "") + "".join(f"{d}\n" for d in new))
        f.flush()
        os.fsync(f.fileno())


def remove(folder):
    """Delete the manifest's files, the manifest last, and the empty folder."""
    for f in json.loads((folder / "manifest.json").read_bytes())["files"]:
        (folder / f["name"]).unlink(missing_ok=True)
    (folder / "manifest.json").unlink()
    folder.rmdir()


@contextlib.contextmanager
def alone(staging):
    """True while this pass holds the lock, False when another does."""
    import fcntl  # not at the top: the OCR desktop (Windows) may import this module
    with open(staging.with_name(f"{staging.name}.push.lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


def push(staging, dest=DEST, run=ssh_run, log=print):
    """One pass over `staging`'s complete folders; how many were delivered."""
    if not staging.is_dir():
        return 0
    done = seconds = 0
    with alone(staging) as mine:
        for folder in sorted(staging.glob("*/*")) if mine else ():
            if folder.name.startswith(".") or folder.parent.name.startswith(".") or not folder.is_dir():
                continue
            if not (folder / "manifest.json").is_file():
                if not any(folder.iterdir()):  # a stop between the manifest's deletion and this
                    folder.rmdir()
                continue
            try:
                why = deliver(folder, dest, run)
                if why is None:
                    names = [f["name"] for f in json.loads((folder / "manifest.json").read_bytes())["files"]]
                    receive(staging, [n[5:-4] for n in names if n.startswith("GALE_") and n.endswith(".pdf")])
                    remove(folder)
                    done += 1
                    seconds += "~" in folder.name
                    log(f"TGRH push: {folder.parent.name}/{folder.name} delivered")
                else:
                    log(f"TGRH push: {folder.parent.name}/{folder.name} left staged: {why}")
            except Unreachable:
                break
            except (OSError, ValueError, KeyError, TypeError) as ex:
                log(f"TGRH push: {folder.parent.name}/{folder.name} left staged: {type(ex).__name__}: {ex}")
    if done:
        log(f"TGRH push: {done} folder(s) delivered, {seconds} of them <date>~<docId>")
    return done


def main(argv=None):
    import gale_fetch
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--staging", type=Path, default=gale_fetch.TGRH_STAGING)
    ap.add_argument("--dest", default=DEST)
    a = ap.parse_args(argv)
    print(f"{push(a.staging, a.dest)} folder(s) delivered")
    return 0


if __name__ == "__main__":
    sys.exit(main())
