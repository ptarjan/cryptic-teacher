#!/usr/bin/env python3
"""Add the ledger rows the gaming PC's page reads made to the scan ledgers here.

    python3 tools/merge_pc_rows.py      # one pass; tools/corpus_queue.py tick runs it, hourly

The PC drops <ARCHIVE_ORG>/_from_pc/filed.<time>.jsonl and filed-gale.<time>.jsonl, rows for filed.jsonl and
filed-gale.jsonl, each with <name>.sha256 beside it (the file's sha256 in hex, alone or as sha256sum prints it),
written after the data file. A file is merged once, and only when its sum matches and it ends whole. A line that
is no ledger row never reaches a ledger: it is set aside in <name>.bad beside the file, reported once, and holds back
none of the file's other rows. The ledger is only appended to, under its writer lock (scan_queue.append_locked), with the file's own
bytes; a line the ledger already holds is left out. What is compared is the ledger's local copy
(dir_cache.local_copy), never the share. The incoming files stay; STATE records which are merged.

Every reader takes the last line naming an edition (or a puzzle) as the standing one, so a row read before the
standing row (its "readAt"; none counts as before, a "replaced" reset aside) must not end up last: the standing line
is appended again after it, in the same write."""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import dir_cache
import downloads
import media_manifest
import scan_queue

DROP = downloads.ARCHIVE_ORG / "_from_pc"
#: The files taken from DROP: the ledger each adds to, and when it was made.
NAME = re.compile(r"(filed|filed-gale)\.(\w+)\.jsonl")
LEDGERS = {"filed": downloads.ARCHIVE_ORG / "filed.jsonl", "filed-gale": downloads.GALE_LEDGER}
#: {"merged": {file: what was added}, "pending": {file: the ledger's size before its append began},
#: "failed": {file: the reason last reported}}, on this machine's disk.
STATE = media_manifest.DIR / "pc-merged.json"
#: Seconds a file may wait for its .sha256 before that is reported.
SUM_GRACE = 3600
#: Seconds of merging after which a pass begins no other file: each reads its whole ledger, minutes on a starved host, and
#: the tick is killed at 600 s, its tree's setup included. Each file is whole and recorded by itself; the next tick goes on.
MERGE_S = 150


class Refused(Exception):
    """A file that must not be merged as it is."""


class Deferred(Exception):
    """The ledger or its local copy cannot be read right now."""


def _read_at(row):
    at = row.get("readAt")
    return scan_queue.when(at) if at else None


def _keys(row):
    """What a reader looks a ledger row up by: its edition, and the puzzles its verdicts name."""
    if "edition" in row:
        yield "edition", row["edition"]
    for v in row.get("verdicts") or ():
        if isinstance(v, dict) and v.get("id"):
            yield "id", v["id"]


def _shape_error(row):
    """Why `row` is no ledger row (edition_commit.row, a scan-only or solOnly row, a "replaced" reset), or None."""
    if not isinstance(row, dict):
        return "not an object"
    edition = row.get("edition")
    if not isinstance(edition, str) or "/" not in edition:
        return "no edition"
    if not any(k in row for k in ("scan", "solOnly", "verdicts", "replaced")):
        return "no scan, solOnly, verdicts or replaced"
    for key in ("scan", "solOnly"):
        if row.get(key) is not None and not isinstance(row[key], dict):
            return f"{key} is not an object"
    verdicts = row.get("verdicts")
    if verdicts is not None and not (isinstance(verdicts, list) and all(isinstance(v, dict) for v in verdicts)):
        return "verdicts is not a list of objects"
    try:
        _read_at(row)
    except (TypeError, ValueError):
        return "readAt is not an ISO time"
    return None


