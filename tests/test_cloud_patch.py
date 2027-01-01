"""tools/cloud_patch.py lands a cloud job's patch, and none that holds what is private; tools/cloud_pictures.py lends such a
job its pictures and posts beside those of the hint batches, and takes them back.

    python3 tests/test_cloud_patch.py

The repositories are made here, and GitHub's answer about the private one.
"""
import base64
import contextlib
import io
import itertools
import json
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import _calls
import _path  # puts tools/ on sys.path
import blog_post
import cloud_patch
import cloud_pictures
import gitio
import picture_guard

ROOT = Path(__file__).resolve().parent.parent
NAME = "someone/hidden-pages"
PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 12
POST = " ".join(f"word{n} thing{n * 7}" for n in range(200))
PUZZLE = "puzzles/times/2020/times-1.json"
PUSH = '#!/bin/bash\ngit push -q origin HEAD:master && echo "PUSHED $(git rev-parse --short HEAD)"\n'
os.environ.update(GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@example.com", GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@example.com")


def git(repo, *args, **how):
    return subprocess.run(["git", "-C", str(repo), "-c", "init.defaultBranch=master", *args], check=True, capture_output=True,
                          text=True, **how).stdout.strip()


def commit(repo, files, message="Work", **how):
    """`files` ({path: str, bytes, or None to delete}) committed in `repo`."""
    for path, held in files.items():
        file = Path(repo) / path
        if held is None:
            file.unlink()
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(held.encode() if isinstance(held, str) else held)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message, **how)
    return git(repo, "rev-parse", "HEAD")


def puzzle(text="Bird seen in the garden (4)", hint="Look for a bird."):
    return json.dumps({"id": "times-1", "entries": [{"clue": {"text": text}, "hints": [hint]}]}, indent=1)


class Case:
    """The public repository and a tree of it, the private one, and home's folder."""

    def __init__(self, tmp_path, monkeypatch):
        self.dir, self.patch = tmp_path, monkeypatch
        self.public, self.private, self.tree = tmp_path / "public.git", tmp_path / "private.git", tmp_path / "tree"
        for bare in (self.public, self.private):
            git(tmp_path, "init", "-q", "--bare", str(bare))
        git(tmp_path, "clone", "-q", str(self.public), str(self.tree))
        commit(self.tree, {PUZZLE: puzzle(), "tools/push_checked.sh": PUSH, "tools/x.py": "x = 1\n", ".github/w.yml": "on: push\n",
                           "icon-192.png": PNG})
        git(self.tree, "push", "-q", "origin", "HEAD:master")
        # The private repository's address leads to the folder here.
        self.env = {"CT_CLOUD_DIR": str(tmp_path / "home"), "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_VALUE_0": f"https://github.com/{NAME}.git",
                    "GIT_CONFIG_KEY_0": f"url.{self.private}.insteadOf"}
        os.environ.update(self.env)
        (tmp_path / "home").mkdir()
        (tmp_path / "home" / "pictures-repo").write_text(NAME + "\n")
        self.answer = {"full_name": NAME, "private": True, "visibility": "private"}
        monkeypatch.setattr(gitio, "gh", lambda args, **_: SimpleNamespace(returncode=0, stdout=json.dumps(self.answer), stderr=""))
        self.lent, self.posts = [], {"times-1": POST}
        monkeypatch.setattr(cloud_pictures, "wanted", lambda: list(self.lent))
        monkeypatch.setattr(cloud_pictures, "pictures", self.cut)
        (tmp_path / "blog" / "posts").mkdir(parents=True)
        monkeypatch.setattr(blog_post, "BLOGS", {"blog": (tmp_path / "blog", "Blog")})
        monkeypatch.setattr(blog_post, "source", lambda pid: ("blog", pid) if pid in self.posts else None)
        monkeypatch.setattr(blog_post, "find", lambda pid: ("Blog", pid, {"content": {"rendered": f"<p>{self.posts[pid]}</p>"}}, [])
                            if self.posts.get(pid) else None)

    def cut(self, pid):
        path = self.dir / f"{pid}.png"
        path.write_bytes(PNG + pid.encode())
        return [path]

    def session(self):
        """A session's fresh clone of the private repository."""
        n = len(list(self.dir.glob("session*")))
        git(self.dir, "clone", "-q", str(self.private), f"session{n}")
        return self.dir / f"session{n}"

    def leave(self, *commits, job="job-one"):
        """A session's patch of `commits`, each the arguments of commit(), pushed to the private repository."""
        work = self.dir / "work"
        git(self.dir, "clone", "-q", str(self.public), "work")
        for files, *more in commits:
            commit(work, files, *more)
        self.leave_patch(subprocess.run(["git", "-C", str(work), "format-patch", "--stdout", "origin/master..HEAD"], check=True,
                                        capture_output=True).stdout, job)

    def leave_patch(self, patch, job="job-one"):
        here = self.session()
        commit(here, {f"jobs/{job}/change.patch": patch, f"jobs/{job}/tests.txt": "exit 0\n"}, "The patch")
        git(here, "push", "-q", "origin", "HEAD:master")

    def held(self):
        return git(self.private, "ls-tree", "-r", "--name-only", "master").split()

    def land(self, **how):
        """What landing says; a refusal must leave the public repository and the tree as they were."""
        before = git(self.public, "rev-parse", "master")
        try:
            said = cloud_patch.land("job-one", str(self.tree), **how)
        except cloud_patch.Refused as e:
            assert git(self.public, "rev-parse", "master") == before, "a refused patch went out"
            assert git(self.tree, "rev-parse", "HEAD") == before and not git(self.tree, "status", "--porcelain")
            assert NAME.split("/")[1] not in str(e)
            return f"REFUSED {e}"
        return said


