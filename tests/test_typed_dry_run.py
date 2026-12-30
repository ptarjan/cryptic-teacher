"""typed_dry_run: only typed text goes on the public branch, no page passes unsaid on a check its runner lacks, and the
branch is gone afterwards. The runner's half is tried whole by .github/workflows/typed-dry-run.yml on its sample."""
import _path  # puts tools/ on sys.path

import argparse
import hashlib
import io
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _typed_sample as sample
import cache_sync
import downloads
import file_typed_pages as typed
import gitio
import saved_scans
import typed_dry_run as dry

PUZZLE = {"id": "listener-9001", "number": 9001, "title": "Bars", "setter": "Ann", "date": "1950-01-05",
          "preamble": "Two lights are to be entered backwards.", "bars": ["...", "...", "..."], "source": {"url": "u"},
          "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3,
                       "clue": {"text": "A pet \u2014 say", "enumeration": "3"}},
                      {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 3,
                       "clue": {"text": "Motor (it's old)", "enumeration": "3"}}]}


def raised(what, *args, **kw):
    try:
        what(*args, **kw)
    except SystemExit as e:
        return str(e)
    return None


def test_only_typed_files_may_go():
    with tempfile.TemporaryDirectory() as tmp:
        folder, at = Path(tmp), Path(tmp) / "one"
        sample.lay(PUZZLE, folder)
        (at / "listener-9001.blank").write_text("5A 12D\n")
        (at / "listener-9002.txt").write_text("A 1 {?} pet (3)\nD 2\nCUT below\nA 12R. Subversion (4)\n")
        (at / "listener-9002.loose").write_text("- [b] the clue (6)\n= a line of verse\n# Sixes\n- another (6)\n")
        (at / "listener-9002.parts").write_text("part 0 1 5 5 Fore | names\npart 6 1 5 5 Aft | nothing | open bars\npaper white\nclues shared\nunclued A Fore\n")
        (at / "listener-9002.numbers").write_text("Fore 0 0\nA 1 0\na 1 0\n12 3 4\n")
        (at / "telegraph-7.grid").write_text(".#.\n...\n.#.\n")
        assert dry.faults_of(folder) == []
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        for name, data in {
                "listener-9001.png": png, "listener-9003.txt": png, "page.jpg": b"\xff\xd8\xff", "listener-9003.html": b"A 1 a (3)",
                "listener-9004.txt": b"ACROSS\n1 A pet, say (3)\n", "listener-9005.txt": b"A 1 <p>CAT</p> pet (3)\n",
                "listener-9006.note.txt": b"The puzzle this week was hard, and I liked 3 down.\n",
                "listener-9007.note.txt": b"preamble: see https://example.com/post\n", "listener-9008.json": b"{}",
                "listener-9012.parts": b"part of the page\n",
                "listener-9009.grid": b"abc\n", "listener-9010.numbers": b"1 a pet\n", "listener-9011.loose": b"a line of the page\n",
                "listener-9012.txt": b"A 1 " + b"a pet " * 400 + b"(3)\n", "listener-9013.txt": b"A 1 a pet (3)\n" * 6000}.items():
            (at / name).write_bytes(data)
            assert len(faults := dry.faults_of(folder)) == 1 and name in faults[0], (name, faults)
            (at / name).unlink()
        (at / "listener-9014.txt").symlink_to(at / "listener-9002.txt")
        assert len(dry.faults_of(folder)) == 1
    assert dry.told_faults({"listener-1": {"rows": ["..."], "misprint": {"looked": "two readers"}}}) is None
    assert dry.told_faults({"listener-1": {"solution": {"page": "word " * 200}}}) and dry.told_faults({"a": ["<div>x</div>"]})


class Shelf:
    """gale_listener's store of a scratch home: No 9001 read off a saved page, no other known."""
    FETCHED, TIMES = "Fetched", Path("Times") / "Fetched"

    def __init__(self, tmp):
        self.STORE, self.SAVED = tmp, tmp
        (tmp / "9001.pdf").write_bytes(b"a scan")
        (tmp / "listener-9001.json").write_text(json.dumps({**sample.fact(PUZZLE)["reading"], "preamble": "SECRET preamble",
                                                            "verdict": {"words": "SECRET"}, "alternatives": ["SECRET"],
                                                            "clues": {"1-across": {"text": "SECRET words", "enumeration": "3"}}}))

    def load_ledger(self, store, numbers):
        return {"a": {"file": "9001.pdf", "number": 9001}} if numbers == {9001} else {}

    def index(self, **how):
        return []


