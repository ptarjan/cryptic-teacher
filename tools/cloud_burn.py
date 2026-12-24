#!/usr/bin/env python3
"""The hint burn's cloud batches: who holds which puzzle, and what a batch brought back.

The burn (tools/prereset_backfill.sh, its cloud lane tools/cloud_lane.sh) can lend cold solves of its queue to
Claude Code cloud sessions. Those solve and annotate them with the burn's own worker (tools/cloud_run.sh)
and push what each run left to a branch of their own, claude/burn-<batch>, never master. Home lands them. The
protocol a session follows is docs/cloud-workers.md.

THE SETTING is one file, ~/.cryptic-teacher/cloud/batches: "N [SIZE]", how many batches are kept out at
once and how many puzzles each takes (DEFAULT_SIZE). No file, or 0, is off: nothing new is sent, and
what is out still comes home.

    python3 tools/cloud_burn.py batches [N [SIZE]]   # print the setting, or write it

ONE HOLDER. A puzzle lent out has a lease, the file lease/<id> in the same folder ("<epoch it ends> <batch>"),
made with O_EXCL under one lock, so two batches never hold one puzzle. Whoever starts a run at home asks
first: the burn's launch and its bags (cloud_lane.sh cloud_leased, cloud_unleased), the nightly
(tools/daily_update.sh). A pick leases first and looks at the nightly's own lock after; the nightly takes that
lock first and looks for a lease after; so one of the two always sees the other. A result is taken only while the
puzzle's lease names its batch: once the lease has ended and the puzzle is back in the queue, a late result is
left on its branch. One taken is landed only when the puzzle's file is still as the run read it
(cloud_lane.sh cloud_land).

    ids | cloud_burn.py pick BATCH        # lease the first SIZE ids a cloud run can do; print them
    cloud_burn.py send BATCH ID...        # start the session for them (a failed start frees them)
    cloud_burn.py poll                    # fetch what the batches pushed; free what will not come
    cloud_burn.py free BATCH ID...        # give ids back
    cloud_burn.py settle ID OUTCOME       # a result was landed or judged: its lease ends
    cloud_burn.py leased ID               # exit 0 while ID is lent out, 3 when it is free (an ended lease is removed)
    cloud_burn.py status                  # the width log's words; nothing when no batch was out lately
    cloud_burn.py pack ID DIR             # in the cloud: trim what a run leaves to what home takes

A result is data and is read as a stranger's (read_result): only the files a cold solve leaves, of plain type
and bounded size, tables that parse, and never the puzzle's own file or tools/fetch_puzzle.py. Home applies the
fill and the annotations to the committed puzzle with the checks a local run's get (puzzle_worker.sh worker_apply).
"""
import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BRANCH = "claude/burn-"
REF = "refs/cloud-burn/"
#: Puzzles a batch takes when the setting names no size: a session costs its own reading once
#: whatever the size, and has HOURS for all of them.
DEFAULT_SIZE = 60
#: How long a batch has. Its puzzles are free again after that, whatever became of it.
HOURS = 3.0
#: A batch leased but never sent (the burn was stopped between the two) is given back after this.
UNSENT_S = 900
#: Ids of the queue looked at for one batch.
LOOK = 900
#: Fewer puzzles than this are not worth a session, unless the setting asks for so few.
LEAST = 5
#: A puzzle goes to the cloud once in this long: one that came back undone is the home burn's.
ONCE_S = 7 * 86400
#: Nothing is picked for this long after a session that would not start.
REST_S = 1800
#: Why a puzzle must stay home is not asked again for this long.
MEMO_S = 86400
#: A closed batch's branch is deleted after this: the session's report has been read by then.
KEEP_BRANCH_S = 6 * 3600
MOST_BYTES = 2_000_000
MOST_FILES = 40