@contextlib.contextmanager
def case(tmp_path, monkeypatch):
    was = dict(os.environ)
    try:
        yield Case(tmp_path, monkeypatch)
    finally:
        os.environ.clear()
        os.environ.update(was)


def landed(tmp_path, monkeypatch, *commits):
    with case(tmp_path, monkeypatch) as c:
        cloud_pictures.put("job-one", ["times-1"])
        c.leave(*commits)
        return c.land()


def refused(why, *commits):
    """A test that the patch of `commits` is refused with `why`."""
    def test(tmp_path, monkeypatch):
        said = landed(tmp_path, monkeypatch, *commits)
        assert said.startswith("REFUSED") and why in said, said
    return test


def test_an_ordinary_code_and_puzzle_patch_lands(tmp_path, monkeypatch):
    quote = " ".join(POST.split()[:12])
    said = landed(tmp_path, monkeypatch, ({"tools/x.py": "x = 2\n", "tests/test_x.py": "assert True\n"}, "Fix x"),
                  ({PUZZLE: puzzle(hint=f"The blog says: {quote}."), "tools/gone.py": "y = 1\n"}, "Annotate times-1"),
                  ({"tools/gone.py": None}, "Drop it"))
    assert said.startswith("PUSHED"), said
    assert git(tmp_path / "public.git", "log", "-3", "--format=%s", "master").split("\n") == ["Drop it", "Annotate times-1", "Fix x"]


test_a_picture = refused("a.png", ({"a.png": PNG},))
test_a_picture_taken_out_again = refused("a.png", ({"a.png": PNG},), ({"a.png": None},))
test_a_picture_under_another_name = refused("is no text", ({"tools/data/a.json": PNG},))
test_a_picture_that_ordinary_pushes_may_change = refused("icon-192.png", ({"icon-192.png": PNG + b"1"},))
test_a_picture_in_base64 = refused("base64", ({"tests/x.py": f"A = '{base64.b64encode(PNG).decode()}'\n"},))
test_a_picture_in_the_message = refused("the commit message", ({"tools/x.py": "x = 3\n"}, "See " + base64.b64encode(PNG).decode()))
test_the_text_of_a_post = refused("the blog post of times-1", ({PUZZLE: puzzle(hint=" ".join(POST.split()[40:80]))},))
test_the_text_of_a_post_as_a_clue = refused("the blog post of times-1", ({PUZZLE: puzzle(text=" ".join(POST.split()[40:80]))},))
test_the_text_of_a_post_taken_out_again = refused("the blog post", ({"a.txt": POST},), ({"a.txt": None},))
test_the_text_of_a_post_in_the_message = refused("the blog post", ({"tools/x.py": "x = 3\n"}, "As it says: " + POST))
test_a_post_in_many_quotes = refused("the blog post", ({"a.txt": "\n and then ".join(
    " ".join(POST.split()[n:n + 20]) for n in range(0, 400, 20))},))
test_the_private_name = refused("names the private repository", ({"docs/x.md": "in Hidden-Pages\n"},))
test_a_workflow = refused("home alone", ({".github/w.yml": "on: pull_request\n"},))
test_a_workflow_deleted = refused("home alone", ({".github/w.yml": None},))
test_the_check_itself = refused("home alone", ({"tools/picture_guard.py": "\n"},))
test_the_check_s_test = refused("home alone", ({"tests/test_cloud_patch.py": "\n"},))
test_git_attributes = refused("home alone", ({"tools/.gitattributes": "* filter=x\n"},))


