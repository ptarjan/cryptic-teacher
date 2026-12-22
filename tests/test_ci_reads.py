"""tools/ci_reads.py and tools/ci_trace.py: a push runs every script it can change, and in doubt runs them all.

The quick run leaves scripts out, so each case here is one where leaving one out would hide a red."""
import gzip
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ci_reads as R
import ci_trace as T

WF = ROOT / ".github/workflows"
A, B, G, L, I, X = ("tests/test_a.py", "tests/test_b.sh", "tests/test_git.py", "tests/test_list.js",
                    "tests/test_index.js", "tests/test_names.sh")
TREE = {p: f"100644 {n:040x}" for n, p in enumerate(
    [A, B, G, L, I, X, "tools/one.py", "tools/two.py", "tools/build.py", "tools/ci_corpus_index.sh", "docs/x.md", "app.js"])}
ITEMS = [A, B, G, I, L, X]


def record(tree=TREE):
    at = {p: n for n, p in enumerate(sorted(tree))}

    def entry(*files, **more):
        return {"s": 1.0, "files": sorted(at[f] for f in files), "dirs": [], "names": False, "any": False, "index": False, **more}
    return {"version": R.VERSION, "commit": "c" * 40, "tree": dict(tree), "items": {
        A: entry(A, "tools/one.py"), B: entry(B, "tools/two.py"), G: entry(G, any=True), L: entry(L, dirs=["tools"]),
        I: entry(I, index=True), X: entry(X, names=True), R.INDEX: entry("tools/build.py", "tools/ci_corpus_index.sh")}}


def chosen(change=None, rec=None, named=None, items=ITEMS, late=()):
    tree = {**TREE, **(change or {})}
    tree = {p: b for p, b in tree.items() if b is not None}
    return set(R.select(rec or record(), tree, items, set(late), lambda names: {n: (named or {}).get(n, set()) for n in names}))


class Selection(unittest.TestCase):
    def test_nothing_changed_runs_nothing(self):
        self.assertEqual(chosen(), set())

    def test_a_changed_input_runs_its_readers_and_whoever_reads_git(self):
        self.assertEqual(chosen({"tools/one.py": "100644 new"}), {A, G})
        self.assertEqual(chosen({"tools/two.py": "100644 new"}), {B, G})

    def test_a_mode_change_is_a_change(self):
        self.assertIn(A, chosen({"tools/one.py": TREE["tools/one.py"].replace("100644", "100755")}))

    def test_the_script_itself_is_an_input(self):
        self.assertIn(B, chosen({B: "100644 new"}))
        rec = record()   # even when the watch did not name it
        rec["items"][B]["files"] = [0]
        self.assertIn(B, chosen({B: "100644 new"}, rec))

    def test_a_script_without_an_entry_always_runs(self):
        rec = record()
        del rec["items"][A]
        self.assertEqual(chosen(rec=rec), {A})
        self.assertEqual(chosen(items=[*ITEMS, "tests/test_new.py"]), {"tests/test_new.py"})

    def test_a_file_that_came_or_went_runs_who_lists_its_folder(self):
        self.assertEqual(chosen({"tools/three.py": "100644 new"}), {G, L, X})
        self.assertEqual(chosen({"docs/x.md": None}), {G, X})
        self.assertEqual(chosen({"tools/new/deep/f.py": "100644 new"}), {G, L, X}, "a new folder shows in its parent")

    def test_a_file_that_came_or_went_runs_who_read_its_name(self):
        self.assertIn(A, chosen({"docs/new.md": "100644 new"}, named={"docs/new.md": {"tools/one.py"}}))
        many = {f"docs/{n}.md": "100644 new" for n in range(R.MOST_MOVED + 1)}
        self.assertEqual(chosen(many), set(ITEMS), "too many to look each one up")

    def test_a_reader_of_the_index_reads_what_the_build_of_it_read(self):
        self.assertEqual(chosen({"tools/build.py": "100644 new"}), {G, I})
        self.assertEqual(chosen({"tools/build.py": "100644 new"}, late=[A]), {G, I, A})
        self.assertIsNone(R.index_stale(record(), TREE))
        self.assertTrue(R.index_stale(record(), {**TREE, "tools/build.py": "100644 new"}))
        rec = record()
        del rec["items"][R.INDEX]
        self.assertEqual(chosen(rec=rec), {I})
        self.assertTrue(R.index_stale(rec, TREE))

    def test_the_harness_runs_everything(self):
        for path in sorted(R.HARNESS):
            self.assertEqual(chosen({path: "100644 new"}), set(ITEMS), path)
            self.assertTrue((ROOT / path).exists(), path)

    def test_what_changed_since_the_record_runs_on_every_push_until_the_next(self):
        since = {A: "100644 edited", "tools/two.py": "100644 edited"}
        for push in ({}, {"docs/x.md": "100644 new"}, {"app.js": "100644 new"}):
            self.assertLessEqual({A, B}, chosen({**since, **push}))

    def test_an_old_record_loses_nothing(self):
        # Two pushes since it was made: what each of them changed still runs.
        self.assertEqual(chosen({"tools/one.py": "100644 p1", "tools/two.py": "100644 p2"}), {A, B, G})


