"""Every tests/test_*.py calls the tests it defines.

CI runs a test file as a plain script, not by pytest. Fourteen files defined test_* functions and called none
(66 tests in thirteen of them, found 2026-12-22 when one would have caught a deploy that could not ship), and
each passed for months. A file is fine when it hands its globals() to a loop (tests/_calls.py), runs unittest,
or names each test somewhere outside its own definition.
"""
import ast
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def uncalled(source):
    """The tests `source` defines at its top level and never calls."""
    tree = ast.parse(source)
    tests = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")]
    tests += [n.name for n in tree.body if isinstance(n, ast.ClassDef)
              and any("TestCase" in ast.dump(base) for base in n.bases)]
    if not tests:
        return []
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    # `_slices.start(__file__, globals())` cuts a script in parts and calls no test of its own.
    cut = {id(a) for n in calls if getattr(n.func, "attr", "") == "start" for a in n.args}
    if any(getattr(n.func, "id", "") in ("globals", "vars", "locals") and id(n) not in cut
           or getattr(n.func, "attr", "") in ("TextTestRunner", "main")
           and getattr(getattr(n.func, "value", None), "id", "") in ("unittest", "pytest") for n in calls):
        return []
    named = set()
    for top in tree.body:
        names = {n.id for n in ast.walk(top) if isinstance(n, ast.Name)}
        named |= names - {getattr(top, "name", None)}
    return [t for t in tests if t not in named]


def late(source):
    """The tests `source` defines below its `if __name__ == "__main__":` block, which runs before they are there."""
    body = ast.parse(source).body
    at = next((n.lineno for n in body if isinstance(n, ast.If) and "__main__" in ast.dump(n.test)), None)
    return [n.name for n in body if at and n.lineno > at and isinstance(n, (ast.FunctionDef, ast.ClassDef))
            and n.name.lower().startswith("test")]


def silent(source):
    """Does `source` count failures in _check's `fails` and then never exit on them?"""
    tree = ast.parse(source)
    if not any(isinstance(n, ast.ImportFrom) and n.module == "_check" and any(a.name == "fails" for a in n.names) for n in tree.body):
        return False
    return not any(isinstance(n, (ast.Assert, ast.Raise)) or isinstance(n, ast.Call)
                   and (getattr(n.func, "attr", "") or getattr(n.func, "id", "")) in ("exit", "_exit") for n in ast.walk(tree))


class Called(unittest.TestCase):
    def test_every_file_calls_its_tests(self):
        files = sorted(HERE.glob("test_*.py"))
        self.assertGreater(len(files), 300)
        dead = {f.name: u for f in files if (u := uncalled(f.read_text(encoding="utf-8")))}
        self.assertEqual(dead, {}, "end each with `if __name__ == \"__main__\": _calls.run(globals())` (tests/_calls.py)")

    def test_no_test_stands_below_the_block_that_runs_them(self):
        found = {f.name: u for f in sorted(HERE.glob("test_*.py")) if (u := late(f.read_text(encoding="utf-8")))}
        self.assertEqual(found, {}, "move the `if __name__ == \"__main__\":` block to the file's end")
        self.assertEqual(late("def test_a(): pass\nif __name__ == '__main__':\n    test_a()\ndef test_b(): pass\n"), ["test_b"])

    def test_every_file_exits_on_its_failures(self):
        self.assertEqual([f.name for f in sorted(HERE.glob("test_*.py")) if silent(f.read_text(encoding="utf-8"))], [],
                         "end each with `sys.exit(1 if fails else 0)`")

    def test_what_counts_as_silent(self):
        one = "from _check import got as check, fails\ncheck('a', 1, 1)\nprint(len(fails))\n"
        self.assertTrue(silent(one))
        self.assertFalse(silent(one + "sys.exit(1 if fails else 0)\n"))
        self.assertFalse(silent(one + "assert not fails\n"))
        self.assertFalse(silent("print('no shared helper')\n"))

    def test_what_counts_as_called(self):
        one = "def test_a():\n    pass\n"
        self.assertEqual(uncalled(one), ["test_a"])
        self.assertEqual(uncalled(one + "test_a()\n"), [])
        self.assertEqual(uncalled(one + "def test_b():\n    pass\nfor t in (test_a,):\n    t()\n"), ["test_b"])
        self.assertEqual(uncalled(one + "if __name__ == '__main__':\n    _calls.run(globals())\n"), [])
        self.assertEqual(uncalled("import _slices; _slices.start(__file__, globals())\n" + one), ["test_a"])
        self.assertEqual(uncalled("import unittest\nclass T(unittest.TestCase):\n    pass\n"), ["T"])
        self.assertEqual(uncalled("def test_a():\n    test_a()\n"), ["test_a"], "a test that calls itself")


if __name__ == "__main__":
    unittest.main()
