"""tools/ci_scope.py: which pushes may skip the sharded suite, and how tests.yml wires that in."""
import json
import re
import unittest
from pathlib import Path

import _path  # puts tools/ on sys.path

import ci_scope as S

ROOT = Path(__file__).resolve().parent.parent
P = "puzzles/times/1954/times-7619.json"
BACKLOG = "tools/annotation_backlog.json"


def verdict(changes, old=None, new=None):
    return S.decide(changes, (lambda p: old), (lambda p: new))[0]


class Decide(unittest.TestCase):
    def test_puzzle_data_alone_is_fast(self):
        self.assertEqual(verdict([("A", P), ("M", "puzzles/cryptic/2020/cryptic-1.json")]), "fast")
        self.assertEqual(verdict([("M", "tools/data/shape_reannotate.json"), ("M", P)]), "fast")

    def test_anything_else_is_full(self):
        for path in ("tools/smoke_test.js", "app.js", ".github/workflows/tests.yml", "README.md",
                     "clues_only/book/x.json", "tools/data/other.json", "puzzles/times/index.json",
                     "puzzles/times/1954/times-7619.js"):
            self.assertEqual(verdict([("M", P), ("M", path)]), "full", path)

    def test_site_skips_only_what_the_build_never_reads(self):
        for path in ("tests/test_burn_log.py", "docs/APP.md", ".github/workflows/tests.yml"):
            self.assertEqual(S.decide([("M", P), ("M", path)], site=True)[0], "fast", path)
            self.assertEqual(verdict([("M", P), ("M", path)]), "full", path)
        for path in (".github/workflows/pages.yml", ".github/actions/setup/action.yml", "app.js",
                     "tools/build_seo_pages.py", "README.md"):
            self.assertEqual(S.decide([("M", P), ("M", path)], site=True)[0], "full", path)
        self.assertEqual(S.decide([("D", P), ("M", "tests/x.py")], site=True)[0], "full")

    def test_code_ok_names_tools_modules_and_nothing_else(self):
        code = lambda changes: S.decide(changes, site=True, code_ok=True)
        self.assertEqual(code([("M", P), ("M", "tools/fix_shape_notes.py")]), ("code", "tools/fix_shape_notes.py"))
        self.assertEqual(code([("M", P), ("A", "tools/new.py"), ("M", "tests/x.py")])[0], "code")
        self.assertEqual(code([("M", P)])[0], "fast")
        # Any file under tools/ is code: the stores' own keys say whether it moved them.
        for path in ("tools/data/other.json", "tools/sub/x.py", "tools/data/blog_answers.json"):
            self.assertEqual(code([("M", P), ("M", path)]), ("code", path), path)
        self.assertEqual(code([("M", P), ("D", "tools/data/keys.json")]), ("code", "tools/data/keys.json"))
        # Other workflows are inert for the site; pages.yml and the actions are not.
        self.assertEqual(code([("M", P), ("M", ".github/workflows/daily-units.yml")])[0], "fast")
        self.assertEqual(S.decide([("M", P), ("M", ".github/workflows/daily-units.yml")], site=True)[0], "fast")
        self.assertEqual(verdict([("M", P), ("M", ".github/workflows/daily-units.yml")]), "full")
        self.assertEqual(code([("M", P), ("M", ".github/actions/setup/action.yml")])[0], "full")
        for path in ("README.md", "puzzles/times/index.json", ".gitignore"):
            self.assertEqual(code([("M", P), ("M", path)])[0], "full", path)
        self.assertEqual(code([("D", P), ("M", "tools/x.py")])[0], "full")
        for path in ("web/shared.css", "web/app/state.js", "index.html", "sync/merge.js", "tools/make_og.sh", ".github/workflows/pages.yml"):
            self.assertEqual(code([("M", P), ("M", path)]), ("code", path), path)
        # Without it a module is full, as before.
        self.assertEqual(S.decide([("M", P), ("M", "tools/x.py")], site=True)[0], "full")

    def test_a_puzzle_deleted_or_renamed_is_full(self):
        self.assertEqual(verdict([("D", P)]), "full")
        self.assertEqual(verdict([("R", P)]), "full")

    def test_backlog_only_when_it_tightens_a_changed_puzzle(self):
        old = json.dumps({"a": {"times-7619": 3, "x-1": 1}})
        tighter = json.dumps({"a": {"times-7619": 2, "x-1": 1}})
        self.assertEqual(verdict([("M", P), ("M", BACKLOG)], old, tighter), "fast")
        self.assertEqual(verdict([("M", BACKLOG)], old, tighter), "full")  # nobody re-checked it
        raised = json.dumps({"a": {"times-7619": 4, "x-1": 1}})
        self.assertEqual(verdict([("M", P), ("M", BACKLOG)], old, raised), "full")
        self.assertEqual(verdict([("M", P), ("M", BACKLOG)], old, "not json"), "full")
        self.assertEqual(verdict([("M", P), ("A", BACKLOG)], old, tighter), "full")

    def test_entry_table_rows_only_for_a_changed_puzzle_and_never_removed(self):
        table = "tools/data/blog_disagree/times-07.json"
        old = json.dumps({"times-7619/1-across": ["type", "x"], "x-1/2-down": ["type", "y"]})
        added = json.dumps({"times-7619/1-across": ["type", "x"], "x-1/2-down": ["type", "y"], "times-7619/3-down": ["definition", "z"]})
        self.assertEqual(verdict([("M", P), ("M", table)], old, added), "fast")
        self.assertEqual(verdict([("M", table)], old, added), "full")  # nobody re-checked times-7619
        dropped = json.dumps({"times-7619/1-across": ["type", "x"]})
        self.assertEqual(verdict([("M", P), ("M", table)], old, dropped), "full")
        self.assertEqual(verdict([("M", P), ("M", table)], old, "not json"), "full")

    def test_files_lists_only_added_and_modified_puzzles(self):
        got = S.puzzle_files([("A", P), ("M", "tools/x.py"), ("D", "puzzles/a/1/a-1.json"), ("M", "puzzles/a/1/a-2.json")])
        self.assertEqual(got, ["puzzles/a/1/a-2.json", P])

    def test_more_puzzles_than_the_fast_path_checks_is_full(self):
        many = [("M", f"puzzles/times/1954/times-{n}.json") for n in range(S.MAX_FILES + 1)]
        self.assertEqual(S.decide(many)[0], "full")
        self.assertEqual(S.decide(many[:-1])[0], "fast")