class Records(unittest.TestCase):
    def loaded(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r"
            path.write_bytes(data)
            return R.load(path)

    def test_a_good_record_loads(self):
        self.assertEqual(self.loaded(gzip.compress(json.dumps(record()).encode())), record())

    def test_anything_else_is_refused(self):
        def broken(change):
            rec = record()
            change(rec)
            return json.dumps(rec).encode()
        whole = gzip.compress(json.dumps(record()).encode())
        for name, data in {
            "empty": b"", "not json": b"{", "cut short": whole[:-20], "a list": b"[]",
            "another version": broken(lambda r: r.update(version=99)), "no tree": broken(lambda r: r.update(tree={})),
            "no items": broken(lambda r: r.update(items={})), "no commit's items": broken(lambda r: r.pop("items")),
            "a path number out of range": broken(lambda r: r["items"][A].update(files=[999])),
            "a negative one": broken(lambda r: r["items"][A].update(files=[-1])),
            "an entry with no files": broken(lambda r: r["items"][A].update(files=[])),
            "an entry without a flag": broken(lambda r: r["items"][A].pop("any")),
        }.items():
            with self.subTest(name), self.assertRaises(R.Unreadable):
                self.loaded(data)
        with self.assertRaises(R.Unreadable):
            R.load("/nonexistent/reads.json.gz")

    def test_without_a_record_everything_runs(self):
        self.assertEqual(set(R.select(None, TREE, ITEMS)), set(ITEMS))


class Shards(unittest.TestCase):
    def test_the_shards_share_out_the_choice(self):
        rec = record()
        for n in range(60):
            rec["items"][f"tests/test_{n}.py"] = {**rec["items"][A], "s": n * 2.0, "index": n % 7 == 0}
        some = [i for i in rec["items"] if i != R.INDEX] + ["tests/test_unknown.py"]
        for count in (2, 3, 4):
            dealt = R.deal(dict.fromkeys(some, "x"), rec, {B}, {L}, count)
            self.assertEqual(dealt[0], ([], [L]))
            self.assertEqual(sorted(i for a, b in dealt for i in a + b), sorted(some))
            after = {i for _, b in dealt for i in b}
            self.assertEqual(after, {i for i in some if i in (B, L) or rec["items"].get(i, {}).get("index")})
        self.assertEqual([bool(a or b) for a, b in R.deal({A: "x"}, rec, set(), {L}, 4)], [False, True, False, False])

    def test_a_shard_that_cannot_share_runs_all_but_the_browsers(self):
        self.assertEqual(R.alone(R.deal({A: "x", L: "x", I: "x"}, record(), set(), {L}, 4), 2), ([A], [I]))
        self.assertEqual(R.alone(R.deal({A: "x", L: "x", I: "x"}, record(), set(), {L}, 4), 0), ([], [L]))


class Repository(unittest.TestCase):
    """The real workflows and a real git repository."""

    def test_the_workflows_ignore_what_the_full_run_does(self):
        def ignored(name):
            text = (WF / name).read_text(encoding="utf-8")
            return re.findall(r'^      - "([^"]+)"$', text[text.index("paths-ignore:"):text.index("\npermissions:")], re.M)
        self.assertTrue(ignored("tests.yml"))
        self.assertEqual(ignored("quick-tests.yml"), ignored("tests.yml"))

    def test_the_record_is_renewed_each_hour_and_whole_each_day(self):
        trace = (WF / "trace-reads.yml").read_text(encoding="utf-8")
        on = trace[trace.index("\non:\n"):trace.index("\npermissions:")]
        self.assertEqual(re.findall(r'- cron: "([^"]+)"', on), ["7 * * * *", "37 5 * * *"])
        self.assertNotRegex(on, r"(?m)^  (push|workflow_run|pull_request):")
        self.assertIn("(github.event.schedule == '37 5 * * *' || inputs.all) && '--all'", trace)
        self.assertRegex(trace, r"(?m)^concurrency:\n  group: trace-reads\n  cancel-in-progress: false$")

    def test_the_entry_points_are_the_ones_tests_yml_runs(self):
        body = (WF / "tests.yml").read_text(encoding="utf-8")
        loop = re.search(r"for t in (tests/\S.*?); do", body).group(1).split()
        self.assertEqual(loop, ["tests/test_*.sh", "tests/test_*.js", "tests/test_*.py", "tools/*_test.sh", "tools/*_test.js"])
        self.assertEqual(set(re.search(r'case "\$t" in (\S+)\) continue', body).group(1).split("|")), R.NOT_HERE)
        files = {str(p.relative_to(ROOT)) for g in loop for p in ROOT.glob(g)}
        self.assertEqual({f for f in files | {"tests/_slices.py", "tests/fast_tier.txt"} if R.ENTRY.fullmatch(f)}, files)

    def test_the_quick_run_cannot_be_taken_for_the_verdict(self):
        quick = (WF / "quick-tests.yml").read_text(encoding="utf-8")
        body = "\n".join(x for x in quick.splitlines() if not x.lstrip().startswith("#"))
        names = {re.search(r"^name: (.*)$", (WF / f).read_text(encoding="utf-8"), re.M).group(1)
                 for f in ("tests.yml", "fast-tests.yml", "pages.yml")}
        self.assertNotIn(re.search(r"^name: (.*)$", quick, re.M).group(1), names)
        self.assertNotRegex(body, r"tests-passed|fast-passed")
        self.assertNotIn("continue-on-error", body)
        for f in ("tests.yml", "fast-tests.yml", "pages.yml", "check.yml"):
            self.assertNotRegex((WF / f).read_text(encoding="utf-8"), r"quick-tests|trace-reads|workflow_run", f)

    def test_the_ignored_paths_select_nothing_and_the_rest_do(self):
        skip = R.ignored_paths((ROOT / R.WORKFLOW).read_text(encoding="utf-8"))
        for path in ("puzzles/times/2020/times-1.json", "puzzles/x.json", "tools/data/setter_error.json", "puzzles/a/b/c.blog"):
            self.assertTrue(skip(path), path)
        for path in ("puzzles/a/b.js", "tools/data/books.json", "tools/data/blog_disagree/a/b.json", "app-core.js"):
            self.assertFalse(skip(path), path)
        with self.assertRaises(ValueError):
            R.ignored_paths("on:\n  push:\n")

    def test_the_browser_tests_go_to_the_runner_with_a_browser(self):
        self.assertEqual(R.browsers('const CHROME = new Set(["tests/a.js", "tests/b.js"]);\n'), {"tests/a.js", "tests/b.js"})
        self.assertTrue(R.browsers((ROOT / "tools/ci_shards.js").read_text(encoding="utf-8")))
        with self.assertRaises(ValueError):
            R.browsers("const OTHER = 1;")
        self.assertIn("runs-on: ${{ matrix.shard == 0 && 'ubuntu-latest' || 'ubuntu-24.04-arm' }}", (WF / "quick-tests.yml").read_text(encoding="utf-8"))

    def test_slices_are_dealt_one_by_one(self):
        dealt = R.slices((ROOT / "tools/ci_shards.js").read_text(encoding="utf-8"))
        self.assertTrue(dealt)
        one, n = next(iter(dealt.items()))
        self.assertEqual(R.universe({one: "", "tests/test_og_tags.js": "", "tests/helper.py": ""}, dealt), [f"{one} {i}/{n}" for i in range(n)])
        with self.assertRaises(ValueError):
            R.slices("const OTHER = {};")

    def test_the_command_on_a_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            repo = tmp / "repo"

            def put(path, text):
                (repo / path).parent.mkdir(parents=True, exist_ok=True)
                (repo / path).write_text(text, encoding="utf-8")

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=repo,
                                      check=True, capture_output=True, text=True).stdout
            for path, text in {A: "import one", B: "true", "tools/one.py": "x = 1", "tools/ci_corpus_index.sh": "true",
                               R.WORKFLOW: (ROOT / R.WORKFLOW).read_text(encoding="utf-8"), "tests/needs_index.txt": "# none\n",
                               "tests/fast_tier.txt": f"{B}\n", "tools/ci_shards.js": 'const SLICED = {};\nconst CHROME = new Set(["tests/test_z.js"]);\n',
                               "puzzles/a/1/p.json": "{}"}.items():
                put(path, text)
            git("init", "-q")
            git("add", "-A")
            git("commit", "-qm", "one")
            tree = R.tree_of(root=repo)
            self.assertNotIn("puzzles/a/1/p.json", tree)
            at = {p: n for n, p in enumerate(sorted(tree))}
            flags = {"dirs": [], "names": False, "any": False, "index": False}
            rec = {"version": R.VERSION, "commit": git("rev-parse", "HEAD").strip(), "tree": tree, "items": {
                A: {"s": 2, "files": [at[A], at["tools/one.py"]], **flags}, B: {"s": 1, "files": [at[B]], **flags},
                R.INDEX: {"s": 1, "files": [at["tools/ci_corpus_index.sh"]], **flags}}}
            (tmp / "record").write_text(json.dumps(rec), encoding="utf-8")

            def pick(name="record"):
                got = []
                for shard in ("0", "1"):
                    subprocess.run([sys.executable, str(ROOT / "tools/ci_reads.py"), "pick", "--repo", str(repo), "--record", str(tmp / name),
                                    "--shard", shard, "--shards", "2", "--out", str(tmp / "out")], check=True, capture_output=True)
                    got += (tmp / "out/early").read_text().split("\n")[:-1] + (tmp / "out/late").read_text().split("\n")[:-1]
                return sorted(got)
            self.assertEqual(pick(), [])
            self.assertEqual(pick("missing"), [A, B])
            put("puzzles/a/1/p.json", "[]")
            put("tools/one.py", "x = 2")
            git("commit", "-qam", "two")
            self.assertEqual(pick(), [A])
            self.assertEqual((tmp / "out/unsure").read_text(), "")
            (tmp / "torn").write_bytes(b"\x1f\x8b nonsense")
            self.assertEqual(pick("torn"), [A, B])
            put("tests/test_c.js", "0")
            put("tools/two.py", "")
            git("add", "-A")
            git("commit", "-qm", "three")
            self.assertEqual(pick(), [A, "tests/test_c.js"])
            put("tests/test_b.sh", "import two")   # names tools/two.py, which the record has not
            git("commit", "-qam", "four")
            self.assertEqual(R.naming(["tools/two.py"], root=repo), {"tools/two.py": {B}})