def packed(tmp, **how):
    args = argparse.Namespace(**{**dict(readings=tmp / "typed", labels=None, looks=None, numbers=None, told=None, series=None,
                                        one_reader=False, replace=False), **how})
    into = tmp / "branch"
    into.mkdir()
    (tmp / "store").mkdir()
    with mock.patch.dict("sys.modules", gale_listener=Shelf(tmp / "store")), mock.patch.object(dry, "deleted_before", lambda *a: False), \
            mock.patch("file_held_copies.filed_ids", lambda root, only: {"telegraph-8"} & only):
        return into, dry.pack(args, into)


def test_the_branch_has_the_typed_files_and_plain_facts_alone():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sample.lay(PUZZLE, tmp / "typed")
        sample.lay({**PUZZLE, "id": "listener-9003", "number": 9003}, tmp / "typed")
        for stem in ("telegraph-7", "telegraph-8"):
            (tmp / "typed" / "one" / f"{stem}.txt").write_text("A 1 A pet (3)\n")
        into, rows = packed(tmp)
        assert sorted(p.relative_to(into).as_posix() for p in into.rglob("*") if p.is_file()) == ["facts.json"] + sorted(
            f"readings/{r}/listener-9001{end}" for r in ("one", "two") for end in (".grid", ".note.txt", ".numbers", ".txt"))
        said = (into / "facts.json").read_text()
        assert "SECRET" not in said and "1950-01-05" in said
        assert json.loads(said)["pages"]["listener-9001"]["unchecked"] == [dry.OWN_READING, dry.PICTURE]
        got = {r["id"]: r["result"] for r in rows}
        assert got["telegraph-8"] == "already filed" and got["telegraph-7"].startswith("not judged on Actions: ")
        assert got["listener-9003"].startswith("gate: no stored reading") and set(got) == {"telegraph-7", "telegraph-8", "listener-9003"}


def test_a_listener_scan_not_on_this_machine_is_fetched_as_the_filer_fetches_it():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shelf = Shelf(tmp)
        (tmp / "9001.pdf").unlink()
        with mock.patch.object(downloads, "GALE_CROSSWORDS", tmp / "crosswords"), \
                mock.patch.object(saved_scans.Scans.__init__, "__defaults__", (lambda names: {n: b"a scan" for n in names if n == "Listener/9001.pdf"},)):
            shelf.SAVED = tmp / "Listener"
            ledger = {hashlib.sha256(b"a scan").hexdigest(): {"file": "9001.pdf", "number": 9001}}
            shelf.load_ledger = lambda store, numbers: ledger
            kept, unchecked = dry.listener_facts(9001, shelf, lambda: [])
        assert kept["date"] and dry.PICTURE in unchecked


def test_a_picture_in_the_folder_stops_it_all():
    with tempfile.TemporaryDirectory() as tmp:
        sample.lay(PUZZLE, Path(tmp) / "typed")
        (Path(tmp) / "typed" / "two" / "listener-9001.png").write_bytes(b"\x89PNG")
        try:
            packed(Path(tmp))
        except SystemExit as e:
            assert "nothing was pushed" in str(e) and "listener-9001.png" in str(e)
        else:
            raise AssertionError("a picture was let by")
        assert not list((Path(tmp) / "branch").iterdir())