class Wiring(unittest.TestCase):
    """The workflow and the smoke cache agree with this module."""

    def setUp(self):
        self.text = "\n".join(l for l in (ROOT / ".github/workflows/tests.yml").read_text().splitlines()
                              if not l.lstrip().startswith("#"))

    def job(self, name):
        m = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  [\w-]+:\n|\Z)", self.text, re.M | re.S)
        self.assertTrue(m, f"tests.yml has a {name} job")
        return m.group(1)

    def test_burn_paths_are_the_same_in_check_and_tests(self):
        raw = (ROOT / ".github/workflows/tests.yml").read_text()
        chk = (ROOT / ".github/workflows/check.yml").read_text()

        def listed(t, key):
            return re.findall(r'^      - "([^"]+)"$', t[t.index(key) :], re.MULTILINE)

        ignored = listed(raw, "paths-ignore:")[:len(listed(chk, "paths:"))]
        self.assertEqual(ignored, listed(chk, "paths:"))
        data = {"puzzles/**/*.json", "puzzles/**/*.blog", *S.validate_scope.ENTRY_TABLES, *S.validate_scope.ENTRY_SHARD_GLOBS, *S.QUEUE_STATE,
                S.validate_scope.BACKLOG, *S.DERIVED_DATA}
        self.assertEqual(set(ignored), data)

    def test_full_suite_has_no_scope_job_and_one_static_matrix(self):
        self.assertNotIn("needs.scope", self.text)
        for name in ("generated", "smoke", "pages", "test", "tests-passed"):
            self.job(name)
        # The matrix literal is the one place the shard count lives (each job
        # reads it back as strategy.job-total): a static list 0..n-1, every
        # shard started at once.
        test = self.job("test")
        m = re.search(r"^\s+shard: \[([\d, ]+)\]$", test, re.M)
        self.assertTrue(m, "the test job's matrix is a literal list of shard numbers")
        shards = [int(x) for x in m.group(1).split(",")]
        self.assertEqual(shards, list(range(len(shards))))
        self.assertNotIn("max-parallel", test)

    #: Each verdict job, by its workflow: it asks for the run's other jobs in its last step.
    VERDICTS = {"tests.yml": "tests-passed", "fast-tests.yml": "fast-passed"}

    def verdict_step(self, name):
        import yaml
        text = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
        return yaml.safe_load(text)["jobs"][self.VERDICTS[name]]["steps"][-1]

    def verdict(self, *answers, name="tests.yml"):
        """The verdict step run on GitHub's list of the run's jobs as `answers` give it, one a time it asks and the last
        for good (None: GitHub does not answer): (exit status, times asked)."""
        import json
        import os
        import subprocess
        import tempfile
        step = self.verdict_step(name)
        with tempfile.TemporaryDirectory() as tmp:
            at = Path(tmp)
            for i, jobs in enumerate(answers):
                (at / str(i)).write_text("" if jobs is None else json.dumps({"jobs": jobs}))
            (at / "gh").write_text(
                '#!/bin/bash\nn=$(cat "$AT/asked" 2>/dev/null || echo 0); echo $((n + 1)) > "$AT/asked"\n'
                '[ "$n" -lt "$LAST" ] || n=$LAST\n[ -s "$AT/$n" ] || exit 1\n'
                'while [ "$1" != --jq ]; do shift; done\njq -r "$2" "$AT/$n"\n')
            (at / "sleep").write_text("#!/bin/bash\n")
            for name in ("gh", "sleep"):
                (at / name).chmod(0o755)
            env = {"PATH": f"{at}:{os.environ['PATH']}", "AT": tmp, "LAST": str(len(answers) - 1),
                   "JOBS": str(step["env"]["JOBS"]), "ME": step["env"]["ME"], "GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "1"}
            done = subprocess.run(["bash", "-e", "-c", step["run"]], env=env, capture_output=True, text=True, timeout=60)
            return done.returncode, int((at / "asked").read_text())

    def test_the_verdict_waits_for_every_job_and_is_red_unless_all_succeeded(self):
        for name, job in self.VERDICTS.items():
            with self.subTest(name):
                self.waits_for_all(name, job)

    def waits_for_all(self, name, job):
        env = self.verdict_step(name)["env"]
        self.assertEqual(env["ME"], job)
        count = env["JOBS"]

        def jobs(last="success", status="completed", attempt=1):
            return [{"name": f"job {i}", "status": "completed", "conclusion": "success", "run_attempt": 1}
                    for i in range(count - 1)] + [{"name": "job z", "status": status, "conclusion": last, "run_attempt": attempt}]

        def verdict(*answers):
            return self.verdict(*answers, name=name)

        me = [{"name": job, "status": "in_progress", "conclusion": None, "run_attempt": 1}]
        self.assertEqual(verdict(jobs() + me), (0, 1))
        for bad in ("failure", "cancelled", "skipped", "timed_out"):
            self.assertEqual(verdict(jobs(bad) + me), (1, 1), bad)
        # Still running, not listed yet, or no answer: asked again, and the end decides.
        for wait in (jobs(None, "in_progress"), jobs(None, "queued"), jobs()[:-1], None):
            self.assertEqual(verdict(wait, jobs()), (0, 2))
            self.assertEqual(verdict(wait, wait, jobs("failure")), (1, 3))
        # A job whose checks have all passed and that has only its saves to make is green, and is not waited for; one that
        # has ended is what GitHub says it is, whatever its steps were.
        def saving(conclusion, step="Checks passed", **more):
            return [{**j, "steps": [{"name": step, "conclusion": conclusion}]} for j in jobs(**more)[-1:]]
        busy = {"last": None, "status": "in_progress"}
        self.assertEqual(verdict(jobs()[:-1] + saving("success", **busy)), (0, 1))
        for wait in (saving(None, **busy), saving("skipped", **busy), saving("success", "Run the smoke test", **busy)):
            self.assertEqual(verdict(jobs()[:-1] + wait, jobs("failure")), (1, 2))
        self.assertEqual(verdict(jobs()[:-1] + saving("success", last="failure")), (1, 1))
        # A job run again counts by its newest attempt.
        self.assertEqual(verdict(jobs("failure") + jobs(attempt=2)[-1:]), (0, 1))
        self.assertEqual(verdict(jobs() + jobs("failure", attempt=2)[-1:]), (1, 1))

    def test_nothing_but_saves_comes_after_checks_passed(self):
        # The verdict takes the step for the job's own: it runs only when all before it succeeded, and what follows checks nothing.
        import yaml
        jobs = {}
        for name in self.VERDICTS:
            jobs.update(yaml.safe_load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))["jobs"])
        marked = {}
        for name, job in jobs.items():
            names = [s.get("name") for s in job["steps"]]
            if "Checks passed" in names:
                self.assertEqual(names.count("Checks passed"), 1, name)
                marked[name] = names.index("Checks passed")
        self.assertEqual(set(marked), {"smoke", "pages", "test", "fast"})
        for name, at in marked.items():
            steps = jobs[name]["steps"]
            self.assertEqual(set(steps[at]), {"name", "shell", "run"}, name)
            for step in steps[:at]:
                if step.get("id") != "stream":
                    self.assertNotIn("continue-on-error", step, name)
            for step in steps[at + 1:]:
                self.assertTrue(step.get("name") == "Say what this shard has to save"
                                or step["uses"].startswith(("actions/cache/save@", "actions/upload-artifact@")), (name, step))

    def test_the_verdict_jobs_run_the_last_two_fast_shards(self):
        # Each runs a share of the scripts, so the shards they name must be the two the matrix leaves out.
        import yaml
        jobs = yaml.safe_load((ROOT / ".github/workflows/fast-tests.yml").read_text(encoding="utf-8"))["jobs"]
        self.assertEqual(set(jobs), {"fast", "fast-passed"})
        others = jobs["fast"]["strategy"]["matrix"]["shard"]
        self.assertEqual(others, list(range(len(others))))
        count = len(others) + 2
        self.assertEqual(jobs["fast-passed"]["env"], {"SHARD": count - 2, "SHARDS": count})
        self.assertEqual(jobs["fast"]["env"]["SHARDS"], count)
        both = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8"))
        full = both["jobs"]["tests-passed"]
        self.assertEqual(full["env"], {"SHARD": count - 1, "SHARDS": count})
        self.assertEqual(self.verdict_step("fast-tests.yml")["env"]["JOBS"], len(others))
        # What makes the tree and runs the scripts is the same in both, and nothing lets a red script by.
        named = lambda job: {s.get("name"): s for s in jobs[job]["steps"]}
        for step in ("Check out all but the puzzles", "Run this shard's scripts side by side"):
            self.assertEqual(named("fast")[step], named("fast-passed")[step])
            self.assertNotIn("continue-on-error", named("fast")[step])
        # tests.yml's: the same steps, on a tree cleared of the index, run and red whatever went before.
        names = [s.get("name") for s in full["steps"]]
        steps = dict(zip(names, full["steps"]))
        order = ["Build the index the other jobs take", "Clear the index and its puzzles away", "Have the puzzles the scripts name",
                 "Run this shard's scripts side by side", "Wait for the other jobs and report what they concluded"]
        self.assertEqual(sorted(order, key=names.index), order)
        for step in order[2:4]:
            self.assertEqual(steps[step]["run"], named("fast")[step]["run"])
        for step in order[1:4]:
            self.assertEqual(steps[step]["if"], "always()")
            self.assertNotIn("continue-on-error", steps[step])
        # The last shard is tests.yml's only where that runs too: the two start on the same events and paths, and a run
        # started by hand is dealt among its own jobs.
        ask = named("fast")["Run this shard's scripts side by side"]["env"]
        self.assertEqual(ask["ALONE"], "${{ github.event_name == 'workflow_dispatch' }}")
        self.assertEqual(steps["Run this shard's scripts side by side"]["env"], {"PROBE": "false", "ALONE": "false"})
        on = lambda text: text.get("on", text.get(True))   # YAML 1.1 reads the key as a boolean
        mine = on(yaml.safe_load((ROOT / ".github/workflows/fast-tests.yml").read_text(encoding="utf-8")))
        self.assertEqual(set(mine), {"push", "pull_request", "workflow_dispatch"})
        self.assertEqual((mine["push"], mine["pull_request"]), (on(both)["push"], on(both)["pull_request"]))

    def test_a_verdict_job_reports_on_every_run(self):
        # The red-CI alarm is cleared by the job that went red succeeding: one skipped on a green run
        # leaves it standing, so the condition is always() and nothing narrower.
        workflows = ROOT / ".github/workflows"
        for name, job in self.VERDICTS.items():
            text = (workflows / name).read_text(encoding="utf-8")
            body = text[text.index(f"\n  {job}:\n"):]
            self.assertEqual(re.search(r"^    if: (.*)$", body, re.M).group(1), "always()", name)
            self.assertIn("exit 1", body)

    def test_two_pushes_in_a_row_run_side_by_side(self):
        # Odd and even run numbers are two groups, so the second of two pushes does not wait for the first.
        text = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        group = text[text.index("\nconcurrency:\n"):text.index("\njobs:\n")]
        self.assertEqual(re.findall(r"endsWith\(github\.run_number, '(\d)'\)", group), list("13579"))
        self.assertIn("&& 'odd' || 'even'", group)
        self.assertIn("cancel-in-progress: false", group)


