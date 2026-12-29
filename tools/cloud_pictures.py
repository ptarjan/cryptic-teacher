#!/usr/bin/env python3
"""The page pictures lent to a hint batch's cloud session (docs/cloud-workers.md "Page pictures").

They may not be public, so they go to a private repository of their own, which the session's routine clones beside this
one. It holds the cut clue pictures (tools/scan_crop.py) of the puzzles that are out with a batch now and nothing else:
one commit without a parent, replaced whole, so a picture taken out is in no history either. GitHub is asked before every
push whether the repository is private; any answer but yes and nothing is pushed. Its name is in no file of this
repository, which is public: home reads it from its own file `pictures-repo`, and a session finds the clone beside its own.

    python3 tools/cloud_pictures.py sync              # at home: the repository made to hold what is out, no more
    python3 tools/cloud_pictures.py opened SID ID...  # in a session: how often conversation SID opened ID's pictures

Which puzzles are lent with their pictures is the setting `cloud_burn.py pictures`.
"""
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import gitio

#: The login gh already has, for this push alone.
LOGIN = ("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential")
FOLDER = "pictures"


class NotPrivate(Exception):
    """The repository did not read as private: nothing goes there."""


def repository():
    """OWNER/NAME of the private repository, as home's file says. No message says it: it stays out of every log."""
    import cloud_burn as cb
    try:
        name = (cb.root() / "pictures-repo").read_text().strip()
    except OSError:
        name = ""
    if not re.fullmatch(r"[\w-]+/[\w.-]+", name):
        raise NotPrivate("the file pictures-repo names no repository")
    return name


def must_be_private(name):
    """Raise NotPrivate unless GitHub says now that the repository `name` is private."""
    try:
        got = gitio.gh(["api", f"repos/{name}"], timeout=90)
        said = json.loads(got.stdout) if got.returncode == 0 else {}
    except (subprocess.TimeoutExpired, ValueError, OSError) as e:
        raise NotPrivate(f"the pictures' repository could not be asked about: {type(e).__name__}") from None
    if said.get("full_name") != name or said.get("private") is not True or said.get("visibility") != "private":
        why = (got.stderr or "").replace(name, "it").strip()[-200:]
        raise NotPrivate(f"the pictures' repository does not read as private (private={said.get('private')!r}, "
                         f"visibility={said.get('visibility')!r}) {why}")


def pictures(pid):
    """The files of `pid`'s cut picture, [] when it has none or none can be cut. Slow for one not cut yet."""
    import annotate_check
    import puzzle_paths
    import scan_crop
    from puzzle_io import read_puzzle_file
    path = puzzle_paths.find(pid)
    if path is None or not annotate_check.from_ocr(read_puzzle_file(path)):
        return []
    try:
        first = scan_crop.crop(pid)
        found = [first, *scan_crop.more_tiles(pid)]
    except (scan_crop.NoCrop, OSError, ValueError):
        return []
    # By these names the session looks for them (scan_crop.lent).
    if first.name != f"{pid}.png" or not all(p.name.startswith(f"{pid}.") for p in found):
        return []
    return found if all(p.suffix == ".png" and p.read_bytes()[:4] == b"\x89PNG" for p in found) else []


def wanted():
    """The puzzles out with a batch now, whose pictures its session reads."""
    import cloud_burn as cb
    return sorted({p for batch, rec in cb.batches().items() if not rec.get("closed")
                   for job in cb.jobs_of(rec) for p in job.get("picture", ()) if cb.holds(p, batch)})


def sync(run=subprocess.run, first=False):
    """Make the repository hold the pictures of the puzzles out now and no others. Returns how many files it holds. Raises
    when it could not be done: what is there is then as it was. With `first` it is pushed though nothing was ever lent: a
    repository with no commit at all cannot be cloned."""
    import cloud_burn as cb
    home = cb.root() / "sources.git"
    cb.root().mkdir(parents=True, exist_ok=True)
    with open(cb.root() / "sources.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        #: What was last pushed: "<files> <bytes> <id>...".
        pids, mark = wanted(), cb.root() / "sources"
        held = mark.read_text().split() if mark.exists() else None
        if held is None and not pids and not first:
            return 0
        if held is not None and held[2:] == pids:
            return int(held[0])
        name = repository()

        def git(*args, **how):
            got = run(["git", "--git-dir", str(home), *args], capture_output=True, text=True, timeout=600, **how)
            if got.returncode:
                raise OSError(f"git {args[0] if args[0] != '-c' else 'push'}: "
                              f"{(got.stderr or '').replace(name, 'it').strip()[-300:]}")
            return got.stdout.strip()

        if not home.exists():
            run(["git", "init", "-q", "--bare", str(home)], check=True, capture_output=True, timeout=60)
        files = {p.name: p for pid in pids for p in pictures(pid)}
        rows = "".join(f"100644 blob {git('hash-object', '-w', '--no-filters', str(p))}\t{file}\n" for file, p in sorted(files.items()))
        tree = git("mktree", input=rows)
        if rows:
            tree = git("mktree", input=f"040000 tree {tree}\t{FOLDER}\n")
        commit = git("-c", "user.name=Hint batch", "-c", "user.email=noreply@anthropic.com", "-c", "commit.gpgsign=false",
                     "commit-tree", tree, "-m", f"The pictures of {len(pids)} puzzles")
        must_be_private(name)
        git(*LOGIN, "push", "-q", f"https://github.com/{name}.git", f"+{commit}:refs/heads/master")
        cb._replace(mark, " ".join([str(len(files)), str(sum(p.stat().st_size for p in files.values())), *pids]) + "\n")
        git("update-ref", "refs/heads/master", commit)
        git("gc", "-q", "--prune=now")
        return len(files)


def opened(sid, pids):
    """How often the conversation `sid`, or one it started, opened a picture of `pids` with the Read tool."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    n, names = 0, tuple(f"_scan_{p}." for p in pids)
    for path in [*home.glob(f"*/{sid}.jsonl"), *home.glob(f"*/{sid}/subagents/*.jsonl")]:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if '"tool_use"' not in line or "_scan_" not in line:
                continue
            with contextlib.suppress(ValueError, AttributeError):
                for block in json.loads(line)["message"]["content"]:
                    if block.get("name") == "Read" and any(s in str(block["input"].get("file_path")) for s in names):
                        n += 1
    return n


def main(argv):
    if argv == ["sync"]:
        print(f"the private repository holds {sync(first=True)} pictures")
    elif len(argv) >= 3 and argv[0] == "opened":
        print(opened(argv[1], argv[2:]))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