def test_a_name_in_the_author(tmp_path, monkeypatch):
    env = {**os.environ, "GIT_AUTHOR_NAME": "hidden-pages bot"}
    with case(tmp_path, monkeypatch) as c:
        cloud_pictures.put("job-one", ["times-1"])
        work = tmp_path / "work"
        git(tmp_path, "clone", "-q", str(c.public), "work")
        commit(work, {"tools/x.py": "x = 3\n"}, env=env)
        c.leave_patch(git(work, "format-patch", "--stdout", "origin/master..HEAD") + "\n")
        assert "names the private repository" in c.land()


def test_links_submodules_and_paths_outside(tmp_path, monkeypatch):
    with case(tmp_path, monkeypatch) as c:
        cloud_pictures.put("job-one", ["times-1"])
        work = tmp_path / "work"
        git(tmp_path, "clone", "-q", str(c.public), "work")
        base = git(work, "rev-parse", "HEAD")
        (work / "link").symlink_to("/etc/hostname")
        git(work, "add", "link")
        git(work, "commit", "-qm", "Link")
        c.leave_patch(git(work, "format-patch", "--stdout", "origin/master..HEAD") + "\n")
        assert "a link or a submodule" in c.land()
        git(work, "reset", "-q", "--hard", base)
        git(work, "update-index", "--add", "--cacheinfo", f"160000,{base},sub")
        git(work, "commit", "-qm", "Submodule")
        c.leave_patch(git(work, "format-patch", "--stdout", "origin/master..HEAD") + "\n")
        assert c.land().startswith("REFUSED")
        git(work, "reset", "-q", "--hard", base)
        commit(work, {"xx/out.txt": "out\n"})
        c.leave_patch(git(work, "format-patch", "--stdout", "origin/master..HEAD").replace("xx/out.txt", "../out.txt") + "\n")
        assert c.land().startswith("REFUSED")
        assert not (tmp_path / "out.txt").exists()


def test_a_check_that_cannot_be_made_refuses(tmp_path, monkeypatch):
    with case(tmp_path, monkeypatch) as c:
        assert "no such code job" in c.land()
        cloud_pictures.put("job-one", ["times-1"])
        assert "left no change.patch" in c.land()
        c.leave(({"tools/x.py": "x = 2\n"},))
        text, c.posts["times-1"] = c.posts["times-1"], ""   # known, and not to be read
        assert "cannot be read" in c.land()
        c.posts.clear()   # sent, and not known now
        assert "cannot be read" in c.land()
        c.posts["times-1"] = text
        (tmp_path / "blog" / "posts").rmdir()
        assert "cannot be read" in c.land()
        (tmp_path / "blog" / "posts").mkdir()
        assert c.land(push=False) == "it may be pushed"
        c.private.rename(tmp_path / "away")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            assert cloud_patch.main(["land", "job-one", str(c.tree)]) == 1
        assert said.getvalue() == "REFUSED the check could not be made: OSError\n"
        (tmp_path / "away").rename(c.private)
        assert c.land().startswith("PUSHED")


def test_the_script_s_own_tree_is_not_used():
    try:
        with cloud_patch.clean(str(ROOT)):
            raise AssertionError("it was used")
    except cloud_patch.Refused:
        pass


def test_the_brief_names_no_private_repository():
    said = cloud_patch.BRIEF.format(job="job-one")
    assert "jobs/job-one/" in said and "{" not in said and cloud_patch.PATCH in said and cloud_patch.TESTS in said


def test_a_code_job_and_the_batches_share_the_repository(tmp_path, monkeypatch):
    with case(tmp_path, monkeypatch) as c:
        c.lent = ["times-5"]
        cloud_pictures.sync()
        cloud_pictures.put("job-one", ["times-1"])
        mine = ["jobs/job-one/pictures/times-1.png", "jobs/job-one/posts/times-1.json"]
        assert c.held() == [*mine, "pictures/times-5.png"]
        late = c.session()
        c.lent = ["times-6"]
        cloud_pictures.sync()   # a batch's, after the job was sent
        assert c.held() == [*mine, "pictures/times-6.png"]
        # The session pushes its report from a clone made before that.
        commit(late, {"jobs/job-one/change.patch": "p", "jobs/job-one/tests.txt": "t"}, "The report\n\nCloud-Report: 1")
        git(late, "pull", "-q", "--rebase")
        git(late, "push", "-q", "origin", "HEAD:master")
        c.lent = ["times-7"]
        cloud_pictures.sync()
        assert "jobs/job-one/change.patch" in c.held() and "pictures/times-7.png" in c.held()
        assert "Cloud-Report: 1" in git(c.private, "log", "--format=%B", "master")
        cloud_pictures.put("job-two", ["times-2"])
        cloud_pictures.end("job-one")
        assert c.held() == ["jobs/job-two/pictures/times-2.png", "pictures/times-7.png"], c.held()
        cloud_pictures.end("job-two")
        assert c.held() == ["pictures/times-7.png"]
        assert git(c.private, "rev-list", "--count", "master") == "1", "what they were sent is still in the history"
        c.lent = []
        cloud_pictures.sync()
        assert c.held() == [] and git(c.private, "rev-list", "--count", "master") == "1"


