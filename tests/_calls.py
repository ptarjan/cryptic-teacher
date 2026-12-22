"""Call every test_* function of a test script. CI runs a test file as a plain script (tools/run_scripts.py),
so one that only defines its tests passes without running any. Such a file ends with

    if __name__ == "__main__":
        _calls.run(globals())

A test may take `tmp_path` (an empty folder of its own) and `monkeypatch` (setattr, undone after the test);
any other argument is a failure. Every test runs, and one failure makes the script exit 1.
tests/test_tests_are_called.py refuses a file whose tests nothing calls.
"""
import inspect
import sys
import tempfile
import traceback
from pathlib import Path


class Patch:
    """setattr(object, name, value), put back by undo()."""

    def __init__(self):
        self.was = []

    def setattr(self, target, name, value):
        self.was.append((target, name, getattr(target, name)))
        setattr(target, name, value)

    def undo(self):
        while self.was:
            setattr(*self.was.pop())


def call(test):
    wants = list(inspect.signature(test).parameters)
    unknown = [w for w in wants if w not in ("tmp_path", "monkeypatch")]
    if unknown:
        raise TypeError(f"{test.__name__} takes {', '.join(unknown)}, which tests/_calls.py does not give")
    patch = Patch()
    with tempfile.TemporaryDirectory() as folder:
        have = {"tmp_path": Path(folder), "monkeypatch": patch}
        try:
            test(**{w: have[w] for w in wants})
        finally:
            patch.undo()


def run(names):
    """Call the test_* functions among `names` (a module's globals()) in the order they are defined, and exit."""
    tests = [t for name, t in list(names.items()) if name.startswith("test_") and inspect.isfunction(t)]
    failed = []
    for test in tests:
        try:
            call(test)
            print(f"ok   {test.__name__}")
        except Exception:
            failed.append(test.__name__)
            print(f"FAIL {test.__name__}\n{traceback.format_exc()}")
    if not tests:
        failed.append("no test_* function was found")
    print(f"{len(tests)} test(s), {len(failed)} failed" + "".join(f"\nFAIL {name}" for name in failed))
    sys.exit(1 if failed else 0)
