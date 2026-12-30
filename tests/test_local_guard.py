#!/usr/bin/env python3
"""tools/local_guard.py refuses heavy commands and lets the light ones by."""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import local_guard

DENY = [
    "pytest", "pytest -q tests/", "python3 -m pytest --version",
    "python -m unittest discover", "cd x && python3 -m pytest",
    "node tools/smoke_test.js", "CT_FULL=1 node tools/smoke_test_extra.js",
    "node tests/test_anagram_line.js", "python3 tests/test_alteration.py",
    "python3 tools/test_foo.py", "bash tests/test_alert_claimed.sh",
    "python3 tools/blog_facts.py --measure", "python3 tools/blog_facts.py",
    "python3 tools/validate_annotations.py", "python3 tools/puzzle_integrity.py --quiet",
    "python3 tools/difficulty.py --validate", "python3 tools/requeue_drift.py --write",
    "python3 tools/series_health.py", "bash tools/coverage.sh",
    "git log --oneline -3 --all -- \"*indysunday-1274*\"", "git log --all -3", "git log -S foo -5",
    "git log -3 -- 'puzzles/*/x*.json'", "git log -5 -- tools/x.py", "git log -1 -- f",
    "git log --oneline -3 --name-status -- f.json", "git log -5 tools/x.py", "git log --until=2.days -- f", "git log --oneline", "git -C . log --follow -5 -- f",
    "git rev-list --all", "git merge-base --is-ancestor a b", "git log -G foo --max-count=2",
    "git log | pytest", "echo hi; pytest", "timeout 60 pytest", "env A=1 nohup pytest",
    "bash -c 'python3 -m pytest'", "echo $(python3 -m pytest)",
    "track-job.sh ch --run lbl -- python3 -m pytest",
    "python3 -c \"import glob; [open(f) for f in glob.glob('puzzles/**/*.json', recursive=True)]\"",
    "python3 - <<'EOF'\nfrom pathlib import Path\nfor p in Path('puzzles').rglob('*.json'):\n pass\nEOF",
    "python3 -c \"import glob; glob.glob('puzzles/times/*/times-9*.json')\"",
    "python3 -c \"import glob,os; glob.glob(os.path.join('puzzles','**','*.json'), recursive=True)\"",
    "python3 -c 'import os\nfor r,d,f in os.walk(\"puzzles\"): [x for x in f if x.endswith(\".json\")]'",
]
ALLOW = [
    # Named ids are lookups, not scans (12-22: five refused in one night).
    "python3 -c 'import glob\nfor i in (\"times-1\",\"times-2\"):\n"
    " glob.glob(\"puzzles/*/*/\"+i+\".json\")+glob.glob(\"tools/_puzzle_\"+i+\".json\")'",
    "python3 -c \"import glob; glob.glob('puzzles/times/**/times-%s.json'%i, recursive=True)\"",
    "python3 -c \"import glob; glob.glob('tools/data/**/*held*', recursive=True); open('puzzles/x/x-1.json')\"",
    "", "ls", "git status", "git log --since=3.days -5 -- tools/x.py", "git log origin/master..HEAD -- f.json",
    "git log -n 3", "git log origin/master..HEAD --oneline", "git diff HEAD~1", "git show abc:tools/x.py",
    "git blame tools/x.py", "git log --since=2.days -- tools/x.py", "git --no-pager log -1", "git commit -m 'run pytest in CI'",
    "git commit -F - <<'EOF'\nfix\npytest\nEOF",
    "gh run list", "node --check tools/smoke_test.js", "ruff check tools/x.py",
    "python3 tools/validate_annotations.py puzzles/times/times-1.json",
    "python3 tools/blog_facts.py --help", "python3 tools/validate_annotations.py --explain", "grep -n pytest tools/x.py",
    "tools/prereset_backfill.sh", "bash tools/prereset_watch.sh",
    "track-job.sh ch --run lbl -- sleep 5", "wake.sh -q room",
    "cat puzzles/times/times-1.json | head", "python3 tools/ci_scope.py decide x",
]


