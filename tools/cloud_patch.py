#!/usr/bin/env python3
"""Land the patch of a cloud code job that was lent page pictures or saved blog posts (docs/cloud-workers.md "A code job
with pictures").

Its session has the private repository of tools/cloud_pictures.py and cannot push to this one, which is public. It leaves
its commits there as a patch, and home lands them, once nothing in them is private. The patch is untrusted: nothing of it
is run, and it is written to no place but the tree it is judged in, before the check has passed.

    python3 tools/cloud_pictures.py put JOB ID...   # first: what the job needs
    python3 tools/cloud_patch.py brief JOB          # the lines its task needs
    python3 tools/cloud_patch.py land JOB [TREE]    # check the patch and push it: PUSHED <sha>, or REFUSED <why>
    python3 tools/cloud_patch.py check JOB [TREE]   # the same without the push
    python3 tools/cloud_pictures.py end JOB         # last: all of it taken out again

Land from a session that may lease a tree: a worker with a tree of its own is refused one, and asks who sent it to land.
TREE is a clean tree to do it in, and not the one this script is run from, whose modules the patch could change as they
are being read. Without it one is leased, and given back.

REFUSED is a patch of which any commit, not just the last:
  * adds or changes a picture, any other binary, or a long stretch of encoded bytes (picture_guard.banned, and here not
    even the files it allows);
  * holds the text of a saved blog post beyond short quotes (`quoted`): of a post the job was sent, or of a puzzle the
    patch touches;
  * names the private repository;
  * adds or changes a link, a submodule, or a file of PROTECTED: git's own, .github/, .claude/, and this check.
Messages and authors are read like files. A check that cannot be made, for whatever reason, is a refusal.
"""
import contextlib
import json
import re
import subprocess
import sys
from pathlib import Path

import blog_post
import cloud_pictures
import gitio
import picture_guard

ROOT = Path(__file__).resolve().parent.parent
LEASE = "/Users/pt/github/household/tools/lease_worktree.py"
PATCH, TESTS = "change.patch", "tests.txt"
#: Bytes of a patch, more than any that a person would look through.
MOST = 20_000_000
PROTECTED = re.compile(r"\.git|\.claude/|(.*/)?(CLAUDE\.md|\.git[^/]*)$|(tools|tests)/(test_)?(cloud_patch|cloud_pictures|"
                       r"picture_guard|push_checks|push_checked|push_puzzle_commit|gitio|blog_post|blog_store|blog_facts|post_index)"
                       r"\.(py|sh)$", re.I)
#: A quote of a post is counted from GRAM words in a row. RUN in a row, or TOTAL such places in one post, is no short quote.
GRAM, RUN, TOTAL = 8, 25, 100
#: A clue has no more words than this: a longer one that a patch brings may be a post's text.
CLUE = 30


class Refused(Exception):
    pass


def words(text):
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)
    return re.findall(r"\w+", re.sub(r"['’‘`]", "", re.sub(r"\\[nrt]", " ", text)).casefold())


def grams(text):
    held = words(text)
    return [tuple(held[i:i + GRAM]) for i in range(len(held) - GRAM + 1)]


def quoted(texts, post, public):
    """Whether one of `texts` holds more of the text `post` than short quotes, or all of them do together. The word runs
    `public` do not count."""
    theirs, seen = set(grams(post)), set()
    for text in texts:
        for form in {text, re.sub(r"<[^<>]{1,400}>", " ", text)}:   # as it is, and with its markup taken out
            run = 0
            for gram in grams(form):
                if gram not in theirs:
                    run = 0
                elif gram not in public:
                    run += 1
                    seen.add(gram)
                if run + GRAM - 1 >= RUN:
                    return True
    return len(seen) >= TOTAL


def post_text(pid):
    """The text of the saved post of `pid` and its comments, "" when no post of it is known. Refused when one is and it
    cannot be read."""
    got = blog_post.find(pid)
    if not got:
        if blog_post.source(pid):
            raise Refused(f"the saved blog post of {pid} cannot be read here")
        return ""
    _, _, post, comments = got
    return "\n".join(blog_post.text(blog_post.rendered(part.get("content"))) for part in [post, *(comments or [])])


def clue_texts(node):
    """The clue texts of a puzzle file that are no longer than a clue is."""
    if isinstance(node, list):
        return [text for part in node for text in clue_texts(part)]
    if not isinstance(node, dict):
        return []
    clue = node.get("clue")
    text = clue.get("text") if isinstance(clue, dict) else clue
    mine = [text] if isinstance(text, str) and len(words(text)) <= CLUE else []
    return mine + [text for part in node.values() for text in clue_texts(part)]


