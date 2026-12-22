"""tools/unroll_loops.py writes a hint run's literal `for` loop out, and tools/local_guard.py hands it
to the CLI's permission check without deciding it."""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from unroll_loops import unroll

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Unroll(unittest.TestCase):
    def test_literal_loops_are_written_out(self):
        self.assertEqual(unroll("for p in times-1 times-2; do python3 tools/scan_crop.py $p 0 0 1 1; done"),
                         "python3 tools/scan_crop.py times-1 0 0 1 1; python3 tools/scan_crop.py times-2 0 0 1 1")
        self.assertEqual(unroll('for a in "times-1 6-down 7-down" "times-2 1-across"; do python3 tools/annotate_check.py '
                                "--show $a 2>&1 | cut -c1-900; done"),
                         "python3 tools/annotate_check.py --show times-1 6-down 7-down 2>&1 | cut -c1-900; "
                         "python3 tools/annotate_check.py --show times-2 1-across 2>&1 | cut -c1-900")
        self.assertEqual(unroll('python3 a.py; for n in 1 2\ndo\n  echo "== ${n}"\n  python3 b.py times-$n\ndone'),
                         'python3 a.py; echo "== 1"; python3 b.py times-1; echo "== 2"; python3 b.py times-2')

    def test_a_quoted_word_cannot_become_a_second_command(self):
        self.assertEqual(unroll('for p in "a;rm x"; do echo $p; done'), "echo 'a;rm' x")

    def test_anything_else_is_left_as_written(self):
        for c in ("for p in $(ls); do echo $p; done",
                  "for p in *.py; do cat $p; done",
                  "for p in {1..3}; do echo $p; done",
                  "for c in rm; do $c -rf x; done",
                  "for p in a; do echo $p $HOME; done",
                  "for p in a; do echo `id`; done",
                  'for p in a; do echo "$(id)"; done',
                  "for p in a; do echo $p; done; echo $p",
                  "for p in a b; do python3 x.py $p & done; wait",
                  "for p in a; do echo $p; done | head",
                  "true && for p in a; do echo $p; done",
                  "for p in a; do echo $p; done && echo ok",
                  "for p in a; do break; done",
                  "for PATH in a; do echo $PATH; done",
                  "echo 'for p in a; do x $p; done'",
                  "python3 - <<'E'\nfor x in y: pass\nE",
                  "git status"):
            self.assertIsNone(unroll(c), c)


class Hook(unittest.TestCase):
    def hook(self, command, task):
        env = {k: v for k, v in os.environ.items() if k != "CT_TASK_PUZZLE"}
        if task:
            env["CT_TASK_PUZZLE"] = task
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "local_guard.py")], env=env,
                           input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command, "timeout": 5}}),
                           capture_output=True, text=True, check=True)
        return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout else None

    def test_a_run_gets_the_plain_commands_and_no_decision(self):
        out = self.hook("for p in a b; do touch $p; done", "times-1")
        self.assertEqual(out["updatedInput"], {"command": "touch a; touch b", "timeout": 5})
        self.assertNotIn("permissionDecision", out)

    def test_outside_a_run_nothing_changes(self):
        self.assertIsNone(self.hook("for p in a b; do touch $p; done", None))

    def test_the_guard_judges_the_written_out_commands(self):
        out = self.hook("for t in tests/test_x.py; do python3 $t; done", "times-1")
        self.assertEqual(out["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
