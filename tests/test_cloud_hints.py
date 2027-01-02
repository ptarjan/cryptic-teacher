#!/usr/bin/env python3
# Hints a cloud batch wrote for puzzles whose answers are held, put on the committed puzzle at home
# (tools/cloud_burn.py apply_hints), with the real checks in a scratch repo:
#   - a partial redo fills the missing clue and leaves every hint on file byte for byte;
#   - hints that would replace a good one, or that spell another word than the published answer, are not written;
#   - a clue hinted or withheld for good while the run was out keeps what master says, and the rest of the file lands;
#   - a correction of a misread clue goes through its own checks again, and lands with its hint;
#   - a puzzle with nothing due is left alone;
#   - a bag's bad puzzle costs that puzzle only;
#   - a preamble's reading made there is filed through the checks of one made here, before the hints; one the puzzle has
#     already stands, and no hint run can write one.
#
#     python3 tests/test_cloud_hints.py
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import annotate_check
import own_rows
from groups import entry_id, leader_of

BY = "claude-opus-5-6"
#: Two hinted puzzles with printed answers, of a series no blog is compared with at home.
IDS = ("times-22862", "times-22863")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          check=True, capture_output=True, text=True).stdout


class Hints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        cls.repo = Path(d.name) / "repo"
        # The tools are copied, for each finds the tree it works on from where it lies.
        shutil.copytree(REPO / "tools", cls.repo / "tools", ignore=lambda folder, names: {
            n for n in names if n in ("fixtures", "__pycache__", "yt_solvers") or n.startswith("_") or n.endswith(".traineddata")
            or (Path(folder).name in own_rows.TABLES and n not in cls.shards())})
        (cls.repo / "tools" / "data" / "shape_reannotate").mkdir(exist_ok=True)
        for old in (cls.repo / "tools" / "data" / "shape_reannotate").iterdir():
            old.unlink()
        git(cls.repo.parent, "init", "-q", "-b", "master", str(cls.repo))
        cls.whole = {}
        for pid in IDS:
            [path] = (REPO / "puzzles" / "times").glob(f"*/{pid}.json")
            cls.whole[pid] = json.loads(path.read_text())
        cls.rel = {pid: next((REPO / "puzzles" / "times").glob(f"*/{pid}.json")).relative_to(REPO) for pid in IDS}

    @staticmethod
    def shards():
        return {Path(rel).name for pid in IDS for rel in own_rows.data_rels(pid)}

    def commit(self, puzzles):
        for pid, puzzle in puzzles.items():
            path = self.repo / self.rel[pid]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(puzzle, ensure_ascii=False, indent=1) + "\n")
        git(self.repo, "add", "-A", "puzzles", *own_rows.DATA_PATHS)
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "as filed")

    def clues(self, pid):
        """The hinted single lights of `pid`, in order: (entry id, its hint in the run's notation)."""
        puzzle = self.whole[pid]
        return [(entry_id(e), annotate_check.in_notation(e["annotation"], e, puzzle)) for e in puzzle["entries"]
                if e.get("annotation") and not e.get("group") and entry_id(e) not in leader_of(puzzle["entries"])]

    def without(self, pid, *eids):
        """`pid` as filed, less the hints of `eids`."""
        puzzle = copy.deepcopy(self.whole[pid])
        for e in puzzle["entries"]:
            if entry_id(e) in eids:
                del e["annotation"]
        return puzzle

    def land(self, anns, kind="bag", rows=None):
        """The result of a run that wrote `anns` ({pid: {entry id: hint}}), landed; what was said."""
        folder = self.repo.parent / "in"
        shutil.rmtree(folder, ignore_errors=True)
        (folder / "ann").mkdir(parents=True)
        for pid, ann in anns.items():
            (folder / "ann" / f"{pid}.json").write_text(json.dumps(ann))
        for rel, held in (rows or {}).items():
            (folder / "rows" / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / "rows" / rel).write_text(json.dumps(held))
        for name, text in (("kind", kind), ("by", BY), ("base", git(self.repo, "rev-parse", "HEAD").strip())):
            (folder / name).write_text(text + "\n")
        got = subprocess.run([sys.executable, "tools/cloud_burn.py", "hints", str(folder), *anns], cwd=self.repo,
                             capture_output=True, text=True, check=False,
                             timeout=300,
                             env={**os.environ, "CT_CLOUD_DIR": str(self.repo.parent / "cloud"), "CT_NO_PAGE_IMAGE": "1"})
        self.assertEqual(got.returncode, 0, got.stderr)
        return got.stdout

    def now(self, pid):
        return {entry_id(e): e for e in json.loads((self.repo / self.rel[pid]).read_text())["entries"]}

    def hints(self, pid):
        return {eid: e.get("annotation") for eid, e in self.now(pid).items()}

    def test_a_partial_redo_adds_its_clue_and_keeps_every_other_hint(self):
        pid, (due, hint) = IDS[0], self.clues(IDS[0])[0]
        filed = self.without(pid, due)
        self.commit({pid: filed})
        said = self.land({pid: {due: hint}}, "hint")
        self.assertEqual(said, "")
        got = self.hints(pid)
        self.assertTrue(got.pop(due))
        self.assertEqual(got, {entry_id(e): e.get("annotation") for e in filed["entries"] if entry_id(e) != due})

    def test_a_hint_on_file_is_not_the_runs_to_replace(self):
        pid, [(due, hint), (good, other), *_] = IDS[0], self.clues(IDS[0])
        self.commit({pid: self.without(pid, due)})
        before = self.hints(pid)
        for worse in ({**other, "walkthrough": "Something else and worse."}, None):
            self.land({pid: {due: hint, good: worse}}, "hint")
            self.assertEqual(self.hints(pid)[good], before[good])

    def test_a_clue_settled_while_the_run_was_out_costs_only_itself(self):
        pid, [(due, hint), (good, other), *_] = IDS[0], self.clues(IDS[0])
        new = {**other, "walkthrough": "Something else."}
        for withheld in (False, True):
            filed = self.without(pid, due, *([good] if withheld else []))
            for e in filed["entries"]:
                if withheld and entry_id(e) == good:
                    e["annotationWithheld"] = {"why": "no reading of it was found", "clue": e["clue"]["text"]}
            self.commit({pid: filed})
            before = self.now(pid)
            for kind in ("hint", "bag"):
                self.assertEqual(self.land({pid: {due: hint, good: new}}, kind), "")
                self.assertTrue(self.hints(pid)[due], "the hint still due was lost")
                self.assertEqual(self.now(pid)[good], before[good])
                git(self.repo, "checkout", "--", ".")

    def test_a_result_that_contradicts_the_published_answer_is_refused(self):
        pid, [(due, _), (_, another), *_] = IDS[0], self.clues(IDS[0])
        self.commit({pid: self.without(pid, due)})
        before = self.hints(pid)
        answers = {eid: e["solution"] for eid, e in self.now(pid).items()}
        for kind in ("hint", "bag"):
            said = self.land({pid: {due: {**another, "answer": "SOMETHING"}}}, kind)
            self.assertEqual(self.hints(pid), before, said)
            self.assertEqual({eid: e["solution"] for eid, e in self.now(pid).items()}, answers)
        self.assertIsNone(before[due])

    def test_nothing_due_is_nothing_written(self):
        pid, (eid, hint) = IDS[0], self.clues(IDS[0])[0]
        self.commit({pid: self.whole[pid]})
        self.assertIn("nothing is due", self.land({pid: {eid: {**hint, "walkthrough": "Other words."}}}, "hint"))
        self.assertEqual(git(self.repo, "status", "--porcelain", "--", "puzzles"), "")

    def test_a_solves_hints_outlive_answers_from_another_source(self):
        pid, hints = IDS[0], dict(self.clues(IDS[0]))
        other, *_ = hints
        unsolved, printed = copy.deepcopy(self.whole[pid]), copy.deepcopy(self.whole[pid])
        for e in (*unsolved["entries"], *printed["entries"]):
            e.pop("annotation", None)
        for e in unsolved["entries"]:
            e.pop("solution", None)
        unsolved["solutions"] = {"origin": "unsolved"}
        self.commit({pid: unsolved})
        base = git(self.repo, "rev-parse", "HEAD").strip()
        self.commit({pid: printed})
        master = git(self.repo, "rev-parse", "HEAD").strip()
        cloud = self.repo.parent / "cloud"
        folder = cloud / "in" / pid
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        fill = {entry_id(e): {"answer": e["solution"], "definition": "x"} for e in printed["entries"]}
        fill[other]["answer"] = "WRONGWORD"
        for name, text in (("kind", "solve"), ("by", BY), ("base", base), ("rc", "0"), ("ids", pid),
                           ("ann.json", json.dumps(hints)), ("fill.json", json.dumps(fill))):
            (folder / name).write_text(text + "\n")
        (cloud / "master").write_text(master + "\n")

        def burn(*args):
            got = subprocess.run([sys.executable, "tools/cloud_burn.py", *args], cwd=self.repo, capture_output=True, text=True,
                                 check=False, timeout=300, env={**os.environ, "CT_CLOUD_DIR": str(cloud), "CT_NO_PAGE_IMAGE": "1"})
            self.assertEqual(got.returncode, 0, got.stderr)
            return got.stdout
        git(self.repo, "checkout", "-q", base)   # the tree is behind master
        self.assertEqual(burn("there", "solve", base, pid), "")
        self.assertTrue((folder / "waits").exists())
        self.assertEqual((folder / "kind").read_text().strip(), "solve")
        git(self.repo, "checkout", "-q", "master")
        self.assertEqual(burn("there", "solve", base, pid), "")
        self.assertEqual((folder / "kind").read_text().strip(), "bag")
        said = burn("hints", str(folder), pid)
        got = self.hints(pid)
        self.assertIsNone(got[other], "a hint for another word than the printed answer")
        self.assertEqual([eid for eid in hints if eid != other and not got[eid]], [], said)
        self.assertEqual({eid: e["solution"] for eid, e in self.now(pid).items()},
                         {entry_id(e): e["solution"] for e in printed["entries"]})
        git(self.repo, "checkout", "--", ".")

    def test_a_bags_bad_puzzle_costs_itself(self):
        (a, hint), (b, _) = self.clues(IDS[0])[0], self.clues(IDS[1])[0]
        self.commit({IDS[0]: self.without(IDS[0], a), IDS[1]: self.without(IDS[1], b)})
        said = self.land({IDS[1]: ["no annotations at all"], IDS[0]: {a: hint}})
        self.assertIn(f"[{IDS[1]}] the cloud's hints were not written", said)
        self.assertTrue(self.hints(IDS[0])[a])
        self.assertIsNone(self.hints(IDS[1])[b])

    def test_a_reading_is_filed_through_its_checks_and_one_on_file_stands(self):
        pid, (due, hint) = IDS[0], self.clues(IDS[0])[0]
        says = "In some clues the definition is missing."
        good = [{"grants": ["noDefinition"], "words": "the definition is missing"}]
        folder = self.repo.parent / "read"

        def readings(grants, held=None):
            unread = {**self.without(pid, due), "preamble": says, **({} if held is None else {"preambleGrants": held})}
            self.commit({pid: unread})
            shutil.rmtree(folder, ignore_errors=True)
            (folder / "grants").mkdir(parents=True)
            (folder / "grants" / f"{pid}.json").write_text(json.dumps(grants))
            got = subprocess.run([sys.executable, "tools/cloud_burn.py", "readings", str(folder), *IDS], cwd=self.repo,
                                 capture_output=True, text=True, check=False, timeout=300,
                                 env={**os.environ, "CT_CLOUD_DIR": str(self.repo.parent / "cloud")})
            now = json.loads((self.repo / self.rel[pid]).read_text())
            self.assertEqual({k: v for k, v in now.items() if k != "preambleGrants"} if got.stdout.strip() else now,
                             {k: v for k, v in unread.items() if k != "preambleGrants"} if got.stdout.strip() else unread)
            return got.returncode, got.stdout.split(), now.get("preambleGrants"), got.stderr
        self.commit({IDS[1]: self.whole[IDS[1]]})
        self.assertEqual(readings(good)[:3], (0, [pid], good))
        self.assertEqual(readings([])[:3], (0, [pid], []))
        self.assertEqual(readings(good, held=[])[:3], (0, [], []))   # what master has stands
        for bad in ([{**good[0], "words": "words it never prints"}], [{**good[0], "clues": ["99-across"]}],
                    [{"grants": ["anything"], "words": "the definition is missing"}], {"grants": good}):
            rc, ids, now, said = readings(bad)
            self.assertEqual((rc, ids, now), (1, [], None), said)
            self.assertIn(f"read_preamble: {pid}: the cloud's reading of its preamble is refused", said)
        # The hints that come with it cannot touch it.
        readings(good, held=[])
        self.land({pid: {due: hint, "preambleGrants": good}}, "hint")
        self.assertEqual(json.loads((self.repo / self.rel[pid]).read_text())["preambleGrants"], [])

    def test_a_correction_goes_through_its_own_checks(self):
        pid, (due, hint) = IDS[0], self.clues(IDS[0])[0]
        filed = self.without(pid, due)
        entry = next(e for e in filed["entries"] if entry_id(e) == due)
        printed = entry["clue"]["text"]
        word = printed.split()[0]
        entry["clue"]["text"] = shown = printed.replace(word, word[:-1] + "x", 1)
        self.commit({pid: filed})
        rel = next(r for r in own_rows.data_rels(pid) if "source_clue_wrong" in r)
        why = f"OCR misread: the last letter of {word} read as an x, which is no word"
        self.land({pid: {due: hint}}, "hint", {rel: {f"{pid}/{due}": [shown, "Another clue altogether, not this one", why]}})
        self.assertEqual((self.now(pid)[due]["clue"]["text"], self.hints(pid)[due]), (shown, None))
        self.land({pid: {due: hint}}, "hint", {rel: {f"{pid}/{due}": [shown, printed, why]}})
        self.assertEqual(self.now(pid)[due]["clue"]["text"], printed)
        self.assertTrue(self.hints(pid)[due])
        self.assertIn(printed, (self.repo / rel).read_text())
        git(self.repo, "checkout", "--", ".")


if __name__ == "__main__":
    unittest.main()