def rows_of(raw):
    """([(line with its newline, row)], [(line number, why, line)] of the lines that are no ledger row) of an incoming
    file's bytes; Refused when the file itself is not whole."""
    if not raw:
        return [], []
    if not raw.endswith(b"\n"):
        raise Refused("the last line has no newline")
    if b"\r" in raw:
        raise Refused("it has carriage returns")
    out, bad = [], []
    for n, line in enumerate(raw[:-1].split(b"\n"), 1):
        try:
            row = json.loads(line.decode("utf-8"))
        except ValueError:
            bad.append((n, "does not parse", line + b"\n"))
            continue
        why = _shape_error(row)
        if why:
            bad.append((n, why, line + b"\n"))
            continue
        # Only what ordering needs: a whole row is ~5 KB of objects, and a first drop has thousands.
        slim = {k: row[k] for k in ("edition", "readAt", "replaced") if k in row}
        slim["verdicts"] = [{"id": v["id"]} for v in row.get("verdicts") or () if v.get("id")]
        out.append((line + b"\n", slim))
    return out, bad


def plan(local, size_before, incoming):
    """(bytes to append, rows added, rows skipped, standing lines appended again) for `incoming` (rows_of) against
    the ledger's copy `local`. `size_before`: the ledger's size when this file's first append began, past which the
    ledger may hold part of this file (a run that died mid-write), so there position does not say which row stands."""

    def stale(row, at, standing):
        return standing is not None and "replaced" not in row and (at is None or at < standing)

    last, want = {}, {}   # key: the line a reader takes; key: (readAt, the line it should take). Lines by digest.
    where = {}            # digest: (0, offset, length) in `local`, or (1, n, bytes) of an incoming row
    given = {hashlib.sha256(line).digest() for line, _ in incoming}
    present = set()

    def take(digest, row, by_position):
        at = _read_at_or_none(row)
        for key in _keys(row):
            last[key] = digest
            if by_position or key not in want or not stale(row, at, want[key][0]):
                want[key] = at, digest

    offset, torn, unended = 0, False, False
    with open(local, "rb") as f:
        for line in f:
            if not line.endswith(b"\n"):
                # A write that died left it: closed below. One of this file's rows short only its newline is that row.
                torn = True
                unended = hashlib.sha256(line + b"\n").digest() in given
                if not unended:
                    break
                line += b"\n"
            digest = hashlib.sha256(line).digest()
            if digest in given:
                present.add(digest)
            if line.strip():
                where[digest] = (1, -1, line) if unended else (0, offset, len(line))
                for row in scan_queue.parse_line(line, (Path(local).name, offset)):
                    take(digest, row, offset < size_before)
            offset += len(line)

        added = []
        for n, (line, row) in enumerate(incoming):
            digest = hashlib.sha256(line).digest()
            if digest in present:
                continue
            present.add(digest)
            where[digest] = 1, n, line
            added.append(line)
            take(digest, row, False)

        again = []
        for _ in range(10):  # a line appended again is the last for its every key, which may need another after it
            behind = {digest for key, (_, digest) in want.items() if last[key] != digest}
            if not behind:
                break
            for digest in sorted(behind, key=lambda d: where[d][:2]):
                side, at, rest = where[digest]
                if side == 0:
                    f.seek(at)
                    line = f.read(rest)
                else:
                    line = rest
                again.append(line)
                for row in scan_queue.parse_line(line):
                    for key in _keys(row):
                        last[key] = digest
        else:
            raise Refused("its rows cannot be ordered so that the standing reads stay last")

    data = b"".join(added + again)
    if torn and (data or unended):
        data = b"\n" + data
    return data, len(added), len(incoming) - len(added), len(again)


def _read_at_or_none(row):
    """_read_at of a row already in a ledger, where a bad value is no reason to stop."""
    try:
        return _read_at(row)
    except (TypeError, ValueError):
        return None


def _load(path):
    try:
        state = json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        state = {}
    for key in ("merged", "pending", "failed"):
        state.setdefault(key, {})
    return state