def judge(repo, base, tip, sent, private):
    """Raise Refused unless `base`..`tip` of `repo` may be public. `sent` is the job's record, `private` the private
    repository's OWNER/NAME."""
    for root, _ in blog_post.BLOGS.values():
        if not (root / "posts").is_dir():
            raise Refused("the saved blog posts cannot be read here")
    shas = gitio.out("rev-list", f"{base}..{tip}", repo=repo).split()
    if not shas:
        raise Refused("the patch holds no change")
    # Those deleted too.
    paths = {p.strip() for p in gitio.out("log", "--format=", "--name-only", "--no-renames", "-z", f"{base}..{tip}",
                                          repo=repo).split("\0")} - {""}
    texts = ["\n".join(paths), *(gitio.out("cat-file", "commit", sha, repo=repo, errors="replace") for sha in shas)]
    changes = list(picture_guard.changes(base, tip, repo))
    puzzles, public = {Path(p).stem for p in paths if p.startswith("puzzles/")}, set()
    with contextlib.closing(gitio.Blobs(repo)) as held:
        for _, path, mode, blob, _ in changes:
            data = held.get(blob) if mode != "160000" else b""
            if data is None:
                raise Refused("a file of the patch cannot be read")
            texts.append(data.decode("utf-8", "replace"))
        # Before any refusal that quotes a path.
        if any(private.split("/")[1].casefold() in text.casefold() for text in texts):
            raise Refused("it names the private repository")
        for path in sorted(paths):
            if not path.isprintable() or path.startswith("/") or ".." in Path(path).parts:
                raise Refused("a file of it has a name that no file here has")
            if PROTECTED.match(path):
                raise Refused(f"{path} is for home alone to change")
            public |= set(grams((held.get(f"{base}:{path}") or b"").decode("utf-8", "replace")))
    for (sha, path, mode, _, _), text in zip(changes, texts[1 + len(shas):], strict=True):
        if mode not in ("100644", "100755"):
            raise Refused(f"{sha[:11]}: {path} is a link or a submodule")
        if path.startswith("puzzles/") and path.endswith(".json"):
            with contextlib.suppress(ValueError):
                public |= {gram for clue in clue_texts(json.loads(text)) for gram in grams(clue)}
    if bad := picture_guard.pushed(base, tip, repo, allowed=()):
        raise Refused("; ".join(bad[:5]))
    for pid in sorted({*sent["ids"], *puzzles}):
        post = post_text(pid)
        if not post and pid in sent["posts"]:
            raise Refused(f"the saved blog post of {pid} cannot be read here")
        if post and quoted(texts, post, public):
            raise Refused(f"it holds the text of the blog post of {pid}, beyond a short quote")


def fetch(job):
    """(the patch, the job's record, the private repository's name), read afresh from there."""
    sent = cloud_pictures.jobs().get(job)
    if sent is None:
        raise Refused("no such code job is out")
    with cloud_pictures.locked():
        home = cloud_pictures.Home()
        at = home.fetch()
        rows = gitio.out("ls-tree", at, f"{cloud_pictures.JOBS}/{job}/", repo=home.dir) if at else ""
        files = {row.split("\t")[1].rsplit("/", 1)[-1]: row.split()[2] for row in rows.splitlines() if row.startswith("100644 blob")}
        for name in (PATCH, TESTS):
            if name not in files:
                raise Refused(f"the job has left no {name}")
        if int(gitio.out("cat-file", "-s", files[PATCH], repo=home.dir)) > MOST:
            raise Refused("the patch is too big to check")
        return gitio.blobs([files[PATCH]], repo=home.dir)[0], sent, home.name


