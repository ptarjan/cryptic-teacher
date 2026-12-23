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
    # What a shard has on disk and what it checks are the same share, of as many as the matrix has.
    assert PAGES.count("${{ matrix.shard }}/${{ strategy.job-total }}") == 2
    assert "validate_annotations.py --shard ${{ matrix.shard }}/${{ strategy.job-total }} " in PAGES


def validate(conclusion="success"):
    return {"name": "validate", "status": "completed" if conclusion else "in_progress", "conclusion": conclusion}


SKIPPED = {"name": "annotate", "status": "completed", "conclusion": "skipped"}


def test_one_shard_still_running_holds_the_deploy():
    done = [validate()] + [shard(i) for i in MATRIX[:-1]]
    assert wait_for_build.check_verdict(done) is None
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1], None)]) is None
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1], "failure")]) is False
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1], "cancelled")]) is False
    assert wait_for_build.check_verdict(done + [shard(MATRIX[-1])]) is True


def test_nothing_ships_before_validate_has_passed():
    assert wait_for_build.check_verdict([]) is None
    assert wait_for_build.check_verdict([validate(None)]) is None
    for conclusion in ("failure", "cancelled", "skipped"):
        assert wait_for_build.check_verdict([validate(conclusion), SKIPPED]) is False


def test_an_incremental_check_is_validate_alone():
    assert wait_for_build.check_verdict([validate()]) is None   # the annotate job is not listed yet
    assert wait_for_build.check_verdict([validate(), SKIPPED]) is True


def test_the_deploy_steps_run_only_on_a_passed_check():
    for name in ("Deploy to Pages", "Site is live", "Ping IndexNow"):
        at = PAGES.index(f"      - name: {name}\n")
        assert "if: ${{ steps.checked.outputs.ready == 'true' }}" in PAGES[at:at + 250]
    assert PAGES.index("- name: Wait for the annotation check\n") < PAGES.index("- name: Deploy to Pages\n")


if __name__ == "__main__":   # CI runs this file as a script, not by pytest: without this no test in it ran
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
