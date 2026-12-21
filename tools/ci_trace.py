#!/usr/bin/env python3
"""Record what each test script reads, for tools/ci_reads.py (trace-reads.yml runs this, as root).

    sudo python3 tools/ci_trace.py --uid 1001 --set PATH=... --record OLD.json.gz --out NEW.json.gz [--all]

It runs the scripts whose record the current commit has made stale (--all: every script) and
writes a record of this commit. A run here is never a verdict: a script that fails gets no entry,
so the quick run runs it on every push until it passes here.

Each script runs in a mount namespace where the checkout is a mount of its own, and fanotify
reports every open on that mount: whatever the process, its environment or its age, with no
process stopped on the way (under strace the tests that send signals and time processes failed).
Three things that watch cannot tell are written down beside it, under /run/ct-reads:
  * Python lists a folder to import from it. A hook in the interpreter (HOOK) notes the listings
    its own code asked for; those of any other program count as they are.
  * git reads packed objects, not files. Its own log (trace2) gives each command, and Git.reads()
    says which files that command can show; for one that is handed its objects, git logs the packs' entries.
  * A path that is not there is not opened. ci_reads.py goes by the names in the files read.
"""
import argparse
import ctypes
import fnmatch
import gzip
import json
import os
import pwd
import re
import select
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import ci_reads
import run_scripts

ROOT = ci_reads.ROOT
NOTES = Path("/run/ct-reads")
PACK_LOG = ("GIT_TRACE_PACK_ACCESS", "/run/ct-reads/packs")
TIMEOUT_SECONDS = 1200

FAN_OPEN, FAN_ONDIR, FAN_Q_OVERFLOW = 0x20, 0x40000000, 0x4000
FAN_CLOEXEC, FAN_UNLIMITED_QUEUE, FAN_UNLIMITED_MARKS = 0x1, 0x10, 0x20
FAN_MARK_ADD, FAN_MARK_MOUNT, AT_FDCWD = 0x1, 0x10, -100
EVENT = struct.Struct("=IBBHQii")

HOOK = '''
import os, sys

def _start(notes="/run/ct-reads/py"):
    if not os.path.exists(notes):
        return
    fd = os.open(notes, os.O_WRONLY | os.O_APPEND | os.O_CLOEXEC)
    here = os.fstat(fd)

    def note(*words):
        try:
            now = os.fstat(fd)
            if (now.st_dev, now.st_ino) == (here.st_dev, here.st_ino):
                os.write(fd, " ".join(map(str, words)).encode("utf-8", "surrogateescape") + b"\\n")
        except OSError:
            pass

    def hook(event, args):
        if event in ("os.listdir", "os.scandir"):
            if "importlib._bootstrap" in sys._getframe(1).f_code.co_filename:
                return
            path = args[0] if args and args[0] is not None else "."
            path = os.readlink(f"/proc/self/fd/{path}") if isinstance(path, int) else os.path.abspath(os.fsdecode(path))
            note("L", os.getpid(), path)
        elif event == "os.exec":
            note("X", os.getpid())

    note("P", os.getpid())
    os.register_at_fork(after_in_child=lambda: note("P", os.getpid()))
    sys.addaudithook(hook)

_start()
'''