def root():
    """The state folder, beside the trees (~/.cryptic-teacher), which every tree of the repo shares."""
    said = os.environ.get("CT_CLOUD_DIR")
    return Path(said) if said else Path(os.environ.get("CT_WORKTREE_ROOT") or Path.home() / ".cryptic-teacher") / "cloud"


def setting():
    """(batches, puzzles a batch); 0 batches, off, when the file is absent or does not read."""
    try:
        words = [int(w) for w in (root() / "batches").read_text().split()]
        return max(0, words[0]), max(1, words[1] if len(words) > 1 else DEFAULT_SIZE)
    except (OSError, ValueError, IndexError):
        return 0, DEFAULT_SIZE


@contextlib.contextmanager
def locked():
    root().mkdir(parents=True, exist_ok=True)
    with open(root() / "lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _replace(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.{os.getpid()}")
    part.write_text(text)
    part.replace(path)


# --- leases ---------------------------------------------------------------------

def _lease_path(pid):
    if not re.fullmatch(r"[a-z][a-z0-9]*-\d+", pid):
        raise ValueError(f"{pid!r} is no puzzle id")
    return root() / "lease" / pid


def lease_of(pid):
    """(epoch it ends, batch) of `pid`'s lease, or None. One that will not read is held, by no batch."""
    try:
        words = _lease_path(pid).read_text().split()
    except FileNotFoundError:
        return None
    try:
        return int(words[0]), words[1]
    except (ValueError, IndexError):
        return int(time.time()) + 60, ""


def holds(pid, batch):
    held = lease_of(pid)
    return held is not None and held[1] == batch


def leased(pid, now=None):
    """Whether `pid` is lent out: its lease runs, or its result is home and waits to be landed."""
    held = lease_of(pid)
    return held is not None and (held[0] > (now or time.time()) or (root() / "in" / pid).is_dir())


def _take(pid, batch, until, now=None):
    """Lease `pid`; False when anyone holds it. The caller has the lock."""
    if leased(pid, now):
        return False
    path = _lease_path(pid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as f:
        f.write(f"{int(until)} {batch}\n")
    return True


def _drop(pid, batch):
    """End `pid`'s lease when `batch` holds it. The caller has the lock."""
    if not holds(pid, batch):
        return False
    _lease_path(pid).unlink()
    return True


def end_expired(pid):
    """Remove a lease whose time is up and whose result never came. True when `pid` is free."""
    with locked():
        if leased(pid):
            return False
        _lease_path(pid).unlink(missing_ok=True)
        return True


# --- the records: one file a batch, and a log of what became of each puzzle ------

def _batch_path(batch):
    if not re.fullmatch(r"[a-z0-9-]{4,40}", batch):
        raise ValueError(f"{batch!r} is no batch name")
    return root() / "batch" / f"{batch}.json"


def batches():
    """{batch: record}, the closed ones whose branch still stands included."""
    out = {}
    for path in sorted((root() / "batch").glob("[a-z0-9]*.json")):
        with contextlib.suppress(OSError, ValueError):
            out[path.stem] = json.loads(path.read_text())
    return out


def _save(batch, rec):
    _replace(_batch_path(batch), json.dumps(rec) + "\n")


def log(event, batch, pid="", **more):
    with open(root() / "log.jsonl", "a") as f:
        f.write(json.dumps({"at": int(time.time()), "event": event, "batch": batch, "id": pid, **more}) + "\n")


def log_rows():
    out = []
    with contextlib.suppress(OSError):
        for line in (root() / "log.jsonl").read_text().splitlines():
            with contextlib.suppress(ValueError):
                out.append(json.loads(line))
    return out


def _give_back(batch, pids, why):
    """Free `pids` of `batch` and name them for the burn's queue (cloud_lane.sh cloud_requeue). Under the lock."""
    freed = [p for p in pids if _drop(p, batch)]
    if freed:
        with open(root() / "freed", "a") as f:
            f.writelines(p + "\n" for p in freed)
        for p in freed:
            log("freed", batch, p, why=why)
    return freed


# --- which puzzles --------------------------------------------------------------

def home_only(pid):
    """Why `pid` must be hinted at home, or None when a cloud run has all that a home run would: the repo."""
    import annotate_check
    import corroborate
    import prereset_plan
    import puzzle_paths
    from fetch_puzzle import read_puzzle_file

    import clues_only
    path = puzzle_paths.find(pid)
    if path is None:
        return "held as clues alone: its grid search uses the home network" if clues_only.find(pid) else "no file"
    puzzle = read_puzzle_file(path)
    if any(e.get("annotation") for e in puzzle["entries"]):
        return "partly hinted: it shares a home session with others"
    if not prereset_plan.unsolved(pid):
        return "its answers are published: only a cold solve is judged whole from the committed puzzle"
    if puzzle.get("preamble") and "preambleGrants" not in puzzle:
        return "its preamble is read, and that committed, before a run"
    if (Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO) / ".failed_fills" / f"{pid}.reuse").exists():
        return "an earlier run's fill is kept at home"
    if corroborate.needs_posts(pid):
        return "its answers are compared with the blog posts cached at home"
    if not annotate_check.no_page_image(puzzle):
        return "it has a page image to read"
    return None


