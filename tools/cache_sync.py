#!/usr/bin/env python3
"""Land the raw fetch caches that GitHub Actions writes on the media disk.

    python3 tools/cache_sync.py            # every cache in CACHES
    python3 tools/cache_sync.py telegraph-source --dry-run

A fetcher that moved to CI (a workflow under .github/workflows/) keeps its
raw fetch cache in actions/cache and uploads each run's new (or changed) files as
the artifact cache-<name>-<run id> (the workflow's "Upload the new cache files"
step, kept 90 days). This is the local half: the media disk stays a complete
mirror, which the local readers (cross_validate, blog-facts, ratings comments)
keep reading unchanged.

  * It only adds. A file already on the disk is never replaced or removed: the raw
    fetch caches are never deleted or overwritten.
  * A later copy that differs from the disk's (a post its blogger corrected after the
    first fetch) is not lost either: it is kept as a version, at
    VERSIONS/<name>/<file>/<sha256 prefix><suffix>. The name is the content's, so the
    same copy arriving in many artifacts is stored once, and each version stored adds
    one line to VERSIONS/<name>/versions.jsonl ({"file", "version", "artifact", "at"}).
    VERSIONS is outside every cache folder, so no reader lists it, and the disk's copy
    stays the one readers see.
  * SUPERSEDABLE files, the one exception to 'only adds', are merged with the later
    copy instead (merged()), keeping every old row.
  * An artifact is deleted once every file in it is accounted for on the disk: added,
    already there with the same bytes, merged, or kept as a version. So no artifact is
    downloaded twice. One with a file that could not land (an unsafe path, a write
    that did not land intact) is kept and tried again on the next run.
  * Idempotent: a rerun finds nothing to add.
  * A completed run whose artifacts were all synced (or that had none, or only expired
    ones) is remembered in the local state file (STATE) and not asked about again: listing
    a run's artifacts costs one API call of the shared hourly budget. A run is keyed by its
    id, attempt and update time, so a rerun of the same run id is seen again; a run with an
    artifact kept (not every file landed) stays unhandled.
  * A GitHub rate-limit answer (403/429) ends the sync with one plain line, deferred to
    the next run; only after DEFER_ALERT_HOURS of unbroken deferral does it alert.

  * A cache whose readers look posts up in the SSD manifest (media_manifest.py) gets
    a row there for each post it lands (MANIFESTED): the manifest is how a scheduled
    reader sees a file without listing the spinning disk.

A cache joins by a row in CACHES and a workflow that uploads cache-<name>-<run id>
(timesforthetimes and bigdave44: blog-fetch.yml).
"""
import argparse
import errno
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import downloads
import media_manifest

REPO = "ptarjan/cryptic-teacher"
#: cache name -> the folder of the media disk it mirrors.
CACHES = {"telegraph-source": downloads.TELEGRAPH, "fifteensquared": downloads.FIFTEENSQUARED,
          "timesforthetimes": downloads.TIMESFORTHETIMES, "bigdave44": downloads.ROOT / "bigdave44"}
#: cache name -> the workflow file that writes it and uploads cache-<name>-<run id>.
WORKFLOWS = {"telegraph-source": "telegraph-bucket.yml", "fifteensquared": "fifteensquared-fetch.yml",
             "timesforthetimes": "blog-fetch.yml", "bigdave44": "blog-fetch.yml"}
#: cache name -> the blog whose posts/<id>.json files it carries (manifest posts-<blog>).
MANIFESTED = {"fifteensquared": "posts", "timesforthetimes": "posts", "bigdave44": "posts"}
#: cache name -> the folder of month files (YYYY-MM.json) whose manifest (comments-<blog>) a
#: landed file gets a row in. A month the blog's fetch refetched is replaced, never plain added:
#: see SUPERSEDABLE.
COMMENTED = {"timesforthetimes": "comments", "bigdave44": "comments"}
#: The few files a fetch rewrites in place: a comments month still filling, and the blog's
#: category list. A differing copy is merged into the disk's one (merged()), so no row is lost.
SUPERSEDABLE = {"comments", "categories.json"}
#: Where a later copy that differs from the disk's is kept, one folder per cache.
VERSIONS = downloads.ROOT / ".versions"
#: Seconds one `gh api` call may take: a listing answers in seconds, an artifact zip in
#: well under a minute. A call that hangs past it is retried like a dropped connection.
API_TIMEOUT = 120
#: Where the sync remembers handled runs: untracked, outside every tree the daily unit refreshes.
STATE = Path(os.environ.get("CACHE_SYNC_STATE") or
             Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser()
             / "cryptic-teacher" / "cache-sync.json")