class Git:
    """What the commit holds, to say what a git command of a script can show of it.

    files: {path: "mode blob"} without the ignored paths; folders: {tree sha: its folder}; tops: the
    names at the top; blobs: {blob sha: paths}."""

    def __init__(self, files, folders, tops):
        self.files, self.folders, self.tops = files, folders, tops
        self.blobs = {}
        for path, entry in files.items():
            self.blobs.setdefault(entry.split()[1], set()).add(path)

    @classmethod
    def head(cls, files):
        rows = [x.split("\t", 1) for x in ci_reads.git("ls-tree", "-r", "-d", "-z", "HEAD").split("\0") if x]
        folders = {meta.split()[2]: path for meta, path in rows}
        folders[ci_reads.git("rev-parse", "HEAD^{tree}").strip()] = ""
        return cls(files, folders, set(ci_reads.git("ls-tree", "--name-only", "HEAD").split("\n")) - {""})

    def under(self, specs):
        """The files the pathspecs cover, or None when that cannot be told: they are taken from the top
        of the checkout, so one that starts with no name there was meant from another folder."""
        out = set()
        for spec in specs:
            spec = spec.removeprefix(":(literal)").rstrip("/")
            first = spec.split("/")[0]
            if not spec or spec.startswith((":", "/")) or not (first in self.tops or "*" in first):
                return None
            out |= {p for p in self.files if p == spec or p.startswith(spec + "/") or fnmatch.fnmatch(p, spec)}
        return out

    def reads(self, argv):
        """(files, folders, names, any, batch): the files whose content the command can show, the folders
        it lists, whether it says which files there are at all, whether none of that can be told, and
        whether it reads the objects it is handed (Batch)."""
        nothing, unsure = (set(), set(), False, False, False), (set(), set(), True, True, False)
        args = list(argv[1:])
        while args and args[0].startswith("-"):
            args = args[2:] if args[0] in ("-C", "-c") else args[1:]
        if not args:
            return nothing
        verb, args = args[0], args[1:]
        cut = args.index("--") if "--" in args else len(args)
        flags, words, specs = ([a for a in args[:cut] if a.startswith("-")], [a for a in args[:cut] if not a.startswith("-")],
                               args[cut + 1:])
        # About commits, the settings, or how the checkout differs from the commit: in CI it does not.
        if verb in ("config", "symbolic-ref", "status", "check-ignore", "version", "init", "remote", "merge-base", "check-attr"):
            return nothing
        if verb == "diff" and "--cached" not in flags and "--no-index" not in flags and set(words) <= {"HEAD"}:
            return nothing
        if verb == "show" and {"-s", "--no-patch"} & set(flags) and any(f.startswith("--format=") for f in flags) and not specs:
            return nothing
        if verb == "rev-parse" and not any(":" in w or "^{" in w for w in words):
            return nothing
        if verb == "grep":   # it opens the files it searches
            return set(), set(), True, False, False
        if verb == "cat-file" and "--batch" in flags and not words:
            return set(), set(), False, False, True
        if verb in ("rev-parse", "show", "cat-file"):
            named = {w.split(":", 1)[1] for w in words if ":" in w}
            plain = [w for w in words if ":" not in w and not (verb == "cat-file" and w in ("blob", "commit", "tree"))]
            if named and not specs and (verb == "rev-parse" or not plain) and all(n in self.files or n.split("/")[0] in self.tops for n in named):
                return self.under(named), set(), False, False, False
            return unsure
        if verb == "ls-files":
            if {"-o", "--others"} & set(flags):   # what git does not track
                return nothing
            covered = self.under(words + specs) if words + specs else set(self.files)
            contents = bool({"-s", "--stage", "--format"} & {f.split("=")[0] for f in flags}) or any(
                re.fullmatch(r"-[a-z]*s[a-z]*", f) for f in flags)
        elif verb == "ls-tree" and words:
            root, covered = words[0], set()
            contents = "--name-only" not in flags and "--name-status" not in flags
            if root in self.folders and not words[1:] + specs:
                top = self.folders[root]
                covered = {p for p in self.files if not top or p.startswith(top + "/")}
            elif root in ("HEAD", "master", "origin/master"):
                covered = self.under(words[1:] + specs) if words[1:] + specs else set(self.files)
            else:
                covered = None
        else:
            return unsure
        if covered is None:
            return unsure
        shown, asked = covered if contents else set(), [x.removeprefix(":(literal)") for x in words[verb == "ls-tree":] + specs]
        if not asked:
            return shown, set(), True, False, False
        folders = {ci_reads.parent(p) for p in covered} | {x.rstrip("/") for x in asked if "*" not in x}
        return shown, folders | {ci_reads.parent(f) for f in folders}, False, False, False

    def handed(self, packed, loose):
        """The files among the objects a script's git processes read, from git's own log of the packs
        (GIT_TRACE_PACK_ACCESS: pack and offset) and the loose objects opened; and whether a folder was."""
        shas, packs = set(loose), {}
        for line in packed.splitlines():
            if m := re.search(r"(pack-[0-9a-f]+)\.pack (\d+)$", line):
                packs.setdefault(m[1], set()).add(m[2])
        for name, offsets in packs.items():
            index = ROOT / ".git/objects/pack" / f"{name}.idx"
            if index.exists():
                with open(index, "rb") as f:
                    rows = subprocess.run(["git", "show-index"], stdin=f, capture_output=True, text=True, check=True).stdout
                shas |= {sha for at, sha, *_ in map(str.split, rows.splitlines()) if at in offsets}
        return set().union(*(self.blobs.get(x, ()) for x in shas)), not shas.isdisjoint(self.folders)