class PagesPushScope(unittest.TestCase):
    """pages.yml and tests.yml skip the burn paths check.yml runs on; pages.yml ships them on a tick."""

    WF = ROOT / ".github/workflows"

    def test_tests_ignore_the_paths_check_runs_on(self):
        tests = (self.WF / "tests.yml").read_text(encoding="utf-8")
        block = tests[tests.index("paths-ignore:"):]
        block = block[: block.index("\n  pull_request:")]
        check = (self.WF / "check.yml").read_text(encoding="utf-8")
        check_paths = re.findall(r'- "([^"]+)"', check[check.index("paths:"):check.index("permissions:")])
        self.assertTrue(check_paths)
        self.assertEqual(re.findall(r'- "([^"]+)"', block), check_paths)

    def test_pages_ignores_the_burn_paths_and_nothing_dispatches_it(self):
        pages = (self.WF / "pages.yml").read_text(encoding="utf-8")
        trigger = pages[pages.index("\non:\n"):pages.index("\n  schedule:")]
        check = (self.WF / "check.yml").read_text(encoding="utf-8")
        check_paths = re.findall(r'- "([^"]+)"', check[check.index("paths:"):check.index("permissions:")])
        self.assertTrue(check_paths)
        self.assertEqual(re.findall(r'- "([^"]+)"', trigger[trigger.index("paths-ignore:"):]), check_paths)
        self.assertNotIn("workflow run pages.yml", check)

    def test_the_burn_goes_live_by_dispatch_not_by_cron(self):
        pages = (self.WF / "pages.yml").read_text(encoding="utf-8")
        check = (self.WF / "check.yml").read_text(encoding="utf-8")
        # check.yml asks for a run on each burn push, and a run that shipped asks
        # again when it ends; the only cron left is the daily full one.
        self.assertIn("tools/dispatch_pages.py", check)
        self.assertIn("tools/dispatch_pages.py", pages)
        self.assertEqual(re.findall(r'- cron: "([^"]+)"', pages), ["41 9 * * *"])

    def test_pages_runs_one_at_a_time_and_a_started_run_reaches_its_deploy(self):
        pages = (self.WF / "pages.yml").read_text(encoding="utf-8")
        # One group for the whole run: with a group per job, a newer run's queued
        # deploy replaced the deploy of a site already built.
        self.assertRegex(pages, r"(?m)^concurrency:\n  group: pages\n  cancel-in-progress: false$")
        self.assertNotIn("cancel-in-progress: true", pages)
        build = pages[pages.index("\n  build:\n"):pages.index("\n  validate:\n")]
        self.assertNotIn("concurrency:", build)
        self.assertNotIn("needs.scope", pages)

    def test_code_since_the_deploy_is_full_even_when_the_last_push_is_puzzles(self):
        since_deploy = [("M", "tools/ci_scope.py"), ("M", P)]
        self.assertEqual(verdict(since_deploy), "full")
        self.assertEqual(verdict([("M", P)]), "fast")


if __name__ == "__main__":
    unittest.main()