def test_a_push_that_a_session_beats_is_made_again(tmp_path, monkeypatch):
    with case(tmp_path, monkeypatch) as c:
        cloud_pictures.put("job-one", ["times-1"])
        asked, here = cloud_pictures.must_be_private, c.session()

        def beaten(name):
            asked(name)
            monkeypatch.setattr(cloud_pictures, "must_be_private", asked)
            commit(here, {"jobs/job-one/tests.txt": "t"})
            git(here, "push", "-q", "origin", "HEAD:master")
        monkeypatch.setattr(cloud_pictures, "must_be_private", beaten)
        c.lent = ["times-5"]
        cloud_pictures.sync()
        assert {"jobs/job-one/tests.txt", "pictures/times-5.png"} <= set(c.held())


def test_nothing_is_sent_to_a_repository_that_is_not_private(tmp_path, monkeypatch):
    with case(tmp_path, monkeypatch) as c:
        cloud_pictures.put("job-one", ["times-1"])
        at = git(c.private, "rev-parse", "master")
        c.answer["private"] = False
        for act in (lambda: cloud_pictures.put("job-two", ["times-2"]), lambda: cloud_pictures.end("job-one")):
            try:
                act()
                raise AssertionError("it was pushed")
            except cloud_pictures.NotPrivate:
                pass
        assert git(c.private, "rev-parse", "master") == at and list(cloud_pictures.jobs()) == ["job-one"]


def test_what_is_banned():
    text = base64.b64encode(bytes(range(256)) * 9).decode()
    for name, data in (("a.jpg", b"text"), ("a.txt", PNG), ("a.txt", b"caf\xe9"), ("a.txt", b"a\0b"), ("a.txt", text.encode()),
                       ("a.txt", "\n".join(text[n:n + 76] for n in range(0, len(text), 76)).encode()),
                       ("a.py", repr(bytes(range(128, 256)) * 3).encode()), ("a.py", str(list(PNG)).encode())):
        assert picture_guard.banned(name, data), (name, data[:40])
        assert not picture_guard.banned("a.txt", data, data) or name == "a.jpg" or data in (PNG, b"caf\xe9", b"a\0b"), data[:40]
    ids = [f"FinancialTimes1976UKEnglish/1976-08-{d:02}_{27000 + d}" for d in range(1, 90)]   # a ledger of scans
    assert not picture_guard.banned("a.json", json.dumps(ids).encode())
    pieces = [text[n:n + 50] for n in range(0, len(text), 50)]   # the same length of base64, in short pieces
    assert picture_guard.banned("a.json", json.dumps({p: n for n, p in enumerate(pieces)}).encode())
    for path in ("tools/cloud_patch.py", "tests/test_cloud_patch.py", "index.html"):
        assert not picture_guard.banned(path, (ROOT / path).read_bytes()), path


def test_numbers_in_a_row():
    """Every number a byte can be written as is caught in a long list, and a short list of any is let by at once."""
    for n in (*map(str, range(256)), "00", "07", "000", "007", "042"):
        assert picture_guard.NUMBERS.fullmatch(f"{n}, ".encode() * 1500), n
    for n in ("256", "260", "300", "999", "1000"):
        assert not picture_guard.NUMBERS.search(f"{n}, ".encode() * 1500), n
    for n in range(10, 20):
        assert not picture_guard.banned("a.json", (f"{n}, " * 1499 + "x").encode()), n


def test_numbers_read_one_way_find_what_they_did_read_two():
    """The list of numbers once took "10" as one number or as a 1 and a 0, which never ended on a long list. Cut down to a short list, the
    whole expression finds the same spans in every string as it did then, numbers standing together with nothing between them included."""
    now = picture_guard.NUMBERS.pattern
    number = now[now.index(b"(?:25"):now.index(b"[\\s,]+")]
    then = now.replace(number, rb"(?:25[0-5]|2[0-4]\d|[01]?\d?\d)")
    assert then != now and b"{1500,}" in now
    for least in (1, 2, 3):
        new, old = (re.compile(p.replace(b"{1500,}", b"{%d,}" % least)) for p in (now, then))
        for letters, longest in ((b"01259, ", 5), (b"15,", 9)):
            for size in range(longest + 1):
                for s in map(bytes, itertools.product(letters, repeat=size)):
                    assert [m.span() for m in new.finditer(s)] == [m.span() for m in old.finditer(s)], (least, s)


if __name__ == "__main__":
    _calls.run(globals())