class Watch:
    """Every open on the checkout's mount in this namespace, as {(path, pid)}."""

    def __init__(self):
        libc = ctypes.CDLL(None, use_errno=True)
        self.fd = libc.fanotify_init(FAN_CLOEXEC | FAN_UNLIMITED_QUEUE | FAN_UNLIMITED_MARKS, os.O_RDONLY | os.O_LARGEFILE)
        if self.fd < 0 or libc.fanotify_mark(self.fd, FAN_MARK_ADD | FAN_MARK_MOUNT, ctypes.c_uint64(FAN_OPEN | FAN_ONDIR),
                                             AT_FDCWD, os.fsencode(ROOT)) < 0:
            raise OSError(ctypes.get_errno(), "fanotify")
        os.set_blocking(self.fd, False)
        self.files, self.dirs, self.whole = set(), set(), True
        self.done = threading.Event()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        root, kind = os.fspath(ROOT), {}
        while True:
            ready = select.select([self.fd], [], [], 0.1)[0]
            if not ready:
                if self.done.is_set():
                    return
                continue
            try:
                data = os.read(self.fd, 24 * 256)
            except BlockingIOError:
                continue
            except OSError:   # an event whose file could not be opened again: a read this cannot name
                self.whole = False
                continue
            for at in range(0, len(data), EVENT.size):
                _, _, _, _, mask, fd, pid = EVENT.unpack_from(data, at)
                if mask & FAN_Q_OVERFLOW or fd < 0:
                    self.whole = False
                    continue
                path = os.readlink(f"/proc/self/fd/{fd}")
                if path not in kind:
                    kind[path] = stat.S_ISDIR(os.fstat(fd).st_mode)
                os.close(fd)
                if path == root or path.startswith(root + "/"):
                    (self.dirs if kind[path] else self.files).add((path[len(root) + 1:] or ".", pid))

    def close(self):
        self.done.set()
        self.thread.join()
        os.close(self.fd)


def git_log(folder):
    """({pid: argv}, pids that also logged the packs) of the git processes that wrote their trace2 log to `folder`."""
    out, logged = {}, set()
    for f in folder.iterdir():
        pid = re.search(r"-P([0-9a-f]+)(?:\.\d+)?$", f.name)
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            row = json.loads(line) if line.startswith("{") and line.endswith("}") else {}
            if pid and row.get("event") == "start":
                # A pid used twice, or replaced by another git: what it read cannot be told apart.
                n = int(pid.group(1), 16)
                out[n] = row["argv"] if n not in out else ["git", "unknown"]
            elif pid and row.get("event") == "def_param" and row.get("param") == PACK_LOG[0] and row.get("value") == PACK_LOG[1]:
                logged.add(int(pid.group(1), 16))
    return out, logged


def judge(files, dirs, python, git, repo, logged=frozenset(), packed=""):
    """An entry's reads from what the watch saw. `python` is the hook's notes, `git` and `logged` are git_log's."""
    known, gone, out = set(), set(), {"files": set(), "dirs": set(), "names": False, "any": False, "asked": set()}
    for line in python.splitlines():
        what, pid, *path = line.split(" ", 2)
        if what == "P":
            known.add(int(pid))
        elif what == "X":
            gone.add(int(pid))
        elif path and (path[0] == str(ROOT) or path[0].startswith(f"{ROOT}/")):
            out["dirs"].add(path[0][len(str(ROOT)) + 1:] or ".")
    asked = {pid: repo.reads(argv) for pid, argv in git.items()}
    unknown = (set(), set(), True, True, False)
    for path, pid in dirs:
        if path != ".git" and not path.startswith(".git/") and not (pid in known and pid not in gone) and pid not in asked:
            out["dirs"].add(path)
    opened, loose, batch = set(), set(), False
    for path, pid in files:
        path = path.removesuffix(" (deleted)")
        if path.startswith(".git/"):
            if path == ".git/index" or (path.startswith(".git/objects/") and not path.startswith(".git/objects/info/")):
                opened.add(pid)
            if m := re.fullmatch(r"\.git/objects/([0-9a-f]{2})/([0-9a-f]{38})", path):
                loose.add(m[1] + m[2])
            continue
        path = re.sub(r"__pycache__/([^/]+?)\.cpython-\d+(?:\.opt-\d)?\.pyc.*$", r"\1.py", path)
        out["files"].add(path)   # one git does not track is a cache, or the index, whose readers are known (main)
    for pid in opened:
        shown, folders, names, some, handed = asked.get(pid, unknown)
        if handed and pid not in logged:
            names = some = True
        out["files"] |= shown
        out["dirs"] |= folders
        out["names"] |= names
        out["any"] |= some
        batch |= handed
        if some or names:
            out["asked"].add(" ".join(git.get(pid, ["(not a git command)"])).replace(f"{ROOT}", ".")[:90])
    if batch:
        shown, folder = repo.handed(packed, loose)
        out["files"] |= shown
        out["names"] |= folder
    out["files"] &= set(repo.files)
    return out