def scratch_remote(tmp):
    def git(*args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout
    git("init", "-q", "--bare", str(tmp / "far"))
    git("init", "-q", str(tmp / "near"))
    near = ("-C", str(tmp / "near"))
    git(*near, "config", "user.name", "t")
    git(*near, "config", "user.email", "t@localhost")
    git(*near, "remote", "add", "origin", str(tmp / "far"))
    (tmp / "near" / "kept.txt").write_text("staged before")
    git(*near, "add", "kept.txt")
    return git, near


def test_the_branch_is_one_commit_of_those_files_and_is_deleted_whatever_happens():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        git, near = scratch_remote(tmp)
        sample.lay(PUZZLE, tmp / "branch" / "readings")
        far = ("-C", str(tmp / "far"))
        there = []

        def looked(branch):
            there.append((git(*far, "ls-tree", "-r", "--name-only", branch).split(), git(*far, "rev-list", "--count", branch).strip()))
            return "run"

        def broken(branch):
            looked(branch)
            raise SystemExit("no verdict")
        for wait, start, ends in ((looked, "", None), (broken, "", "no verdict"), (looked, "HTTP 500", "the workflow did not start: HTTP 500")):
            fetched, asked = [], []
            with mock.patch.object(dry, "REPO", tmp / "near"), mock.patch.object(dry, "wait_for", wait), \
                    mock.patch.object(dry, "fetch", lambda run, got: fetched.append(run)), \
                    mock.patch.object(gitio, "start_workflow", lambda name, cwd, **inputs: asked.append((name, inputs)) or start):
                assert raised(dry.send, tmp / "branch", "typed-dry/x-1", tmp / "got") == ends
            assert asked == [("typed-dry-run.yml", {"branch": "typed-dry/x-1"})] and fetched == ([] if ends else ["run"])
            assert git(*far, "for-each-ref") == "", "the branch is left"
        files = sorted(f"readings/{r}/listener-9001{end}" for r in ("one", "two") for end in (".grid", ".note.txt", ".numbers", ".txt"))
        assert there == [(files, "1")] * 2
        assert git(*near, "diff", "--cached", "--name-only", "--diff-filter=A").split() == ["kept.txt"], "the clone's own index moved"


def test_the_run_is_found_by_its_branch_and_its_artifact_unpacked():
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("verdicts.jsonl", '{"id": "listener-9001", "result": "files"}\n')
    runs = {"workflow_runs": [{"id": n, "status": "queued", "display_title": f"Typed dry run: typed-dry/x-{tail}"} for n, tail in ((1, 11), (2, 1))]}
    states = iter(["in_progress", "completed"])

    def gh(path, out=None, **how):
        if path.endswith("/zip"):
            return out.write(zipped.getvalue())
        if "/artifacts" in path:
            return json.dumps({"artifacts": [{"id": 5, "name": "typed-part-0", "expired": False}, {"id": 6, "name": "typed-verdicts", "expired": False}]})
        return json.dumps(runs if "/workflows/" in path else {"id": 2, "status": next(states), "conclusion": "success", "html_url": "u"})
    with mock.patch.object(cache_sync, "gh", gh), tempfile.TemporaryDirectory() as tmp:
        run = dry.wait_for("typed-dry/x-1", sleep=lambda s: None)
        assert run["id"] == 2 and run["status"] == "completed"
        dry.fetch(run, Path(tmp))
        assert (Path(tmp) / "verdicts.jsonl").exists()


def test_a_page_with_no_verdict_is_said_to_have_none():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "got" / "show").mkdir(parents=True)
        (tmp / "got" / "show" / "listener-9001.json").write_text("{}")
        (tmp / "got" / "verdicts.jsonl").write_text('{"id": "listener-9001", "result": "passes on Actions; not checked there: x"}\n')
        args = SimpleNamespace(out=tmp / "out.jsonl", show=tmp / "show")
        dry.bring(tmp / "got", args, [{"id": "telegraph-7", "result": "already filed"}], ["listener-9001", "listener-9002"])
        rows = {r["id"]: r["result"] for r in map(json.loads, args.out.read_text().splitlines())}
        assert list(rows) == ["listener-9001", "listener-9002", "telegraph-7"] and "no verdict" in rows["listener-9002"]
        assert [p.name for p in args.show.iterdir()] == ["listener-9001.json"]


def test_two_runners_pages_of_one_day_are_held_as_one_runs_are():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for part, pid, day in (("0", "listener-9001", "1950-01-05"), ("1", "listener-9002", "1950-01-05"), ("1", "listener-9003", "1950-01-12")):
            (tmp / "parts" / part / "show").mkdir(parents=True, exist_ok=True)
            (tmp / "parts" / part / "show" / f"{pid}.json").write_text("{}")
            with (tmp / "parts" / part / "verdicts.jsonl").open("a") as f:
                f.write(json.dumps({"id": pid, "series": "listener", "date": day, "result": "passes on Actions; not checked there: x"}) + "\n")
        dry.merge(tmp / "parts", tmp / "out")
        rows = {r["id"]: r["result"] for r in map(json.loads, (tmp / "out" / "verdicts.jsonl").read_text().splitlines())}
        assert rows["listener-9002"] == "date already filed as listener-9001"
        assert sorted(p.stem for p in (tmp / "out" / "show").iterdir()) == ["listener-9001", "listener-9003"]


