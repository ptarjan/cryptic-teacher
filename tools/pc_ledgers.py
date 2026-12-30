#!/usr/bin/env python3
"""The exchange of scan-ledger rows with the gaming PC, one pass.

    python3 tools/pc_ledgers.py      # tools/corpus_queue.py tick runs it, hourly

The ledgers are on this machine's disk (downloads.ledger: local_config ledger_root). The PC cannot see that disk,
so a mirror of the two filer ledgers and the reread requests is kept on the PC's own disk (local_config
desktop_ledger_mirror, a path in its WSL), written over ssh. The PC reads its rows from the mirror and leaves its
own in the mirror's _from_pc/; they are copied into the _from_pc/ beside the ledgers here and merged
(tools/merge_pc_rows.py). The mirror is checked by the sha256 of everything it holds, never by size or tail, so a
ledger rewritten in place (same length) is sent whole.

The mirror also holds what only the PC writes, copied one way to beside ledger_root's folder of ledgers: its live
Trove filer ledger (downloads.TROVE_LIVE, read by tools/coverage.py), whole, checked by sha256, renamed into place,
with the PC's mtime.

The old route, ledgers beside the scans on the media share, is served until it is retired:

  - a row added to a share ledger (a process that began before the move) is drained into the ledger here, past the
    offset already drained; a share ledger whose drained part changed is reported and not drained;
  - until the PC has used the mirror (a file of its own appears there), rows made here are also appended to the share's
    ledgers, and its drops on the share are merged;
  - once it has, and QUIET passes in a row find nothing on the share, the share is not touched again.
"""
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import dir_cache
import downloads
import json_merge
import local_config
import media_manifest
import merge_pc_rows as pc
import scan_queue

LEDGERS = ("filed.jsonl", "filed-gale.jsonl")
REQUESTS = "scan_reread_requests.jsonl"
#: {"media": {ledger: [bytes drained, their sha256]}, "switched": when the PC's first mirror drop was seen,
#: "quiet": passes since with nothing on the share, "retired": when the share was let go, "said": {key: problem}}
STATE = media_manifest.DIR / "pc-ledgers.json"
#: A day: a process begun before the move may still append to the share.
QUIET = 24
#: Seconds one ssh command may take: the first mirror of both ledgers is one.
SSH_SECONDS = 240


def whole_lines(data):
    return data[:data.rfind(b"\n") + 1]


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(path):
    """The complete lines of `path` (a share ledger through its local copy), b"" when it is missing."""
    try:
        return whole_lines(Path(dir_cache.local_copy(path)).read_bytes())
    except FileNotFoundError:
        return b""


def missing(data, held):
    """The lines of `data` that `held` has nowhere, each once, in order."""
    have = {hashlib.sha256(x).digest() for x in held.split(b"\n")}
    out = []
    for line in data.split(b"\n"):
        digest = hashlib.sha256(line).digest()
        if line.strip() and digest not in have:
            have.add(digest)
            out.append(line + b"\n")
    return b"".join(out)


def put_drop(drop, name, data):
    """Write `data` as a drop file merge_pc_rows takes: the file, then its .sha256."""
    drop.mkdir(parents=True, exist_ok=True)
    json_merge.write_atomic(drop / name, data)
    json_merge.write_atomic(drop / (name + ".sha256"), (_sha(data) + "\n").encode())


def drain(name, share, ledger, drop, state):
    """Take the rows added to the share's `name` since the last pass into a drop file; returns how many."""
    data = _read(share / name)
    at, digest = state["media"].get(name) or [0, _sha(b"")]
    if len(data) < at <= (share / name).stat().st_size:
        raise OSError(f"the local copy of {name} is behind it")
    if len(data) < at or _sha(data[:at]) != digest:
        raise pc.Refused(f"{share / name} was rewritten, not appended to, since it was last drained; "
                         "none of its new rows were taken")
    new = missing(data[at:], _read(ledger)) if len(data) > at else b""
    if new:
        put_drop(drop, f"{Path(name).stem}.media{time.time_ns()}.jsonl", new)
    state["media"][name] = [len(data), _sha(data)]
    return new.count(b"\n")


def feed(name, share, ledger):
    """Append to the share's ledger the rows only the ledger here has, ordered so each standing read stays last;
    returns how many lines."""
    rows = pc.rows_of(missing(_read(ledger), _read(share / name)))[0]
    if not rows:
        return 0
    sent = []

    def make():
        local = dir_cache.local_copy(share / name)
        size = (share / name).stat().st_size
        if os.stat(local).st_size != size:
            raise pc.Deferred(f"the local copy of {name} is behind it")
        data = pc.plan(local, size, rows)[0]
        sent.append(data.count(b"\n"))
        return data

    scan_queue.append_locked(share / name, make)
    return sum(sent)