#: Hours of unbroken rate-limit deferral after which the sync alerts instead of staying quiet.
DEFER_ALERT_HOURS = 12
DOWNLOAD_TIMEOUT = 600


def record_landed(name, dest, rel, data):
    """Append the manifest row of a post just landed as dest/<rel> (a no-op for any file
    that is no post of a MANIFESTED cache)."""
    p = Path(rel)
    if name in MANIFESTED and len(p.parts) == 2 and p.parts[0] == MANIFESTED[name] and p.stem.isdigit():
        media_manifest.record_post(dest / p.parts[0], json.loads(data))
    elif (name in COMMENTED and len(p.parts) == 2 and p.parts[0] == COMMENTED[name] and p.suffix == ".json"
          and p.stem not in media_manifest.comment_keys(dest / p.parts[0])):
        media_manifest.record_comments(dest / p.parts[0], p.stem)


def merged(rel, old, new):
    """The bytes a rewritable file `rel` becomes when the later copy `new` meets the disk's
    `old`: the later copy's rows, plus any row only the old one has (a comment since deleted
    upstream is kept; an edited one takes the later text). None for a file that is not
    rewritable or does not parse."""
    p = Path(rel)
    if not (p.name in SUPERSEDABLE or (p.parts and p.parts[0] in SUPERSEDABLE)):
        return None
    try:
        a, b = json.loads(old), json.loads(new)
    except ValueError:
        return None
    if isinstance(a, list) and isinstance(b, list):
        have = {r["id"] for r in b}
        rows = sorted(b + [r for r in a if r["id"] not in have], key=lambda r: (r.get("date", ""), r["id"]))
        return json.dumps(rows).encode()
    if isinstance(a, dict) and isinstance(b, dict):
        return json.dumps({**a, **b}, ensure_ascii=False).encode()
    return None


TRANSIENT = re.compile(r"i/o timeout|connection reset|connection refused|TLS handshake timeout|EOF|"
                       r"dial tcp|\b50[234]\b", re.I)


class RateLimited(RuntimeError):
    """GitHub refused a call for want of API budget (HTTP 403/429 naming the rate limit)."""


RATE_LIMIT = re.compile(r"rate limit|HTTP 429|abuse detection", re.I)


def load_state():
    try:
        st = json.loads(STATE.read_text())
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}  # lost or damaged: every run is looked at again, nothing is lost