def refused_at_home(ids):
    """The ids of `ids` the burn's own launch would not start (tools/launch_checks.py, the cold hold)."""
    import launch_checks
    import prereset_plan
    return {pid for pid, kind, _ in launch_checks.lines_for(ids) if kind != "path"} | set(prereset_plan.cold_held_many(ids))


def pick(batch, size, queue, now=None):
    """Lease to `batch` the first `size` ids of `queue`, in its order, that the cloud can do."""
    now = now or time.time()
    rows = log_rows()
    if any(r.get("why") == "not sent" and now - r["at"] < REST_S for r in rows):
        return []
    sent = {r["id"]: r["at"] for r in rows if r["event"] == "sent"}
    # A run at home that was stopped has its record here, and its conversation is resumed there.
    runs = Path(os.environ.get("CT_BURN_RUNS") or os.devnull)
    until = now + UNSENT_S
    try:
        memo = {k: v for k, v in json.loads((root() / "home_only.json").read_text()).items() if now - v[0] < MEMO_S}
    except (OSError, ValueError):
        memo = {}
    ids = []
    for pid in list(dict.fromkeys(queue))[:LOOK]:
        if len(ids) >= size:
            break
        if pid in memo or now - sent.get(pid, 0) < ONCE_S or leased(pid, now) or (runs / f"{pid}.sid").exists():
            continue
        try:
            why = home_only(pid)
        except (SystemExit, OSError, ValueError, KeyError) as e:
            why = f"unread: {type(e).__name__}"
        if why:
            memo[pid] = [int(now), why]
            continue
        with locked():
            if _take(pid, batch, until, now):
                ids.append(pid)
                # On record with its first lease, so a stop from here on ends in poll, not in a lost puzzle.
                _save(batch, {"ids": ids, "at": int(now), "until": int(until)})
    _replace(root() / "home_only.json", json.dumps(memo))
    # Asked with the leases standing (the module's docstring: the nightly's lock).
    bad = refused_at_home(ids) if ids else set()
    keep = [p for p in ids if p not in bad]
    if len(keep) < min(LEAST, size):
        keep = []
    with locked():
        # Still in the burn's queue, so not named in freed: cloud_lane.sh takes out only what is printed here.
        for p in ids:
            if p not in keep:
                _drop(p, batch)
        if keep:
            _save(batch, {"ids": keep, "at": int(now), "until": int(until)})
        else:
            _batch_path(batch).unlink(missing_ok=True)
    return keep


# --- sending --------------------------------------------------------------------

