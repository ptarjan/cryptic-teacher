"""A saved plan drops the reads done since it was made, but not one read before the unit's own reread cutoff."""

import datetime
import json
import os

import _calls
import _path  # puts tools/ on sys.path
import local_mirror


def test_a_unit_read_after_the_plan_but_before_its_own_cutoff_is_still_due(tmp_path):
    top = tmp_path / local_mirror.EDITIONS
    top.mkdir(parents=True)
    rows = [("a", "2026-12-23T12:00:00+00:00"), ("b", "2026-12-23T12:00:00+00:00"), ("c", "2026-12-24T07:00:00+00:00")]
    (top / "filed.jsonl").write_text("".join(json.dumps({"edition": rel, "readAt": at}) + "\n" for rel, at in rows))
    (top / "filed-gale.jsonl").write_text("")
    os.environ["CT_DOWNLOADS"] = str(tmp_path)  # each test file is a process of its own
    cutoff = "2026-12-24T06:00:00+00:00"
    reads = [{"rel": "a", "again": None}, {"rel": "b", "again": cutoff}, {"rel": "c", "again": cutoff}, {"rel": "d"}]
    made = datetime.datetime(2026, 12, 23, 10, tzinfo=datetime.timezone.utc).timestamp()
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"at": made, "plan": [[], reads, []]}))
    assert [u["rel"] for u in local_mirror.saved_plan(str(plan))[1]] == ["b", "d"]


def test_a_one_page_pdf_its_reader_has_read_is_dropped(tmp_path, monkeypatch):
    # Its row is in the reader's own ledger, not in the filed ones: the plan gave it back at every restart.
    import gale_jumbo_read as jumbo
    top = tmp_path / local_mirror.EDITIONS
    top.mkdir(parents=True)
    for name in ("filed.jsonl", "filed-gale.jsonl"):
        (top / name).write_text("")
    os.environ["CT_DOWNLOADS"] = str(tmp_path)
    monkeypatch.setattr(jumbo, "load_ledger", lambda store: {"a.pdf": {"file": "a.pdf"}, "b.pdf": {"file": "b.pdf"}})
    monkeypatch.setattr(jumbo, "read_done", lambda row: row["file"] == "a.pdf")
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"at": 0, "plan": [[], [{"rel": "jumbo:" + n} for n in ("a.pdf", "b.pdf", "c.pdf")], []]}))
    assert [u["rel"] for u in local_mirror.saved_plan(str(plan))[1]] == ["jumbo:b.pdf", "jumbo:c.pdf"]


if __name__ == "__main__":
    _calls.run(globals())