# Quoted text is data to the program that gets it (12-29: a `git log --grep "a\|b" -15` refused as unbounded).
ALLOW += [
    'git log --grep "a\\|b" --oneline -15', "git log --grep 'a;b' -5", 'git log --grep "a|b" -5 | head',
    'git commit -m "fix the guard\ntools/test_foo.py now passes"', "git commit -m 'x; pytest'",
    'git commit -m "$(cat <<\'EOF\'\nfix (the) guard\ntools/test_foo.py; pytest\nEOF\n)"',
    "git commit -F - <<'EOF'\nfix\ntools/test_foo.py | pytest\nEOF\ngit status",
    'tools/push_checked.sh -m "fix\npytest; done"', 'grep -E "a|pytest" tools/x.py', "rg 'x|pytest' docs 2>&1",
    "echo 'run $(pytest) in CI'", 'git commit -m "say \\"; pytest"', "git status # ; pytest",
    "git log \\\n -5", 'cd x && git log --grep "a|b" -3',
]
# What the shell does run, wherever it hides.
DENY += [
    'echo "$(pytest)"', 'git commit -m "x $(python3 -m pytest)"', 'git commit -m "`pytest`"',
    'echo "$(echo "$(pytest)")"', 'echo "a $(true; pytest)"', "bash -c 'true; pytest'", 'sh -c "true && pytest"',
    'bash -lc "true; pytest -q"', "eval 'true; pytest'", 'eval "pytest"', 'x="true; pytest -q"; eval "$x"',
    "bash <<E\npytest\nE", "bash <<'E'\necho hi\npytest\nE", "cat <<E | bash\npytest\nE",
    "echo 'true; pytest -q' | bash", "(echo 'true; pytest -q') | sh", 'bash <<< "true; pytest -q"',
    "git commit -F - <<E\n$(pytest)\nE", "git commit -F - <<'E'\nmsg\nE\npytest",
    'git log --grep "a|b" -5; pytest', 'grep "a;b" f && pytest', "(pytest)", "echo hi; (python3 -m pytest)",
    'echo \\"; pytest', "echo 'a' \\' ; pytest", 'echo "a\\""; pytest', 'ssh host "true; pytest -q"',
    'git rebase -x "true; pytest -q"', "cat > x.sh <<E\npytest\nE\nbash x.sh", "echo 'x; pytest",
    "echo ${a:- #}; pytest", ". <(echo 'true; pytest -q')", "bash <(echo 'true; pytest -q')",
    'bash -c "$(cat <<E\npytest\nE\n)"', '$(cat <<E\npytest\nE\n)', "echo 'true; pytest -q' | tee x.sh",
    'x=\'true; pytest -q\'; bash -c "$x"', "find . -exec sh -c 'true; pytest -q' \\;",
    'python3 -c "import os; os.system(\'true; pytest -q\')"',
]
ALLOW += ['git commit -m "$(cat <<\'EOF\'\nit\'s (a fix\ntools/test_foo.py\nEOF\n)"']


# Walks of the media disk (a made-up mount: the guard reads it from the local config).
WALK = [
    "find /mnt/disk/data -maxdepth 4 -type d -name 'listener_1959-09-17*'", "find /mnt -name x",
    "bfs /mnt/disk", "fd listener /mnt/disk/data", "timeout 9 du -sh /mnt/disk/data", "tree /mnt/disk",
    "ls -R /mnt/disk/data", "ls -lR '/mnt/disk/Gale crosswords'", "cd /mnt/disk/data && find . -name x",
    "cd /mnt/disk && du", "grep -rn foo /mnt/disk/data", "rg foo /mnt/disk/data/item", "rg --files /mnt/disk",
    "ls /mnt/disk/data/*/listener_1959-09-17*", "ls -d /mnt/disk/data/listener_1959*/x",
    'cat "/mnt/disk/Gale crosswords"/*/x.pdf', "for f in /mnt/disk/data/*/pages.json; do cat $f; done",
    "echo $(find /mnt/disk)", "bash -c 'find /mnt/disk'", 'ssh host "find /mnt/disk/data -name x"',
    "cat x | xargs du /mnt/disk",
]
NO_WALK = [
    "ls /mnt/disk/data/item/1971-07-22_25511", "ls -lr /mnt/disk/data/item", "ls /mnt/disk/data/item/*.jpg",
    "cat /mnt/disk/data/item/ed/pages.json", "head -c 100 '/mnt/disk/Gale crosswords/x/GALE_1.pdf'",
    "rg foo /mnt/disk/data/item/ed/pages.json", "grep -n foo /mnt/disk/data/filed.jsonl",
    "grep -r /mnt/disk tools", "rg 'mnt/disk/*/x' docs", "find tools -name x", "du -sh /tmp/x",
    "echo '/mnt/disk/*/x'", 'git commit -m "no find /mnt/disk/*/x"',
    "python3 tools/media_manifest.py where 'listener_1959-09-17*'",
]