BRIEF = """Hint batch {batch}: {n} crossword puzzles.

Follow the section "A hint batch" of docs/cloud-workers.md in this repository. This batch lands nothing on the
default branch: that replaces what is said above about landing and about the report commit. Its only pushes are
the ones tools/cloud_run.sh makes, to the branch {branch}. Solve, hint and mend nothing yourself.

1. tools/cloud_run.sh start {batch} RUN {model} {effort} {ids}
   where RUN is the id on the Cloud-Run line above.
2. tools/cloud_run.sh wait {batch}
   with a 600000 ms timeout, again and again until it prints "all done".
3. Save the Cloud-Usage lines (as described above) to /tmp/cloud-usage.txt; an empty file when there are none.
4. tools/cloud_run.sh report {batch} /tmp/cloud-usage.txt
   It pushes the report commit. When it prints "reported", stop.
"""


def brief(batch, ids, model, effort):
    return BRIEF.format(batch=batch, n=len(ids), branch=BRANCH + batch, model=model, effort=effort, ids=" ".join(ids))


def send(batch, ids, run=subprocess.run):
    """Start the cloud session of `batch` for `ids`, already leased to it. True when it is out."""
    now = time.time()
    until = now + HOURS * 3600
    with locked():
        ids = [p for p in ids if holds(p, batch)]
        for p in ids:
            _replace(_lease_path(p), f"{int(until)} {batch}\n")
        if not ids:
            _batch_path(batch).unlink(missing_ok=True)
            return False
        # Written before the start, so a stop in the middle leaves the leases to run out, not a second sender.
        _save(batch, {"ids": ids, "at": int(now), "until": int(until)})
    path = root() / f"brief-{batch}.txt"
    path.write_text(brief(batch, ids, os.environ.get("CT_CLOUD_MODEL") or "opus", os.environ.get("CT_CLOUD_EFFORT") or "medium"))
    try:
        tool = os.environ.get("CT_CLOUD_WORKER")
        if not tool:
            import local_config
            tool = local_config.path("household_dir") + "/tools/cloud_worker.py"
        got = run([tool, "send", "--repo", os.environ.get("CT_MAIN_CHECKOUT") or str(REPO), "--label",
                   f"Hint batch: {len(ids)} puzzles", "--hours", f"{HOURS:g}", str(path)],
                  capture_output=True, text=True, timeout=900)
        said, out = (got.stdout or "") + (got.stderr or ""), got.returncode == 0
    except subprocess.TimeoutExpired:
        said, out = "cloud_worker.py did not answer", True   # it may be out: the leases stand until they end
    except (OSError, SystemExit, TypeError) as e:
        said, out = str(e), False
    path.unlink(missing_ok=True)
    with locked():
        if not out:
            _give_back(batch, ids, "not sent")
            _batch_path(batch).unlink(missing_ok=True)
            print(f"cloud: batch {batch} did not start, its {len(ids)} puzzles are back: {said.strip()[-300:]}")
            return False
        for p in ids:
            log("sent", batch, p)
    print(f"cloud: batch {batch} is out with {len(ids)} puzzles, due back within {HOURS:g} h")
    return True


# --- what comes back --------------------------------------------------------------

def git(*args, text=True):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=text, check=True,
                          timeout=300).stdout


class Refused(Exception):
    """Why a result is not taken home."""


#: The one-line files of a result, and what each holds. `by` is the exact model id its hints are signed with.
SMALL = {"rc": r"\d{1,3}", "sid": r"[0-9a-f-]{36}", "by": r"claude-[a-z]+(-\d+)+", "model": r"[a-z][a-z0-9.-]{0,60}",
         "effort": r"[a-z]{1,10}", "base": r"[0-9a-f]{40}"}
#: Taken as they are: worker_apply reads a fill or annotations that do not parse as it reads a local run's.
PLAIN = ("log", "fill.json", "ann.json", "withdrawn.txt", "withdrawn.grant")


def own_shards(pid):
    """The keyed tables' and the shape list's shards that hold `pid`'s rows, as a result names them."""
    import own_rows
    return {f"rows/{rel}" for rel in (*own_rows.data_rels(pid), *own_rows.list_rels(pid))}


