#!/usr/bin/env python3
"""tools/check_chain.py: the steps of one puzzle's checks in one start, as the separate commands would run them.

    python3 tests/test_check_chain.py

Stub checks in a scratch tools/: each logs its command, says a line and exits as `rc-<name>` says.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STUB = """import os, sys
from pathlib import Path
import shared

def main():
    name = Path(__file__).stem
    with open("log", "a") as f:
        f.write(" ".join([name, *sys.argv[1:]]) + "\\n")
    print(name, "as", __name__, "read", shared.AT_LOAD, "held", shared.HELD, os.environ.get("CLAUDE_CODE_SESSION_ID", "-"))
    print(name, "stderr", file=sys.stderr)
    shared.HELD.append(name)   # memory: the next step must not see it
    if Path("rewrite-" + name).exists():
        Path("table").write_text("rewritten by " + name)
    extra = Path("say-" + name)
    if extra.exists():
        print(extra.read_text())
    rc = Path("rc-" + name)
    sys.exit(int(rc.read_text()) if rc.exists() else 0)

if __name__ == "__main__":
    main()
"""
TOOLS = ["apply_solution", "solve_misses", "annotate_check", "validate_annotations", "second_look", "check_annotation_loss"]
FINISH = ["validate_annotations P", "second_look P", "check_annotation_loss P", "annotate_check --reread P"]


class Chain(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        tools = self.root / "tools"
        tools.mkdir()
        for real in ("check_chain.py", "check_slot.py", "regex_cache.py"):
            shutil.copy(REPO / "tools" / real, tools / real)
        for name in TOOLS:
            (tools / f"{name}.py").write_text(STUB)
        (tools / "shared.py").write_text('from pathlib import Path\nAT_LOAD = Path("table").read_text()\nHELD = []\n')
        (self.root / "table").write_text("first")

    def chain(self, *args):
        out = self.root / "out"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        (self.root / "log").write_text("")
        done = subprocess.run([sys.executable, "tools/check_chain.py", args[0], "out", *args[1:]], cwd=self.root,
                              capture_output=True, text=True, timeout=60, check=True)
        return done, (self.root / "log").read_text().splitlines()

    def result(self, name, what):
        path = self.root / "out" / f"{name}.{what}"
        return path.read_text() if path.exists() else None

    def set(self, file, text="1"):
        (self.root / file).write_text(text)

    def test_finish_runs_each_command_in_order_as_the_program(self):
        done, log = self.chain("finish", "P")
        self.assertEqual(log, FINISH)
        self.assertEqual(done.stdout + done.stderr, "")
        for name in ("validate", "look", "loss", "reread"):
            self.assertEqual(self.result(name, "rc"), "0\n")
            self.assertIn("as __main__ read first held []", self.result(name, "out"))
        self.assertIn("stderr", self.result("validate", "out"))        # 2>&1
        self.assertNotIn("stderr", self.result("look", "out"))         # 2>/dev/null
        self.assertEqual(self.result("look", "err"), "")
        self.assertEqual(self.result("reread", "err"), "annotate_check stderr\n")
        self.assertEqual(self.result("reread", "argv"), "tools/annotate_check.py --reread P")

    def test_finish_stops_where_the_worker_would_not_go_on(self):
        for file, text, ran, step, rc in (("rc-validate_annotations", "1", 1, "validate", "1\n"),
                                          ("say-second_look", "flagged: 1-across", 2, "look", "0\n"),
                                          ("rc-check_annotation_loss", "3", 3, "loss", "3\n")):
            self.set(file, text)
            _, log = self.chain("finish", "P")
            self.assertEqual(log, FINISH[:ran], file)
            self.assertEqual(self.result(step, "rc"), rc)
            (self.root / file).unlink()
        self.set("say-second_look", "flagged: ")   # none flagged
        self.assertEqual(self.chain("finish", "P")[1], FINISH)

    def test_finish_options(self):
        _, log = self.chain("finish", "P", "--asked", "f", "--no-validate", "--no-loss", "--no-reread")
        self.assertEqual(log, ["second_look P --asked f"])

    def test_fill(self):
        args = ("fill", "P", "F", "m", "", "L", "sid", "--by", "x")
        _, log = self.chain(*args)
        self.assertEqual(log, ["apply_solution P --fill F --model m --effort  --no-reindex", "solve_misses keep-log P L",
                               "annotate_check P --by x"])
        self.assertIn("held [] sid", self.result("by", "out"))
        self.assertNotIn("sid", self.result("apply", "out").split("held")[1].split("\n")[0])
        self.set("rc-apply_solution", "75")
        self.assertEqual(len(self.chain(*args)[1]), 1)
        self.assertEqual(self.result("apply", "rc"), "75\n")
        (self.root / "rc-apply_solution").unlink()
        self.set("say-apply_solution", "left to the preamble's reading: 1-across")
        self.assertEqual(len(self.chain(*args)[1]), 2)

    def test_a_step_reads_what_an_earlier_one_rewrote(self):
        self.set("rewrite-validate_annotations", "")
        self.chain("finish", "P")
        self.assertIn("read first", self.result("validate", "out"))
        for name in ("look", "loss", "reread"):
            self.assertIn("read rewritten by validate_annotations held []", self.result(name, "out"), name)

    def test_the_worker_takes_a_result_only_for_the_same_command(self):
        source = (REPO / "tools" / "puzzle_worker.sh").read_text()
        helpers = "".join(re.findall(r'^(?:WORKER_CHAIN=""\n|worker_chain_end\(\) [^\n]*\n|worker_chain\(\) .*?^\}\n|'
                                     r'worker_check\(\) .*?^\}\n)', source, re.M | re.S))
        self.set("rc-check_annotation_loss", "3")
        script = helpers + """
worker_chain finish P
python3() { echo "ran $*"; return 9; }
a=$(worker_check validate tools/validate_annotations.py P 2>&1); echo "validate $? $(wc -l <<<"$a")"
worker_check look tools/second_look.py P --asked other
echo "look $?"
worker_check loss tools/check_annotation_loss.py P >/dev/null 2>&1; echo "loss $?"
worker_check loss tools/check_annotation_loss.py P
echo "again $?"
worker_chain_end
"""
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.root), "TMPDIR": str(self.root)}
        done = subprocess.run(["bash", "-c", script], cwd=self.root, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.splitlines(), [
            "validate 0 2", "ran tools/second_look.py P --asked other", "look 9", "loss 3",
            "ran tools/check_annotation_loss.py P", "again 9"], done.stderr)
        self.assertEqual(list(self.root.glob("cryptic-chain.*")), [])


if __name__ == "__main__":
    unittest.main()
