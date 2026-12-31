"""tools/free_pages.py ends a pages.yml run whose build died without ending, and no other.

The dead build is run 52983669061's of 2026-12-31, as the jobs API showed it.
"""
import datetime
import pathlib
import re
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import free_pages

DAY = "2026-12-31T"
DIED = datetime.datetime(2026, 12, 31, 14, 48, 11, tzinfo=datetime.UTC)


def step(name, status, conclusion=None, at=None):
    return {"name": name, "status": status, "conclusion": conclusion, "completed_at": at and DAY + at + "Z"}


def build(*steps, status="in_progress"):
    return [{"name": "validate", "status": "completed", "steps": []}, {"name": "build", "status": status, "steps": list(steps)}]


DEAD = build(step("Draw the social cards", "completed", "success", "14:47:16"),
             step("Generate the crawlable pages", "completed", "cancelled", "14:48:11"),
             step("Draw the page cards", "completed", "skipped", "14:48:11"),
             step("Save the social cards", "pending"), step("Deploy to Pages", "pending"))
ALIVE = build(step("Draw the social cards", "completed", "success", "14:47:16"),
              step("Generate the crawlable pages", "in_progress"), step("Deploy to Pages", "pending"))


def after(seconds):
    return DIED + datetime.timedelta(seconds=seconds)


def test_the_build_of_that_day_is_dead_three_minutes_on():
    assert free_pages.dead(DEAD, after(180))
    assert not free_pages.dead(DEAD, after(60))   # between two steps, or the API is behind


def test_a_build_with_a_step_in_progress_is_alive_however_long_it_takes():
    assert not free_pages.dead(ALIVE, after(5400))


def test_a_build_that_waits_has_just_started_or_is_over_is_left():
    for jobs in ([], build(status="queued"), build(), build(step("Set up job", "pending")),
                 build(step("a", "completed", "success", "14:00:00"), status="completed"),
                 build(step("a", "completed", "success", "14:00:00"))):
        assert not free_pages.dead(jobs, after(5400)), jobs


def world(monkeypatch, jobs, refused=0, status="in_progress"):
    """GitHub with a run 1 whose jobs are `jobs`; what was posted and asked of dispatch_pages."""
    did = []

    def gh(args, **_):
        did.append(args[-1])
        return types.SimpleNamespace(returncode=refused, stderr="no")
    monkeypatch.setattr(free_pages.gitio, "gh", gh)
    monkeypatch.setattr(free_pages.dispatch_pages, "main", lambda argv: did.append("dispatch"))
    monkeypatch.setattr(free_pages.last_deploy, "gh", lambda path: {"status": "completed"} if "/runs/" in path else {
        "workflow_runs": [{"id": 1, "run_attempt": 1}] if f"status={status}&" in path else []})
    monkeypatch.setattr(free_pages, "run_jobs", lambda repo, run, attempt: jobs)
    return did


def test_the_dead_run_is_ended_and_the_next_asked_for(monkeypatch):
    did = world(monkeypatch, DEAD)
    assert free_pages.main(["o/r"]) == 0
    assert did == ["repos/o/r/actions/runs/1/force-cancel", "dispatch"]


def test_a_run_that_says_queued_because_another_job_waits_is_looked_at_too(monkeypatch):
    # Run 52989609565, 2026-12-31 15:40: its build in progress, its requeue job waiting for a runner.
    did = world(monkeypatch, DEAD, status="queued")
    assert free_pages.main(["o/r"]) == 0 and len(did) == 2


def test_a_live_run_is_not_touched_and_look_touches_nothing(monkeypatch):
    did = world(monkeypatch, ALIVE)
    assert free_pages.main(["o/r"]) == 0 and not did
    did = world(monkeypatch, DEAD)
    assert free_pages.main(["o/r", "--look"]) == 0 and not did


def test_a_run_that_cannot_be_ended_fails_the_watch(monkeypatch):
    did = world(monkeypatch, DEAD, refused=1)
    assert free_pages.main(["o/r"]) == 1 and "dispatch" not in did


def test_the_watch_runs_when_a_deploy_is_asked_for_and_outside_its_group():
    text = (ROOT / ".github" / "workflows" / "pages-watch.yml").read_text(encoding="utf-8")
    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert re.search(r"(?m)^name: (.+)$", pages).group(1) in re.search(r"workflows: (\[.+\])", text).group(1)
    assert "requested" in text and "cron:" in text and "actions: write" in text
    assert not re.search(r"(?m)^\s+group: pages$", text)
    assert text.index("tools/free_pages.py \"") < text.index("prune_caches.py families")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
