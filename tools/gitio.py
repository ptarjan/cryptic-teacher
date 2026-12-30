"""git and gh, run one way. What a failure does is the caller's choice of call:

    out(...)                     stdout; a nonzero exit raises CalledProcessError
    out(..., check=False)        stdout, None on a nonzero exit
    out(..., check=False) or ""  stdout, "" on a nonzero exit
    run(...)                     the CompletedProcess, however it ended
    SystemExit                   the caller's own, from run()'s result
    whole([...])                 a command that writes a checkout's files, which its caller's death does not end

A git that cannot be started, and a timeout, raise from all of them.
"""
import functools
import io
import itertools
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


#: One entry of `git ls-files -z -s --debug`, whose layout git does not promise:
#: nothing matches another one, and then nothing is linked.
ENTRY = re.compile(rb"(100\d{3}) ([0-9a-f]+) 0\t([^\0]+)\0  ctime: \d+:\d+\n  mtime: (\d+):(\d+)\n"
                   rb"  dev: \d+\tino: (\d+)\n  uid: \d+\tgid: \d+\n  size: (\d+)\tflags: [0-9a-f]+\n")


def index_entries(listing):
    """(mode, blob, name, mtime ns, inode, size), the first three as bytes, of each entry of `listing`, the
    bytes of `git ls-files -z -s --debug`."""
    for m in ENTRY.finditer(listing):
        mode, blob, name, sec, ns, ino, size = m.groups()
        yield mode, blob, name, int(sec) * 10 ** 9 + int(ns), int(ino), int(size)


def run(*args, repo=None, **how):
    """`git [-C repo] args`, its output captured as text; `how` goes to subprocess.run (input, env, timeout, text,
    stderr=None to let it through...)."""
    where = () if repo is None else ("-C", str(repo))
    how = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True, "check": False, **how}
    return subprocess.run(["git", *where, *args], **how)


def whole(cmd, cwd=None):
    """Run `cmd`, one that writes a checkout's files, in a session of its own, so that a signal sent to the caller's
    process group (`timeout`, a stopped job) does not reach it: git writes each file in place, and one ended mid-write
    is left empty or cut short. What it says goes to files, not pipes, which would break with the caller."""
    with tempfile.TemporaryFile("w+") as said, tempfile.TemporaryFile("w+") as err:
        # Not run(): it kills its child when the caller is interrupted.
        done = subprocess.Popen(cmd, cwd=cwd, stdout=said, stderr=err, start_new_session=True).wait()
        said.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(cmd, done, said.read(), err.read())


def out(*args, check=True, **how):
    done = run(*args, check=check, **how)
    return done.stdout if done.returncode == 0 else None


def thin(repo=None):
    """What makes a fetch take one commit: only in a clone already shallow (a runner's). In a full one a --depth fetch
    writes .git/shallow, shared by every worktree: git then drops its commit graph, and walks history from disk."""
    shallow = (out("rev-parse", "--is-shallow-repository", repo=repo, check=False) or "").strip() == "true"
    return ["--depth=1", "--filter=blob:none"] if shallow else []


