#!/usr/bin/env python3
"""Refuse a picture, or any file of the private sources repository, on its way from a cloud session to this repository,
which is public. tools/cloud_run.sh asks it about each run's result, about the commit it pushes, and as git's own
pre-push hook, for a push made by anything else in the clone.

    python3 tools/picture_guard.py files FOLDER    # exit 1, and why, when a file of FOLDER may not be pushed
    python3 tools/picture_guard.py commit SHA      # the same for every file of a commit, and its message
    python3 tools/picture_guard.py install         # write the pre-push hook, which runs `pre-push`

What it refuses: a file named as a picture, page or archive; bytes that are not text; a picture written out as base64,
wrapped or not; a file that is, byte for byte, one of the sources clone's; and that clone's name. A question it cannot
answer is a refusal.
"""
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NAMED = re.compile(r"\.(png|jpe?g|gif|webp|bmp|tiff?|jp2|jpx|heic|avif|pdf|djvu|svg|zip|gz|tgz|bz2|xz|zst|7z|tar)$", re.I)
#: How a picture, a page or an archive begins. One with a NUL byte needs no naming.
MAGIC = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF", b"BM", b"II*", b"MM\0*", b"%PDF", b"PK\x03\x04", b"\x1f\x8b", b"BZh", b"\xfd7zXZ")
#: How the same begin in base64 (PNG, JPEG, GIF, WEBP, PDF).
IN_BASE64 = re.compile(rb"iVBORw0KGgo|/9j/[42]|R0lGOD[lk]h|UklGR.{8}XRUJQ|JVBERi0")
#: A wrapped base64 line's end (with a quote or a \n escape), taken out before the long runs are looked for.
WRAP = re.compile(rb"(?<=[A-Za-z0-9+/_-]{60})(?:\\n|[\s\"',|>])+(?=[A-Za-z0-9+/_=-])")
#: Characters of base64 in a row that are no text of ours: about 1 KB of a file.
LONG = re.compile(rb"[A-Za-z0-9+/_-]{1500,}")


def why_not(name, data):
    """Why the file `name` with the bytes `data` may not be pushed, "" when it may."""
    if NAMED.search(name):
        return f"{name} is named as a picture, a page or an archive"
    if data.startswith(MAGIC) or b"\0" in data:
        return f"{name} is no text"
    if IN_BASE64.search(data):
        return f"{name} holds a picture written as base64"
    if LONG.search(WRAP.sub(b"", data)):
        return f"{name} holds a long stretch of encoded bytes"
    if any(c.name.encode() in data or c.name in name for c in clones()):
        return "it names the sources repository"
    return ""


def clones():
    """The sources clone: whatever git clone lies beside this one, as no file here may say its name."""
    return [d for d in sorted(REPO.parent.iterdir()) if d != REPO and (d / ".git").exists()]


def git(*args, repo=REPO, data=None):
    # As a hook it may be told by GIT_DIR of this repository, which would be read for the other too.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(repo), *args], input=data, check=True, capture_output=True, env=env).stdout


def theirs():
    """The blob ids of the sources clone's files; none when there is no clone here."""
    return {row.split()[2] for c in clones() for row in git("ls-tree", "-r", "HEAD", repo=c).decode().splitlines()}


def files(folder):
    """Why a file under `folder` may not be pushed, "" when all may."""
    folder, held = Path(folder), theirs()
    if not folder.is_dir():
        return f"{folder} is not there"
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if path.is_symlink():
            return f"{rel} is a link"
        if path.is_file():
            data = path.read_bytes()
            why = why_not(rel, data)
            if not why and git("hash-object", "--no-filters", "--stdin", data=data).decode().strip() in held:
                why = f"{rel} is a file of the sources repository"
            if why:
                return why
    return ""


def commit(sha):
    """Why `sha` may not be pushed, "" when it may: its message, and the files that differ from its parents' (all of
    a first commit's)."""
    held = theirs()
    if why := why_not("the commit message", git("cat-file", "commit", sha)):
        return why
    rows = git("diff-tree", "-r", "-m", "--root", "--no-commit-id", "--no-renames", "-z", sha).split(b"\0")
    for head, name in zip(rows[::2], rows[1::2]):
        _, mode, _, blob, _ = head.decode().split()
        name = name.decode("utf-8", "replace")
        if mode in ("000000", "160000"):   # deleted; a submodule's id
            continue
        if blob in held:
            return f"{name} is a file of the sources repository"
        if why := why_not(name, git("cat-file", "blob", blob)):
            return why
    return ""


def pre_push(lines):
    """git's hook: `lines` are "<local ref> <sha> <remote ref> <sha>". Each commit no remote has yet is looked at."""
    for line in lines:
        sha = line.split()[1]
        if set(sha) == {"0"}:   # a deletion
            continue
        if git("cat-file", "-t", sha).strip() != b"commit":
            return f"{line.split()[0]} is no commit"
        for new in git("rev-list", sha, "--not", "--remotes").decode().split():
            if why := commit(new):
                return f"commit {new[:11]}: {why}"
    return ""


def install():
    theirs()   # a clone that cannot be read stops the batch here, not each result once it is paid for
    hook = REPO / git("rev-parse", "--git-path", "hooks/pre-push").decode().strip()
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(f"#!/bin/sh\nexec python3 {shlex.quote(str(Path(__file__).resolve()))} pre-push\n")
    hook.chmod(0o755)
    return ""


def main(argv):
    if len(argv) == 2 and argv[0] in ("files", "commit"):
        why = {"files": files, "commit": commit}[argv[0]](argv[1])
    elif argv == ["install"]:
        why = install()
    elif argv[:1] == ["pre-push"]:
        why = pre_push(sys.stdin.read().splitlines())
    else:
        print(__doc__, file=sys.stderr)
        return 2
    if why:
        print(f"not pushed to a public repository: {why}")
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
