"""tools/dispatch_pages.decide: when a run of pages.yml may start the next one.

A run whose site is up only waits for GitHub's Pages deploy: the next run may be
queued behind it, unless that run went through the full annotation check.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import dispatch_pages
import last_deploy

LIVE, SHIPPING, NEWER = "a" * 40, "b" * 40, "c" * 40


def job(name, *steps, conclusion="success"):
    return {"name": name, "conclusion": conclusion,
            "steps": [{"name": n, "conclusion": c} for n, c in steps]}


BUILDING = [job("build", ("Upload the site", "success"))]
SITE_UP = [job("build", ("Wait for the site checks", "success"))]
DEPLOYED = [job("build", ("Wait for the site checks", "success"), (last_deploy.LIVE_STEP, "success"))]
FULL_SITE_UP = SITE_UP + [job("annotate (0)"), job("annotate (1)")]
INCREMENTAL_SITE_UP = SITE_UP + [job("annotate (0)", conclusion="skipped")]


def fake(monkeypatch, runs, jobs, deployed=LIVE, head=NEWER):
    """runs: [(id, head_sha)] unfinished; jobs: id -> job list."""
    def gh(path):
        if "/jobs" in path:
            return {"jobs": jobs[int(path.split("/runs/")[1].split("/")[0])]}
        return {"workflow_runs": [{"id": i, "status": "in_progress", "head_sha": sha} for i, sha in runs]}
    monkeypatch.setattr(last_deploy, "gh", gh)
    monkeypatch.setattr(last_deploy, "deployed_by_run", lambda repo: deployed)
    monkeypatch.setattr(last_deploy, "master_head", lambda repo: head)


def test_idle_and_behind_starts_a_run(monkeypatch):
    fake(monkeypatch, [], {})
    assert dispatch_pages.decide("o/r", "")[0] is True


def test_a_run_still_building_blocks(monkeypatch):
    fake(monkeypatch, [(1, SHIPPING)], {1: BUILDING})
    go, why = dispatch_pages.decide("o/r", "")
    assert not go and "still building" in why


def test_a_run_deploying_does_not_block_newer_commits(monkeypatch):
    fake(monkeypatch, [(1, SHIPPING)], {1: SITE_UP})
    assert dispatch_pages.decide("o/r", "")[0] is True


def test_a_run_deploying_master_is_not_started_again(monkeypatch):
    fake(monkeypatch, [(1, NEWER)], {1: SITE_UP})
    go, why = dispatch_pages.decide("o/r", "")
    assert not go and "being deployed" in why


def test_a_deploy_after_a_full_check_is_waited_for(monkeypatch):
    fake(monkeypatch, [(1, SHIPPING)], {1: FULL_SITE_UP})
    go, why = dispatch_pages.decide("o/r", "")
    assert not go and "full check" in why


def test_an_incremental_check_does_not_count_as_full(monkeypatch):
    fake(monkeypatch, [(1, SHIPPING)], {1: INCREMENTAL_SITE_UP})
    assert dispatch_pages.decide("o/r", "")[0] is True


def test_a_run_that_deployed_blocks_nothing(monkeypatch):
    fake(monkeypatch, [(1, SHIPPING)], {1: DEPLOYED}, deployed=SHIPPING)
    assert dispatch_pages.decide("o/r", "")[0] is True


def test_after_its_deploy_a_run_asks_for_the_next_full_check_or_not(monkeypatch):
    for jobs in (DEPLOYED, DEPLOYED + [job("annotate (0)")]):
        fake(monkeypatch, [(1, SHIPPING)], {1: jobs}, deployed=SHIPPING)
        assert dispatch_pages.decide("o/r", "1", after_build=True)[0] is True
        fake(monkeypatch, [(1, NEWER)], {1: jobs}, deployed=NEWER)
        assert dispatch_pages.decide("o/r", "1", after_build=True)[0] is False


def test_a_run_that_did_not_deploy_does_not_ask_for_its_own_commit_again(monkeypatch):
    fake(monkeypatch, [(1, NEWER)], {1: SITE_UP})
    assert dispatch_pages.decide("o/r", "1", after_build=True)[0] is False
    fake(monkeypatch, [(1, SHIPPING)], {1: SITE_UP})
    assert dispatch_pages.decide("o/r", "1", after_build=True)[0] is True


def test_after_a_full_check_the_build_step_waits_for_the_deploy(monkeypatch):
    fake(monkeypatch, [(1, SHIPPING)], {1: FULL_SITE_UP})
    assert dispatch_pages.decide("o/r", "1", after_build=True)[0] is False


class Done:
    returncode = 0


def test_a_failed_lookup_starts_a_run(monkeypatch):
    def boom(repo, run_id, after_build=False):
        raise RuntimeError("api down")
    monkeypatch.setattr(dispatch_pages, "decide", boom)
    started = []
    monkeypatch.setattr(dispatch_pages.subprocess, "run", lambda *a, **k: started.append(a) or Done())
    assert dispatch_pages.main(["o/r", "1", "--after-build"]) == 0
    assert len(started) == 1
    assert dispatch_pages.main(["o/r"]) == 0
    assert len(started) == 2


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
