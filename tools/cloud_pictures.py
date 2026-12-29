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

A CODE JOB (tools/cloud_patch.py) has its pictures and saved blog posts there too, under jobs/<job>/, and its session
commits its patch, its test output and its report to the same branch. While one is out, that branch is only added to: a
sync puts a commit on top of what is there, so neither loses what the other pushed. When the last one ends the whole is
one commit without a parent again, which holds the pictures of the batches out and nothing else.

    python3 tools/cloud_pictures.py put JOB ID...       # at home: the cut pictures and the saved posts of these puzzles
    python3 tools/cloud_pictures.py end JOB             # its pictures, posts, patch and test output taken out
    python3 tools/cloud_pictures.py jobs                # the code jobs out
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
JOBS = "jobs"
JOB = re.compile(r"[a-z0-9][a-z0-9-]{2,40}")
TIP = "refs/heads/master"
#: How often a push is made again, on what the branch holds by then, when a session pushed first.
TRIES = 4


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


class Raced(OSError):
    """Another push came first."""


@contextlib.contextmanager
def locked():
    import cloud_burn as cb
    cb.root().mkdir(parents=True, exist_ok=True)
    with open(cb.root() / "sources.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


class Home:
    """Home's own copy of the private repository, for one who holds the lock."""

    def __init__(self, run=subprocess.run):
        import cloud_burn as cb
        self.run, self.dir, self.name = run, cb.root() / "sources.git", repository()
        self.url = f"https://github.com/{self.name}.git"
        if not self.dir.exists():
            run(["git", "init", "-q", "--bare", str(self.dir)], check=True, capture_output=True, timeout=60)

    def git(self, *args, **how):
        got = self.run(["git", "--git-dir", str(self.dir), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, timeout=600, **how)
        if got.returncode:
            said = (got.stderr or "").replace(self.name, "it").replace(self.name.split("/")[1], "it").strip()[-300:]
            raise (Raced if "rejected]" in (got.stderr or "") else OSError)(
                f"git {args[0] if args[0] != '-c' else 'push or fetch'}: {said}")
        return got.stdout.strip()

    def fetch(self):
        """The commit the branch is at now, None when it has none."""
        if not self.git(*LOGIN, "ls-remote", self.url, TIP):
            return None
        self.git(*LOGIN, "fetch", "-q", "--no-tags", self.url, f"+{TIP}:{TIP}")
        return self.git("rev-parse", TIP)

    def folder(self, files):
        """The id of a folder of `files`, {name: Path or text}; None for an empty one."""
        rows = []
        for name, held in sorted(files.items()):
            args = ["--stdin"] if isinstance(held, str) else [str(held)]
            blob = self.git("hash-object", "-w", "--no-filters", *args, **({"input": held} if isinstance(held, str) else {}))
            rows.append(f"100644 blob {blob}\t{name}\n")
        return self.git("mktree", input="".join(rows)) if rows else None

    def tree(self, was, folders):
        """The id of the tree `was` (None: an empty one) with each {name: tree id, or None for none} of `folders` in it."""
        rows = [row for row in (self.git("ls-tree", was).splitlines() if was else ()) if row.split("\t")[1] not in folders]
        rows += [f"040000 tree {tree}\t{name}" for name, tree in folders.items() if tree]
        return self.git("mktree", input="".join(row + "\n" for row in rows))

    def under(self, commit, path):
        """The id of the folder `path` of `commit`, None when there is none."""
        row = self.git("ls-tree", commit, path) if commit else ""
        return row.split()[2] if row.startswith("040000 tree") else None

    def push(self, tree, message, parent=None, over=None):
        """`tree` made the branch's newest commit, on `parent`; without one, all the branch holds is replaced, though
        with `over` only if that is still its newest."""
        commit = self.git("-c", "user.name=Hint batch", "-c", "user.email=noreply@anthropic.com", "-c", "commit.gpgsign=false",
                          "commit-tree", tree, *(["-p", parent] if parent else []), "-m", message)
        must_be_private(self.name)
        lease = [f"--force-with-lease={TIP}:{over}"] if over else []
        self.git(*LOGIN, "push", "-q", *lease, self.url, f"{'' if parent or over else '+'}{commit}:{TIP}")
        self.git("update-ref", TIP, commit)
        self.git("gc", "-q", "--prune=now")

    def add(self, change, message):
        """The tree `change(newest commit)` pushed on top of what the branch holds, a session's commits included."""
        for left in reversed(range(TRIES)):
            parent = self.fetch()
            try:
                return self.push(change(parent), message, parent)
            except Raced:
                if not left:
                    raise


def jobs():
    """{job: its record} of the code jobs out: the `ids` it was sent, and those whose saved post went along (`posts`)."""
    import cloud_burn as cb
    return {p.stem: json.loads(p.read_text()) for p in sorted((cb.root() / "code").glob("*.json"))}


def sync(run=subprocess.run, first=False):
    """Make the repository hold the pictures of the puzzles out now and no others. Returns how many files it holds. Raises
    when it could not be done: what is there is then as it was. With `first` it is pushed though nothing was ever lent: a
    repository with no commit at all cannot be cloned."""
    import cloud_burn as cb
    with locked():
        #: What was last pushed: "<files> <bytes> <id>...".
        pids, mark = wanted(), cb.root() / "sources"
        held = mark.read_text().split() if mark.exists() else None
        if held is None and not pids and not first:
            return 0
        if held is not None and held[2:] == pids:
            return int(held[0])
        home = Home(run)
        files = {p.name: p for pid in pids for p in pictures(pid)}
        lent, message = home.folder(files), f"The pictures of {len(pids)} puzzles"
        if jobs():
            home.add(lambda newest: home.tree(newest, {FOLDER: lent}), message)
        else:
            home.push(home.tree(None, {FOLDER: lent}), message)
        cb._replace(mark, " ".join([str(len(files)), str(sum(p.stat().st_size for p in files.values())), *pids]) + "\n")
        return len(files)


def saved_post(pid):
    """The saved blog post of `pid`, with its comments, as text; "" when no post of it is saved."""
    import blog_post
    got = blog_post.find(pid)
    return json.dumps(dict(zip(("blog", "url", "post", "comments"), got)), ensure_ascii=False, indent=1) if got else ""


def put(job, pids, run=subprocess.run):
    """Send the code job `job` the cut pictures and the saved posts of `pids`. Returns (pictures, posts)."""
    import cloud_burn as cb
    if not JOB.fullmatch(job) or not pids:
        raise ValueError("a job is named in small letters, digits and dashes, and needs a puzzle")
    lent = {pid: pictures(pid) for pid in pids}
    posts = {f"{pid}.json": text for pid in pids if (text := saved_post(pid))}
    if none := [pid for pid in pids if not lent[pid] and f"{pid}.json" not in posts]:
        raise ValueError(f"no page picture can be cut and no post is saved for {' '.join(none)}")
    files, record = {p.name: p for found in lent.values() for p in found}, cb.root() / "code" / f"{job}.json"
    with locked():
        if job in jobs():
            raise ValueError(f"{job} is out already")
        home = Home(run)
        # Written first: from here on no sync replaces the branch.
        cb._replace(record, json.dumps({"ids": list(pids), "posts": [name[:-5] for name in posts]}) + "\n")
        try:
            mine = home.tree(None, {FOLDER: home.folder(files), "posts": home.folder(posts)})
            home.add(lambda newest: home.tree(newest, {JOBS: home.tree(home.under(newest, JOBS), {job: mine})}),
                     f"What {job} needs")
        except BaseException:
            record.unlink()
            raise
    return len(files), len(posts)


def end(job, run=subprocess.run):
    """Take what `job` was sent and what it left out of the repository: of its history too, once no other job is out."""
    import cloud_burn as cb
    with locked():
        left = jobs()
        if left.pop(job, None) is None:
            raise ValueError(f"no code job {job} is out")
        home = Home(run)
        if left:
            def without(newest):
                rest = home.tree(home.under(newest, JOBS), {job: None})
                return home.tree(newest, {JOBS: rest})
            home.add(without, f"{job} has ended")
        elif newest := home.fetch():
            home.push(home.tree(None, {FOLDER: home.under(newest, FOLDER)}), "The pictures of the puzzles out", over=newest)
        (cb.root() / "code" / f"{job}.json").unlink()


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
    elif len(argv) >= 3 and argv[0] == "put":
        print("{} pictures and {} posts are up for {}".format(*put(argv[1], argv[2:]), argv[1]))
    elif len(argv) == 2 and argv[0] == "end":
        end(argv[1])
        print(f"{argv[1]} has ended")
    elif argv == ["jobs"]:
        for job, sent in jobs().items():
            print(job, *sent["ids"])
    elif len(argv) >= 3 and argv[0] == "opened":
        print(opened(argv[1], argv[2:]))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
