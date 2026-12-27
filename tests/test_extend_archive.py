#!/usr/bin/env python3
# How deep does tools/extend_archive.py keep the queue? As deep as what the burn
# annotated in the last week, read off "Annotate" commits alone: a bulk sweep
# that rewrote every file is not throughput. Offline: a hand-written git log.
#
#     python3 tests/test_extend_archive.py
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import types
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import extend_archive as ea
import fetch_common
import gitlog_cache
from _check import got_want_line as same, fails


DAY = 86400
NOW = 1_800_000_000


def commit(age_days, subject, *changes):
    lines = [f"{status}\tpuzzles/times/2026/{pid}.json" for status, pid in changes]
    return "\n".join([f"\x01{NOW - age_days * DAY}\x02{subject}"] + lines) + "\n"


LOG = (commit(30, "File them", ("A", "times-1"), ("A", "times-2"), ("A", "times-3"))
       + commit(20, "Annotate times-1", ("M", "times-1"))
       + commit(3, "Annotate times-2", ("M", "times-2"))
       + commit(1, "Reflag joke flags", ("M", "times-1"), ("M", "times-2"), ("M", "times-3")))

gitlog_cache.log = lambda *a, **k: LOG
real_index_rows = ea.index_rows
ea.index_rows = lambda: [{"id": f"times-{n}", "annotated": True} for n in (1, 2, 3)]

done = ea.annotated_at()
same("only an Annotate commit dates an annotation", sorted(done), ["times-1", "times-2"])
same("the target counts the last seven days of them", ea.capacity(done, NOW), 1)
same("a week with nothing still asks for a queue that is not empty",
     [ea.floor(0), ea.floor(1), ea.floor(5000)], [1, 1, 5000])

# A source that added nothing rests: not asked again, nor the index read again for it,
# until REST_SECS later. A fake clock and fake fetchers in a temp folder.
TMP = Path(tempfile.mkdtemp())
ea.index_rows = real_index_rows
ea.INDEX, ea.LEDGER = TMP / "index.json", TMP / "ledger.json"
ea.SOURCES = [("dry", ["fetch-dry"]), ("live", ["fetch-live"])]
rows = [{"id": "times-1"}]
ea.INDEX.write_text(json.dumps({"puzzles": rows}))
asked, reads, left = [], [0], [1]
loads = json.loads


def fake_run(cmd, **_):
    if cmd[0] == "tools/low_cpu.sh":
        asked.append(cmd[1])
        if cmd[1] == "fetch-live" and left[0]:
            left[0] -= 1
            rows.append({"id": f"times-{len(rows) + 1}"})
            ea.INDEX.write_text(json.dumps({"puzzles": rows}))
    return types.SimpleNamespace(returncode=0)


def counting_loads(text):
    value = loads(text)
    reads[0] += "puzzles" in value  # the index, not the ledger
    return value


ea.subprocess = types.SimpleNamespace(run=fake_run)
ea.json = types.SimpleNamespace(loads=counting_loads, dumps=json.dumps)
ea.queued = lambda: len(ea.index_rows())


def run(at):
    asked.clear()
    reads[0] = 0
    out = io.StringIO()
    sys.argv = ["extend_archive.py", "--target", "50"]
    with contextlib.redirect_stdout(out):
        ea.main(now=lambda: at)
    return out.getvalue()


run(NOW)
same("each source is asked until it adds nothing", asked, ["fetch-dry", "fetch-live", "fetch-live"])
same("the index is read at the start and after the one round that wrote it", reads[0], 2)

out = run(NOW + ea.REST_SECS - 1)
same("a resting source is not asked again", asked, [])
same("and the log says which and why",
     [f"skipping {name}: it added nothing at" in out for name in ("dry", "live")], [True, True])
same("nor is the index read when every source rests", reads[0], 0)

run(NOW + ea.REST_SECS)
same("a day later it is asked again", asked, ["fetch-dry", "fetch-live"])

(TMP / "stop").write_text("")
os.environ["CT_EXTEND_STOP"] = str(TMP / "stop")
run(NOW + 3 * ea.REST_SECS)
same("asked to stop, no further source is started", asked, [])
del os.environ["CT_EXTEND_STOP"]

walked = []
fetch_common.walk([1], lambda k: True, None, finish=lambda: walked.append(1))
same("a walk that fetched nothing does not reindex", walked, [])
fetch_common.walk([1], None, lambda k: True, finish=lambda: walked.append(1), pause=0)
same("one that fetched does", walked, [1])
shutil.rmtree(TMP)

print("FAILED:", len(fails) if fails else "none")
sys.exit(1 if fails else 0)