def test_a_lone_runners_verdicts_lie_in_no_folder_of_their_own():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "parts" / "show").mkdir(parents=True)
        (tmp / "parts" / "show" / "listener-9001.json").write_text("{}")
        (tmp / "parts" / "verdicts.jsonl").write_text(json.dumps(
            {"id": "listener-9001", "series": "listener", "date": "1950-01-05", "result": "passes on Actions; not checked there: x"}) + "\n")
        dry.merge(tmp / "parts", tmp / "out")
        assert [json.loads(line)["id"] for line in (tmp / "out" / "verdicts.jsonl").read_text().splitlines()] == ["listener-9001"]
        assert [p.stem for p in (tmp / "out" / "show").iterdir()] == ["listener-9001"]


def test_the_pages_are_dealt_to_a_few_runners():
    for n in (1, 25, 26, 1000):
        dealt = dry.shards_of([f"listener-{k}" for k in range(n)])
        assert len(dealt) == min(dry.SHARDS, -(-n // dry.PAGES_A_SHARD)) and len({p for part in dealt for p in part}) == n


def test_a_run_away_from_home_files_nothing_and_tries_typed_grids_by_all_but_the_picture():
    with tempfile.TemporaryDirectory() as tmp, mock.patch("sys.stderr", io.StringIO()):
        assert raised(typed.main, ["--readings", tmp, "--out", f"{tmp}/o", "--away", f"{tmp}/a", "--file"]) == "2"
    import file_gale_listener as fgl
    rows, clues = ["...", "...", "..."], {"1-across": ("A pet", "3"), "1-down": ("Motor", "3")}
    ours = [typed.unseen_grid(rows)]
    got, why = typed.typed_listener_grids(fgl, ours, {"a": rows, "b": rows}, clues)
    assert not why and got[0]["fit"]["rows"] == rows
    assert "not two typed alike" in typed.typed_listener_grids(fgl, ours, {"a": rows, "b": ["r..", "...", "..."]}, clues)[1]
    assert "does not fit" in typed.typed_listener_grids(fgl, ours, {"a": rows, "b": rows}, {"1-across": ("A pet", "4")})[1]
    # at home a page our reader read no number of is held still
    assert "read no number" in typed.typed_listener_grids(fgl, [], {"a": rows, "b": rows}, clues)[1]


def test_a_sparse_checkout_pushes_every_typed_file():
    with tempfile.TemporaryDirectory() as tmp:
        repo, bare, folder = Path(tmp) / "repo", Path(tmp) / "bare", Path(tmp) / "typed"

        def git(*args, at=repo):
            return subprocess.run(["git", *args], cwd=at, check=True, capture_output=True, text=True).stdout.split()
        repo.mkdir()
        (folder / "one").mkdir(parents=True)
        (folder / "facts.json").write_text("{}\n")
        (folder / "one" / "listener-9001.txt").write_text("A 1 pet (3)\n")
        git("init", "-q", "--bare", str(bare))
        for args in (("init", "-q"), ("config", "user.name", "t"), ("config", "user.email", "t@example.com"),
                     ("remote", "add", "origin", str(bare)), ("sparse-checkout", "set", "tools")):
            git(*args)
        with mock.patch.object(dry, "REPO", repo):
            dry.push_branch(folder, "typed-dry/x")
        assert git("ls-tree", "-r", "--name-only", "typed-dry/x", at=bare) == ["facts.json", "one/listener-9001.txt"]


def test_the_workflow_is_asked_for_with_its_branch():
    asked = []
    with mock.patch.object(gitio, "gh", lambda args, **how: asked.append(args) or SimpleNamespace(returncode=0)):
        assert gitio.start_workflow("w.yml", ".") == "" and gitio.start_workflow("w.yml", ".", branch="typed-dry/x") == ""
    assert asked == [["workflow", "run", "w.yml", "--ref", "master"], ["workflow", "run", "w.yml", "--ref", "master", "--raw-field=branch=typed-dry/x"]]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
