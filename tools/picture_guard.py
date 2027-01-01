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

NO PICTURES IN THE PUBLIC REPOSITORY, whoever pushes: `banned` is that rule and `pushed` asks it of every commit on its
way, for tools/push_checks.py (any tree's push, which may still rewrite the files of ALLOWED) and for
tools/cloud_patch.py (a cloud job's patch, which may not).
"""
import contextlib
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import gitio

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


#: A data: address with something in it, and bytes written out as escapes or as a list of numbers.
DATA_URL = re.compile(rb"data:(?:image|application|font|audio|video)/[^,\s]{0,80},[^\s\"'()<>]{200,}", re.I)
ESCAPED = re.compile(rb"(?:(?:\\{1,2}|0)(?:x|u00)[0-9a-f]{2}[\s,]*){300,}", re.I)
#: One way only to read each number: with "[01]?\d?\d" a "10" had two, and 30 of them in a row took 2^30 tries.
NUMBERS = re.compile(rb"(?<!\d)(?:(?:25[0-5]|2[0-4]\d|[01]\d\d|\d\d|\d)[\s,]+){1500,}")
#: Shorter pieces of base64: words that mix capitals, small letters and digits. A file may gain PIECES bytes of them,
#: not counting the scans' ids ("GaleIndependent2002UKEnglish/2002-03-02"), which the ledgers list by the hundred.
PIECE = re.compile(rb"(?<![A-Za-z0-9+/_-])(?![A-Za-z]{1,40}\d{4}[A-Za-z]{0,20}/\d{4}-\d\d-\d\d(?:_\d{1,6})?(?![A-Za-z0-9+/_-]))"
                   rb"(?=[A-Za-z+/_-]*[0-9])(?=[a-z0-9+/_-]*[A-Z])(?=[A-Z0-9+/_-]*[a-z])[A-Za-z0-9+/_-]{40,}")
PIECES = 1500
#: The pictures and archives this repository has a use for, all drawn or built by its own tools: the site's icons and card
#: (tools/make_icons.py, tools/make_og.sh), the word lists, the letter reader (tools/solution_cells.py) and the wide sizes
#: of tools/known_grids.py, long lines of hex. A new one is added here by hand. The test fixtures that are pictures stay
#: as they are: none may be added or changed.
ALLOWED = frozenset({
    "apple-touch-icon.png", "favicon-16.png", "favicon-32.png", "favicon.ico", "favicon.svg", "icon-192.png", "icon-512.png",
    "og.png", "tools/data/clue_lm.tsv.gz", "tools/data/cmudict.txt.gz", "tools/data/wordnet.json.gz",
    "tools/data/wordnet_pos.json.gz", "tools/data/solution_cells.npz", "tools/data/known_grids/23x23.txt",
    "tools/data/known_grids/25x25.txt", "tools/data/known_grids/27x27.txt"})


def banned(name, data, was=b""):
    """Why no commit may leave the file `name` with the bytes `data` in the public repository, "" when one may: it is a
    picture or no text, or holds a long stretch of encoded bytes that it did not hold before, when its bytes were `was`."""
    if why := no_text(name, data):
        return why
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return f"{name} is no text"
    flat, had = WRAP.sub(b"", data), WRAP.sub(b"", was)
    for found in IN_BASE64.finditer(flat):
        if re.match(rb"[A-Za-z0-9+/_=-]*", flat[found.start():]).group() not in had:
            return f"{name} holds a picture written as base64"
    if any(m.group() not in had for pattern in (LONG, DATA_URL, ESCAPED, NUMBERS) for m in pattern.finditer(flat)):
        return f"{name} holds a long stretch of encoded bytes"
    if sum(len(p) for p in set(PIECE.findall(data)) if p not in was) >= PIECES:
        return f"{name} holds many pieces of encoded bytes"
    return ""


def changes(base, tip, repo):
    """(commit, path, mode, blob id, the blob ids it had before) of every file that a commit of `base`..`tip` adds or
    changes; of a merge, those that are as in none of its parents."""
    shas = git("rev-list", "--reverse", f"{base}..{tip}", repo=repo)
    fields = iter(git("diff-tree", "--stdin", "-r", "-c", "--root", "--no-renames", "--no-ext-diff", "-z", repo=repo,
                      data=shas).split(b"\0"))
    sha = ""
    for field in fields:
        if not field.startswith(b":"):
            sha = field.decode().strip() or sha
            continue
        parents = len(field) - len(field.lstrip(b":"))
        said = field.lstrip(b":").decode().split()
        path, mode, blob = next(fields).decode("utf-8", "replace"), said[parents], said[2 * parents + 1]
        if mode != "000000":
            yield sha, path, mode, blob, [b for b in said[parents + 1:2 * parents + 1] if set(b) != {"0"}]


def pushed(base, tip, repo=REPO, allowed=ALLOWED):
    """Every "<commit>: <why>" for which `base`..`tip` may not go to the public repository: a picture in any commit of it
    stays public, though the next one takes it out."""
    bad, held = [], gitio.Blobs(repo)
    with contextlib.closing(held):
        for sha, path, mode, blob, before in changes(base, tip, repo):
            if path in allowed or mode == "160000":   # a submodule's id
                continue
            was = b"\n".join(held.get(b) or b"" for b in before)
            data = held.get(blob)
            if why := f"{path} cannot be read" if data is None else banned(path, data, was):
                bad.append(f"{sha[:11]}: {why}")
    shas = git("rev-list", f"{base}..{tip}", repo=repo)
    # All the messages in one, and each by itself only where that is refused.
    if not banned("the commit messages", git("cat-file", "--batch", repo=repo, data=shas)):
        return bad
    for sha in shas.decode().split():
        if why := banned("the commit message", git("cat-file", "commit", sha, repo=repo)):
            bad.append(f"{sha[:11]}: {why}")
    return bad


def no_text(name, data):
    if NAMED.search(name):
        return f"{name} is named as a picture, a page or an archive"
    if data.startswith(MAGIC) or b"\0" in data:
        return f"{name} is no text"
    return ""


def why_not(name, data):
    """Why the file `name` with the bytes `data` may not be pushed by a cloud session, "" when it may."""
    if why := no_text(name, data):
        return why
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