def traced(command, env, uid, notes, tree):
    """Run one command under the watch, in this process's own mount namespace (--one)."""
    os.unshare(os.CLONE_NEWNS)
    for cmd in (["mount", "--make-rprivate", "/"], ["mount", "--bind", ROOT, ROOT], ["mount", "--bind", notes, NOTES]):
        subprocess.run(cmd, check=True)
    os.chdir("/")
    os.chdir(ROOT)   # the new mount, not the one under it
    (notes / "py").touch()
    (notes / "packs").touch()
    (notes / "git").mkdir()
    for p in (notes, notes / "py", notes / "packs", notes / "git"):
        p.chmod(0o777)
    watch, began = Watch(), time.monotonic()
    proc = subprocess.Popen(command, cwd=ROOT, env={**env, PACK_LOG[0]: PACK_LOG[1]}, user=uid, group=uid, extra_groups=os.getgrouplist(pwd.getpwuid(uid).pw_name, uid),
                            stdin=subprocess.DEVNULL, stdout=open(notes / "out", "wb"), stderr=subprocess.STDOUT)
    try:
        status = proc.wait(TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        status = 124
    secs = time.monotonic() - began
    watch.close()
    git, logged = git_log(notes / "git")
    reads = judge(watch.files, watch.dirs, (notes / "py").read_text(encoding="utf-8", errors="surrogateescape"),
                  git, Git.head(tree), logged, (notes / "packs").read_text(errors="replace"))
    return {"status": status, "s": round(secs, 1), "whole": watch.whole,
            **{k: sorted(v) if isinstance(v, set) else v for k, v in reads.items()}}


def trace(item, command, env, uid, tree):
    """`command` under the watch; its result, with the end of its output."""
    notes = Path(tempfile.mkdtemp(prefix="ct-notes-"))
    (notes / "job").write_text(json.dumps([command, env, uid, tree]))
    subprocess.run([sys.executable, "-B", __file__, "--one", notes], check=False)
    done = json.loads((notes / "result").read_text()) if (notes / "result").exists() else {"status": 125, "s": 0, "whole": False}
    out = (notes / "out").read_text(errors="replace") if (notes / "out").exists() else ""
    shutil.rmtree(notes, ignore_errors=True)
    return done, out[-3000:]


def one(notes):
    command, env, uid, tree = json.loads((notes / "job").read_text())
    result = json.dumps(traced(command, env, uid, notes, tree))
    (notes / "result").write_text(result)


def commands(item, env, uid):
    """(command, environment, scratch folder) of a script, as run_scripts.run has them."""
    own, _, part = item.partition(" ")
    scratch = tempfile.mkdtemp(prefix="fast-")
    os.chown(scratch, uid, uid)
    return ([*run_scripts.RUNNERS[Path(own).suffix], own],
            {**env, "TMPDIR": scratch, **({"CI_SLICE": part} if part else {})}, scratch)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--uid", type=int, required=True)
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="a variable the scripts are given; they get no others")
    ap.add_argument("--record", help="the record to bring up to date")
    ap.add_argument("--out", required=True)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", help="a pattern: trace these items and no others (for a try)")
    ap.add_argument("--minutes", type=float, default=40, help="start no script after this long")
    args = ap.parse_args()
    began = time.monotonic()
    env = dict(pair.split("=", 1) for pair in args.set)
    tree = ci_reads.tree_of()
    text = {n: ci_reads.git("show", f"HEAD:{n}") for n in ("tools/ci_shards.js", "tests/needs_index.txt", "tests/fast_tier.txt")}
    items = ci_reads.universe(tree, ci_reads.slices(text["tools/ci_shards.js"]))
    late, fast = ci_reads.listed(text["tests/needs_index.txt"]), ci_reads.listed(text["tests/fast_tier.txt"])
    old = None
    if args.record and not args.all:
        try:
            old = ci_reads.load(args.record)
            stale = ci_reads.select(old, tree, items, late)
        except (ci_reads.Unreadable, RuntimeError) as err:
            print(f"no usable record ({err}): tracing every script")
            old = None
    if old is None:
        stale = ci_reads.select(None, tree, items)
    if args.only:
        stale = {i: w for i, w in stale.items() if re.search(args.only, i)}
    paths = sorted(old["tree"]) if old else []
    # What is still good carries over: none of its inputs changed, so it holds for this tree too.
    kept = {i: {**e, "files": {paths[n] for n in e["files"]}} for i, e in (old["items"] if old else {}).items()
            if i not in stale and i in items}
    if old and not ci_reads.index_stale(old, tree):
        kept[ci_reads.INDEX] = {**old["items"][ci_reads.INDEX], "files": {paths[n] for n in old["items"][ci_reads.INDEX]["files"]}}
    print(f"{len(stale)} of {len(items)} scripts to trace, {len(kept)} entries kept", flush=True)
    entries, known = dict(kept), old["items"] if old else {}

    def keep(item, done, out, index=False, last=True):
        good = done["status"] == 0 and done["whole"]
        print(f"{'ok  ' if good else 'LOST' if last else 'wait'} {item} {done['s']}s exit {done['status']}"
              + ("" if done["whole"] else ", the watch missed something")
              + (f"; {'ANY' if done['any'] else 'names'} by: {'; '.join(done['asked'][:6])}" if done.get("asked") else ""), flush=True)
        if good:
            entries[item] = {k: done[k] for k in ("s", "files", "dirs", "names", "any")}
            entries[item]["files"] = {*done["files"], item.split(" ")[0]} & set(tree)
            entries[item]["index"] = index
        else:
            print("\n".join(f"    {x}" for x in out.splitlines()[-12 if last else -4:]), flush=True)
        return good

    turn = threading.Lock()

    def run_all(some, index):
        """Trace `some`, a few at a time; the ones that failed."""
        queue = sorted(some, key=lambda i: -(known[i]["s"] if i in known else ci_reads.UNKNOWN_SECONDS))
        failed = []

        def work():
            while True:
                with turn:
                    if not queue:
                        return
                    if time.monotonic() - began > args.minutes * 60:
                        print(f"::warning::out of time: {len(queue)} script(s) have no record and run on every push until traced")
                        queue.clear()
                        return
                    item = queue.pop(0)
                command, own_env, scratch = commands(item, env, args.uid)
                if not index:
                    own_env["CT_INDEX_BUILDING"] = "1"   # tools/reindex.js: fail, never build one here
                done, out = trace(item, command, own_env, args.uid, tree)
                shutil.rmtree(scratch, ignore_errors=True)
                with turn:
                    if not keep(item, done, out, index, last=index or item.split(" ")[0] in fast):
                        failed.append(item)
        workers = [threading.Thread(target=work) for _ in range(ci_reads.AT_ONCE)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        return failed
    # As tests.yml has it: only the scripts of tests/needs_index.txt find the index there, and one that
    # fails without it has another try with it. So a script is watched reading what it reads there.
    after = {i for i in stale if i.split(" ")[0] in late}
    again = [i for i in run_all(set(stale) - after, False) if i.split(" ")[0] not in fast]
    if after or again or ci_reads.INDEX not in entries:
        done, out = trace(ci_reads.INDEX, ["bash", "tools/ci_corpus_index.sh"], env, args.uid, tree)
        done["files"] = [*done.get("files", ()), "tools/ci_corpus_index.sh"]
        if keep(ci_reads.INDEX, done, out):
            run_all([*after, *again], True)
    number = {p: n for n, p in enumerate(sorted(tree))}
    for e in entries.values():
        e["files"] = sorted(number[p] for p in e["files"])
    record = {"version": ci_reads.VERSION, "commit": ci_reads.git("rev-parse", "HEAD").strip(), "tree": tree, "items": entries}
    Path(args.out).write_bytes(gzip.compress(json.dumps(record, separators=(",", ":")).encode()))
    ci_reads.load(args.out)
    lost = sorted(set(items) - set(entries))
    print(f"{len(entries)} entries in {time.monotonic() - began:.0f}s; no record: {', '.join(lost) or 'none'}")


if __name__ == "__main__":
    one(Path(sys.argv[2])) if sys.argv[1:2] == ["--one"] else main()