class Mirror:
    """The folder of copies on the PC (`root`, a path in its WSL, no spaces), over ssh."""

    def __init__(self, root, run=None):
        self.base, self.run = root.rstrip("/"), run or self._ssh
        self.root = f"{self.base}/{downloads.ARCHIVE_ORG.name}"
        self.host = None

    def _ssh(self, command, data=None):
        """The stdout of the shell `command` in the PC's WSL; OSError when it can't be run."""
        import desktop_hosts
        from desktop_busy import SSH
        why = "no address of the PC is set"
        for host in [self.host] if self.host else desktop_hosts.remotes():
            try:
                got = subprocess.run([*SSH, host, f'wsl -e sh -c "{command}"'], input=data or b"",
                                     capture_output=True, timeout=SSH_SECONDS)
            except subprocess.TimeoutExpired:
                why = f"no answer in {SSH_SECONDS} seconds"
                continue
            if got.returncode == 0:
                self.host = host
                return got.stdout
            why = (got.stderr.decode(errors="replace").strip().splitlines() or [f"exit {got.returncode}"])[-1][:200]
        raise OSError(why)

    def _held(self, path):
        """(size, sha256) of the mirror's `path`, made empty when it is not there."""
        out = self.run(f"mkdir -p {self.root}/_from_pc && touch {path} && stat -c %s {path} && sha256sum {path}")
        size, digest = out.split()[:2]
        return int(size), digest.decode()

    def push(self, name, data):
        """Make the mirror's `name` hold `data`; returns the bytes sent. Only the tail is sent when everything the
        mirror holds is the start of `data`, else the whole file under another name, renamed over it."""
        path = f"{self.root}/{name}"
        size, digest = self._held(path)
        want = _sha(data)
        if size == len(data) and digest == want:
            return 0
        appends = size <= len(data) and _sha(data[:size]) == digest
        rest = data[size:] if appends else data
        into = f"gunzip -c >> {path}" if appends else f"gunzip -c > {path}.part && mv {path}.part {path}"
        self.run(into, gzip.compress(rest, 1))
        size, digest = self._held(path)
        if (size, digest) != (len(data), want):
            raise OSError(f"the mirror's {name} is {size} bytes, sha256 {digest}, after sending {len(data)}, {want}")
        return len(rest)

    def drops(self):
        """The names of the finished files in the mirror's _from_pc: those with their .sha256."""
        names = set(self.run(f"mkdir -p {self.root}/_from_pc && ls {self.root}/_from_pc").decode().split())
        return sorted(n for n in names if pc.NAME.fullmatch(n) and n + ".sha256" in names)

    def fetch(self, drop):
        """Copy each finished drop not yet here into `drop`; returns the names on the mirror."""
        names = self.drops()
        for name in names:
            if not (drop / (name + ".sha256")).exists():
                drop.mkdir(parents=True, exist_ok=True)
                for part in (name, name + ".sha256"):  # the sum last: the merge waits for it
                    json_merge.write_atomic(drop / part, self.run(f"cat {self.root}/_from_pc/{part}"))
        return names


def fetch_file(mirror, name, dest):
    """Make `dest` the mirror's `name`, a file only the PC writes, with the PC's mtime; returns the bytes copied.
    Nothing while the mirror has none (its folder is made, for the PC to write into). OSError, `dest` untouched,
    when the bytes copied are not those summed."""
    path = f"{mirror.base}/{name}"
    held = mirror.run(f"mkdir -p {path.rsplit('/', 1)[0]} && if [ -f {path} ]; then stat -c %Y {path} "
                      f"&& sha256sum {path}; fi").split()
    if not held:
        return 0
    at, digest = int(held[0]), held[1].decode()
    copied = 0
    if not dest.exists() or _sha(dest.read_bytes()) != digest:
        data = mirror.run(f"cat {path}")
        if _sha(data) != digest:
            raise OSError(f"the mirror's {name} changed while it was copied")
        dest.parent.mkdir(parents=True, exist_ok=True)
        json_merge.write_atomic(dest, data)
        copied = len(data)
    os.utime(dest, (at, at))
    return copied


def _share_requests(here, share):
    """The reread requests: this machine's own list into the copy beside the ledgers, and that copy onto the share."""
    import share_reread_requests
    try:
        if scan_queue.REQUESTS.exists() and (here / REQUESTS).exists():
            share_reread_requests.share(scan_queue.REQUESTS, here / REQUESTS)
        if share is not None:
            share_reread_requests.share(here / REQUESTS, share / REQUESTS)
    except ValueError as e:
        print(f"pc ledgers: reread requests: {e}", flush=True)