def save_state(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_name(f".{STATE.name}.{os.getpid()}")
    tmp.write_text(json.dumps(st, sort_keys=True))
    os.replace(tmp, STATE)


def gh(*args, out=None, delays=(5, 20), timeout=API_TIMEOUT):
    """`gh api` output as text (or streamed to the file object `out`). Transient network
    failures, and a call that hangs past `timeout` seconds, are retried after each of
    `delays` seconds."""
    for attempt in range(len(delays) + 1):
        if out is not None and attempt:
            out.seek(0)
            out.truncate()
        try:
            r = subprocess.run(["gh", "api", *args], stdout=out or subprocess.PIPE, stderr=subprocess.PIPE,
                               text=out is None, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            if attempt < len(delays):
                time.sleep(delays[attempt])
                continue
            raise RuntimeError(f"gh api {' '.join(args)}: no answer in {timeout}s, {attempt + 1} tries")
        if not r.returncode:
            return r.stdout
        err = r.stderr if isinstance(r.stderr, str) else (r.stderr or b"").decode("utf-8", "replace")
        if attempt < len(delays) and TRANSIENT.search(err):
            time.sleep(delays[attempt])
            continue
        if RATE_LIMIT.search(err):
            raise RateLimited(f"gh api {' '.join(args)}: {err[-300:]}")
        raise RuntimeError(f"gh api {' '.join(args)}: {r.stderr[-300:] if r.stderr else b''}")


#: workflow -> {run key: run id} of the completed runs listed this sync that were not yet handled.
UNHANDLED = {}
#: artifact id -> its run key, and the run keys that kept an artifact (so are not handled).
ARTIFACT_RUN = {}
KEPT = set()
#: workflow -> the caches fully synced this sync.
DONE = {}


def run_key(run):
    return f"{run['id']}:{run.get('run_attempt', 1)}:{run.get('updated_at', '')}"


@functools.lru_cache(maxsize=None)
def run_artifacts(workflow):
    """Every artifact of the latest 100 completed runs of `workflow` not yet handled, listed
    once per sync however many caches the workflow writes. Found through the workflow's own
    runs: the repo holds tens of thousands of artifacts (the site's), too many to page through."""
    found = []
    handled = set(load_state().get("handled", {}).get(workflow, ()))
    runs = json.loads(gh(f"repos/{REPO}/actions/workflows/{workflow}/runs?per_page=100&status=completed"))
    UNHANDLED[workflow] = {}
    for run in runs.get("workflow_runs") or []:
        if run["status"] != "completed" or run_key(run) in handled:
            continue
        doc = json.loads(gh(f"repos/{REPO}/actions/runs/{run['id']}/artifacts"))
        UNHANDLED[workflow][run_key(run)] = run["id"]
        for a in doc.get("artifacts") or []:
            ARTIFACT_RUN[a["id"]] = run_key(run)
            found.append(a)
    return tuple(found)


def commit_handled(workflow):
    """Remember the runs of `workflow` whose artifacts every cache of it has synced."""
    if {n for n, w in WORKFLOWS.items() if w == workflow} - DONE.get(workflow, set()):
        return
    st = load_state()
    done = set(st.get("handled", {}).get(workflow, ())) | (set(UNHANDLED.get(workflow, {})) - KEPT)
    st.setdefault("handled", {})[workflow] = sorted(done)[-1000:]
    save_state(st)


def artifacts(name):
    """The unexpired artifacts called cache-<name>-*, oldest first."""
    found = [a for a in run_artifacts(WORKFLOWS[name])
             if a["name"].startswith(f"cache-{name}-") and not a["expired"]]
    return sorted(found, key=lambda a: a["created_at"])


def safe(rel):
    p = Path(rel)
    return not p.is_absolute() and ".." not in p.parts


def put(target, data):
    """Write `data` as the new file `target`, never replacing one. -> None once it is there
    intact, else why not."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.sync{os.getpid()}")
    tmp.write_bytes(data)
    try:
        os.link(tmp, target)  # fails if a file appeared meanwhile: never replaces
    except FileExistsError:
        return "a file appeared there meanwhile"
    except OSError as e:
        # An SMB/CIFS share (the laptop mounts the Media share that way) has no hard
        # links: create the file exclusively instead, which still never replaces one.
        if e.errno not in (errno.EOPNOTSUPP, errno.EPERM, errno.ENOSYS, errno.EXDEV):
            raise
        try:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            return "a file appeared there meanwhile"
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    finally:
        tmp.unlink()
    if target.read_bytes() != data:
        return "did not land intact"
    return None


def keep_version(versions, rel, data, artifact, dry=False):
    """Keep `data`, a later copy of the file `rel` that differs from the disk's, under
    `versions` (see the docstring). -> (stored now, why it could not be kept or None)."""
    target = versions / rel / (hashlib.sha256(data).hexdigest()[:16] + Path(rel).suffix)
    if target.exists():
        return False, None if target.read_bytes() == data else f"{target} holds other bytes"
    if dry:
        return True, None
    problem = put(target, data)
    if problem:
        return False, None if target.exists() and target.read_bytes() == data else problem
    line = json.dumps({"file": rel, "version": target.name, "artifact": artifact, "at": time.time()})
    fd = os.open(versions / "versions.jsonl", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, (line + "\n").encode())
    finally:
        os.close(fd)
    return True, None


def land(zf, dest, dry=False, name=None, versions=None, artifact=None):
    """Add each file of the open zip under `dest`; a differing later copy goes under
    `versions`. -> (added, same, versioned, not landed): the last a list of the files
    that keep the artifact, each with its reason."""
    added = same = 0
    versioned = []
    differ = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        if not safe(info.filename):
            differ.append(f"{info.filename} (unsafe path)")
            continue
        target = dest / info.filename
        data = zf.read(info)
        if target.exists():
            old = target.read_bytes()
            if old == data:
                same += 1
                continue
            new = merged(info.filename, old, data)
            if new is None:
                stored, problem = keep_version(versions, info.filename, data, artifact, dry)
                if problem:
                    differ.append(f"{info.filename} ({problem})")
                elif stored:
                    versioned.append(info.filename)
                else:
                    same += 1  # this very copy is already kept as a version
            elif new == old:
                same += 1
            else:
                if not dry:
                    tmp = target.with_name(f".{target.name}.sync{os.getpid()}")
                    tmp.write_bytes(new)
                    os.replace(tmp, target)
                    record_landed(name, dest, info.filename, new)
                added += 1
            continue
        if not dry:
            problem = put(target, data)
            if problem:
                differ.append(f"{info.filename} ({problem})")
                continue
            record_landed(name, dest, info.filename, data)
        added += 1
    return added, same, versioned, differ


def sync(name, dry=False):
    dest = CACHES[name]
    if not (dest.parent / ".on-media-disk").exists() and not os.environ.get("CT_DOWNLOADS"):
        print(f"{name}: {dest.parent} is not the media disk (unmounted?); nothing synced")
        return 1
    started = time.monotonic()
    arts = artifacts(name)
    for art in arts:
        with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
            gh(f"repos/{REPO}/actions/artifacts/{art['id']}/zip", out=tmp, timeout=DOWNLOAD_TIMEOUT)
            tmp.flush()
            with zipfile.ZipFile(tmp.name) as zf:
                added, same, versioned, differ = land(zf, dest, dry, name, VERSIONS / name, art["name"])
        print(f"{name}: {art['name']}: {added} added, {same} already there, "
              f"{len(versioned)} kept as versions, {len(differ)} not landed")
        for v in versioned:
            print(f"  a later copy of {v} kept as a version under {VERSIONS / name}; the disk's copy stays")
        for d in differ:
            print(f"  could not land {d}")
        if dry:
            continue
        if differ:
            KEPT.add(ARTIFACT_RUN.get(art["id"]))
            print(f"  {art['name']} kept: not every file landed")
            continue
        try:
            gh("-X", "DELETE", f"repos/{REPO}/actions/artifacts/{art['id']}")
            print(f"  {art['name']} landed in full; artifact deleted")
        except RuntimeError as err:
            print(f"  landed in full; artifact not deleted ({err}); it expires on its own")
    print(f"{name}: {len(arts)} artifact(s) in {time.monotonic() - started:.0f}s")
    if not dry:
        DONE.setdefault(WORKFLOWS[name], set()).add(name)
        commit_handled(WORKFLOWS[name])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*", help="caches to sync (default: all)")
    ap.add_argument("--dry-run", action="store_true", help="report what would land; add and delete nothing")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)  # the unit's log shows each artifact as it lands
    rc = 0
    try:
        for name in args.names or CACHES:
            rc |= sync(name, args.dry_run)
    except RateLimited:
        return deferred(args.dry_run)
    if not args.dry_run and not rc:
        st = load_state()
        if st.pop("deferred_since", None) is not None:
            save_state(st)
    return rc


def deferred(dry=False, now=None):
    """End a rate-limited sync: one plain line and success, or an alert line once the
    deferral has run unbroken for DEFER_ALERT_HOURS. -> the exit code."""
    now = time.time() if now is None else now
    st = load_state()
    since = st.setdefault("deferred_since", now)
    if not dry:
        save_state(st)
    hours = (now - since) / 3600
    if hours >= DEFER_ALERT_HOURS:
        print(f"ERROR: cache-sync has been deferred by the GitHub API rate limit for {hours:.0f}h; "
              "raw caches are not landing")
        return 1
    print("cache-sync: GitHub API rate limit reached; deferred to the next run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