def read_result(pid, files):
    """`files` ({path under results/<pid>/: (mode, bytes)}) checked, as {path: bytes}. Refused says what is wrong."""
    rows = own_shards(pid)
    if len(files) > MOST_FILES:
        raise Refused(f"{len(files)} files")
    out = {}
    for rel, (mode, data) in files.items():
        if mode not in ("100644", "100755"):
            raise Refused(f"{rel} is no plain file")
        if len(data) > MOST_BYTES:
            raise Refused(f"{rel} is {len(data)} bytes")
        if rel in SMALL:
            if not re.fullmatch(SMALL[rel], data.decode("utf-8", "replace").strip()):
                raise Refused(f"{rel} does not read")
        elif rel in rows:
            try:
                json.loads(data)
            except ValueError:
                raise Refused(f"{rel} is not JSON") from None
        elif rel not in PLAIN:
            raise Refused(f"{rel} is not a file a run leaves")
        out[rel] = data
    missing = [k for k in ("rc", "sid", "model", "effort", "base") if k not in out]
    if missing:
        raise Refused(f"no {', '.join(missing)}")
    if "ann.json" in out and "by" not in out:
        raise Refused("no author for its hints")
    return out


def store(pid, files):
    """A checked result where the burn lands it from, in/<pid>: whole, or not there at all."""
    dest, part = root() / "in" / pid, root() / "in" / f".{pid}.part"
    shutil.rmtree(part, ignore_errors=True)
    for rel, data in files.items():
        (part / rel).parent.mkdir(parents=True, exist_ok=True)
        (part / rel).write_bytes(data)
    shutil.rmtree(dest, ignore_errors=True)
    part.rename(dest)


def results(ref):
    """{pid: {path: (mode, blob)}} of the results a batch's branch holds."""
    out = {}
    for row in git("ls-tree", "-r", "-z", ref, "results/").split("\0"):
        meta, _, path = row.partition("\t")
        parts = path.split("/", 2)
        if len(parts) == 3:
            mode, _kind, blob = meta.split()
            out.setdefault(parts[1], {})[parts[2]] = (mode, blob)
    return out


def take_result(batch, pid, listed):
    """One pushed result home, or its puzzle back in the queue. Returns what became of it."""
    import failed_inputs
    if not holds(pid, batch):
        return "late: its lease had ended"
    files, why = {}, ""
    try:
        if len(listed) > MOST_FILES:
            raise Refused(f"{len(listed)} files")
        files = read_result(pid, {rel: (mode, git("cat-file", "blob", blob, text=False) if mode.startswith("100") else b"")
                                  for rel, (mode, blob) in listed.items()})
        # A limit or the network ended the run: no verdict on the puzzle.
        if files["rc"].strip() != b"0" and failed_inputs.TRANSIENT.search(files.get("log", b"").decode("utf-8", "replace")):
            why = "its run was cut off"
    except Refused as e:
        why = f"refused: {e}"
    with locked():
        if not holds(pid, batch):
            return "late: its lease had ended"
        if why:
            _give_back(batch, [pid], why)
            return why
        store(pid, files)
        log("home", batch, pid)
    return "home"