def clear_ref_locks(repo, folder=""):
    """Remove the ref locks dead gits left in `repo`'s clone, or in `folder`, a git folder of refs over its objects, by
    the one rule for them (tools/index_lock.sh). Whether there were any."""
    try:
        done = subprocess.run(["bash", "-c", '. "$0" && clear_ref_locks "$1"', str(ROOT / "tools" / "index_lock.sh"), str(folder)],
                              cwd=repo, stdout=subprocess.DEVNULL, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def loose_packs(objects):
    """The packs of the folder `objects` (a clone's .git/objects) that its multi-pack-index does not cover, so that
    git looks in each of them for every object."""
    held, index = {p.stem for p in (objects / "pack").glob("pack-*.idx")}, objects / "pack" / "multi-pack-index"
    try:
        with open(index, "rb") as f:
            head = f.read(12)   # MIDX, a byte each for the version, the hash, the chunks and the bases; the packs' number
            if head[:4] != b"MIDX":
                return held
            table = [struct.unpack(">4sQ", f.read(12)) for _ in range(head[6] + 1)]
            at, end = next((a, b) for (name, a), (_, b) in itertools.pairwise(table) if name == b"PNAM")
            f.seek(at)
            return held - {name.decode().rpartition(".")[0] for name in f.read(end - at).split(b"\0") if name}
    except (OSError, struct.error, StopIteration):   # none, or none that reads
        return held


def index_packs(repo, most=40, timeout=300):
    """Have one index cover all packs of `repo` once more than `most` lie outside it. Nothing is repacked. Returns what
    went wrong, "" when nothing did."""
    try:
        if len(loose_packs(Path(repo) / ".git" / "objects")) <= most:
            return ""
        with subprocess.Popen(["git", "-C", str(repo), "multi-pack-index", "write", "--no-progress"], text=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as git:
            try:
                said = git.communicate(timeout=timeout)[1]
            except subprocess.TimeoutExpired:
                git.terminate()   # not killed: git takes its lock file away as it goes
                return f"not done in {timeout} s"
        return "" if git.returncode == 0 else said.strip() or f"git ended with {git.returncode}"
    except OSError as e:
        return str(e)


def blobs(specs, repo=None, **how):
    """The bytes of each `<rev>:<path>` or object id of `specs`, in order, None where there is no such blob: one
    `git cat-file --batch` for the lot."""
    specs = list(specs)
    if not specs:
        return []
    data = io.BytesIO(out("cat-file", "--batch", repo=repo, text=False,
                          input="".join(s + "\n" for s in specs).encode(), **how))
    return [_blob(data.readline(), data) for _ in specs]


def _blob(head, rest):
    """The bytes of the `cat-file --batch` answer that opens with line `head` and goes on in `rest`, None for no blob."""
    # The spec is echoed back whole here, spaces and all.
    if head.endswith((b" missing\n", b" ambiguous\n")):
        return None
    _, kind, size = head.split()
    body = rest.read(int(size))
    rest.read(1)
    return body if kind == b"blob" else None


class Blobs:
    """blobs() for specs that come one at a time: one `git cat-file --batch`, held open until close()."""

    def __init__(self, repo):
        self.proc = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def get(self, spec):
        """The bytes of `spec`, None where there is no such blob or git has gone."""
        self.proc.stdin.write(f"{spec}\n".encode())
        self.proc.stdin.flush()
        head = self.proc.stdout.readline()
        return _blob(head, self.proc.stdout) if head else None

    def close(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.proc.wait()


def live_checkout(root=None, strict=False):
    """The main checkout, whose untracked state (ledgers, logs, leases) every worktree shares: CT_MAIN_CHECKOUT,
    else the one `root` (this repo) is a worktree of. Where git cannot say, `root` itself, or with `strict` the
    error."""
    if os.environ.get("CT_MAIN_CHECKOUT"):
        return Path(os.environ["CT_MAIN_CHECKOUT"])
    root = Path(root or ROOT)
    try:
        return _main_of(str(root))
    except (OSError, subprocess.SubprocessError):
        if strict:
            raise
        return root


@functools.lru_cache(maxsize=None)
def _main_of(root):
    # A hook's GIT_DIR would answer for its own repository, not `root`'s.
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")}
    common = out("rev-parse", "--path-format=absolute", "--git-common-dir", repo=root, env=env, timeout=20)
    return Path(common.strip()).parent


def gh(args, retries=(), transient=None, **how):
    """`gh args`, its output captured as text (`how` goes to subprocess.run). A timeout, or a nonzero exit whose
    stderr `transient` matches (any, without one), is tried again after each of `retries` seconds; the last try's
    result is returned, or its TimeoutExpired raised. A stdout file is emptied before each new try."""
    how = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True, "check": False, **how}
    for n in range(len(retries) + 1):
        if n and hasattr(how["stdout"], "truncate"):
            how["stdout"].seek(0)
            how["stdout"].truncate()
        try:
            done = subprocess.run(["gh", *args], **how)
        except subprocess.TimeoutExpired:
            if n == len(retries):
                raise
        else:
            if not done.returncode or n == len(retries):
                return done
            if transient:
                err = done.stderr
                if not transient.search(err if isinstance(err, str) else (err or b"").decode("utf-8", "replace")):
                    return done
        time.sleep(retries[n])


def start_workflow(workflow, cwd, **inputs):
    """Have GitHub run `workflow` on master, with `inputs`: "" when it was asked, else why not. One that runs already goes on; in a
    concurrency group the one started waits for it to end."""
    try:
        got = gh(["workflow", "run", workflow, "--ref", "master", *(f"--raw-field={k}={v}" for k, v in inputs.items())], cwd=cwd, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)[-200:]
    return "" if got.returncode == 0 else got.stderr.strip()[-200:] or f"gh exited {got.returncode}"


if __name__ == "__main__":  # for a shell script: python3 tools/gitio.py CMD ARG... runs it whole()
    done = whole(sys.argv[1:])
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    sys.exit(done.returncode)