def _save(path, state):
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        json.dump(state, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _checked(path):
    """(*rows_of(path), its sha256): Refused when it differs from <name>.sha256, None when there is no .sha256 yet."""
    try:
        said = path.with_name(path.name + ".sha256").read_text().split()
    except FileNotFoundError:
        return None
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if not said or said[0].lower() != digest:
        raise Refused(f"its sha256 is {digest}, the .sha256 beside it says {said[0] if said else 'nothing'}")
    return *rows_of(raw), digest


def set_aside(path, bad):
    """Keep `path`'s lines that are no ledger row, byte for byte, in <name>.bad beside it; returns that file."""
    aside = path.with_name(path.name + ".bad")
    tmp = path.with_name(f".{aside.name}.{os.getpid()}.tmp")
    tmp.write_bytes(b"".join(line for _, _, line in bad))
    os.replace(tmp, aside)
    return aside


def merge(path, ledger, rows, bad, digest, state, state_path):
    """Append `path`'s `rows` to `ledger` and record it merged (with how many `bad` lines); returns the record."""
    counts = {}

    def make():
        if not ledger.exists():
            raise Deferred(f"{ledger} is not there")
        local = dir_cache.local_copy(ledger)
        if local == ledger and downloads.on_media(ledger):
            raise Deferred(f"no local copy of {ledger.name}")
        size = ledger.stat().st_size
        if os.stat(local).st_size != size:
            raise Deferred(f"the local copy of {ledger.name} is behind it")
        begun = state["pending"].get(path.name, {}).get("sizeBefore", size)
        data, counts["added"], counts["skipped"], counts["again"] = plan(local, min(begun, size), rows)
        state["pending"][path.name] = {"sizeBefore": min(begun, size)}
        _save(state_path, state)  # before the write: a run that dies in it is taken up from here
        return data

    scan_queue.append_locked(ledger, make)
    record = {**counts, "bad": len(bad), "sha256": digest, "ledger": ledger.name, "at": scan_queue.now()}
    state["merged"][path.name] = record
    state["pending"].pop(path.name, None)
    state["failed"].pop(path.name, None)
    _save(state_path, state)
    return record


def _say(text):
    print(f"pc merge: {text}", flush=True)


def tick(drop=None, ledgers=None, state_path=None):
    """Merge each file of `drop` not merged yet, oldest first. Returns the problems not reported before."""
    import fcntl  # not at the top: the OCR desktop (Windows) can import this module
    drop, ledgers, state_path = drop or DROP, ledgers or LEDGERS, state_path or STATE
    if downloads.on_media(drop) and downloads.disk_missing():
        _say("deferred: the media disk is not mounted")
        return []
    try:
        names = [n for n in os.listdir(drop) if NAME.fullmatch(n)]
    except FileNotFoundError:
        return []
    if not names:
        return []
    state_path.parent.mkdir(parents=True, exist_ok=True)
    problems = []
    began, merged = time.monotonic(), 0
    with open(state_path.with_suffix(".lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return []  # another tick is merging
        state = _load(state_path)

        def refuse(name, why):
            _say(f"FAILED {name}: {why}; none of it appended")
            if state["failed"].get(name) != why:
                state["failed"][name] = why
                _save(state_path, state)
                problems.append(f"PC rows not merged, {drop / name}: {why}. None of it was appended.")

        for name in sorted(names, key=lambda n: (NAME.fullmatch(n)[2], n)):
            if name in state["merged"]:
                continue
            if merged and time.monotonic() - began >= MERGE_S:
                _say(f"{merged} merged in {time.monotonic() - began:.0f}s; the rest at the next tick")
                break
            path = drop / name
            try:
                got = _checked(path)
                if got is None:
                    if time.time() - path.stat().st_mtime > SUM_GRACE:
                        refuse(name, f"no {name}.sha256 beside it")
                    else:
                        _say(f"waiting for {name}.sha256")
                    continue
                ledger = ledgers[NAME.fullmatch(name)[1]]
                rows, bad, digest = got
                aside = set_aside(path, bad) if bad else None  # before the record: a merged file is not read again
                record = merge(path, ledger, rows, bad, digest, state, state_path)
            except Refused as e:
                refuse(name, str(e))
                continue
            except (Deferred, OSError) as e:
                _say(f"deferred {name} to the next tick: {e}")
                break
            _say(f"merged {name} -> {record['ledger']}: {record['added']} rows added, {record['skipped']} skipped "
                 f"(already there), {record['again']} standing rows appended again after older ones")
            if bad:
                n, why, _ = bad[0]
                said = f"{len(bad)} lines that are no ledger row (first: line {n}: {why}) are set aside in {aside}"
                _say(f"{name}: {said}")
                problems.append(f"PC rows set aside from {path}: {said}. Its other rows were merged.")
            merged += 1
    return problems


if __name__ == "__main__":
    for problem in tick():
        print(problem, file=sys.stderr)
