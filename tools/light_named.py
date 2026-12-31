"""The puzzles fast-tier tests open by a literal id, against tests/light_puzzles.txt: the fast checkout has only
the files it lists, so `puzzle_paths.find` of any other is None there (tests/test_verse_feet.py, listener-3320:
every deploy check red).

Asked of each push (tools/push_checks.py) and by tests/test_light_named.py. Scripts of tests/corpus_tier.txt have
the whole corpus and are not asked, nor one that points puzzle_paths.PUZZLE_DIR at a corpus of its own. Only
`puzzle_paths.find("<id>")` is read, not an id held in a name or built.
"""
import fnmatch
import re

import gitio

FIND = re.compile(r"""\bpuzzle_paths\.find\(\s*["']([a-z]+-\d+)["']""")
#: A script that points the lookup at a corpus of its own (git's ERE): its ids are that corpus's.
OWN = 'PUZZLE_DIR = |"PUZZLE_DIR"'
LIST, CORPUS = "tests/light_puzzles.txt", "tests/corpus_tier.txt"


def problems(repo, rev="HEAD"):
    """One line for each (test, puzzle) of commit `rev` of `repo` whose file the list lacks."""
    def git(*args):
        # git grep and ls-files exit 1 on no match.
        return gitio.out(*args, repo=repo, check=False) or ""

    corpus = set(git("show", f"{rev}:{CORPUS}").split())
    listed = [line.strip() for line in git("show", f"{rev}:{LIST}").splitlines() if line.startswith("/")]
    own = {line.removeprefix(f"{rev}:") for line in git("grep", "-l", "-E", OWN, rev, "--", "tests/test_*.py").splitlines()}
    named = []
    for line in git("grep", "-E", r"puzzle_paths\.find\(", rev, "--", "tests/test_*.py").splitlines():
        test, _, text = line.removeprefix(f"{rev}:").partition(":")
        if test not in corpus | own:
            named += [(test, pid) for pid in FIND.findall(text)]
    # A file the list names by this id needs no look at the tree.
    have = {p.rsplit("/", 1)[-1].removesuffix(".json") for p in listed if p.endswith(".json")}
    named = [(test, pid) for test, pid in named if pid not in have]
    if not named:
        return []
    ids = sorted({pid for _, pid in named})
    held = git("ls-tree", "-r", "--name-only", rev, "--",
               *sorted({f"puzzles/{pid.rpartition('-')[0]}/" for pid in ids})).splitlines()
    paths = {p.rsplit("/", 1)[1].removesuffix(".json"): p for p in held if p.endswith(".json")}
    return [f"{test} opens {pid}, which the fast tier's checkout lacks: add the line /{paths[pid]} to {LIST}, "
            "in its sorted place" for test, pid in sorted(set(named))
            if pid in paths and not any(fnmatch.fnmatchcase("/" + paths[pid], pattern) for pattern in listed)]