def still(*args, repo, **how):
    """git with none of the repository's hooks."""
    return gitio.run("-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args, repo=repo, **how)


@contextlib.contextmanager
def clean(tree=None):
    """A clean tree at origin/master: `tree`, or one of the pool, given back after."""
    mine = tree is None
    if mine:
        got = subprocess.run([sys.executable, LEASE, "lease", "--fetch", "--rev", "origin/master", "--holder", "cloud patch",
                              str(gitio.live_checkout())], capture_output=True, text=True, check=False)
        tree = (got.stdout.splitlines() or [""])[-1]
        if got.returncode or not Path(tree).is_dir():
            raise Refused(f"no tree could be leased: {got.stderr.strip()[-200:]}")
    try:
        if Path(tree).resolve() == ROOT:
            raise Refused("this script is run from that tree: use another's copy of it")
        if gitio.out("status", "--porcelain", "--untracked-files=no", repo=tree).strip():
            raise Refused("the tree has changes in it")
        gitio.out("fetch", "-q", "origin", "master", repo=tree)
        if gitio.out("rev-list", "-n", "1", "origin/master..HEAD", repo=tree).strip():
            raise Refused("the tree has commits that are not pushed")
        if still("merge", "-q", "--ff-only", "origin/master", repo=tree).returncode:
            raise Refused("the tree does not go forward to master")
        yield tree
    finally:
        if mine:
            subprocess.run([sys.executable, LEASE, "release", tree], capture_output=True, check=False)


def land(job, tree=None, push=True):
    """The last line of the push, PUSHED <sha> or FAILED <why>; without `push`, that it may be pushed."""
    patch, sent, private = fetch(job)
    with clean(tree) as where:
        base, said = gitio.out("rev-parse", "HEAD", repo=where).strip(), ""
        try:
            # What git says of a failure may quote the patch.
            if still("-c", "core.symlinks=false", "am", "-q", "--3way", "--no-scissors", "--keep-cr", repo=where, input=patch,
                     text=False).returncode:
                raise Refused("the patch does not apply to master")
            judge(where, base, gitio.out("rev-parse", "HEAD", repo=where).strip(), sent, private)
            if not push:
                return "it may be pushed"
            got = subprocess.run(["bash", "tools/push_checked.sh"], cwd=where, stdout=subprocess.PIPE, text=True, check=False)
            said = (got.stdout.splitlines() or ["FAILED it said nothing"])[-1]
            return said
        finally:
            if not said.startswith("PUSHED"):
                still("am", "--abort", repo=where)
                still("reset", "-q", "--hard", base, repo=where, check=True)


BRIEF = """\
You start in a private clone. It holds page pictures and saved blog posts that may never be public. What this job needs is
in its folder jobs/{job}/: pictures/<puzzle id>.png (a long page goes on in <puzzle id>.*.png) and posts/<puzzle id>.json.
Either folder is missing when none of its puzzles has one.

1. Clone the public site beside it, to read and to work in. You cannot push to it, so do not try:
     PRIVATE=$(git rev-parse --show-toplevel); JOB=$PRIVATE/jobs/{job}
     git clone -q --depth 1 --filter=blob:none --sparse https://github.com/ptarjan/cryptic-teacher.git "$PRIVATE/../cryptic-teacher"
     cd "$PRIVATE/../cryptic-teacher" && git sparse-checkout set tools tests docs
   The whole is 6 GB, so take no more folders than the job needs. A puzzle's, by its id:
     git sparse-checkout add "$(dirname "$(git ls-tree -r --name-only HEAD puzzles | grep "/ID.json$")")"
   A tool that reads every puzzle from git would fetch them one by one, for hours. Fetch them together first, in minutes:
     git rev-list -n 1 --objects --missing=print HEAD -- puzzles | sed -n 's/^?//p' | split -l 10000 - /tmp/blobs.
     for part in /tmp/blobs.*; do git -c fetch.negotiationAlgorithm=noop fetch -q --no-tags --no-write-fetch-head \\
       --filter=blob:none --stdin origin <"$part"; done
2. Do the work and commit it there, on master, in as few commits as make sense. Home refuses the whole patch if any commit
   in it, message and author included:
     - adds or changes a picture or any other binary, or holds one written as base64, numbers or escapes. A test that
       needs a picture draws a small one when it runs;
     - holds more of a blog post than a few words, or names the private repository;
     - touches .github/, .claude/, a CLAUDE.md, a link, a submodule, or the checks that PROTECTED in tools/cloud_patch.py
       lists.
3. Run the tests of what you changed. Each is a plain script (ls tests | grep NAME finds them), run by python3, bash or
   node. Keep what they print:
     python3 tests/test_NAME.py >>"$JOB/tests.txt" 2>&1; echo "exit $?" >>"$JOB/tests.txt"
   Then python3 tools/push_checks.py origin/master, which must find nothing.
4. Leave the patch and the test output in the private clone, and push only those:
     git format-patch --stdout origin/master..HEAD >"$JOB/change.patch"
     cd "$PRIVATE" && git add "$JOB/change.patch" "$JOB/tests.txt" && git commit -qm "The patch of {job}"
     git pull -q --rebase && git push -q origin HEAD:master      # when it is refused, this line again
   Home pushes there too, so pull again before your report's commit. Never force a push.
"""


def main(argv):
    if len(argv) == 2 and argv[0] == "brief" and cloud_pictures.JOB.fullmatch(argv[1]):
        print(BRIEF.format(job=argv[1]), end="")
        return 0
    if len(argv) not in (2, 3) or argv[0] not in ("land", "check"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        said = land(*argv[1:], push=argv[0] == "land")
    except (Refused, cloud_pictures.NotPrivate) as e:
        said = f"REFUSED {str(e)[:600]}"
    except Exception as e:   # its words may quote what is private
        said = f"REFUSED the check could not be made: {type(e).__name__}"
    print(said)
    return 1 if said.startswith(("REFUSED", "FAILED")) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