# Walks of the whole corpus, from this checkout's root.
CORPUS = [
    "grep -rl times-6803 --include=* . | grep -v ./.git/ | head -20", "grep -r foo", "grep -rn foo puzzles/",
    "grep -rn foo puzzles/times", "grep -r foo clues_only", "grep -r foo *", "grep -r foo puzzles/*/2020",
    "rg foo", "rg -t py foo", "rg foo > /tmp/out.txt", "rg --files | grep x", "rg foo puzzles",
    "find . -name times-6803.json", "find puzzles -maxdepth 3", "find .. -name x", "find / -name x",
    "find . -maxdepth 4", "fd times-6803", "fd -e json times", "du -sh .", "du -sh puzzles", "du -d 1",
    "ls -R puzzles", "ls -lR", "cd puzzles && grep -r foo .", "cd tools && grep -r foo ..",
    "timeout 600 grep -rn foo .", "echo $(grep -rl foo .)", "bash -c 'find . -name x'", f"find {ROOT} -name x",
    "git grep foo", "git grep -n 'a b' -- .", "git grep foo -- puzzles/", "git grep foo -- '*.json'",
    "git grep -e foo", "git grep foo HEAD", "git -C . grep foo", "git log -1 && git grep foo | head",
]
NO_CORPUS = [
    "grep -rn foo tools web tests docs", "grep -rne foo tools", "grep -r -m 5 foo tools", "grep foo README.md",
    "grep -rn foo puzzles/times/2020", "grep foo puzzles/*/*/times-1.json", "rg foo tools", "rg -t py foo web",
    "rg foo puzzles/times/2020/times-1.json", "git status | rg foo", "rg foo < README.md",
    "git log -1 | grep -v x", "find tools -name x", "find . -maxdepth 1 -name '*.md'", "find puzzles -maxdepth 2",
    "tree -L 2", "du -sh tools", "ls", "ls -lr", "ls -R docs", "fd x tools", "git grep foo -- tools web",
    "git grep foo tools", "git grep -n foo -- '*.py'", "git grep foo -- . ':!puzzles'", "cd tools && git grep foo",
    "git grep foo -- puzzles/times/2020", "cd /tmp && grep -r foo .", "python3 tools/tree_puzzles.py times-6803",
    "git commit -m 'never grep -r foo . again'",
]


class Guard(unittest.TestCase):
    def test_corpus_walks(self):
        with mock.patch.dict(os.environ, {"CT_MEDIA_ROOT": "/mnt/disk"}):
            for c in CORPUS:
                self.assertTrue(local_guard.corpus_verdict(c, ROOT), c)
            for c in NO_CORPUS:
                self.assertIsNone(local_guard.corpus_verdict(c, ROOT), c)
            out = self.run_hook(json.dumps({"tool_name": "Bash", "cwd": ROOT,
                                            "tool_input": {"command": "grep -r x ."}}))
        self.assertIn("tools/puzzle_paths.py", out)
        # CI and cloud sessions have no media disk in their local config.
        with mock.patch.dict(os.environ, {"CT_MEDIA_ROOT": ""}):
            self.assertIsNone(local_guard.corpus_verdict("grep -r x .", ROOT))

    def test_media_walks(self):
        with mock.patch.dict(os.environ, {"CT_MEDIA_ROOT": "/mnt/disk"}):
            for c in WALK:
                self.assertTrue(local_guard.media_verdict(c, ROOT), c)
            for c in NO_WALK:
                self.assertIsNone(local_guard.media_verdict(c, ROOT), c)
            self.assertTrue(local_guard.media_verdict("find . -name x", "/mnt/disk/data"))
            out = self.run_hook(json.dumps({"tool_name": "Bash", "tool_input": {"command": "find /mnt/disk"}}))
        self.assertIn("media_manifest.py where", out)

    def test_no_media_disk_set(self):
        with mock.patch.dict(os.environ, {"CT_MEDIA_ROOT": ""}):
            self.assertIsNone(local_guard.media_verdict("find / -name x", ROOT))

    def test_log_with_a_path_names_the_bounded_command(self):
        why = local_guard.verdict("git -C . log -5 --format=%h -- tools/x.py")
        self.assertIn("`git -C . log --since=3.days -5 --format=%h -- tools/x.py`", why)

    def test_refusal_names_the_part(self):
        why = local_guard.verdict('git log --grep "a|b" -5 && timeout 60 pytest -q')
        self.assertIn("refused part: `timeout 60 pytest -q`", why)
        self.assertIn("Nothing in this command ran", local_guard.REASON)

    def test_denied(self):
        for c in DENY:
            self.assertTrue(local_guard.verdict(c), c)

    def test_allowed(self):
        for c in ALLOW:
            self.assertIsNone(local_guard.verdict(c), c)

    def run_hook(self, payload):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "local_guard.py")],
                           input=payload, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0)
        return r.stdout

    def test_hook_protocol(self):
        out = json.loads(self.run_hook(json.dumps(
            {"tool_name": "Bash", "tool_input": {"command": "pytest"}})))
        h = out["hookSpecificOutput"]
        self.assertEqual(h["permissionDecision"], "deny")
        self.assertIn("run it in CI", h["permissionDecisionReason"])
        self.assertEqual(self.run_hook(json.dumps(
            {"tool_name": "Bash", "tool_input": {"command": "git status"}})), "")
        self.assertEqual(self.run_hook("not json"), "")
        self.assertEqual(self.run_hook(json.dumps(
            {"tool_name": "Read", "tool_input": {"command": "pytest"}})), "")

    def test_settings_wires_the_hook(self):
        with open(os.path.join(ROOT, ".claude", "settings.json")) as f:
            s = json.load(f)
        pre = s["hooks"]["PreToolUse"]
        self.assertTrue(any(e["matcher"] == "Bash" and "tools/local_guard.py" in
                            e["hooks"][0]["command"] for e in pre))


if __name__ == "__main__":
    unittest.main()