def tick(mirror=None, here=None, share=None, state_path=None):
    """One pass; returns the problems not reported before. Without ledger_root the ledgers are still on the share and
    there is only the merge."""
    here = here or downloads.LEDGER_DIR
    share = share or downloads.ARCHIVE_ORG
    if here is None:
        return pc.tick()
    state_path = state_path or STATE
    if mirror is None and local_config.get("desktop_ledger_mirror"):
        mirror = Mirror(local_config.get("desktop_ledger_mirror"))
    state_path.parent.mkdir(parents=True, exist_ok=True)
    import fcntl  # not at the top: the OCR desktop (Windows) can import this module
    with open(state_path.with_suffix(".lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return []  # another tick is at it
        return _pass(mirror, Path(here), Path(share), state_path)


def _pass(mirror, here, share, state_path):
    try:
        state = json.loads(state_path.read_text())
    except (FileNotFoundError, ValueError):
        state = {}  # the share is drained from its start again: rows already here are not taken twice
    state.setdefault("media", {})
    state.setdefault("said", {})
    drop, problems, said = here / "_from_pc", [], {}

    def trouble(key, why):
        print(f"pc ledgers: {key}: {why}", flush=True)
        said[key] = why
        if state["said"].get(key) != why:
            problems.append(f"Ledger exchange with the PC, {key}: {why}")

    pc_state = state_path.with_name(pc.STATE.name)
    ledgers = {Path(n).stem: here / n for n in LEDGERS}
    old = not state.get("retired")
    quiet = old and share.is_dir()
    if old:
        for name in LEDGERS:
            try:
                if drain(name, share, here / name, drop, state):
                    quiet = False
            except pc.Refused as e:
                quiet = False
                trouble(name, str(e))
            except OSError as e:
                quiet = False
                print(f"pc ledgers: {name}: share not read: {e}", flush=True)
            pc._save(state_path, state)
    if mirror is not None:
        try:
            if mirror.fetch(drop) and not state.get("switched"):
                state["switched"], quiet = scan_queue.now(), False
        except OSError as e:
            print(f"pc ledgers: the PC's rows not fetched: {e}", flush=True)
    problems += pc.tick(drop=drop, ledgers=ledgers, state_path=pc_state)
    if old:
        problems += pc.tick(drop=share / "_from_pc", ledgers=ledgers, state_path=pc_state)
        waiting = _unmerged(share / "_from_pc", pc_state)
        quiet = quiet and not waiting
        if not state.get("switched"):
            for name in LEDGERS:
                try:
                    n = feed(name, share, here / name)
                    if n:
                        print(f"pc ledgers: {n} rows of {name} appended to the share's", flush=True)
                except (pc.Deferred, pc.Refused, OSError) as e:
                    trouble(name + " on the share", str(e))
        try:
            _share_requests(here, share if not state.get("switched") else None)
        except OSError as e:
            print(f"pc ledgers: reread requests not on the share: {e}", flush=True)
    else:
        _share_requests(here, None)
    if mirror is not None:
        for name in (*LEDGERS, REQUESTS):
            try:
                sent = mirror.push(name, _read(here / name))
                if sent:
                    print(f"pc ledgers: {sent} bytes of {name} sent to the PC's mirror", flush=True)
            except OSError as e:
                print(f"pc ledgers: {name} not sent to the PC: {e}", flush=True)
                break
        try:
            got = fetch_file(mirror, downloads.TROVE_LIVE, here.parent / downloads.TROVE_LIVE)
            if got:
                print(f"pc ledgers: {got} bytes of the PC's Trove ledger copied here", flush=True)
        except OSError as e:
            print(f"pc ledgers: the PC's Trove ledger not copied: {e}", flush=True)
    if old and state.get("switched"):
        state["quiet"] = state.get("quiet", 0) + 1 if quiet else 0
        if state["quiet"] >= QUIET:
            state["retired"] = scan_queue.now()
            print("pc ledgers: the PC reads the mirror and the share has nothing new: the share is let go", flush=True)
    state["said"] = said
    pc._save(state_path, state)
    return problems


def _unmerged(drop, pc_state):
    """The drop files of `drop` neither merged nor refused (a refused one is reported and stays as it is)."""
    try:
        names = [n for n in os.listdir(drop) if pc.NAME.fullmatch(n)]
    except FileNotFoundError:
        return []
    state = pc._load(pc_state)
    return [n for n in names if n not in state["merged"] and n not in state["failed"]]


if __name__ == "__main__":
    for problem in tick():
        print(problem, file=sys.stderr)
