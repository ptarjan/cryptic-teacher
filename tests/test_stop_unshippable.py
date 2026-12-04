"""A build whose run's annotation check failed is stopped, and only that one.

tools/stop_unshippable.py watches the run's jobs beside the build's steps and
ends the running step; tools/wait_for_build.py is what decides a site ships.
"""
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import stop_unshippable
import wait_for_build

PAGES = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")


def job(name, conclusion=None, *steps):
    return {"name": name, "status": "completed" if conclusion else "in_progress", "conclusion": conclusion,
            "steps": [{"name": s, "conclusion": "success"} for s in steps]}


def step(name):
    """The text of the build job's step of that name, up to the next step."""
    start = PAGES.index(f"      - name: {name}\n")
    return PAGES[start:PAGES.index("\n      - name:", start + 1)]


BUILDING = job("build")
VALID = job("validate", "success")


def test_a_failed_shard_stops_the_build():
    assert stop_unshippable.decide([BUILDING, VALID, job("annotate (0)", "success"),
                                    job("annotate (1)", "failure"), job("annotate (2)")]) == "stop"


def test_a_failed_or_replaced_validate_stops_the_build():
    for conclusion in ("failure", "cancelled", "timed_out"):
        assert stop_unshippable.decide([BUILDING, job("validate", conclusion)]) == "stop"


def test_a_check_that_passed_or_is_still_going_does_not():
    assert stop_unshippable.decide([BUILDING, job("validate")]) is None
    assert stop_unshippable.decide([BUILDING, VALID, job("annotate", "skipped")]) is None
    assert stop_unshippable.decide([BUILDING, job("validate", "skipped")]) is None
    assert stop_unshippable.decide([BUILDING, VALID, job("annotate (0)", "success"), job("annotate (1)")]) is None
    assert stop_unshippable.decide([BUILDING, VALID, job("requeue", "failure"), job("deploy", "failure")]) is None
    assert stop_unshippable.decide([]) is None


def test_a_build_past_its_site_is_left_to_save_its_caches():
    up = job("build", None, wait_for_build.READY_STEP)
    assert stop_unshippable.decide([up, VALID, job("annotate (1)", "failure")]) == "done"
    assert stop_unshippable.decide([job("build", "success"), VALID]) == "done"


def test_a_build_that_already_failed_on_its_own_is_left_to_wind_down():
    broken = {"name": "build", "status": "in_progress", "steps": [{"name": "Prune the caches", "conclusion": "failure"}]}
    assert stop_unshippable.decide([broken, VALID, job("annotate (1)", "failure")]) == "done"


def test_an_unreadable_job_list_does_nothing(tmp_path):
    reads = []

    def read(*args):
        reads.append(args)
        if len(reads) == 1:
            raise subprocess.CalledProcessError(1, "gh")
        if len(reads) == 2:
            raise ValueError("not json")
        if len(reads) == 3:
            raise FileNotFoundError("gh")
        return [BUILDING, VALID]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 4:
            (tmp_path / stop_unshippable.SAID).touch()
    assert stop_unshippable.watch(["r", "1", "1"], tmp_path, read, sleep) == "done"
    assert len(reads) == 4 and not (tmp_path / stop_unshippable.MARKER).exists()


def test_the_watch_returns_stop_only_on_a_failed_check(tmp_path):
    jobs = iter([[BUILDING, VALID], [BUILDING, VALID, job("annotate (3)", "failure")]])
    assert stop_unshippable.watch([], tmp_path, lambda: next(jobs), lambda s: None) == "stop"


def test_the_stop_ends_the_step_again_until_the_report_starts(tmp_path):
    # A step with continue-on-error that is ended does not fail the job: the next one runs on.
    ended = []

    def sleep(seconds):
        if len(ended) == 3:
            (tmp_path / stop_unshippable.SAID).touch()
    stop_unshippable.stop(tmp_path, lambda: ended.append(1) or True, sleep, time.monotonic)
    assert (tmp_path / stop_unshippable.MARKER).exists() and len(ended) == 3
    ended.clear()   # once the report has started nothing more is ended
    stop_unshippable.stop(tmp_path, lambda: ended.append(1) or True, lambda s: None, time.monotonic)
    assert ended == []


