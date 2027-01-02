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


def test_a_page_asked_for_since_its_last_read_is_queued_though_read_since_the_plan(tmp_path):
    top = tmp_path / local_mirror.EDITIONS
    top.mkdir(parents=True)
    rows = [{"edition": rel, "readAt": "2026-12-26T20:00:00Z"} for rel in "abc"]
    (top / "filed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (top / "filed-gale.jsonl").write_text("")
    os.environ["CT_DOWNLOADS"] = str(tmp_path)
    reads = [{"rel": rel, "paper": "times", "reason": "annotation asked"} for rel in "abc"]
    made = datetime.datetime(2026, 12, 23, 10, tzinfo=datetime.timezone.utc).timestamp()
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"at": made, "plan": [[], reads, []]}))
    asked_at = {("times", "a"): "2027-01-02T04:33:00+00:00", ("times", "b"): "2026-12-25T00:00:00+00:00"}
    back = []
    assert [u["rel"] for u in local_mirror.saved_plan(str(plan), asked_at, back)[1]] == ["a"]  # b: read since, c: not asked
    assert back == ["a"]
    assert local_mirror.saved_plan(str(plan))[1] == []


def test_a_page_added_as_never_read_but_read_before_the_plan_is_dropped(tmp_path):
    # Its unit found nothing due and wrote no row, so every restart of the queue started it again (12-30: 211 pages).
    import file_archive_org_puzzles as fa
    top = tmp_path / local_mirror.EDITIONS
    now = {}
    for rel in ("i/full", "i/empty", "i/refetched", "i/scanned", "i/asked", "i/uncopied"):
        if rel != "i/uncopied":
            (top / rel).mkdir(parents=True)
            (top / rel / "pages.json").write_text("{}")
            now[rel] = fa.input_hash(top / rel)
    before, found = "2026-12-20T12:00:00+00:00", {"puzzles": [{"number": 1}]}
    none = {"puzzles": []}
    rows = [{"edition": "i/full", "readAt": before, "inputs": "old", "scan": found, "verdicts": [{"number": 1}]},
            {"edition": "i/empty", "readAt": before, "inputs": now["i/empty"], "scan": none, "verdicts": []},
            # Read empty, its files fetched again since: read once more, though a scan has seen the new files.
            {"edition": "i/refetched", "readAt": before, "inputs": "old", "filesHash": now["i/refetched"], "scan": none},
            {"edition": "i/scanned", "filesHash": now["i/scanned"], "scan": found},
            {"edition": "i/asked", "readAt": before, "inputs": "old", "scan": found},
            {"edition": "i/uncopied", "readAt": before, "inputs": "old", "scan": none}]
    ledger = top / "filed.jsonl"
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows))
    (top / "filed-gale.jsonl").write_text("")
    os.environ["CT_DOWNLOADS"] = str(tmp_path)
    reads = [{"rel": r["edition"], "reason": "never read"} for r in rows]
    reads[4]["again"] = "2026-12-21T00:00:00+00:00"  # it gained a page after its read
    made = datetime.datetime(2026, 12, 23, 10, tzinfo=datetime.timezone.utc).timestamp()
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"at": made, "plan": [[], reads, []]}))
    left = ["i/refetched", "i/scanned", "i/asked", "i/uncopied"]
    assert [u["rel"] for u in local_mirror.saved_plan(str(plan))[1]] == left
    with open(ledger, "a") as f:  # the read of the new files: not planned again
        f.write(json.dumps({**rows[2], "readAt": "2026-12-24T07:00:00+00:00", "inputs": now["i/refetched"]}) + "\n")
    assert [u["rel"] for u in local_mirror.saved_plan(str(plan))[1]] == left[1:]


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
