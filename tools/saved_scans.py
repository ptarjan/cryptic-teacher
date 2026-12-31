"""Where a page's saved scan is, or why it can't be reached.

A filer that checks a typed page against its picture must know "the scan shows no grid" from "nobody looked at the
scan": Scans.named() gives each file asked for a path or a plain reason, never neither. A file this machine lacks is
copied from the desktop's copy of the media disk where local_config's desktop_media_copy names one: that file alone,
into a folder of its own, gone at clear().
"""
import hashlib
import io
import subprocess
import tarfile
import tempfile
from pathlib import Path

import downloads
import local_config

#: What a link to a scan not yet copied to this machine points at.
PLACEHOLDER = ".not-copied"
#: Seconds one page's files have to come over.
FETCH_SECONDS = 180


def local(folder, name, under=("",)):
    """(path, None) of the saved file `name` in `folder` or its subfolders `under` (the last that has it, as
    gale_listener.pages_named takes it), or (None, why)."""
    folder = Path(folder)
    why = f"the folder of saved pages is not on this machine ({folder.name})" if not folder.is_dir() \
        else f"{name} is not in the folder of saved pages"
    for sub in reversed(tuple(under)):
        path = folder / sub / name
        if path.is_symlink() and path.readlink().name == PLACEHOLDER:
            why = f"{name} is not copied to this machine yet"
        elif path.is_file():
            if path.stat().st_size:
                return path, None
            why = f"the saved file {name} is empty"
    return None, why


def unreached(whys):
    """The reasons `whys` ({name: why}) as a held page's result."""
    return f"held: the page's scan can't be reached: {'; '.join(sorted(set(whys.values())))}"[:300]


def from_desktop(names, seconds=FETCH_SECONDS):
    """{name: bytes} of those of `names` (paths in the media folder) the desktop's copy has, {} where local_config names
    no such copy. Raises OSError where it can't be asked. The names go over stdin: they have spaces in them."""
    if not (at := local_config.get("desktop_media_copy")):
        return {}
    import desktop_hosts
    from desktop_busy import SSH
    container, _, root = at.partition(":")
    asked = "".join(f"{n}\n" for n in names).encode()
    why = "no address of it is set"
    for host in desktop_hosts.remotes():
        try:
            # a name it lacks is no failure (tar's 1 and 2 are read by what came); ssh's own failure is 255
            got = subprocess.run([*SSH, host, f'wsl -e docker exec -i {container} tar -C "{root}" -h --ignore-failed-read '
                                  "--verbatim-files-from -cf - -T -"], input=asked, capture_output=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            why = f"no answer in {seconds} seconds"
            continue
        if got.returncode == 0:
            with tarfile.open(fileobj=io.BytesIO(got.stdout)) as tar:
                return {m.name: tar.extractfile(m).read() for m in tar if m.isfile() and m.name in names}
        why = got.stderr.decode(errors="replace").strip().splitlines()[-1:] or [f"exit {got.returncode}"]
        why = why[0][:120]
    raise OSError(why)


class Scans:
    """The saved scans of one page at a time; `fetch` (from_desktop's shape) is asked for the files not on this machine."""

    def __init__(self, fetch=from_desktop):
        self.fetch, self.tmp = fetch, None

    def named(self, folder, shas, under=("",)):
        """({name: path}, {name: why it can't be reached}) of the files `shas` ({name: its sha256, or None where no
        ledger holds one}) saved in `folder` or its subfolders `under`. A file copied over that is not the one the
        ledger read is not reached."""
        have, lacking = {}, {}
        for name in shas:
            path, why = local(folder, name, under)
            if path:
                have[name] = path
            else:
                lacking[name] = why
        media = downloads.GALE_CROSSWORDS.parent
        if not lacking or not Path(folder).is_relative_to(media):
            return have, lacking
        inside = Path(folder).relative_to(media)
        asked = {(inside / sub / name).as_posix(): name for name in lacking for sub in under}
        try:
            got = self.fetch(list(asked))
        except (OSError, tarfile.TarError) as e:
            return have, {n: f"{why}, and the desktop's copy could not be asked: {e}" for n, why in lacking.items()}
        for at, data in got.items():
            name = asked[at]
            if not data or shas[name] and hashlib.sha256(data).hexdigest() != shas[name]:
                lacking[name] = f"the desktop's copy of {name} is not the file our reader read"
                continue
            if self.tmp is None:
                self.tmp = tempfile.TemporaryDirectory(prefix="saved-scans-")
            path = Path(self.tmp.name) / at
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            have[name] = path
        return have, {n: why for n, why in lacking.items() if n not in have}

    def clear(self):
        """The files copied over are deleted."""
        if self.tmp:
            self.tmp.cleanup()
            self.tmp = None
