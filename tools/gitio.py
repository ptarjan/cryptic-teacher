"""git and gh, run one way. What a failure does is the caller's choice of call:

    out(...)                     stdout; a nonzero exit raises CalledProcessError
    out(..., check=False)        stdout, None on a nonzero exit
    out(..., check=False) or ""  stdout, "" on a nonzero exit
    run(...)                     the CompletedProcess, however it ended
    SystemExit                   the caller's own, from run()'s result

A git that cannot be started, and a timeout, raise from all of them.
"""
import functools
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args, repo=None, **how):
    """`git [-C repo] args`, its output captured as text; `how` goes to subprocess.run (input, env, timeout, text,
    stderr=None to let it through...)."""
    where = () if repo is None else ("-C", str(repo))
    how = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True, "check": False, **how}
    return subprocess.run(["git", *where, *args], **how)


def out(*args, check=True, **how):
    done = run(*args, check=check, **how)
    return done.stdout if done.returncode == 0 else None


def blobs(specs, repo=None, **how):
    """The bytes of each `<rev>:<path>` or object id of `specs`, in order, None where there is no such blob: one
    `git cat-file --batch` for the lot."""
    specs = list(specs)
    if not specs:
        return []
    data = out("cat-file", "--batch", repo=repo, text=False, input="".join(s + "\n" for s in specs).encode(), **how)
    found, at = [], 0
    for _ in specs:
        end = data.index(b"\n", at)
        head, at = data[at:end], end + 1
        # The spec is echoed back whole here, spaces and all.
        if head.endswith((b" missing", b" ambiguous")):
            found.append(None)
            continue
        _, kind, size = head.split()
        found.append(data[at:at + int(size)] if kind == b"blob" else None)
        at += int(size) + 1
    return found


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