def poll(now=None):
    """Bring home what the open batches pushed, close the finished and the overdue, delete spent branches."""
    now = now or time.time()
    recs = batches()
    if not recs:
        return
    heads = {}
    for row in git("ls-remote", "origin", f"refs/heads/{BRANCH}*").splitlines():
        sha, _, ref = row.partition("\t")
        heads[ref.removeprefix("refs/heads/" + BRANCH)] = sha
    for batch, rec in recs.items():
        sha, ref = heads.get(batch), REF + batch
        if rec.get("closed"):
            if now - rec["closed"] > KEEP_BRANCH_S:
                if sha:
                    git("push", "-q", "origin", f":refs/heads/{BRANCH}{batch}")
                subprocess.run(["git", "-C", str(REPO), "update-ref", "-d", ref], capture_output=True, check=False)
                _batch_path(batch).unlink(missing_ok=True)
            continue
        got = set(rec.get("got", ()))
        if sha and sha != rec.get("sha"):
            # --refmap= : the commit a session cloned is fetched without moving this repo's origin/master.
            git("fetch", "-q", "--no-write-fetch-head", "--refmap=", "origin",
                f"+refs/heads/{BRANCH}{batch}:{ref}", "refs/heads/master")
            for pid, listed in results(ref).items():
                if pid in rec["ids"] and pid not in got:
                    what = take_result(batch, pid, listed)
                    got.add(pid)
                    if what != "home":
                        print(f"cloud: [{pid}] of batch {batch} is not taken: {what}")
        done = bool(sha) and "\nCloud-Report: " in git("log", "-1", "--format=%B", ref)
        with locked():
            # Read again: a pick or a send may have written it since.
            rec = batches().get(batch)
            if rec is None:
                continue
            rec.update(sha=sha, got=sorted(got))
            if done or now > rec["until"]:
                freed = _give_back(batch, [p for p in rec["ids"] if p not in got],
                                   "not in the batch's report" if done else "its lease ended")
                rec["closed"] = int(now)
                print(f"cloud: batch {batch} {'reported' if done else 'ran out of time'}: "
                      f"{len(got)} of {len(rec['ids'])} came back, {len(freed)} are the queue's again")
            _save(batch, rec)


def settle(pid, outcome):
    with locked():
        held = lease_of(pid)
        shutil.rmtree(root() / "in" / pid, ignore_errors=True)
        if held:
            _lease_path(pid).unlink(missing_ok=True)
        log(outcome, held[1] if held else "", pid)


def status(now=None):
    """The width log's words on the cloud, "" when nothing was out in the last hour."""
    now = now or time.time()
    want, _ = setting()
    out = {b: r for b, r in batches().items() if not r.get("closed")}
    last = [r["event"] for r in log_rows() if now - r["at"] < 3600]
    if not (want or out or last):
        return ""
    running = sum(1 for r in out.values() for p in r["ids"] if p not in r.get("got", ()))
    bits = [f"{len(out)} of {want} batches out", f"{running} puzzles there", f"{last.count('home')} back/h",
            f"{last.count('landed')} landed/h"]
    bits += [f"{last.count(k)} {words}/h" for k, words in (("not-landed", "refused by our checks"), ("moved", "changed meanwhile"),
                                                          ("freed", "given back")) if k in last]
    return ", ".join(bits)


def pack(pid, folder):
    """In the cloud: drop from `folder` (a run's result) every table file that is not a shard of `pid`'s own."""
    folder, rows = Path(folder), own_shards(pid)
    for path in [p for p in (folder / "rows").rglob("*") if p.is_file()]:
        if path.relative_to(folder).as_posix() not in rows:
            path.unlink()


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "batches" and len(args) <= 2:
        if args:
            _replace(root() / "batches", " ".join(str(int(a)) for a in args) + "\n")
        print("{} batches at once, {} puzzles each".format(*setting()))
    elif cmd == "pick" and len(args) == 1:
        for pid in pick(args[0], setting()[1], sys.stdin.read().split()):
            print(pid)
    elif cmd == "send" and len(args) >= 2:
        return 0 if send(args[0], args[1:]) else 1
    elif cmd == "poll" and not args:
        root().mkdir(parents=True, exist_ok=True)
        with open(root() / "poll.lock", "a") as f:   # one at a time; a second has nothing to add
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0
            poll()
    elif cmd == "free" and args:
        with locked():
            for p in args[1:]:
                _drop(p, args[0])
    elif cmd == "settle" and len(args) == 2:
        settle(*args)
    elif cmd == "leased" and len(args) == 1:
        return 3 if end_expired(args[0]) else 0
    elif cmd == "status" and not args:
        line = status()
        if line:
            print(line)
    elif cmd == "pack" and len(args) == 2:
        pack(*args)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
