"""tools/light_named.py: a fast-tier test opening a puzzle the light checkout lacks is named before the push.

    python3 tests/test_light_named.py
"""
import _calls
import _path  # puts tools/ on sys.path
import subprocess

import light_named

LINE = "/puzzles/t/2000/t-1.json"
FAULT = (f"tests/test_a.py opens t-1, which the fast tier's checkout lacks: add the line {LINE} to "
         "tests/light_puzzles.txt, in its sorted place")


def found(repo, light="", corpus="", extra=""):
    files = {"puzzles/t/2000/t-1.json": "{}", "tests/light_puzzles.txt": light, "tests/corpus_tier.txt": corpus,
             "tests/test_a.py": extra + 'puzzle_paths.find("t-1")\npuzzle_paths.find("t-9")\n'}
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x", "--allow-empty"]):
        subprocess.run([*git, *args], check=True)
    return light_named.problems(repo)


def test_an_unlisted_puzzle_is_named_with_the_line_to_add(tmp_path):
    assert found(tmp_path) == [FAULT]
    assert found(tmp_path, light=LINE + "\n") == []


def test_the_corpus_tier_and_a_corpus_of_its_own_are_not_asked(tmp_path):
    assert found(tmp_path, corpus="tests/test_a.py\n") == []
    assert found(tmp_path, extra="puzzle_paths.PUZZLE_DIR = tmp\n") == []


if __name__ == "__main__":
    _calls.run(globals())
