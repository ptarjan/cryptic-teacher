"""The deploy waits for every annotate shard pages.yml runs, not just some of them.

tools/wait_for_build.py counted 12 shards after the matrix grew to 16, so a site
could ship with four shards still running.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import wait_for_build

PAGES = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
MATRIX = [int(n) for n in re.search(r"^ +shard: \[([\d, ]+)\]$", PAGES, re.M).group(1).split(",")]


def shard(i, conclusion="success"):
    return {"name": f"annotate ({i})", "status": "completed" if conclusion else "in_progress",
            "conclusion": conclusion}


def test_the_count_is_the_matrix_and_the_split():
    assert wait_for_build.SHARDS == len(MATRIX)
    assert f"--shard ${{{{ matrix.shard }}}}/{len(MATRIX)} " in PAGES


def test_one_shard_still_running_holds_the_deploy():
    done = [shard(i) for i in MATRIX[:-1]]
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1], None)], "full") is None
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1], "failure")], "full") is False
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1])], "full") is True