def test_the_stop_gives_up(tmp_path):
    now = iter(range(0, 10 ** 6, 100))
    stop_unshippable.stop(tmp_path, lambda: False, lambda s: None, lambda: next(now))
    assert (tmp_path / stop_unshippable.MARKER).exists()


def test_the_workflow_starts_the_watch_early_with_the_run_it_belongs_to():
    text = step("Stop the build when the check has failed")
    assert "tools/bg_job.sh start shipwatch python3 tools/stop_unshippable.py" in text
    assert '"$GITHUB_REPOSITORY" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT"' in text
    assert "GH_TOKEN: ${{ github.token }}" in text
    assert PAGES.index("- name: Stop the build when the check has failed") < PAGES.index("- name: Restore the row cache")


def test_the_workflow_reads_the_markers_the_watch_writes():
    text = step("Say why the build stopped")
    assert f'"$RUNNER_TEMP/{stop_unshippable.SAID}"' in text
    assert f'"$RUNNER_TEMP/{stop_unshippable.MARKER}"' in text
    assert "exit 1" in text, "the job has to end red"
    assert text.index(stop_unshippable.SAID) < text.index("exit 1")
    assert "if: ${{ !cancelled() }}" in text


def test_the_report_comes_before_the_steps_that_run_after_a_failure():
    order = [PAGES.index(f"- name: {n}\n") for n in
             (wait_for_build.READY_STEP, "Say why the build stopped", "Save the rows made before the stop",
              "Save the git store", "Wait for the cache saves")]
    assert order == sorted(order)


def test_only_the_rows_of_a_cold_build_are_saved_after_a_stop():
    text = step("Save the rows made before the stop")
    assert "steps.stopped.outputs.stopped == 'true'" in text and "steps.rowwarmth.outputs.cold == 'true'" in text
    assert "!cancelled()" in text
    assert "CB_GATE" not in text, "the gate waits for site checks that never ran"
    assert "bash tools/cache_bg.sh bg save rows" in text
    # the key the normal save uses, with the same paths (they are part of the cache's version)
    normal = step("Save the row cache")
    for part in ("CB_KEY: row-cache-${{ github.sha }}", ".git/ct-rows.sqlite*", "~/.cache/cryptic-teacher/code_reach"):
        assert part in normal and part in text
    # not the code marker: the shards would read a part-filled store as holding this code's rows
    assert "row-code" not in text and "rowcode" not in text


def test_the_step_is_the_runners_tree_and_nothing_else():
    procs = {1: (0, "systemd"), 10: (1, "Runner.Worker"), 20: (10, "bash"), 21: (20, "python3"),
             22: (21, "python3"), 30: (1, "bash"), 31: (30, "python3")}
    assert stop_unshippable.step_processes(procs) == [20, 21, 22]
    assert stop_unshippable.step_processes({1: (0, "systemd"), 10: (1, "Runner.Worker")}) == []


def test_the_watch_names_the_jobs_the_deploy_waits_for():
    assert stop_unshippable.CHECK_JOB == "validate" and stop_unshippable.SHARD_PREFIX == "annotate"
    assert re.search(r"^  annotate:\n    name: annotate\n", PAGES, re.M)
    assert re.search(r"^  validate:\n", PAGES, re.M)


def test_stopping_ends_the_step_so_it_fails(monkeypatch):
    # The step's shell would carry on past a child's death (`||`), so it has to end itself.
    child = subprocess.Popen(["bash", "-c", "sleep 300 || true; exit 0"])
    try:
        while not any(parent == child.pid for parent, _ in stop_unshippable.processes().values()):
            time.sleep(0.01)
        tree = {1: (0, "systemd"), 10: (1, "Runner.Worker")}
        real = stop_unshippable.processes()
        tree[child.pid] = (10, "bash")
        tree.update({p: v for p, v in real.items() if v[0] == child.pid})
        monkeypatch.setattr(stop_unshippable, "processes", lambda: tree)
        assert stop_unshippable.stop_step() is True
        assert child.wait(timeout=30) != 0
    finally:
        child.kill()
