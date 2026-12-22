"""Several crops and zooms in one tools/scan_crop.py call, so a run needs no shell function (which its
permission check refuses), and the prompt's two rules for the noIndicator retries: the note a container
with no signal needs, and what an unsignalled anagram's fodder may be."""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import scan_crop
from validate_shape_ops import _phrase_signed


def run(argv):
    calls = []

    def zoom(pid, box, crops=None, nth=""):
        calls.append((pid, box, nth))
        return f"{pid}.zoom{nth}.png"

    def crop(pid):
        if pid == "times-2":
            raise scan_crop.NoCrop("no reading")
        return f"{pid}.png"

    out = io.StringIO()
    with mock.patch.object(scan_crop, "zoom", zoom), mock.patch.object(scan_crop, "crop", crop), \
            contextlib.redirect_stdout(out):
        scan_crop.main(argv)
    return out.getvalue().splitlines(), calls


class Batch(unittest.TestCase):
    def test_zooms_and_crops_in_one_call(self):
        lines, calls = run("times-1 0 0 .5 .5 times-2 times-3 times-1 .5 .5 1 1".split())
        self.assertEqual(lines, ["times-1: times-1.zoom.png",
                                 "times-2: scan_crop: no crop, nothing to read off a scan: no reading",
                                 "times-3: times-3.png", "times-1: times-1.zoom2.png"])
        self.assertEqual([c[2] for c in calls], ["", 2])

    def test_one_call_prints_the_path_alone(self):
        self.assertEqual(run(["times-1"])[0], ["times-1.png"])

    def test_a_short_box_prints_the_usage(self):
        lines, calls = run(["times-1", "0", "0"])
        self.assertIn("scan_crop.py", "\n".join(lines))
        self.assertEqual(calls, [])


class PromptRules(unittest.TestCase):
    def test_the_example_note_signs_its_container(self):
        with open(os.path.join(ROOT, "tools", "annotate_prompt.md"), encoding="utf-8") as fh:
            prompt = " ".join(fh.read().split())
        self.assertIn('[shipped]SS is "shipped means in an SS"', prompt)
        self.assertIn("That fodder is the clue's words as printed", prompt)
        self.assertIn("never a shell function or loop", prompt)
        node = {"op": "container", "parts": [{"words": "shipped", "gives": "SS", "note": "shipped means in an SS"},
                                             {"words": "a chimney-cover", "gives": "COWL"}]}
        self.assertEqual(_phrase_signed(node), {id(node)})


if __name__ == "__main__":
    unittest.main()