class Trace(unittest.TestCase):
    """What the watch saw, turned into a script's entry."""

    repo = T.Git(TREE, {"d1": "tools", "d0": ""}, {"tests", "tools", "docs", "app.js", "puzzles"})

    def judge(self, files=(), dirs=(), python="", git=None, **more):
        return T.judge(set(files), set(dirs), python, git or {}, self.repo, **more)

    def test_files_and_compiled_modules(self):
        out = self.judge([("tools/one.py", 5), ("tools/__pycache__/two.cpython-312.pyc", 5), ("puzzles/a/1/p.json", 5)])
        self.assertEqual(out["files"], {"tools/one.py", "tools/two.py"})
        self.assertFalse(out["any"] or out["names"])

    def test_only_an_import_may_list_a_folder_unseen(self):
        root = T.ROOT
        self.assertEqual(self.judge(dirs=[("tools", 7)], python="P 7\n")["dirs"], set())
        self.assertEqual(self.judge(dirs=[("tools", 7)], python=f"P 7\nL 7 {root}/tools\nL 7 /tmp/x\n")["dirs"], {"tools"})
        self.assertEqual(self.judge(dirs=[("tools", 8)], python="P 7\n")["dirs"], {"tools"})
        self.assertEqual(self.judge(dirs=[("tools", 7)], python="P 7\nX 7\n")["dirs"], {"tools"}, "it became another program")

    def test_git_reads_count_unless_the_command_names_them(self):
        pack = (".git/objects/pack/p.pack", 9)
        self.assertTrue(self.judge([pack])["any"], "a reader that is not a known git command")
        self.assertTrue(self.judge([pack], git={9: ["git", "log", "-1"]})["any"])
        shown = self.judge([pack], git={9: ["git", "show", "HEAD:tools/one.py"]})
        self.assertEqual((shown["any"], shown["files"]), (False, {"tools/one.py"}))
        self.assertTrue(self.judge([(".git/index", 9)], git={9: ["git", "ls-files"]})["names"])
        self.assertFalse(self.judge([(".git/index", 9)], git={9: ["git", "status"]})["names"])

    def test_git_commands(self):
        nothing, unsure = (set(), set(), False, False, False), (set(), set(), True, True, False)
        tools, every = {p for p in TREE if p.startswith("tools/")}, set(TREE)

        def shows(files, *folders):
            return files, set(folders), not folders, False, False
        for argv, want in {
            "git -C x -c a=b rev-parse HEAD": nothing, "git status --porcelain": nothing, "git diff --quiet HEAD -- tools": nothing,
            "git merge-base --is-ancestor a b": nothing, "git diff HEAD~1": unsure, "git diff --cached": unsure,
            "git show HEAD:tools/one.py": ({"tools/one.py"}, set(), False, False, False), "git show HEAD": unsure, "git show HEAD:": unsure,
            "git show HEAD:one.py": unsure, "git show HEAD:./a": unsure, "git show -s HEAD": unsure, "git show -s --format=%ct HEAD": nothing, "git show --format=%ct HEAD": unsure, "git rev-parse HEAD^{tree}": unsure,
            "git cat-file -p HEAD:app.js": ({"app.js"}, set(), False, False, False), "git cat-file blob HEAD:puzzles/a.json": nothing,
            "git cat-file --batch": (set(), set(), False, False, True), "git cat-file --batch-check": unsure, "git cat-file -p abc": unsure,
            "git ls-files": (set(), set(), True, False, False), "git ls-files -s -z": shows(every), "git ls-files -sz": shows(every),
            "git ls-files --stage tools": shows(tools, "tools", "."), "git ls-files -s -- tools/*.py": shows({p for p in tools if p.endswith(".py")}, "tools", "."),
            "git ls-files -s -- *.js": shows({p for p in every if p.endswith(".js")}, "tests", "."), "git ls-files -s -- :(literal)puzzles/a": shows(set(), "puzzles/a", "puzzles"),
            "git ls-files -o --exclude-standard": nothing, "git check-attr merge -- x": nothing,
            "git ls-files -s -- one.py": unsure, "git ls-files -s :!tools": unsure,
            "git ls-files -- tools": (set(), {"tools", "."}, False, False, False),
            "git ls-tree -r -z HEAD": shows(every), "git ls-tree -r -z d1": shows(tools), "git ls-tree -r d9": unsure,
            "git ls-tree -r --name-only HEAD": (set(), set(), True, False, False),
            "git ls-tree -r --name-only HEAD -- puzzles/": (set(), {"puzzles", "."}, False, False, False),
            "git ls-tree -r HEAD tools": shows(tools, "tools", "."), "git ls-tree -r HEAD~1 tools": unsure,
            "git log": unsure, "git archive HEAD": unsure, "git upload-pack /x": unsure, "git unknown": unsure,
        }.items():
            self.assertEqual(self.repo.reads(argv.split()), want, argv)

    def test_objects_handed_to_git_are_looked_up(self):
        loose = (".git/objects/00/" + "0" * 37 + "6", 9)   # the blob of tools/one.py
        self.assertEqual(TREE["tools/one.py"], "100644 " + "0" * 39 + "6")
        batch = {9: ["git", "cat-file", "--batch"]}
        self.assertTrue(self.judge([loose], git=batch)["any"], "no log of the packs it read")
        told = self.judge([loose], git=batch, logged={9})
        self.assertEqual((told["files"], told["any"], told["names"]), ({"tools/one.py"}, False, False))


if __name__ == "__main__":
    unittest.main()
